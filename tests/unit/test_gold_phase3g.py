"""Safety and contract tests for the create-only Phase 3G profile."""

from pathlib import Path

import pytest

from transform.jobs.gold_marts import (
    ANTHROPOMETRY_FIELDS,
    ANTHROPOMETRY_REF_FIELDS,
    SILVER_MATERNAL_SNAPSHOTS,
    SILVER_REF_SNAPSHOTS,
    required_fields,
    validate_anthropometry_inputs,
    validate_extended_inputs,
    validate_fields,
)


def test_anthropometry_profile_preserves_foundation_contract() -> None:
    assert required_fields("anthropometry") == required_fields("core")
    validate_fields(ANTHROPOMETRY_FIELDS, ANTHROPOMETRY_FIELDS, "maternal_factor")
    validate_fields(ANTHROPOMETRY_REF_FIELDS, ANTHROPOMETRY_REF_FIELDS, "ref__nchs_code")


def test_anthropometry_requires_exact_reviewed_inputs() -> None:
    manifest = Path("manifest.json")
    maternal = SILVER_MATERNAL_SNAPSHOTS["silver_030"]
    reference = SILVER_REF_SNAPSHOTS["silver_030"]
    validate_extended_inputs("anthropometry", "foundation", maternal, manifest, "silver_030")
    validate_anthropometry_inputs(
        "anthropometry", "foundation", "silver_030", maternal, reference, 6650065257414936580
    )
    for mode, namespace, maternal_id, reference_id, core_id in (
        ("fixture", "silver_030", maternal, reference, 6650065257414936580),
        ("foundation", "silver", maternal, reference, 6650065257414936580),
        ("foundation", "silver_030", 1, reference, 6650065257414936580),
        ("foundation", "silver_030", maternal, 1, 6650065257414936580),
        ("foundation", "silver_030", maternal, reference, 1),
    ):
        with pytest.raises(ValueError, match="reviewed Silver 0.3.0"):
            validate_anthropometry_inputs(
                "anthropometry", mode, namespace, maternal_id, reference_id, core_id
            )


def test_anthropometry_contract_uses_only_source_recodes() -> None:
    macro = Path("transform/dbt/macros/gold_mart_anthropometry.sql").read_text(encoding="utf-8")
    model = Path(
        "transform/dbt/models/gold/marts/mart_maternal_anthropometry_outcome.sql"
    ).read_text(encoding="utf-8")
    assert "bmi_recode6" in macro and "weight_gain_recode5" in macro
    assert "source_defined_absolute_pregnancy_weight_gain" in macro
    assert "anthropometry_ref_input()" in model
    assert "recommended" not in macro.lower()
    assert "clinical" not in macro.lower()
