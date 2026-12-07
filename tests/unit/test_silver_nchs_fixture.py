"""Unit tests for the 16-row NCHS Natality Silver fixture, seeds and DAG metadata (no stack)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from ingestion.sources import nchs_natality as nchs

REPO = Path(__file__).resolve().parents[2]
FIXTURE_PATH = REPO / "tests" / "fixtures" / "nchs_natality_silver_16rows.json"
SEEDS_DIR = REPO / "transform" / "dbt" / "seeds"
MISSING_STATES = {
    "valid",
    "imputed",
    "unknown",
    "not_reported",
    "not_applicable",
    "invalid",
    "not_in_layout",
}


def load_fixture_rows() -> tuple[int, list[dict]]:
    spec = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    defaults = spec["defaults"]
    expanded = []
    for item in spec["rows"]:
        values = {**defaults, **item["overrides"]}
        expanded.append(
            {
                "id": item["id"],
                "kind": item["kind"],
                "purpose": item["purpose"],
                "columns": values,
            }
        )
    return int(spec["data_year"]), expanded


def test_fixture_has_16_rows_and_matches_bronze_schema() -> None:
    year, rows = load_fixture_rows()
    assert year == 2021
    assert len(rows) == 16
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids))
    assert {r["kind"] for r in rows} == {"us", "territories"}

    bronze_cols = {c.name.lower() for c in nchs.table_columns()}
    layout_2021 = {f.name.lower() for f in nchs.load_layout(2021).fields}
    for row in rows:
        cols = row["columns"]
        assert set(cols) <= bronze_cols
        # f_bfacil was introduced in 2022 and must be NULL in 2021
        assert "f_bfacil" not in layout_2021
        assert cols["f_bfacil"] is None
        assert "f_facility" in layout_2021
        for k, v in cols.items():
            assert v is None or isinstance(v, str), f"{row['id']}.{k} must be str or None"


def test_fixture_covers_duplicate_pair_and_all_gate_scenarios() -> None:
    _, rows = load_fixture_rows()
    by_id = {r["id"]: r for r in rows}
    # r01 and r16 must have identical source column values to exercise G11 + G02 dup_ordinal
    assert (
        by_id["r01_valid_term_normal_dup_a"]["columns"]
        == (by_id["r16_exact_duplicate_of_r01"]["columns"])
    )
    purposes = " ".join(r["purpose"] for r in rows)
    for token in ("G03", "G04", "G05", "G06", "G07", "G09", "G11", "not_in_layout", "imputed"):
        assert token in purposes


def test_ref_nchs_code_seed_integrity() -> None:
    with (SEEDS_DIR / "ref__nchs_code.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) >= 75
    keys = [(r["variable"], r["code"], r["valid_from_year"]) for r in rows]
    assert len(keys) == len(set(keys)), "seed primary key must be unique"
    for r in rows:
        assert r["missing_state"] in MISSING_STATES
        assert int(r["valid_from_year"]) <= int(r["valid_to_year"])
        assert r["label_en"].strip() != ""


def test_ref_kpi_reference_seed_covers_2020_2025() -> None:
    with (SEEDS_DIR / "ref__kpi_reference.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    pairs = {(int(r["data_year"]), r["metric"]): float(r["expected_pct"]) for r in rows}
    for yr in range(2020, 2026):
        assert (yr, "ptb_rate") in pairs
        assert (yr, "lbw_rate") in pairs
    assert pairs[(2021, "ptb_rate")] == 10.48
    assert pairs[(2021, "lbw_rate")] == 8.52
