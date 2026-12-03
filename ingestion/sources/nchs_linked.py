"""CDC NCHS Linked Birth/Infant Death public-use files -> 4 Bronze tables.

One release (e.g. ``2024PE2023CO``) = 2 zips ("us", "ps" = Puerto Rico + Guam) x 4 members:
denominator (all births, 1346 chars) and numerator (infant deaths linked to their birth
record, 1743 chars) for the period year (2024) and for the cohort year (2023: denominator with
the cohort sequence number + the 2023 period numerator).

Tables (partition ``data_year`` = year of the file; ``_source_version`` = member name):
    nchs__linked_den_us, nchs__linked_num_us, nchs__linked_den_territories,
    nchs__linked_num_territories

extract:  HEAD the zip; reuse the stored raw zip if size + Last-Modified are unchanged, else
          download it once into raw-files/nchs/linked_<kind>/<release>/ (+ SHA-256 manifest);
          every expected member must be present exactly once.
stage:    verify the zip checksum, stream one member into the staging bucket (7z, no temp file).
load:     Spark Connect: record length, blank fillers, year, row count vs User Guide (error);
          fields cut as untrimmed STRING; overwrite the ``data_year`` partition.
validate: GX on Trino; on success the staged file is deleted.

Layout: ingestion/schemas/nchs_linked/<release>.yaml. Docs: docs/sources/nchs_linked.md
"""

from __future__ import annotations

import dataclasses
import re
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from common import s3 as s3util
from common.config import Settings
from common.download import http_download
from common.iceberg import SourceColumn, ensure_bronze_table, overwrite_partition
from common.ingestion_log import utcnow, write_dq_results
from common.spark import get_spark
from ingestion import fixedwidth, framework
from ingestion.sources.nchs_natality import remote_fingerprint
from quality.bronze_dq import Check, python_check, raise_on_errors, run_gx_checks

if TYPE_CHECKING:
    from pyspark.sql import DataFrame

    from common.ingestion_log import DqResult

SOURCE = "nchs"
LAYOUT_DIR = Path(__file__).resolve().parents[1] / "schemas" / "nchs_linked"
RELEASE = "2024PE2023CO"
PARTITION_COLUMN = ("data_year", "INT", "Year of the file: birth year (den), death year (num)")
KIND_LABELS = {"us": "United States (50 states + DC)", "ps": "Territories (Puerto Rico, Guam)"}
PART_LABELS = {
    "den": "denominator: all births of the year (birth certificate data)",
    "num": "numerator: infant deaths of the year linked to their birth certificate",
}
# VS2024LINK.Public.USDENPUB_r2026_01_08 ("PSDemPUB" is a CDC typo for DEN)
_MEMBER = re.compile(r"^VS(\d{4})LINK\.Public\.(US|PS)(DEN|DEM|NUM)PUB", re.IGNORECASE)


@dataclass(frozen=True)
class FileSpec:
    kind: str  # "us" | "ps"
    part: str  # "den" | "num"
    data_year: int
    expected_rows: int

    @property
    def table(self) -> str:
        return f"nchs__linked_{self.part}_{'us' if self.kind == 'us' else 'territories'}"

    @property
    def key(self) -> str:
        return f"{self.kind}_{self.part}_{self.data_year}"


@dataclass(frozen=True)
class LinkedLayout:
    release: str
    record_length: dict[str, int]
    zips: dict[str, str]
    files: tuple[FileSpec, ...]
    cohort_deaths: dict[str, Any]
    fields: dict[tuple[str, str], tuple[fixedwidth.Field, ...]]  # (kind, part) -> fields

    def file(self, key: str) -> FileSpec:
        return next(f for f in self.files if f.key == key)


@cache
def load_layout(release: str = RELEASE) -> LinkedLayout:
    data = yaml.safe_load((LAYOUT_DIR / f"{release}.yaml").read_text(encoding="utf-8"))
    fields: dict[tuple[str, str], list[fixedwidth.Field]] = {}
    for f in data["fields"]:
        for kind in f["kinds"]:
            for part in f["parts"]:
                fields.setdefault((kind, part), []).append(
                    fixedwidth.Field(f["name"], f["start"], f["length"], f["description"])
                )
    return LinkedLayout(
        release=data["release"],
        record_length=data["record_length"],
        zips=data["zips"],
        files=tuple(FileSpec(**f) for f in data["files"]),
        cohort_deaths=data["cohort_deaths"],
        fields={k: tuple(v) for k, v in fields.items()},
    )


def table_columns(kind: str, part: str, release: str = RELEASE) -> list[SourceColumn]:
    return [
        SourceColumn(f.name, f"{f.description} | positions {f.start}-{f.end}")
        for f in load_layout(release).fields[(kind, part)]
    ]


def classify_member(name: str) -> tuple[str, str, int]:
    """(kind, part, data_year) of a zip member, from its CDC file name."""
    m = _MEMBER.match(name)
    if not m:
        raise ValueError(f"unexpected member in linked zip: {name}")
    part = "num" if m[3].upper() == "NUM" else "den"
    return m[2].lower(), part, int(m[1])


def map_members(members: list[str], kind: str, layout: LinkedLayout) -> dict[str, str]:
    """file key -> member name; every expected file of ``kind`` exactly once, nothing else."""
    found: dict[str, list[str]] = {}
    for name in members:
        k, part, year = classify_member(name)
        found.setdefault(f"{k}_{part}_{year}", []).append(name)
    expected = {f.key for f in layout.files if f.kind == kind}
    if set(found) != expected or any(len(v) != 1 for v in found.values()):
        raise ValueError(f"linked zip members {found} do not match expected files {expected}")
    return {key: names[0] for key, names in found.items()}


# ---- extract --------------------------------------------------------------------------------


def dataset(kind: str) -> str:
    return f"linked_{'us' if kind == 'us' else 'territories'}"


def extract(kind: str, release: str = RELEASE) -> dict:
    settings = Settings.from_env()
    layout = load_layout(release)
    url = layout.zips[kind]
    s3 = s3util.client(settings)
    bucket = settings.buckets.raw
    prefix = framework.raw_prefix(SOURCE, dataset(kind), release)
    manifest_key = f"{prefix}/{framework.MANIFEST}"
    fingerprint = remote_fingerprint(url, settings.http_user_agent)
    if s3util.exists(s3, bucket, manifest_key):
        stored = s3util.get_json(s3, bucket, manifest_key)
        if all(stored["extra"].get(k) == v for k, v in fingerprint.items()):
            return stored

    zip_name = url.rsplit("/", 1)[1]
    with tempfile.TemporaryDirectory(prefix="nchs-linked-") as tmp:
        got = http_download(url, Path(tmp) / zip_name, user_agent=settings.http_user_agent)
        members = map_members(fixedwidth.zip_members(got.path), kind, layout)
        key = f"{prefix}/{zip_name}"
        s3util.upload_file(s3, got.path, bucket, key)
        manifest = framework.RawManifest(
            source=SOURCE,
            dataset=dataset(kind),
            version=release,
            url=url,
            file_name=zip_name,
            bucket=bucket,
            key=key,
            sha256=got.sha256,
            size=got.size,
            rows=-1,  # per member, counted when staged
            retrieved_at=datetime.now(UTC).isoformat(timespec="seconds"),
            extra={"release": release, "kind": kind, "members": members, **fingerprint},
        )
        s3util.put_json(s3, bucket, manifest_key, manifest.to_dict())
    return manifest.to_dict()


# ---- stage ----------------------------------------------------------------------------------


def stage(manifest_dict: dict, file_key: str) -> dict:
    settings = Settings.from_env()
    manifest = framework.RawManifest.from_dict(manifest_dict)
    member = manifest.extra["members"][file_key]
    s3 = s3util.client(settings)
    key = f"{SOURCE}/{manifest.dataset}/{manifest.version}/{member}.txt"
    with tempfile.TemporaryDirectory(prefix="nchs-linked-") as tmp:
        zip_path, sha256 = framework.fetch_raw(settings, manifest, Path(tmp))
        if sha256 != manifest.sha256:
            raise RuntimeError(f"raw zip checksum mismatch: {sha256} != {manifest.sha256}")
        streamed = fixedwidth.stream_member(s3, zip_path, member, settings.buckets.staging, key)
    return {
        "manifest": manifest.to_dict(),
        "file_key": file_key,
        "member": member,
        "staging_bucket": settings.buckets.staging,
        "staging_key": key,
        "txt_sha256": streamed["sha256"],
        "txt_size": streamed["size"],
        "txt_lines": streamed["lines"],
    }


# ---- load -----------------------------------------------------------------------------------

DOB_YY = (9, 4)
DOD_YY = (1672, 4)
OEGEST_R3 = 503
CO_SEQNUM = (365, 7)


def _profile(raw: DataFrame, spec: FileSpec, layout: LinkedLayout) -> dict[str, Any]:
    """One Spark pass over the raw lines."""
    from pyspark.sql import functions as sf

    value = sf.col("value")
    length = layout.record_length[spec.part]
    ranges = fixedwidth.uncovered(layout.fields[(spec.kind, spec.part)], length)
    year_pos = DOB_YY if spec.part == "den" else DOD_YY
    aggs = [
        sf.count(sf.lit(1)).alias("rows"),
        sf.sum((sf.length(value) != length).cast("long")).alias("bad_length"),
        sf.sum((sf.substring(value, *year_pos) != str(spec.data_year)).cast("long")).alias(
            "wrong_year"
        ),
        sf.sum((sf.substring(value, OEGEST_R3, 1) == "1").cast("long")).alias("ptb"),
        sf.sum(sf.substring(value, OEGEST_R3, 1).isin("1", "2").cast("long")).alias("ga_known"),
        sf.sum((sf.trim(sf.substring(value, *CO_SEQNUM)) != "").cast("long")).alias("co_seq"),
        *fixedwidth.blank_check_aggs(value, ranges),
    ]
    row = raw.agg(*aggs).collect()[0].asDict()
    return {
        "rows": int(row["rows"]),
        "bad_length": int(row["bad_length"] or 0),
        "wrong_year": int(row["wrong_year"] or 0),
        "ptb": int(row["ptb"] or 0),
        "ga_known": int(row["ga_known"] or 0),
        "co_seq": int(row["co_seq"] or 0),
        "nonblank_uncovered": fixedwidth.nonblank_ranges(row, ranges),
    }


def structural_checks(
    profile: dict[str, Any],
    spec: FileSpec,
    layout: LinkedLayout,
    staged: dict,
    *,
    batch_id: str,
    version: str,
) -> list[DqResult]:
    common = {"batch_id": batch_id, "table": spec.table, "source_version": version}
    year_field = "DOB_YY" if spec.part == "den" else "DOD_YY"
    checks = [
        python_check(**common, name="staged_lines_match_spark_rows", severity="error",
                     success=staged["txt_lines"] == profile["rows"],
                     observed=profile["rows"], expected=staged["txt_lines"]),
        python_check(**common, name="row_count_matches_user_guide", severity="error",
                     success=profile["rows"] == spec.expected_rows,
                     observed=profile["rows"], expected=spec.expected_rows),
        python_check(**common, name="record_length", severity="error",
                     success=profile["bad_length"] == 0,
                     observed=f"{profile['bad_length']} records with another length",
                     expected=f"every record {layout.record_length[spec.part]} chars"),
        python_check(**common, name="uncovered_positions_blank", severity="error",
                     success=not profile["nonblank_uncovered"],
                     observed=profile["nonblank_uncovered"] or "all blank",
                     expected="positions outside the layout are blank"),
        python_check(**common, name=f"{year_field.lower()}_equals_data_year", severity="error",
                     success=profile["wrong_year"] == 0,
                     observed=f"{profile['wrong_year']} records with another {year_field}",
                     expected=str(spec.data_year)),
    ]  # fmt: skip
    if spec.part == "den" and spec.kind == "us":
        share = profile["ptb"] / profile["ga_known"] if profile["ga_known"] else 0.0
        checks.append(
            python_check(**common, name="ptb_share_plausible", severity="warning",
                         success=0.07 <= share <= 0.13,
                         observed=f"{share:.4%} (OEGest_R3=1 / OEGest_R3 in 1,2)",
                         expected="7%-13%")
        )  # fmt: skip
    cohort = layout.cohort_deaths
    if spec.part == "den" and (spec.kind, spec.data_year) == (cohort["kind"], cohort["data_year"]):
        checks.append(
            python_check(**common, name="cohort_deaths_match_user_guide", severity="warning",
                         success=profile["co_seq"] == cohort["expected"],
                         observed=f"{profile['co_seq']} records with CO_SEQNUM",
                         expected=f"{cohort['expected']} cohort infant deaths (User Guide)")
        )  # fmt: skip
    return checks


def load(staged: dict, run_id: str = "") -> dict:
    from pyspark.sql import functions as sf

    settings = Settings.from_env()
    manifest = framework.RawManifest.from_dict(staged["manifest"])
    layout = load_layout(manifest.version)
    spec = layout.file(staged["file_key"])
    version = staged["member"]
    batch_id = framework.new_batch_id(SOURCE, f"linked-{spec.key}")
    started_at = utcnow()
    spark = get_spark(settings)
    raw = spark.read.text(f"s3a://{staged['staging_bucket']}/{staged['staging_key']}")

    profile = _profile(raw, spec, layout)
    checks = structural_checks(profile, spec, layout, staged, batch_id=batch_id, version=version)
    write_dq_results(spark, settings, checks)
    raise_on_errors(checks)

    fq = settings.table(spec.table)
    columns = table_columns(spec.kind, spec.part, manifest.version)
    ensure_bronze_table(
        spark,
        fq,
        columns,
        comment=(
            f"CDC NCHS Linked Birth/Infant Death public-use file, {KIND_LABELS[spec.kind]}, "
            f"{PART_LABELS[spec.part]}. Fixed-width fields cut by layout, original codes as "
            "untrimmed strings. Docs: docs/sources/nchs_linked.md"
        ),
        partition_by=PARTITION_COLUMN[0],
        extra_columns=[PARTITION_COLUMN],
    )
    value = sf.col("value")
    by_name = {f.name: f for f in layout.fields[(spec.kind, spec.part)]}
    selected = [
        sf.substring(value, by_name[c.name].start, by_name[c.name].length).alias(c.name)
        for c in columns
    ]
    selected += [
        sf.lit(SOURCE).alias("_source"),
        sf.lit(manifest.uri).alias("_source_file"),
        sf.lit(version).alias("_source_version"),
        sf.lit(started_at).cast("timestamp").alias("_ingested_at"),
        sf.lit(batch_id).alias("_batch_id"),
        sf.lit(spec.data_year).cast("int").alias(PARTITION_COLUMN[0]),
    ]
    overwrite_partition(raw.select(*selected), fq)
    rows_loaded = spark.table(fq).where(f"{PARTITION_COLUMN[0]} = {spec.data_year}").count()
    framework.log_ingestion(
        spark,
        settings,
        manifest=dataclasses.replace(manifest, rows=profile["rows"]),
        table=spec.table,
        batch_id=batch_id,
        rows_loaded=rows_loaded,
        status="loaded",
        started_at=started_at,
        run_id=run_id,
        message=f"member={version} sha256={staged['txt_sha256']}",
    )
    return {
        "batch_id": batch_id,
        "file_key": spec.key,
        "table": spec.table,
        "version": version,
        "rows_loaded": rows_loaded,
        "rows_in_source": profile["rows"],
        "staging_bucket": staged["staging_bucket"],
        "staging_key": staged["staging_key"],
    }


# ---- validate -------------------------------------------------------------------------------


def gx_checks(part: str, rows: int) -> list[Check]:
    """Trino exposes column names in lower case."""
    checks = [
        Check("row_count_equals_raw_file", "error", "ExpectTableRowCountToEqual",
              {"value": rows}, str(rows)),
        Check("sex_codes", "warning", "ExpectColumnValuesToBeInSet",
              {"column": "sex", "value_set": ["M", "F"]}, "M, F"),
        Check("brthwgt_format", "warning", "ExpectColumnValuesToMatchRegex",
              {"column": "brthwgt", "regex": r"^[0-9]{4}$"}, "4 digits (9999 = not stated)"),
        Check("oegest_r3_codes", "warning", "ExpectColumnValuesToBeInSet",
              {"column": "oegest_r3", "value_set": ["1", "2", "3"]}, "1, 2, 3"),
    ]  # fmt: skip
    if part == "num":
        checks += [
            Check("agedx_under_one_year", "error", "ExpectColumnValuesToMatchRegex",
                  {"column": "agedx", "regex": r"^[0-3][0-9]{2}$"}, "000-364 days"),
            Check("ucod_not_blank", "error", "ExpectColumnValuesToMatchRegex",
                  {"column": "ucod", "regex": r"^[A-Z][0-9]"}, "ICD-10 code"),
        ]  # fmt: skip
    return checks


def validate(load_result: dict) -> list[dict]:
    settings = Settings.from_env()
    part = "num" if "_num_" in load_result["table"] else "den"
    results = run_gx_checks(
        settings,
        batch_id=load_result["batch_id"],
        table=load_result["table"],
        source_version=load_result["version"],
        checks=gx_checks(part, int(load_result["rows_in_source"])),
    )
    write_dq_results(get_spark(settings), settings, results)
    raise_on_errors(results)
    s3 = s3util.client(settings)
    s3util.delete_object(s3, load_result["staging_bucket"], load_result["staging_key"])
    return [{"check": r.check_name, "severity": r.severity, "success": r.success} for r in results]
