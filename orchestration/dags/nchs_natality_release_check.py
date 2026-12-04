"""Quarterly check for new or re-issued CDC NCHS Natality releases (no download, no write).

Fails (-> alert callback) when
- a loaded year's zip changed on the CDC FTP (size / Last-Modified): re-run
  ``nchs_natality_bronze`` with that ``data_year``;
- the next data year appeared: generate its layout YAML first (ingestion/tools/nchs_layout.py),
  then add the year to ``YEARS`` and load it.
Logic lives in ingestion/sources/nchs_natality.py (``release_check``).
"""

from __future__ import annotations

import logging
from datetime import datetime

from airflow.sdk import dag, task

log = logging.getLogger(__name__)


def _alert(context: dict) -> None:
    log.error(
        "DATAFABRIC ALERT: NCHS release check needs action (run %s): %s",
        context.get("run_id"),
        context.get("exception"),
    )


@dag(
    dag_id="nchs_natality_release_check",
    schedule="@quarterly",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=False,  # fresh machine: runs without clicking "unpause"
    max_active_runs=1,
    default_args={"retries": 0, "on_failure_callback": _alert},
    tags=["bronze", "nchs", "check"],
    doc_md=__doc__,
)
def nchs_natality_release_check() -> None:
    @task
    def release_check() -> dict:
        from ingestion.sources import nchs_natality

        return nchs_natality.release_check()

    release_check()


nchs_natality_release_check()
