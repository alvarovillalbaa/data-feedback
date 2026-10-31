"""Frozen synthetic retrieval/feedback comparison; replay never makes new samples."""

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import random
import re
import statistics
import subprocess
import tempfile
import time

from data_feedback import ingest, split, curate, audit, review_export, apply_feedback, release
from data_feedback.io import digest, encoded, read, write

ROOT = Path(__file__).resolve().parents[1]
STAMP = "2026-10-31T12:00:00Z"
POLICIES = {
    "raw": {"dedup": "none"}, "exact": {"dedup": "exact"},
    "family": {"dedup": "family"}, "quality": {"dedup": "none", "quality_min": 0.6},
    "family-quality": {"dedup": "family", "quality_min": 0.6},
    "diversity": {"dedup": "none", "diversity": True, "record_budget": 12},
}


def fixture(world):
    rng = random.Random(world)
    records, queries, truths = [], [], {}
    for index in range(10):
        key = "r" + str(index)
        coefficient = rng.randint(2, 19)
        rare = index >= 8
        truths[key] = coefficient
        variants = [(coefficient, 0.4 if rare else 0.9, 0.1)]
        # Some families have an erroneous primary source; correctness is not quality.
        if rng.random() < 0.2:
            variants[0] = (coefficient + 1, 0.4 if rare else 0.9, 0.7)
        variants += [(coefficient + 1, 0.2, 0.9)] * rng.randint(2, 5)
        for variant, (value, quality, uncertainty) in enumerate(variants):
            # Copies share exact bytes; a final paraphrase changes text but not family.
            text = f"rule {key} coefficient {value} source world{world} document{index}"
            if variant == len(variants) - 1:
                text += " revision"
            records.append({"record_id": f"w{world}-r{index}-v{variant}", "content": text,
                "source_family_id": f"w{world}-source{index}", "entity_id": f"w{world}-entity{index}",
                "session_id": f"w{world}-session{index}", "parent_record_ids": [], "modality": "text",
                "event_time": "2026-01-01T00:00:00Z", "split": "train", "quality": quality,
                "uncertainty": uncertainty, "sensitivity_review": "approved", "sensitivity_tags": [],
                "stratum": "rare" if rare else "common"})
        for x in (7, 11):
            queries.append({"query_id": f"w{world}-heldout{index}-x{x}", "source_family_id": f"w{world}-heldout-source{index}",
                            "entity_id": f"w{world}-heldout-entity{index}", "key": key, "x": x,
                            "expected": sum(coefficient for _ in range(x)), "rare": rare})
    raw = {"records": records}
    source = {"source_id": f"world{world}-v1", "path": "raw.json", "sha256": hashlib.sha256(encoded(raw)).hexdigest(),
        "source_version": "v1", "source_url": f"urn:ai03:synthetic:world{world}", "acquired_at": STAMP,
        "acquisition_method": "seeded invented arithmetic source documents", "license_ref": "urn:ai03:synthetic-permission-v1",
        "retention_policy": "retain synthetic evidence; withdraw logical exports through registry",
        "sensitivity": "synthetic_only", "rights": {"status": "permission_confirmed",
            "basis": "Permission for research and redistribution of fixtures authored for this repository",
            "allowed_uses": ["research", "redistribution"], "redistribution": "allowed"}}
    return raw, {"sources": [source]}, queries, truths


def predict(state, query):
    candidates = []
    for rid in state["selected"]:
        match = re.search(r"rule (r\d+) coefficient (\d+)", state["records"][rid]["content"])
        if match and match[1] == query["key"]:
            candidates.append(int(match[2]))
    if not candidates:
        return None
    counts = Counter(candidates)
    coefficient = min(counts, key=lambda value: (-counts[value], value))
    return coefficient * query["x"]


def evaluate(state, queries):
    return [{"query_id": q["query_id"], "family": q["source_family_id"], "rare": q["rare"],
             "expected": q["expected"], "prediction": predict(state, q),
             "correct": predict(state, q) == q["expected"], "answered": predict(state, q) is not None}
            for q in queries]


def apply_simulated_reviews(state, packet, truths, structured):
    items, outcomes = [], []
    for row in packet["packet"]:
        rid = row["record_id"]
        r = state["records"][rid]
        match = re.search(r"rule (r\d+) coefficient (\d+)", r["content"])
        expected = truths[match[1]]
        wrong = int(match[2]) != expected
        outcomes.append({"record_id": rid, "wrong": wrong, "inclusion_probability": row["inclusion_probability"]})
        item = {"feedback_id": "feedback-" + rid, "target_record_id": rid, "rubric_version": "ai03-review-v1",
            "label": "incorrect" if wrong else "correct", "confidence": 1, "reviewer_type": "rule-generated",
            "reviewer_id": "synthetic-oracle-v1", "reason_code": "coefficient-mismatch" if wrong else "exact-reference",
            "timestamp": STAMP, "adjudication_status": "resolved", "effort_seconds": 30, "effort_basis": "simulated"}
        if wrong and structured:
            item.update(replacement_record_id=rid + "-fixed", replacement_content=re.sub(
                r"coefficient \d+", "coefficient " + str(expected), r["content"]))
        items.append(item)
    return apply_feedback({"version": "simulated-v1", "records": items}, state), outcomes


def summarize(rows, bootstrap=2000):
    by_arm = {}
    for row in rows:
        by_arm.setdefault(row["arm"], []).append(row)
    result = {}
    for arm, values in by_arm.items():
        result[arm] = {"worlds": len(values), "accuracy": statistics.mean(v["accuracy"] for v in values),
            "coverage": statistics.mean(v["coverage"] for v in values),
            "rare_accuracy": statistics.mean(v["rare_accuracy"] for v in values),
            "records": statistics.mean(v["records"] for v in values),
            "simulated_effort_seconds": statistics.mean(v["simulated_effort_seconds"] for v in values),
            "useful_corrections_per_simulated_hour": statistics.mean(v["corrections_per_hour"] for v in values)}
    for candidate, control in (("family-quality", "random-size-family-quality"),
                               ("review-mixed-structured", "review-random-structured"),
                               ("review-mixed-structured", "review-mixed-preference"),
                               ("effort-quality", "effort-random")):
        a = {r["world"]: r for r in by_arm[candidate]}
        b = {r["world"]: r for r in by_arm[control]}
        differences = [a[w]["accuracy"] - b[w]["accuracy"] for w in sorted(a)]
        rng = random.Random(772)
        draws = sorted(statistics.mean(rng.choices(differences, k=len(differences))) for _ in range(bootstrap))
        result[candidate].setdefault("comparisons", {})[control] = {"control": control, "paired_accuracy_difference": statistics.mean(differences),
            "world_cluster_interval_95": [draws[int(bootstrap * 0.025)], draws[int(bootstrap * 0.975) - 1]],
            "bootstrap_draws": bootstrap}
    return result


def run_world(world, directory, revision):
    raw, manifest, queries, truths = fixture(world)
    directory.mkdir()
    write(directory / "raw.json", raw)
    write(directory / "manifest.json", manifest)
    write(directory / "queries.json", queries)
    initial = split(ingest(manifest, root=directory, revision=revision), {"seed": 17, "near_threshold": 0.9})
    audit(initial, {"retrieval": initial["selected"]})
    arms = {}
    costs = {}
    review_evidence = {}
    for name, policy in POLICIES.items():
        arms[name] = curate({**policy, "seed": world}, initial)
        costs[name] = {"simulated_effort_seconds": 0, "corrections_per_hour": 0}
        if name != "raw":
            control = "random-size-" + name
            arms[control] = curate({"record_budget": len(arms[name]["selected"]), "seed": world}, initial)
            costs[control] = costs[name]
    # Equal total effort is a declared simulation: a source inspection costs 5s,
    # one retrieval-store record costs 20s. 1,200 seconds per world in both arms.
    for name in ("random", "quality"):
        preparation = len(initial["records"]) * 5 if name == "quality" else 0
        budget = max(0, (1200 - preparation) // 20)
        arms["effort-" + name] = curate({"quality_min": 0.6 if name == "quality" else 0,
                                       "record_budget": budget, "seed": world}, initial)
        costs["effort-" + name] = {"simulated_effort_seconds": preparation + 20 * len(arms["effort-" + name]["selected"]),
                                  "corrections_per_hour": 0}
    # A fixed random audit is independent of policy selection and sees every raw
    # admitted row with p=.25. It is retained even for rows policies reject.
    random_audit = review_export({"mode": "random", "probability": 0.25, "seed": world + 9000}, initial)
    _, audit_labels = apply_simulated_reviews(initial, random_audit, truths, False)
    review_evidence["fixed_random_audit"] = {"packet": random_audit, "labels": audit_labels,
        "ht_error_fraction": sum(r["wrong"] / r["inclusion_probability"] for r in audit_labels) / len(initial["records"])}
    for mode in ("random", "uncertainty", "diversity", "mixed"):
        packet = review_export({"mode": mode, "probability": 0.45, "seed": world + 4000}, initial)
        for structured in (False, True):
            name = "review-" + mode + ("-structured" if structured else "-preference")
            arms[name], labels = apply_simulated_reviews(initial, packet, truths, structured)
            seconds = 30 * len(labels)
            costs[name] = {"simulated_effort_seconds": seconds,
                "corrections_per_hour": sum(r["wrong"] for r in labels) * 3600 / seconds if seconds and structured else 0}
            residual = []
            for label in audit_labels:
                original = label["record_id"]
                current = arms[name]["superseded"].get(original, original)
                text = arms[name]["records"][current]["content"]
                match = re.search(r"rule (r\d+) coefficient (\d+)", text)
                residual.append({**label, "current_record_id": current, "wrong_after_feedback": int(match[2]) != truths[match[1]]})
            review_evidence[name] = {"selection": packet, "labels": labels, "effort_basis": "simulated",
                "reserved_effort_seconds": len(initial["records"]) * 30,
                "fixed_random_audit_residual": residual,
                "ht_residual_error_fraction": sum(r["wrong_after_feedback"] / r["inclusion_probability"] for r in residual) / len(initial["records"])}
    rows = []
    for name, state in arms.items():
        answers = evaluate(state, queries)
        rare = [q for q in answers if q["rare"]]
        rows.append({"world": world, "arm": name, "scheduled_queries": len(queries), "answers": answers,
            "accuracy": statistics.mean(q["correct"] for q in answers),
            "coverage": statistics.mean(q["answered"] for q in answers),
            "rare_accuracy": statistics.mean(q["correct"] for q in rare), "records": len(state["selected"]),
            "diagnostics": audit(state), **costs[name]})
    write(directory / "review-evidence.json", review_evidence)
    # One complete reusable dataset per world, all policy rejection logs retained.
    released_state, _ = release(f"world{world}-curated-v1", arms["family-quality"], directory=directory / "release",
        source_root=directory, created_at=STAMP)
    write(directory / "state.json", released_state)
    write(directory / "policy-history.json", {name: s["history"] for name, s in arms.items()})
    return rows


def source_hashes():
    paths = sorted([*ROOT.glob("src/**/*.py"), ROOT / "experiments/study.py", ROOT / "protocols/study.json",
                    ROOT / "rubrics/review.md"])
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def execute(stage):
    protocol = read(ROOT / "protocols/study.json")
    require_clean = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)
    if require_clean:
        raise ValueError("freeze_and_commit_before_study")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if stage == "main":
        freeze = read(ROOT / "protocols/freeze.json")
        if freeze["files"] != source_hashes():
            raise ValueError("frozen_source_changed")
    out = ROOT / "results" / stage
    out.mkdir(parents=True, exist_ok=False)
    rows = []
    start = time.perf_counter()
    for world in protocol[stage + "_worlds"]:
        rows.extend(run_world(world, out / ("world" + str(world)), revision))
    write(out / "ledger.json", rows)
    write(out / "analysis.json", summarize(rows))
    write(out / "provenance.json", {"revision": revision, "computational_inputs": source_hashes(),
        "elapsed_seconds": time.perf_counter() - start, "evidence_class": "synthetic_fixture",
        "purchased_cost": 0, "reviewer_effort": "simulated only", "failed_worlds": [],
        "worlds": len(protocol[stage + "_worlds"]), "query_rows": sum(r["scheduled_queries"] for r in rows)})
    print({"stage": stage, "arms_by_world": len(rows), "query_rows": sum(r["scheduled_queries"] for r in rows)})


def replay():
    for stage in ("pilot", "main"):
        out = ROOT / "results" / stage
        if not out.exists():
            continue
        previous = read(out / "ledger.json")
        by_world = {}
        for r in previous:
            by_world.setdefault(r["world"], []).append(r)
        revision = read(out / "provenance.json")["revision"]
        with tempfile.TemporaryDirectory(prefix="ai03-replay-") as temp:
            fresh = []
            for world in by_world:
                fresh.extend(run_world(world, Path(temp) / ("world" + str(world)), revision))
            if fresh != previous or summarize(fresh) != read(out / "analysis.json"):
                raise ValueError("replay_changed")
            for path in Path(temp).rglob("*.json"):
                if path.read_bytes() != (out / path.relative_to(temp)).read_bytes():
                    raise ValueError("replay_artifact_changed: " + str(path.relative_to(temp)))
        print({"stage": stage, "replay": "PASS", "query_rows": sum(r["scheduled_queries"] for r in fresh)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("pilot", "main", "replay", "freeze"))
    args = parser.parse_args()
    if args.command == "freeze":
        write(ROOT / "protocols/freeze.json", {"version": "ai03-study-v1", "files": source_hashes(),
            "pilot_revision": read(ROOT / "results/pilot/provenance.json")["revision"]})
    elif args.command == "replay":
        replay()
    else:
        execute(args.command)
