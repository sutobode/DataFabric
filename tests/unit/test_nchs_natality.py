"""Unit tests for the NCHS Natality layouts and the pure parts of the pipeline (no stack)."""

from __future__ import annotations

import io
import shutil
import zipfile
from pathlib import Path

import pytest

from ingestion.sources import nchs_natality as nchs
from ingestion.tools import nchs_layout
from ingestion.tools.nchs_layout import check_no_overlap

YEARS = list(nchs.YEARS)

# Positions published in every User Guide 2016-2025 for the variables the project relies on.
KEY_FIELDS = {
    "dob_yy": (9, 4),
    "dob_mm": (13, 2),
    "mager": (75, 2),
    "sex": (475, 1),
    "combgest": (490, 2),
    "oegest_comb": (499, 2),
    "oegest_r3": (503, 1),
    "dbwt": (504, 4),
    "bwtr4": (511, 1),
    "dplural": (454, 1),
}


@pytest.mark.parametrize("year", YEARS)
def test_layout_integrity(year: int) -> None:
    layout = nchs.load_layout(year)
    assert layout.year == year
    assert layout.record_length == 1345
    fields = [{"name": f.name, "start": f.start, "length": f.length} for f in layout.fields]
    check_no_overlap(fields)  # raises on overlap / beyond record length
    names = [f.name.lower() for f in layout.fields]
    assert len(names) == len(set(names)), "names must be unique case-insensitively"
    assert all(f.description for f in layout.fields), "every field needs a description"
    assert set(layout.files) == {"us", "ps"}
    assert all(spec["expected_rows"] > 0 for spec in layout.files.values())


@pytest.mark.parametrize("year", YEARS)
def test_key_field_positions(year: int) -> None:
    by_name = {f.name.lower(): (f.start, f.length) for f in nchs.load_layout(year).fields}
    for name, pos in KEY_FIELDS.items():
        assert by_name.get(name) == pos, f"{year} {name}"


def test_year_specific_fields() -> None:
    def names(y: int) -> set[str]:
        return {f.name.lower() for f in nchs.load_layout(y).fields}

    assert "mrace6" in names(2016)
    assert ("mrace6", 107, 1) in {(f.name.lower(), f.start, f.length)
                                  for f in nchs.load_layout(2018).fields}  # fmt: skip
    assert "f_facility" in names(2021) and "f_bfacil" in names(2022)
    assert "mbrace" in names(2019) and "mbrace" not in names(2020)
    assert {"mrcntry", "rcity_pop"} <= names(2024)
    assert not {"mrcntry", "rcity_pop"} & names(2025)
    new_2025 = {"f_mbcntry", "f_otno", "f_tbo", "f_iloo", "f_ilp", "f_attend", "f_lmpyy"}
    assert new_2025 | {"undoc_451", "undoc_513"} <= names(2025)
    assert "f_mm_plac" in names(2016)  # User Guide prints "F_MM_ PLAC"


def test_uncovered_ranges() -> None:
    layout = nchs.Layout(
        2025,
        20,
        {},
        (nchs.Field("A", 3, 2, "a"), nchs.Field("B", 5, 1, "b"), nchs.Field("C", 10, 3, "c")),
    )
    assert layout.uncovered() == [(1, 2), (6, 4), (13, 8)]


def test_table_columns_union() -> None:
    cols = nchs.table_columns()
    names = [c.name.lower() for c in cols]
    assert len(names) == len(set(names))
    union = {f.name.lower() for y in YEARS for f in nchs.load_layout(y).fields}
    assert set(names) == union
    by_name = {c.name.lower(): c.comment for c in cols}
    assert "years 2016-2019" in by_name["mbrace"]
    assert "positions 504-507" in by_name["dbwt"]
    assert "years 2025-2025" in by_name["f_attend"]


def test_counting_reader() -> None:
    reader = nchs._CountingReader(io.BytesIO(b"a\r\nb\r\nc\r\n"))
    while reader.read(2):
        pass
    assert reader.lines == 3
    assert reader.size == 9


def _profile(**overrides: object) -> dict:
    base = {"rows": 22372, "bad_length": 0, "wrong_year": 0, "ptb": 100, "ga_known": 1000,
            "nonblank_uncovered": {}}  # fmt: skip
    return {**base, **overrides}


def test_structural_checks_pass_and_fail() -> None:
    layout = nchs.load_layout(2025)
    kind = nchs.KINDS["ps"]
    staged = {"txt_lines": 22372}
    ok = nchs.structural_checks(_profile(), layout, kind, staged, batch_id="b", version="v")
    assert all(r.success for r in ok)
    bad = nchs.structural_checks(
        _profile(rows=10, nonblank_uncovered={"571-1345": 3}), layout, kind, staged,
        batch_id="b", version="v",
    )  # fmt: skip
    failed = {r.check_name for r in bad if not r.success}
    assert failed == {
        "staged_lines_match_spark_rows",
        "row_count_matches_user_guide",
        "uncovered_positions_blank",
    }


@pytest.mark.skipif(shutil.which("7z") is None, reason="7z not installed (airflow image has it)")
def test_inner_text_name(tmp_path: Path) -> None:
    zip_path = tmp_path / "Nat2099ps.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("Nat2099PublicPS.c20990101.r20990102.txt", "x" * 10)
    assert nchs.inner_text_name(zip_path) == "Nat2099PublicPS.c20990101.r20990102.txt"


def test_candidate_urls_cover_cdc_casings() -> None:
    urls = nchs.candidate_urls(2026, "us")
    names = {u.rsplit("/", 1)[1] for u in urls}
    assert names == {"Nat2026us.zip", "Nat2026US.zip", "nat2026us.zip", "nat2026US.zip"}
    # every known release name follows one of these casings
    for year, kinds in nchs_layout.ZIP_NAMES.items():
        for kind, zip_name in kinds.items():
            assert any(u.endswith("/" + zip_name) for u in nchs.candidate_urls(year, kind))
