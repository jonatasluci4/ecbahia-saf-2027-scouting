"""Collect real 2026 player contract, age, preferred foot, position, and market value (EUR)
from Transfermarkt public squad pages (/kader/verein/{id}/plus/1).

All raw HTML/JSON responses are cached in data/raw/transfermarkt/ with collection timestamps.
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
from bs4 import BeautifulSoup
from rapidfuzz import fuzz
from unidecode import unidecode

ROOT = Path(__file__).resolve().parents[2]
RAW_TM_DIR = ROOT / "data" / "raw" / "transfermarkt"
PROCESSED_DIR = ROOT / "data" / "processed"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Encoding": "gzip",
    "Accept-Language": "en-US,en;q=0.9",
}

TM_LEAGUES: list[dict[str, str]] = [
    {"code": "BRA1", "url": "https://www.transfermarkt.com/campeonato-brasileiro-serie-a/startseite/wettbewerb/BRA1", "country": "BRA"},
    {"code": "ARGC", "url": "https://www.transfermarkt.com/torneo-betano/startseite/wettbewerb/ARGC", "country": "ARG"},
    {"code": "COL1", "url": "https://www.transfermarkt.com/liga-dimayor-ii/startseite/wettbewerb/COL1", "country": "COL"},
    {"code": "CLPD", "url": "https://www.transfermarkt.com/campeonato-planvital/startseite/wettbewerb/CLPD", "country": "CHI"},
    {"code": "BO1A", "url": "https://www.transfermarkt.com/division-profesional/startseite/wettbewerb/BO1A", "country": "BOL"},
]

# Guaranteed CFG clubs to include even if league URL slug changes
EXTRA_CFG_CLUBS: list[dict[str, Any]] = [
    {"verein_id": "10010", "club_name": "EC Bahia", "country": "BRA", "is_cfg": True},
    {"verein_id": "5576", "club_name": "Club Bolívar", "country": "BOL", "is_cfg": True},
    {"verein_id": "38301", "club_name": "Montevideo City Torque", "country": "URU", "is_cfg": True},
]

CFG_KEYWORDS = (
    "bahia",
    "bolivar",
    "bolívar",
    "montevideo city torque",
    "girona",
    "new york city",
    "troyes",
    "palermo",
    "lommel",
    "melbourne city",
    "manchester city",
)


def fetch_html(url: str, timeout: int = 20, retries: int = 3) -> str:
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
            time.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"Transfermarkt fetch failed for {url}: {last_err}")


def parse_market_value_eur(mv_text: str) -> float | None:
    """Parse Transfermarkt market value strings like '€16.00M' or '€900.0K' into EUR millions."""
    s = mv_text.strip().replace("€", "").replace(",", ".").lower()
    if not s or s == "-":
        return None
    m = re.match(r"([0-9.]+)\s*(m|k|bn)?", s)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2) or ""
    if unit == "m":
        return val
    if unit == "k":
        return val / 1000.0
    if unit == "bn":
        return val * 1000.0
    return val / 1_000_000.0


def parse_age(dob_age_text: str) -> int | None:
    m = re.search(r"\((\d{2})\)", dob_age_text)
    return int(m.group(1)) if m else None


def parse_contract_months_left(contract_text: str, ref_date: datetime | None = None) -> float | None:
    """Compute months remaining on contract as of Dec 2026 (end of 2026 Brasileirao)."""
    if ref_date is None:
        ref_date = datetime(2026, 12, 3)
    s = contract_text.strip()
    if not s or s == "-":
        return None
    for fmt in ("%d/%m/%Y", "%b %d, %Y", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s, fmt)
            return round((dt - ref_date).days / 30.4375, 1)
        except ValueError:
            continue
    # Fallback year only
    m = re.search(r"(20\d{2})", s)
    if m:
        dt = datetime(int(m.group(1)), 12, 31)
        return round((dt - ref_date).days / 30.4375, 1)
    return None


def discover_league_clubs(league_cfg: dict[str, str], force: bool = False) -> list[dict[str, Any]]:
    """Extract club verein_ids and names from a Transfermarkt league overview page."""
    RAW_TM_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = RAW_TM_DIR / f"league_{league_cfg['code']}_clubs.json"
    if cache_path.exists() and not force:
        return json.loads(cache_path.read_text(encoding="utf-8"))["clubs"]

    clubs: list[dict[str, Any]] = []
    try:
        html = fetch_html(league_cfg["url"])
        soup = BeautifulSoup(html, "lxml")
        seen: set[str] = set()
        for a in soup.select("table.items tbody td.hauptlink a[href*='/verein/']"):
            href = a.get("href", "")
            m = re.search(r"/verein/(\d+)", href)
            if not m:
                continue
            vid = m.group(1)
            name = a.get_text(strip=True)
            if not name or vid in seen:
                continue
            seen.add(vid)
            clubs.append(
                {
                    "verein_id": vid,
                    "club_name": name,
                    "country": league_cfg["country"],
                    "is_cfg": any(kw in name.lower() for kw in CFG_KEYWORDS),
                }
            )
    except Exception as exc:
        print(f"  [warn] TM league {league_cfg['code']} failed: {exc}")

    payload = {
        "source": "Transfermarkt",
        "league_code": league_cfg["code"],
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "clubs": clubs,
    }
    cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return clubs


def fetch_club_squad(club: dict[str, Any], force: bool = False) -> list[dict[str, Any]]:
    """Fetch and parse a club's detailed squad table (/kader/verein/{id}/plus/1)."""
    vid = club["verein_id"]
    cache_path = RAW_TM_DIR / f"squad_{vid}.json"
    if cache_path.exists() and not force:
        return json.loads(cache_path.read_text(encoding="utf-8"))["players"]

    url = f"https://www.transfermarkt.com/club/kader/verein/{vid}/plus/1"
    players: list[dict[str, Any]] = []
    try:
        html = fetch_html(url)
        soup = BeautifulSoup(html, "lxml")
        for tr in soup.select("table.items > tbody > tr"):
            cols = tr.find_all("td", recursive=False)
            if len(cols) < 9:
                continue
            name_el = cols[1].select_one("td.hauptlink a")
            if not name_el:
                continue
            player_name = name_el.get_text(strip=True)
            href = name_el.get("href", "")
            m_pid = re.search(r"/spieler/(\d+)", href)
            tm_player_id = m_pid.group(1) if m_pid else ""

            pos_rows = cols[1].select("tr")
            position = pos_rows[-1].get_text(strip=True) if pos_rows else ""
            dob_age = cols[2].get_text(strip=True)
            foot = cols[5].get_text(strip=True) if len(cols) > 5 else ""
            contract = cols[8].get_text(strip=True) if len(cols) > 8 else ""
            mv_str = cols[-1].get_text(strip=True)

            # Nationality from flag img title
            nat_img = cols[3].select_one("img") if len(cols) > 3 else None
            nationality = nat_img.get("title", "") if nat_img else ""

            players.append(
                {
                    "tm_player_id": tm_player_id,
                    "tm_name": player_name,
                    "tm_club": club["club_name"],
                    "tm_verein_id": vid,
                    "tm_country_league": club["country"],
                    "tm_is_cfg": club["is_cfg"],
                    "tm_position": position,
                    "tm_dob_age": dob_age,
                    "age": parse_age(dob_age),
                    "nationality": nationality,
                    "preferred_foot": foot.lower() if foot and foot != "-" else None,
                    "contract_until": contract if contract and contract != "-" else None,
                    "contract_months_left": parse_contract_months_left(contract),
                    "market_value_eur_m": parse_market_value_eur(mv_str),
                    "market_value_raw": mv_str,
                }
            )
    except Exception as exc:
        print(f"  [warn] TM squad {club['club_name']} ({vid}) failed: {exc}")

    payload = {
        "source": "Transfermarkt",
        "url": url,
        "club_name": club["club_name"],
        "collected_at_utc": datetime.now(timezone.utc).isoformat(),
        "players": players,
    }
    cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return players


def _norm(s: str) -> str:
    s = unidecode(str(s or "")).lower().strip()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def merge_fotmob_with_transfermarkt(
    scouting_df: pd.DataFrame, tm_df: pd.DataFrame
) -> pd.DataFrame:
    """Match FotMob 2026 player stats to Transfermarkt profiles using club-aware fuzzy matching."""
    tm_df = tm_df.copy()
    tm_df["_name_norm"] = tm_df["tm_name"].apply(_norm)
    tm_df["_club_norm"] = tm_df["tm_club"].apply(_norm)

    # Index TM players by country for fast lookup
    tm_records = tm_df.to_dict(orient="records")

    matched_rows: list[dict[str, Any]] = []
    for _, row in scouting_df.iterrows():
        fname = _norm(row["player_name"])
        fclub = _norm(row["team_name"])
        fcountry = row["country"]

        # Filter candidates by same league country first
        cands = [r for r in tm_records if r["tm_country_league"] == fcountry]
        if not cands:
            cands = tm_records

        best_rec: dict[str, Any] | None = None
        best_score = 0.0
        for rec in cands:
            name_sim = fuzz.token_sort_ratio(fname, rec["_name_norm"])
            # Also allow partial ratio for Brazilian nicknames vs full names if club matches
            club_sim = fuzz.partial_ratio(fclub, rec["_club_norm"])
            if club_sim >= 70:
                partial_sim = fuzz.partial_ratio(fname, rec["_name_norm"])
                score = max(name_sim, partial_sim * 0.96) + 12.0
            else:
                score = name_sim
            if score > best_score:
                best_score = score
                best_rec = rec

        # Strict threshold: require high confidence (>= 86 with club match, or >= 92 without)
        is_valid_match = False
        if best_rec is not None:
            club_sim = fuzz.partial_ratio(fclub, best_rec["_club_norm"])
            name_sim = fuzz.token_sort_ratio(fname, best_rec["_name_norm"])
            partial_sim = fuzz.partial_ratio(fname, best_rec["_name_norm"])
            if (club_sim >= 65 and max(name_sim, partial_sim) >= 82) or name_sim >= 93:
                is_valid_match = True

        out = row.to_dict()
        if is_valid_match and best_rec is not None:
            out.update(
                {
                    "tm_matched": True,
                    "tm_player_id": best_rec["tm_player_id"],
                    "tm_name": best_rec["tm_name"],
                    "tm_position": best_rec["tm_position"],
                    "age": best_rec["age"],
                    "nationality": best_rec["nationality"],
                    "preferred_foot": best_rec["preferred_foot"],
                    "contract_until": best_rec["contract_until"],
                    "contract_months_left": best_rec["contract_months_left"],
                    "market_value_eur_m": best_rec["market_value_eur_m"],
                    "tm_is_cfg": best_rec["tm_is_cfg"],
                }
            )
        else:
            out.update(
                {
                    "tm_matched": False,
                    "tm_player_id": None,
                    "tm_name": None,
                    "tm_position": None,
                    "age": np.nan,
                    "nationality": None,
                    "preferred_foot": None,
                    "contract_until": None,
                    "contract_months_left": np.nan,
                    "market_value_eur_m": np.nan,
                    "tm_is_cfg": False,
                }
            )
        matched_rows.append(out)

    merged = pd.DataFrame(matched_rows)
    merged["is_cfg_network"] = merged["is_cfg_network"].fillna(False) | merged["tm_is_cfg"].fillna(False)
    return merged


def collect_and_enrich(force: bool = False) -> pd.DataFrame:
    """Collect Transfermarkt squads across target leagues and merge with FotMob scouting pool."""
    RAW_TM_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    clubs_by_id: dict[str, dict[str, Any]] = {}
    for c in EXTRA_CFG_CLUBS:
        clubs_by_id[c["verein_id"]] = c

    for lcfg in TM_LEAGUES:
        print(f"Discovering Transfermarkt clubs for {lcfg['code']}...")
        lclubs = discover_league_clubs(lcfg, force=force)
        print(f"  -> {len(lclubs)} clubs found")
        for c in lclubs:
            clubs_by_id[c["verein_id"]] = c
        time.sleep(0.3)

    all_players: list[dict[str, Any]] = []
    club_list = list(clubs_by_id.values())
    print(f"Fetching Transfermarkt squads for {len(club_list)} clubs...")
    for idx, club in enumerate(club_list, start=1):
        cache_exists = (RAW_TM_DIR / f"squad_{club['verein_id']}.json").exists()
        plist = fetch_club_squad(club, force=force)
        all_players.extend(plist)
        if not cache_exists:
            time.sleep(0.25)
        if idx % 20 == 0 or idx == len(club_list):
            print(f"  Progress: {idx}/{len(club_list)} clubs ({len(all_players)} players)")

    tm_df = pd.DataFrame(all_players).drop_duplicates(subset=["tm_player_id", "tm_verein_id"])
    tm_df.to_parquet(PROCESSED_DIR / "transfermarkt_profiles.parquet", index=False)
    print(f"Saved Transfermarkt profiles: {len(tm_df)} players")

    scouting_path = PROCESSED_DIR / "scouting_pool_raw.parquet"
    if scouting_path.exists():
        scouting_df = pd.read_parquet(scouting_path)
        enriched = merge_fotmob_with_transfermarkt(scouting_df, tm_df)
        enriched.to_parquet(PROCESSED_DIR / "scouting_pool_enriched.parquet", index=False)
        match_rate = enriched["tm_matched"].mean() * 100
        mid_mask = enriched["role_group"].isin(["AM/CM", "DM/CM"]) & (enriched["minutes"] >= 600)
        mid_match = enriched.loc[mid_mask, "tm_matched"].mean() * 100 if mid_mask.any() else 0.0
        print(
            f"Merged scouting pool saved: {len(enriched)} players | "
            f"Overall TM match={match_rate:.1f}% | Midfielders >=600min TM match={mid_match:.1f}%"
        )
        return enriched
    return tm_df


if __name__ == "__main__":
    collect_and_enrich()
