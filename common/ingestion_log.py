"""Operational tables: bronze._ingestion_log and bronze._dq_results (append-only)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from common.config import Settings

if TYPE_CHECKING:
    from pyspark.sql import SparkSession

INGESTION_LOG = "_ingestion_log"
DQ_RESULTS = "_dq_results"

_LOG_SCHEMA = (
    "batch_id STRING, source STRING, table_name STRING, source_version STRING, "
    "source_file STRING, sha256 STRING, file_size BIGINT, rows_in_source BIGINT, "
    "rows_loaded BIGINT, status STRING, message STRING, run_id STRING, "
    "started_at TIMESTAMP, finished_at TIMESTAMP"
)
_DQ_SCHEMA = (
    "batch_id STRING, table_name STRING, source_version STRING, check_name STRING, "
    "severity STRING, success BOOLEAN, observed STRING, expected STRING, engine STRING, "
    "checked_at TIMESTAMP"
)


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


def _ensure(spark: SparkSession, fq: str, schema: str) -> None:
    spark.sql(
        f"CREATE TABLE IF NOT EXISTS {fq} ({schema}) USING iceberg "
        "TBLPROPERTIES ('format-version'='2')"
    )


def write_ingestion_log(spark: SparkSession, settings: Settings, rec: IngestionRecord) -> None:
    fq = settings.table(INGESTION_LOG)
    _ensure(spark, fq, _LOG_SCHEMA)
    spark.createDataFrame([tuple(asdict(rec).values())], _LOG_SCHEMA).writeTo(fq).append()


def write_dq_results(spark: SparkSession, settings: Settings, results: list[DqResult]) -> None:
    if not results:
        return
    fq = settings.table(DQ_RESULTS)
    _ensure(spark, fq, _DQ_SCHEMA)
    rows = [tuple(asdict(r).values()) for r in results]
    spark.createDataFrame(rows, _DQ_SCHEMA).writeTo(fq).append()
