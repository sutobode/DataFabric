"""Read-only exports of validated DataFabric Gold Iceberg snapshots."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Sequence


OUTPUT_ROOT = Path(r"C:\DataFabricPackages\gold-handoff")
EXTENSION_OUTPUT_ROOT = Path(r"C:\DataFabricPackages\gold-extension-handoff")
EXTENSION_README_SOURCE = Path(__file__).resolve().parent.parent / "extension-README.md"
BATCH_SIZE = 5_000
TRINO_CATALOG = "lakehouse"
MANIFEST_VERSION = 1
R2_RELEASE_ID = "gold_release_030_r2"
R2_STAT_PRODUCT_ID = "gold_test_stat_2021_2024_030_01.stat_birth_analysis"
R2_STAT_SNAPSHOT_ID = 6944030615284677996
R2_STAT_CONTRACT = "birth_analysis_0.1.0"
R2_STAT_YEAR_COUNTS = (
    (2021, 3_693_386),
    (2022, 3_699_040),
    (2023, 3_627_522),
    (2024, 3_661_098),
)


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

MART_LINEAGE_COLUMNS = (
    "publication_id",
    "foundation_publication_id",
    "foundation_fact_snapshot_id",
    "foundation_month_snapshot_id",
    "foundation_education_snapshot_id",
    "foundation_input_kind",
    "kpi_contract_version",
)

FACTOR_MEASURE_COLUMNS = (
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
    "n_factor_unknown",
    "n_factor_not_reported",
    "n_factor_not_applicable",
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

EXTENDED_FACTOR_COLUMNS = (
    *MART_LINEAGE_COLUMNS,
    "silver_maternal_snapshot_id",
    "factor_contract_version",
    "analysis_kind",
    "data_year",
    "cohort_id",
    "factor_name",
    "factor_type",
    "source_variable",
    "stratum_key",
    "factor_value",
    "factor_status",
    "is_factor_eligible",
    *FACTOR_MEASURE_COLUMNS,
)

INFANT_FACTOR_COLUMNS = (
    *MART_LINEAGE_COLUMNS,
    "factor_contract_version",
    "analysis_kind",
    "data_year",
    "cohort_id",
    "factor_name",
    "factor_type",
    "source_variable",
    "stratum_key",
    "factor_value",
    "factor_status",
    "is_factor_eligible",
    *FACTOR_MEASURE_COLUMNS,
)

CROSS_TAB_COLUMNS = (
    *MART_LINEAGE_COLUMNS,
    "silver_maternal_snapshot_id",
    "pair_contract_version",
    "analysis_kind",
    "data_year",
    "cohort_id",
    "pair_name",
    "left_factor_name",
    "left_factor_type",
    "left_source_variable",
    "left_value",
    "left_status",
    "is_left_eligible",
    "right_factor_name",
    "right_factor_type",
    "right_source_variable",
    "right_value",
    "right_status",
    "is_right_eligible",
    "stratum_key",
    "n_births",
    "n_preterm",
    "n_known_ga",
    "n_missing_ga",
    "n_lbw",
    "n_known_bw",
    "n_missing_bw",
    "n_pair_eligible",
    "n_pair_ineligible",
    "n_left_eligible",
    "n_left_ineligible",
    "n_left_imputed",
    "n_left_unknown",
    "n_left_not_reported",
    "n_left_not_applicable",
    "n_left_retained_ineligible_value",
    "n_right_eligible",
    "n_right_ineligible",
    "n_right_imputed",
    "n_right_unknown",
    "n_right_not_reported",
    "n_right_not_applicable",
    "n_right_retained_ineligible_value",
    "ptb_pct",
    "lbw_pct",
    "is_structural_zero",
    "cohort_approval_status",
    "suppression_policy_status",
    "suppression_threshold",
    "is_suppressed",
    "is_safe_for_public_serving",
)

BIRTH_WEIGHT_OUTCOME_COLUMNS = (
    *MART_LINEAGE_COLUMNS,
    "outcome_contract_version",
    "analysis_kind",
    "data_year",
    "cohort_id",
    "period_type",
    "period_key",
    "birth_month_key",
    "birth_month",
    "n_births",
    "n_lbw",
    "n_vlbw",
    "n_elbw",
    "n_known_bw",
    "n_missing_bw",
    "lbw_pct",
    "vlbw_pct",
    "elbw_pct",
    "is_structural_zero",
    "cohort_approval_status",
    "suppression_policy_status",
    "suppression_threshold",
    "is_suppressed",
    "is_safe_for_public_serving",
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

EXTENSION_SPECS = (
    TableSpec(
        key="mart_extended_factor_outcome",
        table="gold_test_phase3e_2021_2024_02.mart_extended_factor_outcome",
        snapshot_id=4572185368583926010,
        expected_rows=2_341,
        columns=EXTENDED_FACTOR_COLUMNS,
        output_directory="aggregates",
        output_name="mart_extended_factor_outcome.csv",
    ),
    TableSpec(
        key="mart_infant_factor_outcome",
        table="gold_test_infant_2021_2024_01.mart_infant_factor_outcome",
        snapshot_id=3583986306410369391,
        expected_rows=96,
        columns=INFANT_FACTOR_COLUMNS,
        output_directory="aggregates",
        output_name="mart_infant_factor_outcome.csv",
    ),
    TableSpec(
        key="mart_factor_cross_tab",
        table="gold_test_crosstab_2021_2024_01.mart_factor_cross_tab",
        snapshot_id=3880686487869438654,
        expected_rows=1_372,
        columns=CROSS_TAB_COLUMNS,
        output_directory="aggregates",
        output_name="mart_factor_cross_tab.csv",
    ),
    TableSpec(
        key="mart_birth_weight_outcome",
        table="gold_test_outcomes_2021_2024_01.mart_birth_weight_outcome",
        snapshot_id=3458737697412989114,
        expected_rows=156,
        columns=BIRTH_WEIGHT_OUTCOME_COLUMNS,
        output_directory="aggregates",
        output_name="mart_birth_weight_outcome.csv",
    ),
)

EXTENSION_EVIDENCE = (
    {
        "phase": "3E",
        "source": Path(
            r"C:\Users\Asus\AppData\Local\Temp\opencode"
            r"\gold_phase3e_2021_2024_final_03\inputs.json"
        ),
        "output": "phase3e-acceptance.json",
        "schema": "gold_test_phase3e_2021_2024_02",
        "model": "mart_extended_factor_outcome",
        "snapshot_id": 4572185368583926010,
        "row_count": 2_341,
    },
    {
        "phase": "3F",
        "source": Path(
            r"C:\Users\Asus\AppData\Local\Temp\opencode"
            r"\gold_infant_2021_2024_01\inputs.json"
        ),
        "output": "phase3f-acceptance.json",
        "schema": "gold_test_infant_2021_2024_01",
        "model": "mart_infant_factor_outcome",
        "snapshot_id": 3583986306410369391,
        "row_count": 96,
    },
    {
        "phase": "3H",
        "source": Path(
            r"C:\Users\Asus\AppData\Local\Temp\opencode"
            r"\gold_phase3h_2021_2024_validation_01\inputs.json"
        ),
        "output": "phase3h-acceptance.json",
        "schema": "gold_test_crosstab_2021_2024_01",
        "model": "mart_factor_cross_tab",
        "snapshot_id": 3880686487869438654,
        "row_count": 1_372,
    },
    {
        "phase": "3I",
        "source": Path(
            r"C:\Users\Asus\AppData\Local\Temp\opencode"
            r"\gold_phase3i_2021_2024_validation_03\inputs.json"
        ),
        "output": "phase3i-acceptance.json",
        "schema": "gold_test_outcomes_2021_2024_01",
        "model": "mart_birth_weight_outcome",
        "snapshot_id": 3458737697412989114,
        "row_count": 156,
    },
)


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
    if scope == "extensions":
        return EXTENSION_SPECS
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


def load_r2_statistical_authorization(
    release_manifest_path: Path, approval_path: Path
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    release_bytes = release_manifest_path.read_bytes()
    release = json.loads(release_bytes)
    approval = json.loads(approval_path.read_text(encoding="utf-8"))
    release_sha = hashlib.sha256(release_bytes).hexdigest()
    products = {
        item.get("product_id"): item
        for item in release.get("products", [])
        if isinstance(item, dict)
    }
    product = products.get(R2_STAT_PRODUCT_ID)
    scope = approval.get("scope", {})
    distribution = approval.get("distribution", {})
    if (
        release.get("release_id") != R2_RELEASE_ID
        or release.get("status") != "PREPARED_UNPUBLISHED"
        or not isinstance(product, dict)
        or product.get("snapshot_id") != R2_STAT_SNAPSHOT_ID
        or product.get("rows") != sum(count for _, count in R2_STAT_YEAR_COUNTS)
        or product.get("contract") != R2_STAT_CONTRACT
        or product.get("privacy_class") != "M5_RESTRICTED_RECORD_LEVEL"
        or product.get("export_policy") != "PENDING_AUTHORIZATION"
    ):
        raise ExportError("R2 statistical release contract mismatch.")
    if (
        approval.get("status") != "APPROVED"
        or approval.get("approver", {}).get("role") != "data_owner"
        or not approval.get("approver", {}).get("identity")
        or scope.get("release_id") != R2_RELEASE_ID
        or scope.get("release_manifest_sha256") != release_sha
        or scope.get("product_id") != R2_STAT_PRODUCT_ID
        or scope.get("snapshot_id") != R2_STAT_SNAPSHOT_ID
        or scope.get("contract") != R2_STAT_CONTRACT
        or scope.get("recipient") != "Member 5"
        or scope.get("purpose") != "internal academic statistical analysis"
        or scope.get("allowed_years") != [2021, 2022, 2023, 2024]
        or scope.get("allowed_output") != "local_restricted_package_only"
        or distribution.get("local_package_creation") != "APPROVED"
        or distribution.get("google_drive_restricted") != "NOT_APPROVED"
        or distribution.get("external_upload") != "NOT_APPROVED"
        or distribution.get("public_link") != "PROHIBITED"
    ):
        raise ExportError("Scoped data-owner authorization is missing or does not match R2.")
    return release, product, approval


def r2_statistical_spec(product: dict[str, Any]) -> TableSpec:
    return TableSpec(
        key="r2_stat_birth_analysis",
        table="gold_test_stat_2021_2024_030_01.stat_birth_analysis",
        snapshot_id=R2_STAT_SNAPSHOT_ID,
        expected_rows=sum(count for _, count in R2_STAT_YEAR_COUNTS),
        columns=tuple(column["name"] for column in product["schema"]),
        output_directory="",
        output_name="stat_birth_analysis",
        format="parquet",
        year_counts=R2_STAT_YEAR_COUNTS,
    )


def write_r2_statistical_support_files(
    output_root: Path,
    manifest: dict[str, Any],
    approval: dict[str, Any],
) -> None:
    readme = f"""# Gold Release R2 statistical package - Member 5

Status: restricted local package for internal academic statistical analysis only.

- Release: `{R2_RELEASE_ID}`
- Product: `{R2_STAT_PRODUCT_ID}`
- Snapshot: `{R2_STAT_SNAPSHOT_ID}`
- Contract: `{R2_STAT_CONTRACT}`
- Recipient: Member 5
- Approver: {approval['approver']['identity']} (data owner)
- Years: 2021-2024 only; no 2025 data
- Format: Parquet with Zstandard compression; source schema/types/nulls/statuses/lineage preserved

## Restrictions

Record-level NCHS public-use data. Internal authorized use only. Re-identification and linkage to identifiable data are prohibited. Google Drive distribution, external upload, public links, publication and public serving are not approved by this authorization. Do not use this package as a prediction-ready feature set.

## Modelling limitations

`prediction_ready` remains false; prediction timing and split policy remain open. `data_year` is not a feature timestamp. Define index time, horizon, estimand, missingness and a feature allowlist before modelling. Avoid leakage from gestational age, birth weight, outcome masks/status/methods and post-outcome fields. The 2024 data has already been used for EDA and is not a blind holdout.

Verify `SHA256SUMS` before use. `manifest.json` contains the exact source schema, annual row counts, file sizes and checksums.
"""
    readme_path = output_root / "README.md"
    with readme_path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(readme)
    manifest_path = output_root / "manifest.json"
    write_manifest(manifest_path, manifest)
    checksum_paths = sorted(Path(path) for path in manifest["files"])
    checksum_paths.extend([Path("README.md"), Path("manifest.json")])
    lines = [
        f"{sha256_file(output_root / path)}  {str(path).replace(chr(92), '/')}"
        for path in checksum_paths
    ]
    with (output_root / "SHA256SUMS").open("x", encoding="ascii", newline="\n") as stream:
        stream.write("\n".join(lines) + "\n")


def validate_r2_statistical_package(output_root: Path) -> dict[str, Any]:
    import pyarrow.parquet as parquet

    manifest = json.loads((output_root / "manifest.json").read_text(encoding="utf-8"))
    if (
        manifest.get("status") != "COMPLETE_RESTRICTED_LOCAL"
        or manifest.get("release_id") != R2_RELEASE_ID
        or manifest.get("product_id") != R2_STAT_PRODUCT_ID
        or len(manifest.get("files", {})) != 4
    ):
        raise ExportError("R2 statistical package manifest contract mismatch.")
    expected_names = {
        f"stat_birth_analysis_{year}.parquet" for year, _ in R2_STAT_YEAR_COUNTS
    }
    if set(manifest["files"]) != expected_names:
        raise ExportError("R2 statistical package file set mismatch.")
    total_rows = 0
    total_size = 0
    for relative, entry in manifest["files"].items():
        path = output_root / relative
        parquet_file = parquet.ParquetFile(path)
        if (
            parquet_file.metadata.num_rows != entry["row_count"]
            or parquet_file.schema_arrow.names != entry["columns"]
            or path.stat().st_size != entry["size_bytes"]
            or sha256_file(path) != entry["sha256"]
        ):
            raise ExportError(f"R2 statistical file validation failed: {relative}.")
        compressions = {
            parquet_file.metadata.row_group(group).column(column).compression
            for group in range(parquet_file.metadata.num_row_groups)
            for column in range(parquet_file.metadata.num_columns)
        }
        if compressions != {"ZSTD"}:
            raise ExportError(f"Unexpected Parquet compression: {relative}.")
        total_rows += entry["row_count"]
        total_size += entry["size_bytes"]
    checksum_lines = (output_root / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    if len(checksum_lines) != 6:
        raise ExportError("SHA256SUMS must cover four Parquet files, README and manifest.")
    for line in checksum_lines:
        digest, relative = line.split("  ", 1)
        if sha256_file(output_root / relative) != digest:
            raise ExportError(f"Package checksum mismatch: {relative}.")
    if total_rows != 14_681_046:
        raise ExportError("R2 statistical total row count mismatch.")
    return {
        "status": "PASS",
        "files": 4,
        "rows": total_rows,
        "size_bytes": total_size,
        "checksums": 6,
        "compression": "ZSTD",
    }


def export_r2_statistical_package(
    release_manifest_path: Path, approval_path: Path, output_root: Path
) -> dict[str, Any]:
    global OUTPUT_ROOT

    if output_root.exists():
        raise ExportError(f"R2 statistical package already exists: {output_root}")
    release, product, approval = load_r2_statistical_authorization(
        release_manifest_path, approval_path
    )
    spec = r2_statistical_spec(product)
    config = trino_configuration()
    connection = connect_trino(config)
    try:
        validated = validate_source(connection, spec)
        release_schema = [
            {"name": column["name"], "trino_type": column["type"]}
            for column in product["schema"]
        ]
        if validated["columns"] != release_schema:
            raise ExportError("Live R2 statistical schema differs from the release manifest.")
        observed_years = {
            int(year): int(count) for year, count in validated["year_counts"].items()
        }
        if observed_years != dict(R2_STAT_YEAR_COUNTS):
            raise ExportError("R2 statistical annual source counts changed.")
        output_root.mkdir(exist_ok=False)
        OUTPUT_ROOT = output_root
        manifest_path = output_root / "manifest.json"
        manifest = {
            "manifest_version": "1.0.0",
            "package_id": "gold_release_030_r2_statistics",
            "status": "EXPORTING_RESTRICTED_LOCAL",
            "created_at_utc": utc_now(),
            "release_id": R2_RELEASE_ID,
            "release_manifest_sha256": sha256_file(release_manifest_path),
            "product_id": R2_STAT_PRODUCT_ID,
            "source_table": spec.qualified_name,
            "snapshot_id": R2_STAT_SNAPSHOT_ID,
            "contract": R2_STAT_CONTRACT,
            "recipient": "Member 5",
            "purpose": "internal academic statistical analysis",
            "privacy_class": "M5_RESTRICTED_RECORD_LEVEL",
            "distribution": "LOCAL_ONLY_GOOGLE_DRIVE_NOT_APPROVED",
            "publication_activated": False,
            "public_serving_approved": False,
            "prediction_ready": False,
            "authorization": {
                "approval_id": approval["approval_id"],
                "approval_sha256": sha256_file(approval_path),
                "approver_identity": approval["approver"]["identity"],
                "approver_role": approval["approver"]["role"],
                "approved_at_utc": approval["approved_at_utc"],
            },
            "source_schema": validated["columns"],
            "annual_row_counts": observed_years,
            "total_rows": spec.expected_rows,
            "compression": "zstd",
            "files": {},
        }
        write_manifest(manifest_path, manifest)
        for year, expected_rows in R2_STAT_YEAR_COUNTS:
            add_verified_file(
                connection,
                manifest,
                manifest_path,
                spec,
                year,
                expected_rows,
                f"stat_birth_analysis_{year}.parquet",
                validated["columns"],
            )
        manifest["status"] = "COMPLETE_RESTRICTED_LOCAL"
        manifest["completed_at_utc"] = utc_now()
        manifest["total_size_bytes"] = sum(
            entry["size_bytes"] for entry in manifest["files"].values()
        )
        write_r2_statistical_support_files(output_root, manifest, approval)
    finally:
        connection.close()
    return validate_r2_statistical_package(output_root)


def copy_file_exclusive(source: Path, target: Path) -> None:
    if not source.is_file():
        raise ExportError(f"Required source artifact is unavailable: {source.name}.")
    if target.exists():
        raise ExportError(f"Refusing to overwrite existing handoff file: {target.name}.")
    target.parent.mkdir(parents=True, exist_ok=True)
    temp_path = target.with_name(f".{target.name}.tmp.{uuid.uuid4().hex}")
    try:
        with source.open("rb") as source_handle, temp_path.open("xb") as target_handle:
            shutil.copyfileobj(source_handle, target_handle, length=1024 * 1024)
        os.rename(temp_path, target)
    except FileExistsError:
        raise ExportError(f"Handoff file appeared during copy: {target.name}.") from None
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
    mode.add_argument(
        "--extensions-only",
        action="store_true",
        help="export the four Gold extension aggregate CSV snapshots to the extension package",
    )
    mode.add_argument(
        "--finalize-extensions",
        action="store_true",
        help="archive acceptance evidence and install the consolidated extension README",
    )
    mode.add_argument(
        "--r2-internal",
        action="store_true",
        help="export consolidated unpublished r2 through transform.jobs.gold_release_r2",
    )
    mode.add_argument(
        "--r2-statistics",
        action="store_true",
        help="export the scoped R2 Member 5 statistical Parquet package",
    )
    parser.add_argument("--r2-release-manifest", type=Path)
    parser.add_argument("--r2-output-root", type=Path)
    parser.add_argument("--r2-approval", type=Path)
    return parser


def finalize_extensions() -> int:
    manifest_path = EXTENSION_OUTPUT_ROOT / "manifest.json"
    try:
        manifest = load_manifest(manifest_path)
        if manifest.get("status") != "complete" or manifest.get("scope") != "extensions":
            raise ExportError("A complete extension export manifest is required before finalization.")
        if sum(
            entry.get("row_count", 0)
            for entry in manifest["files"].values()
            if isinstance(entry, dict)
        ) != 3_965:
            raise ExportError("Extension manifest total row count is not 3965.")
        for spec in EXTENSION_SPECS:
            filename = spec.output_name
            relative_path = relative_output_path(spec, filename)
            entry = manifest["files"].get(relative_path)
            if not isinstance(entry, dict):
                raise ExportError(f"Missing extension export manifest entry: {relative_path}.")
            schema = expected_columns_by_spec(manifest["source_validation"], spec)
            validate_existing_export(
                EXTENSION_OUTPUT_ROOT / relative_path,
                entry,
                spec,
                spec.expected_rows,
                spec.format,
                schema,
            )

        readme_target = EXTENSION_OUTPUT_ROOT / "README.md"
        evidence_directory = EXTENSION_OUTPUT_ROOT / "evidence"
        evidence_manifest_path = evidence_directory / "manifest.json"
        if readme_target.exists() or evidence_directory.exists():
            raise ExportError("README or evidence archive already exists; refusing to overwrite.")

        validated_evidence = []
        for spec in EXTENSION_EVIDENCE:
            source = spec["source"]
            try:
                evidence = json.loads(source.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                raise ExportError(f"Acceptance evidence is unreadable for Phase {spec['phase']}.") from None
            snapshots = evidence.get("candidate_snapshots_after", {}).get(spec["model"])
            if (
                evidence.get("state") != "candidate_validated_not_published"
                or evidence.get("variables", {}).get("mart_schema") != spec["schema"]
                or evidence.get("counts", {}).get(spec["model"]) != spec["row_count"]
                or snapshots != [[spec["snapshot_id"]]]
            ):
                raise ExportError(f"Acceptance evidence contract mismatch for Phase {spec['phase']}.")
            validated_evidence.append(spec)

        copy_file_exclusive(EXTENSION_README_SOURCE, readme_target)
        archived = []
        for spec in validated_evidence:
            target = evidence_directory / spec["output"]
            copy_file_exclusive(spec["source"], target)
            archived.append(
                {
                    "phase": spec["phase"],
                    "file": f"evidence/{spec['output']}",
                    "source_file": str(spec["source"]),
                    "candidate_schema": spec["schema"],
                    "model": spec["model"],
                    "snapshot_id": spec["snapshot_id"],
                    "row_count": spec["row_count"],
                    "size_bytes": target.stat().st_size,
                    "sha256": sha256_file(target),
                }
            )
        write_manifest(
            evidence_manifest_path,
            {
                "manifest_version": 1,
                "status": "complete",
                "archived_at": utc_now(),
                "artifacts": archived,
            },
        )
        print(f"Extension handoff finalized: {EXTENSION_OUTPUT_ROOT}")
        return 0
    except ExportError as exc:
        print(f"Extension finalization blocked: {exc}", file=sys.stderr)
        return 1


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
    global OUTPUT_ROOT
    if args.r2_statistics:
        if (
            args.r2_release_manifest is None
            or args.r2_approval is None
            or args.r2_output_root is None
        ):
            print(
                "Export blocked: R2 statistics requires manifest, approval and output root.",
                file=sys.stderr,
            )
            return 2
        try:
            result = export_r2_statistical_package(
                args.r2_release_manifest, args.r2_approval, args.r2_output_root
            )
        except Exception as exc:
            print(f"R2 statistics blocked: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result, sort_keys=True))
        return 0
    if args.r2_internal:
        if args.r2_release_manifest is None or args.r2_output_root is None:
            print(
                "Export blocked: --r2-release-manifest and --r2-output-root are required.",
                file=sys.stderr,
            )
            return 2
        repository_root = str(Path(__file__).resolve().parents[5])
        if repository_root not in sys.path:
            sys.path.insert(0, repository_root)
        from transform.jobs.gold_release_r2 import export_internal_package

        try:
            package = export_internal_package(args.r2_release_manifest, args.r2_output_root)
        except Exception as exc:
            print(f"R2 export blocked: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        print(f"R2 internal handoff complete: {package}")
        return 0
    if args.finalize_extensions:
        return finalize_extensions()
    if args.dry_run:
        scope = "all"
    elif args.aggregates_only:
        scope = "aggregates"
    elif args.statistics_only:
        scope = "statistics"
    elif args.extensions_only:
        scope = "extensions"
        OUTPUT_ROOT = EXTENSION_OUTPUT_ROOT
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
    if scope != "extensions":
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
            "package_kind": "gold_extensions" if scope == "extensions" else "gold_handoff",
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
