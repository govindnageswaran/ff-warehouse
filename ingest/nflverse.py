"""nflverse ingestion via nflreadpy. All loaders return Polars DataFrames.

Season ranges are derived, not hardcoded. Two reasons:
  1. The current season 404s until Week 1 is published.
  2. Each source has a different earliest available season.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

import duckdb
import nflreadpy as nfl
import polars as pl

DB = Path("ff.duckdb")

def get_max_season() -> int:
    """Probe for the newest season nflverse actually publishes.

    Their cutoff differs from a naive calendar rule (they say 2025 while
    the calendar says 2026), so we ask the data rather than compute it.
    The last season with a completed game is definitionally the last
    season with stats. Self-corrects once 2026 games are played.
    """
    try:
        played = nfl.load_schedules().filter(pl.col("home_score").is_not_null())
        return int(played["season"].max())
    except Exception:
        return date.today().year - 1


CURRENT = get_max_season()
START = 2010                  # how far back we want

# Earliest season each source actually publishes. Requesting earlier
# raises ValueError, so we clamp instead of guessing.
FLOORS = {
    "player_stats": 1999,
    "depth_charts": 2001,
    "injuries": 2009,
    "snap_counts": 2012,         # Pro Football Reference sourced
}


def seasons_for(source: str) -> list[int]:
    return list(range(max(START, FLOORS[source]), CURRENT + 1))


def safe_load(name: str, fn: Callable, *args, **kwargs) -> pl.DataFrame | None:
    """A 404 on the current season is expected before Week 1, not an error.

    One unavailable source shouldn't kill a scheduled 7am run.
    """
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        print(f"{name:<14} skipped ({type(e).__name__}: {e})")
        return None


def main() -> None:
    print(f"current season: {CURRENT}")
    print(f"requested from: {START}")
    for src in FLOORS:
        s = seasons_for(src)
        print(f"  {src:<14} {s[0]}-{s[-1]} ({len(s)} seasons)")
    print()

    con = duckdb.connect(str(DB))
    con.execute("CREATE SCHEMA IF NOT EXISTS raw")

    loads: dict[str, pl.DataFrame | None] = {
        # Full-history files — always present.
        "games": safe_load("games", nfl.load_schedules),
        "players": safe_load("players", nfl.load_players),
        "ff_playerids": safe_load("ff_playerids", nfl.load_ff_playerids),
        "ff_rankings": safe_load("ff_rankings", nfl.load_ff_rankings, type="draft"),
        # Per-season files — clamped to each source's floor.
        "player_stats": safe_load("player_stats", nfl.load_player_stats,
                                  seasons_for("player_stats")),
        "snap_counts": safe_load("snap_counts", nfl.load_snap_counts,
                                 seasons_for("snap_counts")),
        "depth_charts": safe_load("depth_charts", nfl.load_depth_charts,
                                  seasons_for("depth_charts")),
        "injuries": safe_load("injuries", nfl.load_injuries,
                              seasons_for("injuries")),
    }

    loaded, skipped = 0, 0
    for name, df in loads.items():
        if df is None:
            skipped += 1
            continue
        con.execute(f"CREATE OR REPLACE TABLE raw.{name} AS SELECT * FROM df")
        print(f"raw.{name:<14} {df.height:>8,} rows x {df.width:>3} cols")
        loaded += 1

    con.close()
    print(f"\nloaded {loaded} tables, skipped {skipped}")


if __name__ == "__main__":
    main()