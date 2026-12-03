"""M5: Kafka topic, read-only replayer key, and replayed signals landed exactly once in Bronze."""

from __future__ import annotations

import math
import os

import pytest
import trino
from botocore.exceptions import ClientError

TOPIC = os.environ.get("TPEHG_TOPIC", "physionet.tpehg.signal")
RECORDS = [r for r in os.environ.get("REPLAY_RECORDS", "").split(",") if r]


@pytest.fixture(scope="module")
def q():
    conn = trino.dbapi.connect(
        host=os.environ.get("TRINO_HOST", "trino"),
        port=8080,
        user="e2e",
        catalog=os.environ.get("POLARIS_CATALOG", "lakehouse"),
    )

    def run(sql: str) -> list[tuple]:
        cur = conn.cursor()
        cur.execute(sql)
        return cur.fetchall()

    return run


def test_topic_exists() -> None:
    from confluent_kafka.admin import AdminClient

    admin = AdminClient({"bootstrap.servers": os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092")})
    topics = admin.list_topics(timeout=10).topics
    assert TOPIC in topics
    assert len(topics[TOPIC].partitions) == 3


def test_replayer_key_is_read_only(s3) -> None:
    client = s3("replayer")
    client.head_object(Bucket="raw-files", Key="physionet/tpehgdb_files/1.0.1/tpehgdb/tpehg546.hea")
    with pytest.raises(ClientError):
        client.put_object(Bucket="raw-files", Key="physionet/e2e-should-fail", Body=b"x")


def test_every_replayed_second_is_in_bronze_exactly_once(q) -> None:
    assert RECORDS, "REPLAY_RECORDS not set"
    names = ", ".join(f"'{r}'" for r in RECORDS)
    expected = {
        name: math.ceil(int(n) / 20)
        for name, n in q(
            "SELECT record_name, n_samples FROM bronze.physionet__tpehg_records "
            f"WHERE record_name IN ({names})"
        )
    }
    rows = q(
        "SELECT kafka_key, json_extract_scalar(kafka_value, '$.session') AS session, "
        "count(*), count(DISTINCT json_extract_scalar(kafka_value, '$.second')) "
        f"FROM bronze.stream__tpehg_signal WHERE kafka_key IN ({names}) GROUP BY 1, 2"
    )
    complete = {(key, session) for key, session, n, distinct in rows if n == distinct}
    assert len(complete) == len(rows), "duplicate seconds inside a replay session"
    finished = {key for key, session, n, _ in rows if n == expected[key]}
    assert finished == set(RECORDS), (rows, expected)
    dupes = q(
        "SELECT count(*) FROM (SELECT kafka_partition, kafka_offset FROM "
        "bronze.stream__tpehg_signal GROUP BY 1, 2 HAVING count(*) > 1)"
    )[0][0]
    assert dupes == 0
