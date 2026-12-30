"""Train-only release and withdrawal behavior on synthetic, disjoint families."""

from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from data_feedback.io import digest, encoded, read
from data_feedback.training import materialize, verify_receipt, withdrawal_impact


FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "training"


class TrainingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="ai03-views-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "views"
        self.manifest = read(FIXTURES / "manifest.json")
        self.source = self.manifest["sources"][0]
        self.records = read(FIXTURES / "tasks.json")["records"]
        self.store(self.records, self.source)

    def store(self, records, source):
        data = encoded({"records": records})
        (self.root / source["path"]).write_bytes(data)
        source["sha256"] = sha256(data).hexdigest()

    def build(self, destination=None, seed=42):
        return materialize(self.manifest, root=self.root, seed=seed, revision="fixture-v1",
                           directory=destination or self.out)

    def test_pinned_outputs_replay_and_match_approved_views(self):
        receipt = self.build()
        self.assertEqual(self.build(self.root / "replay"), receipt)
        self.assertEqual(receipt["family_counts"], {"train": 3, "development": 1, "test": 1, "feedback": 1})
        self.assertEqual(receipt["known_family_leaks"], 0)
        self.assertEqual(verify_receipt(self.out, expected_sha256=digest(receipt)), receipt)
        self.assertEqual(read(self.out / "sft.jsonl")["messages"][-1], {"role": "assistant", "content": "9"})
        pair = read(self.out / "pairs.jsonl")
        self.assertEqual((pair["chosen"], pair["rejected"]), ("cooling", "drying"))
        problem = read(self.out / "verifiable.jsonl")
        self.assertEqual(problem["verifier_revision"], "v1")
        self.assertEqual([msg["role"] for msg in problem["messages"]], ["user"])
        self.assertNotIn("gold", problem)
        self.assertFalse(any("test-only" in path.read_text() or "dev-only" in path.read_text()
                             or "birches" in path.read_text() or "chalk" in path.read_text()
                             for path in self.out.iterdir()))
        with self.assertRaises(FileExistsError):
            self.build()

    def test_unresolved_rights_or_sensitive_source_cannot_export(self):
        for change in ({"status": "unresolved"}, {"allowed_uses": ["verify", "evaluate", "feedback"]},
                       {"allowed_uses": "train verify evaluate feedback"}, {"basis": "  "}):
            with self.subTest(change=change):
                original = deepcopy(self.source["rights"])
                self.source["rights"].update(change)
                with self.assertRaises(ValueError):
                    self.build()
                self.source["rights"] = original
        self.records[0]["sensitivity_tags"] = ["unresolved"]
        self.store(self.records, self.source)
        with self.assertRaisesRegex(ValueError, "quarantined"):
            self.build()
        self.assertFalse(self.out.exists())

    def test_rejects_holdout_access_before_generation(self):
        for namespace in ("retrieval", "judge-demonstrations", "prompts", "feedback"):
            with self.subTest(namespace=namespace):
                self.manifest["exposures"] = {namespace: ["test-only"]}
                with self.assertRaisesRegex(ValueError, "holdout_exposure"):
                    self.build()
        self.assertFalse(self.out.exists())

    def test_denies_unknown_rights_and_feedback_exposures(self):
        self.manifest["exposures"] = {"prompts": ["incoming"]}
        with self.assertRaisesRegex(ValueError, "nontraining_exposure"):
            self.build()
        self.manifest["exposures"] = {}
        self.records[0]["allowed_uses"] = ["evaluate"]
        self.store(self.records, self.source)
        with self.assertRaisesRegex(ValueError, "unsupported_task_metadata"):
            self.build()
        self.assertFalse(self.out.exists())

    def test_rejects_family_parent_and_model_visible_collisions(self):
        train = self.records[0]
        for edit in ({"source_family_id": train["source_family_id"]},
                     {"entity_id": train["entity_id"]}, {"session_id": train["session_id"]},
                     {"parent_record_ids": ["sum"]},
                     {"content": {"context": train["content"]["context"].swapcase(),
                                  "prompt": train["content"]["prompt"], "gold": "different label"}}):
            with self.subTest(edit=edit):
                records = deepcopy(self.records)
                records[4].update(edit)
                self.store(records, self.source)
                with self.assertRaisesRegex(ValueError, "split_conflict"):
                    self.build()

    def test_exact_duplicates_count_once_unless_supervision_conflicts(self):
        self.records.append({**deepcopy(self.records[0]), "record_id": "sum-again"})
        self.store(self.records, self.source)
        self.assertEqual(self.build()["views"]["sft"]["count"], 1)
        self.assertEqual(read(self.out / "lineage.json")["deduplicated"], 1)
        self.records[-1]["content"]["gold"] = "23"
        self.store(self.records, self.source)
        with self.assertRaisesRegex(ValueError, "conflicting_duplicate"):
            self.build(self.root / "other")

    def test_invalid_labels_are_refused(self):
        for index, change in [(0, {"review": {}}), (1, {"rejected": " COOLING "}), (2, {"gold": "3"})]:
            with self.subTest(change=change):
                records = deepcopy(self.records)
                records[index]["content"].update(change)
                self.store(records, self.source)
                with self.assertRaises(ValueError):
                    self.build()
        self.assertFalse(self.out.exists())

    def test_rejects_substituted_source_receipt_lineage_or_rows(self):
        path = self.root / self.source["path"]
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "source_digest"):
            self.build()
        path.write_bytes(original)
        pin = digest(self.build())
        with self.assertRaisesRegex(ValueError, "digest_mismatch"):
            verify_receipt(self.out, expected_sha256="0" * 64)
        for name in ("receipt.json", "sft.jsonl", "pairs.jsonl", "verifiable.jsonl", "lineage.json"):
            with self.subTest(name=name):
                path = self.out / name
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaisesRegex(ValueError, "digest_mismatch"):
                    verify_receipt(self.out, expected_sha256=pin)
                path.write_bytes(original)
        (self.out / "test.jsonl").write_text("held-out")
        with self.assertRaisesRegex(ValueError, "unexpected_training_files"):
            verify_receipt(self.out, expected_sha256=pin)

    def test_deleted_source_traces_through_parent_and_adapter_lineage(self):
        extra = {**self.source, "source_id": "other", "path": "other.json"}
        self.records[1]["parent_record_ids"] = ["sum"]
        self.store(self.records[:1], self.source)
        self.store(self.records[1:], extra)
        self.manifest["sources"].append(extra)
        pin = digest(self.build())
        (self.root / self.source["path"]).unlink()
        adapters = [{"adapter_id": aid, "parents": parents, "receipt_sha256": pin, "view": view}
                    for aid, parents, view in [("A", [], "sft"), ("B", [], "pairs"),
                                               ("C", ["B"], "verifiable"), ("D", [], "verifiable")]]
        impact = withdrawal_impact(["synthetic-v1"], receipts={pin: self.out}, adapters=adapters)
        self.assertEqual(impact["retire_adapters"], ["A", "B", "C"])
        self.assertEqual(impact["affected"][pin], {"sft": ["sum"], "pairs": ["order"]})
        adapters[0]["parents"] = ["C"]
        with self.assertRaisesRegex(ValueError, "unknown_or_duplicate_adapter"):
            withdrawal_impact(["synthetic-v1"], receipts={pin: self.out}, adapters=adapters)
