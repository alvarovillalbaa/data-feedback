"""Whole-group temporal admission guards around immutable AI-03 owner functions."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

from data_feedback import pipeline as owner
from data_feedback import releases
from data_feedback.io import digest

VERSION = "ai03-temporal-split/1.0.0"
BASELINE_SHA256 = "d9ad9a43a91dc74200559aa14e7295dd5b7d2849dc3016772ef7abed2b0f0166"
HOLDOUTS = {"test", "development"}
NAMESPACES = {"prompts", "retrieval", "judge-demonstrations", "feedback"}
TIME = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?(Z|([+-])(\d{2}):(\d{2}))\Z", re.ASCII)


def check_baseline():
    root = Path(__file__).resolve().parents[3]
    data = (Path(__file__).resolve().parents[1] / "baseline.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != BASELINE_SHA256:
        raise ValueError("temporal_baseline_manifest_changed")
    for name, binding in json.loads(data)["modules"].items():
        expected = (root / binding["path"]).resolve(strict=True)
        actual = Path(sys.modules[name].__file__).resolve(strict=True)
        if actual != expected or hashlib.sha256(actual.read_bytes()).hexdigest() != binding["sha256"]:
            raise ValueError("temporal_baseline_source_changed: " + name)


class TemporalBoundaryError(ValueError):
    """JSON-ready rejected evidence; callers may persist report without raw text."""
    def __init__(self, report):
        self.report = report
        super().__init__("temporal_boundary_denied: " + ",".join(sorted({i["reason"] for i in report["issues"]})))


def instant(value):
    match = TIME.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError("unsupported_aware_timestamp")
    fraction = match[2] or ""
    if any(c != "0" for c in fraction[6:]):
        raise ValueError("timestamp_precision_loss")
    if match[3] != "Z" and (int(match[5]) > 23 or int(match[6]) > 59):
        raise ValueError("timestamp_offset_range")
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def _exposures(state, additional):
    exposures = {name: set() for name in NAMESPACES}
    for entry in [*(state.get("temporal_exposures", [])), {"namespaces": additional or {}}]:
        for namespace, ids in entry["namespaces"].items():
            owner.require(namespace in NAMESPACES, "unknown_namespace")
            owner.require(isinstance(ids, list) and all(isinstance(i, str) and i in state["records"] for i in ids),
                          "unknown_exposure_record")
            exposures[namespace].update(ids)
    return {name: sorted(ids) for name, ids in sorted(exposures.items()) if ids}


def eligibility(state, *, policy=None, exposures=None, assignment=False):
    """Complete evidence report; never mutates input or silently selects a subset."""
    check_baseline()
    policy = state.get("grouping_policy", {}) if policy is None else policy
    cutoff = policy.get("test_after")
    report = {"version": VERSION, "input_state_sha256": digest(state), "policy": deepcopy(policy),
              "cutoff_active": bool(cutoff), "issues": [], "groups": []}
    if not cutoff:
        report["status"] = "NOT_APPLICABLE_NO_CUTOFF"
        return report
    cutoff_time = instant(cutoff)
    group_map, pairs = owner.groups(state["records"], policy.get("near_threshold", .8))
    known = _exposures(state, exposures)
    for gid in sorted(set(group_map.values())):
        members = sorted(rid for rid in group_map if group_map[rid] == gid)
        recent = [rid for rid in members if instant(state["records"][rid]["event_time"]) >= cutoff_time]
        previous = {state["records"][rid]["split"] for rid in members if "split" in state["records"][rid]}
        exposed = {name: sorted(set(members).intersection(ids)) for name, ids in known.items()
                   if set(members).intersection(ids)}
        item = {"group_id": gid, "record_ids": members, "recent_record_ids": recent,
                "prior_splits": sorted(previous), "known_exposures": exposed}
        report["groups"].append(item)
        if not recent:
            continue
        if exposed:
            report["issues"].append({"reason": "recent_group_known_exposure", **item})
        if previous - HOLDOUTS:
            report["issues"].append({"reason": "recent_group_prior_nonholdout", **item})
        if not assignment and (not previous or any(state["records"][rid].get("split") not in HOLDOUTS for rid in members)):
            report["issues"].append({"reason": "recent_group_not_heldout", **item})
    report["group_membership_sha256"] = digest({"groups": group_map, "identity_edges": pairs})
    report["known_exposures"] = known
    report["status"] = "DENIED" if report["issues"] else "ELIGIBLE"
    return report


def _guard(state, **kwargs):
    report = eligibility(state, **kwargs)
    if report["issues"]:
        raise TemporalBoundaryError(report)
    return report


def split(state, grouping_policy, *, exposures=None):
    check_baseline()
    if not grouping_policy.get("test_after"):
        return owner.split(state, grouping_policy)
    _guard(state, policy=grouping_policy, exposures=exposures, assignment=True)
    result = owner.split(state, grouping_policy)
    _guard(result, exposures=exposures)
    return result


def audit(state, exposures=None):
    check_baseline()
    if state.get("grouping_policy", {}).get("test_after"):
        _guard(state, exposures=exposures)
    return owner.audit(state, exposures)


def record_exposure(state, exposures):
    """Explicit known-use ledger, not observation of arbitrary external activity."""
    audit(state, exposures)
    known = _exposures(state, exposures)
    result = deepcopy(state)
    result.setdefault("temporal_exposures", []).append({"version": VERSION, "namespaces": known,
                                                       "input_state_sha256": digest(state)})
    return result


def review_export(selection_policy, state):
    check_baseline()
    if state.get("grouping_policy", {}).get("test_after"):
        # This successor's packets are for feedback. Heldout evaluation annotation
        # needs a separate declared evaluation workflow, not a feedback export.
        audit(state, {"feedback": list(state["selected"])})
    return owner.review_export(selection_policy, state)


def apply_feedback(feedback_version, state):
    check_baseline()
    if not state.get("grouping_policy", {}).get("test_after"):
        return owner.apply_feedback(feedback_version, state)
    audit(state)
    result = owner.apply_feedback(feedback_version, state)
    audit(result)
    return result


def release(dataset_version, state, *, directory, source_root, created_at):
    check_baseline()
    if state.get("grouping_policy", {}).get("test_after"):
        audit(state)
    return releases.release(dataset_version, state, directory=directory, source_root=source_root, created_at=created_at)


def check_release(dataset_version, state, *, directory):
    check_baseline()
    if state.get("grouping_policy", {}).get("test_after"):
        audit(state)
    return releases.check_release(dataset_version, state, directory=directory)
