"""Unit & sanity tests for Modules A (On/Off RAPM), B (Tactical Clustering), and C (CFG Scoring)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.models.cfg_asset_scoring import assign_cfg_shelves, compute_cfg_scores, score_age_curve

PROCESSED_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"


def test_module_a_on_off_results_integrity() -> None:
    res = json.loads((PROCESSED_DIR / "on_off_results.json").read_text(encoding="utf-8"))
    er = res["rapm"]["players"]["everton_on"]
    assert res["rapm"]["n_bootstrap"] >= 1000
    for metric in ("xg_for_90", "xg_against_90", "xg_net_90"):
        m = er[metric]
        assert m["ci_95_low"] <= m["ci_95_high"]
        assert 0.0 <= m["prob_positive"] <= 1.0

    # Football sanity on controls: home advantage > 0, stronger opponent pts < 0
    ctrl = res["rapm"]["controls_xg_net_90"]
    assert ctrl["is_home"] > 0.0
    assert ctrl["opp_pts_z"] < 0.0


def test_module_b_tactical_clustering_integrity() -> None:
    df = pd.read_parquet(PROCESSED_DIR / "tactical_profiles_2026.parquet")
    meta = json.loads((PROCESSED_DIR / "tactical_clustering_meta.json").read_text(encoding="utf-8"))

    assert len(df) >= 500
    assert not df[["umap_1", "umap_2", "cluster_id", "tactical_similarity_score"]].isna().any().any()
    assert meta["selected_k"] in (3, 4, 5, 6)

    er = df[(df["player_id"] == 263937) & (df["league_id"] == 268)]
    assert len(er) == 1
    assert float(er.iloc[0]["tactical_similarity_score"]) == 100.0


def test_module_c_cfg_shortlist_and_weights() -> None:
    df = pd.read_parquet(PROCESSED_DIR / "cfg_shortlist_2027.parquet")
    shelves = {
        "Prateleira 1: Titular Pronto (2027)",
        "Prateleira 2: Aposta Sub-23 (Revenda CFG)",
        "Prateleira 3: Oportunidade / Rede CFG",
    }
    for s in shelves:
        assert (df["cfg_shelf"] == s).sum() >= 5, f"Shelf {s} has too few candidates"

    # Age curve edge cases
    assert score_age_curve(22) == 100.0
    assert score_age_curve(24) == 100.0
    assert score_age_curve(30) < score_age_curve(24)
    assert score_age_curve(float("nan")) == 45.0

    # Custom weights recomputation stays bounded in [0, 100]
    reweighted = compute_cfg_scores(df.head(50), w_similarity=0.70, w_age=0.20, w_cost=0.10)
    assert reweighted["cfg_recruitment_score"].between(0.0, 100.0).all()

    # Zero-weights edge case must not produce NaN
    zero_w = compute_cfg_scores(df.head(10), w_similarity=0.0, w_age=0.0, w_cost=0.0)
    assert not zero_w["cfg_recruitment_score"].isna().any()

    # Every candidate in the 3 actionable shelves must be TM-verified and Sub-26 (<= 26)
    actionable = df[df["cfg_shelf"].isin(shelves)]
    assert actionable["tm_matched"].fillna(False).all(), "Unmatched TM player leaked into actionable CFG shelf!"
    assert (actionable["age"] <= 26).all(), "Player aged >26 leaked into Sub-26 CFG shelf!"

    # Explicit unit check on assign_cfg_shelves rejecting unmatched / >26 / >€12M
    synthetic = pd.DataFrame(
        [
            {"team_id": 1, "tm_matched": False, "age": float("nan"), "market_value_eur_m": float("nan"), "contract_months_left": float("nan"), "is_cfg_network": False, "country": "BRA", "minutes": 1500},
            {"team_id": 2, "tm_matched": True, "age": 27.0, "market_value_eur_m": 3.0, "contract_months_left": 24.0, "is_cfg_network": False, "country": "BRA", "minutes": 1500},
            {"team_id": 3, "tm_matched": True, "age": 22.0, "market_value_eur_m": 15.0, "contract_months_left": 24.0, "is_cfg_network": False, "country": "BRA", "minutes": 1500},
        ]
    )
    assigned = assign_cfg_shelves(synthetic)["cfg_shelf"].tolist()
    assert assigned == [
        "Monitoramento Complementar",
        "Fora do Alvo Etário (>26)",
        "Fora do Orçamento (>€12M)",
    ]
