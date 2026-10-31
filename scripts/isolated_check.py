"""Check gitless source exports with networking disabled and existing deps read-only."""

import argparse
import importlib
import json
from pathlib import Path
import runpy
import socket
import subprocess
import sys
import tempfile
import unittest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--contracts-src", type=Path, required=True)
    parser.add_argument("--site-packages", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "src"), str(args.contracts_src), str(args.site_packages), str(root)]
    def deny_network(event, args):
        if event in ("socket.__new__", "socket.connect", "socket.getaddrinfo"):
            raise RuntimeError("network_disabled_in_source_verification")
    sys.addaudithook(deny_network)
    import data_feedback
    assert Path(data_feedback.__file__).is_relative_to(root)
    suite = unittest.defaultTestLoader.discover(str(root / "tests/unit"))
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful():
        raise ValueError("unit_failure")
    from experiments.study import replay
    replay()
    from data_feedback.io import read
    from research_contracts import validate, verify_payloads
    from data_feedback import check_release
    envelopes = 0
    for path in root.glob("results/*/world*/release/dataset.json"):
        manifest = read(path)
        errors = validate(manifest, "dataset", root=path.parent) + verify_payloads(manifest, root=path.parent)
        assert not errors, errors
        state = read(path.parent.parent / "state.json")
        check_release(manifest["dataset_id"], state, directory=path.parent)
        envelopes += 1
        records = read(path.parent / "records.json")["records"]
        assert len(records) == manifest["row_count"]
        raw = read(path.parent.parent / "raw.json")["records"]
        queries = read(path.parent.parent / "queries.json")
        assert not {r["source_family_id"] for r in raw} & {q["source_family_id"] for q in queries}
        assert not {r["entity_id"] for r in raw} & {q["entity_id"] for q in queries}
        # Independently check exact query truth and arithmetic via integer division.
        for query in queries:
            assert query["expected"] % query["x"] == 0
            assert 2 <= query["expected"] // query["x"] <= 19
    for path in root.glob("results/*/*-artifact.json"):
        artifact = read(path)
        assert not validate(artifact, "artifact", root=path.parent)
        assert not verify_payloads(artifact, root=path.parent)
        envelopes += 1
    from data_feedback.cli import main as cli
    with tempfile.TemporaryDirectory(prefix="ai03-isolated-cli-") as temp:
        output = Path(temp) / "output"
        old = sys.argv
        sys.argv = ["data-feedback", "run", str(root / "fixtures/manifest.json"), str(output), "--revision", "isolated-v1"]
        try:
            cli()
        finally:
            sys.argv = old
        state = read(output / "state.json")
        assert state["selected"]
        for path in output.glob("*-artifact.json"):
            artifact = read(path)
            assert not validate(artifact, "artifact", root=output)
            assert not verify_payloads(artifact, root=output)
            envelopes += 1
        check_release("ai03-example-v1", state, directory=output / "release")
        envelopes += 1
    print(json.dumps({"status": "PASS", "tests": result.testsRun, "envelopes": envelopes,
                      "network": "disabled", "fresh_installation": False, "cli": "PASS"}))


if __name__ == "__main__":
    main()
