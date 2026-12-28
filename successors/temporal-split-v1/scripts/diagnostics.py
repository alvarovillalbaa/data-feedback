"""Bounded synthetic temporal-boundary diagnostics; no original study rewrite."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import platform
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(HERE / "src"), str(ROOT / "src")]
import temporal_split_v1 as temporal
from data_feedback import pipeline as owner
from data_feedback import releases
from data_feedback.io import read, write, digest

POLICY = {"seed": 17, "near_threshold": .8, "test_after": "2026-01-01T00:00:00Z"}


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources():
    return sorted([*HERE.glob("src/*.py"), *HERE.glob("scripts/*.py"),
                   *HERE.glob("tests/*.py"), HERE / "protocol.json", HERE / "baseline.json"])


def inputs():
    paths = [ROOT / name for name in ("protocols/freeze.json", "fixtures/raw.json", "fixtures/manifest.json")]
    paths += [ROOT / "results" / stage / name for stage in ("pilot", "main")
              for name in ("ledger.json", "analysis.json", "provenance.json")]
    return paths


def check_original():
    frozen = read(ROOT / "protocols/freeze.json")
    for name, sha in frozen["files"].items():
        if file_hash(ROOT / name) != sha:
            raise ValueError("original_frozen_source_changed: " + name)
    discovered = {str(p.relative_to(ROOT)) for p in [*ROOT.glob("src/**/*.py"), ROOT / "experiments/study.py",
                  ROOT / "protocols/study.json", ROOT / "rubrics/review.md"]}
    if discovered != set(frozen["files"]):
        raise ValueError("original_frozen_inventory_changed")


def freeze():
    check_original()
    write(HERE / "freeze.json", {"version": temporal.VERSION, "frozen_at": datetime.now(timezone.utc).isoformat(),
          "source": {str(p.relative_to(ROOT)): file_hash(p) for p in sources()},
          "inputs": {str(p.relative_to(ROOT)): file_hash(p) for p in inputs()}})


def check_bindings():
    check_original()
    frozen = read(HERE / "freeze.json")
    if frozen["version"] != temporal.VERSION or set(frozen["source"]) != {str(p.relative_to(ROOT)) for p in sources()}:
        raise ValueError("successor_version_or_inventory_changed")
    for group in ("source", "inputs"):
        for name, sha in frozen[group].items():
            if file_hash(ROOT / name) != sha:
                raise ValueError("successor_binding_changed: " + name)


def fixture():
    return owner.ingest(read(ROOT / "fixtures/manifest.json"), root=ROOT / "fixtures", revision="temporal-diagnostic-v1")


def summary(state):
    return {"records": len(state["records"]), "selected_records": len(state["selected"]),
            "splits": {name: sum(r.get("split") == name for r in state["records"].values()) for name in owner.SPLITS},
            "output_state_sha256": digest(state)}


def feedback(target):
    return {"version": "synthetic-feedback-v1", "records": [{"feedback_id": "synthetic-label", "target_record_id": target,
        "rubric_version": "ai03-review-v1", "label": "correct", "confidence": 1., "reviewer_type": "rule-generated",
        "reviewer_id": "synthetic-reference", "reason_code": "diagnostic-only", "timestamp": "2026-01-01T00:00:00Z",
        "adjudication_status": "resolved", "effort_seconds": 0., "effort_basis": "simulated"}]}


def cases():
    initial = fixture()
    stale = owner.split(initial, POLICY)
    first = stale["selected"][0]
    counterfactual = deepcopy(initial)
    for r in counterfactual["records"].values():
        del r["split"]
    heldout = temporal.split(counterfactual, POLICY)
    test_prior = deepcopy(initial)
    development_prior = deepcopy(initial)
    for r in test_prior["records"].values(): r["split"] = "test"
    for r in development_prior["records"].values(): r["split"] = "development"
    used = temporal.record_exposure(temporal.split(initial, {**POLICY, "test_after": "2027-01-01T00:00:00Z"}),
                                    {"retrieval": [first]})
    sample = {"probability": 1., "seed": 1, "mode": "random"}

    def baseline():
        diagnostics = owner.audit(stale, {"retrieval": stale["selected"]})
        if summary(stale)["splits"]["train"] != 50:
            raise AssertionError("original_repro_changed")
        return {**summary(stale), "retrieval_audit": diagnostics, "interpretation": "Observed original defect; not successor eligibility"}

    def reject_delegate(name):
        with patch.object(releases, name, side_effect=AssertionError("unexpected_release_delegation")):
            if name == "release":
                return temporal.release("denied", stale, directory="unused-denied-path", source_root=ROOT / "fixtures", created_at=POLICY["test_after"])
            return temporal.check_release("denied", stale, directory="unused-denied-path")

    def compatible():
        policy = {"seed": 17, "near_threshold": .8}
        a, b = temporal.split(initial, policy), owner.split(initial, policy)
        if a != b or temporal.audit(a) != owner.audit(b) or temporal.review_export(sample, a) != owner.review_export(sample, b):
            raise AssertionError("no_cutoff_incompatibility")
        empty = {"records": [], "version": "empty"}
        if temporal.apply_feedback(empty, a) != owner.apply_feedback(empty, b):
            raise AssertionError("no_cutoff_feedback_incompatibility")
        return summary(a)

    bad_record = deepcopy(initial)
    bad_record["records"][first]["event_time"] = "2025-12-31T23:59:59.9999999Z"
    scheduled = [
        ("original-cutoff-bypass", None, baseline),
        ("split-prior-train-denied", "recent_group_prior_nonholdout", lambda: temporal.split(initial, POLICY)),
        ("stale-exposure-denied", "recent_group_not_heldout", lambda: temporal.audit(stale, {"retrieval": stale["selected"]})),
        ("stale-review-denied", "recent_group_not_heldout", lambda: temporal.review_export(sample, stale)),
        ("stale-feedback-denied", "recent_group_not_heldout", lambda: temporal.apply_feedback(feedback(first), stale)),
        ("stale-release-denied-before-delegation", "recent_group_not_heldout", lambda: reject_delegate("release")),
        ("stale-release-check-denied-before-delegation", "recent_group_not_heldout", lambda: reject_delegate("check_release")),
        ("counterfactual-unassigned-all-test", None, lambda: summary(temporal.split(counterfactual, POLICY))),
        ("prior-test-protected", None, lambda: summary(temporal.split(test_prior, POLICY))),
        ("prior-development-protected", None, lambda: summary(temporal.split(development_prior, POLICY))),
        ("pre-cutoff-train-preserved", None, lambda: summary(temporal.split(initial, {**POLICY, "test_after": "2027-01-01T00:00:00Z"}))),
        ("known-use-not-laundered", "recent_group_known_exposure", lambda: temporal.split(used, POLICY)),
        ("equivalent-positive-offset-denied", "recent_group_prior_nonholdout", lambda: temporal.split(initial, {**POLICY, "test_after": "2026-01-01T01:00:00+01:00"})),
        ("equivalent-negative-offset-denied", "recent_group_prior_nonholdout", lambda: temporal.split(initial, {**POLICY, "test_after": "2025-12-31T23:00:00-01:00"})),
        ("invalid-offset-minute60", "timestamp_offset_range", lambda: temporal.split(initial, {**POLICY, "test_after": "2026-01-01T00:00:00+00:60"})),
        ("invalid-offset-minute99", "timestamp_offset_range", lambda: temporal.split(initial, {**POLICY, "test_after": "2026-01-01T00:00:00-01:99"})),
        ("invalid-offset-hour24", "timestamp_offset_range", lambda: temporal.split(initial, {**POLICY, "test_after": "2026-01-01T00:00:00+24:00"})),
        ("invalid-fractional-cutoff", "timestamp_precision_loss", lambda: temporal.split(initial, {**POLICY, "test_after": "2026-01-01T00:00:00.0000001Z"})),
        ("invalid-fractional-record", "timestamp_precision_loss", lambda: temporal.split(bad_record, POLICY)),
        ("zero-only-extra-precision-accepted", None, lambda: {"same_instant": temporal.instant(POLICY["test_after"]) == temporal.instant("2026-01-01T00:00:00.000000000Z")}),
        ("no-cutoff-split-audit-review-feedback-compatible", None, compatible),
        ("heldout-feedback-still-denied", "holdout_feedback_forbidden", lambda: temporal.apply_feedback(feedback(first), heldout)),
    ]
    protected = [initial, stale, counterfactual, heldout, test_prior, development_prior, used, bad_record]
    def protect(call):
        def invoke():
            before = [digest(s) for s in protected]
            try:
                return call()
            finally:
                if [digest(s) for s in protected] != before:
                    raise AssertionError("diagnostic_input_mutated")
        return invoke
    return [(name, denial, protect(call)) for name, denial, call in scheduled]


def execute():
    check_bindings()
    scheduled = cases()
    expected = read(HERE / "protocol.json")["diagnostic_case_ids"]
    if len(expected) != len(set(expected)) or [c[0] for c in scheduled] != expected:
        raise ValueError("diagnostic_matrix_changed")
    rows = []
    for name, expected_denial, call in scheduled:
        try:
            output = call()
            split_expectations = {"counterfactual-unassigned-all-test": "test", "prior-test-protected": "test",
                                  "prior-development-protected": "development", "pre-cutoff-train-preserved": "train",
                                  "no-cutoff-split-audit-review-feedback-compatible": "train"}
            if name in split_expectations and (output["records"] != 50 or output["splits"][split_expectations[name]] != 50):
                raise AssertionError("unexpected_diagnostic_split_counts")
            if name == "zero-only-extra-precision-accepted" and output["same_instant"] is not True:
                raise AssertionError("zero_precision_equivalence_failed")
            rows.append({"case_id": name, "expected_denial": expected_denial, "outcome": "accepted",
                         "status": "PASS" if expected_denial is None else "FAIL_UNEXPECTED_ACCEPTANCE", "output": output})
        except Exception as exc:
            matches = expected_denial is not None and isinstance(exc, ValueError) and expected_denial in str(exc)
            rows.append({"case_id": name, "expected_denial": expected_denial, "outcome": "denied" if matches else "unexpected_error",
                         "status": "PASS" if matches else "FAIL_UNEXPECTED_ERROR", "error_type": type(exc).__name__,
                         "reason": str(exc), **({"rejected_evidence": exc.report} if isinstance(exc, temporal.TemporalBoundaryError) else {})})
    return {"version": temporal.VERSION, "scheduled_cases": len(expected), "completed_cases": len(rows),
            "failed_cases": sum(r["status"] != "PASS" for r in rows), "expected_denials": sum(r["outcome"] == "denied" for r in rows),
            "evidence_class": "synthetic correctness diagnostics", "new_downstream_experiments": 0, "rows": rows}


def record():
    if (HERE / "results.json").exists() or (HERE / "receipt.json").exists():
        raise ValueError("immutable_results_exist")
    result = execute()
    write(HERE / "results.json", result)
    write(HERE / "receipt.json", {"version": temporal.VERSION, "recorded_at": datetime.now(timezone.utc).isoformat(),
          "python": platform.python_version(), "freeze_sha256": file_hash(HERE / "freeze.json"),
          "results_sha256": file_hash(HERE / "results.json"), "scheduled_cases": result["scheduled_cases"],
          "failed_cases": result["failed_cases"], "expected_denials": result["expected_denials"],
          "proof": "Source-bound synthetic correctness diagnostics; original50-record bypass retained, not a new untouched holdout or downstream effect."})
    return {k: v for k, v in result.items() if k != "rows"}


def replay():
    receipt = read(HERE / "receipt.json")
    if receipt["version"] != temporal.VERSION or receipt["freeze_sha256"] != file_hash(HERE / "freeze.json") or receipt["results_sha256"] != file_hash(HERE / "results.json"):
        raise ValueError("receipt_evidence_mismatch")
    actual = execute()
    if actual != read(HERE / "results.json"):
        raise ValueError("diagnostic_replay_mismatch")
    return {"status": "PASS", **{k: v for k, v in actual.items() if k != "rows"}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("freeze", "run", "replay", "check-bindings"))
    args = parser.parse_args()
    print({"freeze": freeze, "run": record, "replay": replay, "check-bindings": check_bindings}[args.command]())
