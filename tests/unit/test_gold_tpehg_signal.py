"""Focused tests for the snapshot-pinned TPEHG Gold candidate."""

import unittest

from transform.jobs.gold_tpehg_signal import (
    EXPECTED_CHANNELS,
    PRODUCTS,
    SNAPSHOTS,
    channel_metadata,
    validate_candidate_schema,
    validate_code_commit,
    validate_completed_dbt_build,
)


class TpehgSignalCandidateTest(unittest.TestCase):
    def test_candidate_schema_is_isolated_and_versioned(self) -> None:
        validate_candidate_schema("gold_test_tpehg_signal_030_01")
        for schema in (
            "gold",
            "silver_030",
            "gold_test_tpehg_signal_030_1",
            "gold_test_tpehg_signal_030_01.table",
            "gold_test_tpehg_signal_030_01;drop",
        ):
            with self.subTest(schema=schema), self.assertRaises(ValueError):
                validate_candidate_schema(schema)

    def test_required_inputs_and_source_channels_are_pinned(self) -> None:
        self.assertEqual(SNAPSHOTS["signal_record"], 2330340160857076772)
        self.assertEqual(SNAPSHOTS["signal_sample"], 2064890195327157217)
        self.assertEqual(len(PRODUCTS), 6)
        self.assertEqual(len(EXPECTED_CHANNELS), 12)

    def test_channel_mapping_uses_source_names_and_filter_flags(self) -> None:
        raw = channel_metadata("1", False, 20.0)
        self.assertEqual((raw["channel_label"], raw["electrode_pair"]), ("S1", "E2-E1"))
        self.assertEqual(raw["filter_specification"], "unfiltered")
        filtered = channel_metadata("3_DOCFILT-4-0.3-4", True, 20.0)
        self.assertEqual((filtered["channel_label"], filtered["electrode_pair"]), ("S3", "E4-E3"))
        self.assertEqual(filtered["filter_specification"], "DOCFILT-4-0.3-4")
        for values in (
            ("4", False, 20.0),
            ("2_DOCFILT-4-0.3-3", False, 20.0),
            ("2", False, 19.0),
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                channel_metadata(*values)

    def test_dbt_build_requires_all_models_and_every_test_to_pass(self) -> None:
        results = {
            "results": [
                {"unique_id": f"model.datafabric.{name}", "status": "success"} for name in PRODUCTS
            ]
            + [
                {"unique_id": "test.datafabric.assert_source", "status": "pass"},
                {"unique_id": "test.datafabric.unique_key", "status": "pass"},
            ]
        }
        self.assertEqual(
            validate_completed_dbt_build(results),
            {"successful_models": len(PRODUCTS), "passing_tests": 2},
        )
        results["results"][-1]["status"] = "fail"
        with self.assertRaises(ValueError):
            validate_completed_dbt_build(results)

    def test_code_commit_must_be_a_full_hash(self) -> None:
        validate_code_commit("a" * 40)
        for commit in ("", "b" * 39, "g" * 40, "c" * 41):
            with self.subTest(commit=commit), self.assertRaises(ValueError):
                validate_code_commit(commit)


if __name__ == "__main__":
    unittest.main()
