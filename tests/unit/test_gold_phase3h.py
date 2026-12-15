"""Safety and contract tests for the create-only Phase 3H cross-tab profile."""

from pathlib import Path

import pytest

from transform.jobs.gold_marts import (
    EXTENDED_MATERNAL_SNAPSHOT,
    SILVER_MATERNAL_SNAPSHOTS,
    required_fields,
    validate_extended_inputs,
)


def test_cross_tab_profile_requires_both_record_level_axes() -> None:
    required = required_fields("cross_tab")["fact_birth_outcome"]
    for field in (
        "record_key",
        "mother_age_years",
        "mother_age_status",
        "infant_sex",
        "infant_sex_status",
        "plurality",
        "plurality_status",
    ):
        assert field in required


def test_cross_tab_profile_requires_reviewed_immutable_inputs() -> None:
    manifest = Path("manifest.json")
    validate_extended_inputs("cross_tab", "foundation", EXTENDED_MATERNAL_SNAPSHOT, manifest)
    validate_extended_inputs(
        "cross_tab",
        "foundation",
        SILVER_MATERNAL_SNAPSHOTS["silver_030"],
        manifest,
        "silver_030",
    )
    for mode, snapshot, release in (
        ("fixture", EXTENDED_MATERNAL_SNAPSHOT, manifest),
        ("foundation", 1, manifest),
        ("foundation", EXTENDED_MATERNAL_SNAPSHOT, None),
    ):
        with pytest.raises(ValueError, match="reviewed maternal snapshot"):
            validate_extended_inputs("cross_tab", mode, snapshot, release)
    with pytest.raises(ValueError, match="reviewed maternal snapshot"):
        validate_extended_inputs(
            "cross_tab", "foundation", EXTENDED_MATERNAL_SNAPSHOT, manifest, "silver_030"
        )


def test_cross_tab_contract_uses_record_level_inputs_not_marginal_marts() -> None:
    sql = Path("transform/dbt/macros/gold_mart_cross_tab.sql").read_text(encoding="utf-8")
    assert "mart_input('fact_birth_outcome')" in sql
    assert "extended_maternal_input()" in sql
    assert "mart_extended_factor_outcome" not in sql
    assert "mart_infant_factor_outcome" not in sql
