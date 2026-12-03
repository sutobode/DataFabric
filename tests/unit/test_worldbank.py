"""Unit tests for World Bank WDI + shared JSON helpers (synthetic fixture, no network/stack)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ingestion import jsonapi
from ingestion.sources import worldbank as wb

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "worldbank_sample.json"


def _manifest(rows: int) -> wb.framework.RawManifest:
    return wb.framework.RawManifest(
        source="worldbank", dataset="wdi_x", version="v", url="u", file_name="f", bucket="b",
        key="k", sha256="x", size=1, rows=rows, retrieved_at="t",
    )  # fmt: skip


def test_parse_flattens_and_keeps_text() -> None:
    meta, records = wb.parse(FIXTURE)
    assert meta["total"] == "3"
    assert set(records[0]) <= set(wb.OBSERVATION_FIELDS)
    rows = jsonapi.rows_for(records, wb.OBSERVATION_FIELDS)
    first = dict(zip(wb.OBSERVATION_FIELDS, rows[0], strict=True))
    assert first["indicator__id"] == "SH.DYN.NMRT"
    assert first["value"] == "8.80"  # original text
    assert first["decimal"] == "0"
    second = dict(zip(wb.OBSERVATION_FIELDS, rows[1], strict=True))
    assert second["value"] is None  # no data -> NULL, row kept


def test_raw_checks() -> None:
    meta, records = wb.parse(FIXTURE)
    table = wb.TABLES["worldbank__wdi_observations"]
    ok = wb.raw_checks(meta, records, table, _manifest(3), "x", batch_id="b")
    assert all(r.success for r in ok)
    paged = {**meta, "pages": "2"}
    bad = wb.raw_checks(paged, records[:2], table, _manifest(2), "y", batch_id="b")
    assert {r.check_name.split(":")[1] for r in bad if not r.success} == {
        "raw_sha256_matches_manifest",
        "single_complete_page",
    }


def test_parse_rejects_error_response(tmp_path: Path) -> None:
    path = tmp_path / "err.json"
    path.write_text('[{"message": [{"id": "120", "value": "Invalid value"}]}]', encoding="utf-8")
    with pytest.raises(ValueError, match="unexpected"):
        wb.parse(path)


def test_parse_no_data(tmp_path: Path) -> None:
    path = tmp_path / "empty.json"
    path.write_text('[{"page": 1, "pages": 0, "total": 0}, null]', encoding="utf-8")
    assert wb.parse(path)[1] == []


def test_indicator_list_and_calls() -> None:
    codes = wb.indicators()
    assert "SH.DYN.NMRT" in codes and "SH.STA.BRTW.ZS" not in codes
    calls = wb.calls()
    assert len(calls) == 2 * len(codes) + 1
    assert len({c.dataset for c in calls}) == len(calls)
    assert {c.table for c in calls} == set(wb.TABLES)


def test_flatten_and_columns() -> None:
    flat = jsonapi.flatten({"a": {"b": {"c": 1}}, "d": [1, 2]})
    assert flat == {"a__b__c": 1, "d": [1, 2]}
    assert jsonapi.to_text([1, 2]) == "[1, 2]"
    cols = jsonapi.columns_for(wb.COUNTRY_FIELDS)
    assert cols[3].comment == "JSON path: region.id"
    with pytest.raises(ValueError):
        jsonapi.columns_for(["A", "a"])
