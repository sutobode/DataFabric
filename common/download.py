"""HTTP download with retry/backoff (some public APIs return transient 5xx)."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from pathlib import Path

import requests

RETRY_STATUS = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class Downloaded:
    path: Path
    url: str
    sha256: str
    size: int
    http_status: int
    content_type: str | None


def http_download(
    url: str,
    dest: Path,
    *,
    user_agent: str,
    attempts: int = 5,
    backoff_s: float = 5.0,
    timeout_s: float = 300.0,
) -> Downloaded:
    """Stream ``url`` to ``dest``; retry on network errors and transient HTTP status codes."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with requests.get(
                url, headers={"User-Agent": user_agent}, stream=True, timeout=timeout_s
            ) as resp:
                if resp.status_code in RETRY_STATUS:
                    raise requests.HTTPError(f"HTTP {resp.status_code}", response=resp)
                resp.raise_for_status()
                digest = hashlib.sha256()
                size = 0
                with dest.open("wb") as fh:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        fh.write(chunk)
                        digest.update(chunk)
                        size += len(chunk)
                return Downloaded(
                    path=dest,
                    url=url,
                    sha256=digest.hexdigest(),
                    size=size,
                    http_status=resp.status_code,
                    content_type=resp.headers.get("Content-Type"),
                )
        except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status is not None and status not in RETRY_STATUS:
                raise
            last_error = exc
            if attempt < attempts:
                time.sleep(backoff_s * 2 ** (attempt - 1))
    raise RuntimeError(f"download failed after {attempts} attempts: {url}") from last_error
