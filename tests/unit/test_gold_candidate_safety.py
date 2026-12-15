"""Host-only safety tests; no database access or optional runtime imports."""

import unittest

from transform.jobs.gold_foundation import (
    completed_build_step,
    evidence_silver_namespace,
    inputs_match,
    validate_schema,
    validate_silver_columns,
    validate_silver_namespace,
    validate_silver_profile,
    validate_years,
)


class CandidateSchemaSafetyTest(unittest.TestCase):
    def test_read_only_retry_requires_one_completed_build(self) -> None:
        success = {"name": "03_build_normal", "returncode": 0}
        self.assertEqual(completed_build_step({"steps": [success]}), "03_build_normal")
        for steps in ([], [{"name": "03_build_normal", "returncode": 1}], [success, success]):
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                completed_build_step({"steps": steps})

    def test_explicit_supported_years(self) -> None:
        validate_years([2021])
        validate_years([2021, 2022, 2023, 2024])

    def test_invalid_year_plans_are_rejected(self) -> None:
        for years in ([], [2021, 2021], [2022, 2021], [2020], [2025], ["2021"], [2021.0], [True]):
            with self.subTest(years=years), self.assertRaises(ValueError):
                validate_years(years)

    def test_isolated_namespace_is_accepted(self) -> None:
        validate_schema("gold_test_fixture_2021")

    def test_shared_namespaces_and_sql_fragments_are_rejected(self) -> None:
        for schema in (
            "gold",
            "silver",
            "bronze",
            "gold_test_",
            "gold_test_x;drop table x",
            "gold_test_x.y",
            "gold_test_X",
            "gold_test_x'",
            " gold_test_x",
        ):
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                validate_schema(schema)

    def test_silver_namespace_is_explicit_and_closed(self) -> None:
        validate_silver_namespace("silver")
        validate_silver_namespace("silver_030")
        for namespace in ("silver_031", "gold", "Silver", " silver", "silver.x", "silver;drop"):
            with self.subTest(namespace=namespace), self.assertRaises(ValueError):
                validate_silver_namespace(namespace)

    def test_legacy_evidence_defaults_only_to_silver(self) -> None:
        self.assertEqual(evidence_silver_namespace({"variables": {}}), "silver")
        current = {
            "birth_event": {
                "snapshot_id": 1,
                "schema_sha256": "hash",
                "columns": [["record_key", "varchar"]],
                "namespace": "silver",
                "relation": 'lakehouse."silver"."birth_event"',
            }
        }
        legacy = {
            "birth_event": {
                "snapshot_id": 1,
                "schema_sha256": "hash",
                "columns": [["record_key", "varchar"]],
            }
        }
        self.assertTrue(inputs_match(legacy, current, "silver"))
        self.assertFalse(inputs_match(legacy, current, "silver_030"))

    def test_required_silver_types_are_enforced(self) -> None:
        columns = [
            ["variable", "varchar"],
            ["code", "varchar"],
            ["label_en", "varchar"],
            ["label_vi", "varchar"],
            ["valid_from_year", "integer"],
            ["valid_to_year", "integer"],
        ]
        validate_silver_columns("ref__nchs_code", columns)
        columns[-1][1] = "varchar"
        with self.assertRaises(ValueError, msg="incompatible type must fail"):
            validate_silver_columns("ref__nchs_code", columns)

    def test_reviewed_030_profile_rejects_missing_or_mixed_evidence(self) -> None:
        snapshots = {
            "birth_event": 9115536262653787839,
            "maternal_factor": 4795441758377343740,
            "ref__nchs_code": 4587950446424666102,
        }
        versions = {"birth_event": ["0.3.0"], "maternal_factor": ["0.3.0"]}
        package = "994c4d95def5a02ab62a30d6c688e537b058685ba0bd7546e2601a7eb1931850"
        self.assertEqual(
            validate_silver_profile("silver_030", package, snapshots, versions), "0.3.0"
        )
        bad_cases = (
            ("silver", package, snapshots, versions),
            ("silver_030", "0" * 64, snapshots, versions),
            ("silver_030", package, {**snapshots, "birth_event": 1}, versions),
            (
                "silver_030",
                package,
                snapshots,
                {**versions, "maternal_factor": ["0.1.4"]},
            ),
        )
        for case in bad_cases:
            with self.subTest(case=case), self.assertRaises(ValueError):
                validate_silver_profile(*case)


if __name__ == "__main__":
    unittest.main()
