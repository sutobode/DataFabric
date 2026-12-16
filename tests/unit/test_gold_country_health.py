"""Focused tests for the create-only multisource Gold runner."""

import unittest

from transform.jobs.gold_country_health import (
    INDICATOR_DOMAINS,
    PRODUCTS,
    SNAPSHOTS,
    validate_candidate_schema,
    validate_code_commit,
    validate_completed_dbt_build,
    validate_lbw_overlap,
)


class CountryHealthCandidateSafetyTest(unittest.TestCase):
    def test_only_versioned_isolated_candidates_are_accepted(self) -> None:
        validate_candidate_schema("gold_test_country_health_030_01")
        for schema in (
            "gold",
            "silver_030",
            "gold_test_country_health_030_1",
            "gold_test_country_health_030_01;drop",
            "gold_test_country_health_030_01.other",
            "gold_test_country_health_030_01 ",
        ):
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                validate_candidate_schema(schema)

    def test_requires_full_commit_hash(self) -> None:
        validate_code_commit("a" * 40)
        for commit in ("", "a" * 39, "g" * 40, "a" * 41):
            with self.subTest(commit=commit), self.assertRaises(ValueError):
                validate_code_commit(commit)

    def test_scope_and_pinned_inputs_are_explicit(self) -> None:
        self.assertEqual(len(PRODUCTS), 5)
        self.assertEqual(len(SNAPSHOTS), 2)
        self.assertEqual(
            INDICATOR_DOMAINS[("who_gho", "LBW_PREVALENCE")],
            INDICATOR_DOMAINS[("unicef", "NT_BW_LBW")],
        )
        self.assertEqual(len(INDICATOR_DOMAINS), 13)

    def test_existing_build_must_have_all_models_and_tests_passing(self) -> None:
        results = {
            "results": [
                {"unique_id": f"model.datafabric.{name}", "status": "success"} for name in PRODUCTS
            ]
            + [
                {"unique_id": f"test.datafabric.check_{index}", "status": "pass"}
                for index in range(51)
            ]
        }
        self.assertEqual(
            validate_completed_dbt_build(results),
            {"successful_models": 5, "passing_tests": 51},
        )
        results["results"][-1]["status"] = "skip"
        with self.assertRaises(ValueError):
            validate_completed_dbt_build(results)

    def test_documented_overlap_metrics_match_actual_driver_rows(self) -> None:
        rows = [
            ("unicef", "NT_BW_LBW", 3297, 1, 3296, 0.025469851380042503, 0.05000000000000071),
            ("who_gho", "LBW_PREVALENCE", 3297, 1, 3296, 0.025469851380042503, 0.05000000000000071),
        ]
        validate_lbw_overlap(rows)
        with self.assertRaises(RuntimeError):
            validate_lbw_overlap([rows[0], (*rows[1][:2], 3296, *rows[1][3:])])


if __name__ == "__main__":
    unittest.main()
