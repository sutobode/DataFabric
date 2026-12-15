"""Evidence gate tests without Docker or optional database dependencies."""

import copy
import unittest

from transform.jobs.gold_marts import (
    REQUIRED,
    evidence_mapping_matches,
    required_fields,
    validate_evidence,
    validate_fields,
    validate_foundation_silver_lineage,
)


class MartEvidenceTest(unittest.TestCase):
    def test_dq_profile_requires_observed_status_and_flag_fields(self) -> None:
        required = required_fields("dq")["fact_birth_outcome"]
        validate_fields(required, required, "fact_birth_outcome")
        for missing in ("quality_flags", "gestational_age_status", "source_system"):
            actual = {name: typ for name, typ in required.items() if name != missing}
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                validate_fields(actual, required, "fact_birth_outcome")

    def test_maternal_profile_requires_real_age_fields(self) -> None:
        core = required_fields("core")["fact_birth_outcome"]
        maternal = required_fields("maternal")["fact_birth_outcome"]
        validate_fields(core, core, "fact_birth_outcome")
        with self.assertRaises(ValueError):
            validate_fields(core, maternal, "fact_birth_outcome")
        validate_fields(maternal, maternal, "fact_birth_outcome")
        with self.assertRaises(ValueError):
            validate_fields(
                {**maternal, "mother_age_years": "varchar"}, maternal, "fact_birth_outcome"
            )
        self.assertNotIn("mother_age_years", REQUIRED["fact_birth_outcome"])
        with self.assertRaises(ValueError):
            required_fields("smoking")

    def setUp(self) -> None:
        self.proof = {
            "state": "candidate_validated_not_published",
            "publication_created": False,
            "variables": {
                "data_years": [2021, 2022, 2023, 2024],
                "gold_candidate_schema": "gold_test_foundation",
                "gold_publication_id": "gold_test_foundation",
            },
            "counts": {"fact_birth_outcome": 14681046},
            "candidate_snapshots_after": {name: [[i + 1]] for i, name in enumerate(REQUIRED)},
        }

    def test_complete_evidence_preserves_snapshot_ids(self) -> None:
        schema, publication, snapshots = validate_evidence(self.proof)
        self.assertEqual(schema, publication)
        self.assertEqual(set(snapshots), set(REQUIRED))
        self.assertEqual(snapshots["fact_birth_outcome"], 1)

    def test_failed_unvalidated_published_or_incomplete_proof_is_rejected(self) -> None:
        for update in (
            {"state": "failed_not_published"},
            {"state": "candidate_unvalidated"},
            {"publication_created": True},
            {"counts": {"fact_birth_outcome": 3693386}},
            {"candidate_snapshots_after": {}},
        ):
            with self.subTest(update=update), self.assertRaises(ValueError):
                validate_evidence({**self.proof, **update})

    def test_partial_years_and_missing_snapshot_are_rejected(self) -> None:
        for kind in ("years", "snapshot"):
            proof = copy.deepcopy(self.proof)
            if kind == "years":
                proof["variables"]["data_years"] = [2021]
            else:
                proof["candidate_snapshots_after"]["fact_birth_outcome"] = [[None]]
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                validate_evidence(proof)

    def test_foundation_silver_namespace_and_versions_cannot_mix(self) -> None:
        proof = copy.deepcopy(self.proof)
        proof.update(
            {
                "silver_interface_contract_version": "0.3.0",
                "silver_row_versions": {
                    "birth_event": [["0.3.0"]],
                    "maternal_factor": [["0.3.0"]],
                },
                "inputs": {
                    name: {
                        "namespace": "silver_030",
                        "relation": f'lakehouse."silver_030"."{name}"',
                    }
                    for name in ("birth_event", "maternal_factor", "ref__nchs_code")
                },
            }
        )
        proof["variables"]["gold_silver_namespace"] = "silver_030"
        validate_foundation_silver_lineage(proof, "silver_030")
        with self.assertRaises(ValueError, msg="selected namespace mismatch must fail"):
            validate_foundation_silver_lineage(proof, "silver")
        proof["silver_row_versions"]["maternal_factor"] = [["0.1.4"]]
        with self.assertRaises(ValueError, msg="mixed row contracts must fail"):
            validate_foundation_silver_lineage(proof, "silver_030")

    def test_old_input_shape_is_compatible_but_explicit_lineage_is_enforced(self) -> None:
        old = {"silver.dq_metrics": {"snapshot_id": 1, "schema_sha256": "x"}}
        new = {
            "silver.dq_metrics": {
                "snapshot_id": 1,
                "schema_sha256": "x",
                "namespace": "silver_030",
            }
        }
        self.assertTrue(evidence_mapping_matches(old, new))
        explicit = copy.deepcopy(new)
        explicit["silver.dq_metrics"]["namespace"] = "silver"
        self.assertFalse(evidence_mapping_matches(explicit, new))


if __name__ == "__main__":
    unittest.main()
