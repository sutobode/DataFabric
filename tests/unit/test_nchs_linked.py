"""Unit tests for the NCHS Linked Birth/Infant Death layout and source module (no network)."""

from __future__ import annotations

import pytest

from ingestion import fixedwidth
from ingestion.sources import nchs_linked as nl
from ingestion.tools import nchs_linked_layout as gen
from orchestration.dags import nchs_linked_bronze as dag_module

# Synthetic guide in the 24PE23CO "pdftotext -raw" shape (record shortened to 1743 by fillers).
GUIDE = """Some text
Position Len File* Field Description Flag Position Values Definition
1-7 1 FILLER01 Filler Blank
8 1 LATEREC Late Record Flag 0, blank Not late record
9-12 4 P,G DOB_YY Birth Year 2023-2024 Birth year
116 1 Mexican
13-155 4 FILLER02 Filler Blank
156-159 4 FILLER13 Filler Blank
159 1 P,G FHISPX Father's Hispanic Origin Recode 0 Non-Hispanic
160-421 1 FILLER03 Filler Blank
422 1 P,G F_MM_ PLAC Reporting Flag for Perineal Laceration
423-1345 1 FILLER54 Filler
1346 1 P,G FLGND Match Status 1 Record in both files
1347-1671 1 FILLER55 Filler Blank
1672-1675 4 P,G DOD_YY Death Year 2023 2023
1676-1741 66 P,G FILLER62 Filler
1742-1743 2 P,G DOD_MM Month of Death 01 January
ADDENDUM
24-25 2 T,G OSTATE Occurrence Postal State
1 Late record
1635 1 D_RESTATUS Death Resident Status
001 1 Certain infectious and parasitic diseases (A00-B99)
"""


def test_parse_guide_tiles_and_fixes() -> None:
    main, addendum = gen.parse_guide(GUIDE)
    names = [e["name"] for e in main if not e["name"].startswith("FILLER")]
    assert names == ["LATEREC", "DOB_YY", "FHISPX", "F_MM_PLAC", "FLGND", "DOD_YY", "DOD_MM"]
    filler13 = next(e for e in main if e["name"] == "FILLER13")
    assert (filler13["start"], filler13["length"]) == (156, 3)  # FHISPX wins over the filler
    assert [e["name"] for e in addendum] == ["OSTATE", "D_RESTATUS"]


def test_parse_guide_rejects_incomplete_layout() -> None:
    with pytest.raises(ValueError, match="layout stops"):
        gen.parse_guide(GUIDE.replace("1742-1743 2 P,G DOD_MM", "1742-1742 1 P,G DOD_MM"))


def test_layout_file_is_consistent() -> None:
    layout = nl.load_layout()
    assert {f.key for f in layout.files} == set(dag_module.FILES)
    for (kind, part), fields in layout.fields.items():
        gen.check_no_overlap(
            [{"name": f.name, "start": f.start, "length": f.length} for f in fields],
            layout.record_length[part],
        )
        assert kind in ("us", "ps") and part in ("den", "num")
    us_den = {f.name for f in layout.fields[("us", "den")]}
    ps_num = {f.name for f in layout.fields[("ps", "num")]}
    assert {"OEGest_Comb", "BRTHWGT", "CO_SEQNUM", "FLGND", "uBFacil"} <= us_den
    assert "AGEDX" not in us_den and "OSTATE" not in us_den
    assert {"AGEDX", "UCOD", "OSTATE", "D_RESTATUS", "UNDOC_1643"} <= ps_num


def test_classify_and_map_members() -> None:
    assert nl.classify_member("VS2024LINK.Public.PSDemPUB_R2026_01_27") == ("ps", "den", 2024)
    assert nl.classify_member("VS2023LINK.Public.USNUMPUB_R2024_11_27") == ("us", "num", 2023)
    layout = nl.load_layout()
    members = [
        "VS2023LINK.Public.USDENPUB_add_Seq_for2023Cohort_r2026_01_14",
        "VS2024LINK.Public.USDENPUB_r2026_01_08",
        "VS2024LINK.Public.USNUMPUB_R2026_01_14",
        "VS2023LINK.Public.USNUMPUB_R2024_11_27",
    ]
    assert nl.map_members(members, "us", layout)["us_den_2023"] == members[0]
    with pytest.raises(ValueError, match="do not match"):
        nl.map_members(members[:3], "us", layout)
    with pytest.raises(ValueError, match="unexpected member"):
        nl.map_members([*members, "readme.txt"], "us", layout)


def test_uncovered_ranges() -> None:
    fields = [fixedwidth.Field("A", 2, 2, ""), fixedwidth.Field("B", 6, 1, "")]
    assert fixedwidth.uncovered(fields, 8) == [(1, 1), (4, 2), (7, 2)]


def test_table_names() -> None:
    layout = nl.load_layout()
    assert {f.table for f in layout.files} == {
        "nchs__linked_den_us",
        "nchs__linked_num_us",
        "nchs__linked_den_territories",
        "nchs__linked_num_territories",
    }
