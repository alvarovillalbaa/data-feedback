import unittest
from unittest.mock import patch

import temporal_split_v1 as original
import temporal_split_v11 as temporal
from test_temporal_split_v1 import POLICY, record, state


class KnownHoldoutExposureTests(unittest.TestCase):
    def test_pre_cutoff_holdouts_deny_supplied_and_recorded_exposures(self):
        exposures = {"feedback": ["a"]}
        for partition in ("test", "development"):
            initial = state(record("a", split=partition))
            self.assertEqual(original.split(initial, POLICY, exposures=exposures)["records"]["a"]["split"], partition)
            for policy in (POLICY, {key: value for key, value in POLICY.items() if key != "test_after"}):
                with self.subTest(partition=partition, policy=policy):
                    with self.assertRaisesRegex(ValueError, "holdout_exposure_feedback"):
                        temporal.split(initial, policy, exposures=exposures)
                    initial["temporal_exposures"] = [{"namespaces": exposures}]
                    with self.assertRaisesRegex(ValueError, "holdout_exposure_feedback"):
                        temporal.split(initial, policy)
                    del initial["temporal_exposures"]

    def test_valid_exposures_survive_the_split_for_later_checks(self):
        initial = state(record("a", split="train"))
        result = temporal.split(initial, POLICY, exposures={"retrieval": ["a"]})
        self.assertNotIn("temporal_exposures", initial)
        self.assertEqual(result["temporal_exposures"][-1]["namespaces"], {"retrieval": ["a"]})
        self.assertEqual(result["temporal_exposures"][-1]["version"], temporal.VERSION)
        self.assertEqual(temporal.audit(result)["accepted_records"], 1)
        result["records"]["a"]["split"] = "test"
        with self.assertRaisesRegex(ValueError, "holdout_exposure_retrieval"):
            temporal.audit(result)

    def test_release_checks_deny_recorded_holdout_exposure_before_io(self):
        contaminated = original.split(state(record("a", split="test")), POLICY)
        contaminated["temporal_exposures"] = [{"namespaces": {"prompts": ["a"]}}]
        with patch.object(original, "release") as publish, patch.object(original, "check_release") as verify:
            with self.assertRaisesRegex(ValueError, "holdout_exposure_prompts"):
                temporal.release("candidate", contaminated, directory=None, source_root=None, created_at=None)
            with self.assertRaisesRegex(ValueError, "holdout_exposure_prompts"):
                temporal.check_release("candidate", contaminated, directory=None)
            publish.assert_not_called()
            verify.assert_not_called()
