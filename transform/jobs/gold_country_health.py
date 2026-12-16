"""Build a create-only, snapshot-pinned exploratory country-health Gold candidate."""

# SQL relations are fixed or assembled from validated isolated schema names.
# ruff: noqa: S608, S603

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

SILVER_NAMESPACE = "silver_030"
PACKAGE_SHA256 = "994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850"
SNAPSHOTS = {
    "country_indicator": 724860652191518143,
    "ref__country": 3199521288385298021,
}
PRODUCTS = (
    "dim_country_area",
    "dim_health_indicator",
    "fact_country_indicator",
    "mart_country_health_trend",
    "mart_country_indicator_coverage",
)
INDICATOR_DOMAINS = {
    ("who_gho", "PRETERMBIRTH_RATE"): "perinatal_outcome",
    ("who_gho", "PRETERMBIRTH_NUMBER"): "perinatal_outcome",
    ("who_gho", "LBW_PREVALENCE"): "perinatal_outcome",
    ("unicef", "NT_BW_LBW"): "perinatal_outcome",
    ("worldbank_wdi", "SH.ANM.ALLW.ZS"): "maternal_health",
    ("worldbank_wdi", "SH.PRG.ANEM"): "maternal_health",
    ("worldbank_wdi", "SH.STA.ANVC.ZS"): "maternal_health",
    ("worldbank_wdi", "SH.STA.BRTC.ZS"): "maternal_health",
    ("worldbank_wdi", "SH.STA.MMRT"): "maternal_health",
    ("worldbank_wdi", "SP.ADO.TFRT"): "reproductive_health",
    ("worldbank_wdi", "SH.DYN.MORT"): "child_survival",
    ("worldbank_wdi", "SH.DYN.NMRT"): "child_survival",
    ("worldbank_wdi", "SP.DYN.IMRT.IN"): "child_survival",
}
COUNTRY_INDICATOR_FIELDS = {
    "indicator_key": "varchar",
    "source_system": "varchar",
    "source_indicator_code": "varchar",
    "indicator_code": "varchar",
    "indicator_name": "varchar",
    "area_type": "varchar",
    "source_area_type": "varchar",
    "area_code": "varchar",
    "country_iso3": "varchar",
    "area_name": "varchar",
    "data_year": "integer",
    "indicator_value": "double",
    "value_status": "varchar",
    "value_low": "double",
    "value_high": "double",
    "unit": "varchar",
    "estimate_type": "varchar",
    "is_primary_source": "boolean",
    "notes": "varchar",
    "_source_version": "varchar",
    "_source_file": "varchar",
    "_batch_id": "varchar",
    "silver_contract_version": "varchar",
    "_silver_loaded_at": "timestamp(6) with time zone",
}
REF_COUNTRY_FIELDS = {
    "iso3": "varchar",
    "iso2": "varchar",
    "country_name": "varchar",
    "who_region_code": "varchar",
    "who_region": "varchar",
    "wb_region": "varchar",
    "wb_income_group": "varchar",
    "is_aggregate": "boolean",
    "in_worldbank": "boolean",
    "in_who": "boolean",
    "silver_contract_version": "varchar",
}
SOURCE_COMPARISON_FIELDS = tuple(
    field for field in COUNTRY_INDICATOR_FIELDS if field not in ("_silver_loaded_at",)
)
SOURCE_RELATIONS = {
    "country_indicator": "lakehouse.silver_030.country_indicator",
    "ref__country": "lakehouse.silver_030.ref__country",
}
Query = Callable[[str], list[tuple[object, ...]]]


def validate_candidate_schema(schema: str) -> None:
    if not re.fullmatch(r"gold_test_country_health_030_[0-9]{2}", schema):
        raise ValueError("Only a fresh gold_test_country_health_030_NN schema is allowed")


def validate_code_commit(code_commit: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", code_commit):
        raise ValueError("A full Git commit hash is required for durable evidence")


def _json_default(value: object) -> str:
    if isinstance(value, (datetime, Path)):
        return value.isoformat() if isinstance(value, datetime) else str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__} to JSON")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _quote_identifier(identifier: str) -> str:
    if not re.fullmatch(r"[a-z0-9_]+(?:\$refs)?", identifier):
        raise ValueError(f"Unsafe SQL identifier: {identifier}")
    return f'"{identifier}"'


def _capture_heads(query: Query) -> dict[str, int]:
    tables = query(
        "SELECT table_schema, table_name "
        "FROM lakehouse.information_schema.tables "
        "WHERE table_catalog = 'lakehouse' AND table_type = 'BASE TABLE' "
        "AND (table_schema IN ('silver', 'silver_030', 'gold') "
        "OR substr(table_schema, 1, 5) = 'gold_') "
        "ORDER BY table_schema, table_name"
    )
    heads: dict[str, int] = {}
    for schema, table in tables:
        refs = query(
            f"SELECT snapshot_id FROM {_quote_identifier(schema)}."
            f"{_quote_identifier(table + '$refs')} WHERE name = 'main'"
        )
        if len(refs) != 1 or type(refs[0][0]) is not int:
            raise RuntimeError(f"Could not capture Iceberg main head: {schema}.{table}")
        heads[f"{schema}.{table}"] = refs[0][0]
    return heads


def _capture_input(query: Query, table: str, expected_fields: dict[str, str]) -> dict[str, Any]:
    relation = SOURCE_RELATIONS[table]
    namespace_relation = f'"{SILVER_NAMESPACE}"."{table}"'
    head = query(
        f"SELECT snapshot_id FROM {_quote_identifier(SILVER_NAMESPACE)}."
        f"{_quote_identifier(table + '$refs')} WHERE name = 'main'"
    )
    if head != [[SNAPSHOTS[table]]]:
        raise RuntimeError(
            f"Silver main head does not match the reviewed snapshot for {table}: {head}"
        )
    columns = query(
        "SELECT column_name, data_type FROM lakehouse.information_schema.columns "
        f"WHERE table_schema = '{SILVER_NAMESPACE}' AND table_name = '{table}' "
        "ORDER BY ordinal_position"
    )
    actual = dict(columns)
    incompatible = [
        (name, expected_type, actual.get(name))
        for name, expected_type in expected_fields.items()
        if actual.get(name) != expected_type
    ]
    if incompatible:
        raise ValueError(f"Silver schema mismatch for {table}: {incompatible}")
    snapshot = SNAPSHOTS[table]
    versions = query(
        f"SELECT DISTINCT silver_contract_version FROM {namespace_relation} "
        f"FOR VERSION AS OF {snapshot} ORDER BY silver_contract_version"
    )
    if versions != [["0.3.0"]]:
        raise RuntimeError(f"Unexpected Silver contract versions in {table}: {versions}")
    row_count = query(f"SELECT COUNT(*) FROM {namespace_relation} FOR VERSION AS OF {snapshot}")[0][
        0
    ]
    return {
        "catalog": "lakehouse",
        "namespace": SILVER_NAMESPACE,
        "relation": relation,
        "snapshot_id": snapshot,
        "schema_sha256": hashlib.sha256(json.dumps(columns).encode()).hexdigest(),
        "columns": columns,
        "contract_versions": versions,
        "row_count": row_count,
    }


def _source_profile(query: Query) -> dict[str, Any]:
    relation = SOURCE_RELATIONS["country_indicator"]
    stats = query(
        "SELECT source_system, source_indicator_code, indicator_code, area_type, "
        "source_area_type, unit, estimate_type, is_primary_source, COUNT(*), "
        "COUNT_IF(value_status = 'valid'), COUNT_IF(value_status = 'unknown'), "
        "COUNT_IF(value_status = 'invalid'), COUNT(DISTINCT country_iso3), "
        "MIN(data_year), MAX(data_year) "
        f"FROM {relation} FOR VERSION AS OF {SNAPSHOTS['country_indicator']} "
        "GROUP BY 1,2,3,4,5,6,7,8 ORDER BY 1,2,4,5"
    )
    row_count = query(
        f"SELECT COUNT(*) FROM {relation} FOR VERSION AS OF {SNAPSHOTS['country_indicator']}"
    )[0][0]
    checks = {
        "duplicate_indicator_keys": query(
            f"SELECT COUNT(*) FROM (SELECT indicator_key FROM {relation} "
            f"FOR VERSION AS OF {SNAPSHOTS['country_indicator']} "
            "GROUP BY indicator_key HAVING COUNT(*) <> 1)"
        )[0][0],
        "country_iso3_missing_from_reference": query(
            "SELECT COUNT(DISTINCT i.country_iso3) "
            f"FROM {relation} FOR VERSION AS OF {SNAPSHOTS['country_indicator']} AS i "
            f"LEFT JOIN {SOURCE_RELATIONS['ref__country']} "
            f"FOR VERSION AS OF {SNAPSHOTS['ref__country']} AS r "
            "ON i.country_iso3 = r.iso3 AND NOT r.is_aggregate "
            "WHERE i.area_type = 'country' AND i.country_iso3 IS NOT NULL "
            "AND r.iso3 IS NULL"
        )[0][0],
        "changing_source_area_names": query(
            f"SELECT COUNT(*) FROM (SELECT source_system, area_type, source_area_type, area_code "
            f"FROM {relation} FOR VERSION AS OF {SNAPSHOTS['country_indicator']} "
            "GROUP BY 1,2,3,4 HAVING COUNT(DISTINCT area_name) > 1)"
        )[0][0],
        "changing_source_priority": query(
            f"SELECT COUNT(*) FROM (SELECT source_system, source_indicator_code "
            f"FROM {relation} FOR VERSION AS OF {SNAPSHOTS['country_indicator']} "
            "GROUP BY 1,2 HAVING COUNT(DISTINCT is_primary_source) > 1)"
        )[0][0],
    }
    valid_rows = sum(row[9] for row in stats)
    non_valid_rows = sum(row[10] + row[11] for row in stats)
    if (
        row_count != 232_973
        or valid_rows != row_count
        or non_valid_rows != 0
        or any(checks.values())
    ):
        raise RuntimeError(
            f"Silver profile failed the reviewed baseline: {checks}, rows={row_count}"
        )
    distinct_indicators = query(
        "SELECT COUNT(*) FROM (SELECT DISTINCT source_system, source_indicator_code "
        f"FROM {relation} FOR VERSION AS OF {SNAPSHOTS['country_indicator']})"
    )[0][0]
    if distinct_indicators != 26:
        raise RuntimeError(
            f"Expected 26 source-specific indicator series, got {distinct_indicators}"
        )
    if len({row[0] for row in stats}) != 3:
        raise RuntimeError("The country-health package must contain WHO, UNICEF, and WDI sources")
    return {
        "source_specific_indicator_series": distinct_indicators,
        "source_observation_rows": row_count,
        "valid_observations": valid_rows,
        "non_valid_observations": non_valid_rows,
        "source_area_profiles": stats,
        "checks": checks,
    }


def _run_dbt(schema: str, evidence_dir: Path) -> dict[str, Any]:
    project_dir = Path(os.environ.get("DBT_PROJECT_DIR", "/opt/datafabric/transform/dbt"))
    dbt = shutil.which("dbt") or "/opt/dbt-venv/bin/dbt"
    vars_json = json.dumps(
        {
            "country_health_enabled": True,
            "country_health_schema": schema,
            "country_health_silver_namespace": SILVER_NAMESPACE,
            "country_health_package_sha256": PACKAGE_SHA256,
            "country_health_snapshots": SNAPSHOTS,
        },
        separators=(",", ":"),
    )
    env = os.environ.copy()
    env["DBT_TARGET_PATH"] = str(evidence_dir / "dbt" / "target")
    env["DBT_LOG_PATH"] = str(evidence_dir / "dbt" / "logs")
    env["DBT_SEND_ANONYMOUS_USAGE_STATS"] = "false"
    command = [
        dbt,
        "build",
        "--project-dir",
        str(project_dir),
        "--profiles-dir",
        str(project_dir),
        "--select",
        "tag:country_health",
        "--threads",
        "1",
        "--vars",
        vars_json,
    ]
    result = subprocess.run(
        command,
        cwd=project_dir,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    (evidence_dir / "dbt-build.stdout.log").write_text(result.stdout, encoding="utf-8")
    (evidence_dir / "dbt-build.stderr.log").write_text(result.stderr, encoding="utf-8")
    return {
        "command": command,
        "returncode": result.returncode,
        "stdout": str(evidence_dir / "dbt-build.stdout.log"),
        "stderr": str(evidence_dir / "dbt-build.stderr.log"),
    }


def validate_completed_dbt_build(results: dict[str, Any]) -> dict[str, int]:
    entries = results.get("results", [])
    successful_models = {
        entry["unique_id"].split(".")[-1]
        for entry in entries
        if entry["unique_id"].startswith("model.") and entry["status"] == "success"
    }
    tests = [entry for entry in entries if entry["unique_id"].startswith("test.")]
    if (
        successful_models != set(PRODUCTS)
        or len(tests) != 51
        or any(entry["status"] != "pass" for entry in tests)
    ):
        raise ValueError(
            "Read-only validation requires all five models and 51 passing dbt tests; "
            f"models={sorted(successful_models)}, tests={len(tests)}"
        )
    return {"successful_models": len(successful_models), "passing_tests": len(tests)}


def validate_lbw_overlap(overlap: list[tuple[Any, ...]]) -> None:
    if len(overlap) != 2 or any(tuple(row[2:5]) != (3297, 1, 3296) for row in overlap):
        raise RuntimeError(f"Documented WHO-UNICEF LBW overlap changed: {overlap}")
    expected_mean, expected_max = 0.025469851380042537, 0.05
    if any(
        abs(row[5] - expected_mean) > 1e-10 or abs(row[6] - expected_max) > 1e-8 for row in overlap
    ):
        raise RuntimeError(
            f"WHO-UNICEF LBW comparison differs from Silver 0.3.0 baseline: {overlap}"
        )


def _check_exact_source_reconciliation(query: Query, schema: str) -> int:
    select_source_fields = ", ".join(SOURCE_COMPARISON_FIELDS)
    predicates = [f"f.{field} IS DISTINCT FROM s.{field}" for field in SOURCE_COMPARISON_FIELDS]
    mismatch_sql = (
        f"SELECT COUNT(*) FROM {schema}.fact_country_indicator AS f "
        f"FULL OUTER JOIN {SOURCE_RELATIONS['country_indicator']} "
        f"FOR VERSION AS OF {SNAPSHOTS['country_indicator']} AS s "
        "ON f.indicator_key = s.indicator_key "
        "WHERE f.indicator_key IS NULL OR s.indicator_key IS NULL OR " + " OR ".join(predicates)
    )
    mismatch_count = query(mismatch_sql)[0][0]
    counts = query(
        f"SELECT (SELECT COUNT(*) FROM {schema}.fact_country_indicator), "
        f"(SELECT COUNT(*) FROM {SOURCE_RELATIONS['country_indicator']} "
        f"FOR VERSION AS OF {SNAPSHOTS['country_indicator']})"
    )[0]
    if counts[0] != counts[1] or mismatch_count != 0:
        raise RuntimeError(
            f"Exact Silver-to-fact reconciliation failed: fact/source={counts}, "
            f"mismatches={mismatch_count}; compared columns={select_source_fields}"
        )
    return mismatch_count


def _run_acceptance(query: Query, schema: str, inputs: dict[str, Any]) -> dict[str, Any]:
    source_mismatches = _check_exact_source_reconciliation(query, schema)
    relational = query(
        f"SELECT COUNT(*), COUNT(DISTINCT f.indicator_key), "
        "COUNT_IF(c.country_area_key IS NULL), COUNT_IF(i.health_indicator_key IS NULL), "
        "COUNT_IF(i.source_system IS DISTINCT FROM f.source_system "
        "OR i.source_indicator_code IS DISTINCT FROM f.source_indicator_code "
        "OR i.indicator_code IS DISTINCT FROM f.indicator_code "
        "OR i.silver_unit IS DISTINCT FROM f.unit "
        "OR i.estimate_type IS DISTINCT FROM f.estimate_type "
        "OR i.is_primary_source IS DISTINCT FROM f.is_primary_source "
        "OR c.area_type IS DISTINCT FROM f.area_type "
        "OR c.area_code IS DISTINCT FROM f.area_code "
        "OR c.country_iso3 IS DISTINCT FROM f.country_iso3) "
        f"FROM {schema}.fact_country_indicator AS f "
        f"LEFT JOIN {schema}.dim_country_area AS c "
        "ON f.country_area_key = c.country_area_key "
        f"LEFT JOIN {schema}.dim_health_indicator AS i "
        "ON f.health_indicator_key = i.health_indicator_key"
    )[0]
    if relational[0] != inputs["country_indicator"]["row_count"] or any(
        value != 0 for value in relational[2:]
    ):
        raise RuntimeError(
            f"Fact key, dimension coverage, or dimensional join validation failed: {relational}"
        )
    member_source_mismatches = query(
        f"SELECT COUNT_IF(NOT is_aggregate_area AND member_source NOT IN "
        "('lakehouse.silver_030.ref__country', 'lakehouse.silver_030.country_indicator')) "
        f"FROM {schema}.dim_country_area"
    )[0][0]
    if member_source_mismatches:
        raise RuntimeError(
            f"Country dimension member provenance mismatch count: {member_source_mismatches}"
        )

    dimension_counts = {
        table: query(f"SELECT COUNT(*) FROM {schema}.{table}")[0][0] for table in PRODUCTS[:2]
    }
    scoped_indicator_count = query(
        f"SELECT COUNT_IF(is_in_analytical_scope) FROM {schema}.dim_health_indicator"
    )[0][0]
    if dimension_counts["dim_health_indicator"] != 26 or scoped_indicator_count != 13:
        raise RuntimeError(
            "Source indicator dimension or analytical scope changed: "
            f"rows={dimension_counts['dim_health_indicator']}, in_scope={scoped_indicator_count}"
        )
    duplicates = query(
        f"SELECT (SELECT COUNT(*) FROM (SELECT country_area_key FROM {schema}.dim_country_area "
        "GROUP BY 1 HAVING COUNT(*) > 1)), "
        f"(SELECT COUNT(*) FROM (SELECT health_indicator_key FROM {schema}.dim_health_indicator "
        "GROUP BY 1 HAVING COUNT(*) > 1))"
    )[0]
    if tuple(duplicates) != (0, 0):
        raise RuntimeError(f"Dimension keys are not unique: {duplicates}")

    trend_checks = query(
        f"WITH expected AS (SELECT f.indicator_key, f.indicator_value, f.value_status "
        f"FROM {schema}.fact_country_indicator AS f "
        f"JOIN {schema}.dim_health_indicator AS i USING (health_indicator_key) "
        "WHERE i.is_in_analytical_scope AND f.is_primary_source), "
        f"actual AS (SELECT indicator_key, indicator_value, value_status "
        f"FROM {schema}.mart_country_health_trend) "
        "SELECT (SELECT COUNT(*) FROM expected), "
        "(SELECT COUNT(*) FROM actual), "
        "(SELECT COUNT(*) FROM (SELECT * FROM expected EXCEPT SELECT * FROM actual)), "
        "(SELECT COUNT(*) FROM (SELECT * FROM actual EXCEPT SELECT * FROM expected))"
    )[0]
    if trend_checks[0] != trend_checks[1] or tuple(trend_checks[2:]) != (0, 0):
        raise RuntimeError(
            f"Trend mart differs from its selected primary fact rows: {trend_checks}"
        )

    coverage_mismatches = query(
        f"WITH expected AS (SELECT source_system, source_indicator_code, indicator_code, "
        "area_type, source_area_type, COUNT(*) n_observations, "
        "COUNT_IF(value_status='valid') n_valid, COUNT_IF(value_status='unknown') n_unknown, "
        "COUNT_IF(value_status='invalid') n_invalid, COUNT_IF(is_primary_source) n_primary_source, "
        "COUNT(DISTINCT country_iso3) n_country_iso3, COUNT(DISTINCT data_year) n_years, "
        f"MIN(data_year) first_year, MAX(data_year) last_year FROM {schema}.fact_country_indicator "
        "GROUP BY 1,2,3,4,5), actual AS (SELECT source_system, source_indicator_code, "
        "indicator_code, area_type, source_area_type, n_observations, n_valid, n_unknown, "
        f"n_invalid, n_primary_source, n_country_iso3, n_years, first_year, last_year "
        f"FROM {schema}.mart_country_indicator_coverage) "
        "SELECT COUNT(*) FROM expected e FULL OUTER JOIN actual a "
        "ON e.source_system = a.source_system "
        "AND e.source_indicator_code = a.source_indicator_code "
        "AND e.indicator_code = a.indicator_code "
        "AND e.area_type = a.area_type AND e.source_area_type = a.source_area_type "
        "WHERE e.source_system IS NULL OR a.source_system IS NULL "
        "OR e.n_observations IS DISTINCT FROM a.n_observations "
        "OR e.n_valid IS DISTINCT FROM a.n_valid OR e.n_unknown IS DISTINCT FROM a.n_unknown "
        "OR e.n_invalid IS DISTINCT FROM a.n_invalid "
        "OR e.n_primary_source IS DISTINCT FROM a.n_primary_source "
        "OR e.n_country_iso3 IS DISTINCT FROM a.n_country_iso3 "
        "OR e.n_years IS DISTINCT FROM a.n_years "
        "OR e.first_year IS DISTINCT FROM a.first_year "
        "OR e.last_year IS DISTINCT FROM a.last_year"
    )[0][0]
    if coverage_mismatches:
        raise RuntimeError(f"Coverage roll-up mismatch count: {coverage_mismatches}")

    overlap = query(
        f"SELECT source_system, source_indicator_code, n_comparable_country_years, "
        f"n_equal_values, n_different_values, mean_absolute_difference, "
        f"max_absolute_difference FROM {schema}.mart_country_indicator_coverage "
        "WHERE (source_system='who_gho' AND source_indicator_code='LBW_PREVALENCE' "
        "AND area_type='country') OR (source_system='unicef' AND source_indicator_code='NT_BW_LBW' "
        "AND area_type='country') ORDER BY 1"
    )
    validate_lbw_overlap(overlap)

    row_counts = {
        table: query(f"SELECT COUNT(*) FROM {schema}.{table}")[0][0] for table in PRODUCTS[2:]
    }
    snapshots = {}
    for table in PRODUCTS:
        refs = query(
            f"SELECT snapshot_id FROM {_quote_identifier(schema)}."
            f"{_quote_identifier(table + '$refs')} WHERE name = 'main'"
        )
        if len(refs) != 1:
            raise RuntimeError(f"Missing candidate snapshot for {schema}.{table}")
        snapshots[table] = refs[0][0]
    candidate_counts = {**dimension_counts, **row_counts}
    if set(candidate_counts) != set(PRODUCTS):
        raise RuntimeError("The country-health candidate table set is incomplete")
    return {
        "exact_source_reconciliation_mismatches": source_mismatches,
        "fact_rows": relational[0],
        "fact_distinct_keys": relational[1],
        "unmatched_country_area_keys": relational[2],
        "unmatched_health_indicator_keys": relational[3],
        "dimension_relationship_mismatches": relational[4],
        "country_member_source_mismatches": member_source_mismatches,
        "dimension_duplicate_keys": duplicates,
        "trend_expected_rows": trend_checks[0],
        "trend_actual_rows": trend_checks[1],
        "trend_set_difference_rows": trend_checks[2:],
        "coverage_rollup_mismatches": coverage_mismatches,
        "who_unicef_lbw_overlap": overlap,
        "table_rows": candidate_counts,
        "candidate_snapshots": snapshots,
    }


def _validate_existing_candidate(
    query: Query, schema: str, build_evidence: Path, code_commit: str
) -> dict[str, Any]:
    original_inputs = json.loads((build_evidence / "inputs.json").read_text(encoding="utf-8"))
    original_failure = json.loads((build_evidence / "failure.json").read_text(encoding="utf-8"))
    if (
        original_inputs.get("schema") != schema
        or original_failure.get("schema") != schema
        or original_inputs.get("code_commit") != code_commit
        or original_inputs.get("silver_snapshots") != SNAPSHOTS
        or original_inputs.get("silver_package_sha256") != PACKAGE_SHA256
    ):
        raise ValueError("Existing candidate evidence does not match the requested inputs")
    dbt_build = original_failure.get("dbt_build", {})
    if dbt_build.get("returncode") != 0:
        raise ValueError("Read-only validation requires a completed successful dbt build")
    results_path = build_evidence / "dbt" / "target" / "run_results.json"
    dbt_summary = validate_completed_dbt_build(json.loads(results_path.read_text(encoding="utf-8")))

    target_exists = query(
        f"SELECT COUNT(*) FROM lakehouse.information_schema.schemata WHERE schema_name = '{schema}'"
    )[0][0]
    if target_exists != 1:
        raise RuntimeError(f"Existing candidate schema is missing: {schema}")
    captured_inputs = {
        table: _capture_input(query, table, expected)
        for table, expected in (
            ("country_indicator", COUNTRY_INDICATOR_FIELDS),
            ("ref__country", REF_COUNTRY_FIELDS),
        )
    }
    for table, current in captured_inputs.items():
        prior = original_inputs.get("inputs", {}).get(table, {})
        if any(
            current.get(key) != prior.get(key)
            for key in ("snapshot_id", "schema_sha256", "contract_versions", "row_count")
        ):
            raise RuntimeError(f"Input evidence changed since candidate build: {table}")

    baseline_heads = original_inputs.get("existing_heads_before", {})
    if any(relation.startswith(f"{schema}.") for relation in baseline_heads):
        raise ValueError("Candidate schema existed in its claimed pre-build preservation baseline")
    heads_before = _capture_heads(query)
    preserved_before = {
        relation: snapshot
        for relation, snapshot in heads_before.items()
        if not relation.startswith(f"{schema}.")
    }
    if preserved_before != baseline_heads:
        raise RuntimeError("Pre-existing Silver/Gold heads no longer match the build baseline")
    candidate_before = {
        relation: snapshot
        for relation, snapshot in heads_before.items()
        if relation.startswith(f"{schema}.")
    }
    expected_relations = {f"{schema}.{table}" for table in PRODUCTS}
    if set(candidate_before) != expected_relations:
        raise RuntimeError(
            f"Candidate table set differs: expected={expected_relations}, "
            f"actual={set(candidate_before)}"
        )

    acceptance = _run_acceptance(query, schema, captured_inputs)
    heads_after = _capture_heads(query)
    preserved_after = {
        relation: snapshot
        for relation, snapshot in heads_after.items()
        if not relation.startswith(f"{schema}.")
    }
    candidate_after = {
        relation: snapshot
        for relation, snapshot in heads_after.items()
        if relation.startswith(f"{schema}.")
    }
    if preserved_after != baseline_heads:
        raise RuntimeError("Silver/Gold preservation mismatch after read-only acceptance")
    if candidate_after != candidate_before:
        raise RuntimeError("Candidate snapshots changed during read-only acceptance")
    silver_heads_after = {
        table: query(
            f"SELECT snapshot_id FROM {_quote_identifier(SILVER_NAMESPACE)}."
            f"{_quote_identifier(table + '$refs')} WHERE name = 'main'"
        )[0][0]
        for table in SNAPSHOTS
    }
    if silver_heads_after != SNAPSHOTS:
        raise RuntimeError(f"Silver input heads changed: {silver_heads_after}")

    return {
        "state": "candidate_validated_not_published",
        "validation_only": True,
        "validated_at_utc": datetime.now(UTC).isoformat(),
        "build_evidence": str(build_evidence),
        "initial_runner_failure": original_failure.get("failure"),
        "dbt_build": dbt_summary,
        "inputs": captured_inputs,
        "silver_profile": original_inputs.get("silver_profile"),
        "existing_heads_before": baseline_heads,
        "existing_heads_after": preserved_after,
        "preservation": {
            "existing_head_count": len(preserved_after),
            "mismatches": 0,
            "unchanged": True,
        },
        "silver_heads_after": silver_heads_after,
        "acceptance": acceptance,
        "candidate_heads_before": candidate_before,
        "candidate_heads_after": candidate_after,
        "publication_created": False,
        "published": False,
        "is_safe_for_public_serving": False,
    }


def main() -> None:
    from trino.dbapi import connect

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--code-commit", required=True)
    parser.add_argument("--validate-existing", type=Path)
    args = parser.parse_args()
    validate_candidate_schema(args.schema)
    validate_code_commit(args.code_commit)
    if args.evidence_dir.exists():
        raise FileExistsError(f"Evidence directory already exists: {args.evidence_dir}")
    args.evidence_dir.mkdir(parents=True, exist_ok=False)

    started_at = datetime.now(UTC)
    start_clock = time.monotonic()
    manifest: dict[str, Any] = {
        "state": "candidate_unvalidated",
        "phase": "6D",
        "started_at_utc": started_at.isoformat(),
        "schema": args.schema,
        "products": list(PRODUCTS),
        "silver_namespace": SILVER_NAMESPACE,
        "silver_package_sha256": PACKAGE_SHA256,
        "silver_snapshots": SNAPSHOTS,
        "silver_relations": SOURCE_RELATIONS,
        "code_commit": args.code_commit,
        "publication_created": False,
        "published": False,
        "is_safe_for_public_serving": False,
        "threads": 1,
        "validation_only": args.validate_existing is not None,
    }
    (args.evidence_dir / "inputs.json").write_text(
        json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
    )
    try:
        connection = connect(
            host=os.environ.get("TRINO_HOST", "trino"),
            port=int(os.environ.get("TRINO_PORT", "8080")),
            user="gold_country_health",
            catalog="lakehouse",
            schema=SILVER_NAMESPACE,
        )

        def query(sql: str) -> list[Any]:
            return connection.cursor().execute(sql).fetchall()

        if args.validate_existing is not None:
            validation = _validate_existing_candidate(
                query, args.schema, args.validate_existing, args.code_commit
            )
            manifest.update(validation)
            manifest["elapsed_seconds"] = round(time.monotonic() - start_clock, 3)
            (args.evidence_dir / "acceptance.json").write_text(
                json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
            )
            print(
                json.dumps(
                    {
                        "state": manifest["state"],
                        "schema": args.schema,
                        "table_rows": validation["acceptance"]["table_rows"],
                        "candidate_snapshots": validation["acceptance"]["candidate_snapshots"],
                        "preserved_heads": validation["preservation"]["existing_head_count"],
                        "elapsed_seconds": manifest["elapsed_seconds"],
                        "evidence": str(args.evidence_dir),
                        "validation_only": True,
                    },
                    default=_json_default,
                ),
                flush=True,
            )
            return

        target_exists = query(
            "SELECT COUNT(*) FROM lakehouse.information_schema.schemata "
            f"WHERE schema_name = '{args.schema}'"
        )[0][0]
        if target_exists:
            raise RuntimeError(
                f"Candidate schema already exists; choose a fresh namespace: {args.schema}"
            )
        manifest["inputs"] = {
            table: _capture_input(query, table, expected)
            for table, expected in (
                ("country_indicator", COUNTRY_INDICATOR_FIELDS),
                ("ref__country", REF_COUNTRY_FIELDS),
            )
        }
        manifest["silver_profile"] = _source_profile(query)
        manifest["existing_heads_before"] = _capture_heads(query)
        implementation_root = Path(
            os.environ.get("DBT_PROJECT_DIR", "/opt/datafabric/transform/dbt")
        )
        repository_root = implementation_root.parent.parent
        code_paths = [
            implementation_root / "macros" / "gold_country_health.sql",
            *sorted((implementation_root / "models" / "gold" / "multisource").glob("*.sql")),
            implementation_root / "models" / "gold" / "multisource" / "schema.yml",
            *sorted((implementation_root / "tests" / "gold_multisource").glob("*.sql")),
            implementation_root.parent / "jobs" / "gold_country_health.py",
        ]
        manifest["implementation_files"] = {
            str(path.relative_to(repository_root)): _sha256_file(path) for path in code_paths
        }
        (args.evidence_dir / "inputs.json").write_text(
            json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
        )

        build = _run_dbt(args.schema, args.evidence_dir)
        manifest["dbt_build"] = build
        if build["returncode"] != 0:
            raise RuntimeError(f"dbt build failed; see {build['stdout']} and {build['stderr']}")

        acceptance = _run_acceptance(query, args.schema, manifest["inputs"])
        heads_after = _capture_heads(query)
        preserved_after = {
            relation: snapshot
            for relation, snapshot in heads_after.items()
            if not relation.startswith(f"{args.schema}.")
        }
        if preserved_after != manifest["existing_heads_before"]:
            changed = {
                relation: (
                    manifest["existing_heads_before"].get(relation),
                    preserved_after.get(relation),
                )
                for relation in set(manifest["existing_heads_before"]) | set(preserved_after)
                if manifest["existing_heads_before"].get(relation) != preserved_after.get(relation)
            }
            raise RuntimeError(f"Existing Silver/Gold Iceberg heads changed: {changed}")
        expected_candidate_relations = {f"{args.schema}.{table}" for table in PRODUCTS}
        actual_candidate_relations = {
            relation for relation in heads_after if relation.startswith(f"{args.schema}.")
        }
        if actual_candidate_relations != expected_candidate_relations:
            raise RuntimeError(
                f"Candidate table set differs: expected={expected_candidate_relations}, "
                f"actual={actual_candidate_relations}"
            )
        source_heads_after = {
            table: query(
                f"SELECT snapshot_id FROM {_quote_identifier(SILVER_NAMESPACE)}."
                f"{_quote_identifier(table + '$refs')} WHERE name = 'main'"
            )[0][0]
            for table in SNAPSHOTS
        }
        if source_heads_after != SNAPSHOTS:
            raise RuntimeError(
                f"Silver input heads changed during candidate build: {source_heads_after}"
            )

        manifest["acceptance"] = acceptance
        manifest["existing_heads_after"] = preserved_after
        manifest["preservation"] = {
            "existing_head_count": len(preserved_after),
            "mismatches": 0,
            "unchanged": True,
        }
        manifest["silver_heads_after"] = source_heads_after
        manifest["elapsed_seconds"] = round(time.monotonic() - start_clock, 3)
        manifest["completed_at_utc"] = datetime.now(UTC).isoformat()
        manifest["state"] = "candidate_validated_not_published"
        (args.evidence_dir / "acceptance.json").write_text(
            json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "state": manifest["state"],
                    "schema": args.schema,
                    "table_rows": acceptance["table_rows"],
                    "candidate_snapshots": acceptance["candidate_snapshots"],
                    "preserved_heads": len(preserved_after),
                    "elapsed_seconds": manifest["elapsed_seconds"],
                    "evidence": str(args.evidence_dir),
                },
                default=_json_default,
            ),
            flush=True,
        )
    except Exception as exc:
        manifest["state"] = "failed"
        manifest["failure"] = f"{type(exc).__name__}: {exc}"
        manifest["elapsed_seconds"] = round(time.monotonic() - start_clock, 3)
        (args.evidence_dir / "failure.json").write_text(
            json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
        )
        raise


if __name__ == "__main__":
    main()
