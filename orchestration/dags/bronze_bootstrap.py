"""Fill Bronze on a fresh machine: trigger every Bronze load that is still missing.

Runs once by itself right after the first ``docker compose up -d`` (``@once``, created
unpaused). It asks Trino what is already loaded (ingestion/bootstrap.py) and triggers only the
missing runs: NCHS Natality 2020-2025 (one run per year) and NCHS Linked. The scheduled DAGs
(WHO, World Bank, UNICEF @monthly; PhysioNet TPEHG @once; streaming every 15 min) are created
unpaused and start by themselves. NCHS loads share the 1-slot ``spark_heavy`` pool, so they run
one after another (~6-7 h in total, unattended).

On a machine that already holds the data the plan is empty and nothing is triggered.
If a load fails (e.g. network), fix the cause and trigger this DAG again: it only re-runs gaps.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.providers.standard.operators.trigger_dagrun import TriggerDagRunOperator
from airflow.sdk import dag, task

log = logging.getLogger(__name__)


@dag(
    dag_id="bronze_bootstrap",
    schedule="@once",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    max_active_runs=1,
    is_paused_upon_creation=False,
    default_args={"retries": 3, "retry_delay": timedelta(minutes=2)},
    tags=["bronze", "bootstrap"],
    doc_md=__doc__,
)
def bronze_bootstrap() -> None:
    @task
    def plan() -> list[dict]:
        from ingestion import bootstrap

        runs = bootstrap.missing_loads()
        log.info("missing Bronze loads: %s", bootstrap.describe(runs) or "none")
        return runs

    TriggerDagRunOperator.partial(task_id="trigger_load").expand_kwargs(plan())


bronze_bootstrap()
