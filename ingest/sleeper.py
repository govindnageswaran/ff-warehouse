"""Sleeper ingestion — public endpoints only, no auth token.

SLEEPER_LEAGUE_ID is optional. Set it later to also ingest your rosters;
nothing else changes.

Rate guidance from Sleeper's docs: stay under 1000 calls/minute.
/players/nfl is ~5MB — cached to Parquet, refetched at most once a day.
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import duckdb
import polars as pl
import requests

BASE = "https://api.sleeper.app/v1"
DB = Path("ff.duckdb")
LEAGUE_ID = os.environ.get("SLEEPER_LEAGUE_ID")      # optional
PLAYER_CACHE = Path("data/sleeper_players.parquet")


def get(path: str, **params):
    r = requests.get(f"{BASE}{path}", params=params, timeout=60)
    r.raise_for_status()
    time.sleep(0.1)                                   # be a polite client
    return r.json()


def nfl_state() -> dict:
    return get("/state/nfl")


def players(max_age_hours: int = 20) -> pl.DataFrame:
    PLAYER_CACHE.parent.mkdir(parents=True, exist_ok=True)
    if PLAYER_CACHE.exists():
        age_h = (time.time() - PLAYER_CACHE.stat().st_mtime) / 3600
        if age_h < max_age_hours:
            print(f"players: cache hit ({age_h:.1f}h old)")
            return pl.read_parquet(PLAYER_CACHE)

    print("players: fetching ~5MB from Sleeper")
    data = get("/players/nfl")
    rows = [
        {
            "sleeper_id": pid,
            "full_name": p.get("full_name"),
            "position": p.get("position"),
            "team": p.get("team"),
            "status": p.get("status"),
            "injury_status": p.get("injury_status"),
            "depth_chart_order": p.get("depth_chart_order"),
            "years_exp": p.get("years_exp"),
            "age": p.get("age"),
            "gsis_id": p.get("gsis_id"),
            "espn_id": str(p["espn_id"]) if p.get("espn_id") else None,
        }
        for pid, p in data.items()
    ]
    df = pl.DataFrame(rows)
    df.write_parquet(PLAYER_CACHE)
    return df


def rosters() -> pl.DataFrame | None:
    """Returns None when no league is configured — degrade, don't crash."""
    if not LEAGUE_ID:
        print("rosters: skipped (no SLEEPER_LEAGUE_ID set)")
        return None
    data = get(f"/league/{LEAGUE_ID}/rosters")
    rows = [
        {
            "roster_id": r["roster_id"],
            "owner_id": r.get("owner_id"),
            "sleeper_id": pid,
            "is_starter": pid in set(r.get("starters") or []),
        }
        for r in data
        for pid in (r.get("players") or [])
    ]
    return pl.DataFrame(rows)


def trending_adds(limit: int = 50) -> pl.DataFrame:
    state = nfl_state()
    data = get("/players/nfl/trending/add", lookback_hours=24, limit=limit)
    return pl.DataFrame([
        {
            "sleeper_id": d["player_id"],
            "add_count": d["count"],
            "season": int(state["season"]),
            "week": int(state["week"]),
            "captured_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        for d in data
    ])


def main() -> None:
    con = duckdb.connect(str(DB))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")

    # Current state -> replace.
    df = players()
    con.execute("CREATE OR REPLACE TABLE raw.sleeper_players AS SELECT * FROM df")
    print(f"raw.sleeper_players: {df.height:,} rows")

    roster_df = rosters()
    if roster_df is not None:
        con.execute(
            "CREATE OR REPLACE TABLE raw.sleeper_rosters AS SELECT * FROM roster_df"
        )
        print(f"raw.sleeper_rosters: {roster_df.height:,} rows")

    # Point-in-time measurement -> append. "Who was hot last Tuesday" is
    # information that disappears if you overwrite it.
    trending = trending_adds()
    con.execute("""
        CREATE TABLE IF NOT EXISTS raw.trending_adds (
            sleeper_id VARCHAR, add_count INTEGER,
            season INTEGER, week INTEGER, captured_at VARCHAR
        )
    """)
    con.execute("INSERT INTO raw.trending_adds SELECT * FROM trending")
    print(f"raw.trending_adds: +{trending.height} rows")

    con.close()


if __name__ == "__main__":
    main()