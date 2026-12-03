"""WHO Global Health Observatory (OData API) -> bronze.who_gho__*.

Tables (one partition per extraction version = DAG logical date):
  who_gho__observations  LBW_PREVALENCE, PRETERMBIRTH_RATE, PRETERMBIRTH_NUMBER (one row = one
                         observation as returned by /api/<IndicatorCode>)
  who_gho__countries     /api/DIMENSION/COUNTRY/DimensionValues (code -> name, WHO region)
  who_gho__indicators    /api/Indicator (indicator catalog)

JSON is parsed with numbers kept as their original text (no float round-trip); JSON null -> NULL.
The base URL is configurable (WHO_GHO_BASE) because WHO announced the OData API will be replaced.
Docs for the Silver team: docs/sources/who_gho.md
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from common.config import Settings
from common.ingestion_log import DqResult, utcnow, write_dq_results
from common.spark import get_spark
from ingestion import framework
from ingestion.jsonapi import Part, columns_for, read_json, rows_for, write_parts
from quality.bronze_dq import Check, python_check, raise_on_errors, run_gx_checks

SOURCE = "who_gho"
INDICATORS = ("LBW_PREVALENCE", "PRETERMBIRTH_RATE", "PRETERMBIRTH_NUMBER")

OBSERVATION_FIELDS: tuple[str, ...] = (
    "Id", "IndicatorCode", "SpatialDimType", "SpatialDim", "ParentLocationCode", "TimeDimType",
    "ParentLocation", "Dim1Type", "Dim1", "TimeDim", "Dim2Type", "Dim2", "Dim3Type", "Dim3",
    "DataSourceDimType", "DataSourceDim", "Value", "NumericValue", "Low", "High", "Comments",
    "Date", "TimeDimensionValue", "TimeDimensionBegin", "TimeDimensionEnd",
)  # fmt: skip
COUNTRY_FIELDS = ("Code", "Title", "Dimension", "ParentDimension", "ParentCode", "ParentTitle")
INDICATOR_FIELDS = ("IndicatorCode", "IndicatorName", "Language")


@dataclass(frozen=True)
class Dataset:
    name: str  # raw-files dataset folder
    path: str  # API path after the base URL
    table: str
    fields: tuple[str, ...]
    comment: str


def _obs(code: str) -> Dataset:
    return Dataset(
        code.lower(),
        code,
        "who_gho__observations",
        OBSERVATION_FIELDS,
        "WHO GHO observations for LBW_PREVALENCE, PRETERMBIRTH_RATE, PRETERMBIRTH_NUMBER. "
        "One row = one observation (indicator x location x year x dimensions) of one "
        "extraction. Docs: docs/sources/who_gho.md",
    )


DATASETS: dict[str, Dataset] = {code: _obs(code) for code in INDICATORS} | {
    "COUNTRY": Dataset(
        "dimension_country",
        "DIMENSION/COUNTRY/DimensionValues",
        "who_gho__countries",
        COUNTRY_FIELDS,
        "WHO GHO COUNTRY dimension: ISO3 code, name, WHO region. Docs: docs/sources/who_gho.md",
    ),
    "INDICATOR": Dataset(
        "indicator",
        "Indicator",
        "who_gho__indicators",
        INDICATOR_FIELDS,
        "WHO GHO indicator catalog (code, name). Docs: docs/sources/who_gho.md",
    ),
}
TABLE_GROUPS: dict[str, tuple[str, ...]] = {
    "who_gho__observations": INDICATORS,
    "who_gho__countries": ("COUNTRY",),
    "who_gho__indicators": ("INDICATOR",),
}


def base_url() -> str:
    return os.environ.get("WHO_GHO_BASE", "https://ghoapi.azureedge.net/api").rstrip("/")


def read_odata(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Parse an OData response keeping numbers as their original text."""
    doc = read_json(path)
    return doc, doc["value"]


def count_rows(path: Path) -> int:
    return len(read_odata(path)[1])


# ---- pipeline steps (called by orchestration/dags/who_gho_bronze.py) ------------------------


def extract(version: str) -> dict[str, dict]:
    settings = Settings.from_env()
    manifests = {}
    for key, ds in DATASETS.items():
        manifest = framework.store_raw_from_url(
            settings,
            source=SOURCE,
            dataset=ds.name,
            version=version,
            url=f"{base_url()}/{ds.path}",
            file_name=f"{ds.name}.json",
            count_rows=count_rows,
            extra={"api_path": ds.path},
        )
        manifests[key] = manifest.to_dict()
    return manifests


def raw_checks(
    doc: dict[str, Any],
    records: list[dict[str, Any]],
    ds: Dataset,
    manifest: framework.RawManifest,
    sha256: str,
    *,
    batch_id: str,
) -> list[DqResult]:
    common = {"batch_id": batch_id, "table": ds.table, "source_version": manifest.version}
    keysets = {tuple(r) for r in records}
    return [
        python_check(**common, name=f"{ds.name}:raw_sha256_matches_manifest", severity="error",
                     success=sha256 == manifest.sha256, observed=sha256, expected=manifest.sha256),
        python_check(**common, name=f"{ds.name}:no_pagination", severity="error",
                     success="@odata.nextLink" not in doc,
                     observed=sorted(doc), expected="no @odata.nextLink (complete response)"),
        python_check(**common, name=f"{ds.name}:fields_match_layout", severity="error",
                     success=all(set(k) == set(ds.fields) for k in keysets),
                     observed=sorted({f for k in keysets for f in k}), expected=list(ds.fields)),
    ]  # fmt: skip


def load(manifests: dict[str, dict], table: str, run_id: str = "") -> dict:
    """Load every dataset of ``table`` in ONE write (the version partition is overwritten)."""
    settings = Settings.from_env()
    keys = TABLE_GROUPS[table]
    parsed = [(DATASETS[k], framework.RawManifest.from_dict(manifests[k])) for k in keys]
    version = parsed[0][1].version
    batch_id = framework.new_batch_id(SOURCE, version)
    started_at: datetime = utcnow()
    spark = get_spark(settings)
    checks: list[DqResult] = []
    parts: list[Part] = []
    with tempfile.TemporaryDirectory(prefix="who-") as tmp:
        for ds, manifest in parsed:
            path, sha256 = framework.fetch_raw(settings, manifest, Path(tmp))
            doc, records = read_odata(path)
            checks += raw_checks(doc, records, ds, manifest, sha256, batch_id=batch_id)
            parts.append(Part(manifest, rows_for(records, ds.fields)))
    write_dq_results(spark, settings, checks)
    raise_on_errors(checks)

    ds = parsed[0][0]
    rows_loaded, loaded = write_parts(
        spark,
        settings,
        table=table,
        comment=ds.comment,
        columns=columns_for(ds.fields),
        parts=parts,
        batch_id=batch_id,
    )
    write_dq_results(spark, settings, loaded)
    raise_on_errors(loaded)
    sources = [p.manifest for p in parts]
    for manifest in sources:
        framework.log_ingestion(
            spark,
            settings,
            manifest=manifest,
            table=table,
            batch_id=batch_id,
            rows_loaded=rows_loaded,
            status="loaded",
            started_at=started_at,
            run_id=run_id,
            message=f"table rows for version (all {len(sources)} file(s)): {rows_loaded}",
        )
    return {
        "batch_id": batch_id,
        "table": table,
        "version": version,
        "rows_loaded": rows_loaded,
        "rows_in_source": sum(m.rows for m in sources),
    }


def gx_checks(table: str, rows: int) -> list[Check]:
    """Trino exposes column names in lower case."""
    checks = [
        Check("row_count_equals_raw_files", "error", "ExpectTableRowCountToEqual",
              {"value": rows}, str(rows)),
    ]  # fmt: skip
    if table == "who_gho__observations":
        checks += [
            Check("id_unique", "error", "ExpectColumnValuesToBeUnique", {"column": "id"},
                  "unique"),
            Check("indicator_codes", "error", "ExpectColumnValuesToBeInSet",
                  {"column": "indicatorcode", "value_set": list(INDICATORS)}, str(INDICATORS)),
            Check("numeric_value_decimal", "warning", "ExpectColumnValuesToMatchRegex",
                  {"column": "numericvalue", "regex": r"^-?[0-9]+(\.[0-9]+)?([eE]-?[0-9]+)?$"},
                  "decimal number"),
            Check("time_dim_year", "warning", "ExpectColumnValuesToMatchRegex",
                  {"column": "timedim", "regex": r"^[0-9]{4}$"}, "YYYY"),
            Check("vietnam_present", "warning", "ExpectColumnDistinctValuesToContainSet",
                  {"column": "spatialdim", "value_set": ["VNM"]}, "VNM present"),
        ]  # fmt: skip
    else:
        key = "code" if table == "who_gho__countries" else "indicatorcode"
        checks.append(
            Check(
                f"{key}_unique", "error", "ExpectColumnValuesToBeUnique", {"column": key}, "unique"
            )
        )
    return checks


def validate(load_result: dict) -> list[dict]:
    settings = Settings.from_env()
    results = run_gx_checks(
        settings,
        batch_id=load_result["batch_id"],
        table=load_result["table"],
        source_version=load_result["version"],
        checks=gx_checks(load_result["table"], int(load_result["rows_in_source"])),
    )
    write_dq_results(get_spark(settings), settings, results)
    raise_on_errors(results)
    return [{"check": r.check_name, "severity": r.severity, "success": r.success} for r in results]
