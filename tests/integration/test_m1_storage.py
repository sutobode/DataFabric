"""M1.2 smoke test: SeaweedFS S3 API features needed by Iceberg / Trino / ingestion."""

import hashlib
import os
import uuid

import pytest
from botocore.exceptions import ClientError

pytestmark = pytest.mark.integration

BUCKETS = ["raw-files", "staging", "warehouse", "spark-checkpoints"]
ALLOWED = {
    "polaris": ["warehouse"],
    "spark": ["warehouse", "raw-files", "staging", "spark-checkpoints"],
    "trino": ["warehouse"],
    "ingestion": ["raw-files", "staging"],
}


def _key() -> str:
    return f"_smoke/{uuid.uuid4().hex}"


def test_buckets_exist(s3):
    names = {b["Name"] for b in s3("admin").list_buckets()["Buckets"]}
    assert set(BUCKETS) <= names


@pytest.mark.parametrize("service", sorted(ALLOWED))
def test_per_service_access(s3, service):
    client = s3(service)
    for bucket in BUCKETS:
        key = _key()
        if bucket in ALLOWED[service]:
            client.put_object(Bucket=bucket, Key=key, Body=b"ok")
            assert client.get_object(Bucket=bucket, Key=key)["Body"].read() == b"ok"
            client.delete_object(Bucket=bucket, Key=key)
        else:
            with pytest.raises(ClientError) as exc:
                client.put_object(Bucket=bucket, Key=key, Body=b"denied")
            assert exc.value.response["Error"]["Code"] in {"AccessDenied", "403"}


def test_multipart_upload_roundtrip(s3):
    client = s3("ingestion")
    key = _key()
    part_mb = int(os.environ.get("SMOKE_PART_MB", "8"))
    parts_n = int(os.environ.get("SMOKE_PARTS", "3"))
    mpu = client.create_multipart_upload(Bucket="staging", Key=key)
    digest = hashlib.sha256()
    parts = []
    for i in range(1, parts_n + 1):
        body = os.urandom(part_mb * 1024 * 1024)
        digest.update(body)
        r = client.upload_part(
            Bucket="staging", Key=key, PartNumber=i, UploadId=mpu["UploadId"], Body=body
        )
        parts.append({"PartNumber": i, "ETag": r["ETag"]})
    client.complete_multipart_upload(
        Bucket="staging", Key=key, UploadId=mpu["UploadId"], MultipartUpload={"Parts": parts}
    )
    head = client.head_object(Bucket="staging", Key=key)
    assert head["ContentLength"] == part_mb * parts_n * 1024 * 1024
    got = hashlib.sha256()
    for chunk in client.get_object(Bucket="staging", Key=key)["Body"].iter_chunks(1 << 20):
        got.update(chunk)
    assert got.hexdigest() == digest.hexdigest()
    client.delete_object(Bucket="staging", Key=key)


def test_list_v2_paging_and_batch_delete(s3):
    client = s3("spark")
    prefix = _key() + "/"
    keys = [f"{prefix}{i:03d}" for i in range(25)]
    for k in keys:
        client.put_object(Bucket="warehouse", Key=k, Body=b"x")
    seen, pages, token = [], 0, None
    while True:
        kw = {"Bucket": "warehouse", "Prefix": prefix, "MaxKeys": 10}
        if token:
            kw["ContinuationToken"] = token
        r = client.list_objects_v2(**kw)
        pages += 1
        seen += [o["Key"] for o in r.get("Contents", [])]
        if not r.get("IsTruncated"):
            break
        token = r["NextContinuationToken"]
    assert sorted(seen) == keys
    assert pages == 3
    r = client.delete_objects(
        Bucket="warehouse", Delete={"Objects": [{"Key": k} for k in keys], "Quiet": False}
    )
    assert not r.get("Errors")
    assert client.list_objects_v2(Bucket="warehouse", Prefix=prefix).get("KeyCount", 0) == 0
