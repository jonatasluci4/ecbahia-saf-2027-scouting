"""Collect Brasileirao 2026 official round-by-round results from ge.globo API
for independent cross-validation against FotMob (38 Bahia matches, scores, home/away, table).
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

GE_BASE = (
    "https://api.globoesporte.globo.com/tabela/"
    "d1a37fa4-e948-43a6-ba53-ab24ab3a45b1/fase/"
    "fase-unica-campeonato-brasileiro-2026/rodada/{rodada}/jogos/"
)
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
}


def collect_ge_globo(force: bool = False) -> pd.DataFrame:
    """Fetch all 38 rounds from ge.globo API and extract Bahia's 38 matches."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    raw_path = RAW_DIR / "ge_globo_brasileirao_2026.json"

    if raw_path.exists() and not force:
        payload = json.loads(raw_path.read_text(encoding="utf-8"))
        rounds_data = payload["rounds"]
    else:
        rounds_data: dict[str, Any] = {}
        for r in range(1, 39):
            url = GE_BASE.format(rodada=r)
            req = Request(url, headers=HEADERS)
            with urlopen(req, timeout=15) as resp:
                rounds_data[str(r)] = json.loads(resp.read().decode("utf-8"))
            time.sleep(0.1)
        payload = {
            "source": "ge.globo / CBF Brasileirao 2026 API",
            "collected_at_utc": datetime.now(timezone.utc).isoformat(),
            "rounds": rounds_data,
        }
        raw_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    bahia_rows: list[dict[str, Any]] = []
    for r_str, games in rounds_data.items():
        rodada = int(r_str)
        for g in games:
            mandante = g.get("equipes", {}).get("mandante", {}).get("nome_popular", "")
            visitante = g.get("equipes", {}).get("visitante", {}).get("nome_popular", "")
            if mandante != "Bahia" and visitante != "Bahia":
                continue
            is_home = mandante == "Bahia"
            gm = g.get("placar_oficial_mandante")
            gv = g.get("placar_oficial_visitante")
            bahia_goals = int(gm) if is_home else int(gv)
            opp_goals = int(gv) if is_home else int(gm)
            bahia_rows.append(
                {
                    "round": rodada,
                    "ge_match_id": g.get("id"),
                    "data_realizacao": g.get("data_realizacao"),
                    "is_home": is_home,
                    "opponent_name_ge": visitante if is_home else mandante,
                    "sede": (g.get("sede") or {}).get("nome_popular", ""),
                    "bahia_goals_ge": bahia_goals,
                    "opp_goals_ge": opp_goals,
                    "result_ge": "W" if bahia_goals > opp_goals else ("D" if bahia_goals == opp_goals else "L"),
                }
            )

    df = pd.DataFrame(bahia_rows).sort_values("round").reset_index(drop=True)
    df.to_parquet(PROCESSED_DIR / "ge_globo_bahia_2026.parquet", index=False)
    return df


def main() -> None:
    df = collect_ge_globo()
    wins = (df["result_ge"] == "W").sum()
    draws = (df["result_ge"] == "D").sum()
    losses = (df["result_ge"] == "L").sum()
    pts = wins * 3 + draws
    print(
        f"ge.globo Bahia 2026 cross-validation: {len(df)} matches | "
        f"{pts} pts ({wins}W-{draws}D-{losses}L) | "
        f"GF={df['bahia_goals_ge'].sum()} GA={df['opp_goals_ge'].sum()}"
    )


if __name__ == "__main__":
    main()
