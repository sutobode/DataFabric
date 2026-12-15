"""Focused safety and contract gates for Phase 3I birth-weight outcomes."""

from pathlib import Path

import pytest

from transform.jobs.gold_marts import required_fields, validate_infant_inputs


def test_outcome_profile_requires_weight_and_nested_flags() -> None:
    fields = required_fields("outcomes")["fact_birth_outcome"]
    assert fields["birth_weight_g"] == "integer"
    assert fields["is_lbw"] == "boolean"
    assert fields["is_vlbw"] == "boolean"
    assert fields["is_elbw"] == "boolean"


def test_outcome_profile_requires_foundation_and_immutable_release() -> None:
    manifest = Path("manifest.json")
    validate_infant_inputs("outcomes", "foundation", manifest)
    for mode, release in (("fixture", manifest), ("foundation", None)):
        with pytest.raises(ValueError, match="immutable release manifest"):
            validate_infant_inputs("outcomes", mode, release)


def test_outcome_contract_reuses_verified_thresholds_and_denominator() -> None:
    macro = Path("transform/dbt/macros/gold_mart_outcomes.sql").read_text(encoding="utf-8")
    model = Path("transform/dbt/models/gold/marts/mart_birth_weight_outcome.sql").read_text(
        encoding="utf-8"
    )
    assert "birth_weight_g < 1500" in macro
    assert "birth_weight_g < 1000" in macro
    assert "'n_known_bw': 'COUNT(is_lbw)'" in macro
    assert "NULLIF(n_known_bw, 0)" in macro
    assert "AVG(" not in macro.upper()
    assert "('annual'), ('monthly')" in model
