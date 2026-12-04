"""Iceberg table maintenance for Bronze, Silver, Gold (CLAUDE.md "Iceberg": periodic upkeep).

Every table in ``MAINTAINED_NAMESPACES`` is maintained, so Silver/Gold tables built later by the
team (dbt or Spark) are covered without code changes.

Per table, through Spark Connect + Iceberg Spark procedures:
- ``rewrite_data_files``  only for streaming tables (many small files per micro-batch);
  batch tables are written once per partition and are already at target file size.
- ``rewrite_manifests``   every table (metadata only, cheap).
- ``expire_snapshots``    snapshots older than ``older_than_days`` (keep at least
  ``retain_last``) - **deletes** snapshots and the data files only they reference.
- ``remove_orphan_files`` files under the table location not referenced by any snapshot (e.g.
  left by a failed write) - **deletes** files.

Deleting is guarded (CLAUDE.md: no snapshot deletion without confirmation): unless
``apply_deletes`` is true, expire is only *reported* (snapshots that would expire) and orphan
removal runs with ``dry_run => true``.

Retention (owner decision 04/12/2026): about two months. Snapshots and orphan files are only
deleted once they are older than ``RETENTION_DAYS`` (60), and the last 5 snapshots are always
kept, so time travel / rollback covers roughly the last two months.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from common.config import Settings
from common.spark import get_spark

if TYPE_CHECKING:
    from pyspark.sql import SparkSession

STREAMING_PREFIX = "stream__"
MAINTAINED_NAMESPACES = ("bronze", "silver", "gold")


RETENTION_DAYS = 60  # ~2 months, see module docstring


@dataclass
class TableReport:
    table: str
    compacted: dict = field(default_factory=dict)
    manifests_rewritten: int = 0
    snapshots_expirable: int = 0
    snapshots_expired: int = 0
    orphan_files: int = 0
    orphans_deleted: bool = False


def tables_in(spark: SparkSession, settings: Settings, namespace: str) -> list[str]:
    """Tables of one namespace as ``<namespace>.<table>`` (empty if the namespace is missing)."""
    ns = f"{settings.catalog}.{namespace}"
    if not spark.sql(f"SHOW NAMESPACES IN {settings.catalog} LIKE '{namespace}'").collect():
        return []
    rows = spark.sql(f"SHOW TABLES IN {ns}").collect()
    return sorted(f"{namespace}.{r['tableName']}" for r in rows)


def _listing_location(spark: SparkSession, fq: str) -> str:
    """Table location with the s3a:// scheme.

    Iceberg's FileIO writes ``s3://`` paths, but remove_orphan_files lists files through Hadoop,
    which only has the ``s3a`` driver (hadoop-aws). Iceberg treats s3/s3a as equal schemes when
    comparing listed files with metadata, so listing via s3a is safe.
    """
    rows = spark.sql(f"DESCRIBE TABLE EXTENDED {fq}").collect()
    location = next(r["data_type"] for r in rows if r["col_name"] == "Location")
    return "s3a://" + location.split("://", 1)[1]


def _ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def maintain_table(
    spark: SparkSession,
    settings: Settings,
    table: str,
    *,
    older_than_days: int = RETENTION_DAYS,
    retain_last: int = 5,
    apply_deletes: bool = False,
) -> TableReport:
    from pyspark.sql import functions as sf

    cat = settings.catalog
    ident = table if "." in table else f"{settings.bronze_namespace}.{table}"
    fq = f"{cat}.{ident}"
    cutoff = datetime.now(UTC) - timedelta(days=older_than_days)
    report = TableReport(table)

    if ident.split(".", 1)[1].startswith(STREAMING_PREFIX):
        row = spark.sql(f"CALL {cat}.system.rewrite_data_files(table => '{ident}')").collect()[0]
        report.compacted = {k: int(v or 0) for k, v in row.asDict().items()}
    row = spark.sql(f"CALL {cat}.system.rewrite_manifests(table => '{ident}')").collect()[0]
    report.manifests_rewritten = int(row["rewritten_manifests_count"] or 0)

    snapshots = spark.table(f"{fq}.snapshots")  # metadata table; no SQL string building
    total = snapshots.count()
    old = snapshots.where(sf.col("committed_at") < sf.lit(cutoff.replace(tzinfo=None))).count()
    report.snapshots_expirable = max(0, min(old, total - retain_last))
    if apply_deletes and report.snapshots_expirable:
        row = spark.sql(
            f"CALL {cat}.system.expire_snapshots(table => '{ident}', "
            f"older_than => TIMESTAMP '{_ts(cutoff)}', retain_last => {retain_last})"
        ).collect()[0]
        report.snapshots_expired = report.snapshots_expirable
        report.compacted["deleted_data_files"] = int(row["deleted_data_files_count"] or 0)

    # Orphans younger than 3 days may belong to a write in progress: never touch them.
    orphan_cutoff = datetime.now(UTC) - timedelta(days=max(3, older_than_days))
    orphans = spark.sql(
        f"CALL {cat}.system.remove_orphan_files(table => '{ident}', "
        f"location => '{_listing_location(spark, fq)}', "
        f"older_than => TIMESTAMP '{_ts(orphan_cutoff)}', "
        f"dry_run => {'false' if apply_deletes else 'true'})"
    ).collect()
    report.orphan_files = len(orphans)
    report.orphans_deleted = apply_deletes and bool(orphans)
    return report


def run(
    *, older_than_days: int = RETENTION_DAYS, retain_last: int = 5, apply_deletes: bool = False
) -> list[dict]:
    settings = Settings.from_env()
    spark = get_spark(settings)
    return [
        asdict(
            maintain_table(
                spark,
                settings,
                t,
                older_than_days=older_than_days,
                retain_last=retain_last,
                apply_deletes=apply_deletes,
            )
        )
        for ns in MAINTAINED_NAMESPACES
        for t in tables_in(spark, settings, ns)
    ]
