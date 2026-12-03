"""PhysioNet Term-Preterm EHG Database (TPEHG) 1.0.1 -> bronze.physionet__tpehg_records / _signals.

extract: the release zip and the release SHA256SUMS.txt are stored once in raw-files.
unpack:  every zip member is verified against SHA256SUMS.txt (error on mismatch/missing) and
         the WFDB files (.hea/.dat) are copied to raw-files/physionet/tpehgdb_files/<version>/
         for the signal replayer (M5); raw files stay byte-identical.
load:    WFDB headers parsed as text tokens (no unit conversion):
           physionet__tpehg_records  one row per record (header line + clinical comments)
           physionet__tpehg_signals  one row per signal of a record (12 per record)
Docs for the Silver team: docs/sources/physionet_tpehg.md
"""

from __future__ import annotations

import hashlib
import os
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from common import s3 as s3util
from common.config import Settings
from common.iceberg import SourceColumn
from common.ingestion_log import DqResult, utcnow, write_dq_results
from common.spark import get_spark
from ingestion import framework
from quality.bronze_dq import Check, python_check, raise_on_errors, run_gx_checks

SOURCE = "physionet"
VERSION = "1.0.1"
ZIP_DATASET = "tpehgdb"
SUMS_DATASET = "tpehgdb_sha256sums"
FILES_DATASET = "tpehgdb_files"
RECORDS_TABLE = "physionet__tpehg_records"
SIGNALS_TABLE = "physionet__tpehg_signals"
EXPECTED_RECORDS = 300
EXPECTED_PRETERM = 38  # Gestation (at delivery) < 37 weeks, per the database description

# Clinical fields in the "#Comments:" block of every header, in file order.
COMMENT_FIELDS: tuple[str, ...] = (
    "RecID", "Gestation", "Rectime", "Age", "Parity", "Abortions", "Weight", "Hypertension",
    "Diabetes", "Placental_position", "Bleeding_first_trimester", "Bleeding_second_trimester",
    "Funneling", "Smoker",
)  # fmt: skip
RECORD_LINE_FIELDS = ("record_name", "n_signals", "sampling_frequency", "n_samples")
SIGNAL_FIELDS: tuple[str, ...] = (
    "file_name", "format", "adc_gain", "adc_resolution", "adc_zero", "initial_value",
    "checksum", "block_size", "description",
)  # fmt: skip


def base_url() -> str:
    return os.environ.get("PHYSIONET_BASE", "https://physionet.org").rstrip("/")


def zip_url() -> str:
    return f"{base_url()}/content/tpehgdb/get-zip/{VERSION}/"


def sums_url() -> str:
    return f"{base_url()}/files/tpehgdb/{VERSION}/SHA256SUMS.txt"


# ---- WFDB header parsing (text tokens kept as-is) -------------------------------------------


@dataclass
class Header:
    record: dict[str, str]  # record line + comment fields
    signals: list[dict[str, str]]


def parse_header(text: str) -> Header:
    """Parse a WFDB .hea file of TPEHG.

    Record line: ``name n_signals fs n_samples``; signal line:
    ``file format gain[/units] adc_res adc_zero init_value checksum block_size description``;
    comments: ``#    Key Value`` (value kept verbatim, e.g. ``None``).
    """
    lines = [line.rstrip("\r") for line in text.splitlines() if line.strip()]
    body = [line for line in lines if not line.startswith("#")]
    head = body[0].split()
    if len(head) != len(RECORD_LINE_FIELDS):
        raise ValueError(f"unexpected record line: {body[0]!r}")
    record = dict(zip(RECORD_LINE_FIELDS, head, strict=True))
    signals = []
    for line in body[1:]:
        tokens = line.split(None, len(SIGNAL_FIELDS) - 1)
        if len(tokens) != len(SIGNAL_FIELDS):
            raise ValueError(f"unexpected signal line: {line!r}")
        signals.append(dict(zip(SIGNAL_FIELDS, tokens, strict=True)))
    for line in lines:
        if line.startswith("#") and not line.startswith("#Comments"):
            key, _, value = line.lstrip("#").strip().partition(" ")
            record[key] = value.strip()
    if int(record["n_signals"]) != len(signals):
        raise ValueError(f"{record['record_name']}: n_signals != number of signal lines")
    return Header(record, signals)


def read_sums(text: str) -> dict[str, str]:
    """``<sha256> <relative path>`` lines -> {path: sha256}."""
    out = {}
    for line in text.splitlines():
        if line.strip():
            digest, path = line.split(None, 1)
            out[path.strip()] = digest
    return out


def verify_members(zf: zipfile.ZipFile, sums: dict[str, str]) -> tuple[list[str], list[str]]:
    """Return (mismatched or missing files, zip members not listed) relative to the release root."""
    members = {n.split("/", 1)[1]: n for n in zf.namelist() if not n.endswith("/") and "/" in n}
    bad = [
        rel
        for rel, digest in sums.items()
        if rel not in members or hashlib.sha256(zf.read(members[rel])).hexdigest() != digest
    ]
    extra = sorted(set(members) - set(sums) - {"SHA256SUMS.txt"})
    return bad, extra


# ---- pipeline steps (called by orchestration/dags/physionet_tpehg_bronze.py) ----------------


def _count_members(path: Path) -> int:
    with zipfile.ZipFile(path) as zf:
        return sum(1 for n in zf.namelist() if n.endswith(".hea"))


def _count_lines(path: Path) -> int:
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def extract() -> dict[str, dict]:
    settings = Settings.from_env()
    zip_manifest = framework.store_raw_from_url(
        settings,
        source=SOURCE,
        dataset=ZIP_DATASET,
        version=VERSION,
        url=zip_url(),
        file_name=f"tpehgdb-{VERSION}.zip",
        count_rows=_count_members,
        extra={"rows_meaning": "number of .hea records in the zip"},
    )
    sums_manifest = framework.store_raw_from_url(
        settings,
        source=SOURCE,
        dataset=SUMS_DATASET,
        version=VERSION,
        url=sums_url(),
        file_name="SHA256SUMS.txt",
        count_rows=_count_lines,
    )
    return {"zip": zip_manifest.to_dict(), "sums": sums_manifest.to_dict()}


def unpack(manifests: dict[str, dict], run_id: str = "") -> dict:
    """Verify every member against SHA256SUMS.txt, copy WFDB files to raw-files, parse headers."""
    settings = Settings.from_env()
    zip_m = framework.RawManifest.from_dict(manifests["zip"])
    sums_m = framework.RawManifest.from_dict(manifests["sums"])
    batch_id = framework.new_batch_id(SOURCE, VERSION)
    s3 = s3util.client(settings)
    files_prefix = framework.raw_prefix(SOURCE, FILES_DATASET, VERSION)
    headers: dict[str, str] = {}
    files: dict[str, dict[str, str]] = {}
    with tempfile.TemporaryDirectory(prefix="tpehg-") as tmp:
        zip_path, zip_sha = framework.fetch_raw(settings, zip_m, Path(tmp))
        sums_path, sums_sha = framework.fetch_raw(settings, sums_m, Path(tmp))
        sums = read_sums(sums_path.read_text(encoding="utf-8"))
        with zipfile.ZipFile(zip_path) as zf:
            bad, extra = verify_members(zf, sums)
            common = {"batch_id": batch_id, "table": RECORDS_TABLE, "source_version": VERSION}
            checks = [
                python_check(**common, name="zip_sha256_matches_manifest", severity="error",
                             success=zip_sha == zip_m.sha256, observed=zip_sha,
                             expected=zip_m.sha256),
                python_check(**common, name="sums_sha256_matches_manifest", severity="error",
                             success=sums_sha == sums_m.sha256, observed=sums_sha,
                             expected=sums_m.sha256),
                python_check(**common, name="members_match_sha256sums", severity="error",
                             success=not bad, observed=bad or f"{len(sums)} files verified",
                             expected="every file of SHA256SUMS.txt present and identical"),
                python_check(**common, name="no_unlisted_members", severity="warning",
                             success=not extra, observed=extra or "none",
                             expected="no file outside SHA256SUMS.txt"),
            ]  # fmt: skip
            write_dq_results(get_spark(settings), settings, checks)
            raise_on_errors(checks)
            for name in zf.namelist():
                rel = name.split("/", 1)[1] if "/" in name else name
                if not rel.endswith((".hea", ".dat")):
                    continue
                key = f"{files_prefix}/{rel}"
                data = zf.read(name)
                s3.put_object(Bucket=settings.buckets.raw, Key=key, Body=data)
                record = Path(rel).stem
                files.setdefault(record, {})[Path(rel).suffix] = (
                    f"s3://{settings.buckets.raw}/{key}"
                )
                files[record][f"{Path(rel).suffix}_sha256"] = sums[rel]
                if rel.endswith(".hea"):
                    headers[record] = data.decode("ascii")
    return {
        "batch_id": batch_id,
        "run_id": run_id,
        "zip_manifest": zip_m.to_dict(),
        "headers": headers,
        "files": files,
    }


def record_columns() -> list[SourceColumn]:
    cols = [SourceColumn(f, f"WFDB record line: {f}") for f in RECORD_LINE_FIELDS]
    cols += [SourceColumn(f, f"header comment '#    {f} <value>'") for f in COMMENT_FIELDS]
    cols += [
        SourceColumn("hea_file", "raw-files URI of the .hea file"),
        SourceColumn("hea_sha256", "SHA-256 of the .hea file (SHA256SUMS.txt)"),
        SourceColumn("dat_file", "raw-files URI of the .dat signal file"),
        SourceColumn("dat_sha256", "SHA-256 of the .dat file (SHA256SUMS.txt)"),
    ]
    return cols


def signal_columns() -> list[SourceColumn]:
    cols = [
        SourceColumn("record_name", "WFDB record name"),
        SourceColumn("signal_index", "0-based position of the signal line in the header"),
    ]
    return cols + [SourceColumn(f, f"WFDB signal line: {f}") for f in SIGNAL_FIELDS]


def build_rows(unpacked: dict) -> tuple[list[list[str]], list[list[str]]]:
    record_rows, signal_rows = [], []
    for record, text in sorted(unpacked["headers"].items()):
        header = parse_header(text)
        unknown = set(header.record) - set(RECORD_LINE_FIELDS) - set(COMMENT_FIELDS)
        if unknown:
            raise ValueError(f"{record}: unknown header fields {sorted(unknown)}")
        f = unpacked["files"][record]
        record_rows.append(
            [header.record.get(c) for c in (*RECORD_LINE_FIELDS, *COMMENT_FIELDS)]
            + [f[".hea"], f[".hea_sha256"], f.get(".dat"), f.get(".dat_sha256")]
        )
        for i, sig in enumerate(header.signals):
            signal_rows.append([record, str(i), *(sig[c] for c in SIGNAL_FIELDS)])
    return record_rows, signal_rows


def load(unpacked: dict) -> dict:
    settings = Settings.from_env()
    manifest = framework.RawManifest.from_dict(unpacked["zip_manifest"])
    batch_id = unpacked["batch_id"]
    started_at: datetime = utcnow()
    spark = get_spark(settings)
    record_rows, signal_rows = build_rows(unpacked)
    result = {"batch_id": batch_id, "version": VERSION}
    for table, columns, rows, comment in (
        (RECORDS_TABLE, record_columns(), record_rows,
         "PhysioNet TPEHG 1.0.1: one row per EHG recording (WFDB header + clinical comments). "
         "Signals stay in raw-files (.dat). Docs: docs/sources/physionet_tpehg.md"),
        (SIGNALS_TABLE, signal_columns(), signal_rows,
         "PhysioNet TPEHG 1.0.1: one row per signal (channel/filter) of a recording, WFDB "
         "header tokens. Docs: docs/sources/physionet_tpehg.md"),
    ):  # fmt: skip
        loaded = framework.load_rows(
            spark,
            settings,
            table=table,
            comment=comment,
            columns=columns,
            rows=rows,
            manifest=manifest,
            batch_id=batch_id,
        )
        framework.log_ingestion(
            spark,
            settings,
            manifest=manifest,
            table=table,
            batch_id=batch_id,
            rows_loaded=loaded,
            status="loaded",
            started_at=started_at,
            run_id=unpacked.get("run_id", ""),
        )
        result[table] = {"rows_in_source": len(rows), "rows_loaded": loaded}
    return result


def gx_checks(table: str, rows: int) -> list[Check]:
    checks = [
        Check("row_count_equals_headers", "error", "ExpectTableRowCountToEqual",
              {"value": rows}, str(rows)),
    ]  # fmt: skip
    if table == RECORDS_TABLE:
        checks += [
            Check("record_count_documented", "error", "ExpectTableRowCountToEqual",
                  {"value": EXPECTED_RECORDS}, str(EXPECTED_RECORDS)),
            Check("record_name_unique", "error", "ExpectColumnValuesToBeUnique",
                  {"column": "record_name"}, "unique"),
            Check("gestation_decimal", "error", "ExpectColumnValuesToMatchRegex",
                  {"column": "gestation", "regex": r"^[0-9]+(\.[0-9]+)?$"}, "weeks, decimal"),
            Check("dat_file_present", "error", "ExpectColumnValuesToNotBeNull",
                  {"column": "dat_file"}, "every record has a .dat"),
        ]  # fmt: skip
    else:
        checks.append(
            Check("signal_key_unique", "error", "ExpectCompoundColumnsToBeUnique",
                  {"column_list": ["record_name", "signal_index"]}, "unique")
        )  # fmt: skip
    return checks


def preterm_check(settings: Settings, batch_id: str) -> DqResult:
    """Documented split: 38 preterm (< 37 weeks at delivery) / 262 term."""
    spark = get_spark(settings)
    n = (
        spark.table(settings.table(RECORDS_TABLE))
        .where(f"_source_version = '{VERSION}' AND CAST(Gestation AS DOUBLE) < 37")
        .count()
    )
    term = EXPECTED_RECORDS - EXPECTED_PRETERM
    return python_check(
        batch_id=batch_id, table=RECORDS_TABLE, source_version=VERSION,
        name="preterm_count_documented", severity="error", success=n == EXPECTED_PRETERM,
        observed=n, expected=f"{EXPECTED_PRETERM} preterm / {term} term",
    )  # fmt: skip


def validate(load_result: dict) -> list[dict]:
    settings = Settings.from_env()
    results: list[DqResult] = []
    for table in (RECORDS_TABLE, SIGNALS_TABLE):
        results += run_gx_checks(
            settings,
            batch_id=load_result["batch_id"],
            table=table,
            source_version=VERSION,
            checks=gx_checks(table, int(load_result[table]["rows_in_source"])),
        )
    results.append(preterm_check(settings, load_result["batch_id"]))
    write_dq_results(get_spark(settings), settings, results)
    raise_on_errors(results)
    return [{"check": r.check_name, "severity": r.severity, "success": r.success} for r in results]
