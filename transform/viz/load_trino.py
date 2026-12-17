"""Load the M6 serving tables (output of ``m6_serving``) into Iceberg through Trino.

Each table is replaced as a whole (DROP + CREATE + INSERT), so a re-run is idempotent. The files
are checked against ``serving_manifest.json`` (sha256, row count) before anything is written,
and the row count in Trino is checked after.

Usage::

    python -m transform.viz.load_trino --serving backups/m6-serving \
        [--host 127.0.0.1 --port 8080 --user m6_viz --schema gold_viz_2021_2024_r1]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

CATALOG = "lakehouse"
DEFAULT_SCHEMA = "gold_viz_2021_2024_r2"
BATCH = 400  # max rows per INSERT (Trino -Xmx1G: bigger VALUES exhaust the heap)
MAX_SQL_CHARS = 100_000  # keep each INSERT small; Trino plans huge VALUES slowly
INTEGER_COLUMNS = {"data_year", "birth_month", "year_first", "year_last", "suppression_threshold"}
# Measures that are fractional by nature, even when a value happens to be whole.
DOUBLE_HINTS = (
    "pct",
    "rate",
    "ci_",
    "rr",
    "rd_",
    "excess",
    "share",
    "value",
    "change",
    "low",
    "high",
)
TIMESTAMP_COLUMNS = {"measured_at"}
IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$")


def trino_type(name: str, s: pd.Series) -> str:
    """Column type from its name and values."""
    if name in TIMESTAMP_COLUMNS:
        return "timestamp(6) with time zone"
    if name in INTEGER_COLUMNS:
        return "integer"
    if name.startswith("display_"):
        return "varchar"
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if pd.api.types.is_numeric_dtype(s):
        whole = s.dropna().map(lambda v: float(v).is_integer()).all()
        if whole and not any(h in name for h in DOUBLE_HINTS):
            return "bigint"
        return "double"
    values = set(s.dropna().astype(str).str.lower())
    if values and values <= {"true", "false"}:
        return "boolean"
    return "varchar"


def literal(v: object, t: str) -> str:
    """SQL literal for one value of Trino type ``t``."""
    if v is None or (isinstance(v, float) and math.isnan(v)) or (v is pd.NA):
        return "NULL"
    if t == "boolean":
        return "TRUE" if str(v).lower() == "true" else "FALSE"
    if t in ("integer", "bigint"):
        return str(int(float(v)))
    if t == "double":
        return repr(float(v))
    text = str(v).replace("'", "''")
    if t.startswith("timestamp"):
        return f"CAST('{text}' AS {t})"
    return f"'{text}'"


def read_serving_csv(path: Path) -> pd.DataFrame:
    """Read a serving CSV; display_* columns stay text ("54.570" must not become 54.57)."""
    header = pd.read_csv(path, nrows=0).columns
    text = {c: "string" for c in header if c.startswith("display_")}
    df = pd.read_csv(path, dtype=text, keep_default_na=True)
    for c in text:  # an empty display string is "", not NULL
        df[c] = df[c].fillna("")
    return df


def check_files(serving: Path) -> dict:
    """Verify every CSV against serving_manifest.json; refuse to load if the build failed."""
    manifest = json.loads((serving / "serving_manifest.json").read_text(encoding="utf-8"))
    if not manifest.get("checks_passed"):
        raise SystemExit("serving_manifest.json: checks_passed is false; fix the build first.")
    for name, spec in manifest["files"].items():
        digest = hashlib.sha256((serving / name).read_bytes()).hexdigest()
        if digest != spec["sha256"]:
            raise SystemExit(f"{name}: sha256 does not match serving_manifest.json")
    return manifest


def load(cur: object, schema: str, table: str, df: pd.DataFrame) -> int:
    """Replace ``schema.table`` with ``df``; return the row count read back from Trino."""
    for name in (schema, table, *df.columns):
        if not IDENTIFIER.match(name):  # identifiers are interpolated: allow only snake_case
            raise SystemExit(f"Unsafe identifier: {name!r}")
    types = {c: trino_type(c, df[c]) for c in df.columns}
    fq = f"{CATALOG}.{schema}.{table}"
    insert = f"INSERT INTO {fq} VALUES "  # noqa: S608 - checked identifiers, escaped literals
    cols = ",\n  ".join(f'"{c}" {t}' for c, t in types.items())
    run(cur, f"DROP TABLE IF EXISTS {fq}")
    run(cur, f"CREATE TABLE {fq} (\n  {cols}\n) WITH (format_version = 2)")
    rows = df.astype(object).where(df.notna(), None).itertuples(index=False, name=None)
    batch: list[str] = []
    size = 0
    for r in rows:
        values = (
            "(" + ", ".join(literal(v, types[c]) for c, v in zip(df.columns, r, strict=True)) + ")"
        )
        batch.append(values)
        size += len(values) + 2
        if len(batch) == BATCH or size > MAX_SQL_CHARS:
            run(cur, insert + ",\n".join(batch))
            batch, size = [], 0
    if batch:
        run(cur, insert + ",\n".join(batch))
    return int(run(cur, f"SELECT count(*) FROM {fq}")[0][0])  # noqa: S608


def run(cur: object, sql: str) -> list:
    cur.execute(sql)  # type: ignore[attr-defined]
    return cur.fetchall()  # type: ignore[attr-defined]


def main(argv: Sequence[str] | None = None) -> int:
    import trino  # imported here so the module can be tested without the client

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--serving", type=Path, required=True, help="output folder of m6_serving")
    ap.add_argument("--host", default=os.environ.get("TRINO_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("TRINO_PORT", "8080")))
    ap.add_argument("--user", default=os.environ.get("TRINO_USER", "m6_viz"))
    ap.add_argument("--schema", default=DEFAULT_SCHEMA)
    ap.add_argument("--tables", nargs="*", help="load only these tables (default: all)")
    args = ap.parse_args(argv)

    manifest = check_files(args.serving)
    conn = trino.dbapi.connect(
        host=args.host, port=args.port, user=args.user, catalog=CATALOG, request_timeout=900
    )
    cur = conn.cursor()
    run(cur, f"CREATE SCHEMA IF NOT EXISTS {CATALOG}.{args.schema}")
    failed = 0
    for name, spec in manifest["files"].items():
        table = Path(name).stem
        if args.tables and table not in args.tables:
            continue
        df = read_serving_csv(args.serving / name)
        got = load(cur, args.schema, table, df)
        ok = got == spec["rows"]
        failed += not ok
        print(
            f"{'PASS' if ok else 'FAIL'} {args.schema}.{table}: {got} rows"
            f" (expected {spec['rows']})"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
