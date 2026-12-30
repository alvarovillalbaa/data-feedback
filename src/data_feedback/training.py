"""Prepare pinned, train-only JSONL views from an AI-03 source manifest."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
import unicodedata

from research_contracts import validate, verify_payloads

from .io import digest, encoded, read, source_path, write
from .pipeline import LABEL_TYPES, SPLITS, audit, curate, identifier, ingest, require, split
from .releases import dependencies, envelope


SCHEMA = "data-feedback.training/v1"
VIEWS = ("sft", "pairs", "verifiable")
USES = {"train": {"train", "verify"}, "development": {"evaluate"},
        "test": {"evaluate"}, "feedback": {"feedback"}}
SOURCE_FIELDS = {"source_id", "source_version", "source_url", "path", "sha256", "rights",
                 "retention_policy", "sensitivity", "acquired_at", "acquisition_method", "license_ref"}
ROW_FIELDS = {"record_id", "source_family_id", "entity_id", "session_id", "parent_record_ids",
              "modality", "event_time", "sensitivity_review", "sensitivity_tags", "quality",
              "uncertainty", "content", "split", "stratum"}


def _text(value):
    require(isinstance(value, str) and value.strip(), "missing_task_text")
    return value


def _normal(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _admit(manifest, root, seed, revision):
    require(manifest.get("schema") == "data-feedback.tasks/v1"
            and manifest.keys() == {"schema", "sources", "near_threshold", "exposures"},
            "unknown_task_manifest")
    require(isinstance(manifest["sources"], list) and manifest["sources"], "missing_sources")
    require(type(seed) is int and 0 <= seed < 2**32, "invalid_seed")
    for source in manifest["sources"]:
        require(isinstance(source, dict) and source.keys() == SOURCE_FIELDS, "invalid_source_fields")
        require(source.get("sensitivity") == "synthetic_only", "synthetic_sources_required")
        rights = source.get("rights")
        require(isinstance(rights, dict) and rights.keys() ==
                {"status", "basis", "allowed_uses", "redistribution"} and rights.get("status") in
                ("permission_confirmed", "public_domain_confirmed")
                and rights.get("redistribution") == "allowed", "unapproved_source")
        for field in ("source_version", "source_url", "acquisition_method", "license_ref", "retention_policy"):
            _text(source.get(field))
        _text(rights.get("basis"))
        uses = rights.get("allowed_uses")
        require(isinstance(uses, list) and uses and all(isinstance(use, str) and use.strip()
                for use in uses) and len(uses) == len(set(uses)), "invalid_allowed_uses")

    state = ingest(manifest, root=root, revision=revision)
    require(not state["quarantine"], "quarantined_input")
    # The general ingestion path adds its own source-level fields. Reject
    # input extensions such as conflicting row rights instead of losing them.
    for source in manifest["sources"]:
        raw = read(source_path(root, source["path"]))
        require(raw.keys() == {"records"} and isinstance(raw["records"], list)
                and raw["records"], "invalid_task_source")
        for item in raw["records"]:
            require(not item.keys() - ROW_FIELDS, "unsupported_task_metadata")
            parents = item.get("parent_record_ids", [])
            require(isinstance(parents, list) and len(set(parents)) == len(parents), "invalid_parents")
    # Group on model-visible inputs. Changing labels or review metadata
    # cannot turn a duplicate prompt into a fresh evaluation case.
    tasks = {}
    for rid, row in state["records"].items():
        for key in ("source_family_id", "entity_id", "session_id"):
            identifier(row[key])
        task = tasks[rid] = row["content"]
        require(isinstance(task, dict), "expected_task")
        row["content"] = _normal(_text(task.get("context")) + "\n\n" + _text(task.get("prompt")))
        row["content_hash"] = digest(row["content"])

    state = split(state, {"seed": seed, "near_threshold": manifest["near_threshold"]})
    exposures = manifest["exposures"]
    require(isinstance(exposures, dict) and all(isinstance(ids, list) for ids in exposures.values()),
            "invalid_exposures")
    diagnostics = audit(state, exposures)
    require(all(state["records"][rid]["split"] == "train" for ids in exposures.values() for rid in ids),
            "nontraining_exposure")
    for row in state["records"].values():
        require(USES[row["split"]] <= set(row["allowed_uses"]), "unapproved_split_use")
    state = curate({"dedup": "exact", "seed": seed}, state)
    training = [rid for rid in state["selected"] if state["records"][rid]["split"] == "train"]
    require(training, "no_training_records")
    return state, tasks, sorted(training, key=lambda rid: digest([seed, rid])), diagnostics


def _view(rid, task):
    method = task.get("view")
    require(method in VIEWS, "unknown_training_view")
    fields = {"prompt", "context", "view", "review"}
    extra = {"sft": {"gold"}, "pairs": {"gold", "rejected", "reason"},
             "verifiable": {"verifier_id", "verifier_revision"}}
    require(task.keys() == fields | extra[method], "unexpected_training_fields")
    review = task["review"]
    require(isinstance(review, dict) and review.keys() ==
            {"status", "reviewer_type", "reviewer_id", "rubric_version"}
            and review["status"] == "accepted" and review["reviewer_type"] in LABEL_TYPES,
            "missing_accepted_review")
    identifier(review["reviewer_id"])
    identifier(review["rubric_version"])
    user = {"role": "user", "content": task["context"] + "\n\n" + task["prompt"]}
    row = {"record_id": rid, "split": "train"}
    if method == "sft":
        row["messages"] = [user, {"role": "assistant", "content": _text(task["gold"])}]
    elif method == "pairs":
        chosen, rejected = _text(task["gold"]), _text(task["rejected"])
        require(_normal(chosen) != _normal(rejected), "preference_tie")
        row.update(messages=[user], chosen=chosen, rejected=rejected, reason=_text(task["reason"]))
    else:
        row.update(messages=[user], verifier_id=identifier(task["verifier_id"]),
                   verifier_revision=identifier(task["verifier_revision"]))
    return row


def materialize(manifest, *, root, directory, seed, revision):
    """Write a new training directory. No evaluation or feedback rows leave admission."""
    state, tasks, training, diagnostics = _admit(manifest, root, seed, revision)
    inventory = {key: {} for key in SPLITS}
    seen = {}
    for rid, row in sorted(state["records"].items()):
        inventory[row["split"]].setdefault(row["split_group_id"], []).append(rid)
        if row["split"] == "train":
            prior = seen.setdefault(row["content_hash"], tasks[rid])
            require(prior == tasks[rid], "conflicting_duplicate_supervision")

    rows = {name: [] for name in VIEWS}
    lineage = {}
    for rid in training:
        task = tasks[rid]
        item = _view(rid, task)
        rows[task["view"]].append(item)
        parents = dependencies([rid], state)
        sources = {state["records"][parent]["source_artifact_ref"] for parent in parents}
        lineage[rid] = {"view": task["view"], "review": task["review"],
                        "row_sha256": digest(item), "records": parents, "sources": sorted(sources)}

    for source in manifest["sources"]:
        path = source_path(root, source["path"])
        require(sha256(path.read_bytes()).hexdigest() == source["sha256"], "source_changed_since_admission")
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    dataset = {"schema": "data-feedback.training-lineage/v1", "lineage": lineage,
               "deduplicated": len(state["records"]) - len(state["selected"]),
               "excluded_nontraining": len(state["selected"]) - len(training),
               "linked_pairs": len(state["duplicate_report"])}
    write(directory / "lineage.json", dataset)
    views = {}
    for name, items in rows.items():
        raw = b"".join(map(encoded, items))
        with (directory / (name + ".jsonl")).open("xb") as stream:
            stream.write(raw)
        views[name] = {"count": len(items), "sha256": sha256(raw).hexdigest()}
    receipt = {"schema": SCHEMA, "dataset_sha256": digest(dataset), "manifest_sha256": digest(manifest),
               "revision": revision, "seed": seed, "train_approved": True, "views": views,
               "family_counts": {k: len(v) for k, v in inventory.items()},
               "partition_sha256": {k: digest(v) for k, v in inventory.items()},
               "known_family_leaks": diagnostics["known_family_leaks"]}
    envelope(directory, receipt, name="receipt", revision=revision,
             created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    return verify_receipt(directory, expected_sha256=digest(receipt))


def _pinned(directory, name, pin):
    path = directory / name
    require(not path.is_symlink() and path.is_file(), "missing_regular_file")
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == pin, "digest_mismatch_" + name)
    return raw


def _verify(directory, expected_sha256):
    directory = Path(directory)
    names = {"receipt.json", "receipt-artifact.json", "lineage.json"} | {v + ".jsonl" for v in VIEWS}
    require(not directory.is_symlink() and {p.name for p in directory.iterdir()} == names
            and all(p.is_file() and not p.is_symlink() for p in directory.iterdir()),
            "unexpected_training_files")
    receipt = json.loads(_pinned(directory, "receipt.json", expected_sha256))
    require(receipt["schema"] == SCHEMA and receipt["train_approved"] is True
            and receipt["known_family_leaks"] == 0 and receipt["views"].keys() == set(VIEWS),
            "invalid_training_receipt")
    artifact = read(directory / "receipt-artifact.json")
    require(artifact["payload_path"] == "receipt.json" and artifact["payload_sha256"] == expected_sha256
            and artifact["provenance"]["producer_revision"] == receipt["revision"]
            and not validate(artifact, "artifact", root=directory)
            and not verify_payloads(artifact, root=directory), "invalid_receipt_envelope")
    dataset = json.loads(_pinned(directory, "lineage.json", receipt["dataset_sha256"]))
    seen = set()
    for name, view in receipt["views"].items():
        lines = _pinned(directory, name + ".jsonl", view["sha256"]).splitlines()
        require(len(lines) == view["count"], "view_count_mismatch")
        for line in lines:
            item = json.loads(line)
            rid = item["record_id"]
            entry = dataset["lineage"][rid]
            require(rid not in seen and item["split"] == "train" and entry["view"] == name
                    and entry["row_sha256"] == digest(item), "lineage_mismatch")
            seen.add(rid)
    require(seen and seen == dataset["lineage"].keys(), "missing_training_rows")
    return receipt, dataset


def verify_receipt(directory, *, expected_sha256):
    """Verify an independently retained pin, FND-01 envelope, views and row lineage."""
    return _verify(directory, expected_sha256)[0]


def withdrawal_impact(source_ids, *, receipts, adapters):
    """Follow a source withdrawal through pinned views and the adapter DAG."""
    withdrawn = {identifier(sid) for sid in source_ids}
    require(withdrawn and len(withdrawn) == len(source_ids), "invalid_source_ids")
    affected = {}
    counts = {}
    known = set()
    for pin, directory in receipts.items():
        receipt, dataset = _verify(directory, pin)
        counts[pin] = receipt["views"]
        for rid, entry in dataset["lineage"].items():
            known.update(entry["sources"])
            if withdrawn.intersection(entry["sources"]):
                affected.setdefault(pin, {}).setdefault(entry["view"], []).append(rid)
    require(withdrawn <= known, "unknown_training_source")
    # Parent-first registration means cycles and unknown parentage fail closed.
    statuses = {}
    for adapter in adapters:
        aid = identifier(adapter["adapter_id"])
        parents = adapter["parents"]
        pin, view = adapter["receipt_sha256"], adapter["view"]
        require(aid not in statuses and isinstance(parents, list) and all(p in statuses for p in parents),
                "unknown_or_duplicate_adapter")
        require(pin in counts and view in VIEWS and counts[pin][view]["count"] > 0,
                "unknown_training_view")
        statuses[aid] = view in affected.get(pin, {}) or any(statuses[p] for p in parents)
    return {"withdrawn_sources": sorted(withdrawn), "affected": affected,
            "retire_adapters": sorted(aid for aid in statuses if statuses[aid])}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("materialize")
    build.add_argument("manifest", type=Path)
    build.add_argument("directory", type=Path)
    build.add_argument("--seed", type=int, required=True)
    build.add_argument("--revision", required=True)
    check = commands.add_parser("verify")
    check.add_argument("directory", type=Path)
    check.add_argument("--sha256", required=True)
    impact = commands.add_parser("impact")
    impact.add_argument("registry", type=Path)
    impact.add_argument("source_ids", nargs="+")
    args = parser.parse_args(argv)
    try:
        if args.command == "impact":
            ledger = read(args.registry)
            receipts = {pin: args.registry.parent / directory for pin, directory in ledger["receipts"].items()}
            result = withdrawal_impact(args.source_ids, receipts=receipts, adapters=ledger["adapters"])
        else:
            if args.command == "materialize":
                receipt = materialize(read(args.manifest), root=args.manifest.parent,
                                      directory=args.directory, seed=args.seed, revision=args.revision)
            else:
                receipt = verify_receipt(args.directory, expected_sha256=args.sha256)
            result = {"receipt": receipt, "receipt_sha256": digest(receipt)}
        print(json.dumps(result, sort_keys=True))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        print(f"training views refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
