"""bronze_bootstrap planning: trigger exactly the missing Bronze loads."""

from __future__ import annotations

from typing import Any

from ingestion import bootstrap


def fake_query(tables: dict[str, set[int]]) -> bootstrap.Query:
    """tables: Bronze table name -> loaded data_year values."""

    def run(sql: str) -> list[tuple[Any, ...]]:
        if "information_schema.tables" in sql:
            return [(t,) for t in tables]
        name = sql.split("FROM lakehouse.bronze.")[1].split()[0]
        return [(str(y),) for y in tables[name]]  # Bronze keeps codes as strings

    return run


def full() -> dict[str, set[int]]:
    years = set(bootstrap.NATALITY_YEARS)
    tables: dict[str, set[int]] = dict.fromkeys(bootstrap.NATALITY_TABLES, years)
    tables |= {t: set(bootstrap.LINKED_YEARS) for t in bootstrap.LINKED_TABLES}
    return tables


def test_fresh_machine_triggers_everything() -> None:
    runs = bootstrap.plan(fake_query({}), "lakehouse.bronze")
    natality = [
        r["conf"]["data_year"] for r in runs if r["trigger_dag_id"] == "nchs_natality_bronze"
    ]
    assert natality == list(bootstrap.NATALITY_YEARS)
    others = {r["trigger_dag_id"] for r in runs} - {"nchs_natality_bronze"}
    assert others == {"nchs_linked_bronze"}  # scheduled DAGs start by themselves


def test_loaded_machine_triggers_nothing() -> None:
    assert bootstrap.plan(fake_query(full()), "lakehouse.bronze") == []


def test_only_gaps_are_triggered() -> None:
    tables = full()
    tables["nchs__natality_territories"] = set(bootstrap.NATALITY_YEARS) - {2021}
    tables["nchs__linked_num_us"] = {2024}
    runs = bootstrap.plan(fake_query(tables), "lakehouse.bronze")
    assert runs == [
        {"trigger_dag_id": "nchs_natality_bronze", "conf": {"data_year": 2021}},
        {"trigger_dag_id": "nchs_linked_bronze", "conf": {}},
    ]
