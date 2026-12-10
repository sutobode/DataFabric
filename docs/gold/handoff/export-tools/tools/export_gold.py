"""Read-only exports of validated DataFabric Gold Iceberg snapshots."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Sequence


OUTPUT_ROOT = Path(r"C:\DataFabricPackages\gold-handoff")
BATCH_SIZE = 5_000
TRINO_CATALOG = "lakehouse"
MANIFEST_VERSION = 1


@dataclass(frozen=True)
class TableSpec:
    key: str
    table: str
    snapshot_id: int
    expected_rows: int
    columns: tuple[str, ...]
    output_directory: str
    output_name: str
    format: str = "csv"
    year_counts: tuple[tuple[int, int], ...] = ()

    @property
    def qualified_name(self) -> str:
        return f"{TRINO_CATALOG}.{self.table}"


RATE_COLUMNS = (
    "publication_id",
    "foundation_publication_id",
    "foundation_fact_snapshot_id",
    "foundation_month_snapshot_id",
    "foundation_education_snapshot_id",
    "foundation_input_kind",
    "kpi_contract_version",
    "data_year",
    "cohort_id",
    "stratum_type",
    "stratum_key",
    "education_code",
    "education_status",
    "is_education_eligible",
    "n_births",
    "n_preterm",
    "n_known_ga",
    "n_missing_ga",
    "n_lbw",
    "n_known_bw",
    "n_missing_bw",
    "n_education_eligible",
    "n_education_ineligible",
    "n_education_imputed",
    "n_retained_ineligible_code",
    "ptb_pct",
    "lbw_pct",
    "is_structural_zero",
    "cohort_approval_status",
    "suppression_policy_status",
    "suppression_threshold",
    "is_suppressed",
    "is_safe_for_public_serving",
)

TREND_COLUMNS = (
    "publication_id",
    "foundation_publication_id",
    "foundation_fact_snapshot_id",
    "foundation_month_snapshot_id",
    "foundation_education_snapshot_id",
    "foundation_input_kind",
    "kpi_contract_version",
    "data_year",
    "cohort_id",
    "birth_month_key",
    "birth_month",
    "n_births",
    "n_preterm",
    "n_known_ga",
    "n_missing_ga",
    "n_lbw",
    "n_known_bw",
    "n_missing_bw",
    "n_education_eligible",
    "n_education_ineligible",
    "n_education_imputed",
    "n_retained_ineligible_code",
    "ptb_pct",
    "lbw_pct",
    "is_structural_zero",
    "cohort_approval_status",
    "suppression_policy_status",
    "suppression_threshold",
    "is_suppressed",
    "is_safe_for_public_serving",
)

MATERNAL_COLUMNS = (
    "publication_id",
    "foundation_publication_id",
    "foundation_fact_snapshot_id",
    "foundation_month_snapshot_id",
    "foundation_education_snapshot_id",
    "foundation_input_kind",
    "kpi_contract_version",
    "factor_contract_version",
    "analysis_kind",
    "data_year",
    "cohort_id",
    "factor_name",
    "stratum_type",
    "stratum_key",
    "factor_value",
    "factor_status",
    "is_factor_eligible",
    "n_births",
    "n_preterm",
    "n_known_ga",
    "n_missing_ga",
    "n_lbw",
    "n_known_bw",
    "n_missing_bw",
    "n_factor_eligible",
    "n_factor_ineligible",
    "n_factor_imputed",
    "n_retained_ineligible_value",
    "ptb_pct",
    "lbw_pct",
    "is_structural_zero",
    "cohort_approval_status",
    "suppression_policy_status",
    "suppression_threshold",
    "is_suppressed",
    "is_safe_for_public_serving",
)

DQ_COLUMNS = (
    "publication_id",
    "metric_contract_version",
    "metric_family",
    "metric_id",
    "data_year",
    "source_layer",
    "source_system",
    "source_relation",
    "source_snapshot_id",
    "foundation_publication_id",
    "foundation_contract_version",
    "upstream_contract_version",
    "scope_kind",
    "scope_id",
    "cohort_id",
    "subject_table",
    "variable",
    "category",
    "stage",
    "run_id",
    "measured_at",
    "time_basis",
    "numerator",
    "denominator",
    "metric_value",
    "unit",
    "denominator_basis",
    "status",
    "rule_id",
    "upstream_threshold",
    "cohort_approval_status",
    "suppression_policy_status",
    "suppression_threshold",
    "is_suppressed",
    "is_safe_for_public_serving",
    "input_kind",
)

STAT_COLUMNS = (
    "publication_id",
    "analysis_contract_version",
    "foundation_publication_id",
    "foundation_snapshot_id",
    "input_kind",
    "prediction_ready",
    "prediction_timing_status",
    "split_policy_status",
    "is_safe_for_public_serving",
    "record_key",
    "data_year",
    "is_preterm",
    "is_lbw",
    "gestational_age_status",
    "birth_weight_status",
    "ga_method",
    "bw_method",
    "mother_age_years",
    "mother_age_status",
    "mother_education",
    "mother_education_status",
    "is_education_eligible",
    "in_us_total",
    "in_cohort_occurrence",
    "in_cohort_resident",
    "is_singleton",
    "plurality_status",
    "quality_flags",
    "source_system",
    "source_file_kind",
    "_source_version",
    "silver_contract_version",
    "source_row_hash",
    "is_mother_age_eligible",
    "is_preterm_observed",
    "is_lbw_observed",
)

AGGREGATE_SPECS = (
    TableSpec(
        key="mart_ptb_lbw_rate",
        table="gold_test_marts_2021_2024_01.mart_ptb_lbw_rate",
        snapshot_id=9065534424054956328,
        expected_rows=132,
        columns=RATE_COLUMNS,
        output_directory="aggregates",
        output_name="mart_ptb_lbw_rate.csv",
    ),
    TableSpec(
        key="mart_birth_trend",
        table="gold_test_marts_2021_2024_01.mart_birth_trend",
        snapshot_id=1577082761990391575,
        expected_rows=144,
        columns=TREND_COLUMNS,
        output_directory="aggregates",
        output_name="mart_birth_trend.csv",
    ),
    TableSpec(
        key="mart_maternal_risk",
        table="gold_test_maternal_2021_2024_01.mart_maternal_risk",
        snapshot_id=3066056493354283186,
        expected_rows=792,
        columns=MATERNAL_COLUMNS,
        output_directory="aggregates",
        output_name="mart_maternal_risk.csv",
    ),
    TableSpec(
        key="mart_data_quality",
        table="gold_test_dq_2021_2024_01.mart_data_quality",
        snapshot_id=8869597602217907275,
        expected_rows=1364,
        columns=DQ_COLUMNS,
        output_directory="aggregates",
        output_name="mart_data_quality.csv",
    ),
)

STATISTICS_SPEC = TableSpec(
    key="stat_birth_analysis",
    table="gold_test_stat_2021_2024_01.stat_birth_analysis",
    snapshot_id=816210909517844841,
    expected_rows=14_681_046,
    columns=STAT_COLUMNS,
    output_directory="statistics",
    output_name="stat_birth_analysis",
    format="parquet",
    year_counts=(
        (2021, 3_693_386),
        (2022, 3_699_040),
        (2023, 3_627_522),
        (2024, 3_661_098),
    ),
)

ALL_SPECS = (*AGGREGATE_SPECS, STATISTICS_SPEC)


class ExportError(Exception):
    """Expected, safe-to-report export failure."""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def parse_trino_type(raw_type: Any) -> str:
    name = getattr(raw_type, "name", None)
    type_name = str(name if name is not None else raw_type).strip().lower()
    return re.sub(r"\s+", " ", type_name)


def description_schema(description: Sequence[Sequence[Any]]) -> list[dict[str, str]]:
    schema: list[dict[str, str]] = []
    for column in description:
        if len(column) < 2:
            raise ExportError("Trino returned incomplete column metadata.")
        schema.append(
            {
                "name": str(column[0]),
                "trino_type": parse_trino_type(column[1]),
            }
        )
    return schema


def validate_column_names(spec: TableSpec, schema: Sequence[dict[str, str]]) -> None:
    actual = [column["name"] for column in schema]
    if len(actual) != len(set(actual)):
        raise ExportError(f"Duplicate columns returned for {spec.qualified_name}.")
    if len(actual) != len(spec.columns) or set(actual) != set(spec.columns):
        missing = sorted(set(spec.columns) - set(actual))
        unexpected = sorted(set(actual) - set(spec.columns))
        raise ExportError(
            f"Schema mismatch for {spec.qualified_name}; "
            f"missing={missing}, unexpected={unexpected}."
        )


def csv_value(value: Any) -> str:
    if value is None:
        return r"\N"
    if isinstance(value, str):
        return "\\" + value if value.startswith("\\") else value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)
    return str(value)


def decode_csv_value(value: str) -> str | None:
    if value == r"\N":
        return None
    if value.startswith("\\\\"):
        return value[1:]
    return value


def arrow_type_for_trino(type_name: str, pyarrow: Any) -> Any:
    normalized = re.sub(r"\s+", " ", type_name.strip().lower())
    primitive_types = {
        "boolean": pyarrow.bool_(),
        "tinyint": pyarrow.int8(),
        "smallint": pyarrow.int16(),
        "integer": pyarrow.int32(),
        "int": pyarrow.int32(),
        "bigint": pyarrow.int64(),
        "real": pyarrow.float32(),
        "double": pyarrow.float64(),
        "varchar": pyarrow.string(),
        "char": pyarrow.string(),
        "varbinary": pyarrow.binary(),
        "date": pyarrow.date32(),
    }
    if normalized in primitive_types:
        return primitive_types[normalized]
    if re.fullmatch(r"varchar\(\d+\)|char\(\d+\)", normalized):
        return pyarrow.string()
    decimal_match = re.fullmatch(r"decimal\((\d+),\s*(\d+)\)", normalized)
    if decimal_match:
        return pyarrow.decimal128(
            int(decimal_match.group(1)), int(decimal_match.group(2))
        )
    timestamp_match = re.fullmatch(
        r"timestamp(?:\((\d+)\))?( with time zone)?", normalized
    )
    if timestamp_match:
        precision = int(timestamp_match.group(1) or "3")
        unit = "s" if precision == 0 else "ms" if precision <= 3 else "us"
        if precision > 6:
            unit = "ns"
        tz = "UTC" if timestamp_match.group(2) else None
        return pyarrow.timestamp(unit, tz=tz)
    array_match = re.fullmatch(r"array\((.+)\)", normalized)
    if array_match:
        return pyarrow.list_(arrow_type_for_trino(array_match.group(1), pyarrow))
    raise ExportError(f"Unsupported Trino-to-Parquet type: {type_name}.")


def arrow_schema_for_trino(schema: Sequence[dict[str, str]], pyarrow: Any) -> Any:
    return pyarrow.schema(
        [
            pyarrow.field(
                column["name"],
                arrow_type_for_trino(column["trino_type"], pyarrow),
            )
            for column in schema
        ]
    )


def make_arrow_batch(rows: Sequence[Sequence[Any]], schema: Any, pyarrow: Any) -> Any:
    arrays = [
        pyarrow.array([row[index] for row in rows], type=field.type)
        for index, field in enumerate(schema)
    ]
    return pyarrow.RecordBatch.from_arrays(arrays, schema=schema)


def output_specs(scope: str) -> tuple[TableSpec, ...]:
    if scope == "aggregates":
        return AGGREGATE_SPECS
    if scope == "statistics":
        return (STATISTICS_SPEC,)
    return ALL_SPECS


def selected_file_rows(spec: TableSpec) -> tuple[tuple[int | None, int, str], ...]:
    if spec.year_counts:
        return tuple(
            (year, row_count, f"{spec.output_name}_{year}.parquet")
            for year, row_count in spec.year_counts
        )
    return ((None, spec.expected_rows, spec.output_name),)


def relative_output_path(spec: TableSpec, filename: str) -> str:
    return str(Path(spec.output_directory) / filename).replace("\\", "/")


def trino_configuration() -> dict[str, Any]:
    host = os.environ.get("TRINO_HOST", "").strip()
    user = os.environ.get("TRINO_USER", "").strip()
    missing = [
        name
        for name, value in (("TRINO_HOST", host), ("TRINO_USER", user))
        if not value
    ]
    if missing:
        raise ExportError(
            "Missing required Trino environment variable(s): "
            + ", ".join(missing)
            + "."
        )

    try:
        port = int(os.environ.get("TRINO_PORT", "8080"))
    except ValueError as exc:
        raise ExportError("TRINO_PORT must be an integer.") from exc
    if not 1 <= port <= 65535:
        raise ExportError("TRINO_PORT must be between 1 and 65535.")

    scheme = os.environ.get("TRINO_SCHEME", "http").strip().lower()
    if scheme not in {"http", "https"}:
        raise ExportError("TRINO_SCHEME must be http or https.")
    password = os.environ.get("TRINO_PASSWORD")
    if password and scheme != "https":
        raise ExportError(
            "TRINO_PASSWORD requires TRINO_SCHEME=https to protect credentials."
        )
    return {
        "host": host,
        "port": port,
        "user": user,
        "scheme": scheme,
        "password": password or None,
    }


def connect_trino(config: dict[str, Any]) -> Any:
    try:
        from trino.auth import BasicAuthentication
        from trino.dbapi import connect
    except ImportError as exc:
        raise ExportError(
            "Trino client dependency is missing; install tools/requirements.txt."
        ) from exc
    kwargs: dict[str, Any] = {
        "host": config["host"],
        "port": config["port"],
        "user": config["user"],
        "catalog": TRINO_CATALOG,
        "http_scheme": config["scheme"],
    }
    if config["password"]:
        kwargs["auth"] = BasicAuthentication(config["user"], config["password"])
    try:
        return connect(**kwargs)
    except Exception:
        raise ExportError(
            "Could not connect to Trino; verify host, port, scheme and access."
        ) from None


def query_description(connection: Any, sql: str) -> list[dict[str, str]]:
    cursor = connection.cursor()
    try:
        cursor.execute(sql)
        description = cursor.description
        if description is None:
            raise ExportError("Trino did not return column metadata.")
        return description_schema(description)
    except ExportError:
        raise
    except Exception:
        raise ExportError(
            "Could not inspect the requested snapshot schema; "
            "the snapshot may be unavailable or access denied."
        ) from None
    finally:
        cursor.close()


def scalar_value(connection: Any, sql: str) -> Any:
    cursor = connection.cursor()
    try:
        cursor.execute(sql)
        result = cursor.fetchone()
        if result is None or len(result) != 1:
            raise ExportError("Trino returned no scalar count result.")
        return result[0]
    except ExportError:
        raise
    except Exception:
        raise ExportError(
            "Trino count validation failed for the requested snapshot."
        ) from None
    finally:
        cursor.close()


def stat_year_counts(connection: Any, spec: TableSpec) -> dict[int, int]:
    sql = (
        f"SELECT data_year, COUNT(*) AS row_count "
        f"FROM {spec.qualified_name} FOR VERSION AS OF {spec.snapshot_id} "
        "GROUP BY data_year"
    )
    cursor = connection.cursor()
    try:
        cursor.execute(sql)
        rows = cursor.fetchall()
    except Exception:
        raise ExportError(
            f"Could not validate annual counts for {spec.qualified_name}."
        ) from None
    finally:
        cursor.close()
    counts: dict[int, int] = {}
    for year, row_count in rows:
        if year is None:
            raise ExportError("Statistical snapshot contains a NULL data_year.")
        year_value = int(year)
        if year_value in counts:
            raise ExportError(f"Duplicate annual count returned for {year_value}.")
        counts[year_value] = int(row_count)
    return counts


def validate_source(
    connection: Any, spec: TableSpec
) -> dict[str, Any]:
    schema_sql = (
        f"SELECT * FROM {spec.qualified_name} "
        f"FOR VERSION AS OF {spec.snapshot_id} LIMIT 0"
    )
    schema = query_description(connection, schema_sql)
    validate_column_names(spec, schema)
    if spec.format == "parquet":
        try:
            import pyarrow as pa
        except ImportError as exc:
            raise ExportError(
                "PyArrow dependency is missing; install tools/requirements.txt."
            ) from exc
        arrow_schema_for_trino(schema, pa)

    if spec.year_counts:
        years = stat_year_counts(connection, spec)
        expected = dict(spec.year_counts)
        if years != expected:
            raise ExportError(
                f"Annual row-count mismatch for {spec.qualified_name}; "
                f"expected={expected}, observed={years}."
            )
        observed_rows = sum(years.values())
    else:
        count_sql = (
            f"SELECT COUNT(*) FROM {spec.qualified_name} "
            f"FOR VERSION AS OF {spec.snapshot_id}"
        )
        observed_rows = int(scalar_value(connection, count_sql))
        years = {}

    if observed_rows != spec.expected_rows:
        raise ExportError(
            f"Row-count mismatch for {spec.qualified_name}; "
            f"expected={spec.expected_rows}, observed={observed_rows}."
        )
    return {
        "table": spec.qualified_name,
        "snapshot_id": spec.snapshot_id,
        "expected_rows": spec.expected_rows,
        "observed_rows": observed_rows,
        "year_counts": {str(year): count for year, count in years.items()},
        "columns": schema,
        "status": "validated",
        "validated_at": utc_now(),
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def csv_file_row_count(path: Path, expected_columns: Sequence[str]) -> int:
    with path.open("r", encoding="utf-8", newline="") as file_handle:
        reader = csv.reader(file_handle)
        try:
            header = next(reader)
        except StopIteration:
            raise ExportError(f"CSV file is empty: {path.name}.") from None
        if header != list(expected_columns):
            raise ExportError(f"CSV header mismatch: {path.name}.")
        rows = 0
        for row in reader:
            if len(row) != len(header):
                raise ExportError(f"CSV column count mismatch: {path.name}.")
            rows += 1
        return rows


def parquet_file_row_count(path: Path, expected_columns: Sequence[str]) -> int:
    try:
        import pyarrow.parquet as parquet
    except ImportError as exc:
        raise ExportError(
            "PyArrow dependency is missing; install tools/requirements.txt."
        ) from exc
    try:
        parquet_file = parquet.ParquetFile(path)
        if parquet_file.schema_arrow.names != list(expected_columns):
            raise ExportError(f"Parquet schema mismatch: {path.name}.")
        return int(parquet_file.metadata.num_rows)
    except ExportError:
        raise
    except Exception:
        raise ExportError(f"Could not validate Parquet file: {path.name}.") from None


def verify_file_contents(
    path: Path, fmt: str, expected_rows: int, columns: Sequence[str]
) -> int:
    if fmt == "csv":
        actual = csv_file_row_count(path, columns)
    else:
        actual = parquet_file_row_count(path, columns)
    if actual != expected_rows:
        raise ExportError(
            f"File row-count mismatch for {path.name}; "
            f"expected={expected_rows}, observed={actual}."
        )
    return actual


def write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    temp_path = path.with_name(f".{path.name}.tmp.{uuid.uuid4().hex}")
    try:
        with temp_path.open("x", encoding="utf-8", newline="\n") as file_handle:
            json.dump(manifest, file_handle, ensure_ascii=False, indent=2)
            file_handle.write("\n")
        os.replace(temp_path, path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def load_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "manifest_version": MANIFEST_VERSION,
            "status": "not_started",
            "files": {},
            "source_validation": {},
        }
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise ExportError("Existing manifest.json is unreadable; refusing to replace it.")
    if (
        not isinstance(manifest, dict)
        or manifest.get("manifest_version") != MANIFEST_VERSION
        or not isinstance(manifest.get("files"), dict)
        or (
            "source_validation" in manifest
            and not isinstance(manifest["source_validation"], dict)
        )
    ):
        raise ExportError(
            "Existing manifest.json has an unsupported structure; refusing to replace it."
        )
    manifest.setdefault("source_validation", {})
    return manifest


def file_metadata_matches(
    entry: dict[str, Any],
    spec: TableSpec,
    expected_rows: int,
    fmt: str,
) -> bool:
    return (
        entry.get("source_table") == spec.qualified_name
        and entry.get("snapshot_id") == spec.snapshot_id
        and entry.get("expected_rows") == expected_rows
        and entry.get("format") == fmt
        and entry.get("status") in {"verified", "pending_rename"}
    )


def validate_existing_export(
    path: Path,
    entry: dict[str, Any],
    spec: TableSpec,
    expected_rows: int,
    fmt: str,
    schema: Sequence[dict[str, str]],
) -> bool:
    if not path.exists():
        if entry.get("status") == "verified":
            raise ExportError(
                f"Manifest marks a missing file as verified: {path.name}."
            )
        return False
    if not path.is_file():
        raise ExportError(f"Expected output path is not a file: {path.name}.")
    if not file_metadata_matches(entry, spec, expected_rows, fmt):
        raise ExportError(
            f"Unverified or mismatched existing file; refusing to overwrite: {path.name}."
        )
    columns = [column["name"] for column in schema]
    if entry.get("columns") != columns:
        raise ExportError(f"Existing manifest column list differs: {path.name}.")
    if entry.get("column_types") != list(schema):
        raise ExportError(f"Existing manifest column types differ: {path.name}.")
    actual_rows = verify_file_contents(path, fmt, expected_rows, columns)
    actual_size = path.stat().st_size
    actual_hash = sha256_file(path)
    if (
        actual_rows != entry.get("row_count")
        or actual_size != entry.get("size_bytes")
        or actual_hash != entry.get("sha256")
    ):
        raise ExportError(
            f"Existing file failed integrity verification; refusing to overwrite: "
            f"{path.name}."
        )
    return True


def export_csv(
    connection: Any,
    spec: TableSpec,
    year: int | None,
    output_path: Path,
    schema: Sequence[dict[str, str]],
) -> tuple[int, Path]:
    where = f" WHERE data_year = {year}" if year is not None else ""
    sql = (
        f"SELECT * FROM {spec.qualified_name} "
        f"FOR VERSION AS OF {spec.snapshot_id}{where}"
    )
    cursor = connection.cursor()
    temp_path = output_path.with_name(
        f".{output_path.name}.part.{uuid.uuid4().hex}"
    )
    count = 0
    try:
        cursor.execute(sql)
        current_schema = description_schema(cursor.description or ())
        validate_column_names(spec, current_schema)
        if current_schema != list(schema):
            raise ExportError(
                f"Schema changed during export for {spec.qualified_name}."
            )
        with temp_path.open("x", encoding="utf-8", newline="") as file_handle:
            writer = csv.writer(file_handle, lineterminator="\n")
            writer.writerow([column["name"] for column in schema])
            while True:
                rows = cursor.fetchmany(BATCH_SIZE)
                if not rows:
                    break
                writer.writerows(
                    [csv_value(value) for value in row] for row in rows
                )
                count += len(rows)
        return count, temp_path
    except ExportError:
        raise
    except Exception:
        raise ExportError(
            f"CSV read/export failed for {spec.qualified_name}; "
            "no final file was published."
        ) from None
    finally:
        cursor.close()
        if count == 0 and temp_path.exists():
            temp_path.unlink()


def export_parquet(
    connection: Any,
    spec: TableSpec,
    year: int,
    output_path: Path,
    schema: Sequence[dict[str, str]],
) -> tuple[int, Path]:
    try:
        import pyarrow as pa
        import pyarrow.parquet as parquet
    except ImportError as exc:
        raise ExportError(
            "PyArrow dependency is missing; install tools/requirements.txt."
        ) from exc

    arrow_schema = arrow_schema_for_trino(schema, pa)
    sql = (
        f"SELECT * FROM {spec.qualified_name} "
        f"FOR VERSION AS OF {spec.snapshot_id} WHERE data_year = {year}"
    )
    cursor = connection.cursor()
    temp_path = output_path.with_name(
        f".{output_path.name}.part.{uuid.uuid4().hex}"
    )
    count = 0
    writer = None
    try:
        cursor.execute(sql)
        current_schema = description_schema(cursor.description or ())
        validate_column_names(spec, current_schema)
        if current_schema != list(schema):
            raise ExportError(
                f"Schema changed during export for {spec.qualified_name}."
            )
        writer = parquet.ParquetWriter(
            temp_path,
            arrow_schema,
            compression="zstd",
            use_dictionary=True,
        )
        while True:
            rows = cursor.fetchmany(BATCH_SIZE)
            if not rows:
                break
            batch = make_arrow_batch(rows, arrow_schema, pa)
            writer.write_batch(batch, row_group_size=10_000)
            count += len(rows)
        writer.close()
        writer = None
        return count, temp_path
    except ExportError:
        raise
    except Exception:
        raise ExportError(
            f"Parquet read/export failed for {spec.qualified_name} year {year}; "
            "no final file was published."
        ) from None
    finally:
        if writer is not None:
            writer.close()
        cursor.close()
        if count == 0 and temp_path.exists():
            temp_path.unlink()


def expected_columns_by_spec(
    source_validation: dict[str, Any], spec: TableSpec
) -> list[dict[str, str]]:
    try:
        return source_validation[spec.qualified_name]["columns"]
    except (KeyError, TypeError):
        raise ExportError(f"Missing validated schema for {spec.qualified_name}.") from None


def add_verified_file(
    connection: Any,
    manifest: dict[str, Any],
    manifest_path: Path,
    spec: TableSpec,
    year: int | None,
    expected_rows: int,
    filename: str,
    schema: Sequence[dict[str, str]],
) -> None:
    relative_path = relative_output_path(spec, filename)
    output_path = OUTPUT_ROOT / Path(relative_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    entry = manifest["files"].get(relative_path)
    if entry is not None and not isinstance(entry, dict):
        raise ExportError(
            f"Invalid manifest entry for {relative_path}; refusing to overwrite."
        )
    if entry is not None and validate_existing_export(
        output_path,
        entry,
        spec,
        expected_rows,
        spec.format,
        schema,
    ):
        if entry.get("status") == "pending_rename":
            entry["status"] = "verified"
            entry.pop("temporary_file", None)
            write_manifest(manifest_path, manifest)
        print(f"SKIP verified {relative_path} ({expected_rows} rows)")
        return
    if output_path.exists():
        raise ExportError(
            f"Output exists without a matching verified manifest entry; "
            f"refusing to overwrite: {relative_path}."
        )

    print(f"Exporting {spec.qualified_name} -> {relative_path}")
    if spec.format == "csv":
        exported_rows, temp_path = export_csv(
            connection, spec, year, output_path, schema
        )
    else:
        if year is None:
            raise ExportError("Statistical Parquet export requires a data_year.")
        exported_rows, temp_path = export_parquet(
            connection, spec, year, output_path, schema
        )
    if exported_rows != expected_rows:
        raise ExportError(
            f"Export row-count mismatch for {relative_path}; "
            f"expected={expected_rows}, observed={exported_rows}."
        )

    actual_rows = verify_file_contents(
        temp_path,
        spec.format,
        expected_rows,
        [column["name"] for column in schema],
    )
    file_entry = {
        "status": "pending_rename",
        "source_table": spec.qualified_name,
        "snapshot_id": spec.snapshot_id,
        "expected_rows": expected_rows,
        "row_count": actual_rows,
        "format": spec.format,
        "exported_at": utc_now(),
        "size_bytes": temp_path.stat().st_size,
        "sha256": sha256_file(temp_path),
        "columns": [column["name"] for column in schema],
        "column_types": list(schema),
    }
    if year is not None:
        file_entry["data_year"] = year
    file_entry["temporary_file"] = temp_path.name
    manifest["files"][relative_path] = file_entry
    write_manifest(manifest_path, manifest)

    try:
        os.rename(temp_path, output_path)
    except FileExistsError:
        raise ExportError(
            f"Output appeared during export; refusing to overwrite: {relative_path}."
        ) from None

    file_entry["status"] = "verified"
    file_entry.pop("temporary_file", None)
    if (
        output_path.stat().st_size != file_entry["size_bytes"]
        or sha256_file(output_path) != file_entry["sha256"]
    ):
        raise ExportError(f"Final file integrity check failed: {relative_path}.")
    manifest["files"][relative_path] = file_entry
    write_manifest(manifest_path, manifest)
    print(f"VERIFIED {relative_path}: {actual_rows} rows, SHA-256 recorded")


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Read-only export of fixed, validated Gold Iceberg snapshots. "
            "All output is written beneath C:\\DataFabricPackages\\gold-handoff."
        )
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="validate Trino access, exact snapshots, schemas and source counts only",
    )
    mode.add_argument(
        "--aggregates-only",
        action="store_true",
        help="export the four aggregate CSV snapshots",
    )
    mode.add_argument(
        "--statistics-only",
        action="store_true",
        help="export four year-filtered statistical Parquet snapshots",
    )
    mode.add_argument(
        "--all",
        action="store_true",
        help="export all four aggregate CSVs and four statistical Parquet files",
    )
    return parser


def run_preflight(
    connection: Any, specs: Sequence[TableSpec]
) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for spec in specs:
        validated = validate_source(connection, spec)
        result[spec.qualified_name] = validated
        if spec.year_counts:
            counts = ", ".join(
                f"{year}={count}"
                for year, count in sorted(
                    (int(year), count)
                    for year, count in validated["year_counts"].items()
                )
            )
            print(
                f"VALIDATED {spec.qualified_name} snapshot={spec.snapshot_id} "
                f"rows={validated['observed_rows']} ({counts})"
            )
        else:
            print(
                f"VALIDATED {spec.qualified_name} snapshot={spec.snapshot_id} "
                f"rows={validated['observed_rows']}"
            )
    return result


def run_export(args: argparse.Namespace) -> int:
    if args.dry_run:
        scope = "all"
    elif args.aggregates_only:
        scope = "aggregates"
    elif args.statistics_only:
        scope = "statistics"
    else:
        scope = "all"
    specs = output_specs(scope)

    try:
        config = trino_configuration()
    except ExportError as exc:
        print(f"Preflight blocked: {exc}", file=sys.stderr)
        return 2
    if args.dry_run:
        print(
            f"Dry-run: Trino host configured; port={config['port']}, "
            f"scheme={config['scheme']}. Credentials are not displayed."
        )
        try:
            connection = connect_trino(config)
            try:
                result = scalar_value(connection, "SELECT 1")
                if int(result) != 1:
                    raise ExportError("Trino reachability check returned an unexpected value.")
                run_preflight(connection, specs)
            finally:
                connection.close()
        except ExportError as exc:
            print(f"Dry-run failed: {exc}", file=sys.stderr)
            return 1
        print("Dry-run passed; no output data or manifest was written.")
        return 0

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    (OUTPUT_ROOT / "aggregates").mkdir(parents=True, exist_ok=True)
    (OUTPUT_ROOT / "statistics").mkdir(parents=True, exist_ok=True)
    manifest_path = OUTPUT_ROOT / "manifest.json"
    try:
        manifest = load_manifest(manifest_path)
    except ExportError as exc:
        print(f"Export blocked: {exc}", file=sys.stderr)
        return 2

    run_id = uuid.uuid4().hex
    manifest.update(
        {
            "manifest_version": MANIFEST_VERSION,
            "run_id": run_id,
            "status": "validating",
            "scope": scope,
            "started_at": utc_now(),
            "completed_at": None,
            "candidate_status": "validated_candidate_not_published",
            "public_serving_approved": False,
            "source_validation": manifest.get("source_validation", {}),
            "files": manifest.get("files", {}),
        }
    )
    manifest.pop("error", None)
    write_manifest(manifest_path, manifest)
    connection = None
    try:
        connection = connect_trino(config)
        result = scalar_value(connection, "SELECT 1")
        if int(result) != 1:
            raise ExportError("Trino reachability check returned an unexpected value.")
        validated_sources = run_preflight(connection, specs)
        manifest["source_validation"].update(validated_sources)
        manifest["status"] = "exporting"
        write_manifest(manifest_path, manifest)
        for spec in specs:
            source_schema = expected_columns_by_spec(
                manifest["source_validation"], spec
            )
            for year, expected_rows, filename in selected_file_rows(spec):
                add_verified_file(
                    connection,
                    manifest,
                    manifest_path,
                    spec,
                    year,
                    expected_rows,
                    filename,
                    source_schema,
                )
        manifest["status"] = "complete"
        manifest["completed_at"] = utc_now()
        manifest.pop("error", None)
        write_manifest(manifest_path, manifest)
        print(
            f"Export complete for scope={scope}. "
            f"Manifest: {manifest_path}"
        )
        return 0
    except Exception as exc:
        manifest["status"] = (
            "partial"
            if any(
                entry.get("status") == "verified"
                for entry in manifest["files"].values()
                if isinstance(entry, dict)
            )
            else "failed"
        )
        manifest["completed_at"] = utc_now()
        if isinstance(exc, ExportError):
            manifest["error"] = exc.args[0]
        else:
            manifest["error"] = (
                f"Unexpected failure ({type(exc).__name__}); details omitted."
            )
        write_manifest(manifest_path, manifest)
        if isinstance(exc, ExportError):
            print(f"Export failed: {exc}", file=sys.stderr)
        else:
            print(
                f"Export failed ({type(exc).__name__}); "
                "details omitted to avoid exposing connection or data values.",
                file=sys.stderr,
            )
        return 1
    finally:
        if connection is not None:
            connection.close()


def main(argv: Sequence[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    return run_export(args)


if __name__ == "__main__":
    raise SystemExit(main())
