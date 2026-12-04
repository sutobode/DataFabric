from datetime import datetime
from typing import Any

from ingestion.bronze_catalog import collect, render


def fake_query(sql: str) -> list[tuple[Any, ...]]:
    if "table_comments" in sql:
        return [("t_a", "Table A | with pipe"), ("_log", None)]
    if "information_schema.columns" in sql:
        return [
            ("_log", "batch_id", "varchar", "Load id"),
            ("t_a", "x", "varchar", "first\ncolumn"),
            ("t_a", "_source_version", "varchar", None),
        ]
    if sql.startswith("SELECT count(*)"):
        return [(1234567,)]
    if sql.startswith("SHOW CREATE TABLE") and '"t_a"' in sql:
        return [("CREATE TABLE x (...) WITH (partitioning = ARRAY['_source_version'])",)]
    if sql.startswith("SHOW CREATE TABLE"):
        return [("CREATE TABLE y (...) WITH (format_version = 2)",)]
    if "GROUP BY" in sql:
        return [("2024", 1000000), ("2025", 234567)]
    raise AssertionError(sql)


def test_collect_reads_comments_partitions_and_versions() -> None:
    tables = {t.name: t for t in collect(fake_query, "lakehouse", "bronze")}
    assert list(tables) == ["_log", "t_a"]
    assert tables["t_a"].partitioning == ["_source_version"]
    assert tables["t_a"].versions == [("2024", 1000000), ("2025", 234567)]
    assert tables["_log"].versions == [] and tables["_log"].comment == ""


def test_render_escapes_cells_and_counts_missing_comments() -> None:
    md = render(collect(fake_query, "lakehouse", "bronze"), "bronze", datetime(2026, 12, 4))
    assert "**2 bảng**, **3 cột**, 1 cột chưa có mô tả" in md
    assert "Table A \\| with pipe" in md
    assert "| 1 | `x` | varchar | first column |" in md
    assert "1.234.567" in md and "`2025` (234.567)" in md
