"""Freeze local evidence and validate an unpublished logical release using SELECT only.

No publication, table writes, cleanup, or in-place artifact updates are implemented.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# SQL identifiers come only from the fixed product registry and validated names.
# ruff: noqa: S608
FOUNDATION = "gold_test_history_2021_2024_01"
GIT = shutil.which("git")
GROUPS = {
    "foundation": {
        "schema": FOUNDATION,
        "capture": "gold_history_2021_2024_validation_02",
        "models": {
            "dim_birth_month": 48,
            "dim_mother_education": 72,
            "fact_birth_outcome": 14681046,
        },
        "tests": 48,
        "marker": "Gold acceptance passed",
        "contracts": {"gold_contract_version": "0.1.0"},
    },
    "core": {
        "schema": "gold_test_marts_2021_2024_01",
        "capture": "gold_marts_2021_2024_01",
        "models": {"mart_ptb_lbw_rate": 132, "mart_birth_trend": 144},
        "tests": 56,
        "marker": "Mart acceptance passed",
        "contracts": {"kpi_contract_version": "exploratory_0.1.0"},
    },
    "maternal": {
        "schema": "gold_test_maternal_2021_2024_01",
        "capture": "gold_maternal_2021_2024_01",
        "models": {"mart_maternal_risk": 792},
        "tests": 31,
        "marker": "Maternal descriptive acceptance passed",
        "contracts": {
            "kpi_contract_version": "exploratory_0.1.0",
            "factor_contract_version": "maternal_descriptive_0.1.0",
        },
    },
    "dq": {
        "schema": "gold_test_dq_2021_2024_01",
        "capture": "gold_dq_2021_2024_01",
        "models": {"mart_data_quality": 1364},
        "tests": 28,
        "marker": "DQ acceptance passed",
        "contracts": {"metric_contract_version": "dq_exploratory_0.1.0"},
    },
    "statistical": {
        "schema": "gold_test_stat_2021_2024_01",
        "capture": "gold_stat_2021_2024_validation_02",
        "models": {"stat_birth_analysis": 14681046},
        "tests": 37,
        "marker": "Statistical product accepted",
        "contracts": {"analysis_contract_version": "birth_analysis_0.1.0"},
    },
}
DOC_SNAPSHOTS = {
    "mart_ptb_lbw_rate": ("docs/gold/phase3a-results.md", r"`mart_ptb_lbw_rate`:\s*\*\*(\d+)\*\*"),
    "mart_birth_trend": ("docs/gold/phase3a-results.md", r"`mart_birth_trend`:\s*\*\*(\d+)\*\*"),
    "mart_maternal_risk": ("docs/gold/phase3b-results.md", r"mart snapshot\s+\*\*(\d+)\*\*"),
    "mart_data_quality": ("docs/gold/phase3c-results.md", r"Output snapshot:\s*\*\*(\d+)\*\*"),
}
ROLE_APPROVALS = (
    "M2_source_lineage",
    "M3_release_governance",
    "M4_business",
    "M5_prediction",
    "M6_public_serving",
)
DQ_LINEAGE = "Separate Gold completeness and Silver run/file history; no run-to-Foundation mapping"


class ReleaseError(ValueError):
    pass


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def canonical_hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def external_lineage(info: dict[str, Any]) -> dict[str, Any]:
    lineage = {
        "snapshot_id": info["snapshot_id"],
        "schema_sha256": info["schema_sha256"],
    }
    for key in ("catalog", "namespace", "relation", "contract_versions"):
        if key in info:
            lineage[key] = info[key]
    return lineage


def new_json(path: Path, value: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def checked_path(root: Path, relative: str) -> Path:
    if "\\" in relative or Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ReleaseError("Unsafe artifact path")
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ReleaseError("Artifact escapes release bundle")
    return path


def validate_manifest_shape(manifest: dict[str, Any]) -> None:
    if (
        manifest.get("manifest_version") != "1.0.0"
        or manifest.get("status") != "PREPARED_UNPUBLISHED"
    ):
        raise ReleaseError("Manifest is incomplete or unsupported")
    if (
        manifest.get("publication_activated") is not False
        or manifest.get("public_serving_eligible") is not False
    ):
        raise ReleaseError("Phase 4A cannot activate publication/serving")
    if manifest.get("prediction_ready") is not False:
        raise ReleaseError("Prediction approval is not available")
    if manifest.get("approvals") != dict.fromkeys(ROLE_APPROVALS, "OPEN"):
        raise ReleaseError("Phase 4A does not accept invented/changed approval states")
    expected = {f"{g}.{t}" for g, spec in GROUPS.items() for t in spec["models"]}
    products = manifest.get("products", [])
    if len(products) != 8 or {p["id"] for p in products} != expected:
        raise ReleaseError("Exactly the eight declared products are required")
    for p in products:
        spec = GROUPS[p["group"]]
        if (
            p["id"] != f"{p['group']}.{p['table']}"
            or p["table"] not in spec["models"]
            or p["catalog"] != "lakehouse"
            or p["namespace"] != spec["schema"]
            or p["publication_id"] != spec["schema"]
            or p["contracts"] != spec["contracts"]
            or p["expected_rows"] != spec["models"][p["table"]]
        ):
            raise ReleaseError(f"Product identity/contract mismatch: {p['id']}")
        if type(p["snapshot_id"]) is not int or not 0 < p["snapshot_id"] < 2**63:
            raise ReleaseError("Invalid snapshot ID")
        if p["public_serving_eligible"] is not False or p["prediction_ready"] is not False:
            raise ReleaseError("No product in this release is public/prediction-ready")
        micro = p["table"] in ("fact_birth_outcome", "stat_birth_analysis")
        audience = "M5_INTERNAL" if p["table"] == "stat_birth_analysis" else "INTERNAL_UNPUBLISHED"
        if p["contains_microdata"] != micro or p["audience"] != audience:
            raise ReleaseError(
                "Statistical/Foundation microdata cannot be reclassified for public serving"
            )
        if canonical_hash(p["schema"]) != p["schema_sha256"]:
            raise ReleaseError("Invalid schema fingerprint")
    foundation = {p["table"]: p["snapshot_id"] for p in products if p["group"] == "foundation"}
    for p in products:
        if p["group"] != "foundation" and p["foundation_dependency"] != {
            "publication_id": FOUNDATION,
            "contract_version": "0.1.0",
            "snapshots": foundation,
        }:
            raise ReleaseError("Wrong Foundation dependency version/snapshots")


def validate_retained_evidence(manifest: dict[str, Any], bundle: Path) -> dict[str, Any]:
    for relative, info in manifest["artifacts"].items():
        path = checked_path(bundle, relative)
        if (
            not path.is_file()
            or path.stat().st_size != info["size_bytes"]
            or digest(path) != info["sha256"]
        ):
            raise ReleaseError(f"Missing/altered retained evidence: {relative}")
    inventory = checked_path(bundle, manifest["inventory"]["path"])
    if not inventory.is_file() or digest(inventory) != manifest["inventory"]["sha256"]:
        raise ReleaseError("Missing/altered inventory")

    def load(relative: str) -> dict[str, Any]:
        if relative not in manifest["artifacts"]:
            raise ReleaseError(f"Unregistered evidence reference: {relative}")
        return json.loads(checked_path(bundle, relative).read_text(encoding="utf-8"))

    foundation = {
        p["table"]: p["snapshot_id"] for p in manifest["products"] if p["group"] == "foundation"
    }
    foundation_ref = next(
        p["acceptance_evidence"] for p in manifest["products"] if p["group"] == "foundation"
    )
    foundation_sha = manifest["artifacts"][foundation_ref]["sha256"]
    groups_checked = {}
    for p in manifest["products"]:
        spec = GROUPS[p["group"]]
        primary, build = load(p["acceptance_evidence"]), load(p["build_evidence"])
        require_acceptance(primary)
        variables = primary["variables"]
        pub = variables.get("gold_publication_id", variables.get("mart_publication_id"))
        schema = variables.get("gold_candidate_schema", variables.get("mart_schema"))
        years = variables.get("data_years", variables.get("mart_years"))
        if (
            pub != p["publication_id"]
            or schema != p["namespace"]
            or years != [2021, 2022, 2023, 2024]
        ):
            raise ReleaseError("Evidence publication/year mismatch")
        mode = variables.get("gold_input_mode", variables.get("mart_mode"))
        if mode != ("silver" if p["group"] == "foundation" else "foundation"):
            raise ReleaseError("Fixture inputs cannot enter a real release")
        if (
            primary["counts"].get(p["table"]) != p["expected_rows"]
            or variables != build["variables"]
        ):
            raise ReleaseError("Build/acceptance identity or count mismatch")
        if (
            implementation_identity(build) != p["build_code"]
            or implementation_identity(primary) != p["acceptance_code"]
        ):
            raise ReleaseError("Captured code identity differs from manifest")
        result_check(load(p["build_results"]), spec, True)
        successful_build(build)
        dbt_manifest = load(p["dbt_manifest"])
        columns = dbt_manifest["nodes"][f"model.datafabric.{p['table']}"]["columns"]
        if normalize_schema({n: c["data_type"] for n, c in columns.items()}) != p["schema"]:
            raise ReleaseError("Declared schema differs from accepted build schema")
        matched = []
        root = str(Path(p["acceptance_evidence"]).parent).replace("\\", "/")
        for step in primary["steps"]:
            console = f"{root}/{step['name']}/console.log"
            if console not in manifest["artifacts"]:
                raise ReleaseError("Missing acceptance console evidence")
            text = checked_path(bundle, console).read_text(encoding="utf-8")
            if step["returncode"] == 0 and spec["marker"] in text:
                matched.append(console)
            if step["name"].split("_")[1:2] == ["test"] and step["returncode"] == 0:
                result_check(load(f"{root}/{step['name']}/target/run_results.json"), spec, False)
            if step["returncode"] != 0 and "Refusing existing" not in text:
                raise ReleaseError("Unexpected failed step in primary acceptance evidence")
        if len(matched) != 1:
            raise ReleaseError("Missing unique successful full acceptance")
        if p["group"] == "foundation":
            if (
                primary.get("gold_contract_version") != "0.1.0"
                or p["foundation_dependency"] is not None
            ):
                raise ReleaseError("Wrong Foundation contract/dependency")
            expected_sid = primary["candidate_snapshots_after"][p["table"]][0][0]
        elif p["group"] == "statistical":
            expected_sid = primary["candidate_snapshot_after"][0][0]
        else:
            doc, pattern = DOC_SNAPSHOTS[p["table"]]
            if p["snapshot_attestation"] != doc or doc not in manifest["artifacts"]:
                raise ReleaseError("Missing historical snapshot attestation")
            values = re.findall(
                pattern, checked_path(bundle, doc).read_text(encoding="utf-8"), re.I
            )
            if len(values) != 1:
                raise ReleaseError("Ambiguous historical snapshot attestation")
            expected_sid = int(values[0])
        require_snapshot_match(expected_sid, p["snapshot_id"])
        if p["group"] != "foundation":
            expected_dependency = {
                "publication_id": FOUNDATION,
                "contract_version": "0.1.0",
                "snapshots": foundation,
            }
            if p["foundation_dependency"] != expected_dependency:
                raise ReleaseError("Wrong Foundation dependency version/snapshots")
            if (
                variables["foundation_publication_id"] != FOUNDATION
                or variables["foundation_snapshots"] != foundation
            ):
                raise ReleaseError("Cross-product Foundation lineage mismatch")
            if primary.get("foundation_evidence_sha256") != foundation_sha:
                raise ReleaseError("Foundation evidence hash is not the validated bundle")
        if p["group"] == "dq" and p.get("lineage_rule") != DQ_LINEAGE:
            raise ReleaseError("Do not invent Silver run-to-Foundation lineage")
        expected_external = {
            name: external_lineage(info)
            for name, info in primary["inputs"].items()
            if p["group"] == "foundation" or name == "silver.dq_metrics"
        }
        if p["external_inputs"] != expected_external:
            raise ReleaseError("External lineage differs from captured inputs")
        groups_checked[p["group"]] = {"schema_tests": spec["tests"], "acceptance_log": matched[0]}
    return groups_checked


class ReadOnlyTrino:
    def __init__(self, endpoint: str = "http://127.0.0.1:8080") -> None:
        url = urllib.parse.urlparse(endpoint)
        if url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost"):
            raise ReleaseError("Use the local Trino endpoint only")
        self.endpoint = endpoint.rstrip("/")
        self.queries = 0

    def query(self, sql: str) -> list[list[Any]]:
        if not sql.lstrip().upper().startswith("SELECT ") or ";" in sql:
            raise ReleaseError("Release validation accepts SELECT only")
        self.queries += 1
        headers = {
            "X-Trino-User": "gold_release_readonly",
            "X-Trino-Catalog": "lakehouse",
            "X-Trino-Session": "task_concurrency=2",
        }
        request = urllib.request.Request(  # noqa: S310 -- origin checked in constructor
            self.endpoint + "/v1/statement", data=sql.encode(), headers=headers
        )
        rows = []
        deadline = time.monotonic() + 120
        while True:
            with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 -- local endpoint only
                page = json.load(response)
            if page.get("error"):
                raise ReleaseError(page["error"].get("message", "Trino query failed"))
            rows.extend(page.get("data", []))
            if "nextUri" not in page:
                return rows
            if time.monotonic() > deadline:
                raise ReleaseError("Read-only query deadline exceeded")
            next_url = urllib.parse.urlparse(page["nextUri"])
            # Keep the configured local origin; follow only the Trino statement cursor path.
            if not next_url.path.startswith("/v1/statement/"):
                raise ReleaseError("Unexpected Trino cursor URI")
            request = urllib.request.Request(  # noqa: S310 -- reuse the validated local origin
                self.endpoint + next_url.path + ("?" + next_url.query if next_url.query else ""),
                headers=headers,
            )

    def inspect_product(self, product: dict[str, Any]) -> dict[str, Any]:
        schema, table, sid = product["namespace"], product["table"], product["snapshot_id"]
        relation = f'lakehouse."{schema}"."{table}"'
        refs = f'lakehouse."{schema}"."{table}$refs"'
        if self.query(f"SELECT snapshot_id FROM {refs} WHERE name='main'") != [[sid]]:
            raise ReleaseError("Candidate snapshot drift")
        if self.query(
            f'SELECT snapshot_id FROM lakehouse."{schema}"."{table}$snapshots" '
            f"WHERE snapshot_id={sid}"
        ) != [[sid]]:
            raise ReleaseError("Expired/unavailable snapshot metadata")
        cols = self.query(
            "SELECT column_name,data_type FROM lakehouse.information_schema.columns "
            f"WHERE table_schema='{schema}' AND table_name='{table}' ORDER BY ordinal_position"
        )
        actual_schema = normalize_schema(dict(cols))
        if actual_schema != product["schema"]:
            raise ReleaseError("Live schema drift")
        counts = self.query(
            "SELECT COALESCE(SUM(CASE WHEN content=0 THEN record_count ELSE 0 END),0),"
            f'COUNT_IF(content<>0) FROM lakehouse."{schema}"."{table}$files"'
        )
        if counts != [[product["expected_rows"], 0]]:
            raise ReleaseError("File-metadata count mismatch or unexpected delete files")
        names = dict(cols)
        probe = next(
            n
            for n in ("record_key", "birth_month_key", "education_key", "n_births", "metric_value")
            if n in names
        )
        if not self.query(f'SELECT "{probe}" FROM {relation} FOR VERSION AS OF {sid} LIMIT 1'):
            raise ReleaseError("Time-travel probe returned no record")
        bad = [f"publication_id IS DISTINCT FROM '{product['publication_id']}'"]
        if product["group"] != "foundation":
            bad.extend(
                f"{col} IS DISTINCT FROM '{value}'" for col, value in product["contracts"].items()
            )
            bad.append("is_safe_for_public_serving IS DISTINCT FROM FALSE")
            if table == "stat_birth_analysis":
                bad += [
                    "prediction_ready IS DISTINCT FROM FALSE",
                    "split_policy_status IS DISTINCT FROM 'OPEN_M5'",
                    "prediction_timing_status IS DISTINCT FROM 'UNVERIFIED_OPEN_M5'",
                ]
                fact_sid = product["foundation_dependency"]["snapshots"]["fact_birth_outcome"]
                bad += [
                    f"foundation_publication_id IS DISTINCT FROM '{FOUNDATION}'",
                    f"foundation_snapshot_id IS DISTINCT FROM {fact_sid}",
                ]
            else:
                bad += [
                    "suppression_threshold IS NOT NULL",
                    "is_suppressed IS NOT NULL",
                    "suppression_policy_status IS DISTINCT FROM 'OPEN_M4_M6'",
                ]
                if table == "mart_data_quality":
                    fact_sid = product["foundation_dependency"]["snapshots"]["fact_birth_outcome"]
                    dq_sid = product["external_inputs"]["silver.dq_metrics"]["snapshot_id"]
                    bad += [
                        "(source_layer='gold' AND ("
                        f"foundation_publication_id IS DISTINCT FROM '{FOUNDATION}' "
                        f"OR source_snapshot_id IS DISTINCT FROM {fact_sid}))",
                        "(source_layer='silver' AND (foundation_publication_id IS NOT NULL "
                        "OR foundation_contract_version IS NOT NULL "
                        f"OR source_snapshot_id IS DISTINCT FROM {dq_sid}))",
                    ]
                else:
                    bad.append(f"foundation_publication_id IS DISTINCT FROM '{FOUNDATION}'")
                    for field, name in (
                        ("foundation_fact_snapshot_id", "fact_birth_outcome"),
                        ("foundation_month_snapshot_id", "dim_birth_month"),
                        ("foundation_education_snapshot_id", "dim_mother_education"),
                    ):
                        expected_sid = product["foundation_dependency"]["snapshots"][name]
                        bad.append(f"{field} IS DISTINCT FROM {expected_sid}")
        if self.query(
            f"SELECT 1 FROM {relation} FOR VERSION AS OF {sid} WHERE {' OR '.join(bad)} LIMIT 1"
        ):
            raise ReleaseError(
                "Publication/contract/serving/prediction or dependency guard mismatch"
            )
        if self.query(f"SELECT snapshot_id FROM {refs} WHERE name='main'") != [[sid]]:
            raise ReleaseError("Snapshot changed during validation")
        return {
            "snapshot_id": sid,
            "actual_schema_sha256": canonical_hash(actual_schema),
            "metadata_rows": counts[0][0],
            "delete_files": 0,
            "time_travel_sample": "PASS",
            "full_data_file_integrity": "NOT_CHECKED",
            "row_level_guards": "PASS",
        }


def validate(path: Path, expected_sha256: str, catalog: ReadOnlyTrino) -> dict[str, Any]:
    report: dict[str, Any] = {
        "validated_at": datetime.now(UTC).isoformat(),
        "manifest_path": str(path),
        "technical_validation": "INCOMPLETE",
        "publication_authorized": False,
        "public_serving_authorized": False,
        "prediction_authorized": False,
        "products": [],
        "errors": [],
        "validator_source_sha256": digest(Path(__file__)),
    }
    try:
        if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256) or digest(path) != expected_sha256:
            raise ReleaseError("Missing/altered manifest: expected checksum mismatch")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        report["release_id"] = manifest["release_id"]
        report["manifest_sha256"] = expected_sha256
        validate_manifest_shape(manifest)
        report["evidence_groups"] = validate_retained_evidence(manifest, path.parent)
        for product in manifest["products"]:
            result = {"id": product["id"], "status": "FAIL"}
            try:
                result.update(catalog.inspect_product(product))
                result["status"] = "PASS"
            except (OSError, ValueError, KeyError) as exc:
                result["error"] = str(exc)
                report["errors"].append({"product": product["id"], "error": str(exc)})
            report["products"].append(result)
        if not report["errors"]:
            report["technical_validation"] = "PASS"
        report["approval_states"] = manifest["approvals"]
        report["publication_blockers"] = list(ROLE_APPROVALS) + [
            "No Phase 4B publisher/rollback activated",
            "No snapshot/data-file retention guarantee from evidence checksums",
            "Statistical and Foundation microdata excluded from public-serving products",
        ]
        report["limitations"] = manifest["limitations"]
    except (OSError, ValueError, KeyError) as exc:
        report["errors"].append({"error": str(exc)})
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("--repo", type=Path, default=Path.cwd())
    prep.add_argument("--evidence-root", type=Path, required=True)
    prep.add_argument("--output-root", type=Path, default=Path("backups/gold-releases"))
    prep.add_argument("--release-id", required=True)
    check = commands.add_parser("validate")
    check.add_argument("--manifest", type=Path, required=True)
    check.add_argument("--expected-sha256", required=True)
    check.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        path = prepare(args.repo, args.evidence_root, args.output_root, args.release_id)
        print(json.dumps({"manifest": str(path), "sha256": digest(path)}))
    else:
        if args.report.exists():
            raise ReleaseError("Refusing existing validation report")
        report = validate(args.manifest, args.expected_sha256, ReadOnlyTrino())
        new_json(args.report, report)
        print(
            json.dumps(
                {
                    "technical_validation": report["technical_validation"],
                    "products_checked": len(report["products"]),
                    "errors": report["errors"],
                    "publication_authorized": False,
                },
                ensure_ascii=False,
            )
        )
        if report["technical_validation"] != "PASS":
            raise SystemExit(1)


def normalize_schema(columns: dict[str, str]) -> list[dict[str, str]]:
    return [
        {"name": name, "type": re.sub(r"varchar\(\d+\)", "varchar", typ.lower().strip())}
        for name, typ in sorted(columns.items())
    ]


def implementation_identity(capture: dict[str, Any]) -> dict[str, Any]:
    commit = capture.get("code_commit", "")
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or not capture.get("implementation"):
        raise ReleaseError("Missing captured code identity")
    sources = []
    for name, record in capture["implementation"].items():
        content = record["content"]
        # read_text() at capture may have normalized CRLF. Never use current code to fill gaps.
        variants = {
            "LF": content.encode(),
            "CRLF": content.replace("\r\n", "\n").replace("\n", "\r\n").encode(),
        }
        matching = [
            ending
            for ending, data in variants.items()
            if hashlib.sha256(data).hexdigest() == record["sha256"]
        ]
        if not matching:
            raise ReleaseError(f"Captured source hash mismatch: {name}")
        sources.append(
            {
                "recorded_path": name,
                "sha256": record["sha256"],
                "verified_text_encoding": matching[0],
            }
        )
    return {
        "recorded_commit": commit,
        "captured_sources": sources,
        "historical_global_git_status": "NOT_RECORDED",
        "scope": "captured implementation + dbt manifest; not a full environment archive",
    }


def successful_build(capture: dict[str, Any]) -> str:
    names = [
        s["name"]
        for s in capture["steps"]
        if s["name"].split("_")[1:2] == ["build"] and s["returncode"] == 0
    ]
    if len(names) != 1:
        raise ReleaseError("Missing unique completed build")
    return names[0]


def require_acceptance(capture: dict[str, Any]) -> None:
    if (
        capture.get("state") != "candidate_validated_not_published"
        or capture.get("publication_created") is not False
    ):
        raise ReleaseError("Unvalidated/partial/published candidate evidence")


def require_snapshot_match(recorded: int, declared: int) -> None:
    if recorded != declared:
        raise ReleaseError("Snapshot does not match retained evidence")


def result_check(results: dict[str, Any], group: dict[str, Any], require_models: bool) -> None:
    records = results["results"]
    if len({r["unique_id"] for r in records}) != len(records):
        raise ReleaseError("Duplicate result nodes")
    if any(r["status"] not in ("success", "pass") for r in records):
        raise ReleaseError("Incomplete/failed build or schema tests")
    models = {r["unique_id"].split(".")[-1] for r in records if r["unique_id"].startswith("model.")}
    tests = [r for r in records if r["unique_id"].startswith("test.")]
    if len(tests) != group["tests"] or (require_models and models != set(group["models"])):
        raise ReleaseError("Incomplete model/schema-test evidence")


def compare_captured_commit(repo: Path, capture: dict[str, Any]) -> dict[str, Any]:
    """Scope the inference to recorded files; never claim historical whole-worktree cleanliness."""
    commit = capture["code_commit"]
    if GIT is None:
        raise ReleaseError("Git executable is required for code identity")
    exists = subprocess.run(  # noqa: S603 -- validated commit, fixed git operation
        [GIT, "cat-file", "-e", commit + "^{commit}"], cwd=repo, capture_output=True, check=False
    )
    if exists.returncode:
        raise ReleaseError(f"Recorded code commit unavailable locally: {commit}")
    changed = []
    checked = 0
    for name, item in capture["implementation"].items():
        if not name.startswith("/opt/datafabric/"):
            raise ReleaseError(f"Cannot resolve captured source to repository: {name}")
        relative = name.removeprefix("/opt/datafabric/")
        baseline = subprocess.run(  # noqa: S603 -- local git object read, no shell
            [GIT, "show", f"{commit}:{relative}"], cwd=repo, capture_output=True, check=False
        )
        checked += 1
        if baseline.returncode:
            changed.append({"path": relative, "difference": "ABSENT_AT_RECORDED_COMMIT"})
        elif baseline.stdout.decode("utf-8").replace("\r\n", "\n") != item["content"].replace(
            "\r\n", "\n"
        ):
            changed.append({"path": relative, "difference": "CONTENT_DIFFERS"})
    return {
        "recorded_commit": commit,
        "files_checked": checked,
        "uncommitted_change_status": "DIFFERS_FROM_RECORDED_BASE"
        if changed
        else "MATCHES_CAPTURED_SOURCE_SET",
        "differences": changed,
        "historical_global_git_status": "NOT_RECORDED",
    }


def copy_once(source: Path, destination: Path) -> dict[str, Any]:
    before = digest(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as src, destination.open("xb") as dst:
        shutil.copyfileobj(src, dst, length=1024 * 1024)
    if digest(destination) != before or digest(source) != before:
        raise ReleaseError(f"Copy checksum failure: {source}")
    return {
        "source_path": str(source.resolve()),
        "sha256": before,
        "size_bytes": destination.stat().st_size,
        "copy_verified": True,
    }


def prepare(repo: Path, evidence_root: Path, output_root: Path, release_id: str) -> Path:
    if GIT is None:
        raise ReleaseError("Git executable is required")
    if not re.fullmatch(r"gold_release_[a-z0-9_]+", release_id):
        raise ReleaseError("Invalid release ID")
    repo, output_root = repo.resolve(), output_root.resolve()
    if not output_root.is_relative_to(repo / "backups"):
        raise ReleaseError("Durable release bundles must be inside Git-ignored backups/")
    ignored = subprocess.run(  # noqa: S603 -- fixed git command
        [GIT, "check-ignore", "--quiet", str(output_root / "probe.json")], cwd=repo, check=False
    )
    if ignored.returncode:
        raise ReleaseError("Output is not Git-ignored")
    output_root.mkdir(parents=True, exist_ok=True)
    bundle = output_root / release_id
    bundle.mkdir(exist_ok=False)
    artifacts: dict[str, Any] = {}
    problems = []

    def retain(source: Path, relative: str) -> str:
        if relative not in artifacts:
            artifacts[relative] = copy_once(source, checked_path(bundle, relative))
        return relative

    def capture(root_name: str) -> tuple[dict[str, Any], str]:
        if not re.fullmatch(r"gold_[a-z0-9_]+", root_name):
            raise ReleaseError("Invalid historical evidence directory")
        root = evidence_root / root_name
        rel = retain(root / "inputs.json", f"evidence/{root_name}/inputs.json")
        obj = json.loads((root / "inputs.json").read_text(encoding="utf-8"))
        implementation_identity(obj)
        for step in obj["steps"]:
            name = step["name"]
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
                raise ReleaseError("Invalid evidence step")
            retain(root / name / "console.log", f"evidence/{root_name}/{name}/console.log")
            for leaf in ("run_results.json", "manifest.json"):
                src = root / name / "target" / leaf
                if src.exists():
                    retain(src, f"evidence/{root_name}/{name}/target/{leaf}")
        return obj, rel

    inventory = []
    for path in sorted(evidence_root.glob("gold_*/inputs.json")):
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
            inventory.append({"path": str(path), "state": obj.get("state"), "sha256": digest(path)})
        except (OSError, ValueError) as exc:
            inventory.append({"path": str(path), "error": str(exc)})
    new_json(bundle / "inventory.json", inventory)
    products = []
    for group_name, group in GROUPS.items():
        try:
            primary, primary_ref = capture(group["capture"])
            require_acceptance(primary)
            build_name = group["capture"]
            if primary.get("built_manifest"):
                build_name = Path(primary["built_manifest"].replace("\\", "/")).parent.name
            build, build_ref = capture(build_name)
            build_step = successful_build(build)
            build_result = f"evidence/{build_name}/{build_step}/target/run_results.json"
            dbt_manifest = f"evidence/{build_name}/{build_step}/target/manifest.json"
            result_check(json.loads(checked_path(bundle, build_result).read_text()), group, True)
            nodes = json.loads(checked_path(bundle, dbt_manifest).read_text())["nodes"]
            code_comparison = {
                "build": compare_captured_commit(repo, build),
                "acceptance": compare_captured_commit(repo, primary),
            }
            for table, rows in group["models"].items():
                snapshot_doc = None
                if group_name == "foundation":
                    sid = primary["candidate_snapshots_after"][table][0][0]
                elif group_name == "statistical":
                    sid = primary["candidate_snapshot_after"][0][0]
                else:
                    doc, pattern = DOC_SNAPSHOTS[table]
                    snapshot_doc = retain(repo / doc, doc)
                    matches = re.findall(
                        pattern, checked_path(bundle, doc).read_text(encoding="utf-8"), re.I
                    )
                    if len(matches) != 1:
                        raise ReleaseError(f"Missing unique recorded snapshot attestation: {table}")
                    sid = int(matches[0])
                columns = nodes[f"model.datafabric.{table}"]["columns"]
                if not columns or any(not c.get("data_type") for c in columns.values()):
                    raise ReleaseError(f"Missing validated schema definition: {table}")
                schema = normalize_schema({name: col["data_type"] for name, col in columns.items()})
                microdata = table in ("fact_birth_outcome", "stat_birth_analysis")
                product = {
                    "id": f"{group_name}.{table}",
                    "group": group_name,
                    "table": table,
                    "catalog": "lakehouse",
                    "namespace": group["schema"],
                    "publication_id": group["schema"],
                    "snapshot_id": sid,
                    "schema": schema,
                    "schema_sha256": canonical_hash(schema),
                    "expected_rows": rows,
                    "contracts": group["contracts"],
                    "acceptance_evidence": primary_ref,
                    "build_evidence": build_ref,
                    "build_results": build_result,
                    "dbt_manifest": dbt_manifest,
                    "snapshot_attestation": snapshot_doc,
                    "snapshot_evidence_kind": "recorded_document_after_acceptance"
                    if snapshot_doc
                    else "capture_json",
                    "build_code": implementation_identity(build),
                    "acceptance_code": implementation_identity(primary),
                    "captured_code_vs_commit": code_comparison,
                    "technical_acceptance": "PASSED_IN_RETAINED_EVIDENCE",
                    "contains_microdata": microdata,
                    "public_serving_eligible": False,
                    "audience": "M5_INTERNAL"
                    if table == "stat_birth_analysis"
                    else "INTERNAL_UNPUBLISHED",
                    "prediction_ready": False,
                    "foundation_dependency": None,
                }
                if group_name != "foundation":
                    product["foundation_dependency"] = {
                        "publication_id": FOUNDATION,
                        "contract_version": "0.1.0",
                        "snapshots": primary["variables"]["foundation_snapshots"],
                    }
                product["external_inputs"] = {
                    name: external_lineage(info)
                    for name, info in primary["inputs"].items()
                    if group_name == "foundation" or name == "silver.dq_metrics"
                }
                if group_name == "dq":
                    product["lineage_rule"] = DQ_LINEAGE
                products.append(product)
        except (KeyError, OSError, ValueError) as exc:
            problems.append({"group": group_name, "error": str(exc)})
    # Retain explicit contracts/guides; never .env, TARs or source data.
    for name in (
        "architecture.md",
        "contracts.md",
        "phase3a-contract.md",
        "phase3b-contract.md",
        "phase3c-contract.md",
        "phase3d-member5-handoff.md",
        "member6-consumer-guide.md",
        "phase2-results.md",
        "phase3d-results.md",
    ):
        try:
            retain(repo / "docs/gold" / name, "docs/gold/" + name)
        except OSError as exc:
            problems.append({"artifact": name, "error": str(exc)})
    for filename in ("transform/jobs/gold_release.py", "tests/unit/test_gold_release.py"):
        if (repo / filename).exists():
            retain(repo / filename, "preparation_code/" + filename)
    git_head = subprocess.check_output([GIT, "rev-parse", "HEAD"], cwd=repo, text=True).strip()  # noqa: S603
    git_status = subprocess.check_output([GIT, "status", "--porcelain=v1"], cwd=repo, text=True)  # noqa: S603
    manifest = {
        "manifest_version": "1.0.0",
        "release_id": release_id,
        "status": "INCOMPLETE" if problems else "PREPARED_UNPUBLISHED",
        "prepared_at": datetime.now(UTC).isoformat(),
        "publication_activated": False,
        "public_serving_eligible": False,
        "prediction_ready": False,
        "approvals": dict.fromkeys(ROLE_APPROVALS, "OPEN"),
        "preparation_code": {
            "git_head": git_head,
            "git_status_porcelain": git_status,
            "uncommitted_changes": bool(git_status),
            "python": sys.version,
        },
        "products": products,
        "artifacts": artifacts,
        "inventory": {"path": "inventory.json", "sha256": digest(bundle / "inventory.json")},
        "incomplete_reasons": problems,
        "limitations": [
            "Historical global git dirty flags were not recorded; "
            "actual captured source hashes are retained and checked.",
            "Captured implementation/dbt code is not a complete historical environment archive.",
            "Evidence copies/checksums are not Iceberg snapshot or data-file retention "
            "and are not approval signatures.",
        ],
    }
    path = bundle / "manifest.json"
    new_json(path, manifest)
    with (bundle / "manifest.json.sha256").open("x", encoding="ascii") as stream:
        stream.write(digest(path) + "  manifest.json\n")
    return path


if __name__ == "__main__":
    main()
