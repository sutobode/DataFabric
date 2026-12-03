"""Bronze data-quality checks with GX Core, executed as SQL on Trino (push-down, low RAM).

Severity: "error" -> the batch fails (DAG stops); "warning" -> recorded only.
Bronze never modifies data; content issues are only reported.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from common.config import Settings
from common.ingestion_log import DqResult


class DqError(RuntimeError):
    """Raised when at least one error-level check fails."""


@dataclass(frozen=True)
class Check:
    """One GX expectation. ``kwargs`` use Trino column names (lower case).

    ``partition_scoped`` checks are restricted to the batch's ``_source_version`` partition
    through a GX ``row_condition``; table-level schema checks are not.
    """

    name: str
    severity: str  # "error" | "warning"
    # Class name in great_expectations.expectations, e.g. "ExpectTableRowCountToEqual".
    expectation: str
    kwargs: dict[str, Any]
    expected: str
    partition_scoped: bool = True


def _short(value: object, limit: int = 500) -> str:
    text = str(value)
    return text if len(text) <= limit else text[: limit - 3] + "..."


def run_gx_checks(
    settings: Settings,
    *,
    batch_id: str,
    table: str,
    source_version: str,
    checks: list[Check],
) -> list[DqResult]:
    """Validate one Bronze partition (``_source_version``) through Trino (SQL push-down)."""
    import great_expectations as gx
    import great_expectations.expectations as gxe

    context = gx.get_context(mode="ephemeral")
    url = (
        f"trino://{settings.trino_user}@{settings.trino_host}:{settings.trino_port}"
        f"/{settings.catalog}/{settings.bronze_namespace}"
    )
    datasource = context.data_sources.add_sql(name="lakehouse", connection_string=url)
    # Table asset (a query asset cannot introspect columns on Trino); the partition is
    # selected per expectation with a row_condition.
    asset = datasource.add_table_asset(
        name=table, table_name=table, schema_name=settings.bronze_namespace
    )
    batch = asset.add_batch_definition_whole_table("whole_table").get_batch()
    version_literal = source_version.replace('"', "")
    partition = {
        "row_condition": f'col("_source_version")=="{version_literal}"',
        "condition_parser": "great_expectations",
    }

    results: list[DqResult] = []
    for check in checks:
        kwargs = {**check.kwargs, **(partition if check.partition_scoped else {})}
        outcome = batch.validate(getattr(gxe, check.expectation)(**kwargs))
        observed = outcome.result.get("observed_value", outcome.result)
        if outcome.exception_info and outcome.exception_info.get("raised_exception"):
            observed = outcome.exception_info.get("exception_message")
        results.append(
            DqResult(
                batch_id=batch_id,
                table_name=table,
                source_version=source_version,
                check_name=check.name,
                severity=check.severity,
                success=bool(outcome.success),
                observed=_short(observed),
                expected=_short(check.expected),
                engine="gx",
            )
        )
    return results


def python_check(
    *,
    batch_id: str,
    table: str,
    source_version: str,
    name: str,
    severity: str,
    success: bool,
    observed: object,
    expected: object,
) -> DqResult:
    """A check evaluated outside GX (e.g. file checksum, raw header vs. declared layout)."""
    return DqResult(
        batch_id=batch_id,
        table_name=table,
        source_version=source_version,
        check_name=name,
        severity=severity,
        success=success,
        observed=_short(observed),
        expected=_short(expected),
        engine="python",
    )


def raise_on_errors(results: list[DqResult]) -> None:
    failed = [r for r in results if r.severity == "error" and not r.success]
    if failed:
        detail = "; ".join(
            f"{r.check_name}: observed={r.observed} expected={r.expected}" for r in failed
        )
        raise DqError(f"{len(failed)} error-level DQ check(s) failed: {detail}")
