import os

import boto3
import pytest
import requests
from botocore.config import Config

S3_ENDPOINT = os.environ.get("S3_ENDPOINT", "http://seaweedfs:8333")
POLARIS_URL = os.environ.get("POLARIS_URL", "http://polaris:8181")


def make_s3(service: str):
    prefix = f"S3_{service.upper()}"
    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id=os.environ[f"{prefix}_ACCESS_KEY"],
        aws_secret_access_key=os.environ[f"{prefix}_SECRET_KEY"],
        region_name=os.environ.get("S3_REGION", "us-east-1"),
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 2}),
    )


@pytest.fixture(scope="session")
def s3():
    return make_s3


@pytest.fixture(scope="session")
def polaris_headers():
    r = requests.post(
        f"{POLARIS_URL}/api/catalog/v1/oauth/tokens",
        data={
            "grant_type": "client_credentials",
            "client_id": os.environ["POLARIS_ROOT_CLIENT_ID"],
            "client_secret": os.environ["POLARIS_ROOT_CLIENT_SECRET"],
            "scope": "PRINCIPAL_ROLE:ALL",
        },
        timeout=30,
    )
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
