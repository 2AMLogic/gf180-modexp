#!/usr/bin/env python3
"""Check that the committed signoff record still follows from the tree.

Six things have to hold:

- each attestation envelope reproduces from its inventory
  (`klt signoff --attest N --check`), which names a changed file;
- each run report the manifest cites under `verification/records/` has the
  sha256 its run record lists. `klt` pins a report's layout or netlist, not the
  report's own bytes;
- each cited place-and-route report comes from a run whose record lists the
  layout stream item 2 attests. The report's manifest pin is its input netlist,
  which two routes with different streams can share;
- the tier report reproduces from the block manifest
  (`klt signoff --manifest ... --check`), which catches a hand-edited status
  and a stale manifest pin;
- the manifest states the spec's status, document and row by row, as
  `spec/target-spec.md` does;
- the manifest names the RTL source that `reuse.lock.json` pins.

No PDK and no simulator: the item-9 cold starts are `local_only`, so `--check`
carries their committed outcome and the CI `verification` jobs run the
simulations. `klt` comes from `.venv` (`./scripts/setup-env.sh`), or from `$KLT`.

Exits 0 when everything holds, 1 otherwise, including when `klt` itself fails.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ITEMS = (1, 2, 9, 10)
MANIFEST = "signoff/block-manifest.json"
REPORT = "signoff/tier-report.json"
SPEC = "spec/target-spec.md"
HERE = Path(__file__).resolve().parent.parent


def klt_json(klt: str, root: Path, args: list[str]) -> tuple[int, dict]:
    """Run `klt signoff ARGS`; raise RuntimeError if it gave no verdict."""
    run = subprocess.run(
        [klt, "signoff", *args, "--format", "json"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    # 0 and 3 are verdicts. Anything else means nothing was checked.
    if run.returncode not in (0, 3):
        raise RuntimeError(f"klt exited {run.returncode}: {run.stderr.strip()[-2000:]}")
    return run.returncode, json.loads(run.stdout)


def attestation_problems(klt: str, root: Path, item: int) -> list[str]:
    inventory = f"signoff/item{item}-inventory.json"
    envelope = f"signoff/envelopes/item{item}.json"
    args = ["--attest", str(item), "--inventory", inventory, "--check", envelope]
    if item == 2:  # the layout stream is not an inventory field
        args += ["--input", json.loads((root / envelope).read_text(encoding="utf-8"))["source"]]
    code, result = klt_json(klt, root, args)
    if code == 0 and result["status"] == "match":
        return []
    problems = []
    for check in result.get("fresh", {}).get("attestation", {}).get("checks", []):
        if not check["passed"]:
            what = check.get("path") or check.get("name") or check.get("role")
            problems.append(f"item {item}: check failed: {what}")
    for entry in result.get("drift", []):
        what = entry.get("check", {}).get("path") or entry["field"]
        problems.append(f"item {item}: {envelope} no longer reproduces: {what}")
    return problems or [f"item {item}: {envelope}: {result['status']} (exit {code})"]


def report_problems(klt: str, root: Path) -> list[str]:
    code, result = klt_json(klt, root, ["--manifest", MANIFEST, "--check", REPORT])
    if code == 0 and result["status"] == "match":
        return []
    problems = [
        f"{REPORT}: {entry['field']}: committed {entry.get('committed')!r:.80}, "
        f"fresh {entry.get('fresh')!r:.80}"
        for entry in result.get("drift", [])
        if not entry["field"].endswith((".detail", ".citation"))
    ]
    for item in result.get("fresh", {}).get("items", []):
        binding = (item.get("detail") or {}).get("artifact_binding") or {}
        for member in binding.get("members", []):
            if member["status"] != "verified":
                path = member["path"]
                path = path["path"] if isinstance(path, dict) else path
                problems.append(f"item {item['id']}: {member['status']}: {path}")
    return problems or [f"{REPORT}: {result['status']} (exit {code})"]


def cited_files(entry) -> list[str]:
    """The files one manifest evidence entry cites, compound entries included.

    An entry is a path, a `file` citation or a list of them. A command-backed
    citation or a `not_applicable` declaration cites no file here; `klt` grades
    those.
    """
    if isinstance(entry, list):
        return [name for part in entry for name in cited_files(part)]
    if isinstance(entry, str):
        return [entry]
    if "command" in entry or "file" not in entry:
        return []
    return [entry["file"]]


def record_problems(root: Path) -> list[str]:
    """Cited run reports that their run records do not bear out.

    Each must have the sha256 its record lists. A place-and-route report's
    record must also list the layout stream item 2 attests.
    """
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    cited = {name for entry in manifest["evidence"].values() for name in cited_files(entry)}
    envelope = json.loads(
        (root / "signoff/envelopes/item2.json").read_text(encoding="utf-8")
    )
    stream = Path(envelope["source"]).name
    stream_digest = next(
        check["content_hash"].removeprefix("sha256:")
        for check in envelope["attestation"]["checks"]
        if check.get("role") == "layout" and "content_hash" in check
    )
    problems = []
    for name in sorted(cited):
        path = Path(name)
        if path.parts[:2] != ("verification", "records"):
            continue
        # verification/records/<experiment>/artifacts/<id>/<file>
        record = path.parents[2] / "records" / f"{path.parent.name}.md"
        data = (root / path).read_bytes()
        rows = (root / record).read_text(encoding="utf-8").splitlines()
        if f"| `{path.name}` | `{hashlib.sha256(data).hexdigest()}` |" not in rows:
            problems.append(f"{name}: changed: not the sha256 {record.as_posix()} lists")
        # `stage_reached` marks a place-and-route report.
        if "stage_reached" in json.loads(data) and (
            f"| `{stream}` | `{stream_digest}` |" not in rows
        ):
            problems.append(
                f"{name}: {record.as_posix()} does not list the {stream} "
                "item 2 attests"
            )
    return problems


def spec_rows(text: str) -> tuple[str, dict]:
    """The document status and the §1.1 rows of the target spec."""
    status = text.split("**Status:", 1)[1].split("**", 1)[0].strip()
    table = text.split("### 1.1 ", 1)[1].split("### 1.2 ", 1)[0]
    rows = {}
    for line in table.splitlines():
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) == 5 and cells[0].isdigit():
            rows[cells[0]] = {"parameter": cells[1], "status": cells[4]}
    return status, rows


def manifest_problems(root: Path) -> list[str]:
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    problems = []
    status, rows = spec_rows((root / SPEC).read_text(encoding="utf-8"))
    declared = manifest["specification"]
    if (declared["status"], declared["rows"]) != (status, rows):
        problems.append(f"{MANIFEST}: `specification` disagrees with {SPEC}")
    if declared["ratified"] is not (status == "RATIFIED"):
        problems.append(f"{MANIFEST}: `ratified` disagrees with {SPEC}: {status}")
    lock = json.loads((root / "reuse.lock.json").read_text(encoding="utf-8"))
    pin = lock["imports"][0]
    if manifest["upstream_source"] != {
        "repository": f"https://github.com/{pin['from']}",
        "commit": pin["commit"],
    }:
        problems.append(f"{MANIFEST}: `upstream_source` disagrees with reuse.lock.json")
    return problems


def check(klt: str, root: Path) -> list[str]:
    problems = []
    try:
        problems += manifest_problems(root)
        problems += record_problems(root)
        for item in ITEMS:
            problems += attestation_problems(klt, root, item)
        problems += report_problems(klt, root)
    except (OSError, ValueError, KeyError, IndexError, StopIteration, RuntimeError) as exc:
        problems.append(f"could not check: {type(exc).__name__}: {exc}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=HERE, help="tree to check")
    root = parser.parse_args().root
    klt = os.environ.get("KLT") or str(HERE / ".venv" / "bin" / "klt")
    if not Path(klt).is_file():
        print(f"FAIL: no klt at {klt}; run ./scripts/setup-env.sh", file=sys.stderr)
        return 1
    problems = check(klt, root)
    for line in problems:
        print(f"FAIL: {line}", file=sys.stderr)
    print("RESULT:", "FAIL" if problems else "PASS (signoff record reproduces)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
