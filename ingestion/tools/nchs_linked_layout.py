"""Generate the NCHS Linked Birth/Infant Death layout (schemas/nchs_linked/<release>.yaml).

Source: the public-domain User Guide of the release (``<yy>PE<yy>CO_linkedUG.pdf``), text
extracted with ``pdftotext -raw``. Its main layout table lists every position of the 1743-char
numerator record, fillers included, so the parser can prove completeness: accepted entries
must tile positions 1..1743 without gap (anything else raises).

Method:
1. Main table: lines ``<start>[-<end>] <len> [<file codes>] <NAME> <description>`` after the
   first ``Position Len File*`` header, in order, accepting an entry that starts right after the
   previous one (value lines such as ``116 1 Mexican`` never do). A public field (code ``P``)
   that starts inside the previous FILLER wins over it (``156-159 FILLER13`` vs ``159 FHISPX``).
   Positions win over the printed length (wrong lengths are printed for some fillers).
2. ADDENDUM: detailed geography that only the territories files carry (codes ``T``/``G``, and
   the death-geography fields printed without a code).
3. ``EXTRA_FIELDS``: fields present in the real files but missing from this guide's table,
   found by profiling every position of every file (docs/sources/nchs_linked.md, section 7).
4. Fields at 1..1346 are in both files (denominator record = 1346 chars, FLGND at 1346);
   fields at 1347..1743 only in the numerator. Fillers are dropped: they must be blank, which
   the DQ check ``uncovered_positions_blank`` verifies on every load.

Usage:
    python -m ingestion.tools.nchs_linked_layout --guide 24PE23CO_linkedUG.txt \
        --release 2024PE2023CO --out ingestion/schemas/nchs_linked
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml

FTP = "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/period-cohort-linked"
GUIDES = (
    "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Dataset_Documentation/DVS/period-cohort-linked"
)
NUM_LENGTH = 1743
DEN_LENGTH = 1346

_LINE = re.compile(
    r"^(\d+)(?:-(\d+))? (\d+) (?:([A-Z](?:,[A-Z])*) )?([A-Za-z_][A-Za-z0-9_]*)(?: (.*))?$"
)
# Printed with a stray space in the guide ("F_MM_ PLAC").
NAME_FIXES = {"F_MM_": "F_MM_PLAC"}

_U = "Unrevised-comparable national item (24PE23CO guide: see fields 1330-1345): "
_U17 = "name and position from the 17PE16CO linked User Guide"
# (name, start, length, description, kinds, parts) - see the module docstring, step 3.
EXTRA_FIELDS: list[tuple[str, int, int, str, list[str], list[str]]] = [
    (name, pos, 1, f"{_U}{desc}; {_U17}", ["us", "ps"], ["den", "num"])
    for name, pos, desc in [
        ("uBFacil", 1330, "Place of birth"),
        ("uRF_Diab", 1331, "Diabetes"),
        ("uRF_Chype", 1332, "Chronic Hypertension"),
        ("uRF_Phype", 1333, "Prepregnancy Associated Hypertension"),
        ("uRF_Ehype", 1334, "Eclampsia"),
        ("uME_Forc", 1335, "Forceps"),
        ("uME_Vacu", 1336, "Vacuum"),
        ("uOB_Indu", 1337, "Induction of Labor"),
        ("uLD_Bree", 1338, "Breech"),
        ("uCA_Anen", 1340, "Anencephaly"),
        ("uCA_Spina", 1341, "Spina Bifida / Meningocele"),
        ("uCA_Omph", 1342, "Omphalocele / Gastroschisis"),
        ("uCA_Clip", 1343, "Cleft Lip / Palate"),
        ("uCA_Hern", 1344, "Diaphragmatic Hernia"),
        ("uCA_Down", 1345, "Down Syndrome"),
    ]
] + [
    (
        "UNDOC_1643", 1643, 1,
        "Undocumented (guide: FILLER048 1641-1643). Territories numerator only; values 2/9 like "
        "the county-population codes - probably population of the county of occurrence of "
        "death, not confirmed by NCHS",
        ["ps"], ["num"],
    ),
]  # fmt: skip

# Files of a release: (zip kind, part, data_year) + documented row count.
# Counts: 24PE23CO guide (2024 files, 2023 cohort denominator) and 23PE22CO guide (2023
# period numerator files and 2023 territories denominator, re-shipped in this release).
RELEASES: dict[str, dict] = {
    "2024PE2023CO": {
        "zips": {"us": "2024PE2023CO.zip", "ps": "2024PE2023CO-PS.zip"},
        "guide": "24PE23CO_linkedUG.pdf",
        "files": [
            {"kind": "us", "part": "den", "data_year": 2024, "expected_rows": 3_638_436},
            {"kind": "us", "part": "num", "data_year": 2024, "expected_rows": 19_836},
            {"kind": "us", "part": "den", "data_year": 2023, "expected_rows": 3_605_081},
            {"kind": "us", "part": "num", "data_year": 2023, "expected_rows": 19_947},
            {"kind": "ps", "part": "den", "data_year": 2024, "expected_rows": 20_524},
            {"kind": "ps", "part": "num", "data_year": 2024, "expected_rows": 162},
            {"kind": "ps", "part": "den", "data_year": 2023, "expected_rows": 21_026},
            {"kind": "ps", "part": "num", "data_year": 2023, "expected_rows": 170},
        ],
        # 2023 cohort = 2023 births dying before age 1 (in 2023 or 2024), linked by CO_SEQNUM.
        "cohort_deaths": {"data_year": 2023, "kind": "us", "expected": 19_772},
    }
}


def _accept_name(name: str) -> bool:
    return name[0].isalpha() and ("_" in name or name.isupper())


def parse_guide(text: str) -> tuple[list[dict], list[dict]]:
    """(main table entries incl. fillers, addendum entries)."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("Position Len File*"))
    addendum = next(i for i, line in enumerate(lines) if line.strip() == "ADDENDUM")
    entries: list[dict] = []
    end = 0
    for line in lines[start:addendum]:
        m = _LINE.match(line)
        if not m or not _accept_name(m[5]):
            continue
        s, e, codes = int(m[1]), int(m[2] or m[1]), (m[4] or "").split(",")
        prev = entries[-1] if entries else None
        overlaps_filler = (
            prev is not None
            and prev["name"].upper().startswith("FILLER")
            and prev["start"] < s <= end
            and "P" in codes
        )
        if overlaps_filler:
            prev["length"] = s - prev["start"]
        elif s != end + 1:
            continue
        entries.append(
            {"name": NAME_FIXES.get(m[5], m[5]), "start": s, "length": e - s + 1,
             "description": (m[6] or "").strip()}
        )  # fmt: skip
        end = e
        if end == NUM_LENGTH:
            break
    if end != NUM_LENGTH:
        raise ValueError(f"layout stops at {end}, expected {NUM_LENGTH}")
    extra: list[dict] = []
    for line in lines[addendum:]:
        m = _LINE.match(line)
        if not m or not _accept_name(m[5]) or m[5].upper().startswith("FILLER"):
            continue
        s, e = int(m[1]), int(m[2] or m[1])
        if s < 9 or (extra and s <= extra[-1]["start"]):  # value lines / cause-recode table
            continue
        extra.append(
            {"name": m[5], "start": s, "length": e - s + 1, "description": (m[6] or "").strip()}
        )
    return entries, extra


def _parts(start: int) -> list[str]:
    return ["den", "num"] if start <= DEN_LENGTH else ["num"]


def build(release: str, guide: Path) -> dict:
    main_entries, addendum = parse_guide(guide.read_text(encoding="utf-8", errors="replace"))
    fields = [
        {**e, "kinds": ["us", "ps"], "parts": _parts(e["start"])}
        for e in main_entries
        if not e["name"].upper().startswith("FILLER")
    ]
    fields += [
        {**e, "description": f"{e['description']} (territories only, guide ADDENDUM)",
         "kinds": ["ps"], "parts": _parts(e["start"])}
        for e in addendum
    ]  # fmt: skip
    fields += [
        {"name": name, "start": start, "length": length, "description": desc,
         "kinds": kinds, "parts": parts}
        for name, start, length, desc, kinds, parts in EXTRA_FIELDS
    ]  # fmt: skip
    fields.sort(key=lambda f: f["start"])
    for kind in ("us", "ps"):
        for part in ("den", "num"):
            selected = [f for f in fields if kind in f["kinds"] and part in f["parts"]]
            check_no_overlap(selected, NUM_LENGTH if part == "num" else DEN_LENGTH)
    meta = RELEASES[release]
    return {
        "source": "nchs",
        "dataset": "linked",
        "release": release,
        "record_length": {"den": DEN_LENGTH, "num": NUM_LENGTH},
        "zips": {k: f"{FTP}/{v}" for k, v in meta["zips"].items()},
        "files": meta["files"],
        "cohort_deaths": meta["cohort_deaths"],
        "documentation": f"{GUIDES}/{meta['guide']}",
        "fields": fields,
    }


def check_no_overlap(fields: list[dict], record_length: int) -> None:
    end = 0
    names: set[str] = set()
    for f in fields:
        if f["start"] <= end:
            raise ValueError(f"overlapping field {f['name']} at {f['start']}")
        if f["name"].lower() in names:
            raise ValueError(f"duplicate field {f['name']}")
        names.add(f["name"].lower())
        end = f["start"] + f["length"] - 1
        if end > record_length:
            raise ValueError(f"field {f['name']} beyond record length {record_length}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--guide", type=Path, required=True, help="pdftotext -raw output")
    ap.add_argument("--release", required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    layout = build(args.release, args.guide)
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{args.release}.yaml"
    header = (
        f"# NCHS Linked Birth/Infant Death {args.release} layout - generated by "
        "ingestion/tools/nchs_linked_layout.py\n# Positions are 1-based, inclusive. "
        "Do not edit by hand; fix the generator and regenerate.\n"
    )
    body = yaml.safe_dump(layout, sort_keys=False, allow_unicode=True, width=120)
    target.write_text(header + body, encoding="utf-8", newline="\n")
    print(f"{target}: {len(layout['fields'])} fields")


if __name__ == "__main__":
    main()
