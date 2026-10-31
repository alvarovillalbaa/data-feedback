"""Publish committed trees via gh API when the Git transport cannot resolve DNS.

Only this task's new repository is supported. No credentials are read by this
script. GitHub creates commit timestamps; tree identity is checked exactly and
source revision mappings are retained. Existing refs move only by fast-forward.
"""

import argparse
import base64
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REPO = "alvarovillalbaa/data-feedback"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def api(endpoint, payload=None, method="POST"):
    cmd = ["gh", "api", "repos/" + REPO + ("/" + endpoint if endpoint else "")]
    if payload is None:
        return json.loads(subprocess.check_output(cmd, text=True))
    with tempfile.TemporaryDirectory(prefix="ai03-github-") as temp:
        path = Path(temp) / "request.json"
        path.write_text(json.dumps(payload))
        return json.loads(subprocess.check_output([*cmd, "--method", method, "--input", str(path)], text=True))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--head", required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    repo = api("")
    if not repo["private"]:
        raise ValueError("private_repository_required")
    if args.receipt.exists():
        mapping = json.loads(args.receipt.read_text())
    else:
        # The Git Data API needs an initial repository commit. Preserve its README
        # as the exact source-scope README rather than inventing a bootstrap file.
        root_commit = git("rev-list", "--max-parents=0", args.head).decode().strip()
        if repo["size"] == 0:
            api("contents/README.md", {"message": "Initialize AI-03 source scope",
                "content": base64.b64encode(git("show", root_commit + ":README.md")).decode(), "branch": "main"})
        mapping = {"repository": REPO, "transport": "GitHub REST Git Data API via gh", "mappings": []}
    parent = api("git/ref/heads/" + ("ai03/offline-curation" if mapping["mappings"] else "main"))["object"]["sha"]
    commits = git("rev-list", "--reverse", args.head).decode().splitlines()
    already = {item["local_commit"] for item in mapping["mappings"]}
    for commit in commits:
        if commit in already:
            continue
        previous = mapping["mappings"][-1]["local_commit"] if mapping["mappings"] else None
        paths = git("diff", "--name-only", previous, commit).decode().splitlines() if previous else git("ls-tree", "-r", "--name-only", commit).decode().splitlines()
        entries = []
        for path in paths:
            content = git("show", commit + ":" + path).decode()
            entries.append({"path": path, "mode": "100644", "type": "blob", "content": content})
        base_tree = api("git/commits/" + parent)["tree"]["sha"]
        tree = api("git/trees", {"base_tree": base_tree, "tree": entries})["sha"]
        expected = git("rev-parse", commit + "^{tree}").decode().strip()
        if tree != expected:
            raise ValueError("published_tree_differs_from_source")
        remote = api("git/commits", {"message": git("show", "-s", "--format=%B", commit).decode(),
                                    "tree": tree, "parents": [parent]})["sha"]
        if not mapping["mappings"]:
            # New commit descends from the private repository's bootstrap commit.
            api("git/refs/heads/main", {"sha": remote, "force": False}, method="PATCH")
            api("git/refs", {"ref": "refs/heads/ai03/offline-curation", "sha": remote})
        else:
            # The Git refs update endpoint uses PATCH rather than POST.
            with tempfile.TemporaryDirectory(prefix="ai03-ref-") as temp:
                request = Path(temp) / "ref.json"
                request.write_text(json.dumps({"sha": remote, "force": False}))
                subprocess.run(["gh", "api", "repos/" + REPO + "/git/refs/heads/ai03/offline-curation",
                    "--method", "PATCH", "--input", str(request)], check=True, stdout=subprocess.DEVNULL)
        mapping["mappings"].append({"local_commit": commit, "remote_commit": remote, "tree_sha": tree})
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(json.dumps(mapping, indent=2) + "\n")
        parent = remote
        print({"local_commit": commit, "remote_commit": remote, "tree_identity": "PASS"}, flush=True)


if __name__ == "__main__":
    main()
