"""Consumer temporal-plan guards do not assign or approve a modelling split."""

import unittest

from transform.jobs.gold_marts import required_fields, successful_mart_build, validate_fields
from transform.jobs.stat_contract import (
    DESCRIPTIVE_EXPOSURES,
    OUTCOMES,
    SOURCE_FIELDS,
    validate_temporal_plan,
)


class StatContractTest(unittest.TestCase):
    def test_read_only_retry_rejects_incomplete_or_ambiguous_builds(self) -> None:
        complete = {"name": "03_build", "returncode": 0}
        self.assertEqual(successful_mart_build({"steps": [complete]}), "03_build")
        for steps in ([], [{"name": "03_build", "returncode": 1}], [complete, complete]):
            with self.subTest(steps=steps), self.assertRaises(ValueError):
                successful_mart_build({"steps": steps})

    def test_explicit_chronological_proposal(self) -> None:
        validate_temporal_plan([2021, 2022], [2023], [2024])
        validate_temporal_plan([2021], [2022], [2023])

    def test_overlap_future_years_and_invalid_plans_fail(self) -> None:
        for plan in (
            ([2021, 2022], [2022], [2024]),
            ([2023], [2022], [2024]),
            ([2021], [2024], [2023]),
            ([2021], [2022], [2025]),
            ([], [2023], [2024]),
            ([2021, 2021], [2023], [2024]),
        ):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                validate_temporal_plan(*plan)

    def test_projection_is_a_verified_subset_not_target_measurements(self) -> None:
        self.assertEqual(required_fields("statistical")["fact_birth_outcome"], SOURCE_FIELDS)
        self.assertFalse(set(DESCRIPTIVE_EXPOSURES) & set(OUTCOMES))
        for excluded in ("gestational_age_weeks", "birth_weight_g", "split", "mother_id"):
            self.assertNotIn(excluded, SOURCE_FIELDS)
        with self.assertRaises(ValueError):
            validate_fields({}, SOURCE_FIELDS, "fact_birth_outcome")


if __name__ == "__main__":
    unittest.main()
