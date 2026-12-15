"""Release fail-closed tests using synthetic files and a read-only fake catalog."""

import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from transform.jobs.gold_release import (
    FOUNDATION,
    GROUPS,
    ROLE_APPROVALS,
    ReadOnlyTrino,
    ReleaseError,
    canonical_hash,
    copy_once,
    digest,
    external_lineage,
    implementation_identity,
    normalize_schema,
    require_acceptance,
    require_snapshot_match,
    result_check,
    successful_build,
    validate,
    validate_manifest_shape,
    validate_retained_evidence,
)


def sample_manifest() -> dict:
    products = []
    for group, spec in GROUPS.items():
        for name, rows in spec["models"].items():
            schema = normalize_schema({"publication_id": "varchar", "record_key": "varchar"})
            products.append(
                {
                    "id": f"{group}.{name}",
                    "group": group,
                    "table": name,
                    "catalog": "lakehouse",
                    "namespace": spec["schema"],
                    "publication_id": spec["schema"],
                    "snapshot_id": len(products) + 1,
                    "contracts": dict(spec["contracts"]),
                    "expected_rows": rows,
                    "schema": schema,
                    "schema_sha256": canonical_hash(schema),
                    "contains_microdata": name in ("fact_birth_outcome", "stat_birth_analysis"),
                    "public_serving_eligible": False,
                    "prediction_ready": False,
                    "audience": "M5_INTERNAL"
                    if name == "stat_birth_analysis"
                    else "INTERNAL_UNPUBLISHED",
                }
            )
    snapshots = {p["table"]: p["snapshot_id"] for p in products if p["group"] == "foundation"}
    for p in products:
        p["foundation_dependency"] = (
            None
            if p["group"] == "foundation"
            else {
                "publication_id": FOUNDATION,
                "contract_version": "0.1.0",
                "snapshots": snapshots,
            }
        )
    return {
        "manifest_version": "1.0.0",
        "release_id": "gold_release_test",
        "status": "PREPARED_UNPUBLISHED",
        "publication_activated": False,
        "public_serving_eligible": False,
        "prediction_ready": False,
        "approvals": dict.fromkeys(ROLE_APPROVALS, "OPEN"),
        "products": products,
    }


class FakeCatalog(ReadOnlyTrino):
    def __init__(self, product: dict, fault: str = "") -> None:
        self.product, self.fault = product, fault

    def query(self, sql: str) -> list:
        p = self.product
        if "$refs" in sql:
            return [[p["snapshot_id"] + (1 if self.fault == "drift" else 0)]]
        if "$snapshots" in sql:
            return [] if self.fault == "expired" else [[p["snapshot_id"]]]
        if "information_schema.columns" in sql:
            return [[c["name"], c["type"]] for c in p["schema"]]
        if "$files" in sql:
            return [[p["expected_rows"], 0]]
        if "SELECT 1 " in sql:
            return [[1]] if self.fault == "guard" else []
        if self.fault == "unavailable":
            raise ReleaseError("Time-travel data unavailable")
        return [["synthetic"]]


class ReleaseTest(unittest.TestCase):
    def test_external_lineage_preserves_new_fields_without_changing_legacy_shape(self) -> None:
        legacy = {"snapshot_id": 1, "schema_sha256": "abc"}
        self.assertEqual(external_lineage(legacy), legacy)
        current = {
            **legacy,
            "catalog": "lakehouse",
            "namespace": "silver_030",
            "relation": 'lakehouse."silver_030"."birth_event"',
            "contract_versions": ["0.3.0"],
            "columns": [["record_key", "varchar"]],
        }
        self.assertEqual(external_lineage(current)["namespace"], "silver_030")
        self.assertNotIn("columns", external_lineage(current))

    def test_open_approvals_are_not_activation(self) -> None:
        manifest = sample_manifest()
        validate_manifest_shape(manifest)
        self.assertFalse(manifest["publication_activated"])
        manifest["approvals"]["M4_business"] = "APPROVED"
        with self.assertRaises(ReleaseError):
            validate_manifest_shape(manifest)

    def test_public_microdata_and_wrong_identity_dependency_fail(self) -> None:
        for mutation in ("public", "audience", "publication", "dependency", "contract"):
            manifest = copy.deepcopy(sample_manifest())
            product = manifest["products"][-1]
            if mutation == "public":
                product["public_serving_eligible"] = True
            elif mutation == "audience":
                product["audience"] = "PUBLIC"
            elif mutation == "publication":
                product["publication_id"] = "wrong"
            elif mutation == "dependency":
                product["foundation_dependency"]["contract_version"] = "9.0.0"
            else:
                product["contracts"] = {}
            with self.subTest(mutation=mutation), self.assertRaises(ReleaseError):
                validate_manifest_shape(manifest)

    def test_missing_altered_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.json"
            fake = FakeCatalog(sample_manifest()["products"][0])
            self.assertEqual(validate(path, "0" * 64, fake)["technical_validation"], "INCOMPLETE")
            path.write_text(json.dumps(sample_manifest()))
            expected = digest(path)
            path.write_text("{}")
            report = validate(path, expected, fake)
            self.assertEqual(report["technical_validation"], "INCOMPLETE")
            self.assertFalse(report["publication_authorized"])

    def test_missing_altered_evidence_and_exclusive_copy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, dest = root / "source.json", root / "copy.json"
            source.write_text('{"synthetic": true}')
            info = copy_once(source, dest)
            self.assertEqual(digest(source), digest(dest))
            with self.assertRaises(FileExistsError):
                copy_once(source, dest)
            manifest = {"artifacts": {"copy.json": info}}
            dest.write_text("altered")
            with self.assertRaises(ReleaseError):
                validate_retained_evidence(manifest, root)
            dest.unlink()  # Only synthetic test files; never user evidence.
            with self.assertRaises(ReleaseError):
                validate_retained_evidence(manifest, root)

    def test_incomplete_build_and_acceptance_fail(self) -> None:
        for state in ("failed_not_published", "candidate_unvalidated"):
            with self.assertRaises(ReleaseError):
                require_acceptance({"state": state, "publication_created": False})
        with self.assertRaises(ReleaseError):
            successful_build({"steps": [{"name": "03_build", "returncode": 1}]})
        with self.assertRaises(ReleaseError):
            result_check({"results": []}, GROUPS["core"], True)

    def test_snapshot_mismatch_drift_expiry_and_unavailability_fail(self) -> None:
        with self.assertRaises(ReleaseError):
            require_snapshot_match(123, 456)
        product = sample_manifest()["products"][0]
        self.assertEqual(
            FakeCatalog(product).inspect_product(product)["time_travel_sample"], "PASS"
        )
        for fault in ("drift", "expired", "unavailable", "guard"):
            with self.subTest(fault=fault), self.assertRaises(ReleaseError):
                FakeCatalog(product, fault).inspect_product(product)

    def test_source_hash_tampering_and_write_sql_fail(self) -> None:
        content = "select 1\n"
        capture = {
            "code_commit": "a" * 40,
            "implementation": {
                "synthetic.sql": {
                    "sha256": hashlib.sha256(content.encode()).hexdigest(),
                    "content": content,
                }
            },
        }
        self.assertEqual(
            implementation_identity(capture)["historical_global_git_status"], "NOT_RECORDED"
        )
        capture["implementation"]["synthetic.sql"]["content"] = "altered"
        with self.assertRaises(ReleaseError):
            implementation_identity(capture)
        client = ReadOnlyTrino()
        for sql in ("DROP TABLE x", "CREATE VIEW x AS SELECT 1", "SELECT 1; DELETE FROM x"):
            with self.subTest(sql=sql), self.assertRaises(ReleaseError):
                client.query(sql)


if __name__ == "__main__":
    unittest.main()
