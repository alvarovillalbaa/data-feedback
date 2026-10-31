"""T2: synthetic local data; no production services or database."""

from copy import deepcopy
import hashlib
from pathlib import Path
import tempfile
import unittest

from data_feedback import ingest, split, curate, audit, review_export, apply_feedback, withdraw, release, check_release
from data_feedback.io import encoded, read, write


def record(rid="a", **kwargs):
    return {"record_id": rid, "content": "station alpha unique power 7 kW", "source_family_id": "family-" + rid,
        "entity_id": "entity-" + rid, "session_id": "session-" + rid, "parent_record_ids": [],
        "modality": "text", "event_time": "2026-01-01T00:00:00Z", "sensitivity_review": "approved",
        "sensitivity_tags": [], "quality": 0.9, "uncertainty": 0.5, "stratum": "common", **kwargs}


def source(records):
    raw = {"records": records}
    return raw, {"source_id": "fixture-v1", "path": "raw.json", "sha256": hashlib.sha256(encoded(raw)).hexdigest(),
        "source_version": "v1", "source_url": "urn:ai03:invented", "acquired_at": "2026-10-31T00:00:00Z",
        "acquisition_method": "authored synthetic fixture", "license_ref": "urn:ai03:fixture-permission-v1",
        "retention_policy": "retain synthetic research evidence; no personal records",
        "rights": {"status": "permission_confirmed", "basis": "authored synthetic fixture",
                   "allowed_uses": ["research", "redistribution"], "redistribution": "allowed"},
        "sensitivity": "synthetic_only"}


def feedback(**kwargs):
    return {"records": [{"feedback_id": "f1", "target_record_id": "a", "rubric_version": "ai03-review-v1",
        "label": "incorrect", "confidence": 1.0, "reviewer_type": "rule-generated", "reviewer_id": "oracle-v1",
        "reason_code": "arithmetic", "timestamp": "2026-10-31T00:00:00Z", "adjudication_status": "resolved",
        "effort_seconds": 30, "effort_basis": "simulated", "replacement_record_id": "z-corrected",
        "replacement_content": "station alpha unique power 9 kW", **kwargs}]}


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ai03-unit-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def admit(self, records=None, change=None):
        raw, manifest = source(records or [record(split="train")])
        if change:
            manifest.update(change)
        write(self.root / "raw.json", raw)
        return ingest({"sources": [manifest]}, root=self.root, revision="test-v1")

    def state(self, records=None):
        return split(self.admit(records), {"seed": 17, "near_threshold": 0.8})

    def export(self, state, version="fixture-v1"):
        return release(version, state, directory=self.root / version, source_root=self.root,
                       created_at="2026-10-31T00:00:00Z")

    def test_raw_hash_mismatch_fails(self):
        with self.assertRaisesRegex(ValueError, "source_digest_mismatch"):
            self.admit(change={"sha256": "0" * 64})

    def test_missing_rights_quarantines_without_content(self):
        state = self.admit(change={"rights": {}})
        self.assertFalse(state["records"])
        self.assertIn("unresolved_rights", state["quarantine"][0]["reasons"])
        self.assertNotIn("content", state["quarantine"][0])

    def test_sensitive_canary_is_quarantined(self):
        state = self.admit([record(content="fake.person@example.invalid")])
        self.assertEqual(state["quarantine"][0]["signals"], ["email"])

    def test_detector_does_not_claim_absence(self):
        state = self.state([record(content="fake person at example dot invalid")])
        self.assertEqual(audit(state)["accepted_records"], 1)
        self.assertTrue(audit(state)["semantic_contamination_unknown"])

    def test_cycle_and_missing_parent_fail(self):
        with self.assertRaisesRegex(ValueError, "lineage_cycle"):
            self.admit([record("a", parent_record_ids=["b"]), record("b", parent_record_ids=["a"])])

    def test_cross_split_exact_duplicate_fails(self):
        with self.assertRaisesRegex(ValueError, "existing_split_conflict"):
            self.state([record("a", split="train"), record("b", split="test")])

    def test_transitive_entity_and_parent_group(self):
        state = self.state([record("a"), record("b", content="other unique thing 992", entity_id="entity-a"),
                            record("c", content="new unrelated child", parent_record_ids=["b"])])
        self.assertEqual(len({r["split_group_id"] for r in state["records"].values()}), 1)

    def test_near_duplicate_detection(self):
        state = self.state([record("a"), record("b", content="station alpha unique power 7 kW today")])
        self.assertIn("estimated_near", state["duplicate_report"][0]["reasons"])

    def test_time_holdout_applies_to_whole_family(self):
        state = split(self.admit([record("a"), record("b", parent_record_ids=["a"], event_time="2026-09-01T00:00:00Z")]),
                      {"seed": 1, "test_after": "2026-06-01T00:00:00Z"})
        self.assertEqual({r["split"] for r in state["records"].values()}, {"test"})

    def test_exposure_namespaces_fail_closed(self):
        state = self.state([record(split="test")])
        for namespace in ("prompts", "retrieval", "judge-demonstrations", "feedback"):
            with self.assertRaisesRegex(ValueError, "holdout_exposure"):
                audit(state, {namespace: ["a"]})

    def test_quality_rejection_retained(self):
        state = curate({"quality_min": 0.95}, self.state())
        self.assertFalse(state["selected"])
        self.assertEqual(state["history"][-1]["rejected"], [{"record_id": "a", "reason": "quality"}])

    def test_deterministic_transforms_and_input_immutable(self):
        state = self.state()
        original = deepcopy(state)
        self.assertEqual(curate({"seed": 7}, state), curate({"seed": 7}, state))
        self.assertEqual(state, original)

    def test_sampling_probabilities_and_frame_retained(self):
        state = self.state()
        for mode in ("random", "uncertainty", "diversity", "mixed"):
            packet = review_export({"mode": mode, "seed": 4, "probability": 0.5}, state)
            self.assertGreater(packet["frame"][0]["inclusion_probability"], 0)
            self.assertEqual(packet, review_export(packet["policy"], state))

    def test_feedback_cannot_touch_holdout(self):
        with self.assertRaisesRegex(ValueError, "holdout_feedback_forbidden"):
            apply_feedback(feedback(), self.state([record(split="test")]))

    def test_feedback_disagreement_requires_resolution(self):
        with self.assertRaisesRegex(ValueError, "unresolved_feedback"):
            apply_feedback(feedback(adjudication_status="disputed"), self.state())

    def test_correction_preserves_labels_lineage_and_split(self):
        state = apply_feedback(feedback(), self.state())
        self.assertEqual(state["records"]["z-corrected"]["parent_record_ids"], ["a"])
        self.assertEqual(state["records"]["z-corrected"]["labels"][0]["reviewer_type"], "rule-generated")
        self.assertEqual(state["records"]["z-corrected"]["split"], "train")
        self.assertNotIn("a", state["selected"])

    def test_withdrawal_revokes_descendant_exports(self):
        state = apply_feedback(feedback(), self.state())
        state, _ = self.export(state)
        state, impact = withdraw(["a"], state)
        self.assertEqual(impact, {"records": ["a", "z-corrected"], "exports": ["fixture-v1"]})
        self.assertFalse(state["selected"])
        with self.assertRaisesRegex(ValueError, "revoked_release"):
            check_release("fixture-v1", state, directory=self.root / "fixture-v1")

    def test_correction_prevents_stale_release(self):
        state, _ = self.export(self.state())
        corrected = apply_feedback(feedback(), state)
        with self.assertRaisesRegex(ValueError, "revoked_release"):
            check_release("fixture-v1", corrected, directory=self.root / "fixture-v1")

    def test_correction_invalidates_existing_descendants(self):
        state = self.state([record(split="train"), record("child", parent_record_ids=["a"],
                            content={"observation": "derived", "power": 7}, modality="structured")])
        state, _ = self.export(state)
        corrected = apply_feedback(feedback(), state)
        self.assertIn("child", corrected["invalidated"])
        self.assertNotIn("child", corrected["selected"])
        with self.assertRaisesRegex(ValueError, "revoked_release"):
            check_release("fixture-v1", corrected, directory=self.root / "fixture-v1")

    def test_export_hash_and_fnd01(self):
        state, manifest = self.export(self.state())
        self.assertEqual(manifest["row_count"], 1)
        self.assertEqual(check_release("fixture-v1", state, directory=self.root / "fixture-v1")["status"], "active")
        (self.root / "fixture-v1" / "records.json").write_text("{}")
        with self.assertRaises(ValueError):
            check_release("fixture-v1", state, directory=self.root / "fixture-v1")

    def test_export_refuses_changed_raw_source(self):
        state = self.state()
        (self.root / "raw.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "source_changed"):
            self.export(state)

    def test_export_cannot_overwrite(self):
        state, _ = self.export(self.state())
        with self.assertRaisesRegex(ValueError, "existing_dataset_version"):
            self.export(state)

    def test_path_and_symlink_escape(self):
        raw, metadata = source([record()])
        metadata["path"] = "../outside.json"
        with self.assertRaisesRegex(ValueError, "source_path_escape"):
            ingest({"sources": [metadata]}, root=self.root, revision="test-v1")
        (self.root / "escape.json").symlink_to(self.root.parent / "outside.json")
        metadata["path"] = "escape.json"
        with self.assertRaises((ValueError, FileNotFoundError)):
            ingest({"sources": [metadata]}, root=self.root, revision="test-v1")

    def test_duplicate_json_key_fails(self):
        (self.root / "ambiguous.json").write_text('{"x":1,"x":2}')
        with self.assertRaisesRegex(ValueError, "duplicate_json_key"):
            read(self.root / "ambiguous.json")

    def test_nan_quality_quarantines(self):
        state = self.admit([record(quality=None)])
        self.assertFalse(state["selected"])


if __name__ == "__main__":
    unittest.main()
