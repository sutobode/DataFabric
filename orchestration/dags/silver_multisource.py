"""bronze WHO / UNICEF / World Bank / NCHS Linked / TPEHG -> silver multi-source entities.

silver.country_indicator + ref__country (WHO GHO, UNICEF, World Bank WDI),
silver.infant_outcome (NCHS Linked numerator), silver.signal_record + signal_sample
(PhysioNet TPEHG, de-duplicated stream). Small tables rebuilt in full by one dbt build of the
silver_multisource selector (models + tests). Runs when any of the batch Bronze tables is
reloaded (Asset), or by hand. Contract: docs/silver/contract.md 0.3.0 sections 5.6-5.8.
Logic lives in transform/dbt/models/silver_multisource; this file only orchestrates.
"""

from __future__ import annotations

import logging
import operator
from datetime import datetime, timedelta
from functools import reduce

from airflow.sdk import Asset, dag, task

log = logging.getLogger(__name__)

BRONZE = [
    Asset(f"iceberg://lakehouse/bronze/{t}")
    for t in (
        "who_gho__observations",
        "unicef__nutrition_observations",
        "worldbank__wdi_observations",
        "nchs__linked_num_us",
        "nchs__linked_num_territories",
        "physionet__tpehg_records",
    )
]
# stream__tpehg_signal is left out on purpose: it is emitted every 15 minutes and would
# rebuild these tables all day; the stream is picked up by the next batch-triggered run or a
# manual run.
SILVER = [
    Asset(f"iceberg://lakehouse/silver/{t}")
    for t in (
        "country_indicator",
        "ref__country",
        "infant_outcome",
        "signal_record",
        "signal_sample",
    )
]


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="silver_multisource",
    schedule=reduce(operator.or_, BRONZE),  # any one of the Bronze Assets (OR, not AND)
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=True,  # enable with silver_birth_event once the contract is approved
    max_active_runs=1,
    default_args={
        "retries": 1,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": _alert,
    },
    tags=["silver", "who", "unicef", "worldbank", "nchs_linked", "tpehg", "dbt"],
    doc_md=__doc__,
)
def silver_multisource() -> None:
    @task.bash(pool="spark_heavy", outlets=SILVER)
    def dbt_build_silver_multisource() -> str:
        return "dbt build -s silver_multisource --threads 1"

    dbt_build_silver_multisource()


silver_multisource()
