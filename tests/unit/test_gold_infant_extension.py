"""Focused contract gates for infant sex/plurality Gold aggregates."""

from pathlib import Path

import pytest

from transform.jobs.gold_marts import required_fields, validate_infant_inputs


def test_infant_profile_requires_foundation_fields() -> None:
    fields = required_fields("infant")["fact_birth_outcome"]
    assert fields["infant_sex"] == "varchar"
    assert fields["infant_sex_status"] == "varchar"
    assert fields["plurality"] == "integer"
    assert fields["plurality_status"] == "varchar"


def test_infant_profile_requires_immutable_release() -> None:
    validate_infant_inputs("infant", "foundation", Path("manifest.json"))
    for mode, manifest in (("fixture", Path("manifest.json")), ("foundation", None)):
        with pytest.raises(ValueError, match="immutable release manifest"):
            validate_infant_inputs("infant", mode, manifest)


def test_other_profile_is_unchanged() -> None:
    validate_infant_inputs("core", "fixture", None)
