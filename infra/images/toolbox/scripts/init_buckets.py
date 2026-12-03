"""Create lakehouse buckets on SeaweedFS (idempotent)."""

import os
import sys
import time

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, EndpointConnectionError

BUCKETS = ["raw-files", "staging", "warehouse", "spark-checkpoints"]


def s3_client():  # noqa: ANN201
    return boto3.client(
        "s3",
        endpoint_url=os.environ["S3_ENDPOINT"],
        aws_access_key_id=os.environ["S3_ADMIN_ACCESS_KEY"],
        aws_secret_access_key=os.environ["S3_ADMIN_SECRET_KEY"],
        region_name=os.environ.get("S3_REGION", "us-east-1"),
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 5}),
    )


def main() -> int:
    s3 = s3_client()
    for attempt in range(30):
        try:
            existing = {b["Name"] for b in s3.list_buckets().get("Buckets", [])}
            break
        except (EndpointConnectionError, ClientError) as exc:
            print(f"waiting for S3 ({attempt}): {exc}")
            time.sleep(2)
    else:
        return 1
    for bucket in BUCKETS:
        if bucket in existing:
            print(f"bucket {bucket}: exists")
        else:
            s3.create_bucket(Bucket=bucket)
            print(f"bucket {bucket}: created")
    return 0


if __name__ == "__main__":
    sys.exit(main())
