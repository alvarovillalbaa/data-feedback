"""Portable releases and current-state revocation; never overwrite an export."""

from copy import deepcopy
from pathlib import Path
import hashlib

from research_contracts import validate, verify_payloads

from .io import digest, read, source_path, write
from .pipeline import audit, identifier, require, sensitive


def envelope(directory, payload, *, name, revision, created_at):
    path = Path(directory) / (name + ".json")
    write(path, payload)
    artifact = {"schema_version": "0.1.0", "artifact_id": identifier(name), "project_id": "AI-03",
        "artifact_type": name, "producer_version": "0.1.0", "payload_path": path.name,
        "payload_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "payload_schema": "urn:ai03:" + name + ":0.1.0", "evidence_class": "synthetic_fixture",
        "units": {"counts": "records"}, "provenance": {"source_refs": ["urn:ai03:authorized-local-input"],
            "created_at": created_at, "producer_revision": revision, "parent_artifact_ids": []},
        "limitations": ["Integrity is not truth, source permission or sensitive-data absence."]}
    errors = validate(artifact, "artifact", root=Path(directory)) + verify_payloads(artifact, root=Path(directory))
    require(not errors, str(errors))
    write(Path(directory) / (name + "-artifact.json"), artifact)
    return artifact


def dependencies(ids, state):
    result = set(ids)
    while True:
        expanded = result | {p for rid in result for p in state["records"][rid]["parent_record_ids"]}
        if expanded == result:
            return sorted(result)
        result = expanded


def release(dataset_version, state, *, directory, source_root, created_at):
    identifier(dataset_version)
    require(dataset_version not in state["exports"], "existing_dataset_version")
    diagnostics = audit(state)
    require(state["selected"], "empty_release")
    rows = [deepcopy(state["records"][rid]) for rid in sorted(state["selected"])]
    source_ids = {state["records"][rid]["source_artifact_ref"] for rid in dependencies(state["selected"], state)}
    sources = [state["sources"][sid] for sid in sorted(source_ids)]
    for source in sources:
        path = source_path(source_root, source["path"])
        require(hashlib.sha256(path.read_bytes()).hexdigest() == source["sha256"], "source_changed_since_admission")
        rights = source["rights"]
        require(rights["status"] in ("permission_confirmed", "public_domain_confirmed") and
                rights["redistribution"] == "allowed" and rights["basis"], "source_permission_revoked")
        require(source["sensitivity"] == "synthetic_only", "v1_release_requires_synthetic_sources")
    allowed = set(sources[0]["rights"]["allowed_uses"])
    for source in sources:
        allowed.intersection_update(source["rights"]["allowed_uses"])
    require(allowed, "no_shared_allowed_use")
    for row in rows:
        require(row["content_hash"] == digest(row["content"]), "record_digest_mismatch")
        require(not sensitive(str(row["content"])), "sensitive_release_content")
        require(set(row["allowed_uses"]).issubset(state["sources"][row["source_artifact_ref"]]["rights"]["allowed_uses"]),
                "record_rights_expansion")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    payload = {"dataset_version": dataset_version, "records": rows, "sources": sources,
               "history": state["history"], "diagnostics": diagnostics,
               "duplicate_report": state["duplicate_report"]}
    write(directory / "records.json", payload)
    manifest = {"schema_version": "0.1.0", "dataset_id": dataset_version, "project_id": "AI-03",
        "payload": {"artifact_id": dataset_version + "-records", "locator": "records.json", "hash_scope": "payload",
                    "sha256": hashlib.sha256((directory / "records.json").read_bytes()).hexdigest()},
        "source_url": "urn:ai03:" + dataset_version, "source_version": dataset_version,
        "accessed_on": created_at[:10], "evidence_class": "synthetic_fixture",
        "rights": {"status": "permission_confirmed", "basis": "; ".join(sorted({s["rights"]["basis"] for s in sources})),
                   "allowed_uses": sorted(allowed), "redistribution": "allowed"},
        "sensitivity": "synthetic_only", "row_count": len(rows),
        "splits": [{"name": name, "record_ids": [r["record_id"] for r in rows if r["split"] == name]}
                   for name in sorted({r["split"] for r in rows})],
        "split_policy": {"grouping_key": "union(source-family, entity, session, parent, exact, estimated-near)",
            "time_policy": str(state["grouping_policy"].get("test_after", "source group allocation; synthetic timestamps")),
            "deduplication_policy": str(state.get("curation_policy", {"dedup": "none"})),
            "holdout_access_policy": "test/development excluded from training, retrieval stores, prompts, judges and corrections"},
        "parent_dataset_ids": [], "limitations": ["Synthetic fixtures; no real training, reviewer or physical effect.",
            "Near duplicates estimated with token Jaccard; semantic contamination remains unknown.",
            "Consumers must check the current revocation registry before using historical exports."]}
    errors = validate(manifest, "dataset", root=directory) + verify_payloads(manifest, root=directory)
    require(not errors, str(errors))
    write(directory / "dataset.json", manifest)
    state = deepcopy(state)
    state["exports"][dataset_version] = {"status": "active", "record_dependencies": dependencies(state["selected"], state),
        "record_hashes": {r["record_id"]: r["content_hash"] for r in rows}, "manifest_sha256": digest(manifest)}
    return state, manifest


def check_release(dataset_version, state, *, directory):
    export = state["exports"][dataset_version]
    require(export["status"] == "active", "revoked_release")
    deps = set(export["record_dependencies"])
    require(not deps.intersection(state["withdrawn"]), "withdrawn_release_dependency")
    require(not set(export["record_hashes"]).intersection(state["superseded"]), "superseded_release_record")
    for rid, checksum in export["record_hashes"].items():
        require(state["records"][rid]["content_hash"] == checksum, "stale_release_record")
    manifest = read(Path(directory) / "dataset.json")
    require(digest(manifest) == export["manifest_sha256"], "changed_release_manifest")
    errors = validate(manifest, "dataset", root=Path(directory)) + verify_payloads(manifest, root=Path(directory))
    require(not errors, str(errors))
    return {"dataset_id": dataset_version, "status": "active", "payload_integrity": "PASS"}
