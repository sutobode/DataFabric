"""Evidence gate tests without Docker or optional database dependencies."""

import copy
import unittest

from transform.jobs.gold_marts import REQUIRED, validate_evidence


class MartEvidenceTest(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
