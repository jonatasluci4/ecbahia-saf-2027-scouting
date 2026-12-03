"""Module A: Context-Adjusted On/Off Impact Analysis (Everton Ribeiro & Bahia Midfield 2026).

Implements:
1. Raw minute-weighted On/Off splits across all 38 Brasileirao 2026 matches (stint-level + match-level).
2. Context-Adjusted Ridge Regression (Simplified RAPM) controlling for:
   - Opponent strength (final Brasileirao 2026 points & goal difference)
   - Venue (Arena Fonte Nova vs Away)
   - Game state (leading / drawing / trailing entering stint)
   - Midfield co-presence (Rodrigo Nestor, Jean Lucas, Caio Alexandre)
3. Match-level Cluster Bootstrap (N=1,500 resamples) for honest 95% confidence intervals
   and P(delta > 0), avoiding false precision from small-sample noise.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed"

MIDFIELD_COLS = ["everton_on", "nestor_on", "jean_lucas_on", "caio_on"]
MIDFIELD_LABELS = {
    "everton_on": "Éverton Ribeiro",
    "nestor_on": "Rodrigo Nestor",
    "jean_lucas_on": "Jean Lucas",
    "caio_on": "Caio Alexandre",
}


def _weighted_rate_per_90(df: pd.DataFrame, col: str) -> float:
    mins = df["duration_min"].sum()
    if mins <= 0:
        return 0.0
    return float(df[col].sum() / mins * 90.0)


def compute_raw_on_off(stints: pd.DataFrame, matches: pd.DataFrame) -> dict[str, Any]:
    """Compute raw minute-weighted On vs Off rates for Everton Ribeiro and teammates."""
    players_raw: dict[str, Any] = {}
    for col, label in MIDFIELD_LABELS.items():
        on_df = stints[stints[col] == 1]
        off_df = stints[stints[col] == 0]
        on_xgf = _weighted_rate_per_90(on_df, "bahia_xg")
        off_xgf = _weighted_rate_per_90(off_df, "bahia_xg")
        on_xga = _weighted_rate_per_90(on_df, "opp_xg")
        off_xga = _weighted_rate_per_90(off_df, "opp_xg")
        on_bc = _weighted_rate_per_90(on_df, "bahia_high_xg_shots")
        off_bc = _weighted_rate_per_90(off_df, "bahia_high_xg_shots")
        on_sh = _weighted_rate_per_90(on_df, "bahia_shots")
        off_sh = _weighted_rate_per_90(off_df, "bahia_shots")
        players_raw[col] = {
            "label": label,
            "mins_on": int(on_df["duration_min"].sum()),
            "mins_off": int(off_df["duration_min"].sum()),
            "xg_for_on": round(on_xgf, 3),
            "xg_for_off": round(off_xgf, 3),
            "xg_for_diff": round(on_xgf - off_xgf, 3),
            "xg_against_on": round(on_xga, 3),
            "xg_against_off": round(off_xga, 3),
            "xg_against_diff": round(on_xga - off_xga, 3),
            "xg_net_on": round(on_xgf - on_xga, 3),
            "xg_net_off": round(off_xgf - off_xga, 3),
            "xg_net_diff": round((on_xgf - on_xga) - (off_xgf - off_xga), 3),
            "high_xg_chances_on": round(on_bc, 3),
            "high_xg_chances_off": round(off_bc, 3),
            "high_xg_chances_diff": round(on_bc - off_bc, 3),
            "shots_on": round(on_sh, 2),
            "shots_off": round(off_sh, 2),
        }

    # Match-level creative metrics (matches where Everton played >=45 min vs <45 min)
    hi = matches[matches["everton_mins"] >= 45]
    lo = matches[matches["everton_mins"] < 45]
    match_level = {
        "n_matches_er_ge45": int(len(hi)),
        "n_matches_er_lt45": int(len(lo)),
        "key_passes_per_90_ge45": round(float(hi["bahia_key_passes"].mean()), 2) if len(hi) else 0.0,
        "key_passes_per_90_lt45": round(float(lo["bahia_key_passes"].mean()), 2) if len(lo) else 0.0,
        "big_chances_ge45": round(float(hi["bahia_big_chances"].mean()), 2) if len(hi) else 0.0,
        "big_chances_lt45": round(float(lo["bahia_big_chances"].mean()), 2) if len(lo) else 0.0,
        "opp_half_passes_ge45": round(float(hi["bahia_opp_half_passes"].mean()), 1) if len(hi) else 0.0,
        "opp_half_passes_lt45": round(float(lo["bahia_opp_half_passes"].mean()), 1) if len(lo) else 0.0,
        "possession_ge45": round(float(hi["bahia_possession"].mean()), 1) if len(hi) else 0.0,
        "possession_lt45": round(float(lo["bahia_possession"].mean()), 1) if len(lo) else 0.0,
    }
    return {"stint_raw": players_raw, "match_level_creation": match_level}


def _prepare_design_matrix(stints: pd.DataFrame) -> tuple[np.ndarray, list[str], np.ndarray]:
    """Build context-adjusted RAPM design matrix X and minute weights w."""
    df = stints.copy()
    # Standardize opponent strength controls
    pts_std = (df["opponent_final_pts"] - df["opponent_final_pts"].mean()) / max(df["opponent_final_pts"].std(), 1e-6)
    gd_std = (df["opponent_final_gd"] - df["opponent_final_gd"].mean()) / max(df["opponent_final_gd"].std(), 1e-6)

    X_df = pd.DataFrame(
        {
            "everton_on": df["everton_on"].astype(float),
            "nestor_on": df["nestor_on"].astype(float),
            "jean_lucas_on": df["jean_lucas_on"].astype(float),
            "caio_on": df["caio_on"].astype(float),
            "is_home": df["is_home"].astype(float),
            "opp_pts_z": pts_std.astype(float),
            "opp_gd_z": gd_std.astype(float),
            "state_leading": (df["game_state"] == "leading").astype(float),
            "state_trailing": (df["game_state"] == "trailing").astype(float),
        }
    )
    weights = df["duration_min"].astype(float).values
    return X_df.values, list(X_df.columns), weights


def fit_ridge_rapm(
    stints: pd.DataFrame,
    alpha: float = 15.0,
    n_bootstrap: int = 1500,
    seed: int = 42,
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Fit minute-weighted Ridge RAPM on stint per-90 rates with match-level cluster bootstrap."""
    df = stints[stints["duration_min"] >= 1].copy().reset_index(drop=True)
    # Per-90 targets (capped gently at extreme tiny-stint outliers? No, keep exact weighted least squares:
    # Note: in weighted Ridge with sample_weight=duration_min, minimizing sum(d_i * (y_i/d_i*90 - X_i b)^2)
    # is mathematically unbiased for rate regression; to avoid 1-min stint variance exploding,
    # we filter stints >= 3 mins for rate stability while checking robustness.)
    df_model = df[df["duration_min"] >= 3].copy().reset_index(drop=True)
    df_model["xg_for_90"] = df_model["bahia_xg"] / df_model["duration_min"] * 90.0
    df_model["xg_against_90"] = df_model["opp_xg"] / df_model["duration_min"] * 90.0
    df_model["xg_net_90"] = df_model["xg_for_90"] - df_model["xg_against_90"]
    df_model["high_xg_chances_90"] = df_model["bahia_high_xg_shots"] / df_model["duration_min"] * 90.0

    X, feature_names, w = _prepare_design_matrix(df_model)
    targets = ["xg_for_90", "xg_against_90", "xg_net_90", "high_xg_chances_90"]

    # Point estimates
    point_estimates: dict[str, dict[str, float]] = {}
    for tgt in targets:
        y = df_model[tgt].values
        model = Ridge(alpha=alpha, fit_intercept=True)
        model.fit(X, y, sample_weight=w)
        point_estimates[tgt] = {
            fname: float(coef) for fname, coef in zip(feature_names, model.coef_)
        }
        point_estimates[tgt]["intercept"] = float(model.intercept_)

    # Match-level cluster bootstrap (resample 38 matches with replacement)
    rng = np.random.default_rng(seed)
    match_ids = df_model["match_id"].unique()
    grouped = {mid: df_model.index[df_model["match_id"] == mid].to_numpy() for mid in match_ids}

    boot_records: list[dict[str, float]] = []
    for b in range(n_bootstrap):
        sampled_mids = rng.choice(match_ids, size=len(match_ids), replace=True)
        idx = np.concatenate([grouped[m] for m in sampled_mids])
        Xb = X[idx]
        wb = w[idx]
        rec: dict[str, float] = {"boot_id": b}
        for tgt in targets:
            yb = df_model[tgt].values[idx]
            m = Ridge(alpha=alpha, fit_intercept=True)
            m.fit(Xb, yb, sample_weight=wb)
            for j, mcol in enumerate(MIDFIELD_COLS):
                rec[f"{tgt}__{mcol}"] = float(m.coef_[j])
        boot_records.append(rec)

    boot_df = pd.DataFrame(boot_records)

    # Summarize bootstrap intervals
    summary: dict[str, Any] = {
        "alpha": alpha,
        "n_bootstrap": n_bootstrap,
        "n_stints_modeled": int(len(df_model)),
        "total_minutes_modeled": int(df_model["duration_min"].sum()),
        "players": {},
        "controls_xg_net_90": {
            k: round(v, 3) for k, v in point_estimates["xg_net_90"].items() if k not in MIDFIELD_COLS
        },
    }

    for mcol in MIDFIELD_COLS:
        p_res: dict[str, Any] = {"label": MIDFIELD_LABELS[mcol]}
        for tgt in targets:
            arr = boot_df[f"{tgt}__{mcol}"].values
            pt = point_estimates[tgt][mcol]
            ci_lo, ci_hi = np.percentile(arr, [2.5, 97.5])
            p_pos = float(np.mean(arr > 0))
            p_res[tgt] = {
                "point": round(pt, 3),
                "boot_mean": round(float(np.mean(arr)), 3),
                "ci_95_low": round(float(ci_lo), 3),
                "ci_95_high": round(float(ci_hi), 3),
                "prob_positive": round(p_pos, 3),
            }
        summary["players"][mcol] = p_res

    return summary, boot_df


def run_on_off_analysis() -> dict[str, Any]:
    stints = pd.read_parquet(PROCESSED_DIR / "bahia_stints_2026.parquet")
    matches = pd.read_parquet(PROCESSED_DIR / "bahia_matches_2026.parquet")

    raw = compute_raw_on_off(stints, matches)
    rapm, boot_df = fit_ridge_rapm(stints, alpha=15.0, n_bootstrap=1500, seed=42)

    results = {"raw": raw, "rapm": rapm}
    (PROCESSED_DIR / "on_off_results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    boot_df.to_parquet(PROCESSED_DIR / "on_off_bootstrap.parquet", index=False)
    return results


def main() -> None:
    res = run_on_off_analysis()
    er_raw = res["raw"]["stint_raw"]["everton_on"]
    print("=== MODULE A: EVERTON RIBEIRO ON/OFF IMPACT (BRASILEIRAO 2026) ===")
    print(f"Minutes ON={er_raw['mins_on']} | OFF={er_raw['mins_off']}")
    print(
        f"RAW  -> xGF/90: {er_raw['xg_for_on']:.2f} vs {er_raw['xg_for_off']:.2f} ({er_raw['xg_for_diff']:+.2f}) | "
        f"xGA/90: {er_raw['xg_against_on']:.2f} vs {er_raw['xg_against_off']:.2f} ({er_raw['xg_against_diff']:+.2f}) | "
        f"xGD/90: {er_raw['xg_net_diff']:+.2f}"
    )
    for mcol in MIDFIELD_COLS:
        p = res["rapm"]["players"][mcol]
        xgd = p["xg_net_90"]
        xgf = p["xg_for_90"]
        print(
            f"RAPM {p['label']:18s} | xGF/90: {xgf['point']:+.3f} [{xgf['ci_95_low']:+.3f}, {xgf['ci_95_high']:+.3f}] (P>0={xgf['prob_positive']:.0%}) | "
            f"xGD/90: {xgd['point']:+.3f} [{xgd['ci_95_low']:+.3f}, {xgd['ci_95_high']:+.3f}] (P>0={xgd['prob_positive']:.0%})"
        )


if __name__ == "__main__":
    main()
