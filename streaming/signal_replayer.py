"""signal-replayer: replays PhysioNet TPEHG EHG records to Kafka like bedside monitors (M5).

Each configured record is one "monitor" (thread). Every message carries one second of all 12
signals of that record (20 samples per signal at 20 Hz) as **raw ADC integers** exactly as in
the WFDB ``.dat`` file - conversion to mV (``(adc - adc_zero) / 13107``) is a Silver concern.

    key   = record name (all messages of a record land in the same partition, in order)
    value = JSON {"schema": 1, "record", "session", "second", "start_sample", "fs",
                  "n_samples", "signals": {"<signal name>": [int, ...]}, "sent_at", "speed",
                  "source": {"dataset", "version", "dat_file"}}

``session`` is a UUID per replay: restarting the container replays the records again under a
new session; Silver de-duplicates on (record, session) or keeps only the latest session.

Configuration (env): KAFKA_BOOTSTRAP, TPEHG_TOPIC, REPLAY_RECORDS (comma list),
REPLAY_SPEED (1 = real time), REPLAY_LOOP (false = replay once, then stay idle),
S3_* (read-only key on raw-files). The WFDB files are read from
s3://raw-files/physionet/tpehgdb_files/1.0.1/tpehgdb/ (written by the TPEHG Bronze DAG).
"""

from __future__ import annotations

import json
import logging
import os
import signal
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import numpy as np
    from botocore.client import BaseClient
    from confluent_kafka import Producer

log = logging.getLogger("signal-replayer")

WFDB_PREFIX = "physionet/tpehgdb_files/1.0.1/tpehgdb"
SOURCE = {"dataset": "physionet_tpehg", "version": "1.0.1"}
HEALTH_FILE = Path("/tmp/replayer.alive")  # noqa: S108 - container-local liveness marker
STOP = threading.Event()


@dataclass(frozen=True)
class Record:
    name: str
    fs: int
    sig_names: list[str]
    samples: np.ndarray  # shape (n_samples, n_signals), raw ADC integers


def load_record(s3: BaseClient, bucket: str, name: str, workdir: Path) -> Record:
    import wfdb

    for ext in (".hea", ".dat"):
        s3.download_file(bucket, f"{WFDB_PREFIX}/{name}{ext}", str(workdir / f"{name}{ext}"))
    # TPEHG has one sample per frame, so "uniform" returns every stored sample unchanged.
    rec = wfdb.read_record(workdir / name, kind="digital", layout="uniform")
    return Record(name, int(rec.fs), list(rec.sig_name), rec.d_signal)


def wait_for_files(s3: BaseClient, bucket: str, names: list[str], poll: float = 60.0) -> None:
    """Block until every record's WFDB files exist (written by the physionet_tpehg_bronze DAG)."""
    from botocore.exceptions import ClientError

    keys = [f"{WFDB_PREFIX}/{n}{ext}" for n in names for ext in (".hea", ".dat")]
    while not STOP.is_set():
        missing = []
        for key in keys:
            try:
                s3.head_object(Bucket=bucket, Key=key)
            except ClientError:
                missing.append(key)
        if not missing:
            return
        log.info(
            "waiting for %d TPEHG files (physionet_tpehg_bronze DAG), e.g. %s",
            len(missing),
            missing[0],
        )
        STOP.wait(poll)
    raise SystemExit(0)


def messages(rec: Record, session: str, speed: float) -> list[tuple[int, dict]]:
    """(second, payload) for every full or partial second of the record."""
    out = []
    n = rec.samples.shape[0]
    for second, start in enumerate(range(0, n, rec.fs)):
        window = rec.samples[start : start + rec.fs]
        out.append(
            (
                second,
                {
                    "schema": 1,
                    "record": rec.name,
                    "session": session,
                    "second": second,
                    "start_sample": start,
                    "fs": rec.fs,
                    "n_samples": int(window.shape[0]),
                    "signals": {
                        sig: window[:, i].astype(int).tolist()
                        for i, sig in enumerate(rec.sig_names)
                    },
                    "speed": speed,
                    "source": {
                        **SOURCE,
                        "dat_file": f"s3://raw-files/{WFDB_PREFIX}/{rec.name}.dat",
                    },
                },
            )
        )
    return out


def replay(producer: Producer, topic: str, rec: Record, speed: float) -> int:
    session = str(uuid.uuid4())
    interval = 1.0 / speed
    sent = 0
    next_at = time.monotonic()
    for _second, payload in messages(rec, session, speed):
        if STOP.is_set():
            break
        payload["sent_at"] = datetime.now(UTC).isoformat(timespec="milliseconds")
        producer.produce(topic, key=rec.name, value=json.dumps(payload, separators=(",", ":")))
        producer.poll(0)
        sent += 1
        next_at += interval
        STOP.wait(max(0.0, next_at - time.monotonic()))
    producer.flush(30)
    log.info("record %s session %s: %d messages", rec.name, session, sent)
    return sent


def main() -> None:
    import boto3
    from confluent_kafka import Producer

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    signal.signal(signal.SIGTERM, lambda *_: STOP.set())
    topic = os.environ.get("TPEHG_TOPIC", "physionet.tpehg.signal")
    names = [r.strip() for r in os.environ.get("REPLAY_RECORDS", "").split(",") if r.strip()]
    speed = float(os.environ.get("REPLAY_SPEED", "1"))
    loop = os.environ.get("REPLAY_LOOP", "false").lower() == "true"
    if not names or speed <= 0:
        raise SystemExit("REPLAY_RECORDS must list records and REPLAY_SPEED must be > 0")
    s3 = boto3.client(
        "s3",
        endpoint_url=os.environ["S3_ENDPOINT"],
        region_name=os.environ.get("S3_REGION", "us-east-1"),
        aws_access_key_id=os.environ["S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["S3_SECRET_KEY"],
    )
    producer = Producer(
        {
            "bootstrap.servers": os.environ.get("KAFKA_BOOTSTRAP", "kafka:9092"),
            "enable.idempotence": True,  # no duplicates on producer retries
            "acks": "all",
            "linger.ms": 50,
            "client.id": "signal-replayer",
        }
    )
    HEALTH_FILE.touch()  # alive; on a fresh machine it first waits for the TPEHG files
    wait_for_files(s3, "raw-files", names)
    with tempfile.TemporaryDirectory(prefix="tpehg-") as tmp:
        records = [load_record(s3, "raw-files", n, Path(tmp)) for n in names]
    log.info("replaying %s at x%s to %s (loop=%s)", names, speed, topic, loop)
    while not STOP.is_set():
        threads = [
            threading.Thread(target=replay, args=(producer, topic, rec, speed), name=rec.name)
            for rec in records
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        if not loop:
            break
    log.info("replay finished; idle until stopped")
    STOP.wait()


if __name__ == "__main__":
    main()
