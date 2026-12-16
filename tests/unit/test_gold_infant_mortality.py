"""Focused safety tests for the Phase 6E create-only runner."""

import unittest

from transform.jobs.gold_infant_mortality import (
    EXPECTED_PERIOD_TOTALS,
    PRODUCTS,
    SNAPSHOTS,
    validate_candidate_schema,
    validate_code_commit,
    validate_completed_dbt_build,
)


class InfantMortalityCandidateSafetyTest(unittest.TestCase):
    def test_only_isolated_versioned_candidates_are_accepted(self) -> None:
        validate_candidate_schema("gold_test_infant_mortality_030_01")
        for schema in (
            "gold",
            "gold_test_infant_mortality_030_1",
            "gold_test_infant_mortality_030_01;drop",
            "gold_test_infant_mortality_030_01.other",
        ):
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                validate_candidate_schema(schema)

    def test_requires_full_commit_hash(self) -> None:
        validate_code_commit("a" * 40)
        for commit in ("", "a" * 39, "g" * 40, "a" * 41):
            with self.subTest(commit=commit), self.assertRaises(ValueError):
                validate_code_commit(commit)

    def test_scope_and_period_baselines_are_explicit(self) -> None:
        self.assertEqual(len(PRODUCTS), 6)
        self.assertEqual(len(SNAPSHOTS), 2)
        self.assertEqual(EXPECTED_PERIOD_TOTALS[2023][2], 3_605_081)
        self.assertEqual(EXPECTED_PERIOD_TOTALS[2024][0], 19_836)

    def test_completed_build_requires_every_model_and_test(self) -> None:
        results = {
            "results": [
                {"unique_id": f"model.datafabric.{name}", "status": "success"} for name in PRODUCTS
            ]
            + [{"unique_id": "test.datafabric.acceptance", "status": "pass"}]
        }
        self.assertEqual(
            validate_completed_dbt_build(results),
            {"successful_models": 6, "passing_tests": 1},
        )
        results["results"][-1]["status"] = "fail"
        with self.assertRaises(ValueError):
            validate_completed_dbt_build(results)

    def test_completed_build_rejects_missing_model(self) -> None:
        results = {
            "results": [
                {"unique_id": f"model.datafabric.{name}", "status": "success"}
                for name in PRODUCTS[:-1]
            ]
            + [{"unique_id": "test.datafabric.acceptance", "status": "pass"}]
        }
        with self.assertRaises(ValueError):
            validate_completed_dbt_build(results)


if __name__ == "__main__":
    unittest.main()
