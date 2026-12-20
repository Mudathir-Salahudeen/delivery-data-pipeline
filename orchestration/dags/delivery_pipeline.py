"""Daily delivery-data pipeline.

    land files  ->  load raw (idempotent)  ->  dbt source freshness  ->  dbt build (models + tests)

Each run processes the batch for its logical date ({{ ds }}), so reruns and backfills
(`airflow dags backfill`) are safe: the raw load replaces that day's rows, and the
incremental fact table reprocesses a lookback window for late-arriving events.

Set PIPELINE_HOME to the repository path and the usual PG* variables for the database.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

HOME = os.environ.get("PIPELINE_HOME", "/opt/delivery-data-pipeline")
DBT = f"cd {HOME}/dbt/delivery && DBT_PROFILES_DIR=. dbt"

default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=30),
}

with DAG(
    dag_id="delivery_daily_pipeline",
    description="Load daily delivery batches into PostgreSQL and build the dbt models",
    schedule="30 2 * * *",           # 02:30 every day, after the nightly export lands
    start_date=datetime(2026, 9, 1),
    catchup=False,
    max_active_runs=1,               # runs must not overlap: each depends on the previous day's tables
    default_args=default_args,
    tags=["delivery", "dbt"],
) as dag:

    load_raw = BashOperator(
        task_id="load_raw_batch",
        bash_command=f"cd {HOME} && python ingestion/load_raw.py --date {{{{ ds }}}}",
    )

    source_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=f"{DBT} source freshness",
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT} build",
    )

    load_raw >> source_freshness >> dbt_build
