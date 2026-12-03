"""Collect 2026 Opta player statistics from FotMob CDN across South American leagues
and CFG-linked competitions for tactical clustering and succession scouting.

Leagues collected (all Opta-powered in 2026):
- Brazil Serie A (268)
- Argentina Liga Profesional (112)
- Colombia Primera A (274)
- Chile Liga de Primera (273)
- Bolivia Primera Division (144) [includes Club Bolivar - CFG Partner Club]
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

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_STATS_DIR = ROOT / "data" / "raw" / "fotmob_stats"
PROCESSED_DIR = ROOT / "data" / "processed"

LEAGUES: list[dict[str, Any]] = [
    {"league_id": 268, "league_name": "Brasileirão Série A", "country": "BRA", "tier_weight": 1.00},
    {"league_id": 112, "league_name": "Argentina Liga Profesional", "country": "ARG", "tier_weight": 0.96},
    {"league_id": 274, "league_name": "Colombia Primera A", "country": "COL", "tier_weight": 0.90},
    {"league_id": 273, "league_name": "Chile Liga de Primera", "country": "CHI", "tier_weight": 0.88},
    {"league_id": 144, "league_name": "Bolivia Primera División", "country": "BOL", "tier_weight": 0.82},
]

# Core Opta stat slugs on FotMob CDN
STAT_SLUGS: list[str] = [
    "mins_played",
    "rating",
    "goals",
    "goal_assist",
    "expected_goals_per_90",
    "expected_assists_per_90",
    "expected_goals",
    "expected_assists",
    "total_att_assist",       # Chances created (key passes, total)
    "big_chance_created",     # Big chances created (total)
    "accurate_pass",          # Accurate passes/90 (SubStatValue = pass accuracy %)
    "accurate_long_balls",    # Accurate long balls/90
    "lbp_total",              # Line-breaking passes/90
    "won_contest",            # Successful dribbles/90
    "touches_in_opp_box",     # Touches in opposition box/90
    "total_scoring_att",      # Shots/90
    "total_tackle",           # Tackles/90
    "interception",           # Interceptions/90
    "ball_recovery",          # Recoveries/90
    "poss_won_att_3rd",       # Possession won in final 3rd/90
    "defensive_contributions",
]

# Known CFG clubs & partner clubs in South America / Global
CFG_CLUB_KEYWORDS: tuple[str, ...] = (
    "bahia",
    "bolivar",
    "bolívar",
    "montevideo city torque",
    "torque",
    "girona",
    "new york city",
    "nycfc",
    "troyes",
    "palermo",
    "lommel",
    "melbourne city",
    "manchester city",
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Encoding": "gzip",
}


def fetch_text(url: str, timeout: int = 20, retries: int = 3) -> str:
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
            time.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"Failed to fetch {url}: {last_err}")


def discover_stat_urls(league_id: int) -> tuple[str, dict[str, str]]:
    """Discover the current 2026 season label and CDN stat URLs for a FotMob league."""
    html = fetch_text(f"https://www.fotmob.com/leagues/{league_id}/overview/league")
    m = re.search(r"__NEXT_DATA__[^>]*>(.*?)</script>", html)
    if not m:
        raise ValueError(f"No __NEXT_DATA__ for league {league_id}")
    pp = json.loads(m.group(1))["props"]["pageProps"]
    season = str(pp.get("details", {}).get("selectedSeason", "2026"))
    url_map: dict[str, str] = {}
    for p in pp.get("stats", {}).get("players", []):
        u = p.get("fetchAllUrl") or ""
        if u:
            slug = u.rsplit("/", 1)[-1].replace(".json", "")
            url_map[slug] = u
    return season, url_map


def collect_league_stats(league_cfg: dict[str, Any], force: bool = False) -> pd.DataFrame:
    """Collect and merge all player stats for a single FotMob league."""
    lid = league_cfg["league_id"]
    RAW_STATS_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = RAW_STATS_DIR / f"league_{lid}_2026.json"

    if cache_path.exists() and not force:
        payload = json.loads(cache_path.read_text(encoding="utf-8"))
        stat_tables = payload["stats"]
        season = payload["season"]
    else:
        season, url_map = discover_stat_urls(lid)
        stat_tables: dict[str, list[dict[str, Any]]] = {}
        for slug in STAT_SLUGS:
            u = url_map.get(slug)
            if not u:
                continue
            try:
                raw_json = json.loads(fetch_text(u))
                top_lists = raw_json.get("TopLists", [])
                if top_lists and top_lists[0].get("StatList"):
                    stat_tables[slug] = top_lists[0]["StatList"]
            except Exception as exc:
                print(f"  [warn] league {lid} slug {slug} skipped: {exc}")
            time.sleep(0.12)

        payload = {
            "source": "FotMob CDN (Opta)",
            "league_id": lid,
            "league_name": league_cfg["league_name"],
            "country": league_cfg["country"],
            "season": season,
            "collected_at_utc": datetime.now(timezone.utc).isoformat(),
            "stats": stat_tables,
        }
        cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    # Merge all stats by player_id
    players: dict[int, dict[str, Any]] = {}
    for slug, entries in stat_tables.items():
        for e in entries:
            pid = int(e.get("ParticiantId", e.get("ParticipantId", -1)))
            if pid <= 0:
                continue
            if pid not in players:
                team_name = str(e.get("TeamName", ""))
                players[pid] = {
                    "player_id": pid,
                    "player_name": str(e.get("ParticipantName", "")),
                    "team_id": int(e.get("TeamId", 0)),
                    "team_name": team_name,
                    "league_id": lid,
                    "league_name": league_cfg["league_name"],
                    "country": league_cfg["country"],
                    "season": season,
                    "tier_weight": league_cfg["tier_weight"],
                    "is_cfg_network": any(kw in team_name.lower() for kw in CFG_CLUB_KEYWORDS),
                    "positions_raw": json.dumps(e.get("Positions") or []),
                    "minutes": int(e.get("MinutesPlayed", 0) or 0),
                    "matches": int(e.get("MatchesPlayed", 0) or 0),
                }
            else:
                # Keep maximum minutes observed across tables
                players[pid]["minutes"] = max(players[pid]["minutes"], int(e.get("MinutesPlayed", 0) or 0))
                players[pid]["matches"] = max(players[pid]["matches"], int(e.get("MatchesPlayed", 0) or 0))
                if players[pid]["positions_raw"] == "[]" and e.get("Positions"):
                    players[pid]["positions_raw"] = json.dumps(e.get("Positions"))

            val = e.get("StatValue")
            sub = e.get("SubStatValue")
            if val is not None:
                players[pid][f"stat_{slug}"] = float(val)
            if slug == "accurate_pass" and sub is not None:
                players[pid]["pass_accuracy_pct"] = float(sub)

    df = pd.DataFrame(list(players.values()))
    if df.empty:
        return df

    # Derive clean per-90 features
    mins = df["minutes"].replace(0, np.nan)
    nineties = mins / 90.0

    def _col(name: str) -> pd.Series:
        return df[name] if name in df.columns else pd.Series(0.0, index=df.index)

    df["rating"] = _col("stat_rating")
    df["goals"] = _col("stat_goals").fillna(0.0)
    df["assists"] = _col("stat_goal_assist").fillna(0.0)
    df["xg_per_90"] = _col("stat_expected_goals_per_90").fillna(_col("stat_expected_goals").fillna(0.0) / nineties)
    df["xa_per_90"] = _col("stat_expected_assists_per_90").fillna(_col("stat_expected_assists").fillna(0.0) / nineties)
    df["key_passes_total"] = _col("stat_total_att_assist").fillna(0.0)
    df["key_passes_per_90"] = (df["key_passes_total"] / nineties).fillna(0.0)
    df["big_chances_created_total"] = _col("stat_big_chance_created").fillna(0.0)
    df["big_chances_created_per_90"] = (df["big_chances_created_total"] / nineties).fillna(0.0)
    df["accurate_passes_per_90"] = _col("stat_accurate_pass").fillna(0.0)
    if "pass_accuracy_pct" not in df.columns:
        df["pass_accuracy_pct"] = np.nan
    df["long_balls_per_90"] = _col("stat_accurate_long_balls").fillna(0.0)
    df["line_breaking_passes_per_90"] = _col("stat_lbp_total").fillna(0.0)
    df["dribbles_per_90"] = _col("stat_won_contest").fillna(0.0)
    df["touches_opp_box_per_90"] = _col("stat_touches_in_opp_box").fillna(0.0)
    df["shots_per_90"] = _col("stat_total_scoring_att").fillna(0.0)
    df["tackles_per_90"] = _col("stat_total_tackle").fillna(0.0)
    df["interceptions_per_90"] = _col("stat_interception").fillna(0.0)
    df["recoveries_per_90"] = _col("stat_ball_recovery").fillna(0.0)
    df["poss_won_final3rd_per_90"] = _col("stat_poss_won_att_3rd").fillna(0.0)
    df["def_actions_per_90"] = (
        df["tackles_per_90"] + df["interceptions_per_90"] + df["recoveries_per_90"]
    )

    # Identify midfielders / attacking midfielders / interior creators via FotMob position codes
    # FotMob position codes:
    # 11=GK, 31-39=DEF, 51-59=WB/DM, 61-69=DM/CM, 71-79=CM/AM/LM/RM, 81-89=AM/Winger, 91-115=FW/ST
    def _classify_role(pos_json: str) -> str:
        try:
            codes = [int(x) for x in json.loads(pos_json)]
        except Exception:
            codes = []
        if not codes:
            return "Unknown"
        primary = codes[0]
        if primary == 11:
            return "GK"
        if 30 <= primary <= 39:
            return "DEF"
        if 50 <= primary <= 89:
            # Distinguish pure wingbacks (51, 59) vs midfielders/interiors/playmakers (61-89)
            if primary in (51, 59):
                return "WB"
            if 70 <= primary <= 89:
                return "AM/CM"
            return "DM/CM"
        return "FW"

    df["role_group"] = df["positions_raw"].apply(_classify_role)
    return df


def collect_all_leagues(force: bool = False) -> pd.DataFrame:
    """Collect all configured South American + CFG leagues and save unified parquet."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    frames: list[pd.DataFrame] = []
    for cfg in LEAGUES:
        print(f"Collecting FotMob 2026 stats: {cfg['league_name']} (id={cfg['league_id']})...")
        df_l = collect_league_stats(cfg, force=force)
        print(f"  -> {len(df_l)} players | CFG players: {df_l['is_cfg_network'].sum()}")
        frames.append(df_l)

    full = pd.concat(frames, ignore_index=True)
    # Keep clean subset of columns
    keep_cols = [
        "player_id",
        "player_name",
        "team_id",
        "team_name",
        "league_id",
        "league_name",
        "country",
        "season",
        "tier_weight",
        "is_cfg_network",
        "positions_raw",
        "role_group",
        "minutes",
        "matches",
        "rating",
        "goals",
        "assists",
        "xg_per_90",
        "xa_per_90",
        "key_passes_total",
        "key_passes_per_90",
        "big_chances_created_total",
        "big_chances_created_per_90",
        "accurate_passes_per_90",
        "pass_accuracy_pct",
        "long_balls_per_90",
        "line_breaking_passes_per_90",
        "dribbles_per_90",
        "touches_opp_box_per_90",
        "shots_per_90",
        "tackles_per_90",
        "interceptions_per_90",
        "recoveries_per_90",
        "poss_won_final3rd_per_90",
        "def_actions_per_90",
    ]
    full = full[keep_cols]
    out_path = PROCESSED_DIR / "scouting_pool_raw.parquet"
    full.to_parquet(out_path, index=False)
    print(f"Saved unified scouting pool: {len(full)} rows -> {out_path}")
    return full


if __name__ == "__main__":
    collect_all_leagues()
