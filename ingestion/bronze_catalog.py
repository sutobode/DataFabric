"""Generate docs/bronze-catalog.md from the live lakehouse metadata (Trino).

Table and column comments live in the Iceberg tables; this page makes them readable on GitHub
without running the stack. Regenerate after a load or a comment change:

    docker compose exec airflow python -m ingestion.bronze_catalog
    docker compose cp airflow:/tmp/bronze-catalog.md docs/bronze-catalog.md
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from common.config import Settings
from ingestion.bootstrap import Query, trino_query

_PARTITIONING = re.compile(r"partitioning = ARRAY\[([^\]]*)\]")


@dataclass
class Column:
    name: str
    type: str
    comment: str


@dataclass
class Table:
    name: str
    comment: str
    rows: int
    partitioning: list[str] = field(default_factory=list)
    versions: list[tuple[str, int]] = field(default_factory=list)  # (_source_version, rows)
    columns: list[Column] = field(default_factory=list)


def _cell(text: str) -> str:
    """Make free text safe inside a Markdown table cell."""
    return " ".join(str(text or "").split()).replace("|", "\\|")


def _n(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def collect(query: Query, catalog: str, schema: str) -> list[Table]:
    comments = dict(
        query(
            "SELECT table_name, comment FROM system.metadata.table_comments "  # noqa: S608
            f"WHERE catalog_name = '{catalog}' AND schema_name = '{schema}'"
        )
    )
    cols: dict[str, list[Column]] = {}
    for table, name, type_, comment in query(
        "SELECT table_name, column_name, data_type, comment "  # noqa: S608
        f"FROM {catalog}.information_schema.columns WHERE table_schema = '{schema}' "
        "ORDER BY table_name, ordinal_position"
    ):
        cols.setdefault(table, []).append(Column(name, type_, comment or ""))

    tables = []
    for name in sorted(cols):
        fq = f'{catalog}.{schema}."{name}"'
        rows = int(query(f"SELECT count(*) FROM {fq}")[0][0])  # noqa: S608
        ddl = str(query(f"SHOW CREATE TABLE {fq}")[0][0])
        match = _PARTITIONING.search(ddl)
        parts = [p.strip().strip("'") for p in match.group(1).split(",")] if match else []
        versions: list[tuple[str, int]] = []
        if any(c.name == "_source_version" for c in cols[name]):
            versions = [
                (str(v), int(n))
                for v, n in query(
                    f"SELECT _source_version, count(*) FROM {fq} "  # noqa: S608
                    "GROUP BY 1 ORDER BY 1"
                )
            ]
        tables.append(Table(name, comments.get(name) or "", rows, parts, versions, cols[name]))
    return tables


def render(tables: list[Table], schema: str, generated: datetime) -> str:
    out = [
        "# Danh mục Bronze (sinh tự động)",
        "",
        f"> Sinh tự động từ metadata trong lakehouse ngày {generated:%d/%m/%Y %H:%M} UTC bởi "
        "`ingestion/bronze_catalog.py`. **Không sửa tay**: sửa chú thích trong code nạp rồi "
        "sinh lại (lệnh ở đầu file script). Mô tả chi tiết từng nguồn, bảng mã, điều khoản: "
        "`docs/sources/<nguồn>.md`. Mô tả bảng/cột giữ nguyên tiếng Anh như trong lakehouse.",
        "",
        f"Schema `{schema}`: **{len(tables)} bảng**, "
        f"**{_n(sum(len(t.columns) for t in tables))} cột**, "
        f"{_n(sum(1 for t in tables for c in t.columns if not c.comment))} cột chưa có mô tả.",
        "",
        "## Tổng quan",
        "",
        "| Bảng | Số dòng | Số cột | Partition | Mô tả |",
        "|---|---:|---:|---|---|",
    ]
    for t in tables:
        out.append(
            f"| [`{t.name}`](#{t.name.lstrip('_')}) | {_n(t.rows)} | {len(t.columns)} | "
            f"{', '.join(f'`{p}`' for p in t.partitioning) or '—'} | {_cell(t.comment)} |"
        )
    for t in tables:
        out += ["", f'<a id="{t.name.lstrip("_")}"></a>', "", f"## `{schema}.{t.name}`", ""]
        out += [_cell(t.comment) or "_(chưa có mô tả)_", ""]
        out.append(
            f"- Số dòng: **{_n(t.rows)}** · Số cột: {len(t.columns)} · Partition: "
            f"{', '.join(f'`{p}`' for p in t.partitioning) or 'không'}"
        )
        if t.versions:
            listed = ", ".join(f"`{v}` ({_n(n)})" for v, n in t.versions)
            out.append(f"- Theo `_source_version` (kỳ nạp, số dòng): {listed}")
        out += [
            "",
            "<details><summary>Danh sách cột</summary>",
            "",
            "| # | Cột | Kiểu | Mô tả |",
            "|---:|---|---|---|",
        ]
        for i, c in enumerate(t.columns, 1):
            out.append(f"| {i} | `{c.name}` | {c.type} | {_cell(c.comment)} |")
        out += ["", "</details>"]
    return "\n".join(out) + "\n"


def main(argv: list[str]) -> None:
    target = Path(argv[1] if len(argv) > 1 else "/tmp/bronze-catalog.md")  # noqa: S108
    settings = Settings.from_env()
    schema = settings.bronze_namespace
    tables = collect(trino_query(settings), settings.catalog, schema)
    target.write_text(render(tables, schema, datetime.now(UTC)), encoding="utf-8")
    print(f"wrote {target}: {len(tables)} tables")


if __name__ == "__main__":
    main(sys.argv)
