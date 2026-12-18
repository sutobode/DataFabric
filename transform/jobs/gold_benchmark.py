"""Small reproducible SELECT-only OLAP suite; no publication or candidate writes."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import shutil
import statistics
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from string import Template
from typing import Any

from transform.jobs.gold_release import ReadOnlyTrino, digest, new_json

RELEASE_SHA = "72ceeb5b36eacc43fc0152772561fa18f1d812502c28c97f27fe01c870f2f599"
ALIASES = {
    "fact": "foundation.fact_birth_outcome",
    "education": "foundation.dim_mother_education",
    "annual": "core.mart_ptb_lbw_rate",
    "trend": "core.mart_birth_trend",
    "maternal": "maternal.mart_maternal_risk",
    "dq": "dq.mart_data_quality",
}
CASES = {
    "annual_rollup": {
        "keys": ["data_year"],
        "variants": ["annual_foundation", "annual_month_rollup", "annual_direct_mart"],
    },
    "education_slice": {
        "keys": ["education_status", "education_code", "is_education_eligible"],
        "variants": ["education_foundation", "education_mart"],
    },
    "age_dice": {
        "keys": ["age_years", "age_status"],
        "variants": ["age_foundation", "age_mart"],
    },
}
DEMOS = ("monthly_drilldown", "dq_context")


class BenchmarkError(ValueError):
    pass


def read_only_sql(sql: str) -> None:
    clean = re.sub(r"/\*.*?\*/|--[^\n]*", " ", sql, flags=re.S).strip()
    if not re.match(r"^(SELECT\b|WITH\b|SHOW\s+SESSION\b)", clean, re.I) or ";" in clean:
        raise BenchmarkError("Only a single SELECT/WITH or session-inspection statement is allowed")
    if re.search(
        r"\b(CREATE|INSERT|UPDATE|DELETE|DROP|PURGE|ALTER|TRUNCATE|MERGE|CALL|GRANT|REVOKE|REFRESH)\b",
        clean,
        re.I,
    ):
        raise BenchmarkError("Write-capable SQL is forbidden")


def quantity(value: object, units: dict[str, float]) -> float | None:
    match = re.fullmatch(r"([0-9.]+)([A-Za-z]+)", str(value))
    if match is None or match[2] not in units:
        return None
    return float(match[1]) * units[match[2]]


def metrics(info: dict[str, Any]) -> dict[str, float | int | None]:
    stats = info.get("queryStats", {})
    durations = {"ns": 1e-9, "us": 1e-6, "ms": 0.001, "s": 1, "m": 60, "h": 3600}
    sizes = {"B": 1, "kB": 1024, "KB": 1024, "MB": 1024**2, "GB": 1024**3}
    return {
        "elapsed_seconds": quantity(stats.get("elapsedTime"), durations),
        "execution_seconds": quantity(stats.get("executionTime"), durations),
        "cpu_seconds": quantity(stats.get("totalCpuTime"), durations),
        "peak_user_memory_bytes": quantity(stats.get("peakUserMemoryReservation"), sizes),
        "physical_read_bytes": quantity(stats.get("physicalInputDataSize"), sizes),
        "physical_read_rows": stats.get("physicalInputPositions"),
        "processed_input_rows": stats.get("processedInputPositions"),
    }


def assert_equivalent(left: dict[str, Any], right: dict[str, Any], keys: list[str]) -> None:
    if left["columns"] != right["columns"]:
        raise BenchmarkError("Result column names/order differ")
    columns = left["columns"]
    indexes = [columns.index(name) for name in keys]

    def keyed(result: dict[str, Any]) -> dict[tuple, list[Any]]:
        rows = {tuple(row[i] for i in indexes): row for row in result["rows"]}
        if len(rows) != len(result["rows"]):
            raise BenchmarkError("Duplicate result grain")
        return rows

    a, b = keyed(left), keyed(right)
    if a.keys() != b.keys():
        raise BenchmarkError("Missing/extra groups (including structural-zero cells)")
    for key in a:
        for name, x, y in zip(columns, a[key], b[key], strict=True):
            if x is None or y is None:
                equal = x is y
            elif name.endswith("_pct"):
                equal = (
                    math.isfinite(x)
                    and math.isfinite(y)
                    and math.isclose(x, y, rel_tol=0, abs_tol=1e-10)
                )
            else:
                equal = type(x) is type(y) and x == y
            if not equal:
                raise BenchmarkError(f"Result mismatch at {key!r}, column {name}: {x!r} != {y!r}")


def check_count_semantics(result: dict[str, Any]) -> None:
    for values in result["rows"]:
        row = dict(zip(result["columns"], values, strict=True))
        for event, known, missing, rate in (
            ("n_preterm", "n_known_ga", "n_missing_ga", "ptb_pct"),
            ("n_lbw", "n_known_bw", "n_missing_bw", "lbw_pct"),
        ):
            if not 0 <= row[event] <= row[known] <= row["n_births"]:
                raise BenchmarkError("Invalid numerator/denominator")
            if row[known] + row[missing] != row["n_births"]:
                raise BenchmarkError("Missingness does not reconcile")
            expected = 100.0 * row[event] / row[known] if row[known] else None
            if expected is None:
                if row[rate] is not None:
                    raise BenchmarkError("Zero denominator must yield NULL rate")
            elif row[rate] is None or not math.isclose(
                row[rate], expected, rel_tol=0, abs_tol=1e-10
            ):
                raise BenchmarkError("Rate must use event/known counts, not an average of rates")
        if "is_structural_zero" in row and row["is_structural_zero"] != (row["n_births"] == 0):
            raise BenchmarkError("Structural zero is not zero event or suppression")


class BenchmarkTrino(ReadOnlyTrino):
    def __init__(self, timeout: int = 60) -> None:
        super().__init__()
        self.timeout = timeout
        self.headers = {
            "X-Trino-User": "gold_benchmark",
            "X-Trino-Source": "gold_phase5_readonly",
            "X-Trino-Catalog": "lakehouse",
            "X-Trino-Session": f"task_concurrency=2,query_max_execution_time={timeout}s",
        }

    def get_info(self, path: str) -> dict[str, Any]:
        request = urllib.request.Request(self.endpoint + path, headers=self.headers)  # noqa: S310
        with urllib.request.urlopen(request, timeout=10) as response:  # noqa: S310
            return json.load(response)

    def cancel_own_query(self, query_id: str) -> None:
        # HTTP query cancellation, NOT DELETE SQL; never target another session/query.
        request = urllib.request.Request(  # noqa: S310 -- constructor restricts endpoint to localhost
            self.endpoint + "/v1/query/" + urllib.parse.quote(query_id, safe=""),
            headers=self.headers,
            method="DELETE",
        )
        try:
            with urllib.request.urlopen(request, timeout=10):  # noqa: S310
                pass
        except OSError:
            pass

    def execute(self, sql: str) -> dict[str, Any]:
        read_only_sql(sql)
        started = time.perf_counter()
        query_id = None
        rows: list[list[Any]] = []
        columns: list[str] = []
        request = urllib.request.Request(  # noqa: S310 -- local endpoint validated by parent
            self.endpoint + "/v1/statement", data=sql.encode(), headers=self.headers
        )
        try:
            while True:
                remaining = self.timeout - (time.perf_counter() - started)
                if remaining <= 0:
                    raise TimeoutError("Benchmark deadline exceeded")
                with urllib.request.urlopen(request, timeout=min(30, remaining)) as response:  # noqa: S310
                    page = json.load(response)
                query_id = page.get("id", query_id)
                if page.get("error"):
                    error = page["error"]
                    raise BenchmarkError(
                        f"{error.get('errorName')}: {error.get('message')}; query={query_id}"
                    )
                if "columns" in page:
                    columns = [c["name"] for c in page["columns"]]
                rows.extend(page.get("data", []))
                if len(rows) > 1000:
                    raise BenchmarkError(
                        "Aggregate result limit exceeded; refusing microdata extraction"
                    )
                if "nextUri" not in page:
                    break
                uri = urllib.parse.urlparse(page["nextUri"])
                if not uri.path.startswith("/v1/statement/"):
                    raise BenchmarkError("Unexpected cursor URL")
                request = urllib.request.Request(  # noqa: S310 -- preserve validated local origin
                    self.endpoint + uri.path + ("?" + uri.query if uri.query else ""),
                    headers=self.headers,
                )
        except (OSError, ValueError):
            if query_id:
                self.cancel_own_query(query_id)
            raise
        elapsed = time.perf_counter() - started
        result = {"query_id": query_id, "columns": columns, "rows": rows, "client_seconds": elapsed}
        try:
            info = self.get_info("/v1/query/" + urllib.parse.quote(query_id, safe=""))
            result["metrics"] = metrics(info)
            result["metric_source"] = "Trino queryStats (observed, not EXPLAIN estimates)"
        except (OSError, ValueError) as exc:
            result["metrics"] = {}
            result["metrics_unavailable"] = str(exc)
        return result

    def query(self, sql: str) -> list[list[Any]]:
        return self.execute(sql)["rows"]


def load_references(
    manifest_path: Path, report_path: Path | None
) -> tuple[dict[str, Any], dict[str, str]]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("manifest_version") == "2.0.0":
        checksum_path = manifest_path.with_name(manifest_path.name + ".sha256")
        checksum = checksum_path.read_text(encoding="utf-8").split()[0]
        if digest(manifest_path) != checksum:
            raise BenchmarkError("Frozen R2 manifest hash differs")
        if manifest.get("release_id") != "gold_release_030_r2":
            raise BenchmarkError("Unexpected R2 release")
        if (
            manifest.get("status") != "PREPARED_UNPUBLISHED"
            or manifest.get("publication_activated") is not False
        ):
            raise BenchmarkError("Only the accepted unpublished release is in scope")
        products = {p["product_id"]: p for p in manifest["products"]}
        selected, replacements = {}, {}
        r2_aliases = {
            "fact": "gold_test_history_2021_2024_030_01.fact_birth_outcome",
            "education": "gold_test_history_2021_2024_030_01.dim_mother_education",
            "annual": "gold_test_marts_2021_2024_030_02.mart_ptb_lbw_rate",
            "trend": "gold_test_marts_2021_2024_030_02.mart_birth_trend",
            "maternal": "gold_test_maternal_2021_2024_030_01.mart_maternal_risk",
            "dq": "gold_test_dq_2021_2024_030_01.mart_data_quality",
        }
        for alias, product_id in r2_aliases.items():
            p = products[product_id]
            selected[alias] = p
            replacements[alias] = (
                f'lakehouse."{p["namespace"]}"."{p["table"]}" FOR VERSION AS OF {p["snapshot_id"]}'
            )
            replacements[alias + "_pub"] = p["namespace"]
        return selected, replacements

    if report_path is None:
        raise BenchmarkError("R1 acceptance report required")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    # Reuse Phase 4A acceptance, not its broad historical artifact audit.
    if digest(manifest_path) != RELEASE_SHA:
        raise BenchmarkError("Frozen Phase 4A manifest hash differs")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("technical_validation") != "PASS" or report.get("manifest_sha256") != RELEASE_SHA:
        raise BenchmarkError("Phase 4A acceptance reference missing/mismatched")
    if (
        manifest["status"] != "PREPARED_UNPUBLISHED"
        or manifest["publication_activated"] is not False
    ):
        raise BenchmarkError("Only the accepted unpublished release is in scope")
    products = {p["id"]: p for p in manifest["products"]}
    passed = {p["id"]: p for p in report["products"] if p["status"] == "PASS"}
    selected, replacements = {}, {}
    for alias, product_id in ALIASES.items():
        p = products[product_id]
        if p["snapshot_id"] != passed[product_id]["snapshot_id"]:
            raise BenchmarkError("Accepted snapshot mismatch")
        for identifier in (p["namespace"], p["table"], p["publication_id"]):
            if not re.fullmatch(r"[a-z][a-z0-9_]+", identifier):
                raise BenchmarkError("Invalid accepted identifier")
        selected[alias] = p
        replacements[alias] = (
            f'lakehouse."{p["namespace"]}"."{p["table"]}" FOR VERSION AS OF {p["snapshot_id"]}'
        )
        replacements[alias + "_pub"] = p["publication_id"]
    return selected, replacements


def check_snapshots(client: BenchmarkTrino, products: dict[str, Any]) -> None:
    for p in products.values():
        # This check is metadata-only; benchmark queries themselves read the pinned versions.
        refs = f'lakehouse."{p["namespace"]}"."{p["table"]}$refs"'
        heads = client.query(f"SELECT snapshot_id FROM {refs} WHERE name='main'")  # noqa: S608 -- release-validated identifiers
        if heads != [[p["snapshot_id"]]]:
            raise BenchmarkError("Snapshot drift; do not benchmark a changed release")


def summarize(measurements: list[dict[str, Any]]) -> dict[str, Any]:
    summary = {}
    for case_name, spec in CASES.items():
        summary[case_name] = {}
        for variant in spec["variants"]:
            rows = [
                r
                for r in measurements
                if r["case"] == case_name and r["variant"] == variant and r["phase"] == "measured"
            ]
            if not rows:
                continue
            fields = {"client_seconds": [r["client_seconds"] for r in rows]}
            for key in (
                "elapsed_seconds",
                "execution_seconds",
                "cpu_seconds",
                "peak_user_memory_bytes",
                "physical_read_bytes",
                "physical_read_rows",
                "processed_input_rows",
            ):
                fields[key] = [r["metrics"][key] for r in rows if r["metrics"].get(key) is not None]
            summary[case_name][variant] = {
                key: {
                    "n": len(values),
                    "min": min(values),
                    "median": statistics.median(values),
                    "max": max(values),
                }
                for key, values in fields.items()
                if values
            }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--release-dir", type=Path, default=Path("backups/gold-releases/gold_release_2021_2024_r1")
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--timeout-seconds", type=int, default=60)
    args = parser.parse_args()
    if not 1 <= args.repeats <= 5 or not 10 <= args.timeout_seconds <= 300:
        raise BenchmarkError("Use 1..5 repeats and a bounded 10..300 second deadline")
    repo = Path.cwd()
    output = args.output_dir.resolve()
    if not output.is_relative_to(repo.resolve() / "backups/gold-benchmarks"):
        raise BenchmarkError(
            "Results must be outside release evidence, under backups/gold-benchmarks"
        )
    output.mkdir(parents=True, exist_ok=False)
    r2 = (json.loads((args.release_dir / "manifest.json").read_text(encoding="utf-8"))).get(
        "manifest_version"
    ) == "2.0.0"
    report_path = None if r2 else args.release_dir / "validation-01.json"
    products, replacements = load_references(args.release_dir / "manifest.json", report_path)
    sql_root = repo / "transform/sql/benchmarks"
    sql_names = [name for case in CASES.values() for name in case["variants"]] + list(DEMOS)
    rendered = {
        name: Template((sql_root / f"{name}.sql").read_text()).substitute(replacements)
        for name in sql_names
    }
    for name, sql in rendered.items():
        read_only_sql(sql)
        with (output / f"{name}.sql").open("x", encoding="utf-8") as stream:
            stream.write(sql)
    git = shutil.which("git")
    if git is None:
        raise BenchmarkError("Git required for experiment code identity")
    client = BenchmarkTrino(args.timeout_seconds)
    result: dict[str, Any] = {
        "suite_version": "1.0.0",
        "status": "RUNNING",
        "started_at": datetime.now(UTC).isoformat(),
        "release_manifest_sha256": digest(args.release_dir / "manifest.json"),
        "acceptance_report_sha256": digest(
            args.release_dir / ("package-validation.json" if r2 else "validation-01.json")
        ),
        "products": {
            name: {
                "id": p.get("product_id", p.get("id")),
                "namespace": p["namespace"],
                "table": p["table"],
                "publication_id": p.get("publication_id", p["namespace"]),
                "snapshot_id": p["snapshot_id"],
            }
            for name, p in products.items()
        },
        "git_head": subprocess.check_output([git, "rev-parse", "HEAD"], text=True).strip(),  # noqa: S603
        "git_status": subprocess.check_output([git, "status", "--porcelain=v1"], text=True),  # noqa: S603
        "runner_sha256": digest(Path(__file__)),
        "sql_sha256": {
            name: hashlib.sha256(sql.encode()).hexdigest() for name, sql in rendered.items()
        },
        "python": platform.python_version(),
        "host_platform": platform.platform(),
        "client_logical_cpus": os.cpu_count(),
        "declared_trino_config": {
            name: {"sha256": digest(repo / name), "content": (repo / name).read_text()}
            for name in ("infra/config/trino/config.properties", "infra/config/trino/jvm.config")
        },
        "warmup_per_variant": 1,
        "repeats": args.repeats,
        "timeout_seconds": args.timeout_seconds,
        "cache_policy": "No flush; correctness = warm-up; cold cache NOT_PERFORMED",
        "publication_authorized": False,
        "measurements": [],
        "correctness": {},
        "demos": {},
    }
    try:
        check_snapshots(client, products)
        result["trino_version"] = client.query("SELECT version()")
        result["nodes"] = client.query(
            "SELECT node_id,node_version,coordinator,state FROM system.runtime.nodes"
        )
        result["observed_memory_session"] = client.query("SHOW SESSION LIKE 'query_max_memory%'")
        result["session_headers"] = client.headers
        for case_name, spec in CASES.items():
            baseline = None
            for variant in spec["variants"]:
                result["active_experiment"] = {
                    "case": case_name,
                    "variant": variant,
                    "phase": "warmup",
                    "trial": 0,
                }
                response = client.execute(rendered[variant])
                check_count_semantics(response)
                if baseline is None:
                    baseline = response
                else:
                    assert_equivalent(baseline, response, spec["keys"])
                result["measurements"].append(
                    {"case": case_name, "variant": variant, "phase": "warmup", **response}
                )
            result["correctness"][case_name] = "PASS_EXACT_COUNTS_NULLS_KEYS_RATE_TOLERANCE_1e-10"
            for trial in range(args.repeats):
                variants = spec["variants"]
                order = variants[trial % len(variants) :] + variants[: trial % len(variants)]
                for variant in order:
                    result["active_experiment"] = {
                        "case": case_name,
                        "variant": variant,
                        "phase": "measured",
                        "trial": trial + 1,
                    }
                    response = client.execute(rendered[variant])
                    check_count_semantics(response)
                    assert_equivalent(baseline, response, spec["keys"])
                    result["measurements"].append(
                        {
                            "case": case_name,
                            "variant": variant,
                            "phase": "measured",
                            "trial": trial + 1,
                            **response,
                        }
                    )
            print(
                f"{case_name}: correctness PASS; "
                f"{len(spec['variants'])} variants x {args.repeats} repeats",
                flush=True,
            )
        for name in DEMOS:
            result["demos"][name] = client.execute(rendered[name])
        check_snapshots(client, products)
        result["status"] = "COMPLETED"
        result["snapshots_unchanged"] = True
        result["active_experiment"] = None
    except (OSError, ValueError, KeyError) as exc:
        result["status"] = "STOPPED_NO_RETRY"
        result["error"] = str(exc)
        print(f"Stopped safely: {exc}", flush=True)
    finally:
        result["summary"] = summarize(result["measurements"])
        done = {
            (m["case"], m["variant"], m["phase"], m.get("trial", 0)) for m in result["measurements"]
        }
        result["not_performed"] = [
            {"case": case, "variant": variant, "phase": phase, "trial": trial}
            for case, spec in CASES.items()
            for variant in spec["variants"]
            for phase, trial in [("warmup", 0)]
            + [("measured", n) for n in range(1, args.repeats + 1)]
            if (case, variant, phase, trial) not in done
        ]
        result["finished_at"] = datetime.now(UTC).isoformat()
        new_json(output / "results.json", result)
    if result["status"] != "COMPLETED":
        raise SystemExit(1)
    print(
        json.dumps(
            {
                "status": result["status"],
                "benchmark_queries": len(result["measurements"]),
                "results": str(output / "results.json"),
            }
        )
    )


if __name__ == "__main__":
    main()
