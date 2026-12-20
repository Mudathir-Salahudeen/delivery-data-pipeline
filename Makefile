# Shortcuts for Linux/macOS. On Windows, run the same commands in PowerShell (see README).
data:
	python generator/generate_data.py --start 2026-09-01 --days 60
load:
	python ingestion/load_raw.py --all
build:
	cd dbt/delivery && DBT_PROFILES_DIR=. dbt build
docs:
	cd dbt/delivery && DBT_PROFILES_DIR=. dbt docs generate && DBT_PROFILES_DIR=. dbt docs serve
all: data load build
