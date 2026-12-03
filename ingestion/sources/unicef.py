"""UNICEF SDMX (dataflow UNICEF,NUTRITION,1.0) -> bronze.unicef__nutrition_observations.

Docs for the Silver team: docs/sources/unicef.md
"""

from __future__ import annotations

import csv
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path

from common.config import Settings
from common.iceberg import SourceColumn
from common.ingestion_log import utcnow, write_dq_results
from common.spark import get_spark
from ingestion import framework
from quality.bronze_dq import Check, python_check, raise_on_errors, run_gx_checks

SOURCE = "unicef"
DATASET = "nutrition"
TABLE = "unicef__nutrition_observations"
DATAFLOW = "UNICEF,NUTRITION,1.0"
INDICATORS = ("NT_BW_LBW",)  # NT_BW_UNW has no data (verified 02/12/2026)
FILE_NAME = "unicef_nutrition_lbw.csv"
TABLE_COMMENT = (
    "UNICEF SDMX NUTRITION dataflow, low birth weight indicators, raw CSV (labels=both). "
    "One row = one observation (area x indicator x disaggregation x year). "
    "Docs: docs/sources/unicef.md"
)

# Expected raw header (labels=both). A change here means the source layout changed -> error.
EXPECTED_HEADER: tuple[str, ...] = (
    "REF_AREA", "Geographic area", "INDICATOR", "Indicator", "SEX", "Sex", "AGE", "Current age",
    "WEALTH_QUINTILE", "Wealth Quintile", "RESIDENCE", "Residence", "MATERNAL_EDU_LVL",
    "Mother's Education Level", "HEAD_OF_HOUSE", "Head of House", "REPORTING_LVL",
    "Reporting level", "INDICATOR_METADATA", "UNIT_MULTIPLIER", "Unit multiplier",
    "UNIT_MEASURE", "Unit of measure", "SOURCE_LINK", "SERIES_FOOTNOTE", "CUSTODIAN",
    "PUBLICATION_DATE", "TIME_PERIOD", "OBS_VALUE", "DATA_SOURCE_PRIORITY", "SOWC_FLAG_A",
    "SOWC flag A", "DATA_SOURCE", "OBS_STATUS", "Observation Status", "OBS_CONF",
    "Observation confidentaility", "LOWER_BOUND", "UPPER_BOUND", "STD_ERR", "WGTD_SAMPL_SIZE",
    "TIME_PERIOD_METHOD", "Time period activity related to when the data are collected",
    "COVERAGE_TIME", "FREQ_COLL", "Time interval at which the source data are collected",
    "OBS_FOOTNOTE",
)  # fmt: skip

KEY_COLUMNS = [
    "REF_AREA", "INDICATOR", "SEX", "AGE", "WEALTH_QUINTILE", "RESIDENCE",
    "MATERNAL_EDU_LVL", "HEAD_OF_HOUSE", "TIME_PERIOD",
]  # fmt: skip

_CODE_HEADER = re.compile(r"^[A-Z0-9_]+$")


def sdmx_url() -> str:
    base = os.environ.get("UNICEF_SDMX_BASE", "https://sdmx.data.unicef.org/ws/public/sdmxapi/rest")
    key = "." + "+".join(INDICATORS) + "......."
    return f"{base}/data/{DATAFLOW}/{key}?format=csv&labels=both"


def column_mapping(header: list[str] | tuple[str, ...]) -> list[SourceColumn]:
    """SDMX ``labels=both`` puts a label column right after its code column (e.g. ``SEX``,
    ``Sex``). Spark/Trino are case-insensitive, so label columns become ``<CODE>__label``;
    the original header is kept as the column comment."""
    columns: list[SourceColumn] = []
    previous_code: str | None = None
    for raw in header:
        if _CODE_HEADER.match(raw):
            columns.append(SourceColumn(raw, f"source header: {raw}"))
            previous_code = raw
        else:
            if previous_code is None:
                raise ValueError(f"label column without a preceding code column: {raw!r}")
            columns.append(SourceColumn(f"{previous_code}__label", f"source header: {raw}"))
    names = [c.name.lower() for c in columns]
    if len(names) != len(set(names)):
        raise ValueError("column names are not unique (case-insensitive)")
    return columns


def read_csv(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        rows = [row for row in reader if row]
    for i, row in enumerate(rows, start=2):
        if len(row) != len(header):
            raise ValueError(f"line {i}: {len(row)} fields, header has {len(header)}")
    return header, rows


def count_rows(path: Path) -> int:
    return len(read_csv(path)[1])


# ---- pipeline steps (called by orchestration/dags/unicef_bronze.py) -------------------------


def extract(version: str) -> dict:
    settings = Settings.from_env()
    manifest = framework.store_raw_from_url(
        settings,
        source=SOURCE,
        dataset=DATASET,
        version=version,
        url=sdmx_url(),
        file_name=FILE_NAME,
        count_rows=count_rows,
        extra={"dataflow": DATAFLOW, "indicators": list(INDICATORS)},
    )
    return manifest.to_dict()


def load(manifest_dict: dict, run_id: str = "") -> dict:
    settings = Settings.from_env()
    manifest = framework.RawManifest.from_dict(manifest_dict)
    batch_id = framework.new_batch_id(SOURCE, manifest.version)
    started_at: datetime = utcnow()
    spark = get_spark(settings)
    with tempfile.TemporaryDirectory(prefix="unicef-") as tmp:
        path, sha256 = framework.fetch_raw(settings, manifest, Path(tmp))
        header, rows = read_csv(path)
    checks = [
        python_check(
            batch_id=batch_id, table=TABLE, source_version=manifest.version,
            name="raw_sha256_matches_manifest", severity="error",
            success=sha256 == manifest.sha256, observed=sha256, expected=manifest.sha256,
        ),
        python_check(
            batch_id=batch_id, table=TABLE, source_version=manifest.version,
            name="raw_header_matches_layout", severity="error",
            success=tuple(header) == EXPECTED_HEADER, observed=header, expected=EXPECTED_HEADER,
        ),
    ]  # fmt: skip
    write_dq_results(spark, settings, checks)
    raise_on_errors(checks)

    rows_loaded = framework.load_rows(
        spark,
        settings,
        table=TABLE,
        comment=TABLE_COMMENT,
        columns=column_mapping(header),
        rows=rows,
        manifest=manifest,
        batch_id=batch_id,
    )
    framework.log_ingestion(
        spark,
        settings,
        manifest=manifest,
        table=TABLE,
        batch_id=batch_id,
        rows_loaded=rows_loaded,
        status="loaded",
        started_at=started_at,
        run_id=run_id,
    )
    return {"batch_id": batch_id, "version": manifest.version, "rows_loaded": rows_loaded,
            "rows_in_source": manifest.rows}  # fmt: skip


def validate(load_result: dict) -> list[dict]:
    settings = Settings.from_env()
    rows = int(load_result["rows_in_source"])
    # Trino exposes Iceberg column names in lower case.
    columns = [c.name.lower() for c in column_mapping(EXPECTED_HEADER)]
    key = [c.lower() for c in KEY_COLUMNS]
    checks = [
        Check("row_count_equals_raw_file", "error", "ExpectTableRowCountToEqual",
              {"value": rows}, str(rows)),
        Check("columns_present", "error", "ExpectTableColumnsToMatchSet",
              {"column_set": columns, "exact_match": False}, "all source columns",
              partition_scoped=False),
        Check("ref_area_not_null", "error", "ExpectColumnValuesToNotBeNull",
              {"column": "ref_area"}, "no nulls"),
        Check("observation_key_unique", "warning", "ExpectCompoundColumnsToBeUnique",
              {"column_list": key}, "unique"),
        Check("obs_value_numeric", "warning", "ExpectColumnValuesToMatchRegex",
              {"column": "obs_value", "regex": r"^-?[0-9]+(\.[0-9]+)?$"}, "decimal number"),
        Check("time_period_year", "warning", "ExpectColumnValuesToMatchRegex",
              {"column": "time_period", "regex": r"^[0-9]{4}$"}, "YYYY"),
    ]  # fmt: skip
    results = run_gx_checks(
        settings,
        batch_id=load_result["batch_id"],
        table=TABLE,
        source_version=load_result["version"],
        checks=checks,
    )
    write_dq_results(get_spark(settings), settings, results)
    raise_on_errors(results)
    return [{"check": r.check_name, "severity": r.severity, "success": r.success} for r in results]
