"""Controlled fault-injection benchmark on a 2021 NCHS sample -> silver.sim__* & dq_metrics.

Manual validation DAG (schedule=None, paused upon creation). Builds isolated `silver.sim__*`
tables from the 2021 Silver staging table, injects all contract 9.4 error scenarios, verifies
100 % recall and precision per gate, and appends `source_system = 'sim_nchs_2021'` evaluation
rows to `silver.dq_metrics` without touching `silver.birth_event`.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.sdk import dag, task

log = logging.getLogger(__name__)


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="silver_sim_validation",
    schedule=None,
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=2),
        "on_failure_callback": _alert,
    },
    tags=["silver", "simulation", "dq", "dbt"],
    doc_md=__doc__,
)
def silver_sim_validation() -> None:
    @task.bash(pool="spark_heavy")
    def dbt_build_silver_sim() -> str:
        return "\n".join(
            [
                "set -euo pipefail",
                "dbt build -s silver_sim --threads 1",
            ]
        )

    dbt_build_silver_sim()


silver_sim_validation()
