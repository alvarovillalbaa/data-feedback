"""Immutable JSON states with explicit admission, lineage and feedback gates."""

from copy import deepcopy
from datetime import datetime
import hashlib
import math
import random
import re

from .io import digest, read, source_path

SPLITS = ("train", "development", "test", "feedback")
LABEL_TYPES = ("human", "model-generated", "rule-generated", "adjudicated")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value),
            "invalid_identifier")
    return value


def timestamp(value):
    require(isinstance(value, str), "invalid_timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.tzinfo is not None, "timestamp_requires_timezone")
    return parsed


def number(value, lo, hi):
    return type(value) in (int, float) and math.isfinite(value) and lo <= value <= hi


def sensitive(text):
    """Signals only; misses deliberately tested obfuscations and arbitrary identifiers."""
    signals = []
    if re.search(r"\b[^\s@]+@[^\s@]+\.[^\s@]+\b", text):
        signals.append("email")
    if re.search(r"\b\d{3}-\d{2}-\d{4}\b", text):
        signals.append("identifier-pattern")
    return signals


def event(state, stage, config, before, rejected):
    state["history"].append({"stage": stage, "code_revision": state["revision"],
        "config": deepcopy(config), "input_count": before,
        "retained_count": len(state["selected"]), "rejected": rejected,
        "output_sha256": digest([state["records"][i] for i in state["selected"]])})


def ingest(source_manifest, *, root, revision):
    identifier(revision)
    state = {"version": "0.1.0", "revision": revision, "sources": {}, "records": {},
             "quarantine": [], "selected": [], "history": [], "exports": {},
             "withdrawn": [], "invalidated": [], "superseded": {}, "feedback_ids": []}
    seen = set()
    for source in source_manifest["sources"]:
        sid = identifier(source["source_id"])
        require(sid not in state["sources"], "duplicate_source_id")
        path = source_path(root, source["path"])
        require(hashlib.sha256(path.read_bytes()).hexdigest() == source["sha256"], "source_digest_mismatch")
        state["sources"][sid] = deepcopy(source)
        reasons = []
        for key in ("source_version", "source_url", "acquisition_method", "license_ref", "retention_policy"):
            if not source.get(key):
                reasons.append("missing_" + key)
        try:
            timestamp(source.get("acquired_at"))
        except (ValueError, TypeError):
            reasons.append("missing_acquisition_time")
        rights = source.get("rights", {})
        if rights.get("status") not in ("permission_confirmed", "public_domain_confirmed"):
            reasons.append("unresolved_rights")
        if not rights.get("basis") or not rights.get("allowed_uses"):
            reasons.append("missing_permission_basis_or_uses")
        if rights.get("redistribution") != "allowed":
            reasons.append("redistribution_unapproved")
        if source.get("sensitivity") not in ("synthetic_only", "public_nonpersonal"):
            reasons.append("unresolved_sensitivity")
        for raw in read(path)["records"]:
            rid = identifier(raw["record_id"])
            require(rid not in seen, "duplicate_record_id")
            seen.add(rid)
            issues = list(reasons)
            for field in ("source_family_id", "entity_id", "session_id", "modality", "event_time"):
                if not raw.get(field):
                    issues.append("missing_" + field)
            content = raw.get("content")
            if not isinstance(content, (str, dict, list)):
                issues.append("invalid_content")
            signals = sensitive(str(content))
            if signals or raw.get("sensitivity_tags") or raw.get("sensitivity_review") != "approved":
                issues.append("sensitive_review_required")
            if not number(raw.get("quality"), 0, 1) or not number(raw.get("uncertainty"), 0, 1):
                issues.append("invalid_quality_or_uncertainty")
            try:
                timestamp(raw.get("event_time"))
            except (ValueError, TypeError):
                issues.append("invalid_event_time")
            if issues:
                state["quarantine"].append({"record_id": rid, "source_artifact_ref": sid,
                    "content_hash": digest(content), "reasons": sorted(set(issues)), "signals": signals})
                continue
            record = deepcopy(raw)
            record.update(source_artifact_ref=sid, content_hash=digest(content),
                          license_ref=source["license_ref"], allowed_uses=rights["allowed_uses"],
                          parent_record_ids=raw.get("parent_record_ids", []), labels=[],
                          transformations=[{"operation": "admission", "revision": revision,
                                            "raw_sha256": source["sha256"]}])
            state["records"][rid] = record
    for record in state["records"].values():
        for parent in record["parent_record_ids"]:
            require(parent in state["records"] and parent != record["record_id"], "unresolved_parent")
    state["selected"] = sorted(state["records"])
    # DFS rejects cycles even when every individual parent resolves.
    visiting, visited = set(), set()
    def visit(rid):
        require(rid not in visiting, "lineage_cycle")
        if rid in visited:
            return
        visiting.add(rid)
        for parent in state["records"][rid]["parent_record_ids"]:
            visit(parent)
        visiting.remove(rid)
        visited.add(rid)
    for rid in state["records"]:
        visit(rid)
    event(state, "admission-parsing-validation-sensitivity", {}, len(seen), state["quarantine"])
    return state


def tokens(record):
    return set(re.findall(r"\w+", str(record["content"]).casefold()))


def groups(records, threshold=0.8):
    require(number(threshold, 0, 1) and threshold > 0, "invalid_near_threshold")
    parent = {rid: rid for rid in records}
    def find(rid):
        while parent[rid] != rid:
            parent[rid] = parent[parent[rid]]
            rid = parent[rid]
        return rid
    def union(a, b):
        a, b = find(a), find(b)
        parent[max(a, b)] = min(a, b)
    ids = sorted(records)
    pairs = []
    for index, a in enumerate(ids):
        left = records[a]
        for b in ids[index + 1:]:
            right = records[b]
            reasons = [key for key in ("source_family_id", "entity_id", "session_id")
                       if left.get(key) and left[key] == right.get(key)]
            if b in left["parent_record_ids"] or a in right["parent_record_ids"]:
                reasons.append("parent")
            if left["content_hash"] == right["content_hash"]:
                reasons.append("exact")
            else:
                ltok, rtok = tokens(left), tokens(right)
                if ltok and rtok and len(ltok & rtok) / len(ltok | rtok) >= threshold:
                    reasons.append("estimated_near")
            if reasons:
                union(a, b)
                pairs.append({"left": a, "right": b, "reasons": reasons})
    return {rid: "group-" + find(rid) for rid in ids}, pairs


def split(state, grouping_policy):
    state = deepcopy(state)
    seed = grouping_policy.get("seed", 17)
    require(type(seed) is int, "invalid_seed")
    group_map, pairs = groups(state["records"], grouping_policy.get("near_threshold", 0.8))
    assignments = {}
    cutoff = grouping_policy.get("test_after")
    for gid in sorted(set(group_map.values())):
        members = [r for rid, r in state["records"].items() if group_map[rid] == gid]
        previous = {r["split"] for r in members if "split" in r}
        require(len(previous) <= 1, "existing_split_conflict")
        if previous:
            assignments[gid] = previous.pop()
        elif cutoff and any(timestamp(r["event_time"]) >= timestamp(cutoff) for r in members):
            assignments[gid] = "test"
        else:
            bucket = int(digest([gid, seed])[:8], 16) % 10
            assignments[gid] = "train" if bucket < 6 else "development" if bucket < 8 else "test"
    for rid, record in state["records"].items():
        record.update(split_group_id=group_map[rid], split=assignments[group_map[rid]])
    state["grouping_policy"] = deepcopy(grouping_policy)
    state["duplicate_report"] = pairs
    event(state, "duplicate-family-grouped-split", grouping_policy, len(state["selected"]), [])
    return state


def curate(policy, input_version):
    state = deepcopy(input_version)
    require("grouping_policy" in state, "group_before_curation")
    mode = policy.get("dedup", "none")
    require(mode in ("none", "exact", "family"), "invalid_dedup_policy")
    floor = policy.get("quality_min", 0)
    require(number(floor, 0, 1), "invalid_quality_floor")
    seed = policy.get("seed", 17)
    rng = random.Random(seed)
    retained, rejected, seen = [], [], set()
    before = len(state["selected"])
    for rid in state["selected"]:
        r = state["records"][rid]
        key = r["content_hash"] if mode == "exact" else r["split_group_id"] if mode == "family" else rid
        reason = "quality" if r["quality"] < floor else "duplicate" if key in seen else None
        if reason:
            rejected.append({"record_id": rid, "reason": reason})
        else:
            retained.append(rid)
            seen.add(key)
    budget = policy.get("record_budget", len(retained))
    require(type(budget) is int and budget >= 0, "invalid_record_budget")
    if policy.get("diversity"):
        strata = {}
        for rid in retained:
            strata.setdefault(state["records"][rid].get("stratum", "unspecified"), []).append(rid)
        for values in strata.values():
            rng.shuffle(values)
        ordered = []
        while any(strata.values()):
            for key in sorted(strata):
                if strata[key]:
                    ordered.append(strata[key].pop())
        chosen = set(ordered[:budget])
    else:
        chosen = set(rng.sample(retained, min(budget, len(retained))))
    rejected += [{"record_id": rid, "reason": "budget"} for rid in retained if rid not in chosen]
    state["selected"] = sorted(chosen)
    state["curation_policy"] = deepcopy(policy)
    event(state, "quality-dedup-selection", policy, before, rejected)
    return state


def audit(state, exposures=None):
    group_map, _ = groups(state["records"], state.get("grouping_policy", {}).get("near_threshold", 0.8))
    partitions = {}
    for rid, record in state["records"].items():
        require(record.get("split") in SPLITS, "unassigned_split")
        require(record.get("split_group_id") == group_map[rid], "stale_split_group")
        partitions.setdefault(group_map[rid], set()).add(record["split"])
    require(all(len(p) == 1 for p in partitions.values()), "cross_split_family_leakage")
    for namespace, ids in (exposures or {}).items():
        require(namespace in ("prompts", "retrieval", "judge-demonstrations", "feedback"), "unknown_namespace")
        require(all(i in state["records"] for i in ids), "unknown_exposure_record")
        require(all(state["records"][i]["split"] not in ("test", "development") for i in ids),
                "holdout_exposure_" + namespace)
    active = set(state["selected"])
    require(not active.intersection(state["withdrawn"]), "withdrawn_selected")
    require(not active.intersection(state["superseded"]), "superseded_selected")
    require(not active.intersection(state["invalidated"]), "invalidated_selected")
    return {"accepted_records": len(state["records"]), "selected_records": len(active),
            "quarantined_records": len(state["quarantine"]), "groups": len(partitions),
            "known_family_leaks": 0, "semantic_contamination_unknown": True}


def review_export(selection_policy, state):
    require("grouping_policy" in state, "group_before_review")
    probability = selection_policy["probability"]
    require(number(probability, 0, 1) and probability > 0, "invalid_review_probability")
    mode = selection_policy.get("mode", "random")
    require(mode in ("random", "uncertainty", "diversity", "mixed"), "unknown_review_policy")
    rng = random.Random(selection_policy["seed"])
    counts = {}
    for rid in state["selected"]:
        stratum = state["records"][rid].get("stratum", "unspecified")
        counts[stratum] = counts.get(stratum, 0) + 1
    selected, frame = [], []
    for rid in state["selected"]:
        r = state["records"][rid]
        uncertainty = 0.25 + 0.75 * r["uncertainty"]
        diversity = min(counts.values()) / counts[r.get("stratum", "unspecified")]
        weight = 1 if mode == "random" else uncertainty if mode == "uncertainty" else diversity if mode == "diversity" else (uncertainty + diversity) / 2
        p = probability * weight
        take = rng.random() < p
        entry = {"record_id": rid, "inclusion_probability": p, "selected": take, "reason": mode}
        frame.append(entry)
        if take:
            selected.append({**entry, "content": r["content"], "split": r["split"],
                "annotation": None, "reviewer_type": None, "reason_code": None})
    return {"policy": deepcopy(selection_policy), "sampling": "independent Bernoulli, known first-order probabilities",
            "frame": frame, "packet": selected, "rubric_version": "ai03-review-v1"}


def apply_feedback(feedback_version, state):
    state = deepcopy(state)
    require("grouping_policy" in state, "group_before_feedback")
    for item in feedback_version["records"]:
        fid, target = identifier(item["feedback_id"]), item["target_record_id"]
        require(fid not in state["feedback_ids"], "duplicate_feedback_id")
        require(target in state["records"] and target in state["selected"], "inactive_feedback_target")
        r = state["records"][target]
        require(r["split"] in ("train", "feedback"), "holdout_feedback_forbidden")
        require(item["reviewer_type"] in LABEL_TYPES, "unknown_reviewer_type")
        for key in ("rubric_version", "reviewer_id", "reason_code", "label"):
            require(isinstance(item.get(key), str) and item[key], "missing_feedback_" + key)
        timestamp(item["timestamp"])
        require(item.get("adjudication_status") == "resolved", "unresolved_feedback_disagreement")
        require(number(item.get("confidence"), 0, 1), "invalid_feedback_confidence")
        require(number(item.get("effort_seconds"), 0, float("inf")), "invalid_feedback_effort")
        require(item.get("effort_basis") in ("measured", "simulated"), "unknown_effort_basis")
        label = deepcopy(item)
        r["labels"].append(label)
        if "replacement_content" in item:
            content = item["replacement_content"]
            require(isinstance(content, (str, dict, list)) and not sensitive(str(content)), "sensitive_feedback_content")
            new_id = identifier(item["replacement_record_id"])
            require(new_id not in state["records"], "duplicate_replacement_id")
            affected = {target}
            while True:
                expanded = affected | {rid for rid, record in state["records"].items()
                                       if affected.intersection(record["parent_record_ids"])}
                if expanded == affected:
                    break
                affected = expanded
            # Existing descendants were computed from the old content. They must
            # be rebuilt explicitly; the new correction itself inherits lineage.
            state["invalidated"] = sorted(set(state["invalidated"]) | (affected - {target}))
            for export in state["exports"].values():
                if affected.intersection(export["record_dependencies"]):
                    export["status"] = "revoked"
            child = deepcopy(r)
            child.update(record_id=new_id, content=content, content_hash=digest(content), parent_record_ids=[target])
            child["transformations"].append({"operation": "correction", "feedback_id": fid,
                                             "revision": state["revision"], "input_hash": r["content_hash"]})
            state["records"][new_id] = child
            state["superseded"][target] = new_id
            state["selected"] = [rid for rid in state["selected"] if rid not in affected]
            state["selected"].append(new_id)
        state["feedback_ids"].append(fid)
    state = split(state, state["grouping_policy"])
    event(state, "feedback", {"feedback_sha256": digest(feedback_version)}, len(state["selected"]), [])
    return state


def withdraw(record_ids, state):
    state = deepcopy(state)
    require(all(rid in state["records"] for rid in record_ids), "unknown_withdrawal_record")
    affected = set(record_ids)
    while True:
        expanded = affected | {rid for rid, r in state["records"].items()
                              if affected.intersection(r["parent_record_ids"])}
        if expanded == affected:
            break
        affected = expanded
    exports = [key for key, export in state["exports"].items()
               if affected.intersection(export["record_dependencies"])]
    before = len(state["selected"])
    state["selected"] = [rid for rid in state["selected"] if rid not in affected]
    state["withdrawn"] = sorted(set(state["withdrawn"]) | affected)
    for key in exports:
        state["exports"][key]["status"] = "revoked"
    impact = {"records": sorted(affected), "exports": sorted(exports)}
    event(state, "withdrawal", impact, before, [{"record_id": rid, "reason": "withdrawal"} for rid in sorted(affected)])
    return state, impact
