"""Iceberg helpers for Bronze tables (ADR 0005): string source columns + technical columns."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pyspark.sql import DataFrame, SparkSession

TECHNICAL_COLUMNS: list[tuple[str, str, str]] = [
    ("_source", "STRING", "Source system identifier"),
    ("_source_file", "STRING", "Raw file URI in raw-files bucket"),
    ("_source_version", "STRING", "Source release/extraction version (partition)"),
    ("_ingested_at", "TIMESTAMP", "UTC time the batch was written"),
    ("_batch_id", "STRING", "Ingestion batch id (see bronze._ingestion_log)"),
]
TECHNICAL_NAMES = [c[0] for c in TECHNICAL_COLUMNS]

TABLE_PROPERTIES = {
    "format-version": "2",
    "write.parquet.compression-codec": "zstd",
}


@dataclass(frozen=True)
class SourceColumn:
    """A Bronze source column: always STRING, original code values kept as-is."""

    name: str
    comment: str = ""


def _q(text: str) -> str:
    return text.replace("\\", "\\\\").replace("'", "\\'")


def spark_schema(columns: list[SourceColumn]) -> str:
    """DDL schema string for spark.createDataFrame (source columns + technical columns)."""
    parts = [f"`{c.name}` STRING" for c in columns]
    parts += [f"`{name}` {dtype}" for name, dtype, _ in TECHNICAL_COLUMNS]
    return ", ".join(parts)


def ensure_bronze_table(
    spark: SparkSession,
    fq_table: str,
    columns: list[SourceColumn],
    *,
    comment: str,
    partition_by: str = "_source_version",
    extra_columns: list[tuple[str, str, str]] | None = None,
) -> None:
    """Create the table if missing; add new source columns (backward-compatible evolution).

    ``extra_columns`` (name, type, comment) are technical columns specific to a source, e.g. the
    ``data_year`` partition column of NCHS; they are placed after the standard technical columns.
    """
    if not spark.catalog.tableExists(fq_table):
        cols = [f"`{c.name}` STRING COMMENT '{_q(c.comment)}'" for c in columns]
        cols += [f"`{n}` {t} COMMENT '{_q(d)}'" for n, t, d in TECHNICAL_COLUMNS]
        cols += [f"`{n}` {t} COMMENT '{_q(d)}'" for n, t, d in extra_columns or []]
        props = ", ".join(f"'{k}'='{v}'" for k, v in TABLE_PROPERTIES.items())
        spark.sql(
            f"CREATE TABLE {fq_table} ({', '.join(cols)}) USING iceberg "
            f"PARTITIONED BY (`{partition_by}`) COMMENT '{_q(comment)}' TBLPROPERTIES ({props})"
        )
        return
    existing = {f.name.lower() for f in spark.table(fq_table).schema.fields}
    missing = [c for c in columns if c.name.lower() not in existing]
    if missing:
        added = ", ".join(f"`{c.name}` STRING COMMENT '{_q(c.comment)}'" for c in missing)
        spark.sql(f"ALTER TABLE {fq_table} ADD COLUMNS ({added})")


def overwrite_partition(df: DataFrame, fq_table: str) -> None:
    """Idempotent write: replace only the partitions present in ``df``."""
    df.writeTo(fq_table).overwritePartitions()
