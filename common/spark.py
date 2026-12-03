"""Spark Connect session factory (all jobs go through Spark Connect, ADR 0007)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from common.config import Settings

if TYPE_CHECKING:
    from pyspark.sql import SparkSession


def get_spark(settings: Settings | None = None) -> SparkSession:
    from pyspark.sql import SparkSession

    settings = settings or Settings.from_env()
    return SparkSession.builder.remote(settings.spark_remote).getOrCreate()
