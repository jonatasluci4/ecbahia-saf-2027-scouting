"""Collect EC Bahia 2026 Brasileirao Serie A match, lineup, and shotmap data from FotMob.

All data is fetched from public FotMob pages (Opta-sourced) and saved to data/raw/
with explicit collection timestamps for full traceability.
"""

from __future__ import annotations

import gzip
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
MATCH_RAW_DIR = RAW_DIR / "bahia_matches_2026"
PROCESSED_DIR = ROOT / "data" / "processed"

BAHIA_TEAM_ID = 7877
SERIE_A_LEAGUE_ID = 268

# Key Bahia 2026 midfielders (FotMob player IDs)
KEY_PLAYERS: dict[str, int] = {
    "everton_ribeiro": 263937,
    "rodrigo_nestor": 1118194,
    "jean_lucas": 934675,
    "caio_alexandre": 1116234,
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Encoding": "gzip",
    "Accept-Language": "en-US,en;q=0.9",
}


def fetch_text(url: str, timeout: int = 20, retries: int = 3) -> str:
    """Fetch URL with gzip handling and polite retries."""
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = Request(url, headers=HEADERS)
            with urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                if raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                return raw.decode("utf-8", errors="ignore")
        except Exception as exc:
            last_err = exc
            time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def extract_next_data(html: str) -> dict[str, Any]:
    """Extract Next.js __NEXT_DATA__ JSON payload from FotMob HTML."""
    m = re.search(r"__NEXT_DATA__[^>]*>(.*?)</script>", html)
    if not m:
        raise ValueError("Could not locate __NEXT_DATA__ in FotMob page HTML")
    return json.loads(m.group(1))["props"]["pageProps"]


def collect_serie_a_overview(force: bool = False) -> dict[str, Any]:
    """Download or load cached FotMob Brasileirao Serie A 2026 overview."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / "fotmob_serie_a_2026.json"
    if out_path.exists() and not force:
        return json.loads(out_path.read_text(encoding="utf-8"))

    url = f"https://www.fotmob.com/leagues/{SERIE_A_LEAGUE_ID}/overview/serie-a"
    pp = extract_next_data(fetch_text(url))
    payload = {
        "source": "FotMob (Opta)",
        "url": url,
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "pageProps": pp,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return payload


def parse_standings(overview: dict[str, Any]) -> pd.DataFrame:
    """Parse final 20-team Brasileirao 2026 standings."""
    pp = overview["pageProps"]
    tables = pp.get("table", [])
    rows: list[dict[str, Any]] = []
    if tables:
        all_rows = tables[0].get("data", {}).get("table", {}).get("all", [])
        for r in all_rows:
            scores = str(r.get("scoresStr", "0-0")).split("-")
            gf = int(scores[0]) if len(scores) == 2 and scores[0].isdigit() else 0
            ga = int(scores[1]) if len(scores) == 2 and scores[1].isdigit() else 0
            rows.append(
                {
                    "position": int(r.get("idx", 0)),
                    "team_id": int(r.get("id", 0)),
                    "team_name": r.get("name", ""),
                    "short_name": r.get("shortName", ""),
                    "played": int(r.get("played", 0)),
                    "wins": int(r.get("wins", 0)),
                    "draws": int(r.get("draws", 0)),
                    "losses": int(r.get("losses", 0)),
                    "gf": gf,
                    "ga": ga,
                    "gd": int(r.get("goalConDiff", gf - ga)),
                    "points": int(r.get("pts", 0)),
                }
            )
    df = pd.DataFrame(rows).sort_values("position").reset_index(drop=True)
    return df


def _player_interval(player_obj: dict[str, Any], is_starter: bool, max_min: int = 90) -> tuple[int, int] | None:
    """Return (start_min, end_min) on pitch for a player in a match, or None if unused."""
    perf = player_obj.get("performance", {}) or {}
    sub_events = perf.get("substitutionEvents") or []
    events = perf.get("events") or []

    red_min: int | None = None
    for ev in events:
        if ev.get("type") in ("redCard", "yellowRedCard"):
            red_min = int(ev.get("time", max_min))

    if is_starter:
        start_m = 0
        end_m = max_min
        for se in sub_events:
            if se.get("type") == "subOut":
                end_m = min(end_m, int(se.get("time", max_min)))
        if red_min is not None:
            end_m = min(end_m, red_min)
        return (start_m, max(start_m, end_m))
    else:
        sub_in_min: int | None = None
        sub_out_min: int = max_min
        for se in sub_events:
            if se.get("type") == "subIn":
                sub_in_min = int(se.get("time", max_min))
            elif se.get("type") == "subOut":
                sub_out_min = min(sub_out_min, int(se.get("time", max_min)))
        if sub_in_min is None:
            return None
        if red_min is not None:
            sub_out_min = min(sub_out_min, red_min)
        # If subbed in at 90+, count at least 1 minute of stoppage time
        if sub_in_min >= sub_out_min:
            sub_out_min = sub_in_min + 1
        return (sub_in_min, sub_out_min)


def _extract_stat_pair(content: dict[str, Any], key: str) -> tuple[Any, Any]:
    """Find a [home, away] stat pair by key in content.stats."""
    stats_obj = content.get("stats") or {}
    periods_obj = stats_obj.get("Periods") or {}
    all_obj = periods_obj.get("All") or {}
    periods = all_obj.get("stats") or []
    for grp in periods:
        for item in grp.get("stats") or []:
            if item.get("key") == key:
                vals = item.get("stats")
                if isinstance(vals, list) and len(vals) == 2:
                    return vals[0], vals[1]
    return None, None


def _to_float(val: Any) -> float:
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().split(" ")[0].replace("%", "")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _extract_team_player_totals(content: dict[str, Any], team_id: int) -> dict[str, float]:
    """Aggregate match-level playerStats (chances created, big chances created) for Bahia."""
    pstats = content.get("playerStats") or {}
    chances_created = 0.0
    big_chances_created = 0.0
    accurate_opp_half = 0.0
    for _pid, pdata in pstats.items():
        if not isinstance(pdata, dict):
            continue
        if int(pdata.get("teamId", -1)) != team_id:
            continue
        for grp in pdata.get("stats", []):
            stats_dict = grp.get("stats", {})
            if isinstance(stats_dict, dict):
                for _label, sobj in stats_dict.items():
                    if not isinstance(sobj, dict):
                        continue
                    k = sobj.get("key", "")
                    stat = sobj.get("stat", {}) or {}
                    val = stat.get("value")
                    if k == "chances_created" and val is not None:
                        chances_created += float(val)
                    elif k == "big_chance_created" and val is not None:
                        big_chances_created += float(val)
                    elif k == "passes_into_final_third" and val is not None:
                        accurate_opp_half += float(val)
    return {
        "bahia_key_passes": chances_created,
        "bahia_big_chances_created": big_chances_created,
        "bahia_final_third_passes": accurate_opp_half,
    }


def collect_bahia_matches(overview: dict[str, Any], standings: pd.DataFrame, force: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fetch all 38 Bahia Brasileirao 2026 matches and produce match-level + stint-level tables."""
    MATCH_RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    fixtures = overview["pageProps"].get("fixtures", {}).get("allMatches", [])
    bahia_fixtures = [
        f
        for f in fixtures
        if str(f.get("home", {}).get("id")) == str(BAHIA_TEAM_ID)
        or str(f.get("away", {}).get("id")) == str(BAHIA_TEAM_ID)
    ]

    standings_map = standings.set_index("team_id").to_dict(orient="index")

    match_rows: list[dict[str, Any]] = []
    stint_rows: list[dict[str, Any]] = []

    for idx, fx in enumerate(bahia_fixtures, start=1):
        match_id = str(fx["id"])
        raw_file = MATCH_RAW_DIR / f"match_{match_id}.json"

        if raw_file.exists() and not force:
            payload = json.loads(raw_file.read_text(encoding="utf-8"))
            cached_mid = str(payload.get("pageProps", {}).get("general", {}).get("matchId", ""))
            if cached_mid != match_id:
                raw_file.unlink()
        if raw_file.exists() and not force:
            payload = json.loads(raw_file.read_text(encoding="utf-8"))
        else:
            full_url = f"https://www.fotmob.com/match/{match_id}"
            pp = extract_next_data(fetch_text(full_url))
            got_mid = str(pp.get("general", {}).get("matchId", ""))
            if got_mid != match_id:
                raise ValueError(f"Match ID mismatch: expected {match_id}, got {got_mid}")
            payload = {
                "source": "FotMob (Opta)",
                "url": full_url,
                "match_id": match_id,
                "round": int(fx.get("round", idx)),
                "collected_at_utc": datetime.now(timezone.utc).isoformat(),
                "pageProps": pp,
            }
            raw_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            time.sleep(0.25)

        pp = payload["pageProps"]
        content = pp.get("content", {})
        general = pp.get("general", {})
        home_id = int(general.get("homeTeam", {}).get("id", fx["home"]["id"]))
        away_id = int(general.get("awayTeam", {}).get("id", fx["away"]["id"]))
        is_home = home_id == BAHIA_TEAM_ID
        opp_id = away_id if is_home else home_id
        opp_name = (
            general.get("awayTeam", {}).get("name", fx["away"]["name"])
            if is_home
            else general.get("homeTeam", {}).get("name", fx["home"]["name"])
        )

        # Scores
        score_str = fx.get("status", {}).get("scoreStr", "0 - 0")
        parts = [int(x.strip()) for x in score_str.split("-")]
        bahia_goals = parts[0] if is_home else parts[1]
        opp_goals = parts[1] if is_home else parts[0]

        # Team stats
        xg_h, xg_a = _extract_stat_pair(content, "expected_goals")
        bc_h, bc_a = _extract_stat_pair(content, "big_chance")
        sh_h, sh_a = _extract_stat_pair(content, "total_shots")
        pos_h, pos_a = _extract_stat_pair(content, "BallPossesion")
        opp_half_h, opp_half_a = _extract_stat_pair(content, "opposition_half_passes")

        bahia_xg = _to_float(xg_h if is_home else xg_a)
        opp_xg = _to_float(xg_a if is_home else xg_h)
        bahia_bc = _to_float(bc_h if is_home else bc_a)
        opp_bc = _to_float(bc_a if is_home else bc_h)
        bahia_shots = _to_float(sh_h if is_home else sh_a)
        opp_shots = _to_float(sh_a if is_home else sh_h)
        bahia_poss = _to_float(pos_h if is_home else pos_a)
        bahia_opp_half_passes = _to_float(opp_half_h if is_home else opp_half_a)

        ptotals = _extract_team_player_totals(content, BAHIA_TEAM_ID)

        # Lineups & intervals for key players
        lineup = content.get("lineup", {})
        bahia_lu = lineup.get("homeTeam" if is_home else "awayTeam", {}) or {}
        starters = bahia_lu.get("starters", []) or []
        subs = bahia_lu.get("subs", []) or []

        # Determine effective match duration (at least 90, or max shot/sub minute up to 96)
        shots = (content.get("shotmap", {}) or {}).get("shots", []) or []
        max_shot_min = max((int(s.get("min", 90)) for s in shots), default=90)
        match_end = max(90, min(96, max_shot_min))

        intervals: dict[str, tuple[int, int] | None] = {k: None for k in KEY_PLAYERS}
        everton_started = False
        everton_rating: float | None = None
        for p in starters:
            pid = int(p.get("id", -1))
            for k, target_id in KEY_PLAYERS.items():
                if pid == target_id:
                    intervals[k] = _player_interval(p, True, max_min=match_end)
                    if k == "everton_ribeiro":
                        everton_started = True
                        everton_rating = (p.get("performance", {}) or {}).get("rating")
        for p in subs:
            pid = int(p.get("id", -1))
            for k, target_id in KEY_PLAYERS.items():
                if pid == target_id:
                    intervals[k] = _player_interval(p, False, max_min=match_end)
                    if k == "everton_ribeiro" and intervals[k] is not None:
                        everton_rating = (p.get("performance", {}) or {}).get("rating")

        def _mins(iv: tuple[int, int] | None) -> int:
            return 0 if iv is None else max(0, iv[1] - iv[0])

        opp_info = standings_map.get(opp_id, {})
        opp_points = int(opp_info.get("points", 45))
        opp_gd = int(opp_info.get("gd", 0))
        opp_pos = int(opp_info.get("position", 10))

        match_rows.append(
            {
                "match_id": match_id,
                "round": int(fx.get("round", idx)),
                "utc_time": fx.get("status", {}).get("utcTime", ""),
                "is_home": is_home,
                "opponent_id": opp_id,
                "opponent_name": opp_name,
                "opponent_final_pos": opp_pos,
                "opponent_final_pts": opp_points,
                "opponent_final_gd": opp_gd,
                "bahia_goals": bahia_goals,
                "opp_goals": opp_goals,
                "result": "W" if bahia_goals > opp_goals else ("D" if bahia_goals == opp_goals else "L"),
                "bahia_xg": bahia_xg,
                "opp_xg": opp_xg,
                "xg_diff": bahia_xg - opp_xg,
                "bahia_big_chances": bahia_bc,
                "opp_big_chances": opp_bc,
                "bahia_shots": bahia_shots,
                "opp_shots": opp_shots,
                "bahia_possession": bahia_poss,
                "bahia_opp_half_passes": bahia_opp_half_passes,
                "bahia_key_passes": ptotals["bahia_key_passes"],
                "bahia_big_chances_created": ptotals["bahia_big_chances_created"],
                "match_duration": match_end,
                "everton_started": everton_started,
                "everton_mins": _mins(intervals["everton_ribeiro"]),
                "everton_rating": float(everton_rating) if everton_rating is not None else None,
                "nestor_mins": _mins(intervals["rodrigo_nestor"]),
                "jean_lucas_mins": _mins(intervals["jean_lucas"]),
                "caio_mins": _mins(intervals["caio_alexandre"]),
            }
        )

        # Build exact minute-by-minute stints split by key-player sub boundaries & goal events
        boundaries = {0, match_end}
        for iv in intervals.values():
            if iv is not None:
                boundaries.add(max(0, min(match_end, iv[0])))
                boundaries.add(max(0, min(match_end, iv[1])))

        # Track goals over time for game state
        goal_events: list[tuple[int, int]] = []  # (minute, +1 for Bahia / -1 for Opp)
        for s in shots:
            if s.get("eventType") == "Goal":
                m_shot = max(0, min(match_end, int(s.get("min", 0))))
                is_own = bool(s.get("isOwnGoal", False))
                s_team = int(s.get("teamId", -1))
                # In FotMob shotmap, teamId on own goal is the conceding or scoring team; handle cleanly:
                # FotMob sets teamId to the team that benefits from the goal if not own goal,
                # and for own goals teamId is the shooting team (conceding team).
                if is_own:
                    delta = -1 if s_team == BAHIA_TEAM_ID else 1
                else:
                    delta = 1 if s_team == BAHIA_TEAM_ID else -1
                goal_events.append((m_shot, delta))
                boundaries.add(m_shot)

        sorted_bounds = sorted(boundaries)
        for b_idx in range(len(sorted_bounds) - 1):
            t0, t1 = sorted_bounds[b_idx], sorted_bounds[b_idx + 1]
            dur = t1 - t0
            if dur <= 0:
                continue
            mid = (t0 + t1) / 2.0

            def _is_on(iv: tuple[int, int] | None) -> int:
                return int(iv is not None and iv[0] <= mid <= iv[1])

            # Score diff entering this stint (goals strictly before t0, or at t0)
            score_diff = sum(d for gm, d in goal_events if gm <= t0)
            game_state = "leading" if score_diff > 0 else ("trailing" if score_diff < 0 else "drawing")

            # Shots inside (t0, t1] (or [0, t1] for first stint)
            stint_bahia_xg = 0.0
            stint_opp_xg = 0.0
            stint_bahia_shots = 0
            stint_opp_shots = 0
            stint_bahia_bc_shots = 0
            stint_bahia_goals = 0
            stint_opp_goals = 0

            for s in shots:
                sm = int(s.get("min", 0))
                in_stint = (t0 <= sm <= t1) if b_idx == 0 else (t0 < sm <= t1)
                if not in_stint:
                    continue
                xg_val = float(s.get("expectedGoals") or 0.0)
                s_team = int(s.get("teamId", -1))
                is_own = bool(s.get("isOwnGoal", False))
                if s_team == BAHIA_TEAM_ID and not is_own:
                    stint_bahia_xg += xg_val
                    stint_bahia_shots += 1
                    if xg_val >= 0.30:
                        stint_bahia_bc_shots += 1
                    if s.get("eventType") == "Goal":
                        stint_bahia_goals += 1
                elif s_team != BAHIA_TEAM_ID and not is_own:
                    stint_opp_xg += xg_val
                    stint_opp_shots += 1
                    if s.get("eventType") == "Goal":
                        stint_opp_goals += 1
                elif is_own and s.get("eventType") == "Goal":
                    if s_team == BAHIA_TEAM_ID:
                        stint_opp_goals += 1
                    else:
                        stint_bahia_goals += 1

            stint_rows.append(
                {
                    "match_id": match_id,
                    "round": int(fx.get("round", idx)),
                    "t_start": t0,
                    "t_end": t1,
                    "duration_min": dur,
                    "is_home": int(is_home),
                    "opponent_id": opp_id,
                    "opponent_name": opp_name,
                    "opponent_final_pts": opp_points,
                    "opponent_final_gd": opp_gd,
                    "game_state": game_state,
                    "score_diff_start": score_diff,
                    "everton_on": _is_on(intervals["everton_ribeiro"]),
                    "nestor_on": _is_on(intervals["rodrigo_nestor"]),
                    "jean_lucas_on": _is_on(intervals["jean_lucas"]),
                    "caio_on": _is_on(intervals["caio_alexandre"]),
                    "bahia_xg": stint_bahia_xg,
                    "opp_xg": stint_opp_xg,
                    "bahia_shots": stint_bahia_shots,
                    "opp_shots": stint_opp_shots,
                    "bahia_high_xg_shots": stint_bahia_bc_shots,
                    "bahia_goals": stint_bahia_goals,
                    "opp_goals": stint_opp_goals,
                }
            )

    matches_df = pd.DataFrame(match_rows).sort_values("round").reset_index(drop=True)
    stints_df = pd.DataFrame(stint_rows).sort_values(["round", "t_start"]).reset_index(drop=True)

    standings.to_parquet(PROCESSED_DIR / "brasileirao_2026_table.parquet", index=False)
    matches_df.to_parquet(PROCESSED_DIR / "bahia_matches_2026.parquet", index=False)
    stints_df.to_parquet(PROCESSED_DIR / "bahia_stints_2026.parquet", index=False)
    return matches_df, stints_df


def main() -> None:
    overview = collect_serie_a_overview()
    standings = parse_standings(overview)
    matches_df, stints_df = collect_bahia_matches(overview, standings)
    print(f"Standings saved: {len(standings)} teams")
    bahia_row = standings[standings["team_id"] == BAHIA_TEAM_ID].iloc[0]
    print(
        f"Bahia 2026: {bahia_row['position']}th | {bahia_row['points']} pts | "
        f"{bahia_row['wins']}W-{bahia_row['draws']}D-{bahia_row['losses']}L | "
        f"GF={bahia_row['gf']} GA={bahia_row['ga']}"
    )
    print(f"Bahia matches collected: {len(matches_df)}")
    print(f"Bahia stints built: {len(stints_df)} | total mins={stints_df['duration_min'].sum()}")
    print(
        f"Everton Ribeiro Brasileirao 2026: "
        f"{(matches_df['everton_mins'] > 0).sum()} apps, "
        f"{matches_df['everton_started'].sum()} starts, "
        f"{matches_df['everton_mins'].sum()} mins"
    )


if __name__ == "__main__":
    main()
