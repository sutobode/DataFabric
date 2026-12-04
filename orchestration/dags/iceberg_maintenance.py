"""Weekly Iceberg maintenance of every Bronze, Silver and Gold table (common/iceberg_maintenance).

compaction (streaming tables) + rewrite_manifests always; expire_snapshots and
remove_orphan_files only **delete** when the Airflow Variable
``iceberg_maintenance_apply_deletes`` is ``true`` (CLAUDE.md: no snapshot deletion without
confirmation). Otherwise the run reports what would be deleted (orphans via dry_run).
Uses the ``spark_heavy`` pool: never runs together with a multi-GB NCHS load.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.sdk import Variable, dag, task

log = logging.getLogger(__name__)


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="iceberg_maintenance",
    schedule="0 3 * * 0",  # Sunday 03:00 UTC
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=False,  # fresh machine: runs without clicking "unpause"
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=10),
        "on_failure_callback": _alert,
        "execution_timeout": timedelta(hours=2),
    },
    tags=["maintenance", "iceberg"],
    doc_md=__doc__,
)
def iceberg_maintenance() -> None:
    @task(pool="spark_heavy")
    def maintain() -> list[dict]:
        from common import iceberg_maintenance as im

        apply = str(Variable.get("iceberg_maintenance_apply_deletes", "false")).lower() == "true"
        reports = im.run(apply_deletes=apply)
        for r in reports:
            log.info("maintenance %s", r)
        return reports

    maintain()


iceberg_maintenance()
