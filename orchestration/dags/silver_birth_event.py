"""bronze.nchs__natality_* -> silver.birth_event, maternal_factor, quarantine__birth_event.

Runs when a Bronze NCHS Natality load has passed its DQ (Asset), or by hand with
params {"data_years": [2022]}. Builds one year per dbt invocation (Trino has 512 MB of
query memory), seeds + models + tests of the silver selector; a failing error-level gate
(G01, G02, G10, ...) fails the task, and the Silver Assets are only emitted on success.
Contract: docs/silver/contract.md. Logic lives in transform/dbt; this file only orchestrates.

2025 is the locked test year (contract 1.3): pass it explicitly, from a tagged contract.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.sdk import Asset, Param, dag, task

log = logging.getLogger(__name__)

BRONZE = [
    Asset("iceberg://lakehouse/bronze/nchs__natality_us"),
    Asset("iceberg://lakehouse/bronze/nchs__natality_territories"),
]
SILVER = [
    Asset("iceberg://lakehouse/silver/birth_event"),
    Asset("iceberg://lakehouse/silver/quarantine__birth_event"),
    Asset("iceberg://lakehouse/silver/maternal_factor"),
    Asset("iceberg://lakehouse/silver/dq_metrics"),
]
DEFAULT_YEARS = [2021]  # vertical slice first; extend to 2022-2024 once the gates are stable


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="silver_birth_event",
    schedule=BRONZE,
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=True,  # enable once Member 3/4/5 have reviewed the contract
    max_active_runs=1,
    params={"data_years": Param(DEFAULT_YEARS, type="array", items={"type": "integer"})},
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": _alert,
    },
    tags=["silver", "nchs", "dbt"],
    doc_md=__doc__,
)
def silver_birth_event() -> None:
    @task.bash(pool="spark_heavy", outlets=SILVER)
    def dbt_build_silver(params: dict | None = None) -> str:
        years = [int(y) for y in (params or {}).get("data_years", DEFAULT_YEARS)]
        steps = ["set -euo pipefail", "dbt seed -s ref__nchs_code ref__kpi_reference"]
        # "silver" selects models/silver and tests/silver (seeds are loaded above). Do not add
        # --exclude resource_type:seed: eager indirect selection would also drop gate G10.
        # --threads 1: two NCHS models in parallel (512 MB each) exhausted Trino's 1 GB heap
        # and restarted it (java.lang.OutOfMemoryError, 2026-12-07).
        steps += [f"dbt build -s silver --threads 1 --vars '{{data_years: [{y}]}}'" for y in years]
        return "\n".join(steps)

    dbt_build_silver()


silver_birth_event()
