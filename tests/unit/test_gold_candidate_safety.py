"""Host-only safety tests; no database access or optional runtime imports."""

import unittest

from transform.jobs.gold_foundation import validate_schema


class CandidateSchemaSafetyTest(unittest.TestCase):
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
