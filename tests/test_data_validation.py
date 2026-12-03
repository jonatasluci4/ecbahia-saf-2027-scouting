"""Pytest sanity & unit tests for EC Bahia SAF 2026 data pipeline."""

from __future__ import annotations

import pandas as pd

from src.validate_data import PROCESSED_DIR, run_validation


def test_data_validation_passes() -> None:
    report = run_validation(min_minutes=600)
    assert report["passed"], f"Validation failed: {report['errors']}"
    assert report["metrics"]["bahia_points"] == 60
    assert report["metrics"]["bahia_position"] == 5
    assert report["metrics"]["scouting_qualified_mids"] >= 100


def test_no_duplicate_players_or_matches() -> None:
    matches = pd.read_parquet(PROCESSED_DIR / "bahia_matches_2026.parquet")
    assert len(matches) == 38
    assert not matches["match_id"].duplicated().any()
    assert not matches["round"].duplicated().any()

    pool = pd.read_parquet(PROCESSED_DIR / "scouting_pool_enriched.parquet")
    assert not pool.duplicated(subset=["player_id", "league_id"]).any()


def test_stints_have_both_on_and_off_everton() -> None:
    stints = pd.read_parquet(PROCESSED_DIR / "bahia_stints_2026.parquet")
    on_mins = stints.loc[stints["everton_on"] == 1, "duration_min"].sum()
    off_mins = stints.loc[stints["everton_on"] == 0, "duration_min"].sum()
    assert on_mins > 400
    assert off_mins > 1000
