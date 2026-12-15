"""Export / import the Silver tables Gold reads, as one checksummed archive (no rebuild).

A teammate who already imported the Bronze snapshot can load the published Silver tables in a
few minutes instead of rebuilding them with dbt (~8-10 min per NCHS year). Only the tables of
the Silver interface are packed (docs/silver/gold-handoff.md section 1): internal staging
tables, simulated sources and Iceberg snapshot history are left out.

Since contract 0.3.0 the package also carries the multi-source tables (WHO / UNICEF / World
Bank indicators, NCHS Linked infant deaths, PhysioNet TPEHG records and samples).

Format: one plain .tar of Parquet files (zstd) + manifest.json, and a .sha256 next to it.
Parquet is already compressed (the record_key / source_row_hash columns are random hex at
their entropy limit), so compressing the tar again would gain almost nothing.

The package holds individual-level NCHS data: share it only inside the team
(docs/compliance.md), like the Bronze snapshot.

Run inside the airflow image (it has the S3 key for the staging bucket, Spark Connect, Trino):
  docker compose run --rm --no-deps -v "<dir>:/package" --entrypoint python airflow \
      -m transform.jobs.silver_package export /package
  docker compose run --rm --no-deps -v "<dir>:/package" --entrypoint python airflow \
      -m transform.jobs.silver_package import /package/<name>.tar
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tarfile
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from common import s3 as s3lib
from common.config import Settings
from common.spark import get_spark

if TYPE_CHECKING:
    from botocore.client import BaseClient
    from pyspark.sql import SparkSession

# Silver interface tables (gold-handoff.md 1, 8) -> partitioned by data_year?
TABLES: dict[str, bool] = {
    "birth_event": True,
    "maternal_factor": True,
    "quarantine__birth_event": True,
    "dq_metrics": False,
    "ref__nchs_code": False,
    "ref__kpi_reference": False,
    # multi-source entities (contract 0.3.0 sections 5.6-5.8)
    "country_indicator": False,
    "ref__country": False,
    "infant_outcome": False,
    "signal_record": False,
    "signal_sample": False,
}
STAGING_PREFIX = "silver_package"
FORMAT_VERSION = 1
IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$")


def log(message: str) -> None:
    print(f"[silver_package] {message}", flush=True)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(s3lib.CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _clear_prefix(s3: BaseClient, bucket: str, prefix: str) -> None:
    for key in s3lib.list_keys(s3, bucket, prefix):
        s3lib.delete_object(s3, bucket, key)


def _configure(spark: SparkSession) -> None:
    spark.conf.set("spark.sql.parquet.compression.codec", "zstd")
    spark.conf.set("spark.sql.parquet.outputTimestampType", "TIMESTAMP_MICROS")


# --------------------------------------------------------------------------- export
def export_package(out_dir: Path, namespace: str) -> Path:
    settings = Settings.from_env()
    spark = get_spark(settings)
    _configure(spark)
    s3 = s3lib.client(settings)
    bucket = settings.buckets.staging
    run = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    prefix = f"{STAGING_PREFIX}/export-{run}"
    manifest: dict[str, Any] = {
        "format_version": FORMAT_VERSION,
        "created_utc": run,
        "source_namespace": namespace,
        "tables": {},
    }

    for table, partitioned in TABLES.items():
        fq = f"{settings.catalog}.{namespace}.{table}"
        df = spark.table(fq)
        info: dict[str, Any] = {
            "partitioned_by_data_year": partitioned,
            "schema": df.schema.json(),
            "rows": {},
        }
        if partitioned:
            years = [r[0] for r in df.select("data_year").distinct().orderBy("data_year").collect()]
            for year in years:
                part = df.where(df.data_year == year)
                info["rows"][str(year)] = part.count()
                part.coalesce(1).write.mode("overwrite").parquet(
                    f"s3a://{bucket}/{prefix}/{table}/y{year}"
                )
        else:
            info["rows"]["all"] = df.count()
            df.coalesce(1).write.mode("overwrite").parquet(f"s3a://{bucket}/{prefix}/{table}/all")
        log(f"exported {fq}: {info['rows']}")
        manifest["tables"][table] = info

    keys = [k for k in s3lib.list_keys(s3, bucket, prefix) if k.endswith(".parquet")]
    name = f"datafabric-silver-{run}.tar"
    tar_path = out_dir / name
    out_dir.mkdir(parents=True, exist_ok=True)
    with tarfile.open(tar_path, "w") as tar:
        for key in keys:
            member = key.removeprefix(f"{prefix}/")  # <table>/y<year>|all/part-*.parquet
            body = s3.get_object(Bucket=bucket, Key=key)
            size = body["ContentLength"]
            tarinfo = tarfile.TarInfo(member)
            tarinfo.size = size
            tar.addfile(tarinfo, body["Body"])
            manifest["tables"][member.split("/", 1)[0]].setdefault("files", []).append(member)
        payload = json.dumps(manifest, indent=2).encode()
        tarinfo = tarfile.TarInfo("manifest.json")
        tarinfo.size = len(payload)
        tar.addfile(tarinfo, io.BytesIO(payload))
    _clear_prefix(s3, bucket, prefix)

    digest = _sha256(tar_path)
    (out_dir / f"{name}.sha256").write_text(f"{digest}  {name}\n")
    log(f"done: {tar_path} ({tar_path.stat().st_size / 1e9:.2f} GB), sha256 {digest}")
    return tar_path


# --------------------------------------------------------------------------- import
def _validate(manifest: dict[str, Any]) -> None:
    """The manifest comes from a downloaded file: only known tables and plain column names
    may reach the SQL statements below."""
    unknown = set(manifest["tables"]) - set(TABLES)
    if unknown:
        sys.exit(f"unexpected tables in package: {sorted(unknown)}")
    for table, info in manifest["tables"].items():
        for field in json.loads(info["schema"])["fields"]:
            if not IDENTIFIER.match(field["name"]):
                sys.exit(f"unexpected column name in {table}: {field['name']!r}")


def import_package(tar_path: Path, namespace: str, replace: bool) -> None:
    from pyspark.sql.functions import col

    settings = Settings.from_env()
    sha_file = tar_path.with_name(tar_path.name + ".sha256")
    if not sha_file.exists():
        sys.exit(f"missing {sha_file.name} next to the archive")
    log("verifying checksum ...")
    expected = sha_file.read_text().split()[0]
    if _sha256(tar_path) != expected:
        sys.exit("checksum mismatch: download the archive again")

    with tarfile.open(tar_path, "r") as tar:
        manifest = json.load(tar.extractfile("manifest.json"))  # type: ignore[arg-type]
        if manifest.get("format_version") != FORMAT_VERSION:
            sys.exit(f"unsupported package format {manifest.get('format_version')}")
        _validate(manifest)

        spark = get_spark(settings)
        _configure(spark)
        existing = [
            t
            for t in manifest["tables"]
            if spark.catalog.tableExists(f"{settings.catalog}.{namespace}.{t}")
        ]
        if existing and not replace:
            sys.exit(
                f"tables already exist in {namespace}: {', '.join(existing)}. Nothing was changed. "
                "Re-run with --replace to overwrite them with the package."
            )

        s3 = s3lib.client(settings)
        bucket = settings.buckets.staging
        prefix = f"{STAGING_PREFIX}/import-{manifest['created_utc']}"
        _clear_prefix(s3, bucket, prefix)
        log(f"uploading Parquet files to s3://{bucket}/{prefix}/ ...")
        for member in tar.getmembers():
            if member.name.endswith(".parquet"):
                s3.upload_fileobj(tar.extractfile(member), bucket, f"{prefix}/{member.name}")

    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {settings.catalog}.{namespace}")
    try:
        for table, info in manifest["tables"].items():
            fq = f"{settings.catalog}.{namespace}.{table}"
            columns = [f["name"] for f in json.loads(info["schema"])["fields"]]
            if replace:
                spark.sql(f"DROP TABLE IF EXISTS {fq} PURGE")
            # One write per NCHS year (CLAUDE.md: NCHS one year at a time): each write holds a
            # single partition, so Spark needs no shuffle. Loading all years in one CTAS got the
            # Spark process killed in its 3 GB container (2026-12-07).
            for i, part in enumerate(sorted(info["rows"])):
                subdir = f"y{part}" if info["partitioned_by_data_year"] else "all"
                df = spark.read.parquet(f"s3a://{bucket}/{prefix}/{table}/{subdir}").select(
                    *columns
                )
                if i == 0:
                    writer = (
                        df.writeTo(fq)
                        .using("iceberg")
                        .tableProperty("format-version", "2")
                        .tableProperty("write.parquet.compression-codec", "zstd")
                        .tableProperty("write.distribution-mode", "none")
                    )
                    if info["partitioned_by_data_year"]:
                        writer = writer.partitionedBy(col("data_year"))
                    writer.create()
                else:
                    df.writeTo(fq).append()
                log(f"  {table} {part}: written")
            if info["partitioned_by_data_year"]:
                got = {
                    str(r["data_year"]): r["n"]
                    for r in spark.sql(
                        f"SELECT data_year, count(*) AS n FROM {fq} GROUP BY data_year"  # noqa: S608
                    ).collect()
                }
            else:
                got = {"all": spark.table(fq).count()}
            if got != info["rows"]:
                sys.exit(f"row count mismatch for {fq}: package {info['rows']}, loaded {got}")
            log(f"loaded {fq}: {got}")
    finally:
        _clear_prefix(s3, bucket, prefix)
    log(f"done. Silver tables in {settings.catalog}.{namespace} are ready (Trino 127.0.0.1:8080).")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    exp = sub.add_parser("export", help="write <dir>/datafabric-silver-<utc>.tar + .sha256")
    exp.add_argument("out_dir", type=Path)
    exp.add_argument("--namespace", default="silver")
    imp = sub.add_parser("import", help="load a package into the Silver namespace")
    imp.add_argument("tar_path", type=Path)
    imp.add_argument("--namespace", default="silver")
    imp.add_argument("--replace", action="store_true", help="overwrite existing tables")
    args = parser.parse_args(argv)
    if args.command == "export":
        export_package(args.out_dir, args.namespace)
    else:
        import_package(args.tar_path, args.namespace, args.replace)


if __name__ == "__main__":
    main()
