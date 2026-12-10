"""Host-only safety tests; no database access or optional runtime imports."""

import unittest

from transform.jobs.gold_foundation import completed_build_step, validate_schema, validate_years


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


if __name__ == "__main__":
    unittest.main()
