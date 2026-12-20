"""Run the pipeline locally without Airflow: load raw batches, then build and test with dbt.

    python run_pipeline.py --date 2026-09-01          # one daily run
    python run_pipeline.py --from 2026-09-01 --to 2026-09-07   # backfill a range, day by day
    python run_pipeline.py --all --full-refresh       # load everything and rebuild from scratch

Works on Windows, macOS and Linux with a local PostgreSQL. No Docker needed.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "ingestion"))
from load_raw import LANDING, connect, load_batch  # noqa: E402

DBT_DIR = ROOT / "dbt" / "delivery"


def dbt(*args: str) -> None:
    env = {**os.environ, "DBT_PROFILES_DIR": str(DBT_DIR)}
    cmd = ["dbt", *args, "--project-dir", str(DBT_DIR)]
    print("$", " ".join(cmd))
    result = subprocess.run(cmd, env=env)
    if result.returncode != 0:
        raise SystemExit(f"dbt {args[0]} failed")


def daterange(start: str, end: str):
    d, last = date.fromisoformat(start), date.fromisoformat(end)
    while d <= last:
        yield d.isoformat()
        d += timedelta(days=1)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--date")
    g.add_argument("--from", dest="start")
    g.add_argument("--all", action="store_true")
    p.add_argument("--to", dest="end")
    p.add_argument("--full-refresh", action="store_true")
    a = p.parse_args(argv)

    if a.all:
        days = sorted(x.name for x in LANDING.iterdir() if x.is_dir())
        with connect() as conn:
            for d in days:
                load_batch(conn, d)
        print(f"Loaded {len(days)} batches")
        dbt("build", *(["--full-refresh"] if a.full_refresh else []))
        return

    days = [a.date] if a.date else list(daterange(a.start, a.end or a.start))
    for i, d in enumerate(days):
        with connect() as conn:
            counts = load_batch(conn, d)
        print(f"{d}: loaded {counts['orders']:,} orders, {counts['order_events']:,} events")
        dbt("build", *(["--full-refresh"] if a.full_refresh and i == 0 else []))


if __name__ == "__main__":
    main()
