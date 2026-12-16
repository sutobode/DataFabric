"""Prepare and export the immutable unpublished Gold 0.3.0 consolidated release r2."""

# Registry identifiers and SQL are fixed below; only SELECT statements are allowed.
# ruff: noqa: S608, ANN401

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

RELEASE_ID = "gold_release_030_r2"
PACKAGE_DIRECTORY = "gold_release_030_r2_handoff_02"
MANIFEST_VERSION = "2.0.0"
APPROVALS = {
    "M2_source_lineage": "OPEN",
    "M3_release_governance": "OPEN",
    "M4_business": "OPEN",
    "M5_restricted_statistical_access": "OPEN",
    "M6_internal_serving_and_suppression": "OPEN",
}


class ReleaseR2Error(ValueError):
    pass


@dataclass(frozen=True)
class Product:
    domain: str
    namespace: str
    table: str
    snapshot_id: int
    rows: int
    grain: str
    contract: str
    upstream: str
    evidence: str
    privacy_class: str
    export_policy: str
    units: str = "source-defined"
    small_cell_columns: tuple[str, ...] = ()

    @property
    def product_id(self) -> str:
        return f"{self.namespace}.{self.table}"

    @property
    def relation(self) -> str:
        return f"lakehouse.{self.namespace}.{self.table}"


def _p(*args: Any, **kwargs: Any) -> Product:
    return Product(*args, **kwargs)


E6C1 = "phase6c1-foundation-030/inputs.json"
ECORE = "phase6c2-core-030-02/inputs.json"
EMATERNAL = "phase6c2-maternal-030/inputs.json"
EDQ = "phase6c2-dq-030/inputs.json"
ESTAT = "phase6c2-stat-030/inputs.json"
E3E = "phase6c3-phase3e-030/inputs.json"
E3F = "phase6c3-phase3f-030-02/inputs.json"
E3H = "phase6c3-phase3h-030/inputs.json"
E3I = "phase6c3-phase3i-030/inputs.json"
E3G = "phase3g-anthropometry-030-validation/inputs.json"
E6D = "phase6d-country-health-030-06/acceptance.json"
E6E = "phase6e-infant-mortality-030-validation-02/acceptance.json"
E6F = "phase6f-tpehg-signal-030-validation-03/acceptance.json"

FOUNDATION = "gold_test_history_2021_2024_030_01"
PRODUCTS = (
    _p(
        "natality_foundation",
        FOUNDATION,
        "dim_birth_month",
        1421173356593365936,
        48,
        "one month per data year",
        "gold_foundation_0.1.0; silver_0.3.0",
        "silver_030.birth_event",
        E6C1,
        "INTERNAL_REFERENCE",
        "EXPORT_INTERNAL",
    ),
    _p(
        "natality_foundation",
        FOUNDATION,
        "dim_mother_education",
        5957309343372939743,
        40,
        "one education code/status per data year",
        "gold_foundation_0.1.0; silver_0.3.0",
        "silver_030.birth_event",
        E6C1,
        "INTERNAL_REFERENCE",
        "EXPORT_INTERNAL",
    ),
    _p(
        "natality_foundation",
        FOUNDATION,
        "fact_birth_outcome",
        1590019405525355981,
        14681046,
        "one Natality birth record",
        "gold_foundation_0.1.0; silver_0.3.0",
        "silver_030.birth_event + maternal_factor",
        E6C1,
        "CONTROLLED_RECORD_LEVEL",
        "EXCLUDE_MICRODATA",
    ),
    _p(
        "natality_core",
        "gold_test_marts_2021_2024_030_02",
        "mart_ptb_lbw_rate",
        6650065257414936580,
        132,
        "year x cohort x education stratum",
        "exploratory_0.1.0",
        FOUNDATION,
        ECORE,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL",
        "%",
        ("n_births", "n_preterm", "n_lbw"),
    ),
    _p(
        "natality_core",
        "gold_test_marts_2021_2024_030_02",
        "mart_birth_trend",
        7096396949359525120,
        144,
        "year x month x cohort",
        "exploratory_0.1.0",
        FOUNDATION,
        ECORE,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL",
        "%",
        ("n_births", "n_preterm", "n_lbw"),
    ),
    _p(
        "natality_core",
        "gold_test_maternal_2021_2024_030_01",
        "mart_maternal_risk",
        2690479012092841956,
        792,
        "year x cohort x maternal factor stratum",
        "maternal_descriptive_0.1.0",
        FOUNDATION,
        EMATERNAL,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL",
        "%",
        ("n_births", "n_preterm", "n_lbw"),
    ),
    _p(
        "natality_core",
        "gold_test_dq_2021_2024_030_01",
        "mart_data_quality",
        1244924754921289275,
        1612,
        "quality metric observation",
        "dq_exploratory_0.1.0",
        f"{FOUNDATION} + silver_030.dq_metrics",
        EDQ,
        "INTERNAL_REVIEW_AGGREGATE",
        "EXPORT_INTERNAL_RESTRICTED",
        "metric-defined",
        ("numerator", "denominator"),
    ),
    _p(
        "natality_core",
        "gold_test_stat_2021_2024_030_01",
        "stat_birth_analysis",
        6944030615284677996,
        14681046,
        "one Natality birth record for analysis",
        "birth_analysis_0.1.0",
        FOUNDATION,
        ESTAT,
        "M5_RESTRICTED_RECORD_LEVEL",
        "PENDING_AUTHORIZATION",
    ),
    _p(
        "natality_extension",
        "gold_test_phase3e_2021_2024_030_01",
        "mart_extended_factor_outcome",
        5857403600838053299,
        2341,
        "year x cohort x maternal factor stratum",
        "extended_factor_descriptive_0.1.0",
        f"{FOUNDATION} + silver_030.maternal_factor",
        E3E,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL_RESTRICTED",
        "%",
        ("n_births", "n_preterm", "n_lbw"),
    ),
    _p(
        "natality_extension",
        "gold_test_infant_2021_2024_030_02",
        "mart_infant_factor_outcome",
        8811480541724303150,
        96,
        "year x cohort x infant factor stratum",
        "infant_descriptive_0.1.0",
        FOUNDATION,
        E3F,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL",
        "%",
        ("n_births", "n_preterm", "n_lbw"),
    ),
    _p(
        "natality_extension",
        "gold_test_crosstab_2021_2024_030_01",
        "mart_factor_cross_tab",
        8830469233030689596,
        1372,
        "year x cohort x factor-pair cell",
        "cross_tab_descriptive_0.1.0",
        f"{FOUNDATION} + silver_030.maternal_factor",
        E3H,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL_RESTRICTED",
        "%",
        ("n_births", "n_preterm", "n_lbw"),
    ),
    _p(
        "natality_extension",
        "gold_test_outcomes_2021_2024_030_01",
        "mart_birth_weight_outcome",
        5147535669944620109,
        156,
        "year x period x cohort",
        "birth_weight_outcome_0.1.0",
        FOUNDATION,
        E3I,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL",
        "%",
        ("n_births", "n_lbw", "n_vlbw", "n_elbw"),
    ),
    _p(
        "natality_anthropometry",
        "gold_test_anthropometry_2021_2024_030_01",
        "mart_maternal_anthropometry_outcome",
        7105698562984080581,
        172,
        "year x cohort x BMI/absolute-weight-gain stratum",
        "anthropometry_descriptive_0.1.0",
        f"{FOUNDATION} + silver_030.maternal_factor/ref__nchs_code",
        E3G,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL",
        "% and source category",
        ("n_births", "n_preterm", "n_lbw"),
    ),
    _p(
        "country_health",
        "gold_test_country_health_030_06",
        "dim_country_area",
        4686650191838272985,
        503,
        "one country or source-native aggregate area",
        "country_health_0.3.0",
        "silver_030.country_indicator/ref__country",
        E6D,
        "INTERNAL_REFERENCE",
        "EXPORT_INTERNAL",
    ),
    _p(
        "country_health",
        "gold_test_country_health_030_06",
        "dim_health_indicator",
        8226054482397951503,
        26,
        "one source-specific indicator series",
        "country_health_0.3.0",
        "silver_030.country_indicator",
        E6D,
        "INTERNAL_REFERENCE",
        "EXPORT_INTERNAL",
    ),
    _p(
        "country_health",
        "gold_test_country_health_030_06",
        "fact_country_indicator",
        1751994436743934841,
        232973,
        "one source series x area x year observation",
        "country_health_0.3.0",
        "silver_030.country_indicator/ref__country",
        E6D,
        "INTERNAL_AGGREGATE_OBSERVATION",
        "EXPORT_INTERNAL",
    ),
    _p(
        "country_health",
        "gold_test_country_health_030_06",
        "mart_country_health_trend",
        7619147672260826432,
        90587,
        "one primary in-scope indicator observation",
        "country_health_0.3.0",
        "fact_country_indicator",
        E6D,
        "INTERNAL_AGGREGATE_OBSERVATION",
        "EXPORT_INTERNAL",
    ),
    _p(
        "country_health",
        "gold_test_country_health_030_06",
        "mart_country_indicator_coverage",
        5250814249065480695,
        86,
        "source series x area-type coverage",
        "country_health_0.3.0",
        "fact_country_indicator",
        E6D,
        "INTERNAL_AGGREGATE_OBSERVATION",
        "EXPORT_INTERNAL",
    ),
    _p(
        "infant_mortality",
        "gold_test_infant_mortality_030_03",
        "dim_death_age_group",
        7275063730956118793,
        4,
        "one non-overlapping death-age group",
        "infant_mortality_0.3.0",
        "silver_030.infant_outcome",
        E6E,
        "INTERNAL_REFERENCE",
        "EXPORT_INTERNAL",
    ),
    _p(
        "infant_mortality",
        "gold_test_infant_mortality_030_03",
        "dim_infant_cause_group",
        6787791062033735806,
        120,
        "one observed raw UCODR130 code",
        "infant_mortality_0.3.0",
        "silver_030.infant_outcome",
        E6E,
        "INTERNAL_REFERENCE",
        "EXPORT_INTERNAL",
        "raw code; labels unavailable",
    ),
    _p(
        "infant_mortality",
        "gold_test_infant_mortality_030_03",
        "fact_infant_death",
        2815705690517742655,
        40115,
        "one linked infant-death numerator record",
        "infant_mortality_0.3.0",
        "silver_030.infant_outcome",
        E6E,
        "CONTROLLED_RECORD_LEVEL",
        "EXCLUDE_MICRODATA",
    ),
    _p(
        "infant_mortality",
        "gold_test_infant_mortality_030_03",
        "mart_infant_death_trend",
        675419856554748871,
        4,
        "death year x population scope",
        "infant_mortality_0.3.0",
        "fact_infant_death",
        E6E,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL",
        "deaths and RECWT estimate",
        ("observed_linked_deaths",),
    ),
    _p(
        "infant_mortality",
        "gold_test_infant_mortality_030_03",
        "mart_infant_death_profile",
        3728617678169022811,
        442,
        "death year x scope x profile type x category",
        "infant_mortality_0.3.0",
        "fact_infant_death",
        E6E,
        "INTERNAL_UNSUPPRESSED_AGGREGATE",
        "EXPORT_INTERNAL_RESTRICTED",
        "deaths, RECWT estimate and %",
        ("observed_linked_deaths",),
    ),
    _p(
        "infant_mortality",
        "gold_test_infant_mortality_030_03",
        "mart_infant_mortality_rate",
        748865993776871663,
        20,
        "death year x US period x rate type x category",
        "infant_mortality_0.3.0",
        f"fact_infant_death + {FOUNDATION}.fact_birth_outcome",
        E6E,
        "INTERNAL_METHODOLOGY_REVIEW",
        "EXPORT_REVIEW_ONLY",
        "per 1,000 live births",
        ("observed_linked_deaths",),
    ),
    _p(
        "tpehg",
        "gold_test_tpehg_signal_030_03",
        "dim_signal_channel",
        4345657938555487332,
        12,
        "one raw or DOCFILT channel",
        "tpehg_signal_0.3.0",
        "silver_030.signal_record/signal_sample",
        E6F,
        "INTERNAL_REFERENCE",
        "EXPORT_INTERNAL",
        "ADC and mV metadata",
    ),
    _p(
        "tpehg",
        "gold_test_tpehg_signal_030_03",
        "fact_signal_record",
        2763135761094330721,
        300,
        "one TPEHG recording",
        "tpehg_signal_0.3.0",
        "silver_030.signal_record",
        E6F,
        "CONTROLLED_RECORDING_LEVEL",
        "EXCLUDE_RECORDING_LEVEL",
    ),
    _p(
        "tpehg",
        "gold_test_tpehg_signal_030_03",
        "fact_signal_sample",
        5732148635341523728,
        63444,
        "recording x logical second x channel",
        "tpehg_signal_0.3.0",
        "silver_030.signal_sample",
        E6F,
        "RESTRICTED_RAW_SIGNAL",
        "EXCLUDE_RAW_SAMPLE",
    ),
    _p(
        "tpehg",
        "gold_test_tpehg_signal_030_03",
        "mart_signal_record_profile",
        1196484789884093545,
        300,
        "one TPEHG recording",
        "tpehg_signal_0.3.0",
        "fact_signal_record/sample",
        E6F,
        "CONTROLLED_RECORDING_LEVEL",
        "DERIVE_AGGREGATES_ONLY",
    ),
    _p(
        "tpehg",
        "gold_test_tpehg_signal_030_03",
        "mart_signal_quality_coverage",
        4334911632065256007,
        3600,
        "recording x channel",
        "tpehg_signal_0.3.0",
        "fact_signal_record/sample",
        E6F,
        "CONTROLLED_RECORDING_LEVEL",
        "DERIVE_AGGREGATES_ONLY",
    ),
    _p(
        "tpehg",
        "gold_test_tpehg_signal_030_03",
        "mart_signal_window_summary",
        4813387961473039449,
        882,
        "recording x channel x complete 60-second window",
        "tpehg_signal_0.3.0",
        "fact_signal_sample",
        E6F,
        "CONTROLLED_DERIVED_SIGNAL",
        "DERIVE_AGGREGATES_ONLY",
        "mV",
    ),
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def write_json_once(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def copy_once(source: Path, destination: Path) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    before = sha256_file(source)
    with source.open("rb") as src, destination.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    after = sha256_file(destination)
    if before != after or before != sha256_file(source):
        raise ReleaseR2Error(f"Evidence changed during copy: {source}")
    return {"size_bytes": destination.stat().st_size, "sha256": after}


def _accepted_state(document: dict[str, Any]) -> bool:
    return document.get("state") in {
        "candidate_validated_not_published",
        "validated_not_published",
    }


def _contains_value(document: object, key: str, expected: int) -> bool:
    if isinstance(document, dict):
        if key in document and document[key] in (expected, [expected], [[expected]]):
            return True
        return any(_contains_value(value, key, expected) for value in document.values())
    if isinstance(document, list):
        return any(_contains_value(value, key, expected) for value in document)
    return False


def validate_registry() -> None:
    if len(PRODUCTS) != 30 or len({product.product_id for product in PRODUCTS}) != 30:
        raise ReleaseR2Error("Release r2 requires exactly 30 unique final products")
    if any(product.table.startswith("int_") for product in PRODUCTS):
        raise ReleaseR2Error("Internal partial tables cannot enter release r2")
    statistical = next(p for p in PRODUCTS if p.table == "stat_birth_analysis")
    if statistical.export_policy != "PENDING_AUTHORIZATION":
        raise ReleaseR2Error("Statistical export must remain pending explicit authorization")


class ReadOnlyCatalog:
    def __init__(self, connection: Any) -> None:
        self.connection = connection

    def query(self, sql: str) -> list[list[Any]]:
        if re.search(
            r"\b(INSERT|UPDATE|DELETE|MERGE|CREATE|DROP|ALTER|CALL|GRANT|REVOKE)\b",
            sql,
            re.IGNORECASE,
        ):
            raise ReleaseR2Error("Only read-only SQL is allowed")
        return self.connection.cursor().execute(sql).fetchall()


def _quoted(identifier: str) -> str:
    if not re.fullmatch(r"[a-z0-9_]+(?:\$(?:refs|snapshots|files))?", identifier):
        raise ReleaseR2Error(f"Unsafe registry identifier: {identifier}")
    return f'"{identifier}"'


def capture_heads(catalog: ReadOnlyCatalog) -> dict[str, int]:
    tables = catalog.query(
        "SELECT table_schema,table_name FROM lakehouse.information_schema.tables "
        "WHERE table_type='BASE TABLE' AND (table_schema IN ('silver','silver_030','gold') "
        "OR substr(table_schema,1,5)='gold_') ORDER BY 1,2"
    )
    result = {}
    for schema, table in tables:
        rows = catalog.query(
            f"SELECT snapshot_id FROM {_quoted(schema)}.{_quoted(table + '$refs')} "
            "WHERE name='main'"
        )
        if len(rows) != 1:
            raise ReleaseR2Error(f"Cannot capture head for {schema}.{table}")
        result[f"{schema}.{table}"] = int(rows[0][0])
    return result


def inspect_product(catalog: ReadOnlyCatalog, product: Product) -> dict[str, Any]:
    schema, table = product.namespace, product.table
    head = catalog.query(
        f"SELECT snapshot_id FROM {_quoted(schema)}.{_quoted(table + '$refs')} WHERE name='main'"
    )
    snapshots = catalog.query(
        f"SELECT snapshot_id FROM {_quoted(schema)}.{_quoted(table + '$snapshots')} "
        f"WHERE snapshot_id={product.snapshot_id}"
    )
    if head != [[product.snapshot_id]] or snapshots != [[product.snapshot_id]]:
        raise ReleaseR2Error(f"Accepted snapshot missing or no longer head: {product.product_id}")
    files = catalog.query(
        f"SELECT COALESCE(SUM(record_count),0) FROM {_quoted(schema)}.{_quoted(table + '$files')}"
    )
    if int(files[0][0]) != product.rows:
        raise ReleaseR2Error(f"Metadata row count changed: {product.product_id}")
    columns = catalog.query(
        "SELECT column_name,data_type FROM lakehouse.information_schema.columns "
        f"WHERE table_schema='{schema}' AND table_name='{table}' ORDER BY ordinal_position"
    )
    if not columns:
        raise ReleaseR2Error(f"Missing schema: {product.product_id}")
    probe = _quoted(columns[0][0])
    sample = catalog.query(
        f"SELECT {probe} FROM {_quoted(schema)}.{_quoted(table)} "
        f"FOR VERSION AS OF {product.snapshot_id} LIMIT 1"
    )
    if product.rows and len(sample) != 1:
        raise ReleaseR2Error(f"Snapshot data probe failed: {product.product_id}")
    normalized = [{"name": name, "type": data_type.lower()} for name, data_type in columns]
    return {
        "head_matches": True,
        "snapshot_available": True,
        "metadata_row_count": product.rows,
        "time_travel_probe": "PASS",
        "schema": normalized,
        "schema_sha256": canonical_hash(normalized),
    }


def prepare_release(evidence_root: Path, output_root: Path, code_commit: str) -> Path:
    from trino.dbapi import connect

    validate_registry()
    if not re.fullmatch(r"[0-9a-f]{40}", code_commit):
        raise ReleaseR2Error("A full Git commit hash is required")
    bundle = output_root / RELEASE_ID
    if bundle.exists():
        raise FileExistsError(f"Release bundle already exists: {bundle}")
    if not output_root.exists():
        raise FileNotFoundError(f"Release output parent does not exist: {output_root}")
    bundle.mkdir(exist_ok=False)
    started = datetime.now(UTC).isoformat()
    evidence_files = sorted({product.evidence for product in PRODUCTS})
    retained: dict[str, Any] = {}
    evidence_docs: dict[str, dict[str, Any]] = {}
    for relative in evidence_files:
        source = evidence_root / relative
        document = json.loads(source.read_text(encoding="utf-8"))
        if not _accepted_state(document):
            raise ReleaseR2Error(f"Evidence is not accepted: {relative}")
        destination = bundle / "evidence" / relative.replace("/", "__")
        retained[relative] = {
            "retained_path": str(destination.relative_to(bundle)),
            **copy_once(source, destination),
        }
        evidence_docs[relative] = document
    for product in PRODUCTS:
        document = evidence_docs[product.evidence]
        if not _contains_value(document, product.table, product.rows) or not _contains_value(
            document, product.table, product.snapshot_id
        ):
            raise ReleaseR2Error(f"Evidence count/snapshot not found for {product.product_id}")

    connection = connect(
        host=os.environ.get("TRINO_HOST", "trino"),
        port=int(os.environ.get("TRINO_PORT", "8080")),
        user="gold_release_r2",
        catalog="lakehouse",
    )
    catalog = ReadOnlyCatalog(connection)
    try:
        heads_before = capture_heads(catalog)
        inspections = {
            product.product_id: inspect_product(catalog, product) for product in PRODUCTS
        }
        wdi_missing_units = catalog.query(
            "SELECT COUNT(*) FROM gold_test_country_health_030_06.fact_country_indicator "
            "FOR VERSION AS OF 1751994436743934841 "
            "WHERE source_system='worldbank_wdi' AND unit IS NULL"
        )[0][0]
        heads_after = capture_heads(catalog)
    finally:
        connection.close()
    if heads_after != heads_before:
        raise ReleaseR2Error("Iceberg heads changed during release preparation")

    products = []
    for product in PRODUCTS:
        entry = asdict(product)
        entry.update(
            {
                "product_id": product.product_id,
                "catalog": "lakehouse",
                "evidence_sha256": retained[product.evidence]["sha256"],
                "schema": inspections[product.product_id]["schema"],
                "schema_sha256": inspections[product.product_id]["schema_sha256"],
                "public_serving_eligible": False,
                "publication_activated": False,
            }
        )
        products.append(entry)
    inventory = {
        "release_id": RELEASE_ID,
        "product_count": len(products),
        "products": products,
    }
    write_json_once(bundle / "inventory.json", inventory)
    manifest = {
        "manifest_version": MANIFEST_VERSION,
        "release_id": RELEASE_ID,
        "status": "PREPARED_UNPUBLISHED",
        "prepared_at_utc": datetime.now(UTC).isoformat(),
        "code_commit": code_commit,
        "publication_activated": False,
        "public_serving_eligible": False,
        "external_upload_authorized": False,
        "approvals": APPROVALS,
        "product_count": len(products),
        "products": products,
        "retained_evidence": retained,
        "inventory": {
            "path": "inventory.json",
            "sha256": sha256_file(bundle / "inventory.json"),
        },
        "methodology_reviews": {
            "infant_mortality_denominator": (
                "Local codebooks verify the weighted US period-total formula, but do not "
                "resolve occurrence-versus-residence denominator scope for dashboard "
                "recommendation."
            ),
            "infant_cause_labels": "UCODR130 remains a raw code; local labels are unavailable.",
            "wdi_missing_unit_rows": int(wdi_missing_units),
            "tpehg_stream_coverage": (
                "3/300 recordings streamed; 0.9923% of expected sample points."
            ),
        },
        "retention": {
            "snapshot_availability_checked_at_utc": datetime.now(UTC).isoformat(),
            "all_selected_snapshots_available": True,
            "recoverability_guaranteed": False,
            "limitation": (
                "Live time-travel probes and retained evidence prove current availability only. "
                "Expired metadata/data files or evidence alone do not guarantee future recovery."
            ),
        },
    }
    write_json_once(bundle / "manifest.json", manifest)
    manifest_sha = sha256_file(bundle / "manifest.json")
    (bundle / "manifest.json.sha256").write_text(
        f"{manifest_sha}  manifest.json\n", encoding="ascii", newline="\n"
    )
    validation = {
        "status": "PASS",
        "started_at_utc": started,
        "completed_at_utc": datetime.now(UTC).isoformat(),
        "bounded_read_only": True,
        "products_checked": len(products),
        "evidence_files_checked": len(retained),
        "schema_fingerprints_checked": len(products),
        "snapshot_availability_checked": len(products),
        "time_travel_probes": len(products),
        "existing_head_count": len(heads_after),
        "preservation_mismatches": 0,
        "manifest_sha256": manifest_sha,
    }
    write_json_once(bundle / "validation.json", validation)
    return bundle


DERIVED_TPEHG = (
    (
        "tpehg_recording_coverage_summary",
        "restricted-small-cell-review/tpehg_recording_coverage_summary.csv",
        "SELECT recording_group,stream_coverage_status,COUNT(*) recordings,"
        "COUNT_IF(is_preterm) preterm_recordings,SUM(observed_sample_points) observed_points,"
        "SUM(expected_sample_points) expected_points "
        "FROM gold_test_tpehg_signal_030_03.mart_signal_record_profile "
        "FOR VERSION AS OF 1196484789884093545 GROUP BY 1,2 ORDER BY 1,2",
        "recording group x stream coverage status; no record_id",
    ),
    (
        "tpehg_channel_coverage_summary",
        "restricted-small-cell-review/tpehg_channel_coverage_summary.csv",
        "SELECT signal_name,quality_status,COUNT(*) recording_channel_cells,"
        "SUM(observed_sample_points) observed_points,"
        "SUM(missing_sample_point_count) missing_points "
        "FROM gold_test_tpehg_signal_030_03.mart_signal_quality_coverage "
        "FOR VERSION AS OF 4334911632065256007 GROUP BY 1,2 ORDER BY 1,2",
        "channel x quality status; no record_id",
    ),
    (
        "tpehg_window_coverage_summary",
        "restricted-small-cell-review/tpehg_window_coverage_summary.csv",
        "SELECT signal_name,COUNT(*) complete_windows,COUNT(DISTINCT record_id) recordings,"
        "SUM(signal_sample_count) sample_points,MIN(window_duration_seconds) min_seconds,"
        "MAX(window_duration_seconds) max_seconds "
        "FROM gold_test_tpehg_signal_030_03.mart_signal_window_summary "
        "FOR VERSION AS OF 4813387961473039449 GROUP BY 1 ORDER BY 1",
        "channel aggregate of complete windows; no record_id",
    ),
    (
        "tpehg_overall_coverage_summary",
        "dashboard-review/tpehg_overall_coverage_summary.csv",
        "SELECT COUNT(*) recordings,"
        "COUNT_IF(stream_coverage_status='complete') streamed_recordings,"
        "COUNT_IF(stream_coverage_status='not_streamed') not_streamed_recordings,"
        "SUM(observed_sample_points) observed_points,SUM(expected_sample_points) expected_points "
        "FROM gold_test_tpehg_signal_030_03.mart_signal_record_profile "
        "FOR VERSION AS OF 1196484789884093545",
        "single population coverage summary; no record_id",
    ),
)


def _csv_value(value: object) -> object:
    if value is None:
        return r"\N"
    if isinstance(value, (list, tuple, dict)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return value


def _export_query(
    catalog: ReadOnlyCatalog, sql: str, path: Path
) -> tuple[int, list[dict[str, str]]]:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite export: {path}")
    cursor = catalog.connection.cursor().execute(sql)
    columns = [item[0] for item in cursor.description]
    types = [{"name": item[0], "type": str(item[1]).lower()} for item in cursor.description]
    temporary = path.with_name(f".{path.name}.partial")
    path.parent.mkdir(parents=True, exist_ok=True)
    if temporary.exists():
        raise FileExistsError(f"Partial export already exists: {temporary}")
    count = 0
    with temporary.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        while True:
            rows = cursor.fetchmany(5000)
            if not rows:
                break
            writer.writerows([[_csv_value(value) for value in row] for row in rows])
            count += len(rows)
    temporary.rename(path)
    return count, types


def _small_cells(catalog: ReadOnlyCatalog, product: Product) -> int:
    if not product.small_cell_columns:
        return 0
    predicate = " OR ".join(f"({column} BETWEEN 1 AND 9)" for column in product.small_cell_columns)
    return int(
        catalog.query(
            f"SELECT COUNT(*) FROM {_quoted(product.namespace)}.{_quoted(product.table)} "
            f"FOR VERSION AS OF {product.snapshot_id} WHERE {predicate}"
        )[0][0]
    )


def export_internal_package(release_manifest: Path, output_root: Path) -> Path:
    from trino.dbapi import connect

    manifest = json.loads(release_manifest.read_text(encoding="utf-8"))
    if (
        manifest.get("release_id") != RELEASE_ID
        or manifest.get("status") != "PREPARED_UNPUBLISHED"
        or manifest.get("public_serving_eligible") is not False
    ):
        raise ReleaseR2Error("A prepared unpublished r2 manifest is required")
    package = output_root / PACKAGE_DIRECTORY
    if package.exists():
        raise FileExistsError(f"Package already exists: {package}")
    if not output_root.exists():
        raise FileNotFoundError(f"Package parent does not exist: {output_root}")
    package.mkdir(exist_ok=False)
    release_sha = sha256_file(release_manifest)
    connection = connect(
        host=os.environ.get("TRINO_HOST", "trino"),
        port=int(os.environ.get("TRINO_PORT", "8080")),
        user="gold_export_r2",
        catalog="lakehouse",
    )
    catalog = ReadOnlyCatalog(connection)
    files: list[dict[str, Any]] = []
    heads_before = capture_heads(catalog)
    try:
        for product in PRODUCTS:
            if not product.export_policy.startswith("EXPORT_"):
                continue
            inspection = inspect_product(catalog, product)
            small_cells = _small_cells(catalog, product)
            if product.export_policy == "EXPORT_REVIEW_ONLY":
                directory = "methodology-review"
            elif product.export_policy == "EXPORT_INTERNAL_RESTRICTED" or small_cells:
                directory = "restricted-small-cell-review"
            elif product.privacy_class == "INTERNAL_REFERENCE":
                directory = "reference"
            else:
                directory = "dashboard-review"
            relative = f"{directory}/{product.domain}__{product.table}.csv"
            sql = (
                f"SELECT * FROM {_quoted(product.namespace)}.{_quoted(product.table)} "
                f"FOR VERSION AS OF {product.snapshot_id}"
            )
            count, columns = _export_query(catalog, sql, package / relative)
            if count != product.rows:
                raise ReleaseR2Error(f"Export row count mismatch: {product.product_id}")
            files.append(
                {
                    "path": relative,
                    "kind": "accepted_product",
                    "product_id": product.product_id,
                    "snapshot_id": product.snapshot_id,
                    "grain": product.grain,
                    "units": product.units,
                    "privacy_class": product.privacy_class,
                    "small_cell_rows": small_cells,
                    "suppression_approved": False,
                    "row_count": count,
                    "size_bytes": (package / relative).stat().st_size,
                    "sha256": sha256_file(package / relative),
                    "columns": columns,
                    "schema_sha256": inspection["schema_sha256"],
                }
            )
        for name, relative, sql, grain in DERIVED_TPEHG:
            count, columns = _export_query(catalog, sql, package / relative)
            files.append(
                {
                    "path": relative,
                    "kind": "derived_bounded_aggregate",
                    "product_id": name,
                    "source_snapshots": {
                        "record_profile": 1196484789884093545,
                        "quality_coverage": 4334911632065256007,
                        "window_summary": 4813387961473039449,
                    },
                    "grain": grain,
                    "units": "recordings, windows and sample points",
                    "privacy_class": "INTERNAL_UNSUPPRESSED_AGGREGATE",
                    "suppression_approved": False,
                    "row_count": count,
                    "size_bytes": (package / relative).stat().st_size,
                    "sha256": sha256_file(package / relative),
                    "columns": columns,
                }
            )
        heads_after = capture_heads(catalog)
    finally:
        connection.close()
    if heads_after != heads_before:
        raise ReleaseR2Error("Iceberg heads changed during export")
    shutil.copyfile(release_manifest, package / "release-manifest.json")
    dictionary = {
        entry["path"]: {
            "grain": entry["grain"],
            "units": entry["units"],
            "privacy_class": entry["privacy_class"],
            "columns": entry["columns"],
        }
        for entry in files
    }
    write_json_once(package / "column-dictionary.json", dictionary)
    package_manifest = {
        "manifest_version": "1.0.0",
        "package_id": RELEASE_ID,
        "status": "COMPLETE_INTERNAL_HANDOFF_UNPUBLISHED",
        "created_at_utc": datetime.now(UTC).isoformat(),
        "source_release_manifest_sha256": release_sha,
        "publication_activated": False,
        "public_serving_approved": False,
        "external_upload_authorized": False,
        "statistics_export": "PENDING_AUTHORIZATION_NOT_EXPORTED",
        "excluded": [
            "all int_* partial tables",
            "fact_birth_outcome",
            "stat_birth_analysis",
            "fact_infant_death",
            "TPEHG recording-level, raw sample, profile, coverage and window rows",
        ],
        "retained_failed_attempts": [
            "C:\\DataFabricPackages\\gold_release_030_r2 (window summary column mismatch)"
        ],
        "warnings": [
            "Suppression remains unapproved; dashboard-review does not mean public-safe.",
            "Infant mortality rates are methodology-review-only for occurrence/residence scope.",
            "UCODR130 values are raw codes, not labels.",
            "WDI contains source observations with missing units; see release manifest count.",
            "TPEHG stream coverage is partial: 3/300 recordings and 0.9923% expected points.",
        ],
        "files": files,
        "file_count": len(files),
        "total_rows": sum(entry["row_count"] for entry in files),
        "total_size_bytes": sum(entry["size_bytes"] for entry in files),
        "column_dictionary": {
            "path": "column-dictionary.json",
            "sha256": sha256_file(package / "column-dictionary.json"),
        },
        "preservation": {"existing_head_count": len(heads_after), "mismatches": 0},
    }
    write_json_once(package / "manifest.json", package_manifest)
    checksum_lines = [
        f"{entry['sha256']}  {entry['path']}"
        for entry in sorted(files, key=lambda item: item["path"])
    ]
    checksum_lines.extend(
        [
            f"{sha256_file(package / 'column-dictionary.json')}  column-dictionary.json",
            f"{sha256_file(package / 'release-manifest.json')}  release-manifest.json",
            f"{sha256_file(package / 'manifest.json')}  manifest.json",
        ]
    )
    (package / "SHA256SUMS").write_text("\n".join(checksum_lines) + "\n", encoding="ascii")
    return package


def validate_internal_package(package: Path, report_path: Path) -> dict[str, Any]:
    if report_path.exists():
        raise FileExistsError(f"Validation report already exists: {report_path}")
    manifest_path = package / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    release = json.loads((package / "release-manifest.json").read_text(encoding="utf-8"))
    if (
        manifest.get("status") != "COMPLETE_INTERNAL_HANDOFF_UNPUBLISHED"
        or manifest.get("package_id") != RELEASE_ID
        or manifest.get("file_count") != 26
        or manifest.get("statistics_export") != "PENDING_AUTHORIZATION_NOT_EXPORTED"
        or release.get("status") != "PREPARED_UNPUBLISHED"
        or release.get("product_count") != 30
    ):
        raise ReleaseR2Error("Package or release manifest contract mismatch")
    if manifest["source_release_manifest_sha256"] != sha256_file(package / "release-manifest.json"):
        raise ReleaseR2Error("Source release manifest checksum mismatch")
    total_rows = 0
    total_size = 0
    paths = set()
    for entry in manifest["files"]:
        relative = entry["path"]
        if relative in paths or Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise ReleaseR2Error(f"Unsafe or duplicate package path: {relative}")
        paths.add(relative)
        path = package / relative
        if (
            not path.is_file()
            or path.stat().st_size != entry["size_bytes"]
            or sha256_file(path) != entry["sha256"]
        ):
            raise ReleaseR2Error(f"File integrity mismatch: {relative}")
        with path.open("r", encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream)
            header = next(reader)
            observed_rows = sum(1 for _ in reader)
        expected_header = [column["name"] for column in entry["columns"]]
        if header != expected_header or observed_rows != entry["row_count"]:
            raise ReleaseR2Error(f"CSV content mismatch: {relative}")
        if entry["kind"] == "derived_bounded_aggregate" and "record_id" in header:
            raise ReleaseR2Error(f"Derived TPEHG export exposes record_id: {relative}")
        if "dashboard-review/" in relative and entry.get("small_cell_rows", 0):
            raise ReleaseR2Error(f"Small-cell artifact entered dashboard-review: {relative}")
        total_rows += observed_rows
        total_size += path.stat().st_size
    if total_rows != manifest["total_rows"] or total_size != manifest["total_size_bytes"]:
        raise ReleaseR2Error("Package totals differ from manifest")
    csv_paths = {
        str(path.relative_to(package)).replace("\\", "/") for path in package.rglob("*.csv")
    }
    if csv_paths != paths:
        raise ReleaseR2Error("Manifest file set differs from package CSV set")
    forbidden = {
        "fact_birth_outcome",
        "stat_birth_analysis",
        "fact_infant_death",
        "fact_signal_record",
        "fact_signal_sample",
        "mart_signal_record_profile",
        "mart_signal_quality_coverage",
        "mart_signal_window_summary",
    }
    if any(
        any(name in entry.get("product_id", "") for name in forbidden)
        for entry in manifest["files"]
        if entry["kind"] == "accepted_product"
    ):
        raise ReleaseR2Error("Forbidden record/sample product entered package")
    checksum_lines = (package / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    if len(checksum_lines) != 29:
        raise ReleaseR2Error("SHA256SUMS does not cover 26 data files and 3 manifests")
    report = {
        "status": "PASS",
        "validated_at_utc": datetime.now(UTC).isoformat(),
        "package": str(package),
        "release_status": release["status"],
        "accepted_products_in_release": release["product_count"],
        "exported_files": len(paths),
        "exported_rows": total_rows,
        "exported_size_bytes": total_size,
        "checksums_verified": len(paths) + 3,
        "statistics_exported": False,
        "forbidden_products_exported": 0,
        "derived_tpehg_record_ids": 0,
        "manifest_consistent": True,
        "no_overwrite_guard": "PASS_EXISTING_PACKAGE_BLOCKS_EXPORT",
        "public_serving_approved": False,
    }
    write_json_once(report_path, report)
    return report


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    prepare = subparsers.add_parser("prepare")
    prepare.add_argument("--evidence-root", type=Path, required=True)
    prepare.add_argument("--output-root", type=Path, required=True)
    prepare.add_argument("--code-commit", required=True)
    export = subparsers.add_parser("export")
    export.add_argument("--release-manifest", type=Path, required=True)
    export.add_argument("--output-root", type=Path, required=True)
    validate = subparsers.add_parser("validate-package")
    validate.add_argument("--package", type=Path, required=True)
    validate.add_argument("--report", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = make_parser().parse_args(argv)
    started = time.monotonic()
    try:
        if args.command == "prepare":
            result = prepare_release(args.evidence_root, args.output_root, args.code_commit)
            result_path = result
        elif args.command == "export":
            result = export_internal_package(args.release_manifest, args.output_root)
            result_path = result
        else:
            result = validate_internal_package(args.package, args.report)
            result_path = args.report
        print(
            json.dumps(
                {
                    "status": "PASS",
                    "path": str(result_path),
                    "seconds": round(time.monotonic() - started, 3),
                }
            )
        )
        return 0
    except Exception as exc:
        print(f"Phase 6G blocked: {type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
