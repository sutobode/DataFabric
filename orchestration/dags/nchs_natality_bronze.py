"""CDC NCHS Natality (fixed width) -> bronze.nchs__natality_territories / nchs__natality_us.

One run loads one ``data_year`` (param, 2016-2025): territories file first (small, catches
layout problems fast), then the US file (~3.6M records, ~4.8 GB unzipped).

extract -> stage -> load -> validate per file; logic lives in ingestion/sources/nchs_natality.py.
Re-running a year is idempotent: the raw zip is reused when unchanged and the ``data_year``
partition is overwritten.

Backfill (one year at a time, RAM budget ADR 0007):
    airflow dags trigger nchs_natality_bronze --conf '{"data_year": 2024}'
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.sdk import Asset, Param, chain, dag, task

ASSETS = {
    "ps": Asset("iceberg://lakehouse/bronze/nchs__natality_territories"),
    "us": Asset("iceberg://lakehouse/bronze/nchs__natality_us"),
}
log = logging.getLogger(__name__)


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="nchs_natality_bronze",
    schedule=None,  # NCHS publishes once a year; trigger per data_year
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=False,  # fresh machine: runs without clicking "unpause"
    max_active_runs=1,
    params={"data_year": Param(2025, type="integer", minimum=2016, maximum=2025)},
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
        "execution_timeout": timedelta(hours=2),
        "on_failure_callback": _alert,
    },
    tags=["bronze", "nchs", "fixed-width"],
    doc_md=__doc__,
)
def nchs_natality_bronze() -> None:
    previous = None
    for kind in ("ps", "us"):

        @task(task_id=f"extract_{kind}")
        def extract(kind: str = kind, params: dict | None = None) -> dict:
            from ingestion.sources import nchs_natality

            return nchs_natality.extract(int((params or {})["data_year"]), kind)

        @task(task_id=f"stage_{kind}")
        def stage(manifest: dict) -> dict:
            from ingestion.sources import nchs_natality

            return nchs_natality.stage(manifest)

        @task(task_id=f"load_{kind}", pool="spark_heavy")  # one multi-GB load at a time
        def load(staged: dict, run_id: str | None = None) -> dict:
            from ingestion.sources import nchs_natality

            return nchs_natality.load(staged, run_id=run_id or "")

        @task(task_id=f"validate_{kind}", outlets=[ASSETS[kind]])
        def validate(result: dict) -> list[dict]:
            from ingestion.sources import nchs_natality

            return nchs_natality.validate(result)

        first = extract()
        last = validate(load(stage(first)))
        if previous is not None:
            chain(previous, first)
        previous = last


nchs_natality_bronze()
