"""M1.3 smoke test: Polaris catalog, namespaces and table metadata written to SeaweedFS."""

import os
import uuid

import pytest
import requests
from conftest import POLARIS_URL

pytestmark = pytest.mark.integration

CATALOG = os.environ.get("POLARIS_CATALOG", "lakehouse")
REST = f"{POLARIS_URL}/api/catalog/v1/{CATALOG}"


def test_catalog_config(polaris_headers):
    r = requests.get(
        f"{POLARIS_URL}/api/management/v1/catalogs/{CATALOG}", headers=polaris_headers, timeout=30
    )
    r.raise_for_status()
    storage = r.json()["storageConfigInfo"]
    assert storage["storageType"] == "S3"
    assert storage["pathStyleAccess"] is True
    assert storage["stsUnavailable"] is True


def test_namespaces(polaris_headers):
    r = requests.get(f"{REST}/namespaces", headers=polaris_headers, timeout=30)
    r.raise_for_status()
    names = {ns[0] for ns in r.json()["namespaces"]}
    assert {"bronze", "silver", "gold"} <= names


def test_create_and_drop_table(polaris_headers, s3):
    name = f"_smoke_{uuid.uuid4().hex[:8]}"
    body = {
        "name": name,
        "schema": {
            "type": "struct",
            "schema-id": 0,
            "fields": [{"id": 1, "name": "id", "required": False, "type": "string"}],
        },
        "properties": {"format-version": "2"},
    }
    r = requests.post(
        f"{REST}/namespaces/bronze/tables", headers=polaris_headers, json=body, timeout=60
    )
    assert r.status_code == 200, r.text
    meta = r.json()
    assert meta["metadata"]["format-version"] == 2
    location = meta["metadata-location"]
    assert location.startswith("s3://warehouse/")
    bucket, key = location.removeprefix("s3://").split("/", 1)
    head = s3("spark").head_object(Bucket=bucket, Key=key)
    assert head["ContentLength"] > 0

    # Polaris keeps DROP_WITH_PURGE disabled by default (safe); drop the entry, then
    # clean the smoke table's files ourselves.
    r = requests.delete(
        f"{REST}/namespaces/bronze/tables/{name}", headers=polaris_headers, timeout=60
    )
    assert r.status_code == 204, r.text
    table_prefix = meta["metadata"]["location"].removeprefix(f"s3://{bucket}/") + "/"
    _delete_prefix(s3("spark"), bucket, table_prefix)


def test_purge_disabled_by_default(polaris_headers):
    r = requests.delete(
        f"{REST}/namespaces/bronze/tables/_does_not_exist",
        headers=polaris_headers,
        params={"purgeRequested": "true"},
        timeout=60,
    )
    assert r.status_code in (403, 404)


def _delete_prefix(client, bucket: str, prefix: str) -> None:
    assert prefix.startswith("bronze/_smoke_"), prefix  # never delete outside smoke tables
    keys = [
        {"Key": o["Key"]}
        for page in client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix)
        for o in page.get("Contents", [])
    ]
    if keys:
        client.delete_objects(Bucket=bucket, Delete={"Objects": keys})
