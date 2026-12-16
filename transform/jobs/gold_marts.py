"""Create-only exploratory marts from evidence-validated, snapshot-pinned Gold Foundation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from transform.jobs.gold_foundation import (
    evidence_silver_namespace,
    validate_schema,
    validate_silver_namespace,
)
from transform.jobs.stat_contract import SOURCE_FIELDS

# All SQL identifiers below are fixed or validated isolated schema names.
# ruff: noqa: S608
MODELS = ("mart_ptb_lbw_rate", "mart_birth_trend")
YEARS = [2021, 2022, 2023, 2024]
EXTENDED_MATERNAL_SNAPSHOT = 4595227908151560540
SILVER_MATERNAL_SNAPSHOTS = {
    "silver": EXTENDED_MATERNAL_SNAPSHOT,
    "silver_030": 4795441758377343740,
}
SILVER_DQ_SNAPSHOTS = {
    "silver": 7233051387058410841,
    "silver_030": 5515455704722143908,
}
SILVER_REF_SNAPSHOTS = {"silver_030": 4587950446424666102}
ANTHROPOMETRY_FIELDS = {
    "record_key": "varchar",
    "data_year": "integer",
    "bmi_recode6": "varchar",
    "bmi_recode6_status": "varchar",
    "weight_gain_recode5": "varchar",
    "weight_gain_recode5_status": "varchar",
    "silver_contract_version": "varchar",
}
ANTHROPOMETRY_REF_FIELDS = {
    "variable": "varchar",
    "code": "varchar",
    "label_en": "varchar",
    "label_vi": "varchar",
    "missing_state": "varchar",
    "valid_from_year": "integer",
    "valid_to_year": "integer",
    "verified_against": "varchar",
}
EXTENDED_FACTOR_FIELDS = {
    name: typ
    for name, typ in (
        ("record_key", "varchar"),
        ("data_year", "integer"),
        ("mother_age_group9", "varchar"),
        ("mother_age_status", "varchar"),
        ("mother_race6", "varchar"),
        ("mother_race_status", "varchar"),
        ("mother_hispanic", "varchar"),
        ("mother_hispanic_status", "varchar"),
        ("mother_race_hispanic", "varchar"),
        ("mother_race_hispanic_status", "varchar"),
        ("marital_status", "varchar"),
        ("marital_status_status", "varchar"),
        ("payment_source", "varchar"),
        ("payment_source_status", "varchar"),
        ("prenatal_care_start_month", "integer"),
        ("prenatal_care_start_month_status", "varchar"),
        ("prenatal_visits", "integer"),
        ("prenatal_visits_status", "varchar"),
        *(
            (field, typ)
            for stem in (
                "prepregnancy_diabetes",
                "gestational_diabetes",
                "prepregnancy_hypertension",
                "gestational_hypertension",
                "eclampsia",
                "prior_preterm_birth",
                "infertility_treatment",
                "fertility_drugs",
                "assisted_reproduction",
                "prior_cesarean",
                "smoked_during_pregnancy",
                "wic",
            )
            for field, typ in ((stem, "boolean"), (stem + "_status", "varchar"))
        ),
    )
}
REQUIRED = {
    "fact_birth_outcome": {
        "publication_id": "varchar",
        "data_year": "integer",
        "birth_month_key": "integer",
        "is_preterm": "boolean",
        "is_lbw": "boolean",
        "in_us_total": "boolean",
        "in_cohort_resident": "boolean",
        "is_singleton": "boolean",
        "mother_education": "varchar",
        "mother_education_status": "varchar",
        "is_education_eligible": "boolean",
    },
    "dim_birth_month": {
        "publication_id": "varchar",
        "birth_year": "integer",
        "birth_month_key": "integer",
        "birth_month": "integer",
    },
    "dim_mother_education": {
        "publication_id": "varchar",
        "data_year": "integer",
        "education_code": "varchar",
        "education_status": "varchar",
        "is_education_eligible": "boolean",
    },
}
DQ_REQUIRED = {
    **{
        name: "varchar"
        for name in (
            "run_id",
            "stage",
            "table_name",
            "source_system",
            "source_file_kind",
            "variable",
            "metric",
            "status",
            "rule_id",
            "silver_contract_version",
        )
    },
    "measured_at": "timestamp(6) with time zone",
    "data_year": "integer",
    "numerator": "bigint",
    "denominator": "bigint",
    "metric_value": "double",
    "threshold": "double",
}


def required_fields(mart_set: str) -> dict[str, dict[str, str]]:
    fields = {name: dict(columns) for name, columns in REQUIRED.items()}
    if mart_set == "maternal":
        fields["fact_birth_outcome"].update(
            {"mother_age_years": "integer", "mother_age_status": "varchar"}
        )
    elif mart_set == "dq":
        fields["fact_birth_outcome"].update(
            {
                "gestational_age_weeks": "integer",
                "birth_weight_g": "integer",
                "gestational_age_status": "varchar",
                "birth_weight_status": "varchar",
                "infant_sex_status": "varchar",
                "plurality_status": "varchar",
                "mother_age_status": "varchar",
                "quality_flags": "array(varchar)",
                "source_system": "varchar",
            }
        )
    elif mart_set == "statistical":
        fields["fact_birth_outcome"] = dict(SOURCE_FIELDS)
    elif mart_set == "infant":
        fields["fact_birth_outcome"].update(
            {
                "infant_sex": "varchar",
                "infant_sex_status": "varchar",
                "plurality": "integer",
                "plurality_status": "varchar",
            }
        )
    elif mart_set == "cross_tab":
        fields["fact_birth_outcome"].update(
            {
                "record_key": "varchar",
                "mother_age_years": "integer",
                "mother_age_status": "varchar",
                "infant_sex": "varchar",
                "infant_sex_status": "varchar",
                "plurality": "integer",
                "plurality_status": "varchar",
            }
        )
    elif mart_set == "outcomes":
        fields["fact_birth_outcome"].update(
            {
                "birth_weight_g": "integer",
                "is_vlbw": "boolean",
                "is_elbw": "boolean",
            }
        )
    elif mart_set not in ("core", "extended", "anthropometry"):
        raise ValueError("Unsupported mart set")
    return fields


def validate_fields(actual: dict[str, str], required: dict[str, str], table: str) -> None:
    missing = [col for col, typ in required.items() if actual.get(col) != typ]
    if missing:
        raise ValueError(f"Missing/incompatible required Foundation fields in {table}: {missing}")


def validate_extended_inputs(
    mart_set: str,
    mode: str,
    maternal_snapshot: int | None,
    release_manifest: Path | None,
    silver_namespace: str = "silver",
) -> None:
    validate_silver_namespace(silver_namespace)
    if mart_set in ("extended", "cross_tab", "anthropometry") and (
        mode != "foundation"
        or maternal_snapshot != SILVER_MATERNAL_SNAPSHOTS[silver_namespace]
        or release_manifest is None
    ):
        raise ValueError(
            "Extended/cross-tab factors require Foundation mode, the reviewed maternal snapshot, "
            "and the immutable release manifest"
        )


def validate_anthropometry_inputs(
    mart_set: str,
    mode: str,
    silver_namespace: str,
    maternal_snapshot: int | None,
    ref_snapshot: int | None,
    core_kpi_snapshot: int | None,
) -> None:
    if mart_set != "anthropometry":
        return
    if (
        mode != "foundation"
        or silver_namespace != "silver_030"
        or maternal_snapshot != SILVER_MATERNAL_SNAPSHOTS["silver_030"]
        or ref_snapshot != SILVER_REF_SNAPSHOTS["silver_030"]
        or core_kpi_snapshot != 6650065257414936580
    ):
        raise ValueError(
            "Anthropometry requires reviewed Silver 0.3.0 maternal/reference and core KPI snapshots"
        )


def validate_foundation_silver_lineage(proof: dict[str, Any], selected_namespace: str) -> None:
    validate_silver_namespace(selected_namespace)
    namespace = evidence_silver_namespace(proof)
    if namespace != selected_namespace:
        raise ValueError("Foundation and direct Silver namespaces must match")
    inputs = proof.get("inputs", {})
    for name in ("birth_event", "maternal_factor", "ref__nchs_code"):
        info = inputs.get(name)
        if not info or info.get("namespace", "silver") != namespace:
            raise ValueError("Foundation evidence mixes or omits its selected Silver inputs")
        expected_relation = f'lakehouse."{namespace}"."{name}"'
        if "relation" in info and info["relation"] != expected_relation:
            raise ValueError("Foundation evidence contains an inconsistent Silver relation")
    row_versions = proof.get("silver_row_versions", {})
    observed = {
        tuple(row[0] for row in row_versions.get(name, []))
        for name in ("birth_event", "maternal_factor")
    }
    if len(observed) != 1 or any(len(versions) != 1 for versions in observed):
        raise ValueError("Foundation evidence mixes Silver contract versions")
    version = next(iter(observed))[0]
    interface = proof.get("silver_interface_contract_version")
    if (namespace, interface, version) not in {
        ("silver", "0.2.1", "0.1.4"),
        ("silver", "0.2.1", "0.2.1"),
        ("silver_030", "0.3.0", "0.3.0"),
    }:
        raise ValueError("Foundation Silver namespace/interface/row contract is incompatible")


def evidence_mapping_matches(previous: dict[str, Any], current: dict[str, Any]) -> bool:
    if set(previous) != set(current):
        return False
    return all(
        all(current[name].get(key) == value for key, value in old.items())
        for name, old in previous.items()
    )


def variables_with_legacy_namespace(variables: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(variables)
    normalized.setdefault("gold_silver_namespace", "silver")
    return normalized


def validate_infant_inputs(mart_set: str, mode: str, release_manifest: Path | None) -> None:
    if mart_set in ("infant", "outcomes") and (mode != "foundation" or release_manifest is None):
        raise ValueError(
            "Infant/outcome factors require Foundation mode and the immutable release manifest"
        )


def validate_evidence(proof: dict[str, Any]) -> tuple[str, str, dict[str, int]]:
    if (
        proof.get("state") != "candidate_validated_not_published"
        or proof.get("publication_created") is not False
        or proof.get("variables", {}).get("data_years") != YEARS
        or proof.get("counts", {}).get("fact_birth_outcome") != 14681046
    ):
        raise ValueError("A fully validated, unpublished 2021-2024 Foundation is required")
    schema = proof["variables"]["gold_candidate_schema"]
    publication = proof["variables"]["gold_publication_id"]
    validate_schema(schema)
    validate_schema(publication)
    snapshots = {}
    for name in REQUIRED:
        rows = proof.get("candidate_snapshots_after", {}).get(name, [])
        if len(rows) != 1 or len(rows[0]) != 1 or type(rows[0][0]) is not int or rows[0][0] <= 0:
            raise ValueError(f"Missing validated Foundation snapshot: {name}")
        snapshots[name] = rows[0][0]
    return schema, publication, snapshots


def successful_mart_build(proof: dict[str, Any]) -> str:
    steps = [
        step["name"]
        for step in proof["steps"]
        if step["name"].split("_")[1:2] == ["build"] and step["returncode"] == 0
    ]
    if len(steps) != 1:
        raise ValueError("Incomplete candidates cannot be resumed; use a fresh namespace")
    return steps[0]


def main() -> None:
    import yaml
    from trino.dbapi import connect

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("fixture", "foundation"), required=True)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--foundation-evidence", type=Path)
    parser.add_argument("--code-commit", required=True)
    parser.add_argument(
        "--mart-set",
        choices=(
            "core",
            "maternal",
            "dq",
            "statistical",
            "extended",
            "infant",
            "cross_tab",
            "outcomes",
            "anthropometry",
        ),
        default="core",
    )
    parser.add_argument("--silver-dq-snapshot", type=int)
    parser.add_argument("--silver-maternal-snapshot", type=int)
    parser.add_argument("--silver-ref-snapshot", type=int)
    parser.add_argument("--core-kpi-snapshot", type=int)
    parser.add_argument("--core-trend-snapshot", type=int)
    parser.add_argument("--silver-namespace", default="silver")
    parser.add_argument("--release-manifest", type=Path)
    parser.add_argument("--validate-built-manifest", type=Path)
    parser.add_argument("--finalize-accepted-manifest", type=Path)
    args = parser.parse_args()
    validate_schema(args.schema)
    validate_silver_namespace(args.silver_namespace)
    profiles = {
        "core": (MODELS, "schema.yml", "mart_acceptance"),
        "maternal": (("mart_maternal_risk",), "maternal_schema.yml", "maternal_acceptance"),
        "dq": (("mart_data_quality",), "dq_schema.yml", "dq_acceptance"),
        "statistical": (("stat_birth_analysis",), "stat_schema.yml", "stat_acceptance"),
        "extended": (
            ("int_extended_factor_partial", "mart_extended_factor_outcome"),
            "extended_schema.yml",
            "extended_acceptance",
        ),
        "infant": (("mart_infant_factor_outcome",), "infant_schema.yml", "infant_acceptance"),
        "cross_tab": (
            ("int_cross_tab_partial", "mart_factor_cross_tab"),
            "cross_tab_schema.yml",
            "cross_tab_acceptance",
        ),
        "outcomes": (
            ("mart_birth_weight_outcome",),
            "outcomes_schema.yml",
            "extended_outcome_acceptance",
        ),
        "anthropometry": (
            ("int_maternal_anthropometry_partial", "mart_maternal_anthropometry_outcome"),
            "anthropometry_schema.yml",
            "anthropometry_acceptance",
        ),
    }
    models, schema_file, acceptance = profiles[args.mart_set]
    required_inputs = required_fields(args.mart_set)
    if not re.fullmatch(r"[0-9a-f]{40}", args.code_commit):
        raise ValueError("Full Git commit required; actual working code is also captured")
    source_schema, publication, snapshots = (
        "gold_test_mart_fixture_input",
        "gold_test_mart_fixture_input",
        {},
    )
    proof_sha256 = None
    proof = {}
    if args.mode == "foundation":
        if args.foundation_evidence is None:
            raise ValueError("Foundation acceptance evidence is mandatory")
        raw = args.foundation_evidence.read_bytes()
        proof_sha256 = hashlib.sha256(raw).hexdigest()
        proof = json.loads(raw)
        source_schema, publication, snapshots = validate_evidence(proof)
        validate_foundation_silver_lineage(proof, args.silver_namespace)
        if args.mart_set == "dq" and (
            args.silver_dq_snapshot is None
            or args.silver_dq_snapshot <= 0
            or args.silver_dq_snapshot != SILVER_DQ_SNAPSHOTS[args.silver_namespace]
            or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", proof.get("gold_contract_version", ""))
        ):
            raise ValueError(
                "DQ requires an explicit reviewed Silver DQ snapshot and Foundation version"
            )
    if source_schema == args.schema:
        raise ValueError("Source and target must differ")
    validate_extended_inputs(
        args.mart_set,
        args.mode,
        args.silver_maternal_snapshot,
        args.release_manifest,
        args.silver_namespace,
    )
    validate_anthropometry_inputs(
        args.mart_set,
        args.mode,
        args.silver_namespace,
        args.silver_maternal_snapshot,
        args.silver_ref_snapshot,
        args.core_kpi_snapshot,
    )
    validate_infant_inputs(args.mart_set, args.mode, args.release_manifest)
    if args.mart_set in ("infant", "cross_tab", "outcomes") and (
        args.core_kpi_snapshot != 6650065257414936580
        or args.core_trend_snapshot != 7096396949359525120
    ):
        raise ValueError("Phase 3I requires the reviewed 0.3.0 core KPI and trend snapshots")
    conn = connect(
        host=os.environ.get("TRINO_HOST", "trino"),
        port=8080,
        user="gold_marts",
        catalog="lakehouse",
    )

    def query(sql: str) -> list[Any]:
        return conn.cursor().execute(sql).fetchall()

    def capture_release_heads() -> dict[str, int]:
        if args.mart_set not in (
            "extended",
            "infant",
            "cross_tab",
            "outcomes",
            "anthropometry",
        ):
            return {}
        release = json.loads(args.release_manifest.read_text(encoding="utf-8"))
        if (
            release.get("release_id") != "gold_release_2021_2024_r1"
            or release.get("status") != "PREPARED_UNPUBLISHED"
            or release.get("publication_activated") is not False
            or release.get("prediction_ready") is not False
            or len(release.get("products", [])) != 8
        ):
            raise ValueError(
                "The mart profile requires the intact immutable Phase 4A release manifest"
            )
        heads = {}
        for product in release["products"]:
            relation = f"{product['namespace']}.{product['table']}"
            rows = query(
                f'SELECT snapshot_id FROM {product["namespace"]}."{product["table"]}$refs" '
                "WHERE name='main'"
            )
            if rows != [[product["snapshot_id"]]]:
                raise RuntimeError(f"Release head changed: {relation}")
            heads[relation] = rows[0][0]
        return heads

    validation_only = args.validate_built_manifest is not None
    exists = query(
        f"SELECT schema_name FROM information_schema.schemata WHERE schema_name='{args.schema}'"
    )
    if bool(exists) != validation_only:
        raise RuntimeError(
            "Build requires a fresh namespace; read-only validation requires an existing one"
        )
    if validation_only and (
        args.mart_set not in ("statistical", "extended", "cross_tab", "outcomes", "anthropometry")
        or args.mode != "foundation"
    ):
        raise ValueError("Read-only retry is limited to completed real products")

    def capture_inputs() -> dict[str, Any]:
        result = {}
        for name, required in required_inputs.items():
            refs = query(
                f"SELECT snapshot_id FROM {source_schema}.\"{name}$refs\" WHERE name='main'"
            )
            if refs != [[snapshots[name]]]:
                raise RuntimeError(f"Foundation snapshot differs from validated evidence: {name}")
            cols = query(
                "SELECT column_name,data_type FROM information_schema.columns "
                f"WHERE table_schema='{source_schema}' AND table_name='{name}' "
                "ORDER BY ordinal_position"
            )
            actual = dict(cols)
            validate_fields(actual, required, name)
            result[name] = {
                "snapshot_id": snapshots[name],
                "columns": cols,
                "schema_sha256": hashlib.sha256(json.dumps(cols).encode()).hexdigest(),
            }
        if args.mart_set in ("extended", "cross_tab", "anthropometry"):
            relation = f'lakehouse."{args.silver_namespace}"."maternal_factor"'
            refs = query(
                f'SELECT snapshot_id FROM "{args.silver_namespace}".'
                "\"maternal_factor$refs\" WHERE name='main'"
            )
            if refs != [[args.silver_maternal_snapshot]]:
                raise RuntimeError("Silver maternal snapshot differs from the reviewed input")
            columns = query(
                "SELECT column_name,data_type FROM information_schema.columns "
                f"WHERE table_schema='{args.silver_namespace}' AND table_name='maternal_factor' "
                "ORDER BY ordinal_position"
            )
            required = (
                ANTHROPOMETRY_FIELDS if args.mart_set == "anthropometry" else EXTENDED_FACTOR_FIELDS
            )
            validate_fields(dict(columns), required, relation)
            result["silver.maternal_factor"] = {
                "snapshot_id": args.silver_maternal_snapshot,
                "columns": columns,
                "schema_sha256": hashlib.sha256(json.dumps(columns).encode()).hexdigest(),
                "catalog": "lakehouse",
                "namespace": args.silver_namespace,
                "relation": relation,
                "contract_versions": query(
                    f"SELECT DISTINCT silver_contract_version FROM {relation} "
                    f"FOR VERSION AS OF {args.silver_maternal_snapshot} "
                    "ORDER BY silver_contract_version"
                ),
            }
        if args.mart_set == "anthropometry":
            relation = f'lakehouse."{args.silver_namespace}"."ref__nchs_code"'
            refs = query(
                f'SELECT snapshot_id FROM "{args.silver_namespace}".'
                "\"ref__nchs_code$refs\" WHERE name='main'"
            )
            if refs != [[args.silver_ref_snapshot]]:
                raise RuntimeError("Silver reference snapshot differs from the reviewed input")
            columns = query(
                "SELECT column_name,data_type FROM information_schema.columns "
                f"WHERE table_schema='{args.silver_namespace}' AND table_name='ref__nchs_code' "
                "ORDER BY ordinal_position"
            )
            validate_fields(dict(columns), ANTHROPOMETRY_REF_FIELDS, relation)
            result["silver.ref__nchs_code"] = {
                "snapshot_id": args.silver_ref_snapshot,
                "columns": columns,
                "schema_sha256": hashlib.sha256(json.dumps(columns).encode()).hexdigest(),
                "catalog": "lakehouse",
                "namespace": args.silver_namespace,
                "relation": relation,
            }
        if args.mart_set == "dq":
            relation = f'lakehouse."{args.silver_namespace}"."dq_metrics"'
            refs = query(
                f'SELECT snapshot_id FROM "{args.silver_namespace}".'
                "\"dq_metrics$refs\" WHERE name='main'"
            )
            if refs != [[args.silver_dq_snapshot]]:
                raise RuntimeError(
                    "Silver DQ snapshot differs from the explicitly reviewed snapshot"
                )
            columns = query(
                "SELECT column_name,data_type FROM information_schema.columns "
                f"WHERE table_schema='{args.silver_namespace}' AND table_name='dq_metrics' "
                "ORDER BY ordinal_position"
            )
            validate_fields(dict(columns), DQ_REQUIRED, relation)
            result["silver.dq_metrics"] = {
                "snapshot_id": args.silver_dq_snapshot,
                "columns": columns,
                "schema_sha256": hashlib.sha256(json.dumps(columns).encode()).hexdigest(),
                "catalog": "lakehouse",
                "namespace": args.silver_namespace,
                "relation": relation,
                "contract_versions": query(
                    f"SELECT DISTINCT silver_contract_version FROM {relation} "
                    f"FOR VERSION AS OF {args.silver_dq_snapshot} ORDER BY silver_contract_version"
                ),
                "raw_rows": query(
                    f"SELECT COUNT(*) FROM {relation} FOR VERSION AS OF {args.silver_dq_snapshot}"
                )[0][0],
            }
        return result

    inputs = capture_inputs() if args.mode == "foundation" else {}
    release_heads_before = capture_release_heads()
    args.evidence_dir.mkdir(parents=True, exist_ok=False)
    variables = {
        "gold_marts_enabled": True,
        "gold_enabled": False,
        "mart_mode": args.mode,
        "mart_schema": args.schema,
        "mart_publication_id": args.schema,
        "foundation_schema": source_schema,
        "foundation_publication_id": publication,
        "foundation_snapshots": snapshots,
        "mart_years": YEARS,
        "mart_set": args.mart_set,
        "gold_silver_namespace": args.silver_namespace,
    }
    if args.mart_set in ("extended", "cross_tab", "anthropometry"):
        variables["extended_maternal_snapshot"] = args.silver_maternal_snapshot
    if args.mart_set == "anthropometry":
        variables["anthropometry_ref_snapshot"] = args.silver_ref_snapshot
        variables["core_kpi_snapshot"] = args.core_kpi_snapshot
    if args.mart_set in ("infant", "cross_tab", "outcomes"):
        variables["core_kpi_snapshot"] = args.core_kpi_snapshot
        variables["core_trend_snapshot"] = args.core_trend_snapshot
    if args.mart_set == "statistical":
        variables["data_years"] = YEARS  # canonical fixtures use the Foundation year variable
    candidate_snapshot_before = None
    candidate_snapshot_sql = (
        f"SELECT snapshot_id FROM {args.schema}.\"{models[-1]}$refs\" WHERE name='main'"
    )
    if validation_only:
        previous = json.loads(args.validate_built_manifest.read_text(encoding="utf-8"))
        previous_variables = variables_with_legacy_namespace(previous["variables"])
        if previous_variables != variables or not evidence_mapping_matches(
            previous["inputs"], inputs
        ):
            raise ValueError(
                "Read-only retry must preserve the exact original variables and source snapshots"
            )
        build_dir = args.validate_built_manifest.parent / successful_mart_build(previous)
        results = json.loads((build_dir / "target/run_results.json").read_text())["results"]
        built = {
            item["unique_id"].split(".")[-1]
            for item in results
            if item["unique_id"].startswith("model.") and item["status"] == "success"
        }
        if built != set(models) or any(
            item["status"] not in ("success", "pass") for item in results
        ):
            raise ValueError("Read-only retry requires a successful full build and schema tests")
        candidate_snapshot_before = query(candidate_snapshot_sql)
    if args.mart_set == "dq":
        flags = {"age_imputed", "flag_demo", "sex_imputed"}
        if args.mode == "foundation":
            flags = set()
            for year in YEARS:
                rows = query(
                    f"SELECT DISTINCT flag FROM {source_schema}.fact_birth_outcome "
                    f"FOR VERSION AS OF {snapshots['fact_birth_outcome']} "
                    "CROSS JOIN UNNEST(quality_flags) AS t(flag) "
                    f"WHERE data_year={year} AND publication_id='{publication}' "
                    "AND flag IS NOT NULL"
                )
                flags.update(row[0] for row in rows)
        if any(not re.fullmatch(r"[a-z][a-z0-9_]*", flag) for flag in flags):
            raise ValueError("Unsupported quality-flag label")
        variables.update(
            {
                "silver_dq_snapshot": args.silver_dq_snapshot or 0,
                "dq_flags": sorted(flags),
                "dq_measured_at": datetime.now(UTC).isoformat(),
                "dq_foundation_contract_version": proof.get("gold_contract_version", "fixture"),
            }
        )
    project = Path(os.environ.get("DBT_PROJECT_DIR", "/opt/datafabric/transform/dbt"))
    files = [
        *project.joinpath("models/gold/marts").rglob("*.*"),
        *project.joinpath("macros").glob("gold_mart*.sql"),
        Path(__file__),
    ]
    manifest: dict[str, Any] = {
        "state": "candidate_unvalidated",
        "publication_created": False,
        "is_safe_for_public_serving": False,
        "variables": variables,
        "inputs": inputs,
        "foundation_evidence_sha256": proof_sha256,
        "code_commit": args.code_commit,
        "implementation": {
            str(p): {
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                "content": p.read_text(encoding="utf-8"),
            }
            for p in files
        },
        "steps": [],
        "validation_only": validation_only,
        "built_manifest": str(args.validate_built_manifest) if validation_only else None,
        "candidate_snapshot_before": candidate_snapshot_before,
        "release_heads_before": release_heads_before,
    }
    manifest_path = args.evidence_dir / "inputs.json"
    dbt = shutil.which("dbt") or "/opt/dbt-venv/bin/dbt"
    finalize_accepted = args.finalize_accepted_manifest is not None
    if finalize_accepted:
        if not validation_only or args.mart_set != "extended":
            raise ValueError("Accepted finalization is limited to read-only Phase 3E validation")
        accepted_raw = args.finalize_accepted_manifest.read_bytes()
        accepted = json.loads(accepted_raw)
        expected_steps = ["01_parse", "02_run-operation", "03_test", "04_run-operation"]
        if (
            variables_with_legacy_namespace(accepted.get("variables", {})) != variables
            or not evidence_mapping_matches(accepted.get("inputs", {}), inputs)
            or [step.get("name") for step in accepted.get("steps", [])] != expected_steps
            or any(step.get("returncode") != 0 for step in accepted["steps"])
            or accepted.get("candidate_snapshot_after") != candidate_snapshot_before
            or "Column 'ptb_pct' cannot be resolved" not in accepted.get("error", "")
        ):
            raise ValueError("Accepted Phase 3E validation evidence is incomplete or incompatible")
        manifest["accepted_validation_evidence"] = {
            "path": str(args.finalize_accepted_manifest),
            "sha256": hashlib.sha256(accepted_raw).hexdigest(),
            "steps": expected_steps,
        }

    def run(
        arguments: list[str], *, overrides: dict[str, Any] | None = None, expected_error: str = ""
    ) -> None:
        step = args.evidence_dir / f"{len(manifest['steps']) + 1:02d}_{arguments[0]}"
        step.mkdir()
        observed: dict[str, Any] = {}
        stop_monitor = threading.Event()
        base = f"http://{os.environ.get('TRINO_HOST', 'trino')}:8080/v1/query"

        def get_json(url: str) -> dict[str, Any] | list[dict[str, Any]]:
            request = urllib.request.Request(url, headers={"X-Trino-User": "dbt"})  # noqa: S310
            with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
                return json.load(response)

        def collect_stats() -> None:
            while not stop_monitor.is_set():
                try:
                    for item in get_json(base):
                        query_id = item["queryId"]
                        if (
                            query_id not in observed
                            and f'."{args.schema}".' in item.get("query", "")
                            and item.get("state") in ("FINISHED", "FAILED")
                            and re.search(r"\b(CREATE TABLE|INSERT INTO)\b", item.get("query", ""))
                        ):
                            info = get_json(base + "/" + query_id)
                            observed[query_id] = {
                                "query_id": query_id,
                                "query": info["query"],
                                "state": info["state"],
                                "queryStats": info["queryStats"],
                            }
                except (OSError, ValueError):
                    pass  # Optional diagnostics; never substitute for acceptance checks.
                stop_monitor.wait(2)

        monitor = threading.Thread(target=collect_stats, daemon=True)
        if args.mart_set == "statistical" and arguments[0] == "build":
            monitor.start()
        start = time.monotonic()
        result = subprocess.run(  # noqa: S603 -- fixed command, no shell
            [
                dbt,
                *arguments,
                "--project-dir",
                str(project),
                "--profiles-dir",
                str(project),
                "--vars",
                json.dumps({**variables, **(overrides or {})}),
                "--no-partial-parse",
            ],
            env={
                **os.environ,
                "DBT_TARGET_PATH": str(step / "target"),
                "DBT_LOG_PATH": str(step / "logs"),
            },
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        elapsed = time.monotonic() - start
        stop_monitor.set()
        if monitor.is_alive():
            monitor.join(timeout=12)
        manifest["steps"].append(
            {
                "name": step.name,
                "elapsed_seconds": elapsed,
                "returncode": result.returncode,
            }
        )
        (step / "console.log").write_text(result.stdout, encoding="utf-8")
        print(
            f"{step.name}: exit={result.returncode}, expected_error={expected_error!r}", flush=True
        )
        if expected_error:
            if not result.returncode or expected_error not in result.stdout:
                raise RuntimeError("Expected safety failure was not observed")
        elif result.returncode:
            print(result.stdout, flush=True)
            raise RuntimeError(f"Failed; no retry or cleanup: {step}")
        if arguments[0] == "build":
            stats = list(observed.values())
            try:
                for item in get_json(base):
                    if item["queryId"] in observed:
                        continue
                    if f'."{args.schema}".' in item.get("query", "") and re.search(
                        r"\b(CREATE TABLE|INSERT INTO)\b", item.get("query", "")
                    ):
                        info = get_json(base + "/" + item["queryId"])
                        stats.append(
                            {
                                "query_id": item["queryId"],
                                "query": info["query"],
                                "state": info["state"],
                                "queryStats": info["queryStats"],
                            }
                        )
            except (OSError, ValueError) as exc:
                stats.append({"unavailable": str(exc)})
            (step / "query-stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")

    try:
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        if not finalize_accepted:
            run(["parse"])
        if args.mart_set == "statistical" and args.mode == "fixture":
            partial_schema = args.schema + "_partial"
            if query(
                "SELECT schema_name FROM information_schema.schemata "
                f"WHERE schema_name='{partial_schema}'"
            ):
                raise RuntimeError("Partial-fixture namespace exists")
            partial = {
                "mart_schema": partial_schema,
                "mart_publication_id": partial_schema,
                "stat_fixture_interrupt": True,
            }
            run(
                ["run", "--select", *models, "--threads", "1"],
                overrides=partial,
                expected_error="Intentional statistical fixture interruption",
            )
            partial_ref = (
                f'SELECT snapshot_id FROM {partial_schema}."stat_birth_analysis$refs" '
                "WHERE name='main'"
            )
            before_partial = query(partial_ref)
            run(
                ["run", "--select", *models, "--threads", "1"],
                overrides=partial,
                expected_error="Refusing existing mart candidate",
            )
            run(
                ["run-operation", "stat_acceptance"],
                overrides=partial,
                expected_error="Stat exact key/multiplicity mismatch",
            )
            if query(partial_ref) != before_partial:
                raise RuntimeError("Partial statistical candidate changed during refusal tests")
            manifest["partial_fixture_rows"] = query(
                f"SELECT COUNT(*) FROM {partial_schema}.stat_birth_analysis"
            )[0][0]
        if args.mart_set == "dq" and args.mode == "fixture":
            for fault, message in (
                ("duplicate_observation", "DQ upstream grain failed"),
                ("bad_denominator", "DQ upstream consistency failed"),
            ):
                run(
                    ["run-operation", "dq_preflight"],
                    overrides={"dq_fixture_fault": fault},
                    expected_error=message,
                )
        preflight = {
            "dq": "dq_preflight",
            "statistical": "stat_preflight",
            "extended": "extended_preflight",
            "anthropometry": "anthropometry_preflight",
            "cross_tab": "cross_tab_preflight",
            "outcomes": "extended_outcome_preflight",
        }.get(args.mart_set, "mart_preflight")
        if not finalize_accepted:
            run(["run-operation", preflight])
            run(["test" if validation_only else "build", "--select", *models, "--threads", "1"])
        schemas = yaml.safe_load((project / "models/gold/marts" / schema_file).read_text())[
            "models"
        ]
        for model in schemas:
            actual = query(
                "SELECT column_name,data_type FROM information_schema.columns "
                f"WHERE table_schema='{args.schema}' AND table_name='{model['name']}'"
            )
            if {n: re.sub(r"varchar\(\d+\)", "varchar", t) for n, t in actual} != {
                c["name"]: c["data_type"] for c in model["columns"]
            }:
                raise RuntimeError(f"Physical mart schema mismatch: {model['name']}")
        if finalize_accepted:
            for model in models:
                run(
                    ["run", "--select", model, "--threads", "1"],
                    expected_error="Refusing existing mart candidate",
                )
        if not finalize_accepted:
            run(["run-operation", acceptance])
        if args.mode == "fixture":
            negative_overrides = [
                {"foundation_publication_id": "gold_test_wrong"},
                {"foundation_snapshots": {"fact_birth_outcome": 1}},
            ]
            if args.mart_set == "dq":
                negative_overrides.append({"silver_dq_snapshot": 1})
            for override in negative_overrides:
                run(
                    ["run-operation", acceptance],
                    overrides=override,
                    expected_error="Mart metadata/rate/serving invariant failed",
                )
        snapshot_sql = (
            f"SELECT snapshot_id FROM {args.schema}.\"{models[-1]}$refs\" WHERE name='main'"
        )
        if not validation_only:
            before = query(snapshot_sql)
            run(
                ["run", "--select", models[-1], "--threads", "1"],
                expected_error="Refusing existing mart candidate",
            )
            if query(snapshot_sql) != before:
                raise RuntimeError("Mart changed during overwrite refusal")
        elif args.mart_set in ("cross_tab", "outcomes"):
            before = {
                model: query(
                    f"SELECT snapshot_id FROM {args.schema}.\"{model}$refs\" WHERE name='main'"
                )
                for model in models
            }
            for model in models:
                run(
                    ["run", "--select", model, "--threads", "1"],
                    expected_error="Refusing existing mart candidate",
                )
            after = {
                model: query(
                    f"SELECT snapshot_id FROM {args.schema}.\"{model}$refs\" WHERE name='main'"
                )
                for model in models
            }
            if after != before:
                raise RuntimeError("Mart product changed during overwrite refusal")
        elif query(candidate_snapshot_sql) != candidate_snapshot_before:
            raise RuntimeError("Product changed during read-only validation")
        manifest["candidate_snapshot_after"] = query(candidate_snapshot_sql)
        manifest["candidate_snapshots_after"] = {
            model: query(
                f"SELECT snapshot_id FROM {args.schema}.\"{model}$refs\" WHERE name='main'"
            )
            for model in models
        }
        if args.mode == "foundation" and capture_inputs() != inputs:
            raise RuntimeError("Foundation changed during mart run")
        if capture_release_heads() != release_heads_before:
            raise RuntimeError("Immutable Phase 4A release changed during mart build")
        manifest["release_heads_after"] = capture_release_heads()
        manifest["counts"] = {
            name: query(f"SELECT COUNT(*) FROM {args.schema}.{name}")[0][0] for name in models
        }
        if args.mart_set == "statistical":
            manifest["coverage_by_year"] = query(
                "SELECT data_year,COUNT(*),COUNT_IF(is_preterm_observed),COUNT_IF(is_lbw_observed),"
                "COUNT_IF(is_mother_age_eligible),COUNT_IF(is_education_eligible),"
                "COUNT_IF(mother_age_status='imputed'),"
                "COUNT_IF(mother_education IS NOT NULL AND NOT is_education_eligible) "
                f"FROM {args.schema}.{models[0]} GROUP BY data_year ORDER BY data_year"
            )
            manifest["state"] = "candidate_validated_not_published"
            print(
                json.dumps({"state": manifest["state"], "counts": manifest["counts"]}), flush=True
            )
            return
        if args.mart_set == "dq":
            manifest["metric_catalog"] = query(
                "SELECT DISTINCT metric_id,metric_family,source_layer,subject_table,"
                "variable,category,unit,denominator_basis "
                f"FROM {args.schema}.{models[0]} ORDER BY metric_id"
            )
            manifest["counts_by_layer_year"] = query(
                "SELECT source_layer,data_year,COUNT(*),COUNT(DISTINCT run_id) "
                f"FROM {args.schema}.{models[0]} "
                "GROUP BY 1,2 ORDER BY 1,2"
            )
            manifest["state"] = "candidate_validated_not_published"
            print(
                json.dumps({"state": manifest["state"], "counts": manifest["counts"]}), flush=True
            )
            return
        if args.mart_set == "extended":
            manifest["coverage_by_year_factor"] = query(
                "SELECT data_year,factor_name,SUM(n_births),SUM(n_factor_eligible),"
                "SUM(n_factor_ineligible),SUM(n_factor_imputed),SUM(n_factor_unknown),"
                "SUM(n_factor_not_reported),SUM(n_factor_not_applicable) "
                f"FROM {args.schema}.{models[-1]} WHERE cohort_id='us_all_exploratory_v1' "
                "GROUP BY 1,2 ORDER BY 1,2"
            )
            manifest["state"] = "candidate_validated_not_published"
            print(
                json.dumps({"state": manifest["state"], "counts": manifest["counts"]}),
                flush=True,
            )
            return
        if args.mart_set == "anthropometry":
            manifest["coverage_by_year_factor"] = query(
                "SELECT data_year,factor_name,SUM(n_births),SUM(n_factor_eligible),"
                "SUM(n_factor_ineligible),SUM(n_factor_unknown),SUM(n_factor_not_reported),"
                "SUM(n_factor_invalid),SUM(n_factor_not_in_layout) "
                f"FROM {args.schema}.{models[-1]} WHERE cohort_id='us_all_exploratory_v1' "
                "GROUP BY 1,2 ORDER BY 1,2"
            )
            reconciliation_sql = (
                "WITH candidate AS (SELECT data_year,cohort_id,factor_name,"
                "SUM(n_births) n_births,SUM(n_preterm) n_preterm,"
                "SUM(n_known_ga) n_known_ga,SUM(n_lbw) n_lbw,SUM(n_known_bw) n_known_bw "
                f"FROM {args.schema}.{models[-1]} GROUP BY 1,2,3), baseline AS ("
                "SELECT data_year,cohort_id,n_births,n_preterm,n_known_ga,n_lbw,n_known_bw "
                "FROM gold_test_marts_2021_2024_030_02.mart_ptb_lbw_rate "
                "FOR VERSION AS OF {{ core_kpi_snapshot }} WHERE stratum_type='all') "
                "SELECT COUNT(*) FROM candidate c JOIN baseline b USING(data_year,cohort_id) "
                "WHERE c.n_births IS DISTINCT FROM b.n_births "
                "OR c.n_preterm IS DISTINCT FROM b.n_preterm "
                "OR c.n_known_ga IS DISTINCT FROM b.n_known_ga "
                "OR c.n_lbw IS DISTINCT FROM b.n_lbw "
                "OR c.n_known_bw IS DISTINCT FROM b.n_known_bw"
            ).replace("{{ core_kpi_snapshot }}", str(args.core_kpi_snapshot))
            mismatches = query(reconciliation_sql)[0][0]
            if mismatches:
                raise RuntimeError(f"Anthropometry KPI reconciliation mismatches: {mismatches}")
            manifest["kpi_reconciliation_mismatches"] = mismatches
            manifest["suppression_profile"] = query(
                "SELECT COUNT(*),COUNT_IF(n_births BETWEEN 1 AND 9),"
                "COUNT_IF(n_preterm BETWEEN 1 AND 9),"
                "COUNT_IF((n_known_ga-n_preterm) BETWEEN 1 AND 9),"
                "COUNT_IF(n_lbw BETWEEN 1 AND 9),"
                "COUNT_IF((n_known_bw-n_lbw) BETWEEN 1 AND 9),"
                "COUNT_IF(is_suppressed IS NOT NULL) "
                f"FROM {args.schema}.{models[-1]}"
            )[0]
            manifest["state"] = "candidate_validated_not_published"
            print(
                json.dumps({"state": manifest["state"], "counts": manifest["counts"]}),
                flush=True,
            )
            return
        if args.mart_set == "infant":
            manifest["coverage_by_year_factor"] = query(
                "SELECT data_year,factor_name,SUM(n_births),SUM(n_factor_eligible),"
                "SUM(n_factor_ineligible),SUM(n_factor_imputed) "
                f"FROM {args.schema}.{models[-1]} WHERE cohort_id='us_all_exploratory_v1' "
                "GROUP BY 1,2 ORDER BY 1,2"
            )
            reconciliation_sql = (
                "WITH infant AS (SELECT data_year,cohort_id,factor_name,SUM(n_births) n_births,"
                "SUM(n_preterm) n_preterm,SUM(n_known_ga) n_known_ga,SUM(n_lbw) n_lbw,"
                "SUM(n_known_bw) n_known_bw "
                f"FROM {args.schema}.{models[-1]} GROUP BY 1,2,3), baseline AS ("
                "SELECT data_year,cohort_id,n_births,n_preterm,n_known_ga,n_lbw,n_known_bw "
                "FROM gold_test_marts_2021_2024_030_02.mart_ptb_lbw_rate "
                "FOR VERSION AS OF {{ core_kpi_snapshot }} WHERE stratum_type='all') "
                "SELECT COUNT(*) FROM infant i JOIN baseline b USING(data_year,cohort_id) WHERE "
                "i.n_births IS DISTINCT FROM b.n_births "
                "OR i.n_preterm IS DISTINCT FROM b.n_preterm "
                "OR i.n_known_ga IS DISTINCT FROM b.n_known_ga OR i.n_lbw IS DISTINCT FROM b.n_lbw "
                "OR i.n_known_bw IS DISTINCT FROM b.n_known_bw"
            )
            reconciliation_sql = reconciliation_sql.replace(
                "{{ core_kpi_snapshot }}", str(args.core_kpi_snapshot)
            )
            mismatches = query(reconciliation_sql)[0][0]
            if mismatches:
                raise RuntimeError(f"Infant KPI reconciliation mismatches: {mismatches}")
            manifest["kpi_reconciliation_mismatches"] = mismatches
            manifest["state"] = "candidate_validated_not_published"
            print(
                json.dumps({"state": manifest["state"], "counts": manifest["counts"]}),
                flush=True,
            )
            return
        if args.mart_set == "cross_tab":
            manifest["coverage_by_year_pair"] = query(
                "SELECT data_year,pair_name,SUM(n_births),SUM(n_pair_eligible),"
                "SUM(n_pair_ineligible),SUM(n_left_imputed),SUM(n_right_imputed),"
                "SUM(n_left_unknown),SUM(n_right_unknown),SUM(n_left_not_reported),"
                "SUM(n_right_not_reported),SUM(n_left_not_applicable),"
                "SUM(n_right_not_applicable) "
                f"FROM {args.schema}.{models[-1]} WHERE cohort_id='us_all_exploratory_v1' "
                "GROUP BY 1,2 ORDER BY 1,2"
            )
            reconciliation_sql = (
                "WITH cross_tabs AS (SELECT data_year,cohort_id,pair_name,SUM(n_births) n_births,"
                "SUM(n_preterm) n_preterm,SUM(n_known_ga) n_known_ga,SUM(n_lbw) n_lbw,"
                "SUM(n_known_bw) n_known_bw "
                f"FROM {args.schema}.{models[-1]} GROUP BY 1,2,3), baseline AS ("
                "SELECT data_year,cohort_id,n_births,n_preterm,n_known_ga,n_lbw,n_known_bw "
                "FROM gold_test_marts_2021_2024_030_02.mart_ptb_lbw_rate "
                "FOR VERSION AS OF {{ core_kpi_snapshot }} WHERE stratum_type='all') "
                "SELECT COUNT(*) FROM cross_tabs c JOIN baseline b "
                "USING(data_year,cohort_id) WHERE "
                "c.n_births IS DISTINCT FROM b.n_births "
                "OR c.n_preterm IS DISTINCT FROM b.n_preterm "
                "OR c.n_known_ga IS DISTINCT FROM b.n_known_ga OR c.n_lbw IS DISTINCT FROM b.n_lbw "
                "OR c.n_known_bw IS DISTINCT FROM b.n_known_bw"
            )
            reconciliation_sql = reconciliation_sql.replace(
                "{{ core_kpi_snapshot }}", str(args.core_kpi_snapshot)
            )
            mismatches = query(reconciliation_sql)[0][0]
            if mismatches:
                raise RuntimeError(f"Cross-tab KPI reconciliation mismatches: {mismatches}")
            manifest["kpi_reconciliation_mismatches"] = mismatches
            manifest["state"] = "candidate_validated_not_published"
            print(
                json.dumps({"state": manifest["state"], "counts": manifest["counts"]}),
                flush=True,
            )
            return
        if args.mart_set == "outcomes":
            manifest["coverage_by_year_cohort"] = query(
                "SELECT data_year,cohort_id,n_births,n_lbw,n_vlbw,n_elbw,n_known_bw,"
                "n_missing_bw,lbw_pct,vlbw_pct,elbw_pct "
                f"FROM {args.schema}.{models[-1]} WHERE period_type='annual' "
                "ORDER BY 1,2"
            )
            reconciliation_sql = (
                "WITH candidate AS (SELECT data_year,cohort_id,period_type,period_key,"
                "n_births,n_lbw,n_known_bw,n_missing_bw "
                f"FROM {args.schema}.{models[-1]}), annual AS ("
                "SELECT data_year,cohort_id,'annual' period_type,'ANNUAL' period_key,"
                "n_births,n_lbw,n_known_bw,n_missing_bw "
                "FROM gold_test_marts_2021_2024_030_02.mart_ptb_lbw_rate "
                "FOR VERSION AS OF {{ core_kpi_snapshot }} WHERE stratum_type='all'), monthly AS ("
                "SELECT data_year,cohort_id,'monthly' period_type,CAST(birth_month_key AS VARCHAR) "
                "period_key,n_births,n_lbw,n_known_bw,n_missing_bw "
                "FROM gold_test_marts_2021_2024_030_02.mart_birth_trend "
                "FOR VERSION AS OF {{ core_trend_snapshot }}), baseline AS ("
                "SELECT * FROM annual UNION ALL SELECT * FROM monthly) "
                "SELECT COUNT(*) FROM candidate c FULL OUTER JOIN baseline b "
                "USING(data_year,cohort_id,period_type,period_key) WHERE "
                "c.n_births IS NULL OR b.n_births IS NULL "
                "OR c.n_births IS DISTINCT FROM b.n_births "
                "OR c.n_lbw IS DISTINCT FROM b.n_lbw "
                "OR c.n_known_bw IS DISTINCT FROM b.n_known_bw "
                "OR c.n_missing_bw IS DISTINCT FROM b.n_missing_bw"
            )
            reconciliation_sql = reconciliation_sql.replace(
                "{{ core_kpi_snapshot }}", str(args.core_kpi_snapshot)
            ).replace("{{ core_trend_snapshot }}", str(args.core_trend_snapshot))
            mismatches = query(reconciliation_sql)[0][0]
            if mismatches:
                raise RuntimeError(f"Extended outcome KPI reconciliation mismatches: {mismatches}")
            manifest["kpi_reconciliation_mismatches"] = mismatches
            manifest["state"] = "candidate_validated_not_published"
            print(
                json.dumps({"state": manifest["state"], "counts": manifest["counts"]}),
                flush=True,
            )
            return
        manifest["kpi_columns"] = [
            "data_year",
            "cohort_id",
            "n_births",
            "n_preterm",
            "n_known_ga",
            "n_missing_ga",
            "ptb_pct",
            "n_lbw",
            "n_known_bw",
            "n_missing_bw",
            "lbw_pct",
        ]
        if args.mart_set in ("maternal", "extended", "anthropometry"):
            manifest["kpi_columns"].append("factor_name")
        manifest["kpi_rows"] = query(
            "SELECT "
            + ",".join(manifest["kpi_columns"])
            + f" FROM {args.schema}.{models[0] if args.mart_set == 'core' else models[-1]} "
            + (
                "ORDER BY data_year,cohort_id,factor_name"
                if args.mart_set == "extended"
                else "WHERE stratum_type='all' ORDER BY data_year,cohort_id"
            )
        )
        manifest["state"] = "candidate_validated_not_published"
        print(json.dumps({"state": manifest["state"], "counts": manifest["counts"]}), flush=True)
    except Exception as exc:
        manifest["state"] = "failed_not_published"
        manifest["error"] = str(exc)
        raise
    finally:
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        conn.close()


if __name__ == "__main__":
    main()
