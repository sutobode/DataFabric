"""M4: every core source is in Bronze with the documented row counts and no failed error check.

Runs on the live stack after the Bronze DAGs (docker compose --profile test run --rm e2e).
Expected counts come from the source documentation (User Guides, PhysioNet page), never from
the pipeline itself.
"""

from __future__ import annotations

import os

import pytest
import trino

from ingestion.sources import nchs_linked
from ingestion.sources.nchs_natality import KNOWN_ROW_DIFFS
from ingestion.tools.nchs_layout import EXPECTED_ROWS

CATALOG = os.environ.get("POLARIS_CATALOG", "lakehouse")
NCHS_YEARS = range(2020, 2026)  # Bronze scope agreed with the project owner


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


def counts_by_year(q, table: str) -> dict[int, int]:
    return dict(q(f"SELECT data_year, count(*) FROM bronze.{table} GROUP BY 1"))


@pytest.mark.parametrize(("table", "kind"), [("nchs__natality_us", "us"),
                                             ("nchs__natality_territories", "ps")])  # fmt: skip
def test_nchs_natality_counts_match_user_guides(q, table: str, kind: str) -> None:
    got = counts_by_year(q, table)
    for year in NCHS_YEARS:
        expected = KNOWN_ROW_DIFFS.get((year, kind), (EXPECTED_ROWS[year][kind],))[0]
        assert got.get(year) == expected, (table, year)


def test_nchs_linked_counts_match_user_guides(q) -> None:
    layout = nchs_linked.load_layout()
    for spec in layout.files:
        got = counts_by_year(q, spec.table)
        assert got.get(spec.data_year) == spec.expected_rows, spec.key
    cohort = q(
        "SELECT count(*) FROM bronze.nchs__linked_den_us "
        "WHERE data_year = 2023 AND trim(co_seqnum) <> ''"
    )[0][0]
    assert cohort == layout.cohort_deaths["expected"]


def test_tpehg_documented_split(q) -> None:
    assert q("SELECT count(*) FROM bronze.physionet__tpehg_records")[0][0] == 300
    assert q("SELECT count(*) FROM bronze.physionet__tpehg_signals")[0][0] == 3600
    preterm = q(
        "SELECT count(*) FROM bronze.physionet__tpehg_records WHERE CAST(gestation AS DOUBLE) < 37"
    )[0][0]
    assert preterm == 38


@pytest.mark.parametrize(
    "table",
    ["unicef__nutrition_observations", "who_gho__observations", "who_gho__countries",
     "who_gho__indicators", "worldbank__wdi_observations", "worldbank__countries",
     "worldbank__indicators"],
)  # fmt: skip
def test_api_tables_loaded(q, table: str) -> None:
    assert q(f"SELECT count(*) FROM bronze.{table}")[0][0] > 0


def test_vietnam_reference_values(q) -> None:
    """Values checked by hand against the source APIs on 03/12/2026."""
    lbw = q(
        "SELECT obs_value FROM bronze.unicef__nutrition_observations WHERE ref_area = 'VNM' "
        "AND indicator = 'NT_BW_LBW' AND sex = '_T' AND time_period = '2020' "
        "AND _source_version = (SELECT max(_source_version) "
        "FROM bronze.unicef__nutrition_observations)"
    )
    assert [row[0] for row in lbw] == ["6.3112"]


def test_latest_batches_have_no_failed_error_checks(q) -> None:
    """Every table's most recent batch passed all error-level DQ checks."""
    failed = q(
        "WITH latest AS (SELECT table_name, max_by(batch_id, checked_at) AS batch_id "
        "FROM bronze._dq_results GROUP BY 1) "
        "SELECT d.table_name, d.check_name FROM bronze._dq_results d "
        "JOIN latest l ON d.batch_id = l.batch_id "
        "WHERE d.severity = 'error' AND NOT d.success"
    )
    assert failed == []
