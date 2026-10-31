"""Canonical JSON and confined, read-only source access."""

import hashlib
import json
from pathlib import Path


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def read(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_json_key")
            result[key] = value
        return result
    def invalid(value):
        raise ValueError("nonfinite_json_number")
    return json.loads(Path(path).read_text(), object_pairs_hook=unique, parse_constant=invalid)


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(encoded(value))


def source_path(root, locator):
    if not isinstance(locator, str) or any(c in locator for c in ("%", "\\", ":", "?", "#")):
        raise ValueError("invalid_source_locator")
    relative = Path(locator)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("source_path_escape")
    root = Path(root).resolve(strict=True)
    target = (root / relative).resolve(strict=True)
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError("source_path_escape")
    return target
