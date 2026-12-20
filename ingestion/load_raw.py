"""Load one day's landing files into the raw schema in PostgreSQL.

The load is idempotent: re-running a batch date first deletes that date's rows,
so a failed or repeated run never creates duplicates. Every load is recorded in
raw.load_audit (batch date, table, row count, time), which dbt uses for source
freshness checks.

Usage:
    python ingestion/load_raw.py --date 2026-09-01
    python ingestion/load_raw.py --all            # every folder in data/landing

Connection settings come from environment variables:
    PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE
"""

from __future__ import annotations

import argparse
import csv
import io
import os
from pathlib import Path

import psycopg2

LANDING = Path(os.environ.get("LANDING_DIR", "data/landing"))

# Raw tables keep everything as text, exactly as received. Typing and cleaning
# happen in dbt staging models, so a bad value never stops the load.
TABLES = {
    "orders": ["order_id", "customer_id", "vendor_id", "delivery_area", "created_at",
               "promised_minutes", "delivery_fee", "payment_method"],
    "order_items": ["order_item_id", "order_id", "item_name", "quantity", "unit_price"],
    "order_events": ["event_id", "order_id", "event_type", "event_at", "rider_id", "sent_at"],
    "payments": ["payment_id", "order_id", "amount", "status", "paid_at"],
    "vendors": ["vendor_id", "vendor_name", "category", "area", "commission_rate", "is_active", "updated_at"],
    "customers": ["customer_id", "signup_date", "area"],
    "riders": ["rider_id", "area", "vehicle"],
}


def connect():
    return psycopg2.connect(
        host=os.environ.get("PGHOST", "localhost"), port=os.environ.get("PGPORT", "5432"),
        user=os.environ.get("PGUSER", "postgres"), password=os.environ.get("PGPASSWORD", ""),
        dbname=os.environ.get("PGDATABASE", "delivery"),
    )


def ensure_schema(cur) -> None:
    cur.execute("create schema if not exists raw")
    for table, cols in TABLES.items():
        col_sql = ", ".join(f"{c} text" for c in cols)
        cur.execute(f"create table if not exists raw.{table} ({col_sql}, batch_date date not null, "
                    f"_loaded_at timestamptz not null default now())")
        cur.execute(f"create index if not exists ix_{table}_batch on raw.{table} (batch_date)")
    cur.execute("""create table if not exists raw.load_audit (
        batch_date date, table_name text, row_count int, loaded_at timestamptz default now())""")


def load_batch(conn, batch_date: str) -> dict[str, int]:
    folder = LANDING / batch_date
    if not folder.is_dir():
        raise FileNotFoundError(f"No landing folder for {batch_date}: {folder}")
    counts = {}
    with conn.cursor() as cur:
        ensure_schema(cur)
        for table, cols in TABLES.items():
            path = folder / f"{table}.csv"
            cur.execute(f"delete from raw.{table} where batch_date = %s", (batch_date,))
            if not path.exists() or path.stat().st_size == 0:
                counts[table] = 0
                continue
            with path.open(encoding="utf-8") as f:
                reader = csv.DictReader(f)
                missing = set(cols) - set(reader.fieldnames or [])
                if missing:
                    raise ValueError(f"{path} is missing columns {sorted(missing)}")
                buf = io.StringIO()
                writer = csv.writer(buf)
                n = 0
                for row in reader:
                    writer.writerow([row[c] for c in cols] + [batch_date])
                    n += 1
            buf.seek(0)
            cur.copy_expert(f"copy raw.{table} ({', '.join(cols)}, batch_date) from stdin with (format csv)", buf)
            cur.execute("insert into raw.load_audit (batch_date, table_name, row_count) values (%s, %s, %s)",
                        (batch_date, table, n))
            counts[table] = n
    conn.commit()
    return counts


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--date", help="batch date to load (YYYY-MM-DD)")
    g.add_argument("--all", action="store_true", help="load every batch folder in the landing area")
    a = p.parse_args(argv)
    dates = sorted(d.name for d in LANDING.iterdir() if d.is_dir()) if a.all else [a.date]
    with connect() as conn:
        for d in dates:
            c = load_batch(conn, d)
            print(f"{d}: " + ", ".join(f"{k}={v:,}" for k, v in c.items()))


if __name__ == "__main__":
    main()
