"""Explicit local JSON workflow; no code execution from inputs or network access."""

import argparse
import json
from pathlib import Path

from .io import read, write
from .pipeline import ingest, split, curate, review_export, apply_feedback, withdraw, audit
from .releases import release, check_release, envelope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("manifest", type=Path)
    run.add_argument("output", type=Path)
    run.add_argument("--revision", required=True)
    run.add_argument("--policy", type=Path)
    run.add_argument("--created-at", default="2026-10-31T12:00:00Z")
    for name in ("feedback", "withdraw", "check"):
        cmd = sub.add_parser(name)
        cmd.add_argument("state", type=Path)
        cmd.add_argument("input", type=Path)
        if name != "check":
            cmd.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        args.output.mkdir(parents=True, exist_ok=False)
        manifest = read(args.manifest)
        state = ingest(manifest, root=args.manifest.parent, revision=args.revision)
        state = split(state, {"seed": 17, "near_threshold": 0.8})
        state = curate(read(args.policy) if args.policy else {"dedup": "exact", "seed": 17}, state)
        review = review_export({"mode": "random", "seed": 51, "probability": 0.5}, state)
        state, released = release("ai03-example-v1", state, directory=args.output / "release",
                                  source_root=args.manifest.parent, created_at=args.created_at)
        for name, payload in (("state", state), ("review", review), ("diagnostics", audit(state))):
            envelope(args.output, payload, name=name, revision=args.revision, created_at=args.created_at)
        print(json.dumps({"dataset_id": released["dataset_id"], "row_count": released["row_count"]}))
    else:
        state = read(args.state)
        if args.command == "feedback":
            write(args.output, apply_feedback(read(args.input), state))
        elif args.command == "withdraw":
            state, impact = withdraw(read(args.input)["record_ids"], state)
            write(args.output, state)
            print(json.dumps(impact))
        else:
            manifest = read(args.input)
            print(json.dumps(check_release(manifest["dataset_id"], state, directory=args.input.parent)))


if __name__ == "__main__":
    main()
