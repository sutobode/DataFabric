"""Build and validate create-only Gold candidates; never publish or modify Silver.

Run inside the airflow image with --no-deps --entrypoint python. All dbt artifacts
go to an explicitly mounted evidence directory. A new schema is required per run.
"""

# SQL identifiers are either fixed constants or validated gold_test_* names.
# ruff: noqa: S608

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

TABLES = ("birth_event", "maternal_factor", "ref__nchs_code")
MODELS = ("dim_birth_month", "dim_mother_education", "fact_birth_outcome")
REVIEWED_PACKAGE_SHA256 = "8bbd2e76c3ced67d2d32c5330b4eec83ffa2fb047a064334b59162db456e60cc"
FAULTS = {
    "noncanonical_key": "Non-canonical record_key; binary join is unsafe",
    "missing_maternal": "Exact key/multiplicity failure",
    "duplicate_maternal": "Exact key/multiplicity failure",
    "lineage": "Silver lineage/status/year invariant failed",
    "label_overlap": "Education label coverage/overlap failed",
}


def validate_schema(schema: str) -> None:
    if not re.fullmatch(r"gold_test_[a-z0-9_]+", schema):
        raise ValueError("Only a fresh gold_test_* schema is allowed")


def main() -> None:
    import yaml
    from trino.dbapi import connect

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("fixture", "silver"), required=True)
    parser.add_argument("--schema", required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--package-sha256", default="")
    parser.add_argument("--code-commit", required=True)
    args = parser.parse_args()
    validate_schema(args.schema)
    if not re.fullmatch(r"[0-9a-f]{40}", args.code_commit):
        raise ValueError(
            "code-commit must be the full reviewed Git commit; working diff saved separately"
        )
    if args.mode == "silver" and not re.fullmatch(r"[0-9a-f]{64}", args.package_sha256):
        raise ValueError("Silver mode requires the previously verified package SHA-256")

    connection = connect(
        host=os.environ.get("TRINO_HOST", "trino"),
        port=int(os.environ.get("TRINO_PORT", "8080")),
        user="gold_foundation",
        catalog="lakehouse",
        schema="silver",
    )

    def query(sql: str) -> list[Any]:
        return connection.cursor().execute(sql).fetchall()

    schema_check = (
        f"SELECT schema_name FROM information_schema.schemata WHERE schema_name = '{args.schema}'"
    )
    if query(schema_check):
        raise RuntimeError("Candidate schema already exists; refusing any build")
    args.evidence_dir.mkdir(parents=True, exist_ok=False)
    variables: dict[str, Any] = {
        "gold_enabled": True,
        "gold_candidate_schema": args.schema,
        "gold_publication_id": args.schema,
        "gold_input_mode": args.mode,
        "gold_package_sha256": args.package_sha256,
        "gold_loaded_at": datetime.now(UTC).isoformat(),
        "data_years": [2021],
    }

    def capture_inputs() -> dict[str, Any]:
        inputs = {}
        for table in TABLES:
            snapshots = query(
                f"SELECT snapshot_id FROM silver.\"{table}$refs\" WHERE name = 'main'"
            )
            if len(snapshots) != 1:
                raise RuntimeError(f"Missing current snapshot: {table}")
            columns = query(
                "SELECT column_name, data_type FROM information_schema.columns "
                f"WHERE table_schema = 'silver' AND table_name = '{table}' "
                "ORDER BY ordinal_position"
            )
            inputs[table] = {
                "snapshot_id": snapshots[0][0],
                "schema_sha256": hashlib.sha256(json.dumps(columns).encode()).hexdigest(),
                "columns": columns,
            }
        return inputs

    inputs = capture_inputs() if args.mode == "silver" else {}
    variables["gold_snapshots"] = {name: info["snapshot_id"] for name, info in inputs.items()}
    manifest = {
        "state": "candidate_unvalidated",
        "variables": variables,
        "inputs": inputs,
        "package_sha256": args.package_sha256 or None,
        "code_commit": args.code_commit,
        "gold_contract_version": "0.1.0",
        "silver_interface_contract_version": "0.2.1",
        "silver_row_versions": {
            table: query(
                f"SELECT DISTINCT silver_contract_version FROM silver.{table} "
                f"FOR VERSION AS OF {inputs[table]['snapshot_id']} WHERE data_year = 2021"
            )
            for table in TABLES[:2]
        }
        if args.mode == "silver"
        else {},
        "publication_created": False,
    }
    manifest_path = args.evidence_dir / "inputs.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    dbt = shutil.which("dbt") or "/opt/dbt-venv/bin/dbt"
    project = os.environ.get("DBT_PROJECT_DIR", "/opt/datafabric/transform/dbt")
    # Preserve the actual uncommitted implementation used, not merely its base commit.
    project_path = Path(project)
    code_files = [
        *project_path.joinpath("models/gold").rglob("*.sql"),
        project_path / "models/gold/schema.yml",
        *project_path.joinpath("macros").glob("gold_*.sql"),
        Path(__file__),
    ]
    manifest["implementation"] = {
        str(path): {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "content": path.read_text(encoding="utf-8"),
        }
        for path in code_files
    }
    sequence = 0
    manifest["steps"] = []

    def run_dbt(
        arguments: list[str],
        *,
        fault: str = "",
        expected_error: str = "",
        overrides: dict[str, Any] | None = None,
    ) -> None:
        nonlocal sequence
        sequence += 1
        step = args.evidence_dir / f"{sequence:02d}_{arguments[0]}_{fault or 'normal'}"
        step.mkdir()
        current = {**variables, "gold_fixture_fault": fault, **(overrides or {})}
        env = {
            **os.environ,
            "DBT_TARGET_PATH": str(step / "target"),
            "DBT_LOG_PATH": str(step / "logs"),
        }
        started = time.monotonic()
        result = subprocess.run(  # noqa: S603 -- fixed dbt command, no shell
            [
                dbt,
                *arguments,
                "--project-dir",
                project,
                "--profiles-dir",
                project,
                "--vars",
                json.dumps(current),
                "--no-partial-parse",
            ],
            env=env,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        manifest["steps"].append(
            {
                "name": step.name,
                "elapsed_seconds": round(time.monotonic() - started, 3),
                "returncode": result.returncode,
            }
        )
        # Read-only diagnostics; unavailable/expired query stats do not change acceptance.
        diagnostics = []
        log = step / "logs/dbt.log"
        if log.exists():
            ids = re.findall(r"Trino query id: (\w+)", log.read_text(encoding="utf-8"))
            base_url = f"http://{os.environ.get('TRINO_HOST', 'trino')}:8080/v1/query"
            try:
                request = urllib.request.Request(base_url, headers={"X-Trino-User": "dbt"})
                with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
                    recent = json.load(response)
                ids.extend(
                    item["queryId"]
                    for item in recent
                    if current["gold_candidate_schema"] in item.get("query", "")
                    and re.search(r"\b(CREATE TABLE|INSERT INTO)\b", item.get("query", ""))
                )
            except (OSError, ValueError) as exc:
                diagnostics.append({"listing_unavailable": str(exc)})
            for query_id in dict.fromkeys(ids):
                url = f"http://{os.environ.get('TRINO_HOST', 'trino')}:8080/v1/query/{query_id}"
                try:
                    request = urllib.request.Request(url, headers={"X-Trino-User": "dbt"})
                    with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
                        info = json.load(response)
                    diagnostics.append(
                        {
                            "query_id": query_id,
                            "query": info.get("query"),
                            "queryStats": info.get("queryStats"),
                            "state": info.get("state"),
                        }
                    )
                except (OSError, ValueError) as exc:
                    diagnostics.append({"query_id": query_id, "unavailable": str(exc)})
        (step / "query-stats.json").write_text(json.dumps(diagnostics, indent=2), encoding="utf-8")
        (step / "console.log").write_text(result.stdout, encoding="utf-8")
        print(
            f"{step.name}: exit={result.returncode}; expected_error={expected_error!r}", flush=True
        )
        if expected_error:
            if result.returncode == 0 or expected_error not in result.stdout:
                raise RuntimeError(f"Expected refusal not observed: {expected_error}")
        elif result.returncode:
            print(result.stdout, flush=True)
            raise RuntimeError(f"dbt failed; candidate retained, see {step}")

    try:
        run_dbt(["parse"])
        if args.mode == "fixture":
            for fault, reason in FAULTS.items():
                run_dbt(["run-operation", "gold_preflight"], fault=fault, expected_error=reason)
            reviewed = {
                "gold_fixture_version": "0.1.4",
                "gold_package_sha256": REVIEWED_PACKAGE_SHA256,
                "gold_snapshots": {
                    "birth_event": 8288343443242429313,
                    "maternal_factor": 4595227908151560540,
                    "ref__nchs_code": 6200340540887172668,
                },
            }
            for override in (
                {"gold_fixture_version": "0.1.4"},
                {**reviewed, "gold_package_sha256": "0" * 64},
                {**reviewed, "gold_snapshots": {}},
                {**reviewed, "gold_fixture_version": "9.9.9"},
            ):
                run_dbt(
                    ["run-operation", "gold_preflight"],
                    overrides=override,
                    expected_error="Silver lineage/status/year invariant failed",
                )
            run_dbt(["run-operation", "gold_preflight"], overrides=reviewed)
            interrupted_schema = args.schema + "_interrupted"
            if query(
                "SELECT schema_name FROM information_schema.schemata "
                f"WHERE schema_name = '{interrupted_schema}'"
            ):
                raise RuntimeError("Interruption-test schema already exists")
            interrupted = {
                "gold_candidate_schema": interrupted_schema,
                "gold_publication_id": interrupted_schema,
                "gold_fixture_stop_after_bucket": "3",
            }
            run_dbt(
                ["run", "--select", "fact_birth_outcome", "--threads", "1"],
                overrides=interrupted,
                expected_error="Intentional fixture interruption after batch 3",
            )
            partial_rows = query(f"SELECT COUNT(*) FROM {interrupted_schema}.fact_birth_outcome")
            partial_count = partial_rows[0][0]
            if not 0 < partial_count < 10:
                raise RuntimeError("Interruption fixture did not create a partial candidate")
            partial_snapshot_sql = (
                f'SELECT snapshot_id FROM {interrupted_schema}."fact_birth_outcome$refs" '
                "WHERE name = 'main'"
            )
            partial_snapshot = query(partial_snapshot_sql)
            run_dbt(
                ["run", "--select", "fact_birth_outcome", "--threads", "1"],
                overrides=interrupted,
                expected_error="Refusing existing candidate",
            )
            run_dbt(
                ["run-operation", "gold_acceptance"],
                overrides=interrupted,
                expected_error="Exact key/multiplicity failure",
            )
            if query(partial_snapshot_sql) != partial_snapshot:
                raise RuntimeError("Partial candidate changed during restart refusal")
            manifest["interruption_test"] = {
                "schema": interrupted_schema,
                "rows": partial_count,
                "snapshot_unchanged": True,
            }
        run_dbt(["run-operation", "gold_preflight"])
        # Preflight must be read-only, including negative cases.
        if query(schema_check):
            raise RuntimeError("Unexpected schema created during read-only preflight")
        run_dbt(["build", "--select", *MODELS, "--threads", "1"])
        expected_models = yaml.safe_load(
            (project_path / "models/gold/schema.yml").read_text(encoding="utf-8")
        )["models"]
        for model in expected_models:
            actual = query(
                "SELECT column_name, data_type FROM information_schema.columns "
                f"WHERE table_schema = '{args.schema}' AND table_name = '{model['name']}'"
            )
            actual_types = {name: re.sub(r"varchar\(\d+\)", "varchar", typ) for name, typ in actual}
            expected_types = {column["name"]: column["data_type"] for column in model["columns"]}
            if actual_types != expected_types:
                raise RuntimeError(f"Physical schema differs from contract: {model['name']}")
        run_dbt(["run-operation", "gold_acceptance"])
        if args.mode == "fixture":
            run_dbt(
                ["run-operation", "gold_acceptance"],
                overrides={"gold_publication_id": "wrong_publication"},
                expected_error="Publication mismatch",
            )
        snapshot_check = (
            f"SELECT snapshot_id FROM {args.schema}.\"dim_birth_month$refs\" WHERE name = 'main'"
        )
        before = query(snapshot_check)
        run_dbt(
            ["run", "--select", "dim_birth_month", "--threads", "1"],
            expected_error="Refusing existing candidate",
        )
        after = query(snapshot_check)
        if before != after:
            raise RuntimeError("Existing candidate changed during refusal test")
        if args.mode == "silver" and capture_inputs() != inputs:
            raise RuntimeError("Silver changed during run; candidate cannot be accepted")
        manifest["counts"] = {
            model: query(f"SELECT COUNT(*) FROM {args.schema}.{model}")[0][0] for model in MODELS
        }
        manifest["state"] = "candidate_validated_not_published"
        print(json.dumps({"state": manifest["state"], "counts": manifest["counts"]}), flush=True)
    except Exception as exc:
        manifest["state"] = "failed_not_published"
        manifest["error"] = str(exc)
        raise
    finally:
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        connection.close()


if __name__ == "__main__":
    main()
