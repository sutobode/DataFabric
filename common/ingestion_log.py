"""Operational tables: bronze._ingestion_log and bronze._dq_results (append-only)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from common.config import Settings
from common.iceberg import _q

if TYPE_CHECKING:
    from pyspark.sql import SparkSession

INGESTION_LOG = "_ingestion_log"
DQ_RESULTS = "_dq_results"

# (name, type, description): descriptions become Iceberg column comments (visible in DBeaver,
# DESCRIBE, dbt docs), like the source tables.
_LOG_COLUMNS = [
    ("batch_id", "STRING", "Load id; joins to _batch_id of the Bronze table and to _dq_results"),
    ("source", "STRING", "Source system: nchs, who_gho, unicef, worldbank, physionet"),
    ("table_name", "STRING", "Bronze table written by this load"),
    ("source_version", "STRING", "Release/file name or extraction date (= _source_version)"),
    ("source_file", "STRING", "Original file in raw-files (s3://raw-files/...) or Kafka topic"),
    ("sha256", "STRING", "SHA-256 of the original file (empty for API/stream loads)"),
    ("file_size", "BIGINT", "Size of the original file in bytes"),
    ("rows_in_source", "BIGINT", "Rows counted in the source file/response"),
    ("rows_loaded", "BIGINT", "Rows written to the Bronze table"),
    ("status", "STRING", "loaded = written; see _dq_results for the validation outcome"),
    ("message", "STRING", "Free-text note (warnings, skipped steps)"),
    ("run_id", "STRING", "Airflow run id that performed the load"),
    ("started_at", "TIMESTAMP", "Load start (UTC)"),
    ("finished_at", "TIMESTAMP", "Load end (UTC)"),
]
_DQ_COLUMNS = [
    ("batch_id", "STRING", "Load id checked (joins to _ingestion_log.batch_id)"),
    ("table_name", "STRING", "Bronze table checked"),
    ("source_version", "STRING", "Partition (_source_version) checked"),
    ("check_name", "STRING", "Check id, e.g. row_count_matches_user_guide"),
    ("severity", "STRING", "error = stops the DAG; warning = reported only"),
    ("success", "BOOLEAN", "true = check passed"),
    ("observed", "STRING", "Observed value"),
    ("expected", "STRING", "Expected value (from the source documentation)"),
    ("engine", "STRING", "Who ran the check: gx (GX Core on Trino) or python"),
    ("checked_at", "TIMESTAMP", "Check time (UTC)"),
]
_TABLE_COMMENTS = {
    "_ingestion_log": "One row per load of a Bronze table: file, checksum, row counts, status. "
    "Docs: docs/runbook/operations.md",
    "_dq_results": "Bronze data-quality results, one row per check per load. "
    "Docs: docs/runbook/operations.md",
}


def _schema(columns: list[tuple[str, str, str]]) -> str:
    return ", ".join(f"{n} {t}" for n, t, _ in columns)


_LOG_SCHEMA = _schema(_LOG_COLUMNS)
_DQ_SCHEMA = _schema(_DQ_COLUMNS)


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


@dataclass
class IngestionRecord:
    batch_id: str
    source: str
    table_name: str
    source_version: str
    source_file: str
    sha256: str
    file_size: int
    rows_in_source: int
    rows_loaded: int
    status: str
    message: str = ""
    run_id: str = ""
    started_at: datetime = field(default_factory=utcnow)
    finished_at: datetime = field(default_factory=utcnow)


@dataclass
class DqResult:
    batch_id: str
    table_name: str
    source_version: str
    check_name: str
    severity: str  # "error" stops the DAG, "warning" is reported only
    success: bool
    observed: str
    expected: str
    engine: str
    checked_at: datetime = field(default_factory=utcnow)


def _ensure(spark: SparkSession, fq: str, columns: list[tuple[str, str, str]]) -> None:
    comment = _TABLE_COMMENTS[fq.rsplit(".", 1)[1]]
    cols = ", ".join(f"{n} {t} COMMENT '{_q(d)}'" for n, t, d in columns)
    spark.sql(
        f"CREATE TABLE IF NOT EXISTS {fq} ({cols}) USING iceberg "
        f"COMMENT '{_q(comment)}' TBLPROPERTIES ('format-version'='2')"
    )
    # Tables created before the comments existed: add them once (metadata-only change).
    props = {r["key"]: r["value"] for r in spark.sql(f"SHOW TBLPROPERTIES {fq}").collect()}
    if props.get("comment") != comment:
        spark.sql(f"ALTER TABLE {fq} SET TBLPROPERTIES ('comment' = '{_q(comment)}')")
        for n, _t, d in columns:
            spark.sql(f"ALTER TABLE {fq} ALTER COLUMN {n} COMMENT '{_q(d)}'")


def write_ingestion_log(spark: SparkSession, settings: Settings, rec: IngestionRecord) -> None:
    fq = settings.table(INGESTION_LOG)
    _ensure(spark, fq, _LOG_COLUMNS)
    spark.createDataFrame([tuple(asdict(rec).values())], _LOG_SCHEMA).writeTo(fq).append()


def write_dq_results(spark: SparkSession, settings: Settings, results: list[DqResult]) -> None:
    if not results:
        return
    fq = settings.table(DQ_RESULTS)
    _ensure(spark, fq, _DQ_COLUMNS)
    rows = [tuple(asdict(r).values()) for r in results]
    spark.createDataFrame(rows, _DQ_SCHEMA).writeTo(fq).append()
