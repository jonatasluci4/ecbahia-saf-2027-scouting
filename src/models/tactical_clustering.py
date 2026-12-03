"""Module B: Tactical Archetype Clustering (RobustScaler + PCA/UMAP + GMM-BIC)
and Weighted Cosine / Mahalanobis Similarity to Everton Ribeiro (2026 Opta Data).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.spatial.distance import mahalanobis
from sklearn.covariance import LedoitWolf
from sklearn.decomposition import PCA
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import RobustScaler

ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed"

# Ensure Numba uses a short local cache path on Windows (avoids 260-char MAX_PATH errors)
_NUMBA_CACHE = ROOT / ".cache" / "numba"
_NUMBA_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("NUMBA_CACHE_DIR", str(_NUMBA_CACHE))

EVERTON_RIBEIRO_ID = 263937
BAHIA_TEAM_ID = 7877

# 12 Opta per-90 features spanning the 4 tactical pillars
FEATURE_COLS: list[str] = [
    # Creation
    "xa_per_90",
    "key_passes_per_90",
    "big_chances_created_per_90",
    # Progression / Between-the-lines / Retention
    "line_breaking_passes_per_90",
    "accurate_passes_per_90",
    "pass_accuracy_pct",
    "long_balls_per_90",
    "dribbles_per_90",
    # Finishing volume (separates constructor from finisher)
    "xg_per_90",
    "touches_opp_box_per_90",
    # Out-of-possession contribution
    "def_actions_per_90",
    "poss_won_final3rd_per_90",
]

# Feature weights for Weighted Cosine Similarity (emphasizes between-the-lines creation & progression)
FEATURE_WEIGHTS = np.array(
    [
        1.5,  # xa_per_90
        1.5,  # key_passes_per_90
        1.3,  # big_chances_created_per_90
        1.5,  # line_breaking_passes_per_90
        1.1,  # accurate_passes_per_90
        1.0,  # pass_accuracy_pct
        0.9,  # long_balls_per_90
        1.1,  # dribbles_per_90
        0.8,  # xg_per_90
        0.8,  # touches_opp_box_per_90
        0.9,  # def_actions_per_90
        1.0,  # poss_won_final3rd_per_90
    ],
    dtype=float,
)

EXCLUDED_TM_POSITIONS = {
    "Goalkeeper",
    "Centre-Back",
    "Left-Back",
    "Right-Back",
    "Centre-Forward",
    "Second Striker",
}

BAHIA_INTERNAL_IDS = {
    263937,   # Everton Ribeiro
    1118194,  # Rodrigo Nestor
    934675,   # Jean Lucas
    1116234,  # Caio Alexandre
    1028125,  # Erick
    902826,   # Michel Araujo
}


def _assign_cluster_labels(df: pd.DataFrame, cluster_col: str = "cluster_id") -> dict[int, str]:
    """Assign football-coherent Portuguese archetype names based on cluster feature centroids."""
    centroids = df.groupby(cluster_col)[FEATURE_COLS].mean()
    z = (centroids - centroids.mean()) / centroids.std().replace(0, 1.0)

    creation = z[["xa_per_90", "key_passes_per_90", "big_chances_created_per_90"]].mean(axis=1)
    progression = z[["line_breaking_passes_per_90", "accurate_passes_per_90", "pass_accuracy_pct", "long_balls_per_90"]].mean(axis=1)
    finishing = z[["xg_per_90", "touches_opp_box_per_90", "dribbles_per_90"]].mean(axis=1)
    defense = z[["def_actions_per_90", "poss_won_final3rd_per_90"]].mean(axis=1)

    labels: dict[int, str] = {}
    used_names: set[str] = set()

    # Order clusters by creation descending so the most creative archetype is labeled cleanly
    for cid in creation.sort_values(ascending=False).index:
        c, p, f, d = creation[cid], progression[cid], finishing[cid], defense[cid]
        if c >= 0.4 and p >= 0.0 and "Construtor de Entrelinhas" not in used_names:
            name = "Construtor de Entrelinhas"
        elif f >= 0.5 and c >= 0.0 and "Meia-Atacante / Finalizador" not in used_names:
            name = "Meia-Atacante / Finalizador"
        elif p >= 0.4 and d >= 0.0 and "Regista / Volante Construtor" not in used_names:
            name = "Regista / Volante Construtor"
        elif d >= 0.4 and f < 0.2 and "Volante de Contenção / Pressão" not in used_names:
            name = "Volante de Contenção / Pressão"
        elif "Box-to-Box Dinâmico" not in used_names:
            name = "Box-to-Box Dinâmico"
        elif "Interior de Apoio / Rotação" not in used_names:
            name = "Interior de Apoio / Rotação"
        else:
            name = f"Arquétipo Híbrido #{cid + 1}"
        labels[int(cid)] = name
        used_names.add(name)
    return labels


def run_tactical_clustering(min_minutes: int = 600, seed: int = 42) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run RobustScaler + PCA + UMAP + GMM(BIC) + Weighted Cosine & Mahalanobis similarity."""
    pool_path = PROCESSED_DIR / "scouting_pool_enriched.parquet"
    if not pool_path.exists():
        pool_path = PROCESSED_DIR / "scouting_pool_raw.parquet"
    raw_df = pd.read_parquet(pool_path)

    # Filter to midfielders / attacking midfielders / interior creators with sufficient minutes
    is_bahia_ref = raw_df["player_id"].isin(BAHIA_INTERNAL_IDS) | (
        (raw_df["team_id"] == BAHIA_TEAM_ID)
        & raw_df["role_group"].isin(["AM/CM", "DM/CM"])
        & (raw_df["minutes"] >= 180)
    )
    is_mid = raw_df["role_group"].isin(["AM/CM", "DM/CM"]) & (raw_df["minutes"] >= min_minutes)

    df = raw_df[is_mid | is_bahia_ref].copy().reset_index(drop=True)

    # Exclude clear non-midfielders confirmed by Transfermarkt (while keeping Bahia refs)
    if "tm_position" in df.columns:
        non_mid_mask = df["tm_position"].isin(EXCLUDED_TM_POSITIONS) & (~df["player_id"].isin(BAHIA_INTERNAL_IDS))
        df = df[~non_mid_mask].copy().reset_index(drop=True)

    # Fill rare missing values with feature medians
    X_raw = df[FEATURE_COLS].copy()
    for col in FEATURE_COLS:
        X_raw[col] = pd.to_numeric(X_raw[col], errors="coerce")
        X_raw[col] = X_raw[col].fillna(X_raw[col].median())

    scaler = RobustScaler()
    X_scaled = scaler.fit_transform(X_raw.values)
    # Mild winsorization in scaled space to prevent extreme 600-min outliers from warping UMAP/GMM
    X_scaled = np.clip(X_scaled, -3.5, 3.5)

    # PCA for GMM & Mahalanobis
    pca = PCA(n_components=6, random_state=seed)
    X_pca = pca.fit_transform(X_scaled)

    # UMAP 2D embedding for tactical map
    import umap

    reducer = umap.UMAP(
        n_neighbors=18,
        min_dist=0.25,
        n_components=2,
        metric="cosine",
        random_state=seed,
    )
    X_umap = reducer.fit_transform(X_scaled)
    df["umap_1"] = X_umap[:, 0]
    df["umap_2"] = X_umap[:, 1]
    df["pca_1"] = X_pca[:, 0]
    df["pca_2"] = X_pca[:, 1]

    # GMM with BIC model selection (k = 3..6)
    bic_scores: dict[int, float] = {}
    best_gmm: GaussianMixture | None = None
    best_bic = np.inf
    best_k = 4
    for k in range(3, 7):
        gmm = GaussianMixture(n_components=k, covariance_type="full", n_init=10, random_state=seed)
        gmm.fit(X_pca)
        bic = float(gmm.bic(X_pca))
        bic_scores[k] = round(bic, 2)
        if bic < best_bic:
            best_bic = bic
            best_gmm = gmm
            best_k = k

    assert best_gmm is not None
    df["cluster_id"] = best_gmm.predict(X_pca)
    df["cluster_prob"] = best_gmm.predict_proba(X_pca).max(axis=1)

    cluster_labels = _assign_cluster_labels(df, "cluster_id")
    df["archetype"] = df["cluster_id"].map(cluster_labels)

    # Reference vector: Everton Ribeiro (Brasileirao 2026)
    er_idx_list = df.index[(df["player_id"] == EVERTON_RIBEIRO_ID) & (df["league_id"] == 268)].tolist()
    if not er_idx_list:
        raise ValueError("Everton Ribeiro not found in filtered tactical dataset!")
    er_idx = er_idx_list[0]

    # 1. Weighted Cosine Similarity in RobustScaled space
    W = np.sqrt(FEATURE_WEIGHTS)
    X_w = X_scaled * W
    er_w = X_w[er_idx]
    norms = np.linalg.norm(X_w, axis=1) * max(np.linalg.norm(er_w), 1e-9)
    cos_sim = np.clip((X_w @ er_w) / np.where(norms == 0, 1.0, norms), -1.0, 1.0)
    cos_score = (cos_sim + 1.0) / 2.0 * 100.0

    # 2. Mahalanobis distance in PCA space (Ledoit-Wolf regularized covariance)
    lw = LedoitWolf().fit(X_pca)
    inv_cov = np.linalg.pinv(lw.covariance_)
    er_pca = X_pca[er_idx]
    maha_dist = np.array([mahalanobis(row, er_pca, inv_cov) for row in X_pca])
    # Convert distance to 0-100 similarity via smooth exponential decay calibrated to median distance
    med_d = float(np.median(maha_dist))
    maha_score = 100.0 * np.exp(-0.5 * (maha_dist / max(med_d, 1e-6)) ** 1.4)

    # Combined Tactical Similarity Score (0-100)
    df["cosine_similarity"] = np.round(cos_sim, 4)
    df["cosine_score"] = np.round(cos_score, 2)
    df["mahalanobis_dist"] = np.round(maha_dist, 3)
    df["mahalanobis_score"] = np.round(maha_score, 2)
    df["tactical_similarity_score"] = np.round(0.60 * cos_score + 0.40 * maha_score, 2)

    # Compute percentile ranks (0-100) for radar/pizza plots across the full midfielder pool
    for col in FEATURE_COLS:
        df[f"pct_{col}"] = np.round(df[col].rank(pct=True) * 100.0, 1)

    # Pillar composite scores (0-100 percentiles)
    df["pillar_creation"] = np.round(
        df[["pct_xa_per_90", "pct_key_passes_per_90", "pct_big_chances_created_per_90"]].mean(axis=1), 1
    )
    df["pillar_progression"] = np.round(
        df[["pct_line_breaking_passes_per_90", "pct_accurate_passes_per_90", "pct_pass_accuracy_pct", "pct_long_balls_per_90", "pct_dribbles_per_90"]].mean(axis=1), 1
    )
    df["pillar_finishing"] = np.round(
        df[["pct_xg_per_90", "pct_touches_opp_box_per_90"]].mean(axis=1), 1
    )
    df["pillar_defense"] = np.round(
        df[["pct_def_actions_per_90", "pct_poss_won_final3rd_per_90"]].mean(axis=1), 1
    )

    df.to_parquet(PROCESSED_DIR / "tactical_profiles_2026.parquet", index=False)

    # Internal Bahia comparison summary
    bahia_refs = df[df["team_id"] == BAHIA_TEAM_ID].sort_values("tactical_similarity_score", ascending=False)
    meta: dict[str, Any] = {
        "n_players_clustered": int(len(df)),
        "min_minutes": min_minutes,
        "pca_explained_variance_ratio": [round(float(x), 4) for x in pca.explained_variance_ratio_],
        "pca_total_variance": round(float(pca.explained_variance_ratio_.sum()), 4),
        "gmm_bic_scores": bic_scores,
        "selected_k": best_k,
        "cluster_labels": cluster_labels,
        "everton_cluster_id": int(df.loc[er_idx, "cluster_id"]),
        "everton_archetype": str(df.loc[er_idx, "archetype"]),
        "bahia_internal_comparison": bahia_refs[
            [
                "player_id",
                "player_name",
                "minutes",
                "archetype",
                "tactical_similarity_score",
                "cosine_similarity",
                "mahalanobis_dist",
                "pillar_creation",
                "pillar_progression",
                "pillar_finishing",
                "pillar_defense",
            ]
        ].to_dict(orient="records"),
    }
    (PROCESSED_DIR / "tactical_clustering_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return df, meta


def main() -> None:
    df, meta = run_tactical_clustering(min_minutes=600)
    print(f"=== MODULE B: TACTICAL CLUSTERING ({meta['n_players_clustered']} midfielders) ===")
    print(f"PCA 6-comp variance: {meta['pca_total_variance']:.1%} | GMM BIC: {meta['gmm_bic_scores']} -> k={meta['selected_k']}")
    print(f"Everton Ribeiro archetype: {meta['everton_archetype']}")
    print("\nBahia Internal Midfielders vs Everton Ribeiro:")
    for r in meta["bahia_internal_comparison"]:
        print(
            f"  {r['player_name']:20s} ({r['minutes']:4d}m) | {r['archetype']:30s} | "
            f"Sim={r['tactical_similarity_score']:5.1f} | Cre={r['pillar_creation']:4.1f} Prog={r['pillar_progression']:4.1f} Def={r['pillar_defense']:4.1f}"
        )
    print("\nTop 12 External Candidates (all ages) by Tactical Similarity:")
    ext = df[df["team_id"] != BAHIA_TEAM_ID].sort_values("tactical_similarity_score", ascending=False).head(12)
    for _, r in ext.iterrows():
        age_str = f"{int(r['age'])}" if pd.notna(r.get("age")) else "?"
        mv_str = f"€{r['market_value_eur_m']:.1f}M" if pd.notna(r.get("market_value_eur_m")) else "N/A"
        print(
            f"  {r['player_name']:22s} | {r['team_name']:18s} ({r['country']}) | "
            f"Age={age_str:2s} | MV={mv_str:7s} | Sim={r['tactical_similarity_score']:5.1f} | {r['archetype']}"
        )


if __name__ == "__main__":
    main()
