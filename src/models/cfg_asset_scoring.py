"""Module C: CFG Asset Management & Fit-to-Cost Recruitment Scoring (2027 Window).

Integrates Tactical Similarity (Module B) with real 2026 Transfermarkt asset data
(age, market value in EUR, contract expiry, CFG network links) to build a
transparent, re-weightable CFG Recruitment Score and 3 actionable scouting shelves.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed"
BAHIA_TEAM_ID = 7877


def score_age_curve(age: float | None) -> float:
    """CFG resale-value age curve (0-100): peaks at 20-24, drops smoothly after 25."""
    if age is None or pd.isna(age):
        return 45.0
    a = float(age)
    if 20.0 <= a <= 24.0:
        return 100.0
    if a == 19.0:
        return 92.0
    if a < 19.0:
        return max(75.0, 92.0 - (19.0 - a) * 6.0)
    if a == 25.0:
        return 86.0
    if a == 26.0:
        return 72.0
    if a == 27.0:
        return 56.0
    if a == 28.0:
        return 40.0
    return max(10.0, 40.0 - (a - 28.0) * 6.0)


def score_cost_efficiency(
    market_value_m: float | None,
    contract_months_left: float | None,
    is_cfg_network: bool = False,
) -> float:
    """Cost & contractual opportunity score (0-100) tailored to EC Bahia SAF 2027 budget."""
    # Market value accessibility component (0-70 pts)
    if market_value_m is None or pd.isna(market_value_m):
        mv_pts = 38.0
    else:
        mv = float(market_value_m)
        if mv <= 1.5:
            mv_pts = 70.0
        elif mv <= 3.5:
            mv_pts = 66.0 - (mv - 1.5) * 4.0  # 66 -> 58
        elif mv <= 6.0:
            mv_pts = 58.0 - (mv - 3.5) * 6.0  # 58 -> 43
        elif mv <= 10.0:
            mv_pts = 43.0 - (mv - 6.0) * 5.0  # 43 -> 23
        elif mv <= 15.0:
            mv_pts = 23.0 - (mv - 10.0) * 3.0  # 23 -> 8
        else:
            mv_pts = 4.0

    # Contractual leverage component (0-22 pts)
    if contract_months_left is None or pd.isna(contract_months_left):
        contract_pts = 6.0
    else:
        cm = float(contract_months_left)
        if cm <= 6.0:
            contract_pts = 22.0   # Pre-contract / expiring immediately
        elif cm <= 12.5:
            contract_pts = 18.0   # Final year of contract (<= 12 months)
        elif cm <= 24.0:
            contract_pts = 11.0
        else:
            contract_pts = 5.0

    # CFG network synergy bonus (0-12 pts, capped at 100 total)
    cfg_pts = 12.0 if bool(is_cfg_network) else 0.0
    return round(min(100.0, mv_pts + contract_pts + cfg_pts), 2)


def compute_cfg_scores(
    df: pd.DataFrame,
    w_similarity: float = 0.50,
    w_age: float = 0.25,
    w_cost: float = 0.25,
) -> pd.DataFrame:
    """Compute transparent CFG Recruitment Score (0-100) with customizable weights."""
    out = df.copy()
    total_w = max(w_similarity + w_age + w_cost, 1e-6)
    ws, wa, wc = w_similarity / total_w, w_age / total_w, w_cost / total_w

    # Mild league competitive tier adjustment (keeps tactical fit dominant while respecting league strength)
    tier_factor = 0.88 + 0.12 * out["tier_weight"].fillna(0.88)
    out["similarity_tier_adj"] = np.round(out["tactical_similarity_score"] * tier_factor, 2)
    out["age_curve_score"] = out["age"].apply(score_age_curve)
    out["cost_efficiency_score"] = [
        score_cost_efficiency(mv, cm, cfg)
        for mv, cm, cfg in zip(
            out["market_value_eur_m"],
            out["contract_months_left"],
            out["is_cfg_network"],
        )
    ]
    out["cfg_recruitment_score"] = np.round(
        ws * out["similarity_tier_adj"] + wa * out["age_curve_score"] + wc * out["cost_efficiency_score"],
        2,
    )
    return out


def assign_cfg_shelves(df: pd.DataFrame) -> pd.DataFrame:
    """Classify actionable external candidates into 3 CFG Recruitment Shelves."""
    out = df.copy()

    def _shelf(row: pd.Series) -> str:
        if int(row["team_id"]) == BAHIA_TEAM_ID:
            return "Elenco Atual (Bahia SAF)"
        age = row.get("age")
        mv = row.get("market_value_eur_m")
        cm = row.get("contract_months_left")
        is_cfg = bool(row.get("is_cfg_network", False))
        country = str(row.get("country", ""))
        mins = int(row.get("minutes", 0))

        # Require verified Transfermarkt profile & age for actionable CFG shelves
        if not bool(row.get("tm_matched", False)) or pd.isna(age):
            return "Monitoramento Complementar"

        # Unreachable or too old for primary CFG Sub-26 shortlist
        if float(age) > 26:
            return "Fora do Alvo Etário (>26)"
        if pd.notna(mv) and float(mv) > 12.0:
            return "Fora do Orçamento (>€12M)"

        # Shelf 3: Market Opportunity (<= 12.5 months contract) or CFG Network (e.g. Bolivar)
        if is_cfg or (pd.notna(cm) and float(cm) <= 12.5):
            return "Prateleira 3: Oportunidade / Rede CFG"

        # Shelf 2: Sub-23 High Resale Potential
        if pd.notna(age) and float(age) <= 23 and (pd.isna(mv) or float(mv) <= 7.0):
            return "Prateleira 2: Aposta Sub-23 (Revenda CFG)"

        # Shelf 1: Plug-and-Play Starter (Brazil Serie A / Argentina, proven minutes, <= €10M)
        if country in ("BRA", "ARG") and mins >= 850 and (pd.isna(mv) or float(mv) <= 10.0):
            return "Prateleira 1: Titular Pronto (2027)"

        return "Monitoramento Complementar"

    out["cfg_shelf"] = out.apply(_shelf, axis=1)
    return out


def build_cfg_shortlist() -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run Module C scoring and build the 3-shelf executive shortlist."""
    profiles = pd.read_parquet(PROCESSED_DIR / "tactical_profiles_2026.parquet")
    scored = compute_cfg_scores(profiles, w_similarity=0.50, w_age=0.25, w_cost=0.25)
    scored = assign_cfg_shelves(scored)
    scored.to_parquet(PROCESSED_DIR / "cfg_shortlist_2027.parquet", index=False)

    # Build clean Top-5 per actionable shelf (require TM match + age <= 26 for top recommendations)
    ext = scored[
        (scored["team_id"] != BAHIA_TEAM_ID)
        & (scored["tm_matched"].fillna(False))
        & (scored["minutes"] >= 600)
        & (scored["tactical_similarity_score"] >= 55.0)
    ].copy()

    shelves = [
        "Prateleira 1: Titular Pronto (2027)",
        "Prateleira 2: Aposta Sub-23 (Revenda CFG)",
        "Prateleira 3: Oportunidade / Rede CFG",
    ]
    summary: dict[str, Any] = {"shelves": {}, "top_overall": []}
    cols_show = [
        "player_id",
        "player_name",
        "team_name",
        "league_name",
        "country",
        "age",
        "preferred_foot",
        "tm_position",
        "minutes",
        "market_value_eur_m",
        "contract_until",
        "contract_months_left",
        "is_cfg_network",
        "archetype",
        "tactical_similarity_score",
        "age_curve_score",
        "cost_efficiency_score",
        "cfg_recruitment_score",
        "cfg_shelf",
        "xa_per_90",
        "key_passes_per_90",
        "line_breaking_passes_per_90",
        "accurate_passes_per_90",
        "dribbles_per_90",
        "def_actions_per_90",
    ]

    for sh in shelves:
        sub = ext[ext["cfg_shelf"] == sh].sort_values("cfg_recruitment_score", ascending=False).head(6)
        summary["shelves"][sh] = sub[cols_show].to_dict(orient="records")

    top_all = (
        ext[ext["cfg_shelf"].isin(shelves)]
        .sort_values("cfg_recruitment_score", ascending=False)
        .head(15)
    )
    summary["top_overall"] = top_all[cols_show].to_dict(orient="records")

    (PROCESSED_DIR / "cfg_shortlist_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8"
    )
    return scored, summary


def main() -> None:
    _scored, summary = build_cfg_shortlist()
    print("=== MODULE C: CFG 2027 RECRUITMENT SHORTLIST (3 SHELVES) ===")
    for shelf, rows in summary["shelves"].items():
        print(f"\n--- {shelf} ---")
        for r in rows[:5]:
            mv = f"€{r['market_value_eur_m']:.2f}M" if pd.notna(r["market_value_eur_m"]) else "N/A"
            age = int(r["age"]) if pd.notna(r["age"]) else "?"
            ct = r["contract_until"] or "N/A"
            print(
                f"  {r['player_name']:22s} | {r['team_name']:18s} ({r['country']}) | "
                f"Age={age} | MV={mv:7s} | Ctr={ct:10s} | Sim={r['tactical_similarity_score']:5.1f} | "
                f"CFG={r['cfg_recruitment_score']:5.1f} | {r['archetype']}"
            )


if __name__ == "__main__":
    main()
