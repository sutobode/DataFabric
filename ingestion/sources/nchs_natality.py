"""CDC NCHS Natality public-use files (fixed width) -> bronze.nchs__natality_us / _territories.

One run = one data year and one file kind ("us" = 50 states + DC, "ps" = territories).

extract:  HEAD the CDC zip; reuse the stored raw zip if size + Last-Modified are unchanged,
          otherwise download it once into raw-files/nchs/<dataset>/<version>/ (+ SHA-256 manifest).
          version = name of the .txt inside the zip (NCHS re-issues files under new names).
stage:    verify the zip checksum, stream ``7z e -so`` (Deflate64) straight into the staging
          bucket - no multi-GB temporary file in the airflow container.
load:     Spark Connect reads the text file, checks record length / blank filler positions /
          birth year in one pass (error level), cuts every field of the year's YAML layout as an
          untrimmed STRING and overwrites the ``data_year`` partition.
validate: GX on Trino (row count, codes); on success the staged .txt is deleted.

Layouts: ingestion/schemas/nchs_natality/<year>.yaml.  Docs: docs/sources/nchs_natality.md
"""

from __future__ import annotations

import dataclasses
import hashlib
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any

import requests
import yaml

from common import s3 as s3util
from common.config import Settings
from common.download import http_download
from common.iceberg import SourceColumn, ensure_bronze_table, overwrite_partition
from common.ingestion_log import utcnow, write_dq_results
from common.spark import get_spark
from ingestion import framework
from quality.bronze_dq import Check, python_check, raise_on_errors, run_gx_checks

if TYPE_CHECKING:
    from pyspark.sql import DataFrame

    from common.ingestion_log import DqResult

SOURCE = "nchs"
LAYOUT_DIR = Path(__file__).resolve().parents[1] / "schemas" / "nchs_natality"
YEARS = range(2016, 2026)

# Files whose record count differs from the User Guide for a documented reason. The check
# accepts exactly this count (any other count still fails); see docs/sources/nchs_natality.md.
# (year, kind code) -> (accepted rows, reason)
KNOWN_ROW_DIFFS: dict[tuple[int, str], tuple[int, str]] = {
    (2021, "ps"): (
        23_458,
        "User Guide 2021 says 23,448 = 23,400 by occurrence + 48 foreign residents; the file "
        "has the same 23,400 by occurrence but 58 RESTATUS=4 records (checked 03/12/2026)",
    ),
}
SEVEN_ZIP = shutil.which("7z") or "7z"


@dataclass(frozen=True)
class Kind:
    code: str  # "us" | "ps" (key in the layout YAML ``files``)
    dataset: str
    table: str
    label: str


KINDS: dict[str, Kind] = {
    "us": Kind("us", "natality_us", "nchs__natality_us", "United States (50 states + DC)"),
    "ps": Kind(
        "ps",
        "natality_territories",
        "nchs__natality_territories",
        "US territories (PR, VI, GU, AS, MP)",
    ),
}

PARTITION_COLUMN = ("data_year", "INT", "Data year of the NCHS file (partition)")


# ---- layout ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Field:
    name: str
    start: int  # 1-based
    length: int
    description: str

    @property
    def end(self) -> int:
        return self.start + self.length - 1


@dataclass(frozen=True)
class Layout:
    year: int
    record_length: int
    files: dict[str, dict[str, Any]]
    fields: tuple[Field, ...]

    def uncovered(self) -> list[tuple[int, int]]:
        """(start, length) ranges not covered by any field; must be blank in every record."""
        ranges: list[tuple[int, int]] = []
        pos = 1
        for f in self.fields:
            if f.start > pos:
                ranges.append((pos, f.start - pos))
            pos = max(pos, f.end + 1)
        if pos <= self.record_length:
            ranges.append((pos, self.record_length - pos + 1))
        return ranges


@cache
def load_layout(year: int) -> Layout:
    data = yaml.safe_load((LAYOUT_DIR / f"{year}.yaml").read_text(encoding="utf-8"))
    fields = tuple(Field(**f) for f in data["fields"])
    return Layout(year, int(data["record_length"]), data["files"], fields)


@cache
def table_columns() -> tuple[SourceColumn, ...]:
    """Union of all yearly layouts, ordered by position (one Iceberg schema for every year).

    A field absent from a year's layout is NULL for that year; the column comment says where
    the field sits and which years carry it. Names are compared case-insensitively; the most
    recent spelling wins.
    """
    seen: dict[str, tuple[Field, list[int]]] = {}
    for year in YEARS:
        for f in load_layout(year).fields:
            key = f.name.lower()
            years = seen[key][1] if key in seen else []
            seen[key] = (f, [*years, year])
    columns = []
    for f, years in sorted(seen.values(), key=lambda v: (v[0].start, v[0].name.lower())):
        span = (
            f"{years[0]}-{years[-1]}"
            if years == list(range(years[0], years[-1] + 1))
            else (",".join(map(str, years)))
        )
        comment = f"{f.description} | positions {f.start}-{f.end} | years {span}"
        columns.append(SourceColumn(f.name, comment))
    return tuple(columns)


# ---- extract --------------------------------------------------------------------------------


def remote_fingerprint(url: str, user_agent: str) -> dict[str, Any]:
    resp = requests.head(url, headers={"User-Agent": user_agent}, timeout=60, allow_redirects=True)
    resp.raise_for_status()
    return {
        "http_size": int(resp.headers.get("Content-Length", -1)),
        "http_last_modified": resp.headers.get("Last-Modified", ""),
    }


def inner_text_name(zip_path: Path) -> str:
    """Name of the single .txt member of a NCHS zip (``7z l -slt``)."""
    # Fixed binary; the only argument is a path we created ourselves.
    out = subprocess.run(  # noqa: S603
        [SEVEN_ZIP, "l", "-slt", str(zip_path)], check=True, capture_output=True, text=True
    ).stdout
    names = [
        line.split("=", 1)[1].strip()
        for line in out.splitlines()
        if line.startswith("Path = ") and line.lower().rstrip().endswith(".txt")
    ]
    if len(names) != 1:
        raise ValueError(f"expected exactly one .txt in {zip_path.name}, found {names}")
    return names[0]


def _stored_manifest(settings: Settings, kind: Kind, year: int, fingerprint: dict) -> dict | None:
    s3 = s3util.client(settings)
    bucket = settings.buckets.raw
    for key in s3util.list_keys(s3, bucket, f"{SOURCE}/{kind.dataset}/"):
        if not key.endswith(framework.MANIFEST):
            continue
        manifest = s3util.get_json(s3, bucket, key)
        extra = manifest.get("extra", {})
        if extra.get("data_year") == year and all(
            extra.get(k) == v for k, v in fingerprint.items()
        ):
            return manifest
    return None


def extract(year: int, kind_code: str) -> dict:
    settings = Settings.from_env()
    kind = KINDS[kind_code]
    url = load_layout(year).files[kind.code]["url"]
    fingerprint = remote_fingerprint(url, settings.http_user_agent)
    stored = _stored_manifest(settings, kind, year, fingerprint)
    if stored:
        return stored

    s3 = s3util.client(settings)
    bucket = settings.buckets.raw
    zip_name = url.rsplit("/", 1)[1]
    with tempfile.TemporaryDirectory(prefix="nchs-") as tmp:
        got = http_download(url, Path(tmp) / zip_name, user_agent=settings.http_user_agent)
        member = inner_text_name(got.path)
        version = Path(member).stem
        prefix = framework.raw_prefix(SOURCE, kind.dataset, version)
        manifest_key = f"{prefix}/{framework.MANIFEST}"
        if s3util.exists(s3, bucket, manifest_key):  # same release, re-published timestamp
            stored = s3util.get_json(s3, bucket, manifest_key)
            if stored["sha256"] != got.sha256:
                raise ValueError(f"{zip_name}: same member {member} but different SHA-256")
            stored["extra"].update(fingerprint)  # remember the new HTTP fingerprint
            s3util.put_json(s3, bucket, manifest_key, stored)
            return stored
        key = f"{prefix}/{zip_name}"
        s3util.upload_file(s3, got.path, bucket, key)
        manifest = framework.RawManifest(
            source=SOURCE,
            dataset=kind.dataset,
            version=version,
            url=url,
            file_name=zip_name,
            bucket=bucket,
            key=key,
            sha256=got.sha256,
            size=got.size,
            rows=-1,  # counted when the .txt is staged (see stage())
            retrieved_at=datetime.now(UTC).isoformat(timespec="seconds"),
            extra={"data_year": year, "kind": kind.code, "member": member, **fingerprint},
        )
        s3util.put_json(s3, bucket, manifest_key, manifest.to_dict())
    return manifest.to_dict()


# ---- stage ----------------------------------------------------------------------------------


class _CountingReader:
    """File-like wrapper that hashes and counts lines of a stream while boto3 uploads it."""

    def __init__(self, raw: IO[bytes]) -> None:
        self._raw = raw
        self.sha256 = hashlib.sha256()
        self.lines = 0
        self.size = 0

    def read(self, size: int = -1) -> bytes:
        chunk = self._raw.read(size)
        self.sha256.update(chunk)
        self.lines += chunk.count(b"\n")
        self.size += len(chunk)
        return chunk


def staging_key(manifest: framework.RawManifest) -> str:
    return f"{SOURCE}/{manifest.dataset}/{manifest.version}.txt"


def stage(manifest_dict: dict) -> dict:
    from boto3.s3.transfer import TransferConfig

    settings = Settings.from_env()
    manifest = framework.RawManifest.from_dict(manifest_dict)
    s3 = s3util.client(settings)
    key = staging_key(manifest)
    with tempfile.TemporaryDirectory(prefix="nchs-") as tmp:
        zip_path, sha256 = framework.fetch_raw(settings, manifest, Path(tmp))
        if sha256 != manifest.sha256:
            raise RuntimeError(f"raw zip checksum mismatch: {sha256} != {manifest.sha256}")
        member = manifest.extra["member"]
        # Fixed binary; the member name comes from our own manifest (7z listing).
        proc = subprocess.Popen(  # noqa: S603
            [SEVEN_ZIP, "e", "-so", str(zip_path), member],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        assert proc.stdout is not None
        reader = _CountingReader(proc.stdout)
        # A pipe is not seekable: boto3 buffers up to max_in_memory_upload_chunks parts in RAM
        # (default 10 x chunk). Keep it ~3 x 32 MB so the 2 GB airflow container is not at risk.
        config = TransferConfig(multipart_chunksize=32 * 1024 * 1024, max_concurrency=2)
        config.max_in_memory_upload_chunks = 3  # s3transfer option, not a constructor argument
        s3.upload_fileobj(reader, settings.buckets.staging, key, Config=config)
        stderr = proc.stderr.read().decode(errors="replace") if proc.stderr else ""
        if proc.wait() != 0:
            raise RuntimeError(f"7z failed ({proc.returncode}): {stderr[-1000:]}")
    return {
        "manifest": manifest.to_dict(),
        "staging_bucket": settings.buckets.staging,
        "staging_key": key,
        "txt_sha256": reader.sha256.hexdigest(),
        "txt_size": reader.size,
        "txt_lines": reader.lines,
        "raw_sha256_verified": sha256,
    }


# ---- load -----------------------------------------------------------------------------------


def _profile(raw: DataFrame, layout: Layout) -> dict[str, Any]:
    """One Spark pass over the raw lines: error-level structural checks + PTB share."""
    from pyspark.sql import functions as sf

    value = sf.col("value")
    uncovered = layout.uncovered()
    aggs = [
        sf.count(sf.lit(1)).alias("rows"),
        sf.sum((sf.length(value) != layout.record_length).cast("long")).alias("bad_length"),
        sf.sum((sf.substring(value, 9, 4) != str(layout.year)).cast("long")).alias("wrong_year"),
        sf.sum((sf.substring(value, 503, 1) == "1").cast("long")).alias("ptb"),
        sf.sum(sf.substring(value, 503, 1).isin("1", "2").cast("long")).alias("ga_known"),
    ]
    aggs += [
        sf.sum((sf.trim(sf.substring(value, start, length)) != "").cast("long")).alias(
            f"u_{start}_{length}"
        )
        for start, length in uncovered
    ]
    row = raw.agg(*aggs).collect()[0].asDict()
    nonblank = {
        f"{s}-{s + n - 1}": int(row[f"u_{s}_{n}"] or 0) for s, n in uncovered if row[f"u_{s}_{n}"]
    }
    return {
        "rows": int(row["rows"]),
        "bad_length": int(row["bad_length"] or 0),
        "wrong_year": int(row["wrong_year"] or 0),
        "ptb": int(row["ptb"] or 0),
        "ga_known": int(row["ga_known"] or 0),
        "nonblank_uncovered": nonblank,
    }


def structural_checks(
    profile: dict[str, Any],
    layout: Layout,
    kind: Kind,
    staged: dict,
    *,
    batch_id: str,
    version: str,
) -> list[DqResult]:
    expected_rows = int(layout.files[kind.code]["expected_rows"])
    accepted_rows, note = KNOWN_ROW_DIFFS.get((layout.year, kind.code), (expected_rows, ""))
    common = {"batch_id": batch_id, "table": kind.table, "source_version": version}
    share = profile["ptb"] / profile["ga_known"] if profile["ga_known"] else 0.0
    return [
        python_check(**common, name="staged_lines_match_spark_rows", severity="error",
                     success=staged["txt_lines"] == profile["rows"],
                     observed=profile["rows"], expected=staged["txt_lines"]),
        python_check(**common, name="row_count_matches_user_guide", severity="error",
                     success=profile["rows"] == accepted_rows,
                     observed=profile["rows"],
                     expected=f"{expected_rows} ({accepted_rows} accepted: {note})" if note
                     else expected_rows),
        python_check(**common, name="record_length", severity="error",
                     success=profile["bad_length"] == 0,
                     observed=f"{profile['bad_length']} records with another length",
                     expected=f"every record {layout.record_length} chars"),
        python_check(**common, name="uncovered_positions_blank", severity="error",
                     success=not profile["nonblank_uncovered"],
                     observed=profile["nonblank_uncovered"] or "all blank",
                     expected="positions outside the layout are blank"),
        python_check(**common, name="dob_yy_equals_data_year", severity="error",
                     success=profile["wrong_year"] == 0,
                     observed=f"{profile['wrong_year']} records with another DOB_YY",
                     expected=str(layout.year)),
        python_check(**common, name="ptb_share_plausible", severity="warning",
                     success=0.07 <= share <= 0.13,
                     observed=f"{share:.4%} (OEGest_R3=1 / OEGest_R3 in 1,2)",
                     expected="7%-13% (US 2025 published: 10.41%)"),
    ]  # fmt: skip


def load(staged: dict, run_id: str = "") -> dict:
    from pyspark.sql import functions as sf

    settings = Settings.from_env()
    manifest = framework.RawManifest.from_dict(staged["manifest"])
    kind = KINDS[manifest.extra["kind"]]
    year = int(manifest.extra["data_year"])
    layout = load_layout(year)
    batch_id = framework.new_batch_id(SOURCE, f"{kind.code}{year}")
    started_at = utcnow()
    spark = get_spark(settings)
    path = f"s3a://{staged['staging_bucket']}/{staged['staging_key']}"
    raw = spark.read.text(path)

    profile = _profile(raw, layout)
    checks = structural_checks(
        profile, layout, kind, staged, batch_id=batch_id, version=manifest.version
    )
    write_dq_results(spark, settings, checks)
    raise_on_errors(checks)

    fq = settings.table(kind.table)
    columns = list(table_columns())
    ensure_bronze_table(
        spark,
        fq,
        columns,
        comment=(
            f"CDC NCHS Natality public-use file, {kind.label}. One row = one birth record; "
            "fixed-width fields cut by layout, original codes as untrimmed strings. "
            "Docs: docs/sources/nchs_natality.md"
        ),
        partition_by=PARTITION_COLUMN[0],
        extra_columns=[PARTITION_COLUMN],
    )
    present = {f.name.lower(): f for f in layout.fields}
    value = sf.col("value")
    selected = [
        (
            sf.substring(value, present[c.name.lower()].start, present[c.name.lower()].length)
            if c.name.lower() in present
            else sf.lit(None).cast("string")
        ).alias(c.name)
        for c in columns
    ]
    selected += [
        sf.lit(SOURCE).alias("_source"),
        sf.lit(manifest.uri).alias("_source_file"),
        sf.lit(manifest.version).alias("_source_version"),
        sf.lit(started_at).cast("timestamp").alias("_ingested_at"),
        sf.lit(batch_id).alias("_batch_id"),
        sf.lit(year).cast("int").alias(PARTITION_COLUMN[0]),
    ]
    overwrite_partition(raw.select(*selected), fq)
    rows_loaded = spark.table(fq).where(f"{PARTITION_COLUMN[0]} = {year}").count()

    framework.log_ingestion(
        spark,
        settings,
        manifest=dataclasses.replace(manifest, rows=profile["rows"]),
        table=kind.table,
        batch_id=batch_id,
        rows_loaded=rows_loaded,
        status="loaded",
        started_at=started_at,
        run_id=run_id,
        message=f"txt={manifest.extra['member']} sha256={staged['txt_sha256']}",
    )
    return {
        "batch_id": batch_id,
        "kind": kind.code,
        "data_year": year,
        "version": manifest.version,
        "rows_loaded": rows_loaded,
        "rows_in_source": profile["rows"],
        "staging_bucket": staged["staging_bucket"],
        "staging_key": staged["staging_key"],
    }


# ---- validate -------------------------------------------------------------------------------


def gx_checks(rows: int) -> list[Check]:
    """Trino exposes column names in lower case."""
    return [
        Check("row_count_equals_raw_file", "error", "ExpectTableRowCountToEqual",
              {"value": rows}, str(rows)),
        Check("dbwt_not_null", "error", "ExpectColumnValuesToNotBeNull",
              {"column": "dbwt"}, "no nulls"),
        Check("sex_codes", "warning", "ExpectColumnValuesToBeInSet",
              {"column": "sex", "value_set": ["M", "F"]}, "M, F"),
        Check("dbwt_format", "warning", "ExpectColumnValuesToMatchRegex",
              {"column": "dbwt", "regex": r"^[0-9]{4}$"}, "4 digits (9999 = not stated)"),
        Check("oegest_comb_format", "warning", "ExpectColumnValuesToMatchRegex",
              {"column": "oegest_comb", "regex": r"^[0-9]{2}$"}, "2 digits (99 = not stated)"),
        Check("oegest_r3_codes", "warning", "ExpectColumnValuesToBeInSet",
              {"column": "oegest_r3", "value_set": ["1", "2", "3"]}, "1, 2, 3"),
    ]  # fmt: skip


def validate(load_result: dict) -> list[dict]:
    settings = Settings.from_env()
    results = run_gx_checks(
        settings,
        batch_id=load_result["batch_id"],
        table=KINDS[load_result["kind"]].table,
        source_version=load_result["version"],
        checks=gx_checks(int(load_result["rows_in_source"])),
    )
    write_dq_results(get_spark(settings), settings, results)
    raise_on_errors(results)
    # ADR 0005: the staged file is removed once DQ has passed (raw zip stays in raw-files).
    s3 = s3util.client(settings)
    s3util.delete_object(s3, load_result["staging_bucket"], load_result["staging_key"])
    return [{"check": r.check_name, "severity": r.severity, "success": r.success} for r in results]


# ---- release check (quarterly DAG) ----------------------------------------------------------

FTP = "https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Datasets/DVS/natality"


def candidate_urls(year: int, kind_code: str) -> list[str]:
    """Possible names of a not-yet-known release (CDC changes the casing from year to year)."""
    names = {f"{p}{year}{k}.zip" for p in ("Nat", "nat") for k in (kind_code, kind_code.upper())}
    return [f"{FTP}/{n}" for n in sorted(names)]


def _url_exists(url: str, user_agent: str) -> bool:
    resp = requests.head(url, headers={"User-Agent": user_agent}, timeout=60, allow_redirects=True)
    return resp.status_code == 200


def release_check() -> dict:
    """Detect CDC releases that need a (re)load; never downloads or writes anything.

    - ``reissued``: a loaded year whose zip on the FTP no longer matches any stored manifest
      (size / Last-Modified changed) -> re-run ``nchs_natality_bronze`` for that year.
    - ``new_year``: the year after the last layout exists on the FTP -> a new layout YAML is
      needed first (``ingestion/tools/nchs_layout.py`` + User Guide), then a load.
    Raises (so the run fails and the alert callback fires) when there is something to do.
    """
    settings = Settings.from_env()
    s3 = s3util.client(settings)
    bucket = settings.buckets.raw
    reissued: list[str] = []
    for kind in KINDS.values():
        loaded: set[int] = set()
        for key in s3util.list_keys(s3, bucket, f"{SOURCE}/{kind.dataset}/"):
            if key.endswith(framework.MANIFEST):
                loaded.add(int(s3util.get_json(s3, bucket, key)["extra"]["data_year"]))
        for year in sorted(loaded):
            url = load_layout(year).files[kind.code]["url"]
            fingerprint = remote_fingerprint(url, settings.http_user_agent)
            if _stored_manifest(settings, kind, year, fingerprint) is None:
                reissued.append(f"{year}/{kind.code}: {url} {fingerprint}")
    next_year = max(YEARS) + 1
    new_year = [
        url
        for kind_code in KINDS
        for url in candidate_urls(next_year, kind_code)
        if _url_exists(url, settings.http_user_agent)
    ]
    result = {"reissued": reissued, "new_year": new_year, "checked_next_year": next_year}
    if reissued or new_year:
        raise RuntimeError(f"NCHS release needs action: {result}")
    return result
