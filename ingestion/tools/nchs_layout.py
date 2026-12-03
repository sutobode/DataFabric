"""Generate NCHS Natality fixed-width layouts (ingestion/schemas/nchs_natality/<year>.yaml).

Method (see docs/sources/nchs_natality.md, section "Layout"):
1. Field positions come from a *reference* union of NBER Stata dictionaries
   (natl2016/2017/2018 .dct and the 2024 dictionary). Positions of fields never move between
   2016 and 2024 (verified). The NBER files are GPL: they are read locally and are NOT committed.
2. A field is included for year Y only if its name appears in the NCHS User Guide of year Y
   (public domain; text extracted with ``pdftotext -layout``). Descriptions come from the
   hand-curated ``descriptions.yaml`` first, else from the User Guide line defining the field.
3. Manual overrides document known errors / additions (MRACE6 length, 2025 reporting flags).
4. Completeness is verified on real data by the DQ check ``uncovered_positions_blank``: every
   character position not covered by a field must be blank in every record.

Usage (paths are local, downloaded by hand):
    python -m ingestion.tools.nchs_layout --dct n2016.dct n2017.dct n2018.dct n2024.dct \
        --guide 2016=UG2016.txt ... --guide 2025=UG2025.txt --out ingestion/schemas/nchs_natality
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml

FTP = "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/natality"
GUIDES = "https://www.cdc.gov/nchs/nvss/vital-statistics-online.htm"

# Exact file names on the CDC FTP server (casing differs between years).
ZIP_NAMES: dict[int, dict[str, str]] = {
    2016: {"us": "Nat2016us.zip", "ps": "Nat2016ps.zip"},
    2017: {"us": "Nat2017US.zip", "ps": "Nat2017PS.zip"},
    2018: {"us": "Nat2018us.zip", "ps": "Nat2018ps.zip"},
    2019: {"us": "Nat2019us.zip", "ps": "Nat2019ps.zip"},
    2020: {"us": "Nat2020us.zip", "ps": "Nat2020ps.zip"},
    2021: {"us": "nat2021us.zip", "ps": "Nat2021ps.zip"},
    2022: {"us": "nat2022us.zip", "ps": "Nat2022ps.zip"},
    2023: {"us": "Nat2023us.zip", "ps": "Nat2023ps.zip"},
    2024: {"us": "Nat2024us.zip", "ps": "Nat2024ps.zip"},
    2025: {"us": "Nat2025US.zip", "ps": "Nat2025ps.zip"},
}

# Record counts published in the NCHS User Guides (verified 02/12/2026).
EXPECTED_ROWS: dict[int, dict[str, int]] = {
    2016: {"us": 3_956_112, "ps": 35_185},
    2017: {"us": 3_864_754, "ps": 29_851},
    2018: {"us": 3_801_534, "ps": 25_919},
    2019: {"us": 3_757_582, "ps": 24_373},
    2020: {"us": 3_619_826, "ps": 23_484},
    2021: {"us": 3_669_928, "ps": 23_448},
    2022: {"us": 3_676_029, "ps": 23_011},
    2023: {"us": 3_605_081, "ps": 22_441},
    2024: {"us": 3_638_436, "ps": 22_662},
    2025: {"us": 3_619_990, "ps": 22_372},
}

RECORD_LENGTH = 1345  # actual line length (User Guide says 1330; the rest is filler/U-flags)

# (start, length) overrides; reason documented in docs/sources/nchs_natality.md
LENGTH_OVERRIDES = {"mrace6": (107, 1)}  # NBER 2018 dct says length 2; UG + data say 1
# Fields documented only in the User Guide of a given year (not in any NBER dictionary).
EXTRA_FIELDS: dict[int, list[tuple[str, int, int, str]]] = {
    2025: [
        ("F_MBCntry", 127, 1, "Reporting Flag for Mother's Birth Country"),
        ("F_OTno", 219, 1, "Reporting Flag for Prior Other Terminations"),
        ("F_TBO", 220, 1, "Reporting Flag for Total Birth Order"),
        ("F_ILOO", 221, 1, "Reporting Flag for Interval Since Last Other Outcome"),
        ("F_ILP", 222, 1, "Reporting Flag for Interval Since Last Pregnancy"),
        ("F_ATTEND", 439, 1, "Reporting Flag for Attendant"),
        ("F_LMPyy", 512, 1, "Reporting Flag for Date of Last Normal Menses Year"),
        # Not in the layout table (listed as FILLER) but non-blank in every US record of 2025.
        # Neutral names: NCHS publishes no official name. See docs/sources/nchs_natality.md.
        (
            "UNDOC_451",
            451,
            1,
            "Undocumented (User Guide: filler 451-453). Always '1' in the 2025 US file; "
            "position follows APGAR10R like F_APGAR5 follows APGAR5R - probably the reporting "
            "flag for the ten-minute APGAR, not confirmed by NCHS",
        ),
        (
            "UNDOC_513",
            513,
            1,
            "Undocumented (User Guide: filler 513-516), but DLMP_MM says 'Use reporting flag "
            "in field 513'; values 0/1 - reporting flag for Last Normal Menses Month",
        ),
    ],
}
# Names printed wrongly in the User Guide / NBER dictionaries ("F_MM_ PLAC" has a stray space).
NAME_FIXES = {"f_mm_": "F_MM_PLAC"}
# Hand-curated descriptions for fields whose User Guide line cannot be parsed automatically.
DESCRIPTIONS_FILE = Path(__file__).resolve().parents[1] / "schemas/nchs_natality/descriptions.yaml"


def curated_descriptions(path: Path = DESCRIPTIONS_FILE) -> dict[str, str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {str(k).lower(): str(v) for k, v in data.items()}


_DCT = re.compile(r'_column\((\d+)\s*\)\s+\S+\s+(\S+)\s+%(\d+)\S*\s+"(.*)"')
_TOKEN = re.compile(r"\b[A-Za-z][A-Za-z0-9_]*\b")


def read_dct(path: Path) -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = _DCT.match(line)
        if m:
            out[m[2].lower()] = (int(m[1]), int(m[3]))
    return out


def reference(dcts: list[Path]) -> dict[str, tuple[int, int]]:
    ref: dict[str, tuple[int, int]] = {}
    for path in dcts:
        for name, pos in read_dct(path).items():
            ref.setdefault(name, pos)
    ref.update(LENGTH_OVERRIDES)
    return ref


def describe(guide_lines: list[str], name: str) -> str:
    """Description column of the User Guide line that defines ``name`` (best effort)."""
    pattern = re.compile(rf"^(?:\d[\d-]*)?\s+\d{{1,3}}\s+{re.escape(name)}\s+(.*)$")
    for line in guide_lines:
        m = pattern.match(line)
        if m:
            text = re.split(r"\s{2,}", m[1].strip())[0]
            if text and not re.match(r"[\d-]|Blank|Use reporting flag", text):
                return text
    return ""


def guide_spellings(text: str) -> dict[str, str]:
    """Spelling of each token as used in the User Guide.

    The spelling on a field-definition line ("<pos> <len> NAME ...") wins; otherwise the variant
    with the most upper-case letters (so prose like "pay" does not beat the field name "PAY").
    """
    variants: dict[str, set[str]] = {}
    for tok in _TOKEN.findall(text):
        variants.setdefault(tok.lower(), set()).add(tok)
    defined = {
        m[1].lower(): m[1]
        for m in re.finditer(r"(?m)^(?:\d[\d-]*)?\s+\d{1,3}\s+([A-Za-z][A-Za-z0-9_]*)\s", text)
    }
    return {
        key: defined.get(key) or max(sorted(vs), key=lambda v: sum(c.isupper() for c in v))
        for key, vs in variants.items()
    }


def build_year(year: int, ref: dict[str, tuple[int, int]], guide: Path) -> dict:
    text = guide.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    spelled = guide_spellings(text)
    curated = curated_descriptions()
    fields = []
    for key, (start, length) in ref.items():
        if key not in spelled:
            continue
        name = NAME_FIXES.get(key, spelled[key])
        desc = curated.get(name.lower()) or describe(lines, spelled[key])
        fields.append({"name": name, "start": start, "length": length, "description": desc})
    for name, start, length, desc in EXTRA_FIELDS.get(year, []):
        fields.append({"name": name, "start": start, "length": length, "description": desc})
    fields.sort(key=lambda f: f["start"])
    check_no_overlap(fields)
    return {
        "source": "nchs",
        "dataset": "natality",
        "data_year": year,
        "record_length": RECORD_LENGTH,
        "files": {
            kind: {"url": f"{FTP}/{zip_name}", "expected_rows": EXPECTED_ROWS[year][kind]}
            for kind, zip_name in ZIP_NAMES[year].items()
        },
        "documentation": f"NCHS {year} Natality Public Use File User Guide ({GUIDES})",
        "fields": fields,
    }


def check_no_overlap(fields: list[dict]) -> None:
    end = 0
    for f in fields:
        if f["start"] <= end:
            raise ValueError(f"overlapping field {f['name']} at {f['start']}")
        end = f["start"] + f["length"] - 1
        if end > RECORD_LENGTH:
            raise ValueError(f"field {f['name']} beyond record length")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dct", nargs="+", type=Path, required=True)
    ap.add_argument("--guide", action="append", required=True, help="YEAR=path/to/guide.txt")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    ref = reference(args.dct)
    args.out.mkdir(parents=True, exist_ok=True)
    for item in args.guide:
        year_s, path = item.split("=", 1)
        layout = build_year(int(year_s), ref, Path(path))
        target = args.out / f"{year_s}.yaml"
        header = (
            f"# NCHS Natality {year_s} fixed-width layout - generated by ingestion/tools/"
            "nchs_layout.py\n# Positions are 1-based, inclusive. Do not edit by hand; "
            "fix the generator and regenerate.\n"
        )
        body = yaml.safe_dump(layout, sort_keys=False, allow_unicode=True, width=120)
        target.write_text(header + body, encoding="utf-8", newline="\n")
        print(f"{target}: {len(layout['fields'])} fields")


if __name__ == "__main__":
    main()
