"""Build a create-only, snapshot-pinned exploratory infant-mortality Gold candidate."""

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
FOUNDATION_SCHEMA = "gold_test_history_2021_2024_030_01"
SNAPSHOTS = {
    "infant_outcome": 4894865713247272759,
    "foundation_fact": 1590019405525355981,
}
SOURCE_RELATIONS = {
    "infant_outcome": "lakehouse.silver_030.infant_outcome",
    "foundation_fact": f"lakehouse.{FOUNDATION_SCHEMA}.fact_birth_outcome",
}
PRODUCTS = (
    "dim_death_age_group",
    "dim_infant_cause_group",
    "fact_infant_death",
    "mart_infant_death_trend",
    "mart_infant_death_profile",
    "mart_infant_mortality_rate",
)
EXPECTED_PERIOD_TOTALS = {
    2023: (19_947, 20_189.999338000598, 3_605_081),
    2024: (19_836, 20_081.001396999796, 3_638_436),
}
Query = Callable[[str], list[tuple[object, ...]]]


def validate_candidate_schema(schema: str) -> None:
    if not re.fullmatch(r"gold_test_infant_mortality_030_[0-9]{2}", schema):
        raise ValueError("Only a fresh gold_test_infant_mortality_030_NN schema is allowed")


def validate_code_commit(code_commit: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", code_commit):
        raise ValueError("A full Git commit hash is required for durable evidence")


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
        or not tests
        or any(entry["status"] != "pass" for entry in tests)
    ):
        raise ValueError(
            "Completed build requires all infant-mortality models and every selected test passing; "
            f"models={sorted(successful_models)}, tests={len(tests)}"
        )
    return {"successful_models": len(successful_models), "passing_tests": len(tests)}


def _json_default(value: object) -> str:
    if isinstance(value, (datetime, Path)):
        return value.isoformat() if isinstance(value, datetime) else str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__} to JSON")


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _quote(identifier: str) -> str:
    if not re.fullmatch(r"[a-z0-9_]+(?:\$refs)?", identifier):
        raise ValueError(f"Unsafe SQL identifier: {identifier}")
    return f'"{identifier}"'


def _capture_heads(query: Query) -> dict[str, int]:
    tables = query(
        "SELECT table_schema, table_name FROM lakehouse.information_schema.tables "
        "WHERE table_catalog='lakehouse' AND table_type='BASE TABLE' "
        "AND (table_schema IN ('silver','silver_030','gold') "
        "OR substr(table_schema,1,5)='gold_') ORDER BY 1,2"
    )
    heads: dict[str, int] = {}
    for schema, table in tables:
        rows = query(
            f"SELECT snapshot_id FROM {_quote(str(schema))}.{_quote(str(table) + '$refs')} "
            "WHERE name='main'"
        )
        if len(rows) != 1:
            raise RuntimeError(f"Could not capture Iceberg head: {schema}.{table}")
        heads[f"{schema}.{table}"] = int(rows[0][0])
    return heads


def _capture_input(query: Query, name: str) -> dict[str, Any]:
    schema, table = (
        (SILVER_NAMESPACE, "infant_outcome")
        if name == "infant_outcome"
        else (FOUNDATION_SCHEMA, "fact_birth_outcome")
    )
    head = query(
        f"SELECT snapshot_id FROM {_quote(schema)}.{_quote(table + '$refs')} WHERE name='main'"
    )
    if head != [[SNAPSHOTS[name]]]:
        raise RuntimeError(f"Reviewed input head changed for {name}: {head}")
    columns = query(
        "SELECT column_name,data_type FROM lakehouse.information_schema.columns "
        f"WHERE table_schema='{schema}' AND table_name='{table}' ORDER BY ordinal_position"
    )
    row_count = query(
        f"SELECT COUNT(*) FROM {_quote(schema)}.{_quote(table)} FOR VERSION AS OF {SNAPSHOTS[name]}"
    )[0][0]
    return {
        "relation": SOURCE_RELATIONS[name],
        "snapshot_id": SNAPSHOTS[name],
        "row_count": row_count,
        "columns": columns,
        "schema_sha256": hashlib.sha256(json.dumps(columns).encode()).hexdigest(),
    }


def _source_profile(query: Query) -> dict[str, Any]:
    source = SOURCE_RELATIONS["infant_outcome"]
    snapshot = SNAPSHOTS["infant_outcome"]
    profile = query(
        "SELECT data_year,source_file_kind,geo_scope,COUNT(*),SUM(sample_weight),"
        "COUNT(DISTINCT record_key),COUNT_IF(age_at_death_status<>'valid'),"
        "COUNT_IF(underlying_cause_icd10 IS NULL),COUNT_IF(cause_recode_130 IS NULL),"
        "COUNT_IF(birth_year<data_year) "
        f"FROM {source} FOR VERSION AS OF {snapshot} GROUP BY 1,2,3 ORDER BY 1,2"
    )
    totals = query(
        "SELECT data_year,COUNT(*),SUM(sample_weight) "
        f"FROM {source} FOR VERSION AS OF {snapshot} WHERE in_us_total GROUP BY 1 ORDER BY 1"
    )
    for year, observed, weighted in totals:
        expected_observed, expected_weighted, _ = EXPECTED_PERIOD_TOTALS[int(year)]
        if observed != expected_observed or abs(weighted - expected_weighted) > 1e-9:
            raise RuntimeError(f"Reviewed US numerator baseline changed: {totals}")
    if sum(row[3] for row in profile) != 40_115 or any(
        row[3] != row[5] or any(row[index] != 0 for index in (6, 7, 8)) for row in profile
    ):
        raise RuntimeError(f"Linked source profile changed: {profile}")
    return {"source_rows": 40_115, "strata": profile, "us_period_totals": totals}


def _run_dbt(schema: str, evidence_dir: Path) -> dict[str, Any]:
    project = Path(os.environ.get("DBT_PROJECT_DIR", "/opt/datafabric/transform/dbt"))
    dbt = shutil.which("dbt") or "/opt/dbt-venv/bin/dbt"
    vars_json = json.dumps(
        {
            "infant_mortality_enabled": True,
            "infant_mortality_schema": schema,
            "infant_mortality_silver_namespace": SILVER_NAMESPACE,
            "infant_mortality_foundation_schema": FOUNDATION_SCHEMA,
            "infant_mortality_snapshots": SNAPSHOTS,
        },
        separators=(",", ":"),
    )
    env = os.environ.copy()
    env["DBT_TARGET_PATH"] = str(evidence_dir / "dbt" / "target")
    env["DBT_LOG_PATH"] = str(evidence_dir / "dbt" / "logs")
    command = [
        dbt,
        "build",
        "--project-dir",
        str(project),
        "--profiles-dir",
        str(project),
        "--select",
        "tag:infant_mortality",
        "--threads",
        "1",
        "--vars",
        vars_json,
    ]
    result = subprocess.run(
        command, cwd=project, env=env, text=True, capture_output=True, check=False
    )
    stdout = evidence_dir / "dbt-build.stdout.log"
    stderr = evidence_dir / "dbt-build.stderr.log"
    stdout.write_text(result.stdout, encoding="utf-8")
    stderr.write_text(result.stderr, encoding="utf-8")
    return {
        "command": command,
        "returncode": result.returncode,
        "stdout": str(stdout),
        "stderr": str(stderr),
    }


def _run_acceptance(query: Query, schema: str, source_columns: list[list[str]]) -> dict[str, Any]:
    source = SOURCE_RELATIONS["infant_outcome"]
    snapshot = SNAPSHOTS["infant_outcome"]
    fields = [str(row[0]) for row in source_columns]
    predicates = " OR ".join(
        f"f.{_quote(field)} IS DISTINCT FROM s.{_quote(field)}" for field in fields
    )
    exact_mismatches = query(
        f"SELECT COUNT(*) FROM {_quote(schema)}.fact_infant_death f FULL OUTER JOIN "
        f"{source} FOR VERSION AS OF {snapshot} s ON f.record_key=s.record_key "
        f"WHERE f.record_key IS NULL OR s.record_key IS NULL OR {predicates}"
    )[0][0]
    relational = query(
        f"SELECT COUNT(*),COUNT(DISTINCT f.record_key),"
        "COUNT_IF(a.death_age_group_key IS NULL),COUNT_IF(c.infant_cause_group_key IS NULL),"
        "COUNT_IF(f.observed_death_count<>1),COUNT_IF(f.weighted_period_death_estimate<1),"
        "COUNT_IF(f.is_safe_for_public_serving) "
        f"FROM {_quote(schema)}.fact_infant_death f "
        f"LEFT JOIN {_quote(schema)}.dim_death_age_group a "
        "ON f.death_age_group_key=a.death_age_group_key "
        f"LEFT JOIN {_quote(schema)}.dim_infant_cause_group c "
        "ON f.infant_cause_group_key=c.infant_cause_group_key"
    )[0]
    if exact_mismatches or relational != [40_115, 40_115, 0, 0, 0, 0, 0]:
        raise RuntimeError(f"Fact acceptance failed: exact={exact_mismatches}, checks={relational}")
    profile_mismatches = query(
        f"WITH p AS (SELECT data_year,population_scope,profile_type,"
        "SUM(observed_linked_deaths) observed,SUM(weighted_period_death_estimate) weighted "
        f"FROM {_quote(schema)}.mart_infant_death_profile GROUP BY 1,2,3), "
        f"t AS (SELECT data_year,population_scope,observed_linked_deaths observed,"
        f"weighted_period_death_estimate weighted FROM {_quote(schema)}.mart_infant_death_trend) "
        "SELECT COUNT(*) FROM p JOIN t USING(data_year,population_scope) "
        "WHERE p.observed<>t.observed OR abs(p.weighted-t.weighted)>1e-9"
    )[0][0]
    rates = query(
        "SELECT data_year,observed_linked_deaths,weighted_period_death_estimate,"
        "live_birth_denominator,mortality_rate_per_1000 "
        f"FROM {_quote(schema)}.mart_infant_mortality_rate "
        "WHERE rate_type='infant_total' AND category_code='all' ORDER BY 1"
    )
    for year, observed, weighted, denominator, rate in rates:
        expected = EXPECTED_PERIOD_TOTALS[int(year)]
        if (
            (observed, denominator) != (expected[0], expected[2])
            or abs(weighted - expected[1]) > 1e-9
            or abs(rate - expected[1] * 1000 / expected[2]) > 1e-12
        ):
            raise RuntimeError(f"US period rate baseline mismatch: {rates}")
    invalid_rate_scope = query(
        f"SELECT COUNT(*) FROM {_quote(schema)}.mart_infant_mortality_rate "
        "WHERE population_scope<>'US_PERIOD' OR mortality_methodology<>'period_not_birth_cohort' "
        "OR denominator_compatibility_status<>'verified_us_period_aggregate'"
    )[0][0]
    if len(rates) != 2 or profile_mismatches or invalid_rate_scope:
        raise RuntimeError(
            "Mart acceptance failed: "
            f"rates={rates}, profile={profile_mismatches}, scope={invalid_rate_scope}"
        )
    suppression = query(
        f"SELECT COUNT_IF(observed_linked_deaths<10),MIN(observed_linked_deaths),"
        f"MAX(observed_linked_deaths) FROM {_quote(schema)}.mart_infant_death_profile"
    )[0]
    rows = {
        table: query(f"SELECT COUNT(*) FROM {_quote(schema)}.{_quote(table)}")[0][0]
        for table in PRODUCTS
    }
    snapshots = {
        table: query(
            f"SELECT snapshot_id FROM {_quote(schema)}.{_quote(table + '$refs')} WHERE name='main'"
        )[0][0]
        for table in PRODUCTS
    }
    return {
        "exact_source_reconciliation_mismatches": exact_mismatches,
        "fact_relationship_checks": relational,
        "profile_rollup_mismatches": profile_mismatches,
        "verified_us_period_rates": rates,
        "invalid_rate_scope_rows": invalid_rate_scope,
        "small_cell_profile": {
            "rows_below_10": suppression[0],
            "minimum_observed": suppression[1],
            "maximum_observed": suppression[2],
            "suppression_applied": False,
        },
        "table_rows": rows,
        "candidate_snapshots": snapshots,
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
    args.evidence_dir.mkdir(parents=True)
    started = time.monotonic()
    manifest: dict[str, Any] = {
        "phase": "6E",
        "state": "candidate_unvalidated",
        "schema": args.schema,
        "products": list(PRODUCTS),
        "source_snapshots": SNAPSHOTS,
        "code_commit": args.code_commit,
        "started_at_utc": datetime.now(UTC).isoformat(),
        "published": False,
        "is_safe_for_public_serving": False,
    }
    implementation_root = Path(os.environ.get("DBT_PROJECT_DIR", "/opt/datafabric/transform/dbt"))
    repository_root = implementation_root.parent.parent
    code_paths = [
        implementation_root / "macros" / "gold_infant_mortality.sql",
        implementation_root / "models" / "gold" / "multisource" / "dim_death_age_group.sql",
        implementation_root / "models" / "gold" / "multisource" / "dim_infant_cause_group.sql",
        implementation_root / "models" / "gold" / "multisource" / "fact_infant_death.sql",
        implementation_root / "models" / "gold" / "multisource" / "mart_infant_death_trend.sql",
        implementation_root / "models" / "gold" / "multisource" / "mart_infant_death_profile.sql",
        implementation_root / "models" / "gold" / "multisource" / "mart_infant_mortality_rate.sql",
        implementation_root / "models" / "gold" / "multisource" / "infant_mortality.yml",
        *sorted(implementation_root.joinpath("tests").glob("gold_infant_mortality_*.sql")),
        implementation_root.parent / "jobs" / "gold_infant_mortality.py",
    ]
    manifest["implementation_files"] = {
        str(path.relative_to(repository_root)): _sha256_file(path) for path in code_paths
    }
    try:
        connection = connect(
            host=os.environ.get("TRINO_HOST", "trino"),
            port=int(os.environ.get("TRINO_PORT", "8080")),
            user="gold_infant_mortality",
            catalog="lakehouse",
            schema=SILVER_NAMESPACE,
        )

        def query(sql: str) -> list[Any]:
            return connection.cursor().execute(sql).fetchall()

        if args.validate_existing is not None:
            original = json.loads(
                (args.validate_existing / "failure.json").read_text(encoding="utf-8")
            )
            if (
                original.get("schema") != args.schema
                or original.get("code_commit") != args.code_commit
                or original.get("source_snapshots") != SNAPSHOTS
                or original.get("dbt_build", {}).get("returncode") != 0
            ):
                raise ValueError("Existing candidate evidence does not match this validation")
            results = json.loads(
                (args.validate_existing / "dbt" / "target" / "run_results.json").read_text(
                    encoding="utf-8"
                )
            )
            manifest["dbt_summary"] = validate_completed_dbt_build(results)
            manifest["validation_only"] = True
            manifest["build_evidence"] = str(args.validate_existing)
            manifest["initial_runner_failure"] = original.get("failure")
            manifest["inputs"] = {name: _capture_input(query, name) for name in SNAPSHOTS}
            for name, captured in manifest["inputs"].items():
                prior = original.get("inputs", {}).get(name, {})
                if any(
                    captured.get(key) != prior.get(key)
                    for key in ("snapshot_id", "row_count", "schema_sha256")
                ):
                    raise RuntimeError(f"Input evidence changed since build: {name}")
            manifest["source_profile"] = _source_profile(query)
            heads_before = _capture_heads(query)
            candidate_before = {
                relation: snapshot
                for relation, snapshot in heads_before.items()
                if relation.startswith(f"{args.schema}.")
            }
            preserved_before = {
                relation: snapshot
                for relation, snapshot in heads_before.items()
                if not relation.startswith(f"{args.schema}.")
            }
            if preserved_before != original.get("existing_heads_before"):
                raise RuntimeError("Pre-existing heads no longer match the build baseline")
            expected = {f"{args.schema}.{table}" for table in PRODUCTS}
            if set(candidate_before) != expected:
                raise RuntimeError("Existing candidate table set is incomplete")
            acceptance = _run_acceptance(
                query, args.schema, manifest["inputs"]["infant_outcome"]["columns"]
            )
            heads_after = _capture_heads(query)
            candidate_after = {
                relation: snapshot
                for relation, snapshot in heads_after.items()
                if relation.startswith(f"{args.schema}.")
            }
            preserved_after = {
                relation: snapshot
                for relation, snapshot in heads_after.items()
                if not relation.startswith(f"{args.schema}.")
            }
            if candidate_after != candidate_before or preserved_after != preserved_before:
                raise RuntimeError("Iceberg heads changed during read-only validation")
            manifest.update(
                {
                    "state": "candidate_validated_not_published",
                    "acceptance": acceptance,
                    "candidate_heads_before": candidate_before,
                    "candidate_heads_after": candidate_after,
                    "existing_heads_before": preserved_before,
                    "existing_heads_after": preserved_after,
                    "preservation": {
                        "existing_head_count": len(preserved_after),
                        "mismatches": 0,
                        "unchanged": True,
                    },
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "completed_at_utc": datetime.now(UTC).isoformat(),
                }
            )
            (args.evidence_dir / "acceptance.json").write_text(
                json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
            )
            print(
                json.dumps(
                    {
                        "state": manifest["state"],
                        "schema": args.schema,
                        "table_rows": acceptance["table_rows"],
                        "preserved_heads": len(preserved_after),
                        "evidence": str(args.evidence_dir),
                        "validation_only": True,
                    }
                ),
                flush=True,
            )
            return

        exists = query(
            "SELECT COUNT(*) FROM lakehouse.information_schema.schemata "
            f"WHERE schema_name='{args.schema}'"
        )[0][0]
        if exists:
            raise RuntimeError(f"Candidate schema already exists: {args.schema}")
        manifest["inputs"] = {name: _capture_input(query, name) for name in SNAPSHOTS}
        manifest["source_profile"] = _source_profile(query)
        manifest["existing_heads_before"] = _capture_heads(query)
        (args.evidence_dir / "inputs.json").write_text(
            json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
        )
        build = _run_dbt(args.schema, args.evidence_dir)
        manifest["dbt_build"] = build
        if build["returncode"]:
            raise RuntimeError(f"dbt build failed; see {build['stdout']}")
        results = json.loads(
            (args.evidence_dir / "dbt" / "target" / "run_results.json").read_text(encoding="utf-8")
        )
        manifest["dbt_summary"] = validate_completed_dbt_build(results)
        acceptance = _run_acceptance(
            query, args.schema, manifest["inputs"]["infant_outcome"]["columns"]
        )
        heads_after = _capture_heads(query)
        preserved = {
            relation: snapshot
            for relation, snapshot in heads_after.items()
            if not relation.startswith(f"{args.schema}.")
        }
        if preserved != manifest["existing_heads_before"]:
            raise RuntimeError("Pre-existing Silver/Gold heads changed during build")
        actual = {relation for relation in heads_after if relation.startswith(f"{args.schema}.")}
        expected = {f"{args.schema}.{table}" for table in PRODUCTS}
        if actual != expected:
            raise RuntimeError(
                f"Candidate table set mismatch: expected={expected}, actual={actual}"
            )
        manifest.update(
            {
                "state": "candidate_validated_not_published",
                "acceptance": acceptance,
                "existing_heads_after": preserved,
                "preservation": {
                    "existing_head_count": len(preserved),
                    "mismatches": 0,
                    "unchanged": True,
                },
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "completed_at_utc": datetime.now(UTC).isoformat(),
            }
        )
        (args.evidence_dir / "acceptance.json").write_text(
            json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
        )
        print(
            json.dumps(
                {
                    "state": manifest["state"],
                    "schema": args.schema,
                    "table_rows": acceptance["table_rows"],
                    "preserved_heads": len(preserved),
                    "evidence": str(args.evidence_dir),
                }
            ),
            flush=True,
        )
    except Exception as exc:
        manifest["state"] = "failed"
        manifest["failure"] = f"{type(exc).__name__}: {exc}"
        manifest["elapsed_seconds"] = round(time.monotonic() - started, 3)
        (args.evidence_dir / "failure.json").write_text(
            json.dumps(manifest, indent=2, default=_json_default), encoding="utf-8"
        )
        raise


if __name__ == "__main__":
    main()
