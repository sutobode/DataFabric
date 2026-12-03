"""Kafka topic physionet.tpehg.signal -> bronze.stream__tpehg_signal (Structured Streaming).

Runs through Spark Connect with ``trigger(availableNow=True)`` (ADR 0007): each Airflow run
consumes every offset not yet committed in the checkpoint, writes it, and stops - no query is
kept running between runs. Exactly-once: offsets and Iceberg commits are tracked by the
checkpoint in s3a://spark-checkpoints/<table>/ (never delete it without resetting the table).

Bronze keeps the Kafka record as delivered: key and JSON value as strings (not parsed) plus
topic / partition / offset / timestamp; ``event_date`` (partition) = date of the Kafka
timestamp. After the run, DQ checks look at the rows of this run's ``_batch_id``.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from common.config import Settings
from common.iceberg import TABLE_PROPERTIES, TECHNICAL_COLUMNS, _q
from common.ingestion_log import (
    IngestionRecord,
    utcnow,
    write_dq_results,
    write_ingestion_log,
)
from common.spark import get_spark
from quality.bronze_dq import python_check, raise_on_errors

if TYPE_CHECKING:
    from pyspark.sql import Column, SparkSession

TABLE = "stream__tpehg_signal"
SOURCE = "physionet"
SOURCE_VERSION = "1.0.1"  # TPEHG release being replayed
MAX_OFFSETS_PER_TRIGGER = 20_000  # bounds the micro-batch size (RAM budget, ADR 0007)

COLUMNS: list[tuple[str, str, str]] = [
    ("kafka_key", "STRING", "Kafka message key = TPEHG record name"),
    ("kafka_value", "STRING", "Kafka message value: JSON payload as sent by signal-replayer"),
    ("kafka_topic", "STRING", "Kafka topic"),
    ("kafka_partition", "INT", "Kafka partition"),
    ("kafka_offset", "BIGINT", "Kafka offset (unique per topic + partition)"),
    ("kafka_timestamp", "TIMESTAMP", "Kafka record timestamp (producer create time)"),
]
EXTRA = [("event_date", "DATE", "Date of kafka_timestamp (partition)")]


def topic() -> str:
    return os.environ.get("TPEHG_TOPIC", "physionet.tpehg.signal")


def bootstrap() -> str:
    return os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")


def ensure_table(spark: SparkSession, fq: str) -> None:
    if spark.catalog.tableExists(fq):
        return
    cols = [f"`{n}` {t} COMMENT '{_q(d)}'" for n, t, d in [*COLUMNS, *TECHNICAL_COLUMNS, *EXTRA]]
    props = ", ".join(f"'{k}'='{v}'" for k, v in TABLE_PROPERTIES.items())
    comment = (
        "PhysioNet TPEHG EHG signals replayed through Kafka (signal-replayer). One row = one "
        "Kafka message = 1 second of all 12 signals (raw ADC integers in the JSON). "
        "Docs: docs/sources/stream_tpehg_signal.md"
    )
    spark.sql(
        f"CREATE TABLE {fq} ({', '.join(cols)}) USING iceberg PARTITIONED BY (event_date) "
        f"COMMENT '{_q(comment)}' TBLPROPERTIES ({props})"
    )


def _samples_ok() -> Column:
    from pyspark.sql import functions as sf

    n = sf.get_json_object("kafka_value", "$.n_samples").cast("int")
    fs = sf.get_json_object("kafka_value", "$.fs").cast("int")
    return sf.coalesce((n >= 1) & (n <= fs), sf.lit(False))


def run(run_id: str = "") -> dict:
    from pyspark.sql import functions as sf

    settings = Settings.from_env()
    spark = get_spark(settings)
    fq = settings.table(TABLE)
    ensure_table(spark, fq)
    batch_id = f"{SOURCE}-stream-{uuid.uuid4().hex[:8]}"
    started_at = utcnow()
    checkpoint = f"s3a://{settings.buckets.checkpoints}/{TABLE}/"

    stream = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", bootstrap())
        .option("subscribe", topic())
        .option("startingOffsets", "earliest")
        .option("maxOffsetsPerTrigger", MAX_OFFSETS_PER_TRIGGER)
        .load()
    )
    rows = stream.select(
        sf.col("key").cast("string").alias("kafka_key"),
        sf.col("value").cast("string").alias("kafka_value"),
        sf.col("topic").alias("kafka_topic"),
        sf.col("partition").alias("kafka_partition"),
        sf.col("offset").alias("kafka_offset"),
        sf.col("timestamp").alias("kafka_timestamp"),
        sf.lit(SOURCE).alias("_source"),
        sf.lit(f"kafka://{bootstrap()}/{topic()}").alias("_source_file"),
        sf.lit(SOURCE_VERSION).alias("_source_version"),
        sf.current_timestamp().alias("_ingested_at"),
        sf.lit(batch_id).alias("_batch_id"),
        sf.to_date("timestamp").alias("event_date"),
    )
    query = (
        rows.writeStream.format("iceberg")
        .outputMode("append")
        .option("checkpointLocation", checkpoint)
        .trigger(availableNow=True)
        .toTable(fq)
    )
    query.awaitTermination()
    if query.exception() is not None:
        raise RuntimeError(f"streaming query failed: {query.exception()}")

    batch = spark.table(fq).where(sf.col("_batch_id") == batch_id)
    stats = batch.agg(
        sf.count(sf.lit(1)).alias("rows"),
        sf.sum(sf.get_json_object("kafka_value", "$.record").isNull().cast("long")).alias(
            "bad_json"
        ),
        sf.sum(
            (sf.get_json_object("kafka_value", "$.record") != sf.col("kafka_key")).cast("long")
        ).alias("key_mismatch"),
        sf.sum((~_samples_ok()).cast("long")).alias("bad_samples"),
    ).collect()[0]
    rows_loaded = int(stats["rows"])
    common = {"batch_id": batch_id, "table": TABLE, "source_version": SOURCE_VERSION}
    checks = [
        python_check(**common, name="payload_is_json_with_record", severity="error",
                     success=int(stats["bad_json"] or 0) == 0,
                     observed=f"{int(stats['bad_json'] or 0)} rows without $.record",
                     expected="every value is a signal-replayer JSON"),
        python_check(**common, name="key_equals_payload_record", severity="error",
                     success=int(stats["key_mismatch"] or 0) == 0,
                     observed=f"{int(stats['key_mismatch'] or 0)} mismatches",
                     expected="kafka_key = $.record"),
        python_check(**common, name="samples_per_message", severity="warning",
                     success=int(stats["bad_samples"] or 0) == 0,
                     observed=f"{int(stats['bad_samples'] or 0)} messages outside 1..fs samples",
                     expected="1 <= n_samples <= fs (20)"),
    ]  # fmt: skip
    write_dq_results(spark, settings, checks)
    write_ingestion_log(
        spark,
        settings,
        IngestionRecord(
            batch_id=batch_id,
            source=SOURCE,
            table_name=TABLE,
            source_version=SOURCE_VERSION,
            source_file=f"kafka://{bootstrap()}/{topic()}",
            sha256="",
            file_size=0,
            rows_in_source=rows_loaded,
            rows_loaded=rows_loaded,
            status="loaded",
            message=f"availableNow; checkpoint={checkpoint}",
            run_id=run_id,
            started_at=started_at,
            finished_at=datetime.now(started_at.tzinfo),
        ),
    )
    raise_on_errors(checks)
    return {"batch_id": batch_id, "rows_loaded": rows_loaded}
