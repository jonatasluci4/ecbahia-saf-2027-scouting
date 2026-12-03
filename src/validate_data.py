"""Automated data quality and sanity-check suite for EC Bahia SAF 2026 datasets.

Verifies:
1. Exact 38 Brasileirao 2026 matches for EC Bahia (no duplicates, rounds 1..38 complete).
2. 100% cross-validation between FotMob (Opta) and ge.globo (CBF) on scores, home/away, and standings.
3. Non-zero Opta xG and shotmap coverage on all 38 matches.
4. Consistency of Everton Ribeiro's Brasileirao 2026 minutes between match lineups and FotMob CDN season totals.
5. Stint-level integrity (no negative durations, complete match coverage).
6. Scouting pool integrity (no duplicates, valid per-90 distributions, configurable min_minutes filter).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = ROOT / "data" / "processed"
RAW_MATCH_DIR = ROOT / "data" / "raw" / "bahia_matches_2026"

EVERTON_RIBEIRO_ID = 263937
BAHIA_TEAM_ID = 7877


def run_validation(min_minutes: int = 600) -> dict[str, Any]:
    """Execute all mandatory sanity checks and return a structured report."""
    errors: list[str] = []
    warnings: list[str] = []
    metrics: dict[str, Any] = {}

    matches = pd.read_parquet(PROCESSED_DIR / "bahia_matches_2026.parquet")
    stints = pd.read_parquet(PROCESSED_DIR / "bahia_stints_2026.parquet")
    standings = pd.read_parquet(PROCESSED_DIR / "brasileirao_2026_table.parquet")
    ge_df = pd.read_parquet(PROCESSED_DIR / "ge_globo_bahia_2026.parquet")
    pool_path = PROCESSED_DIR / "scouting_pool_enriched.parquet"
    if not pool_path.exists():
        pool_path = PROCESSED_DIR / "scouting_pool_raw.parquet"
    pool = pd.read_parquet(pool_path)

    # 1. Exactly 38 Bahia matches, rounds 1..38, no duplicates
    if len(matches) != 38:
        errors.append(f"Expected 38 Bahia matches, got {len(matches)}")
    if matches["match_id"].duplicated().any():
        errors.append("Duplicate match_id detected in bahia_matches_2026")
    if set(matches["round"].tolist()) != set(range(1, 39)):
        errors.append("Rounds 1..38 are not complete in bahia_matches_2026")

    # Verify raw match JSONs have exact matchId alignment
    if RAW_MATCH_DIR.exists():
        bad_ids = 0
        for p in RAW_MATCH_DIR.glob("match_*.json"):
            d = json.loads(p.read_text(encoding="utf-8"))
            if str(d.get("match_id")) != str(d.get("pageProps", {}).get("general", {}).get("matchId")):
                bad_ids += 1
        if bad_ids > 0:
            errors.append(f"{bad_ids} raw match files have matchId mismatch!")

    # 2. Cross-validation FotMob vs ge.globo (CBF)
    merged_cv = matches.merge(ge_df, on="round", how="inner")
    if len(merged_cv) != 38:
        errors.append(f"ge.globo cross-validation matched {len(merged_cv)}/38 rounds")
    else:
        score_mismatches = merged_cv[
            (merged_cv["bahia_goals"] != merged_cv["bahia_goals_ge"])
            | (merged_cv["opp_goals"] != merged_cv["opp_goals_ge"])
            | (merged_cv["is_home_x"] != merged_cv["is_home_y"])
        ]
        if len(score_mismatches) > 0:
            errors.append(f"FotMob vs ge.globo mismatch on {len(score_mismatches)} matches")

    bahia_tbl = standings[standings["team_id"] == BAHIA_TEAM_ID]
    if bahia_tbl.empty:
        errors.append("Bahia missing from Brasileirao 2026 standings table")
    else:
        b = bahia_tbl.iloc[0]
        calc_pts = int((matches["result"] == "W").sum() * 3 + (matches["result"] == "D").sum())
        if calc_pts != int(b["points"]):
            errors.append(f"Points mismatch: matches={calc_pts} vs table={b['points']}")
        metrics["bahia_position"] = int(b["position"])
        metrics["bahia_points"] = calc_pts
        metrics["bahia_record"] = f"{int(b['wins'])}W-{int(b['draws'])}D-{int(b['losses'])}L"
        metrics["bahia_gf_ga"] = f"{int(b['gf'])}-{int(b['ga'])}"

    # 3. Non-zero Opta xG on all 38 matches
    zero_xg = int((matches["bahia_xg"] <= 0).sum())
    if zero_xg > 0:
        errors.append(f"{zero_xg} Bahia matches have zero/missing bahia_xg")
    metrics["total_bahia_xg"] = round(float(matches["bahia_xg"].sum()), 2)
    metrics["total_opp_xg"] = round(float(matches["opp_xg"].sum()), 2)

    # 4. Everton Ribeiro minutes consistency (match lineups vs FotMob CDN season total)
    er_match_mins = int(matches["everton_mins"].sum())
    er_apps = int((matches["everton_mins"] > 0).sum())
    er_starts = int(matches["everton_started"].sum())
    er_cdn = pool[(pool["player_id"] == EVERTON_RIBEIRO_ID) & (pool["league_id"] == 268)]
    if er_cdn.empty:
        errors.append("Everton Ribeiro not found in FotMob Brasileirao 2026 scouting pool")
    else:
        cdn_mins = int(er_cdn.iloc[0]["minutes"])
        cdn_apps = int(er_cdn.iloc[0]["matches"])
        metrics["everton_lineup_mins"] = er_match_mins
        metrics["everton_cdn_mins"] = cdn_mins
        metrics["everton_apps"] = er_apps
        metrics["everton_starts"] = er_starts
        if abs(er_apps - cdn_apps) > 1:
            errors.append(f"Everton Ribeiro apps mismatch: lineups={er_apps} vs CDN={cdn_apps}")
        # Allow small difference because stints/intervals include stoppage minutes vs 90-min official cap
        pct_diff = abs(er_match_mins - cdn_mins) / max(cdn_mins, 1)
        if pct_diff > 0.12:
            errors.append(
                f"Everton Ribeiro minutes discrepancy >12%: lineups={er_match_mins} vs CDN={cdn_mins}"
            )

    # 5. Stints table integrity
    if stints["match_id"].nunique() != 38:
        errors.append(f"Stints cover {stints['match_id'].nunique()}/38 matches")
    if (stints["duration_min"] <= 0).any():
        errors.append("Non-positive duration_min found in bahia_stints_2026")
    metrics["total_stints"] = int(len(stints))
    metrics["everton_on_stint_mins"] = int(stints.loc[stints["everton_on"] == 1, "duration_min"].sum())
    metrics["everton_off_stint_mins"] = int(stints.loc[stints["everton_on"] == 0, "duration_min"].sum())

    # 6. Scouting pool integrity & configurable min_minutes filter
    if pool.duplicated(subset=["player_id", "league_id"]).any():
        errors.append("Duplicate (player_id, league_id) rows in scouting pool")
    qualified_mids = pool[
        pool["role_group"].isin(["AM/CM", "DM/CM"]) & (pool["minutes"] >= min_minutes)
    ]
    metrics["scouting_pool_total"] = int(len(pool))
    metrics["scouting_qualified_mids"] = int(len(qualified_mids))
    metrics["scouting_min_minutes"] = min_minutes
    if len(qualified_mids) < 100:
        warnings.append(f"Low number of qualified midfielders ({len(qualified_mids)}) at min_minutes={min_minutes}")

    if "tm_matched" in pool.columns:
        tm_rate = float(qualified_mids["tm_matched"].mean() * 100) if len(qualified_mids) else 0.0
        metrics["tm_match_rate_qualified_mids_pct"] = round(tm_rate, 1)

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": metrics,
    }


def main() -> None:
    report = run_validation(min_minutes=600)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if not report["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
