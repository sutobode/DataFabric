"""Central configuration, read from environment variables only (no hardcoded endpoints/keys)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"missing required environment variable {name}")
    return value


@dataclass(frozen=True)
class Buckets:
    raw: str = "raw-files"
    staging: str = "staging"
    warehouse: str = "warehouse"
    checkpoints: str = "spark-checkpoints"


@dataclass(frozen=True)
class Settings:
    s3_endpoint: str
    s3_region: str
    s3_access_key: str
    s3_secret_key: str
    spark_remote: str
    trino_host: str
    trino_port: int
    trino_user: str
    catalog: str
    bronze_namespace: str = "bronze"
    http_user_agent: str = "datafabric-lakehouse/0.1 (educational; open-source)"
    buckets: Buckets = field(default_factory=Buckets)

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            s3_endpoint=_env("S3_ENDPOINT", "http://seaweedfs:8333"),
            s3_region=_env("S3_REGION", "us-east-1"),
            s3_access_key=_env("S3_ACCESS_KEY"),
            s3_secret_key=_env("S3_SECRET_KEY"),
            spark_remote=_env("SPARK_REMOTE", "sc://spark:15002"),
            trino_host=_env("TRINO_HOST", "trino"),
            trino_port=int(_env("TRINO_PORT", "8080")),
            trino_user=_env("TRINO_USER", "ingestion"),
            catalog=_env("LAKEHOUSE_CATALOG", "lakehouse"),
        )

    def table(self, name: str) -> str:
        """Fully qualified Bronze table name, e.g. lakehouse.bronze.unicef__x."""
        return f"{self.catalog}.{self.bronze_namespace}.{name}"
