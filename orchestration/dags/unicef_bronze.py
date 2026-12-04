"""UNICEF SDMX low-birth-weight indicators -> bronze.unicef__nutrition_observations.

extract: download CSV once per version into raw-files (+ SHA-256 manifest)
load:    checksum + header checks, overwrite the version partition via Spark Connect
validate: GX checks on Trino; error-level failure fails the run
Logic lives in ingestion/sources/unicef.py; this file only orchestrates.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.sdk import Asset, dag, task

BRONZE_ASSET = Asset("iceberg://lakehouse/bronze/unicef__nutrition_observations")
log = logging.getLogger(__name__)


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="unicef_bronze",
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
    tags=["bronze", "unicef", "api"],
    doc_md=__doc__,
)
def unicef_bronze() -> None:
    @task
    def extract(logical_date: datetime | None = None) -> dict:
        from ingestion.sources import unicef

        version = (logical_date or datetime.utcnow()).strftime("%Y-%m-%d")
        return unicef.extract(version)

    @task
    def load(manifest: dict, run_id: str | None = None) -> dict:
        from ingestion.sources import unicef

        return unicef.load(manifest, run_id=run_id or "")

    @task(outlets=[BRONZE_ASSET])
    def validate(result: dict) -> list[dict]:
        from ingestion.sources import unicef

        return unicef.validate(result)

    validate(load(extract()))


unicef_bronze()
