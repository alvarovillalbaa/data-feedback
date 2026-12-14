from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from data_feedback import pipeline as owner
from data_feedback import releases
from data_feedback.io import digest, read
import temporal_split_v1 as temporal

ROOT = Path(__file__).resolve().parents[3]
CUTOFF = "2026-01-01T00:00:00Z"
POLICY = {"seed": 17, "near_threshold": .8, "test_after": CUTOFF}


def record(rid, time="2025-01-01T00:00:00Z", **changes):
    content = rid + " distinct synthetic material"
    return {"record_id": rid, "content": content, "content_hash": digest(content),
            "event_time": time, "source_family_id": "family-" + rid,
            "entity_id": "entity-" + rid, "session_id": "session-" + rid,
            "parent_record_ids": [], "quality": .8, "uncertainty": .2,
            "labels": [], "transformations": [], **changes}


def state(*records):
    return {"revision": "synthetic-diagnostic-v1", "records": {r["record_id"]: r for r in records},
            "selected": [r["record_id"] for r in records], "quarantine": [], "history": [],
            "withdrawn": [], "invalidated": [], "superseded": {}, "exports": {}, "feedback_ids": []}


class TemporalSplitTests(unittest.TestCase):
    def test_existing_fixture_bypass_now_denied_without_mutation(self):
        original = owner.ingest(read(ROOT / "fixtures/manifest.json"), root=ROOT / "fixtures", revision="temporal-probe")
        original_hash = digest(original)
        policy = {**POLICY, "test_after": "2025-01-01T00:00:00Z"}
        baseline = owner.split(original, policy)
        self.assertEqual(sum(r["split"] == "train" for r in baseline["records"].values()), 50)
        self.assertEqual(owner.audit(baseline, {"retrieval": baseline["selected"]})["known_family_leaks"], 0)
        with self.assertRaises(temporal.TemporalBoundaryError) as caught:
            temporal.split(original, policy)
        self.assertIn("recent_group_prior_nonholdout", str(caught.exception))
        self.assertEqual(sum(len(g["record_ids"]) for g in caught.exception.report["groups"]), 50)
        self.assertEqual(digest(original), original_hash)

    def test_complete_identity_group_cutoff_includes_unselected_member(self):
        for identity in ("parent", "source_family_id", "entity_id", "session_id", "exact", "estimated_near"):
            early, late = record("early"), record("late", CUTOFF)
            if identity == "parent": late["parent_record_ids"] = ["early"]
            elif identity == "exact": late.update(content=early["content"], content_hash=early["content_hash"])
            elif identity == "estimated_near":
                early["content"] = "alpha beta gamma delta epsilon zeta eta theta iota kappa"
                late["content"] = early["content"] + " extra"
                for r in (early, late): r["content_hash"] = digest(r["content"])
            else: late[identity] = early[identity]
            initial = state(early, late); initial["selected"] = ["early"]
            with self.subTest(identity=identity):
                result = temporal.split(initial, POLICY)
                self.assertEqual({r["split"] for r in result["records"].values()}, {"test"})
                self.assertEqual(result["selected"], ["early"])
                self.assertEqual(len(temporal.eligibility(result)["groups"]), 1)
                with self.assertRaisesRegex(temporal.TemporalBoundaryError, "recent_group_known_exposure"):
                    temporal.audit(result, {"retrieval": ["early"]})

    def test_ancestor_chain_and_prior_use_are_not_laundered(self):
        initial = state(record("ancestor", split="train"), record("child", parent_record_ids=["ancestor"]),
                        record("grandchild", CUTOFF, parent_record_ids=["child"]))
        with self.assertRaisesRegex(temporal.TemporalBoundaryError, "recent_group_prior_nonholdout"):
            temporal.split(initial, POLICY)
        unassigned = state(record("a", CUTOFF))
        with self.assertRaisesRegex(temporal.TemporalBoundaryError, "recent_group_known_exposure"):
            temporal.split(unassigned, POLICY, exposures={"retrieval": ["a"]})
        unassigned["temporal_exposures"] = [{"namespaces": {"prompts": ["a"]}}]
        with self.assertRaisesRegex(temporal.TemporalBoundaryError, "recent_group_known_exposure"):
            temporal.split(unassigned, POLICY)

    def test_existing_holdouts_and_pre_cutoff_assignments_preserved(self):
        for prior in ("test", "development"):
            for time in ("2025-01-01T00:00:00Z", CUTOFF):
                result = temporal.split(state(record("a", time, split=prior)), POLICY)
                self.assertEqual(result["records"]["a"]["split"], prior)
        result = temporal.split(state(record("a", split="train")), POLICY)
        self.assertEqual(result["records"]["a"]["split"], "train")

    def test_conflicting_prior_splits_remain_rejected(self):
        initial = state(record("a", split="test"), record("b", parent_record_ids=["a"], split="development"))
        with self.assertRaisesRegex(ValueError, "existing_split_conflict"):
            temporal.split(initial, POLICY)

    def test_timestamp_offsets_precision_and_boundary(self):
        self.assertEqual(temporal.instant(CUTOFF), temporal.instant("2026-01-01T00:59:00+00:59"))
        self.assertEqual(temporal.instant(CUTOFF), temporal.instant("2025-12-31T23:01:00-00:59"))
        self.assertEqual(temporal.instant(CUTOFF), temporal.instant("2026-01-01T00:00:00.000000000Z"))
        self.assertEqual(temporal.instant("2026-01-01T00:00:00.123456Z"),
                         temporal.instant("2026-01-01T00:00:00.123456000+00:00"))
        for bad in ["2026-01-01T00:00:00+00:60", "2026-01-01T00:00:00-01:99", "2026-01-01T00:00:00+24:00",
                    "2026-01-01T00:00:00", "2026-01-01T00:00:60Z", "2026-02-30T00:00:00Z",
                    "2026-01-01T00:00:00.0000001Z", "2026-01-01T00:00:00.1234560001Z", None]:
            with self.subTest(bad=bad), self.assertRaises(ValueError): temporal.instant(bad)
        before = temporal.split(state(record("a", "2025-12-31T23:59:59.999999Z", split="train")), POLICY)
        self.assertEqual(before["records"]["a"]["split"], "train")
        for time in [CUTOFF, "2026-01-01T01:00:00+01:00", "2025-12-31T23:00:00-01:00"]:
            with self.subTest(time=time), self.assertRaises(temporal.TemporalBoundaryError):
                temporal.split(state(record("a", time, split="train")), POLICY)

    def test_no_cutoff_outputs_match_owner(self):
        initial = state(record("a", split="train"), record("b", split="test"))
        policy = {"seed": 17, "near_threshold": .8}
        actual, expected = temporal.split(initial, policy), owner.split(initial, policy)
        self.assertEqual(actual, expected)
        self.assertEqual(temporal.audit(actual), owner.audit(expected))
        selection = {"probability": 1., "seed": 1, "mode": "random"}
        self.assertEqual(temporal.review_export(selection, actual), owner.review_export(selection, expected))
        feedback = {"records": [], "version": "empty"}
        self.assertEqual(temporal.apply_feedback(feedback, actual), owner.apply_feedback(feedback, expected))

    def test_all_boundaries_refuse_stale_state_before_effects(self):
        stale = owner.split(state(record("a", CUTOFF, split="train")), POLICY)
        original = digest(stale)
        selection = {"probability": 1., "seed": 1, "mode": "random"}
        for name, call in [
            ("exposure", lambda: temporal.audit(stale, {"retrieval": ["a"]})),
            ("record_exposure", lambda: temporal.record_exposure(stale, {"prompts": ["a"]})),
            ("review", lambda: temporal.review_export(selection, stale)),
            ("feedback", lambda: temporal.apply_feedback({"records": []}, stale)),
            ("release", lambda: temporal.release("denied", stale, directory="unused-denied-path", source_root=".", created_at=CUTOFF)),
            ("check_release", lambda: temporal.check_release("missing", stale, directory="unused-denied-path"))]:
            with self.subTest(boundary=name), patch.object(releases, "release") as release, patch.object(releases, "check_release") as check:
                with self.assertRaises(temporal.TemporalBoundaryError): call()
                release.assert_not_called(); check.assert_not_called()
                self.assertEqual(digest(stale), original)

    def test_feedback_review_refuses_holdout_without_silently_filtering(self):
        heldout = temporal.split(state(record("a", CUTOFF)), POLICY)
        with self.assertRaisesRegex(temporal.TemporalBoundaryError, "recent_group_known_exposure"):
            temporal.review_export({"probability": 1., "seed": 1}, heldout)
        self.assertEqual(heldout["selected"], ["a"])

    def test_known_exposure_is_explicit_retained_and_group_protected(self):
        initial = temporal.split(state(record("a", split="train")), POLICY)
        new = temporal.record_exposure(initial, {"retrieval": ["a"]})
        self.assertNotIn("temporal_exposures", initial)
        self.assertEqual(new["temporal_exposures"][0]["namespaces"], {"retrieval": ["a"]})
        new["records"]["late"] = record("late", CUTOFF, parent_record_ids=["a"])
        with self.assertRaises(temporal.TemporalBoundaryError) as caught:
            temporal.split(new, POLICY)
        self.assertIn("recent_group_known_exposure", str(caught.exception))
        self.assertIn("recent_group_prior_nonholdout", str(caught.exception))

    def test_public_calls_refuse_changed_baseline_even_without_cutoff(self):
        initial = state(record("a", split="train"))
        with patch.object(temporal, "BASELINE_SHA256", "0" * 64), patch.object(owner, "split") as delegated:
            with self.assertRaisesRegex(ValueError, "temporal_baseline_manifest_changed"):
                temporal.split(initial, {"seed": 17})
            delegated.assert_not_called()
        actual = owner.__file__
        with patch.object(owner, "__file__", str(ROOT / "src/data_feedback/io.py")):
            with self.assertRaisesRegex(ValueError, "temporal_baseline_source_changed"):
                temporal.eligibility(initial)
        self.assertEqual(owner.__file__, actual)
        read_bytes = Path.read_bytes
        def changed_bytes(path):
            return b"changed baseline source" if path == Path(actual) else read_bytes(path)
        with patch.object(Path, "read_bytes", changed_bytes):
            with self.assertRaisesRegex(ValueError, "temporal_baseline_source_changed"):
                temporal.audit(initial)


if __name__ == "__main__":
    unittest.main()
