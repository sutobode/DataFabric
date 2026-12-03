"""Unit tests for the UNICEF SDMX parser (synthetic fixture, no network/stack needed)."""

from pathlib import Path

import pytest

from ingestion.sources import unicef

FIXTURE = Path(__file__).parents[1] / "fixtures" / "unicef_lbw_sample.csv"


def test_read_csv_keeps_raw_strings():
    header, rows = unicef.read_csv(FIXTURE)
    assert tuple(header) == unicef.EXPECTED_HEADER
    assert len(rows) == 3
    idx = header.index("OBS_VALUE")
    assert rows[0][idx] == "7.5000"  # trailing zeros kept: no type casting in Bronze
    assert rows[2][header.index("Geographic area")] == "Testonia, Rep. of"
    assert unicef.count_rows(FIXTURE) == 3


def test_column_mapping_label_columns():
    cols = unicef.column_mapping(unicef.EXPECTED_HEADER)
    names = [c.name for c in cols]
    assert names[:4] == ["REF_AREA", "REF_AREA__label", "INDICATOR", "INDICATOR__label"]
    assert "MATERNAL_EDU_LVL__label" in names
    assert cols[1].comment == "source header: Geographic area"
    assert len({n.lower() for n in names}) == len(names)


def test_column_mapping_rejects_leading_label():
    with pytest.raises(ValueError):
        unicef.column_mapping(["Geographic area", "REF_AREA"])


def test_read_csv_rejects_ragged_rows(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("A,B\n1,2\n3\n", encoding="utf-8")
    with pytest.raises(ValueError):
        unicef.read_csv(bad)


def test_sdmx_url_is_configurable(monkeypatch):
    monkeypatch.setenv("UNICEF_SDMX_BASE", "http://mirror.local/rest")
    url = unicef.sdmx_url()
    assert url.startswith("http://mirror.local/rest/data/UNICEF,NUTRITION,1.0/.NT_BW_LBW.")
    assert url.endswith("format=csv&labels=both")
