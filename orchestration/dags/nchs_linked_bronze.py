"""CDC NCHS Linked Birth/Infant Death (2024 period / 2023 cohort) -> 4 Bronze tables.

Per zip (territories first: small, catches layout problems fast; then US): extract once, then
for each of its 4 members stage -> load -> validate, one member at a time (RAM budget ADR 0007).
Re-running is idempotent: the raw zip is reused when unchanged, ``data_year`` partitions are
overwritten. Logic lives in ingestion/sources/nchs_linked.py; this file only orchestrates.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from airflow.sdk import Asset, chain, dag, task

# Static copy of the release's file keys (ingestion/schemas/nchs_linked/2024PE2023CO.yaml);
# a unit test keeps both in sync. Order = load order.
FILES = (
    "ps_num_2024", "ps_num_2023", "ps_den_2024", "ps_den_2023",
    "us_num_2024", "us_num_2023", "us_den_2024", "us_den_2023",
)  # fmt: skip
TABLES = {"us": "us", "ps": "territories"}
log = logging.getLogger(__name__)


def _alert(context: dict) -> None:
    ti = context.get("task_instance")
    log.error(
        "DATAFABRIC ALERT: %s failed (run %s)", ti.task_id if ti else "?", context.get("run_id")
    )


@dag(
    dag_id="nchs_linked_bronze",
    schedule=None,  # one release per year; trigger by hand (see nchs_natality_release_check)
    start_date=datetime(2026, 12, 1),
    catchup=False,
    is_paused_upon_creation=False,  # fresh machine: runs without clicking "unpause"
    max_active_runs=1,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=5),
        "on_failure_callback": _alert,
        "execution_timeout": timedelta(hours=2),
    },
    tags=["bronze", "nchs", "fixed-width"],
    doc_md=__doc__,
)
def nchs_linked_bronze() -> None:
    steps = []
    manifests = {}
    for file_key in FILES:
        kind, part, _year = file_key.split("_")
        if kind not in manifests:

            @task(task_id=f"extract_{kind}")
            def extract(kind: str = kind) -> dict:
                from ingestion.sources import nchs_linked

                return nchs_linked.extract(kind)

            manifests[kind] = extract()
            steps.append(manifests[kind])

        @task(task_id=f"stage_{file_key}")
        def stage(manifest: dict, file_key: str = file_key) -> dict:
            from ingestion.sources import nchs_linked

            return nchs_linked.stage(manifest, file_key)

        @task(task_id=f"load_{file_key}", pool="spark_heavy")  # one multi-GB load at a time
        def load(staged: dict, run_id: str | None = None) -> dict:
            from ingestion.sources import nchs_linked

            return nchs_linked.load(staged, run_id=run_id or "")

        @task(
            task_id=f"validate_{file_key}",
            outlets=[Asset(f"iceberg://lakehouse/bronze/nchs__linked_{part}_{TABLES[kind]}")],
        )
        def validate(result: dict) -> list[dict]:
            from ingestion.sources import nchs_linked

            return nchs_linked.validate(result)

        staged = stage(manifests[kind])
        loaded = load(staged)
        steps += [staged, loaded, validate(loaded)]
    chain(*steps)


nchs_linked_bronze()
