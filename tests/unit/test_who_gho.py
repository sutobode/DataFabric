"""Unit tests for the WHO GHO source module (synthetic fixture, no network/stack)."""

from __future__ import annotations

from pathlib import Path

import pytest

from ingestion import jsonapi
from ingestion.sources import who_gho

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "who_gho_sample.json"


def test_read_odata_keeps_numbers_as_text() -> None:
    doc, records = who_gho.read_odata(FIXTURE)
    assert "@odata.context" in doc
    assert len(records) == 3
    rows = jsonapi.rows_for(records, who_gho.OBSERVATION_FIELDS)
    by_field = dict(zip(who_gho.OBSERVATION_FIELDS, rows[0], strict=True))
    assert by_field["NumericValue"] == "9.90"  # original text, not float 9.9
    assert by_field["Id"] == "1"
    assert by_field["TimeDim"] == "2000"
    assert by_field["Dim1"] is None  # JSON null stays NULL
    assert dict(zip(who_gho.OBSERVATION_FIELDS, rows[2], strict=True))["Value"] == "127 855"


def test_to_text() -> None:
    assert jsonapi.to_text(None) is None
    assert jsonapi.to_text(True) == "true"
    assert jsonapi.to_text({"a": 1}) == '{"a": 1}'


def test_datasets_and_groups_consistent() -> None:
    grouped = [k for keys in who_gho.TABLE_GROUPS.values() for k in keys]
    assert sorted(grouped) == sorted(who_gho.DATASETS)
    for table, keys in who_gho.TABLE_GROUPS.items():
        assert {who_gho.DATASETS[k].table for k in keys} == {table}
        assert len({who_gho.DATASETS[k].fields for k in keys}) == 1
    names = [f.lower() for f in who_gho.OBSERVATION_FIELDS]
    assert len(names) == len(set(names))


def test_base_url_configurable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WHO_GHO_BASE", "http://mirror.local/api/")
    assert who_gho.base_url() == "http://mirror.local/api"


def test_raw_checks_detect_pagination_and_fields() -> None:
    doc, records = who_gho.read_odata(FIXTURE)
    ds = who_gho.DATASETS["LBW_PREVALENCE"]
    manifest = who_gho.framework.RawManifest(
        source="who_gho", dataset=ds.name, version="v", url="u", file_name="f", bucket="b",
        key="k", sha256="x", size=1, rows=3, retrieved_at="t",
    )  # fmt: skip
    ok = who_gho.raw_checks(doc, records, ds, manifest, "x", batch_id="b")
    assert all(r.success for r in ok)
    bad_doc = {**doc, "@odata.nextLink": "next"}
    bad_records = [*records[:2], {"Id": 9}]
    bad = who_gho.raw_checks(bad_doc, bad_records, ds, manifest, "y", batch_id="b")
    assert not any(r.success for r in bad)
