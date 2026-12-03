"""Shared Bronze ingestion steps: raw storage (+SHA-256 manifest), load, log, DQ.

Raw layout:  raw-files/<source>/<dataset>/<version>/<file>  +  _manifest.json
A version that already has a manifest is never downloaded again (raw files are immutable),
so re-running a DAG for the same version is idempotent.
"""

from __future__ import annotations

import tempfile
import uuid
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from common import s3 as s3util
from common.config import Settings
from common.download import http_download
from common.iceberg import SourceColumn, ensure_bronze_table, overwrite_partition, spark_schema
from common.ingestion_log import IngestionRecord, utcnow, write_ingestion_log

if TYPE_CHECKING:
    from pyspark.sql import SparkSession

MANIFEST = "_manifest.json"


@dataclass
class RawManifest:
    source: str
    dataset: str
    version: str
    url: str
    file_name: str
    bucket: str
    key: str
    sha256: str
    size: int
    rows: int
    retrieved_at: str
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def uri(self) -> str:
        return f"s3://{self.bucket}/{self.key}"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RawManifest:
        return cls(**data)


def new_batch_id(source: str, version: str) -> str:
    return f"{source}-{version}-{uuid.uuid4().hex[:8]}"


def raw_prefix(source: str, dataset: str, version: str) -> str:
    return f"{source}/{dataset}/{version}"


def store_raw_from_url(
    settings: Settings,
    *,
    source: str,
    dataset: str,
    version: str,
    url: str,
    file_name: str,
    count_rows: Callable[[Path], int],
    extra: dict[str, Any] | None = None,
) -> RawManifest:
    """Download ``url`` once per version into raw-files and write a manifest (idempotent)."""
    s3 = s3util.client(settings)
    bucket = settings.buckets.raw
    prefix = raw_prefix(source, dataset, version)
    manifest_key = f"{prefix}/{MANIFEST}"
    if s3util.exists(s3, bucket, manifest_key):
        return RawManifest.from_dict(s3util.get_json(s3, bucket, manifest_key))

    with tempfile.TemporaryDirectory(prefix=f"{source}-") as tmp:
        got = http_download(url, Path(tmp) / file_name, user_agent=settings.http_user_agent)
        rows = count_rows(got.path)
        key = f"{prefix}/{file_name}"
        s3util.upload_file(s3, got.path, bucket, key)
        manifest = RawManifest(
            source=source,
            dataset=dataset,
            version=version,
            url=url,
            file_name=file_name,
            bucket=bucket,
            key=key,
            sha256=got.sha256,
            size=got.size,
            rows=rows,
            retrieved_at=datetime.now(UTC).isoformat(timespec="seconds"),
            extra={"content_type": got.content_type, **(extra or {})},
        )
        s3util.put_json(s3, bucket, manifest_key, manifest.to_dict())
    return manifest


def fetch_raw(settings: Settings, manifest: RawManifest, workdir: Path) -> tuple[Path, str]:
    """Copy the raw file locally and return (path, sha256 recomputed from storage)."""
    s3 = s3util.client(settings)
    path = s3util.download_file(s3, manifest.bucket, manifest.key, workdir / manifest.file_name)
    return path, s3util.sha256_file(path)


def load_rows(
    spark: SparkSession,
    settings: Settings,
    *,
    table: str,
    comment: str,
    columns: list[SourceColumn],
    rows: Sequence[Sequence[str]],
    manifest: RawManifest,
    batch_id: str,
) -> int:
    """Write small sources (API extracts) via Spark Connect; returns rows in the partition."""
    fq = settings.table(table)
    ensure_bronze_table(spark, fq, columns, comment=comment)
    ingested_at = utcnow()
    tech = (manifest.source, manifest.uri, manifest.version, ingested_at, batch_id)
    data = [tuple(r) + tech for r in rows]
    df = spark.createDataFrame(data, spark_schema(columns))
    overwrite_partition(df, fq)
    return spark.table(fq).where(f"_source_version = '{manifest.version}'").count()


def log_ingestion(
    spark: SparkSession,
    settings: Settings,
    *,
    manifest: RawManifest,
    table: str,
    batch_id: str,
    rows_loaded: int,
    status: str,
    started_at: datetime,
    run_id: str = "",
    message: str = "",
) -> None:
    write_ingestion_log(
        spark,
        settings,
        IngestionRecord(
            batch_id=batch_id,
            source=manifest.source,
            table_name=table,
            source_version=manifest.version,
            source_file=manifest.uri,
            sha256=manifest.sha256,
            file_size=manifest.size,
            rows_in_source=manifest.rows,
            rows_loaded=rows_loaded,
            status=status,
            message=message,
            run_id=run_id,
            started_at=started_at,
            finished_at=utcnow(),
        ),
    )
