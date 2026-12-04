"""WHO GHO (OData API) -> bronze.who_gho__observations / __countries / __indicators.

extract:  one raw JSON per API path (3 indicators + COUNTRY dimension + indicator catalog),
          stored once per version (= logical date) with a SHA-256 manifest
load:     per table, every raw file of the table in ONE write of the version partition
validate: GX checks on Trino; error-level failure fails the run
Logic lives in ingestion/sources/who_gho.py; this file only orchestrates.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.sdk import Asset, dag, task

TABLES = ("who_gho__observations", "who_gho__countries", "who_gho__indicators")
log = logging.getLogger(__name__)


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="who_gho_bronze",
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
    tags=["bronze", "who", "api"],
    doc_md=__doc__,
)
def who_gho_bronze() -> None:
    @task
    def extract(logical_date: datetime | None = None) -> dict:
        from ingestion.sources import who_gho

        version = (logical_date or datetime.utcnow()).strftime("%Y-%m-%d")
        return who_gho.extract(version)

    manifests = extract()
    for table in TABLES:

        @task(task_id=f"load_{table}")
        def load(manifests: dict, table: str = table, run_id: str | None = None) -> dict:
            from ingestion.sources import who_gho

            return who_gho.load(manifests, table, run_id=run_id or "")

        @task(task_id=f"validate_{table}", outlets=[Asset(f"iceberg://lakehouse/bronze/{table}")])
        def validate(result: dict) -> list[dict]:
            from ingestion.sources import who_gho

            return who_gho.validate(result)

        validate(load(manifests))


who_gho_bronze()
