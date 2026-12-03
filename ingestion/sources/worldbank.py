"""World Bank WDI (API v2, JSON) -> bronze.worldbank__wdi_observations / __countries / __indicators.

Indicators: ingestion/schemas/worldbank_wdi_indicators.yaml. One raw JSON per API call
(one per indicator + country list + one metadata file per indicator), version = logical date.
A response must fit in one page (``pages == 1`` and ``len(data) == total``), otherwise the batch
fails (no partial loads). Nested JSON is flattened with ``__``.
Docs for the Silver team: docs/sources/worldbank.md
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any

import yaml

from common.config import Settings
from common.ingestion_log import DqResult, utcnow, write_dq_results
from common.spark import get_spark
from ingestion import framework
from ingestion.jsonapi import Part, columns_for, flatten, read_json, rows_for, write_parts
from quality.bronze_dq import Check, python_check, raise_on_errors, run_gx_checks

SOURCE = "worldbank"
INDICATOR_FILE = Path(__file__).resolve().parents[1] / "schemas" / "worldbank_wdi_indicators.yaml"
PER_PAGE = 20000

OBSERVATION_FIELDS: tuple[str, ...] = (
    "indicator__id", "indicator__value", "country__id", "country__value", "countryiso3code",
    "date", "value", "unit", "obs_status", "decimal",
)  # fmt: skip
COUNTRY_FIELDS: tuple[str, ...] = (
    "id", "iso2Code", "name", "region__id", "region__iso2code", "region__value",
    "adminregion__id", "adminregion__iso2code", "adminregion__value", "incomeLevel__id",
    "incomeLevel__iso2code", "incomeLevel__value", "lendingType__id", "lendingType__iso2code",
    "lendingType__value", "capitalCity", "longitude", "latitude",
)  # fmt: skip
INDICATOR_FIELDS: tuple[str, ...] = (
    "id", "name", "unit", "source__id", "source__value", "sourceNote", "sourceOrganization",
    "topics",
)  # fmt: skip


@dataclass(frozen=True)
class Table:
    name: str
    fields: tuple[str, ...]
    comment: str


TABLES: dict[str, Table] = {
    "worldbank__wdi_observations": Table(
        "worldbank__wdi_observations",
        OBSERVATION_FIELDS,
        "World Bank WDI observations for the indicators in worldbank_wdi_indicators.yaml. "
        "One row = one (indicator, country/aggregate, year) of one extraction; value NULL = "
        "no data. Docs: docs/sources/worldbank.md",
    ),
    "worldbank__countries": Table(
        "worldbank__countries",
        COUNTRY_FIELDS,
        "World Bank country list incl. aggregates (region = 'Aggregates'). "
        "Docs: docs/sources/worldbank.md",
    ),
    "worldbank__indicators": Table(
        "worldbank__indicators",
        INDICATOR_FIELDS,
        "World Bank metadata of the loaded WDI indicators (definition, source organization). "
        "Docs: docs/sources/worldbank.md",
    ),
}


@dataclass(frozen=True)
class Call:
    dataset: str  # raw-files dataset folder
    table: str
    path: str  # API path + query after the base URL


@cache
def indicators() -> tuple[str, ...]:
    data = yaml.safe_load(INDICATOR_FILE.read_text(encoding="utf-8"))
    codes = tuple(item["code"] for item in data["indicators"])
    if len(codes) != len(set(codes)):
        raise ValueError("duplicate indicator code in worldbank_wdi_indicators.yaml")
    return codes


def base_url() -> str:
    return os.environ.get("WORLDBANK_API_BASE", "https://api.worldbank.org/v2").rstrip("/")


def _slug(code: str) -> str:
    return code.lower().replace(".", "_")


def calls() -> list[Call]:
    out = [
        Call(
            f"wdi_{_slug(c)}",
            "worldbank__wdi_observations",
            f"country/all/indicator/{c}?format=json&per_page={PER_PAGE}",
        )
        for c in indicators()
    ]
    out.append(
        Call("countries", "worldbank__countries", f"country?format=json&per_page={PER_PAGE}")
    )
    out += [
        Call(f"indicator_{_slug(c)}", "worldbank__indicators", f"indicator/{c}?format=json")
        for c in indicators()
    ]
    return out


def parse(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """WB v2 response: ``[meta, records]`` (records is null when there is no data)."""
    doc = read_json(path)
    if not isinstance(doc, list) or not doc or "message" in doc[0]:
        raise ValueError(f"unexpected World Bank response: {str(doc)[:300]}")
    meta = doc[0]
    records = doc[1] if len(doc) > 1 and doc[1] else []
    return meta, [flatten(r) for r in records]


def count_rows(path: Path) -> int:
    return len(parse(path)[1])


# ---- pipeline steps (called by orchestration/dags/worldbank_bronze.py) ----------------------


def extract(version: str) -> dict[str, dict]:
    settings = Settings.from_env()
    manifests = {}
    for call in calls():
        manifest = framework.store_raw_from_url(
            settings,
            source=SOURCE,
            dataset=call.dataset,
            version=version,
            url=f"{base_url()}/{call.path}",
            file_name=f"{call.dataset}.json",
            count_rows=count_rows,
            extra={"table": call.table},
        )
        manifests[call.dataset] = manifest.to_dict()
    return manifests


def raw_checks(
    meta: dict[str, Any],
    records: list[dict[str, Any]],
    table: Table,
    manifest: framework.RawManifest,
    sha256: str,
    *,
    batch_id: str,
) -> list[DqResult]:
    common = {"batch_id": batch_id, "table": table.name, "source_version": manifest.version}
    name = manifest.dataset
    keys = {k for r in records for k in r}
    return [
        python_check(**common, name=f"{name}:raw_sha256_matches_manifest", severity="error",
                     success=sha256 == manifest.sha256, observed=sha256, expected=manifest.sha256),
        python_check(**common, name=f"{name}:single_complete_page", severity="error",
                     success=str(meta.get("pages")) in {"0", "1"}
                     and len(records) == int(meta.get("total", -1)),
                     observed=f"pages={meta.get('pages')} rows={len(records)}",
                     expected=f"pages=1 rows=total={meta.get('total')}"),
        python_check(**common, name=f"{name}:fields_match_layout", severity="error",
                     success=keys <= set(table.fields), observed=sorted(keys),
                     expected=list(table.fields)),
    ]  # fmt: skip


def load(manifests: dict[str, dict], table_name: str, run_id: str = "") -> dict:
    """Load every raw file of ``table_name`` in ONE write of the version partition."""
    settings = Settings.from_env()
    table = TABLES[table_name]
    selected = [
        framework.RawManifest.from_dict(m)
        for m in manifests.values()
        if m["extra"]["table"] == table_name
    ]
    version = selected[0].version
    batch_id = framework.new_batch_id(SOURCE, version)
    started_at: datetime = utcnow()
    spark = get_spark(settings)
    checks: list[DqResult] = []
    parts: list[Part] = []
    with tempfile.TemporaryDirectory(prefix="wb-") as tmp:
        for manifest in selected:
            path, sha256 = framework.fetch_raw(settings, manifest, Path(tmp))
            meta, records = parse(path)
            checks += raw_checks(meta, records, table, manifest, sha256, batch_id=batch_id)
            parts.append(Part(manifest, rows_for(records, table.fields)))
    write_dq_results(spark, settings, checks)
    raise_on_errors(checks)

    rows_loaded, loaded = write_parts(
        spark,
        settings,
        table=table.name,
        comment=table.comment,
        columns=columns_for(table.fields),
        parts=parts,
        batch_id=batch_id,
    )
    write_dq_results(spark, settings, loaded)
    raise_on_errors(loaded)
    for manifest in selected:
        framework.log_ingestion(
            spark,
            settings,
            manifest=manifest,
            table=table.name,
            batch_id=batch_id,
            rows_loaded=rows_loaded,
            status="loaded",
            started_at=started_at,
            run_id=run_id,
            message=f"partition rows (all {len(selected)} file(s)): {rows_loaded}",
        )
    return {
        "batch_id": batch_id,
        "table": table.name,
        "version": version,
        "rows_loaded": rows_loaded,
        "rows_in_source": sum(m.rows for m in selected),
    }


def gx_checks(table: str, rows: int) -> list[Check]:
    """Trino exposes column names in lower case."""
    checks = [
        Check("row_count_equals_raw_files", "error", "ExpectTableRowCountToEqual",
              {"value": rows}, str(rows)),
    ]  # fmt: skip
    if table == "worldbank__wdi_observations":
        checks += [
            Check("key_unique", "error", "ExpectCompoundColumnsToBeUnique",
                  {"column_list": ["indicator__id", "country__id", "date"]}, "unique"),
            Check("indicator_codes", "error", "ExpectColumnValuesToBeInSet",
                  {"column": "indicator__id", "value_set": list(indicators())},
                  "codes in worldbank_wdi_indicators.yaml"),
            Check("value_decimal", "warning", "ExpectColumnValuesToMatchRegex",
                  {"column": "value", "regex": r"^-?[0-9]+(\.[0-9]+)?([eE][-+]?[0-9]+)?$"},
                  "decimal number or NULL"),
            Check("date_year", "warning", "ExpectColumnValuesToMatchRegex",
                  {"column": "date", "regex": r"^[0-9]{4}$"}, "YYYY"),
            Check("vietnam_present", "warning", "ExpectColumnDistinctValuesToContainSet",
                  {"column": "countryiso3code", "value_set": ["VNM"]}, "VNM present"),
        ]  # fmt: skip
    else:
        checks.append(
            Check("id_unique", "error", "ExpectColumnValuesToBeUnique", {"column": "id"}, "unique")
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
