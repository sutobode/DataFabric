"""Kafka physionet.tpehg.signal -> bronze.stream__tpehg_signal, every 15 minutes.

Each run starts a Structured Streaming query through Spark Connect with
``trigger(availableNow=True)``: it consumes everything not yet in the checkpoint, writes it to
Iceberg and stops (ADR 0007: no query kept running). Re-running is safe: the checkpoint
guarantees exactly-once. Logic lives in streaming/tpehg_signal_bronze.py.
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
    dag_id="stream_tpehg_signal_bronze",
    schedule="*/15 * * * *",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=False,  # fresh machine: runs without clicking "unpause"
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=2),
        "on_failure_callback": _alert,
        "execution_timeout": timedelta(minutes=30),
    },
    tags=["bronze", "streaming", "kafka", "physionet"],
    doc_md=__doc__,
)
def stream_tpehg_signal_bronze() -> None:
    @task(outlets=[Asset("iceberg://lakehouse/bronze/stream__tpehg_signal")])
    def consume(run_id: str | None = None) -> dict:
        from streaming import tpehg_signal_bronze

        return tpehg_signal_bronze.run(run_id=run_id or "")

    consume()


stream_tpehg_signal_bronze()
