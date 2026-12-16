"""Focused registry, privacy and no-overwrite tests for consolidated Gold r2."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from transform.jobs.gold_release_r2 import (
    PRODUCTS,
    ReadOnlyCatalog,
    ReleaseR2Error,
    copy_once,
    main,
    validate_registry,
    write_json_once,
)


class GoldReleaseR2Test(unittest.TestCase):
    def test_registry_has_only_thirty_final_products(self) -> None:
        validate_registry()
        self.assertEqual(len(PRODUCTS), 30)
        self.assertEqual(len({product.product_id for product in PRODUCTS}), 30)
        self.assertFalse(any(product.table.startswith("int_") for product in PRODUCTS))

    def test_record_level_and_signal_products_are_not_default_exports(self) -> None:
        excluded = {
            product.table for product in PRODUCTS if not product.export_policy.startswith("EXPORT_")
        }
        self.assertTrue(
            {
                "fact_birth_outcome",
                "stat_birth_analysis",
                "fact_infant_death",
                "fact_signal_record",
                "fact_signal_sample",
                "mart_signal_record_profile",
                "mart_signal_quality_coverage",
                "mart_signal_window_summary",
            }.issubset(excluded)
        )

    def test_statistical_export_remains_pending(self) -> None:
        statistical = next(p for p in PRODUCTS if p.table == "stat_birth_analysis")
        self.assertEqual(statistical.export_policy, "PENDING_AUTHORIZATION")
        self.assertEqual(statistical.privacy_class, "M5_RESTRICTED_RECORD_LEVEL")

    def test_create_only_files_refuse_overwrite(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_json_once(root / "manifest.json", {"status": "test"})
            with self.assertRaises(FileExistsError):
                write_json_once(root / "manifest.json", {})
            (root / "source").write_text("evidence", encoding="utf-8")
            copy_once(root / "source", root / "copy")
            with self.assertRaises(FileExistsError):
                copy_once(root / "source", root / "copy")

    def test_read_only_catalog_rejects_writes(self) -> None:
        class Connection:
            pass

        catalog = ReadOnlyCatalog(Connection())
        for sql in ("DROP TABLE x", "SELECT 1; DELETE FROM x", "CALL system.foo()"):
            with self.subTest(sql=sql), self.assertRaises(ReleaseR2Error):
                catalog.query(sql)

    def test_export_registry_has_twenty_two_direct_products(self) -> None:
        direct = [product for product in PRODUCTS if product.export_policy.startswith("EXPORT_")]
        self.assertEqual(len(direct), 22)
        self.assertFalse(any(product.table.startswith("int_") for product in direct))

    @patch("transform.jobs.gold_release_r2.validate_internal_package")
    def test_validate_cli_reports_report_path(self, validate: Mock) -> None:
        validate.return_value = {"status": "PASS"}
        output = io.StringIO()
        with redirect_stdout(output):
            status = main(
                [
                    "validate-package",
                    "--package",
                    "package",
                    "--report",
                    "validation.json",
                ]
            )

        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue())["path"], "validation.json")


if __name__ == "__main__":
    unittest.main()
