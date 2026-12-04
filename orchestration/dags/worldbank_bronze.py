"""World Bank WDI (API v2) -> bronze.worldbank__wdi_observations / __countries / __indicators.

extract:  one raw JSON per API call (one per indicator of worldbank_wdi_indicators.yaml,
          country list, indicator metadata), stored once per version (= logical date)
load:     per table, every raw file of the table in ONE write of the version partition
validate: GX checks on Trino; error-level failure fails the run
Logic lives in ingestion/sources/worldbank.py; this file only orchestrates.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.sdk import Asset, dag, task

TABLES = ("worldbank__wdi_observations", "worldbank__countries", "worldbank__indicators")
log = logging.getLogger(__name__)


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="worldbank_bronze",
    schedule="@monthly",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=False,  # fresh machine: runs without clicking "unpause"
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": _alert,
    },
    tags=["bronze", "worldbank", "api"],
    doc_md=__doc__,
)
def worldbank_bronze() -> None:
    @task
    def extract(logical_date: datetime | None = None) -> dict:
        from ingestion.sources import worldbank

        version = (logical_date or datetime.utcnow()).strftime("%Y-%m-%d")
        return worldbank.extract(version)

    manifests = extract()
    for table in TABLES:

        @task(task_id=f"load_{table}")
        def load(manifests: dict, table: str = table, run_id: str | None = None) -> dict:
            from ingestion.sources import worldbank

            return worldbank.load(manifests, table, run_id=run_id or "")

        @task(task_id=f"validate_{table}", outlets=[Asset(f"iceberg://lakehouse/bronze/{table}")])
        def validate(result: dict) -> list[dict]:
            from ingestion.sources import worldbank

            return worldbank.validate(result)

        validate(load(manifests))


worldbank_bronze()
