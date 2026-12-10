"""Focused semantic/safety tests; all results are small synthetic aggregates."""

import copy
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from transform.jobs.gold_benchmark import (
    BenchmarkError,
    BenchmarkTrino,
    assert_equivalent,
    check_count_semantics,
    check_snapshots,
    metrics,
    read_only_sql,
)


def result(n: int, event: int, known: int, rate: float | None) -> dict:
    return {
        "columns": [
            "data_year",
            "n_births",
            "n_preterm",
            "n_known_ga",
            "n_missing_ga",
            "n_lbw",
            "n_known_bw",
            "n_missing_bw",
            "ptb_pct",
            "lbw_pct",
            "is_structural_zero",
        ],
        "rows": [[2024, n, event, known, n - known, event, known, n - known, rate, rate, n == 0]],
    }


class GoldBenchmarkTest(unittest.TestCase):
    def test_snapshot_ref_identifier_and_drift(self) -> None:
        client = MagicMock()
        client.query.return_value = [[123]]
        products = {
            "fact": {
                "namespace": "gold_test_source",
                "table": "fact_birth_outcome",
                "snapshot_id": 123,
            }
        }
        check_snapshots(client, products)
        self.assertIn('"fact_birth_outcome$refs"', client.query.call_args.args[0])
        client.query.return_value = [[456]]
        with self.assertRaises(BenchmarkError):
            check_snapshots(client, products)

    def test_weighted_rollup_not_average_rates(self) -> None:
        # Monthly 1/2 and 1/8 -> 2/10 = 20%, not (50+12.5)/2 = 31.25%.
        check_count_semantics(result(10, 2, 10, 20.0))
        with self.assertRaises(BenchmarkError):
            check_count_semantics(result(10, 2, 10, 31.25))

    def test_missing_zero_numerator_and_structural_zero(self) -> None:
        for row in (result(0, 0, 0, None), result(5, 0, 0, None), result(5, 0, 3, 0.0)):
            check_count_semantics(row)
        with self.assertRaises(BenchmarkError):
            check_count_semantics(result(5, 0, 0, 0.0))
        with self.assertRaises(BenchmarkError):
            check_count_semantics(result(5, 0, 3, None))

    def test_equivalence_preserves_nulls_grain_and_exact_counts(self) -> None:
        reference = result(0, 0, 0, None)
        assert_equivalent(reference, copy.deepcopy(reference), ["data_year"])
        for changed in (
            {**reference, "rows": []},
            {**reference, "rows": reference["rows"] * 2},
            result(0, 0, 0, 0.0),
            result(1, 0, 0, None),
        ):
            with self.subTest(changed=changed), self.assertRaises(BenchmarkError):
                assert_equivalent(reference, changed, ["data_year"])

    def test_rate_tolerance_does_not_hide_count_errors(self) -> None:
        reference = result(10, 2, 10, 20.0)
        assert_equivalent(reference, result(10, 2, 10, 20.0 + 1e-12), ["data_year"])
        with self.assertRaises(BenchmarkError):
            assert_equivalent(reference, result(10, 3, 10, 20.0), ["data_year"])

    def test_readonly_suite_and_write_rejection(self) -> None:
        sql_root = Path(__file__).resolve().parents[2] / "transform/sql/benchmarks"
        files = list(sql_root.glob("*.sql"))
        self.assertEqual(len(files), 9)
        for path in files:
            read_only_sql(path.read_text())
        for sql in (
            "CREATE TABLE x AS SELECT 1",
            "SELECT 1; DROP TABLE x",
            "WITH x AS (DELETE FROM t) SELECT * FROM x",
            "CALL system.expire_snapshots()",
        ):
            with self.subTest(sql=sql), self.assertRaises(BenchmarkError):
                read_only_sql(sql)

    def test_metrics_are_observed_or_missing_not_estimated(self) -> None:
        actual = metrics(
            {
                "queryStats": {
                    "executionTime": "250ms",
                    "totalCpuTime": "1.5s",
                    "peakUserMemoryReservation": "2048B",
                    "physicalInputPositions": 10,
                }
            }
        )
        self.assertEqual(actual["execution_seconds"], 0.25)
        self.assertEqual(actual["peak_user_memory_bytes"], 2048)
        self.assertIsNone(actual["physical_read_bytes"])

    def test_oom_is_not_retried(self) -> None:
        response = MagicMock()
        response.read.return_value = (
            b'{"id":"own_query","error":{"errorName":"EXCEEDED_LOCAL_MEMORY_LIMIT",'
            b'"message":"fixture"}}'
        )
        opener = MagicMock()
        opener.return_value.__enter__.return_value = response
        with (
            patch("urllib.request.urlopen", opener),
            patch.object(BenchmarkTrino, "cancel_own_query") as cancel,
        ):
            with self.assertRaises(BenchmarkError):
                BenchmarkTrino().execute("SELECT 1")
            self.assertEqual(opener.call_count, 1)
            cancel.assert_called_once_with("own_query")

    def test_timeout_cancels_only_submitted_query(self) -> None:
        response = MagicMock()
        response.read.return_value = (
            b'{"id":"own_query","nextUri":"http://localhost:8080/v1/statement/next"}'
        )
        opener = MagicMock()
        opener.return_value.__enter__.return_value = response
        with (
            patch("urllib.request.urlopen", opener),
            patch.object(BenchmarkTrino, "cancel_own_query") as cancel,
        ):
            with (
                patch("time.perf_counter", side_effect=[0, 0, 61]),
                self.assertRaises(TimeoutError),
            ):
                BenchmarkTrino(timeout=60).execute("SELECT 1")
            self.assertEqual(opener.call_count, 1)
            cancel.assert_called_once_with("own_query")


if __name__ == "__main__":
    unittest.main()
