"""Shared helpers for fixed-width text files shipped inside zip archives (NCHS).

- ``Field`` / ``uncovered``: layout positions; positions not covered by a field must be blank.
- ``zip_members``: member names via ``7z l -slt`` (7z also handles Deflate64).
- ``stream_member``: ``7z e -so`` piped straight into the staging bucket, hashing and counting
  lines on the way (no multi-GB temporary file, bounded RAM).
- ``blank_check_aggs`` / ``nonblank_ranges``: Spark aggregations for the blank-filler check.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import IO, TYPE_CHECKING, Any

if TYPE_CHECKING:
    from botocore.client import BaseClient
    from pyspark.sql import Column

SEVEN_ZIP = shutil.which("7z") or "7z"


@dataclass(frozen=True)
class Field:
    name: str
    start: int  # 1-based
    length: int
    description: str

    @property
    def end(self) -> int:
        return self.start + self.length - 1


def uncovered(fields: tuple[Field, ...] | list[Field], record_length: int) -> list[tuple[int, int]]:
    """(start, length) ranges not covered by any field."""
    ranges: list[tuple[int, int]] = []
    pos = 1
    for f in sorted(fields, key=lambda f: f.start):
        if f.start > pos:
            ranges.append((pos, f.start - pos))
        pos = max(pos, f.end + 1)
    if pos <= record_length:
        ranges.append((pos, record_length - pos + 1))
    return ranges


def zip_members(zip_path: Path) -> list[str]:
    # Fixed binary; the only argument is a path we created ourselves.
    out = subprocess.run(  # noqa: S603
        [SEVEN_ZIP, "l", "-slt", str(zip_path)], check=True, capture_output=True, text=True
    ).stdout
    blocks = out.split("\n\n")
    return [
        line.split("=", 1)[1].strip()
        for block in blocks
        if "Folder = -" in block
        for line in block.splitlines()
        if line.startswith("Path = ")
    ]


class CountingReader:
    """File-like wrapper that hashes and counts lines of a stream while boto3 uploads it."""

    def __init__(self, raw: IO[bytes]) -> None:
        self._raw = raw
        self.sha256 = hashlib.sha256()
        self.lines = 0
        self.size = 0

    def read(self, size: int = -1) -> bytes:
        chunk = self._raw.read(size)
        self.sha256.update(chunk)
        self.lines += chunk.count(b"\n")
        self.size += len(chunk)
        return chunk


def stream_member(s3: BaseClient, zip_path: Path, member: str, bucket: str, key: str) -> dict:
    """Extract one zip member into s3://bucket/key; returns sha256 / size / line count."""
    from boto3.s3.transfer import TransferConfig

    # Fixed binary; the member name comes from our own manifest (7z listing).
    proc = subprocess.Popen(  # noqa: S603
        [SEVEN_ZIP, "e", "-so", str(zip_path), member],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdout is not None
    reader = CountingReader(proc.stdout)
    # A pipe is not seekable: boto3 buffers up to max_in_memory_upload_chunks parts in RAM
    # (default 10 x chunk). Keep it ~3 x 32 MB so the 2 GB airflow container is not at risk.
    config = TransferConfig(multipart_chunksize=32 * 1024 * 1024, max_concurrency=2)
    config.max_in_memory_upload_chunks = 3  # s3transfer option, not a constructor argument
    s3.upload_fileobj(reader, bucket, key, Config=config)
    stderr = proc.stderr.read().decode(errors="replace") if proc.stderr else ""
    if proc.wait() != 0:
        raise RuntimeError(f"7z failed ({proc.returncode}): {stderr[-1000:]}")
    return {"sha256": reader.sha256.hexdigest(), "size": reader.size, "lines": reader.lines}


def blank_check_aggs(value: Column, ranges: list[tuple[int, int]]) -> list[Column]:
    from pyspark.sql import functions as sf

    return [
        sf.sum((sf.trim(sf.substring(value, start, length)) != "").cast("long")).alias(
            f"u_{start}_{length}"
        )
        for start, length in ranges
    ]


def nonblank_ranges(row: dict[str, Any], ranges: list[tuple[int, int]]) -> dict[str, int]:
    return {f"{s}-{s + n - 1}": int(row[f"u_{s}_{n}"] or 0) for s, n in ranges if row[f"u_{s}_{n}"]}
