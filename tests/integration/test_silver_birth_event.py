"""End-to-end test of the Silver NCHS Natality dbt pipeline on the 16-row synthetic fixture.

Builds isolated `silver.zz_fix_<id>_*` tables via dbt `table_prefix` + `nchs_source_prefix` so
neither `bronze.*` nor the real `silver.*` tables are touched, runs all dbt tests, and checks
every missing state (contract 3.2) and every record/table quality gate (contract 8).
"""

from __future__ import annotations

import json
import os
import subprocess
import uuid
from pathlib import Path

import pytest
import trino

CATALOG = os.environ.get("POLARIS_CATALOG", "lakehouse")
FIXTURE_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "nchs_natality_silver_16rows.json"

SILVER_RELATIONS = [
    "ref__nchs_code",
    "ref__kpi_reference",
    "stg_nchs_natality__hashed",
    "stg_nchs_natality",
    "birth_event",
    "maternal_factor",
    "quarantine__birth_event",
    "dq_metrics",
]


def _sql_literal(val: str | None) -> str:
    if val is None:
        return "CAST(NULL AS VARCHAR)"
    escaped = val.replace("'", "''")
    return f"'{escaped}'"


@pytest.fixture(scope="module")
def conn():
    c = trino.dbapi.connect(
        host=os.environ.get("TRINO_HOST", "trino"), port=8080, user="e2e", catalog=CATALOG
    )
    yield c
    c.close()


def _query_dicts(conn, sql: str) -> list[dict]:
    cur = conn.cursor()
    cur.execute(sql)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row, strict=True)) for row in cur.fetchall()]


def _exec(conn, sql: str) -> None:
    cur = conn.cursor()
    cur.execute(sql)
    cur.fetchall()


@pytest.fixture(scope="module")
def fixture_build(conn):
    spec = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    defaults: dict[str, str | None] = spec["defaults"]
    col_names = list(defaults.keys())
    year = int(spec["data_year"])
    tag = f"zz_fix_{uuid.uuid4().hex[:8]}_"
    src_tag = f"{tag}src_"

    by_kind: dict[str, list[dict[str, str | None]]] = {"us": [], "territories": []}
    for row in spec["rows"]:
        merged = {**defaults, **row["overrides"]}
        by_kind[row["kind"]].append(merged)

    created_tables = [f"{CATALOG}.silver.{src_tag}us", f"{CATALOG}.silver.{src_tag}territories"]
    created_tables += [f"{CATALOG}.silver.{tag}{rel}" for rel in SILVER_RELATIONS]

    try:
        for kind, kind_rows in by_kind.items():
            tbl = f"{CATALOG}.silver.{src_tag}{kind}"
            selects = []
            for idx, r in enumerate(kind_rows, start=1):
                raw_exprs = ", ".join(f"{_sql_literal(r[c])} AS {c}" for c in col_names)
                selects.append(
                    f"SELECT 'nchs' AS _source, "
                    f"'s3://raw-files/fixture/{kind}.zip' AS _source_file, "
                    f"'Nat2021Fixture' AS _source_version, current_timestamp AS _ingested_at, "
                    f"'batch-fix-{kind}' AS _batch_id, {year} AS data_year, {raw_exprs}"
                    + ("" if idx > 0 else "")
                )
            _exec(conn, f"CREATE TABLE {tbl} AS {' UNION ALL '.join(selects)}")

        dbt_vars = json.dumps(
            {
                "table_prefix": tag,
                "nchs_source_prefix": src_tag,
                "data_years": [year],
                "kpi_reference_check": False,
            }
        )
        seed_cmd = [
            "dbt",
            "seed",
            "-s",
            "ref__nchs_code",
            "ref__kpi_reference",
            "--vars",
            dbt_vars,
        ]
        res_seed = subprocess.run(seed_cmd, capture_output=True, text=True, timeout=300)
        assert res_seed.returncode == 0, res_seed.stdout[-3000:] + res_seed.stderr[-1000:]

        build_cmd = ["dbt", "build", "-s", "silver", "--threads", "1", "--vars", dbt_vars]
        res_build = subprocess.run(build_cmd, capture_output=True, text=True, timeout=600)
        assert res_build.returncode == 0, res_build.stdout[-4000:] + res_build.stderr[-1000:]

        yield tag
    finally:
        for tbl in reversed(created_tables):
            _exec(conn, f"DROP TABLE IF EXISTS {tbl}")


def test_silver_16row_reconciliation_and_cohorts(conn, fixture_build: str) -> None:
    tag = fixture_build
    be = _query_dicts(conn, f"SELECT * FROM {CATALOG}.silver.{tag}birth_event")
    mf = _query_dicts(conn, f"SELECT * FROM {CATALOG}.silver.{tag}maternal_factor")
    qr = _query_dicts(conn, f"SELECT * FROM {CATALOG}.silver.{tag}quarantine__birth_event")

    # 16 input rows - 1 excluded by G03 (r11) = 15 rows in birth_event & maternal_factor (1-1)
    assert len(be) == 15
    assert len(mf) == 15
    assert {r["record_key"] for r in be} == {r["record_key"] for r in mf}

    excluded = [r for r in qr if r["action"] == "excluded"]
    assert len(excluded) == 1
    assert excluded[0]["rule_id"] == "G03"

    # Territories row (r07) vs US foreign resident row (r06)
    terr = [r for r in be if r["geo_scope"] == "TERRITORY"]
    assert len(terr) == 1
    assert terr[0]["territory_code"] == "PR"
    assert terr[0]["in_us_total"] is False
    assert terr[0]["in_cohort_resident"] is True

    foreign_us = [r for r in be if r["residence_status"] == "4"]
    assert len(foreign_us) == 1
    assert foreign_us[0]["in_cohort_occurrence"] is True
    assert foreign_us[0]["in_cohort_resident"] is False
    assert foreign_us[0]["in_us_total"] is True


def test_silver_16row_covers_all_seven_missing_states(conn, fixture_build: str) -> None:
    tag = fixture_build
    be = _query_dicts(conn, f"SELECT * FROM {CATALOG}.silver.{tag}birth_event")
    mf = _query_dicts(conn, f"SELECT * FROM {CATALOG}.silver.{tag}maternal_factor")

    observed_states: set[str] = set()
    for rows in (be, mf):
        for r in rows:
            for col, val in r.items():
                if (
                    col.endswith("_status")
                    and col not in {"residence_status", "marital_status"}
                    and isinstance(val, str)
                ):
                    observed_states.add(val)

    assert observed_states == {
        "valid",
        "imputed",
        "unknown",
        "not_reported",
        "not_applicable",
        "invalid",
        "not_in_layout",
    }

    # Unknown gestational age / birth weight (r09) + invalid (r13) -> NULL outcomes
    null_ptb = [r for r in be if r["is_preterm"] is None]
    assert {r["gestational_age_status"] for r in null_ptb} == {"unknown", "invalid"}

    # Nested LBW flags on r02 (850 g -> elbw, vlbw, lbw all True)
    elbw = [r for r in be if r["birth_weight_g"] == 850]
    assert len(elbw) == 1
    assert (elbw[0]["is_lbw"], elbw[0]["is_vlbw"], elbw[0]["is_elbw"]) == (True, True, True)


def test_silver_16row_quality_gates_and_before_after_metrics(conn, fixture_build: str) -> None:
    tag = fixture_build
    be = _query_dicts(conn, f"SELECT * FROM {CATALOG}.silver.{tag}birth_event")
    qr = _query_dicts(conn, f"SELECT * FROM {CATALOG}.silver.{tag}quarantine__birth_event")
    dq = _query_dicts(conn, f"SELECT * FROM {CATALOG}.silver.{tag}dq_metrics")

    by_rule: dict[str, int] = {}
    for r in qr:
        by_rule[r["rule_id"]] = by_rule.get(r["rule_id"], 0) + 1

    # G03: 1 excluded (r11)
    # G04: 3 nulled on r12 (sex, dplural, restatus)
    # G05: 3 nulled on r13 (oegest_comb, combgest, dbwt) - must NOT double-report G06/G07!
    # G06: 1 flagged on r14; G07: 1 flagged on r14
    # G09: 1 flagged on r15 (r03 has DPLURAL=4, SETORDER_R=5 -> not flagged)
    # G11: 2 flagged (r01 and r16 identical pair, distinct record_key)
    assert by_rule == {"G03": 1, "G04": 3, "G05": 3, "G06": 1, "G07": 1, "G09": 1, "G11": 2}

    dups = [r for r in be if "exact_duplicate_row" in (r["quality_flags"] or [])]
    assert len(dups) == 2
    assert len({r["record_key"] for r in dups}) == 2

    # dq_metrics has both stages and demonstrates before vs after cleaning difference
    stages = {r["stage"] for r in dq}
    assert stages == {"before_cleaning", "after_cleaning"}
    bw_means = {
        r["stage"]: r["metric_value"]
        for r in dq
        if r["source_file_kind"] == "us"
        and r["variable"] == "birth_weight_g"
        and r["metric"] == "mean"
    }
    # Before cleaning includes 9999 (unknown) and 9000 (invalid); after cleaning drops both
    assert bw_means["before_cleaning"] > bw_means["after_cleaning"]
