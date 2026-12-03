"""Unit tests for the TPEHG signal replayer message format (no Kafka, no S3)."""

from __future__ import annotations

import json

import numpy as np

from streaming import signal_replayer as sr
from streaming import tpehg_signal_bronze as job


def _record(n: int = 45) -> sr.Record:
    samples = np.arange(n * 2, dtype=np.int16).reshape(n, 2) - 10
    return sr.Record("tpehg9999", 20, ["1", "1_DOCFILT-4-0.08-4"], samples)


def test_one_message_per_second_with_raw_adc_ints() -> None:
    msgs = sr.messages(_record(), session="s-1", speed=10.0)
    assert [second for second, _ in msgs] == [0, 1, 2]
    first, last = msgs[0][1], msgs[-1][1]
    assert first["n_samples"] == 20 and last["n_samples"] == 5  # partial last second
    assert last["start_sample"] == 40
    assert first["signals"]["1"][:3] == [-10, -8, -6]  # column 0, raw integers, sign kept
    assert all(m["session"] == "s-1" and m["record"] == "tpehg9999" for _, m in msgs)
    total = sum(len(m["signals"]["1"]) for _, m in msgs)
    assert total == 45  # every sample of the record is sent exactly once
    json.dumps(first)  # serialisable (no numpy types)
    assert first["source"]["dat_file"].endswith("/tpehgdb/tpehg9999.dat")


def test_stream_table_columns() -> None:
    names = [c[0] for c in job.COLUMNS]
    assert names[:2] == ["kafka_key", "kafka_value"]
    assert {"kafka_partition", "kafka_offset", "kafka_timestamp"} <= set(names)
    assert job.TABLE == "stream__tpehg_signal"
