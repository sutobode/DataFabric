"""Shared helpers for JSON API sources (WHO GHO, World Bank): faithful parsing + multi-file load.

- Numbers keep their original text (``parse_float``/``parse_int`` = str), JSON null -> NULL.
- Nested objects are flattened with ``__`` (``country.id`` -> ``country__id``); the JSON path
  is kept in the column comment.
- Several raw files (e.g. one per indicator) are written to ONE version partition in a single
  overwrite, each row carrying the URI of its own raw file in ``_source_file``.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from common.config import Settings
from common.iceberg import SourceColumn, ensure_bronze_table, overwrite_partition, spark_schema
from common.ingestion_log import DqResult, utcnow
from quality.bronze_dq import python_check

if TYPE_CHECKING:
    from pyspark.sql import SparkSession

    from ingestion.framework import RawManifest


def read_json(path: Path) -> Any:  # noqa: ANN401 - arbitrary JSON document
    return json.loads(path.read_text(encoding="utf-8"), parse_float=str, parse_int=str)


def to_text(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool):  # JSON true/false -> source spelling
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def flatten(record: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    """``{"country": {"id": "VN"}}`` -> ``{"country__id": "VN"}`` (lists stay JSON text)."""
    out: dict[str, Any] = {}
    for key, value in record.items():
        name = f"{prefix}__{key}" if prefix else key
        if isinstance(value, dict):
            out |= flatten(value, name)
        else:
            out[name] = value
    return out


def columns_for(fields: Sequence[str]) -> list[SourceColumn]:
    names = [f.lower() for f in fields]
    if len(names) != len(set(names)):
        raise ValueError("column names are not unique (case-insensitive)")
    return [SourceColumn(f, f"JSON path: {f.replace('__', '.')}") for f in fields]


def rows_for(records: list[dict[str, Any]], fields: Sequence[str]) -> list[list[str | None]]:
    return [[to_text(r.get(f)) for f in fields] for r in records]


@dataclass
class Part:
    """Rows parsed from one raw file."""

    manifest: RawManifest
    rows: list[list[str | None]]


def write_parts(
    spark: SparkSession,
    settings: Settings,
    *,
    table: str,
    comment: str,
    columns: list[SourceColumn],
    parts: list[Part],
    batch_id: str,
) -> tuple[int, list[DqResult]]:
    """Overwrite the version partition with all parts; return (rows, per-file count checks)."""
    version = parts[0].manifest.version
    if any(p.manifest.version != version for p in parts):
        raise ValueError("all parts must share one version")
    fq = settings.table(table)
    ensure_bronze_table(spark, fq, columns, comment=comment)
    ingested_at = utcnow()
    data = [
        (*row, p.manifest.source, p.manifest.uri, version, ingested_at, batch_id)
        for p in parts
        for row in p.rows
    ]
    overwrite_partition(spark.createDataFrame(data, spark_schema(columns)), fq)
    partition = spark.table(fq).where(f"_source_version = '{version}'")
    per_file = {
        r["_source_file"]: r["count"] for r in partition.groupBy("_source_file").count().collect()
    }
    checks = [
        python_check(
            batch_id=batch_id,
            table=table,
            source_version=version,
            name=f"{p.manifest.dataset}:rows_loaded_equal_raw",
            severity="error",
            success=per_file.get(p.manifest.uri, 0) == len(p.rows),
            observed=per_file.get(p.manifest.uri, 0),
            expected=len(p.rows),
        )
        for p in parts
    ]
    return sum(per_file.values()), checks
