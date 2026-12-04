"""Silver/Gold ELT works out of the box: dbt reaches Trino, Silver/Gold tables can be
created, merged into and dropped (needs drop-with-purge on the Polaris catalog), and the
bootstrap DAG has nothing left to load on a machine whose Bronze is complete."""

from __future__ import annotations

import os
import subprocess
import uuid

import pytest
import trino

from ingestion import bootstrap

CATALOG = os.environ.get("POLARIS_CATALOG", "lakehouse")


@pytest.fixture(scope="module")
def q():
    conn = trino.dbapi.connect(
        host=os.environ.get("TRINO_HOST", "trino"), port=8080, user="e2e", catalog=CATALOG
    )

    def run(sql: str) -> list[tuple]:
        cur = conn.cursor()
        cur.execute(sql)
        return cur.fetchall()

    return run


def test_dbt_connects_to_trino() -> None:
    out = subprocess.run(["dbt", "debug"], capture_output=True, text=True, timeout=300)
    assert out.returncode == 0, out.stdout[-2000:]
    assert "All checks passed" in out.stdout


@pytest.mark.parametrize("namespace", ["silver", "gold"])
def test_create_merge_drop_table(q, namespace: str) -> None:
    table = f"{CATALOG}.{namespace}.zz_e2e_{uuid.uuid4().hex[:8]}"
    q(f"CREATE TABLE {table} AS SELECT 1 AS id, 'a' AS v")
    try:
        q(
            f"MERGE INTO {table} t USING (VALUES (1, 'b'), (2, 'c')) s(id, v) ON t.id = s.id "
            "WHEN MATCHED THEN UPDATE SET v = s.v WHEN NOT MATCHED THEN INSERT VALUES (s.id, s.v)"
        )
        assert q(f"SELECT id, v FROM {table} ORDER BY id") == [[1, "b"], [2, "c"]]
    finally:
        q(f"DROP TABLE {table}")
    name = table.rsplit(".", 1)[1]
    assert not q(f"SHOW TABLES FROM {CATALOG}.{namespace} LIKE '{name}'")


def test_bronze_complete_nothing_to_bootstrap(q) -> None:
    assert bootstrap.plan(q, f"{CATALOG}.bronze") == []
