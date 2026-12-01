"""Regenerate prompts/versions.lock.json after bumping a template version.

Usage:  python -m prompts.lock
"""

import json
from pathlib import Path

from prompts import REGISTRY

LOCK_PATH = Path(__file__).with_name("versions.lock.json")


def current_lock() -> dict:
    return {
        name: {"version": t.version, "sha256": t.content_hash}
        for name, t in sorted(REGISTRY.items())
    }


def read_lock() -> dict:
    return json.loads(LOCK_PATH.read_text()) if LOCK_PATH.exists() else {}


def write_lock() -> None:
    old = read_lock()
    new = current_lock()
    for name, entry in new.items():
        prev = old.get(name)
        if prev and prev["sha256"] != entry["sha256"] and prev["version"] == entry["version"]:
            raise SystemExit(
                f"Prompt {name!r} changed but version is still {entry['version']}. Bump the version first."
            )
    LOCK_PATH.write_text(json.dumps(new, indent=2) + "\n")
    print(f"Wrote {LOCK_PATH}")


if __name__ == "__main__":
    write_lock()
