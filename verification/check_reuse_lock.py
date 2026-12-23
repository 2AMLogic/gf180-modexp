#!/usr/bin/env python3
"""Check every file `reuse.lock.json` pins against its recorded sha256.

`rtl/modexp.v` and the verification harness come from `sky130-modexp` at one
pinned commit. Each entry in the lock carries two hashes:

- `sha256`: the file's content upstream, at the pinned commit;
- `local_sha256`: the file's content here.

They are equal for a verbatim copy. Where they differ, the entry's `diverged`
names the document in this repo that says what was changed. The RTL may not
diverge at all: a fix to the core goes to `sky130-modexp` and arrives here as
a pin bump.

The check reads this checkout only. It does not fetch the upstream commit, so
`sha256` itself is as good as the review of the bump that wrote it;
rtl/README.md has the command that compares it with upstream.

Exits 0 when every pinned file matches, 1 otherwise. Needs Python alone.
`verification/test_check_reuse_lock.py` shows it failing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

LOCK_NAME = "reuse.lock.json"
RTL = "rtl/modexp.v"
RTL_UPSTREAM = "2AMLogic/sky130-modexp"


def entry_problems(root: Path, upstream: str, entry: dict) -> list[str]:
    """What is wrong with one pinned file, one line per problem."""
    local = entry["local"]
    problems = []
    for key in ("sha256", "local_sha256"):
        if not re.fullmatch(r"[0-9a-f]{64}", entry[key]):
            problems.append(f"{local}: `{key}` is not a sha256: {entry[key]!r}")
    if entry["sha256"] != entry["local_sha256"]:
        if local == RTL:
            problems.append(
                f"{local}: the lock records a local edit. The core has one source: "
                f"fix it in {upstream} and bump the pin"
            )
        elif not entry.get("diverged") or not (root / entry["diverged"]).is_file():
            problems.append(
                f"{local}: differs from upstream, but `diverged` names no document "
                f"in this repo: {entry.get('diverged')!r}"
            )
    path = root / local
    if not path.is_file():
        problems.append(f"{local}: pinned, but not in this checkout")
        return problems
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != entry["local_sha256"]:
        problems.append(
            f"{local}: content does not match the pin\n"
            f"    pinned: {entry['local_sha256']}\n"
            f"    actual: {actual}"
        )
    return problems


def check(root: Path) -> tuple[list[str], list[str]]:
    """`(matching files, problems)` for the lock at `root`."""
    ok: list[str] = []
    problems: list[str] = []
    rtl_sources = []
    try:
        lock = json.loads((root / LOCK_NAME).read_text(encoding="utf-8"))
        for source in lock["imports"]:
            upstream, commit = source["from"], source["commit"]
            if not re.fullmatch(r"[0-9a-f]{40}", commit):
                problems.append(
                    f"{LOCK_NAME}: {upstream} is pinned to {commit!r}, not a full commit id"
                )
            for entry in source["files"]:
                if entry["local"] == RTL:
                    rtl_sources.append(upstream)
                found = entry_problems(root, upstream, entry)
                problems += found
                if not found:
                    ok.append(f"{entry['local']} ({upstream} @ {commit[:7]})")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return ok, [*problems, f"{LOCK_NAME}: unreadable: {type(exc).__name__}: {exc}"]
    if rtl_sources != [RTL_UPSTREAM]:
        problems.append(
            f"{LOCK_NAME}: must pin {RTL} exactly once, from {RTL_UPSTREAM}; "
            f"found {rtl_sources or 'no entry'}"
        )
    return ok, problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="tree to check (default: this checkout)",
    )
    root = parser.parse_args().root
    ok, problems = check(root)
    for line in ok:
        print(f"ok: {line}")
    for line in problems:
        print(f"FAIL: {line}", file=sys.stderr)
    print("RESULT:", "FAIL" if problems else f"PASS ({len(ok)} pinned files)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
