"""Which Bronze loads are still missing on this machine (used by the ``bronze_bootstrap`` DAG).

A fresh ``docker compose up -d`` has empty Bronze tables; the bootstrap DAG asks this module
what is missing and triggers exactly those DAG runs. On a machine that already holds the data
the plan is empty, so the DAG is safe to run (or re-run after a failed load) at any time.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from common.config import Settings

NATALITY_YEARS = tuple(range(2020, 2026))  # MVP scope (2016-2019 out of scope)
NATALITY_TABLES = ("nchs__natality_us", "nchs__natality_territories")
LINKED_YEARS = (2023, 2024)  # 2024 period / 2023 cohort release
LINKED_TABLES = tuple(
    f"nchs__linked_{part}_{kind}" for kind in ("us", "territories") for part in ("den", "num")
)
# Not planned here: DAGs with their own schedule (who_gho/worldbank/unicef @monthly,
# physionet_tpehg @once) start by themselves when Airflow first sees them unpaused, so
# triggering them too would only load the same version twice.

Query = Callable[[str], list[tuple[Any, ...]]]


def _years(query: Query, schema: str, table: str) -> set[int]:
    return {int(r[0]) for r in query(f"SELECT DISTINCT data_year FROM {schema}.{table}")}  # noqa: S608


def plan(query: Query, schema: str) -> list[dict[str, Any]]:
    """Missing loads as TriggerDagRunOperator kwargs (``trigger_dag_id``, ``conf``)."""
    catalog, namespace = schema.split(".")
    sql = f"SELECT table_name FROM {catalog}.information_schema.tables WHERE table_schema = '{namespace}'"  # noqa: E501, S608 - names come from settings
    tables = {r[0] for r in query(sql)}

    def years(table: str) -> set[int]:
        return _years(query, schema, table) if table in tables else set()

    runs: list[dict[str, Any]] = []
    natality = [years(t) for t in NATALITY_TABLES]
    for year in NATALITY_YEARS:
        if any(year not in loaded for loaded in natality):
            runs.append({"trigger_dag_id": "nchs_natality_bronze", "conf": {"data_year": year}})
    if any(not set(LINKED_YEARS) <= years(t) for t in LINKED_TABLES):
        runs.append({"trigger_dag_id": "nchs_linked_bronze", "conf": {}})
    return runs


def trino_query(settings: Settings) -> Query:
    import trino

    def run(sql: str) -> list[tuple[Any, ...]]:
        conn = trino.dbapi.connect(
            host=settings.trino_host,
            port=settings.trino_port,
            user=settings.trino_user,
            catalog=settings.catalog,
        )
        try:
            cur = conn.cursor()
            cur.execute(sql)
            return [tuple(r) for r in cur.fetchall()]
        finally:
            conn.close()

    return run


def missing_loads(settings: Settings | None = None) -> list[dict[str, Any]]:
    settings = settings or Settings.from_env()
    return plan(trino_query(settings), f"{settings.catalog}.{settings.bronze_namespace}")


def describe(runs: Iterable[dict[str, Any]]) -> list[str]:
    return [f"{r['trigger_dag_id']} {r['conf'] or ''}".strip() for r in runs]
