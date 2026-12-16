import hashlib
import json
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pyarrow as pa

import export_gold


class FakeCursor:
    def __init__(self, rows: list[tuple[object, object]]) -> None:
        self.description = [
            ("id", "integer", None, None, None, None, True),
            ("value", "varchar", None, None, None, None, True),
        ]
        self._rows = rows
        self._offset = 0

    def execute(self, query: str) -> None:
        if not query.startswith("SELECT * FROM "):
            raise AssertionError("Only read-only SELECT queries are expected.")

    def fetchmany(self, size: int) -> list[tuple[object, object]]:
        rows = self._rows[self._offset : self._offset + size]
        self._offset += len(rows)
        return rows

    def close(self) -> None:
        return None


class FakeConnection:
    def __init__(self, rows: list[tuple[object, object]]) -> None:
        self.rows = rows
        self.cursor_calls = 0

    def cursor(self) -> FakeCursor:
        self.cursor_calls += 1
        return FakeCursor(self.rows)


class ExportGoldTests(unittest.TestCase):
    def test_csv_null_and_backslash_values_are_unambiguous(self) -> None:
        values = [None, "", r"\N", r"\literal", "plain"]
        encoded = [export_gold.csv_value(value) for value in values]
        decoded = [export_gold.decode_csv_value(value) for value in encoded]
        self.assertEqual(decoded, values)

    def test_arrow_schema_supports_statistical_product_types(self) -> None:
        schema = export_gold.arrow_schema_for_trino(
            [
                {"name": "record_key", "trino_type": "varchar"},
                {"name": "is_preterm", "trino_type": "boolean"},
                {"name": "data_year", "trino_type": "integer"},
                {"name": "foundation_snapshot_id", "trino_type": "bigint"},
                {"name": "quality_flags", "trino_type": "array(varchar)"},
            ],
            pa,
        )
        self.assertEqual(
            [str(field.type) for field in schema],
            ["string", "bool", "int32", "int64", "list<item: string>"],
        )

    def test_arrow_batch_preserves_nulls_arrays_and_numeric_values(self) -> None:
        schema = export_gold.arrow_schema_for_trino(
            [
                {"name": "is_preterm", "trino_type": "boolean"},
                {"name": "mother_age_years", "trino_type": "integer"},
                {"name": "quality_flags", "trino_type": "array(varchar)"},
                {"name": "rate", "trino_type": "decimal(8, 3)"},
                {"name": "measured_at", "trino_type": "timestamp(6)"},
            ],
            pa,
        )
        batch = export_gold.make_arrow_batch(
            [
                [None, 31, ["mother_age_imputed"], Decimal("10.125"), datetime(2026, 12, 9)],
                [False, None, [], Decimal("0.000"), datetime(2026, 12, 10)],
            ],
            schema,
            pa,
        )
        self.assertEqual(batch.num_rows, 2)
        self.assertEqual(batch.column(0).to_pylist(), [None, False])
        self.assertEqual(batch.column(1).to_pylist(), [31, None])
        self.assertEqual(batch.column(2).to_pylist(), [["mother_age_imputed"], []])
        self.assertEqual(batch.column(3).to_pylist(), [Decimal("10.125"), Decimal("0.000")])

    def test_specs_contain_requested_snapshots_and_row_counts(self) -> None:
        self.assertEqual(
            [spec.snapshot_id for spec in export_gold.ALL_SPECS],
            [
                9065534424054956328,
                1577082761990391575,
                3066056493354283186,
                8869597602217907275,
                816210909517844841,
            ],
        )
        self.assertEqual(
            sum(row_count for _, row_count in export_gold.STATISTICS_SPEC.year_counts),
            14_681_046,
        )
        self.assertEqual(
            [spec.snapshot_id for spec in export_gold.EXTENSION_SPECS],
            [
                4572185368583926010,
                3583986306410369391,
                3880686487869438654,
                3458737697412989114,
            ],
        )
        self.assertEqual(
            sum(spec.expected_rows for spec in export_gold.EXTENSION_SPECS),
            3_965,
        )

    def test_schema_validation_rejects_missing_or_unexpected_columns(self) -> None:
        spec = export_gold.AGGREGATE_SPECS[0]
        valid_schema = [{"name": name, "trino_type": "varchar"} for name in spec.columns]
        export_gold.validate_column_names(spec, valid_schema)
        invalid_schema = valid_schema[:-1] + [
            {"name": "uncontracted_column", "trino_type": "varchar"}
        ]
        with self.assertRaises(export_gold.ExportError):
            export_gold.validate_column_names(spec, invalid_schema)

    def test_csv_export_is_verified_and_resume_skips_without_querying(self) -> None:
        spec = export_gold.TableSpec(
            key="toy",
            table="test_schema.toy",
            snapshot_id=123,
            expected_rows=2,
            columns=("id", "value"),
            output_directory="aggregates",
            output_name="toy.csv",
        )
        schema = [
            {"name": "id", "trino_type": "integer"},
            {"name": "value", "trino_type": "varchar"},
        ]
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            original_root = export_gold.OUTPUT_ROOT
            export_gold.OUTPUT_ROOT = root
            try:
                manifest = {"files": {}, "source_validation": {}}
                manifest_path = root / "manifest.json"
                connection = FakeConnection([(1, None), (2, r"\N")])
                export_gold.add_verified_file(
                    connection,
                    manifest,
                    manifest_path,
                    spec,
                    None,
                    2,
                    "toy.csv",
                    schema,
                )
                output_path = root / "aggregates" / "toy.csv"
                self.assertTrue(output_path.is_file())
                self.assertEqual(
                    export_gold.csv_file_row_count(output_path, spec.columns), 2
                )
                self.assertEqual(
                    manifest["files"]["aggregates/toy.csv"]["status"], "verified"
                )
                self.assertEqual(connection.cursor_calls, 1)

                resume_connection = FakeConnection([])
                export_gold.add_verified_file(
                    resume_connection,
                    manifest,
                    manifest_path,
                    spec,
                    None,
                    2,
                    "toy.csv",
                    schema,
                )
                self.assertEqual(resume_connection.cursor_calls, 0)
            finally:
                export_gold.OUTPUT_ROOT = original_root

    def test_export_refuses_to_overwrite_untracked_file(self) -> None:
        spec = export_gold.TableSpec(
            key="toy",
            table="test_schema.toy",
            snapshot_id=123,
            expected_rows=1,
            columns=("id", "value"),
            output_directory="aggregates",
            output_name="toy.csv",
        )
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            output_path = root / "aggregates" / "toy.csv"
            output_path.parent.mkdir()
            output_path.write_text("existing", encoding="utf-8")
            original_root = export_gold.OUTPUT_ROOT
            export_gold.OUTPUT_ROOT = root
            try:
                connection = FakeConnection([])
                with self.assertRaises(export_gold.ExportError):
                    export_gold.add_verified_file(
                        connection,
                        {"files": {}},
                        root / "manifest.json",
                        spec,
                        None,
                        1,
                        "toy.csv",
                        [
                            {"name": "id", "trino_type": "integer"},
                            {"name": "value", "trino_type": "varchar"},
                        ],
                    )
                self.assertEqual(output_path.read_text(encoding="utf-8"), "existing")
                self.assertEqual(connection.cursor_calls, 0)
            finally:
                export_gold.OUTPUT_ROOT = original_root

    def test_r2_export_requires_manifest_and_output_root(self) -> None:
        args = export_gold.make_parser().parse_args(["--r2-internal"])
        self.assertEqual(export_gold.run_export(args), 2)

    @patch("transform.jobs.gold_release_r2.export_internal_package")
    def test_r2_export_delegates_to_release_tool(self, export_package) -> None:
        export_package.return_value = Path("package")
        args = export_gold.make_parser().parse_args(
            [
                "--r2-internal",
                "--r2-release-manifest",
                "release.json",
                "--r2-output-root",
                "packages",
            ]
        )

        self.assertEqual(export_gold.run_export(args), 0)
        export_package.assert_called_once_with(Path("release.json"), Path("packages"))

    def test_r2_statistical_authorization_is_scoped_to_manifest_hash(self) -> None:
        release = {
            "release_id": export_gold.R2_RELEASE_ID,
            "status": "PREPARED_UNPUBLISHED",
            "products": [
                {
                    "product_id": export_gold.R2_STAT_PRODUCT_ID,
                    "snapshot_id": export_gold.R2_STAT_SNAPSHOT_ID,
                    "rows": 14_681_046,
                    "contract": export_gold.R2_STAT_CONTRACT,
                    "privacy_class": "M5_RESTRICTED_RECORD_LEVEL",
                    "export_policy": "PENDING_AUTHORIZATION",
                    "schema": [{"name": "data_year", "type": "integer"}],
                }
            ],
        }
        with TemporaryDirectory() as directory:
            root = Path(directory)
            release_path = root / "release.json"
            release_path.write_text(json.dumps(release), encoding="utf-8")
            approval = {
                "status": "APPROVED",
                "approver": {"role": "data_owner", "identity": "owner"},
                "scope": {
                    "release_id": export_gold.R2_RELEASE_ID,
                    "release_manifest_sha256": hashlib.sha256(
                        release_path.read_bytes()
                    ).hexdigest(),
                    "product_id": export_gold.R2_STAT_PRODUCT_ID,
                    "snapshot_id": export_gold.R2_STAT_SNAPSHOT_ID,
                    "contract": export_gold.R2_STAT_CONTRACT,
                    "recipient": "Member 5",
                    "purpose": "internal academic statistical analysis",
                    "allowed_years": [2021, 2022, 2023, 2024],
                    "allowed_output": "local_restricted_package_only",
                },
                "distribution": {
                    "local_package_creation": "APPROVED",
                    "google_drive_restricted": "NOT_APPROVED",
                    "external_upload": "NOT_APPROVED",
                    "public_link": "PROHIBITED",
                },
            }
            approval_path = root / "approval.json"
            approval_path.write_text(json.dumps(approval), encoding="utf-8")

            export_gold.load_r2_statistical_authorization(release_path, approval_path)
            approval["scope"]["release_manifest_sha256"] = "0" * 64
            approval_path.write_text(json.dumps(approval), encoding="utf-8")
            with self.assertRaises(export_gold.ExportError):
                export_gold.load_r2_statistical_authorization(release_path, approval_path)

    def test_r2_statistical_export_refuses_existing_package(self) -> None:
        with TemporaryDirectory() as directory:
            output = Path(directory)
            with self.assertRaises(export_gold.ExportError):
                export_gold.export_r2_statistical_package(
                    Path("release.json"), Path("approval.json"), output
                )


if __name__ == "__main__":
    unittest.main()
