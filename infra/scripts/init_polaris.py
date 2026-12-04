"""Create the Polaris catalog, grants and namespaces (idempotent)."""

import os
import sys
import time

import requests

BASE = os.environ.get("POLARIS_URL", "http://polaris:8181")
CATALOG = os.environ.get("POLARIS_CATALOG", "lakehouse")
NAMESPACES = ["bronze", "silver", "gold"]
TIMEOUT = 30
# Trino's DROP TABLE always asks Polaris to purge (Spark's does not); without this property
# Trino/dbt cannot drop or replace Silver/Gold tables.
CATALOG_PROPERTIES = {"polaris.config.drop-with-purge.enabled": "true"}


def token() -> str:
    for attempt in range(30):
        try:
            r = requests.post(
                f"{BASE}/api/catalog/v1/oauth/tokens",
                data={
                    "grant_type": "client_credentials",
                    "client_id": os.environ["POLARIS_ROOT_CLIENT_ID"],
                    "client_secret": os.environ["POLARIS_ROOT_CLIENT_SECRET"],
                    "scope": "PRINCIPAL_ROLE:ALL",
                },
                timeout=TIMEOUT,
            )
            r.raise_for_status()
            return r.json()["access_token"]
        except requests.RequestException as exc:
            print(f"waiting for Polaris token ({attempt}): {exc}")
            time.sleep(2)
    raise SystemExit("could not obtain Polaris token")


def check(r: requests.Response, ok: tuple[int, ...]) -> None:
    if r.status_code not in ok:
        raise SystemExit(f"{r.request.method} {r.url} -> {r.status_code}: {r.text}")


def main() -> int:
    h = {"Authorization": f"Bearer {token()}", "Content-Type": "application/json"}
    mgmt = f"{BASE}/api/management/v1"

    r = requests.get(f"{mgmt}/catalogs/{CATALOG}", headers=h, timeout=TIMEOUT)
    if r.status_code == 404:
        body = {
            "catalog": {
                "name": CATALOG,
                "type": "INTERNAL",
                "properties": {"default-base-location": "s3://warehouse/", **CATALOG_PROPERTIES},
                "storageConfigInfo": {
                    "storageType": "S3",
                    "allowedLocations": ["s3://warehouse/"],
                    "endpoint": os.environ["S3_ENDPOINT"],
                    "endpointInternal": os.environ["S3_ENDPOINT"],
                    "pathStyleAccess": True,
                    "stsUnavailable": True,
                    "region": os.environ.get("S3_REGION", "us-east-1"),
                },
            }
        }
        r = requests.post(f"{mgmt}/catalogs", headers=h, json=body, timeout=TIMEOUT)
        check(r, (200, 201))
        print(f"catalog {CATALOG}: created")
    else:
        check(r, (200,))
        print(f"catalog {CATALOG}: exists")
        current = r.json()
        props = current.get("properties", {})
        if any(props.get(k) != v for k, v in CATALOG_PROPERTIES.items()):
            r = requests.put(
                f"{mgmt}/catalogs/{CATALOG}",
                headers=h,
                json={
                    "currentEntityVersion": current["entityVersion"],
                    "properties": {**props, **CATALOG_PROPERTIES},
                },
                timeout=TIMEOUT,
            )
            check(r, (200,))
            print(f"catalog {CATALOG}: properties updated {sorted(CATALOG_PROPERTIES)}")

    r = requests.put(
        f"{mgmt}/catalogs/{CATALOG}/catalog-roles/catalog_admin/grants",
        headers=h,
        json={"grant": {"type": "catalog", "privilege": "CATALOG_MANAGE_CONTENT"}},
        timeout=TIMEOUT,
    )
    check(r, (200, 201, 204))
    print("grant CATALOG_MANAGE_CONTENT -> catalog_admin: ok")

    for ns in NAMESPACES:
        r = requests.post(
            f"{BASE}/api/catalog/v1/{CATALOG}/namespaces",
            headers=h,
            json={"namespace": [ns]},
            timeout=TIMEOUT,
        )
        check(r, (200, 409))
        print(f"namespace {ns}: {'created' if r.status_code == 200 else 'exists'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
