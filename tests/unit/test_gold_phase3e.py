"""Safety and contract tests for the create-only Phase 3E profile."""

from pathlib import Path

import pytest

from transform.jobs.gold_marts import (
    EXTENDED_FACTOR_FIELDS,
    EXTENDED_MATERNAL_SNAPSHOT,
    SILVER_MATERNAL_SNAPSHOTS,
    required_fields,
    validate_extended_inputs,
    validate_fields,
)


def test_extended_profile_preserves_foundation_contract() -> None:
    assert required_fields("extended") == required_fields("core")
    assert len(EXTENDED_FACTOR_FIELDS) == 42
    validate_fields(EXTENDED_FACTOR_FIELDS, EXTENDED_FACTOR_FIELDS, "silver.maternal_factor")


def test_extended_profile_requires_reviewed_immutable_inputs() -> None:
    manifest = Path("manifest.json")
    validate_extended_inputs("extended", "foundation", EXTENDED_MATERNAL_SNAPSHOT, manifest)
    validate_extended_inputs(
        "extended", "foundation", SILVER_MATERNAL_SNAPSHOTS["silver_030"], manifest, "silver_030"
    )
    for mode, snapshot, release in (
        ("fixture", EXTENDED_MATERNAL_SNAPSHOT, manifest),
        ("foundation", 1, manifest),
        ("foundation", EXTENDED_MATERNAL_SNAPSHOT, None),
    ):
        with pytest.raises(ValueError, match="reviewed maternal snapshot"):
            validate_extended_inputs("extended", mode, snapshot, release)
    with pytest.raises(ValueError, match="reviewed maternal snapshot"):
        validate_extended_inputs(
            "extended", "foundation", EXTENDED_MATERNAL_SNAPSHOT, manifest, "silver_030"
        )


def test_other_profiles_are_unchanged() -> None:
    validate_extended_inputs("core", "fixture", None, None)
