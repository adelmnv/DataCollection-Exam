"""
Airflow DAG: arbuz.kz products pipeline.

    scrape  >>  clean  >>  load
    (Selenium)  (pandas)   (SQLite UPSERT)

Runs once a day, retries failed tasks, logs every step.
"""
import logging
import os
import sys
from datetime import datetime, timedelta

try:  # Airflow 3.x
    from airflow.sdk import DAG
    from airflow.providers.standard.operators.python import PythonOperator
except ImportError:  # Airflow 2.x
    from airflow import DAG
    from airflow.operators.python import PythonOperator

# The DAG file is linked into $AIRFLOW_HOME/dags with a symlink (see README).
# realpath() follows the link back to the project, so `src` can be imported.
# PIPELINE_PROJECT_DIR overrides this if the file was copied instead of linked.
PROJECT_DIR = os.environ.get(
    "PIPELINE_PROJECT_DIR",
    os.path.dirname(os.path.realpath(__file__)),
)
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

log = logging.getLogger(__name__)


def run_scrape():
    from src.scraper import scrape  # imported here so the DAG parses fast

    log.info("=== STEP 1/3: SCRAPE started (project: %s)", PROJECT_DIR)
    path = scrape()
    log.info("=== STEP 1/3: SCRAPE finished -> %s", path)
    return path


def run_clean():
    from src.cleaner import clean

    log.info("=== STEP 2/3: CLEAN started")
    path = clean()  # raises ValueError if < 200 rows remain
    log.info("=== STEP 2/3: CLEAN finished -> %s", path)
    return path


def run_load():
    import sqlite3
    from src.loader import load

    log.info("=== STEP 3/3: LOAD started")
    db_path = load()

    # Final check that proves the whole pipeline worked.
    conn = sqlite3.connect(db_path)
    try:
        total = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        last = conn.execute("SELECT MAX(scraped_at) FROM products").fetchone()[0]
    finally:
        conn.close()
    if total < 200:
        raise ValueError(f"Only {total} rows in products table, expected >= 200")
    log.info("=== STEP 3/3: LOAD finished -> %s | rows in table: %d | last scraped_at: %s",
             db_path, total, last)
    return total


default_args = {
    "owner": "team",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="arbuz_products_pipeline",
    description="Scrape arbuz.kz sweets -> clean -> load into SQLite",
    start_date=datetime(2026, 12, 1),
    schedule="@daily",          # no more than once per 24 hours
    catchup=False,              # do not run missed days from the past
    max_active_runs=1,          # two runs would overwrite the same CSV files
    default_args=default_args,
    tags=["exam", "scraping"],
) as dag:

    scrape_task = PythonOperator(
        task_id="scrape",
        python_callable=run_scrape,
        execution_timeout=timedelta(minutes=15),
    )

    clean_task = PythonOperator(
        task_id="clean",
        python_callable=run_clean,
        execution_timeout=timedelta(minutes=5),
    )

    load_task = PythonOperator(
        task_id="load",
        python_callable=run_load,
        execution_timeout=timedelta(minutes=5),
    )

    scrape_task >> clean_task >> load_task
