"""Create ``.env`` from ``.env.example`` with fresh random secrets (stdlib only, idempotent).

Every value containing ``change-me`` is replaced; everything else is copied unchanged.
An existing ``.env`` is never overwritten (its secrets are baked into the data volumes).

Run from the repo root, either with a local Python 3.11+:
    python infra/scripts/gen_env.py
or without installing anything (Docker only):
    docker run --rm -v "${PWD}:/w" -w /w python:3.11-slim python infra/scripts/gen_env.py
"""

from __future__ import annotations

import base64
import os
import secrets
import sys
import uuid
from pathlib import Path


def new_value(key: str, old: str) -> str:
    if key == "AIRFLOW_FERNET_KEY":
        return base64.urlsafe_b64encode(os.urandom(32)).decode()
    if key == "KAFKA_CLUSTER_ID":  # 22-char base64url UUID, as kafka-storage.sh random-uuid
        return base64.urlsafe_b64encode(uuid.uuid4().bytes).decode().rstrip("=")
    if key.endswith("_ACCESS_KEY"):  # e.g. "spark-change-me" -> "spark-3f9a..."
        return f"{old.split('-change-me')[0]}-{secrets.token_hex(6)}"
    return secrets.token_hex(24)  # hex: safe in URLs, JDBC strings and YAML


def render(example: str) -> str:
    out = []
    for line in example.splitlines():
        key, sep, value = line.partition("=")
        if sep and not line.lstrip().startswith("#") and "change-me" in value:
            line = f"{key}={new_value(key.strip(), value.strip())}"
        out.append(line)
    return "\n".join(out) + "\n"


def main(root: Path) -> int:
    target, example = root / ".env", root / ".env.example"
    if target.exists():
        print(f"{target} already exists - left unchanged")
        return 0
    target.write_text(render(example.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    print(f"{target} created with random secrets")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd()))
