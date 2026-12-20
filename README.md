# Delivery Data Pipeline

An end-to-end batch data pipeline for an **on-demand delivery marketplace** (food, groceries and pharmacy orders in Lagos), built with **Python, PostgreSQL, dbt and Airflow**.

It takes raw daily exports from the apps, loads them into a warehouse, and turns them into tested, analysis-ready tables for operations, finance and product teams: order facts, vendor and customer dimensions, and daily scorecards for delivery speed, on-time rate, cancellations and commission revenue.

> All data is **synthetic**. The generator creates realistic daily batches, including the messy parts: duplicate events, late-arriving events, vendor changes over time, failed payments and refunds.

```mermaid
flowchart LR
    A[Daily CSV exports<br/>orders, events, payments,<br/>vendors, customers, riders] -->|load_raw.py<br/>idempotent COPY| B[(PostgreSQL<br/>raw schema)]
    B --> C[dbt staging<br/>type, clean, deduplicate]
    C --> D[dbt intermediate<br/>order timeline, financials]
    D --> E[dbt marts<br/>fct_orders · dim_vendor_history<br/>dim_vendors · dim_customers<br/>daily area, vendor & rider scorecards]
    E --> F[Dashboards<br/>Metabase / Power BI]
    G[Airflow DAG<br/>daily 02:30] -.orchestrates.-> B
    G -.-> C
```

## What it demonstrates

| Problem | How the pipeline handles it |
|---|---|
| **Reruns and backfills** | The raw load deletes and reloads a batch date in one transaction, so running a day twice never creates duplicates. Every load is recorded in `raw.load_audit`. |
| **Duplicate events** from flaky mobile connections | `stg_order_events` deduplicates on `event_id`, keeping the first copy received. |
| **Late-arriving events** (a delivery confirmed in the next day's batch) | `fct_orders` is **incremental** with a configurable lookback window (`lookback_days: 3`), so recent orders are reprocessed and pick up late events. |
| **Attributes that change over time** | `dim_vendor_history` is a **Type 2 slowly changing dimension**, rebuilt from the daily vendor exports. Each order is priced with the commission rate that applied *when it was placed*. Because the history is derived from every raw batch rather than captured run by run, backfills always give the same result. |
| **Data quality** | 61 dbt tests run on every build: unique, not-null, relationships and accepted values on every key, plus business rules (delivery timeline in order, cancelled paid orders fully refunded, payments reconcile with order value, no future orders). The payment reconciliation test is a *warning*, so Finance can investigate without stopping the pipeline. |
| **Freshness** | `dbt source freshness` warns if no batch has loaded for 26 hours and fails after 50. |
| **No secrets in code** | All connection settings come from environment variables. |

**Verified:** running the last five days incrementally, one day at a time, produces exactly the same `fct_orders` as a full rebuild: 43,910 orders, **0 differences**, including 806 events that arrived in a later batch than their order. The Airflow DAG was run end to end on Airflow 3.1 (`airflow dags test`), and CI runs the full pipeline against a fresh PostgreSQL on every push.

## Data model

| Layer | Models |
|---|---|
| **Staging** (views) | `stg_orders`, `stg_order_items`, `stg_order_events`, `stg_payments`, `stg_vendors`, `stg_customers`, `stg_riders` |
| **Intermediate** (views) | `int_order_timeline` (one row per order with a timestamp for each stage), `int_order_financials` (basket value, paid, refunded) |
| **Marts** (tables) | `fct_orders` (incremental), `dim_vendor_history` (SCD2), `dim_vendors`, `dim_customers`, `agg_daily_area_performance`, `agg_daily_vendor_performance`, `agg_daily_rider_performance` |

Key metrics in `fct_orders`: order status, minutes to accept, prep time, ride time, total delivery time, on-time flag against the promised time, gross order value, commission revenue, amount collected and refunded.

Example output from `agg_daily_area_performance` (60 days of synthetic data):

| Area | Orders | Cancelled | On time | Median delivery | 90th percentile |
|---|---:|---:|---:|---:|---:|
| Lekki | 7,557 | 8.0% | 60.6% | 41.1 min | 56.8 min |
| Victoria Island | 7,288 | 7.9% | 60.0% | 41.2 min | 57.3 min |
| Ikeja | 6,355 | 8.3% | 59.7% | 41.5 min | 57.0 min |
| Yaba | 5,548 | 8.0% | 61.0% | 41.0 min | 57.3 min |

## Run it

You need Python 3.10+ and PostgreSQL. **No Docker required.**

**Windows (PowerShell)**

```powershell
pip install -r requirements.txt
$env:PGHOST="localhost"; $env:PGUSER="postgres"; $env:PGPASSWORD="your_password"; $env:PGDATABASE="delivery"
psql -U postgres -c "create database delivery;"

python generator\generate_data.py --start 2026-09-01 --days 60   # create 60 daily batches
python run_pipeline.py --all --full-refresh                       # load everything and build
python run_pipeline.py --date 2026-10-30                           # a normal daily run
```

**Linux / macOS**

```bash
pip install -r requirements.txt
export PGHOST=localhost PGUSER=postgres PGPASSWORD=your_password PGDATABASE=delivery
createdb delivery
make all
```

**Explore the models:** `cd dbt/delivery`, then run `dbt docs generate` and `dbt docs serve` (set `DBT_PROFILES_DIR=.` first) to browse the lineage graph and column descriptions.

**Airflow:** copy `orchestration/dags/delivery_pipeline.py` into your DAGs folder and set `PIPELINE_HOME` to this repository's path. The DAG runs daily at 02:30 (load raw batch → dbt source freshness → dbt build), with retries, a timeout and no overlapping runs.

## Project structure

```
generator/generate_data.py       synthetic daily batches with realistic data problems
ingestion/load_raw.py            idempotent loader into the raw schema, with a load audit table
run_pipeline.py                  local runner (daily run, date range backfill, full rebuild)
orchestration/dags/              Airflow DAG
dbt/delivery/
  models/staging/                typing, cleaning, deduplication + source definitions and tests
  models/intermediate/           order timeline and order financials
  models/marts/                  facts, dimensions (incl. SCD2), daily scorecards, exposures
  macros/                        minutes_between, safe_divide, unique_combination test
  tests/                         business-rule tests
.github/workflows/ci.yml         full pipeline run against PostgreSQL on every push
```

## Design notes

- **Raw tables keep text exactly as received.** Typing happens in staging, so one bad value never blocks a load, and the original is always there to inspect.
- **The fact table is incremental with `delete+insert` on `order_id`.** It reprocesses only the recent window, which keeps daily runs fast as history grows, and the lookback is a single variable to tune.
- **Scorecards are tables built on the fact table**, so dashboards query small pre-aggregated tables instead of scanning every order.
- **No external dbt packages.** The one generic test that would normally come from `dbt_utils` is a small macro, so the project builds offline.

## Licence

MIT
