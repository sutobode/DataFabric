"""Unit tests for the PhysioNet TPEHG source module (synthetic header + zip, no network/stack)."""

from __future__ import annotations

import hashlib
import io
import zipfile

import pytest

from ingestion.sources import physionet_tpehg as tp

# Synthetic header in the TPEHG layout (values invented; 2 signals instead of 12).
HEADER = """tpehg9999 2 20.000000 100
tpehg9999.dat 16 13107/mV 16 0 10 123 0 1
tpehg9999.dat 16 13107/mV 16 0 -5 456 0 1_DOCFILT-4-0.08-4
#Comments:
#    RecID 9999
#    Gestation 36.1
#    Rectime 30.0
#    Age 30
#    Parity 1
#    Abortions None
#    Weight 70
#    Hypertension no
#    Diabetes None
#    Placental_position front
#    Bleeding_first_trimester no
#    Bleeding_second_trimester None
#    Funneling negative
#    Smoker no
"""


def test_parse_header_keeps_tokens() -> None:
    h = tp.parse_header(HEADER.replace("\n", "\r\n"))
    assert h.record["record_name"] == "tpehg9999"
    assert h.record["sampling_frequency"] == "20.000000"  # text, not 20.0
    assert h.record["Gestation"] == "36.1"
    assert h.record["Abortions"] == "None"  # source spelling of "missing"
    assert len(h.signals) == 2
    assert h.signals[1]["adc_gain"] == "13107/mV"
    assert h.signals[1]["description"] == "1_DOCFILT-4-0.08-4"
    assert set(h.record) == set(tp.RECORD_LINE_FIELDS) | set(tp.COMMENT_FIELDS)


def test_parse_header_rejects_signal_count_mismatch() -> None:
    with pytest.raises(ValueError, match="n_signals"):
        tp.parse_header(HEADER.replace("tpehg9999 2 ", "tpehg9999 3 ", 1))


def _zip(files: dict[str, bytes]) -> zipfile.ZipFile:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for name, data in files.items():
            zf.writestr(f"release-1.0/{name}", data)
    buf.seek(0)
    return zipfile.ZipFile(buf)


def test_verify_members() -> None:
    files = {"tpehgdb/a.hea": b"h", "tpehgdb/a.dat": b"d", "SHA256SUMS.txt": b"x"}
    sums = {k: hashlib.sha256(v).hexdigest() for k, v in files.items() if k != "SHA256SUMS.txt"}
    assert tp.verify_members(_zip(files), sums) == ([], [])
    tampered = {**files, "tpehgdb/a.dat": b"changed", "extra.txt": b"e"}
    assert tp.verify_members(_zip(tampered), {**sums, "tpehgdb/b.hea": "0" * 64}) == (
        ["tpehgdb/a.dat", "tpehgdb/b.hea"],
        ["extra.txt"],
    )


def test_read_sums() -> None:
    text = "ab12 tpehgdb/x.hea\n\ncd34 RECORDS\n"
    assert tp.read_sums(text) == {"tpehgdb/x.hea": "ab12", "RECORDS": "cd34"}


def test_build_rows() -> None:
    unpacked = {
        "headers": {"tpehg9999": HEADER},
        "files": {
            "tpehg9999": {
                ".hea": "s3://raw/x.hea",
                ".hea_sha256": "h1",
                ".dat": "s3://raw/x.dat",
                ".dat_sha256": "d1",
            }
        },
    }
    records, signals = tp.build_rows(unpacked)
    cols = [c.name for c in tp.record_columns()]
    row = dict(zip(cols, records[0], strict=True))
    assert row["Gestation"] == "36.1" and row["dat_file"] == "s3://raw/x.dat"
    assert len(signals) == 2 and signals[1][:2] == ["tpehg9999", "1"]
    assert len(signals[0]) == len(tp.signal_columns())
    names = [c.lower() for c in cols]
    assert len(names) == len(set(names))
