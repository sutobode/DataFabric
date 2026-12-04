"""PhysioNet TPEHG 1.0.1 -> bronze.physionet__tpehg_records / physionet__tpehg_signals.

extract:  release zip + SHA256SUMS.txt into raw-files (once per version)
unpack:   verify every file against SHA256SUMS.txt, copy WFDB .hea/.dat to raw-files
          (input of the signal replayer), parse headers
load:     records + signals tables (version partition overwritten)
validate: GX on Trino + documented 38 preterm / 262 term split
The release is static, so the DAG runs once; re-run by triggering it manually.
Logic lives in ingestion/sources/physionet_tpehg.py; this file only orchestrates.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.sdk import Asset, dag, task

log = logging.getLogger(__name__)


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="physionet_tpehg_bronze",
    schedule="@once",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=False,  # fresh machine: runs without clicking "unpause"
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": _alert,
    },
    tags=["bronze", "physionet", "wfdb"],
    doc_md=__doc__,
)
def physionet_tpehg_bronze() -> None:
    @task
    def extract() -> dict:
        from ingestion.sources import physionet_tpehg

        return physionet_tpehg.extract()

    @task
    def unpack(manifests: dict, run_id: str | None = None) -> dict:
        from ingestion.sources import physionet_tpehg

        return physionet_tpehg.unpack(manifests, run_id=run_id or "")

    @task
    def load(unpacked: dict) -> dict:
        from ingestion.sources import physionet_tpehg

        return physionet_tpehg.load(unpacked)

    @task(
        outlets=[
            Asset("iceberg://lakehouse/bronze/physionet__tpehg_records"),
            Asset("iceberg://lakehouse/bronze/physionet__tpehg_signals"),
        ]
    )
    def validate(result: dict) -> list[dict]:
        from ingestion.sources import physionet_tpehg

        return physionet_tpehg.validate(result)

    validate(load(unpack(extract())))


physionet_tpehg_bronze()
