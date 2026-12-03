"""M2 smoke test: Spark Connect + Iceberg (Polaris/SeaweedFS) and Trino on the same tables."""

import os
import uuid

import pytest
import trino
from conftest import make_s3

pytestmark = pytest.mark.integration

SPARK_REMOTE = os.environ.get("SPARK_REMOTE", "sc://spark:15002")
TRINO_HOST = os.environ.get("TRINO_HOST", "trino")
NS = "bronze"


def _cleanup_files(table: str) -> None:
    """Polaris keeps DROP ... PURGE disabled; remove smoke-table files directly."""
    assert table.startswith("_smoke_")
    s3 = make_s3("spark")
    prefix = f"{NS}/{table}"
    keys = [
        {"Key": o["Key"]}
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket="warehouse", Prefix=prefix)
        for o in page.get("Contents", [])
    ]
    for i in range(0, len(keys), 1000):
        s3.delete_objects(Bucket="warehouse", Delete={"Objects": keys[i : i + 1000]})


@pytest.fixture(scope="module")
def spark():
    from pyspark.sql import SparkSession

    session = SparkSession.builder.remote(SPARK_REMOTE).getOrCreate()
    yield session
    session.stop()


@pytest.fixture(scope="module")
def trino_cur():
    conn = trino.dbapi.connect(host=TRINO_HOST, port=8080, user="smoke", catalog="lakehouse")
    return conn.cursor()


@pytest.fixture()
def table(spark):
    name = f"_smoke_{uuid.uuid4().hex[:8]}"
    yield name
    spark.sql(f"DROP TABLE IF EXISTS {NS}.{name}")
    _cleanup_files(name)


def test_spark_version(spark):
    assert spark.version.startswith("4.1.")


def test_iceberg_write_read(spark, table):
    spark.sql(f"CREATE TABLE {NS}.{table} (id STRING, v INT) USING iceberg")
    spark.sql(f"INSERT INTO {NS}.{table} VALUES ('a', 1), ('b', 2)")
    df = spark.createDataFrame([("c", 3)], "id STRING, v INT")
    df.writeTo(f"{NS}.{table}").append()
    assert spark.table(f"{NS}.{table}").count() == 3
    props = {r["key"]: r["value"] for r in spark.sql(f"SHOW TBLPROPERTIES {NS}.{table}").collect()}
    assert props.get("format-version") == "2"


def test_branch_and_procedures(spark, table):
    t = f"{NS}.{table}"
    spark.sql(f"CREATE TABLE {t} (id STRING) USING iceberg")
    spark.sql(f"INSERT INTO {t} VALUES ('main')")
    # Write-Audit-Publish building blocks (WAP itself is post-MVP).
    spark.sql(f"ALTER TABLE {t} CREATE BRANCH audit")
    spark.sql(f"INSERT INTO {t}.branch_audit VALUES ('staged')")
    assert spark.table(t).count() == 1
    spark.sql(f"CALL lakehouse.system.fast_forward('{t}', 'main', 'audit')")
    assert spark.table(t).count() == 2
    # Maintenance procedures through Spark Connect.
    spark.sql(f"CALL lakehouse.system.rewrite_data_files(table => '{t}')").collect()
    spark.sql(f"CALL lakehouse.system.rewrite_manifests('{t}')").collect()
    spark.sql(f"CALL lakehouse.system.expire_snapshots(table => '{t}', retain_last => 1)").collect()
    assert spark.table(t).count() == 2


def test_map_in_pandas(spark):
    def double(batches):
        for pdf in batches:
            pdf["y"] = pdf["id"] * 2
            yield pdf

    out = spark.range(100).mapInPandas(double, "id LONG, y LONG").agg({"y": "sum"}).first()
    assert out[0] == 2 * sum(range(100))


def test_s3a_text_roundtrip(spark):
    path = f"s3a://staging/_smoke/{uuid.uuid4().hex}"
    spark.createDataFrame([("line1",), ("line2",)], "value STRING").write.text(path)
    assert spark.read.text(path).count() == 2
    s3 = make_s3("spark")
    keys = [
        {"Key": o["Key"]}
        for o in s3.list_objects_v2(Bucket="staging", Prefix=path.split("staging/")[1]).get(
            "Contents", []
        )
    ]
    s3.delete_objects(Bucket="staging", Delete={"Objects": keys})


def test_trino_reads_spark_table(spark, trino_cur, table):
    spark.sql(f"CREATE TABLE {NS}.{table} (id STRING, v INT) USING iceberg")
    spark.sql(f"INSERT INTO {NS}.{table} VALUES ('a', 1), ('b', 2)")
    trino_cur.execute(f"SELECT count(*), sum(v) FROM {NS}.{table}")
    assert trino_cur.fetchall() == [[2, 3]]


def test_spark_reads_trino_table(spark, trino_cur, table):
    trino_cur.execute(f"CREATE TABLE {NS}.{table} (id VARCHAR, v INTEGER)")
    trino_cur.fetchall()
    trino_cur.execute(f"INSERT INTO {NS}.{table} VALUES ('x', 10), ('y', 20)")
    trino_cur.fetchall()
    spark.sql(f"REFRESH TABLE {NS}.{table}")
    assert spark.sql(f"SELECT sum(v) FROM {NS}.{table}").first()[0] == 30
