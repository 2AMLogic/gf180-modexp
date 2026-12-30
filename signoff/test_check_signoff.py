#!/usr/bin/env python3
"""Show that `check_signoff.py` fails when it should.

Each case changes a temporary copy of the tracked files and runs the check on
it. The unchanged copy has to pass, and each changed one has to fail and name
what changed. The exception is a manifest that only uses another citation form
`klt` grades: that copy has to pass too. Needs the pinned `klt` (`./scripts/setup-env.sh`).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from check_signoff import spec_rows

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "signoff" / "check_signoff.py"
MANIFEST = "signoff/block-manifest.json"
REPORT = "signoff/tier-report.json"
PAR = "verification/records/place-and-route/artifacts/20261225-121815-f3160b0"
LVS = "verification/records/lvs-supply/artifacts/20261225-153438-368d7b6"


def one_byte(path: Path) -> None:
    path.write_bytes(path.read_bytes() + b"\n")


def change_spec_status(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    current, _ = spec_rows(text)
    new = "proposed" if current == "RATIFIED" else "RATIFIED"
    path.write_text(
        text.replace(f"**Status: {current}**", f"**Status: {new}**", 1),
        encoding="utf-8",
    )


def set_status(item: int, status: str):
    def edit(path: Path) -> None:
        report = json.loads(path.read_text(encoding="utf-8"))
        row = next(r for r in report["items"] if r["id"] == item)
        assert row["status"] != status
        row["status"] = status
        path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    return edit


def change_clock_status(path: Path) -> None:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    clock = manifest["specification"]["rows"]["8"]
    clock["status"] = "proposed" if clock["status"] == "ratified" else "ratified"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def regenerate(root: Path, manifest: dict) -> dict:
    """Write `manifest` and the tier report `klt` grades from it, staged."""
    (root / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "--all", "--force"], check=True)
    klt = os.environ.get("KLT") or str(ROOT / ".venv" / "bin" / "klt")
    run = subprocess.run(
        [klt, "signoff", "--manifest", MANIFEST, "-o", REPORT],
        cwd=root,
        capture_output=True,
        text=True,
    )
    assert run.returncode in (0, 3), run.stderr
    return json.loads((root / REPORT).read_text(encoding="utf-8"))


def edit_manifest(change):
    def edit(path: Path) -> None:
        manifest = json.loads(path.read_text(encoding="utf-8"))
        change(manifest["evidence"])
        regenerate(path.parents[1], manifest)

    return edit


def shorthand(evidence: dict) -> None:
    """Cite the LVS report as a bare path everywhere."""
    evidence["4"] = f"{LVS}/lvs.json"
    evidence["11"][1] = f"{LVS}/lvs.json"


def shorthand_then_one_byte(path: Path) -> None:
    edit_manifest(shorthand)(path)
    one_byte(path.parents[1] / LVS / "lvs.json")


def not_applicable(evidence: dict) -> None:
    pin = {"file": "spec/target-spec.md", "content_hash": "sha256:" + "0" * 64}
    evidence["6"] = {"not_applicable": {"spec": pin, "statement": pin}}


def mixed_run(path: Path) -> None:
    """Cite, for item 11, a route of the same netlist with another stream.

    `klt` still grades item 11 `met`, so only the record check can refuse it.
    """
    root = path.parents[1]
    run_id = Path(PAR).name
    other = f"{Path(PAR).parent.as_posix()}/other-run"
    shutil.copytree(root / PAR, root / other)
    records = root / Path(PAR).parents[1] / "records"
    record = (records / f"{run_id}.md").read_text(encoding="utf-8")
    digest = hashlib.sha256((root / PAR / "modexp.gds").read_bytes()).hexdigest()
    (records / "other-run.md").write_text(
        record.replace(digest, "2" * 64), encoding="utf-8"
    )
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["evidence"]["11"][2]["file"] = f"{other}/place-and-route.json"
    report = regenerate(root, manifest)
    assert next(r for r in report["items"] if r["id"] == 11)["status"] == "met"


# (name, file to change, change, text the output must contain)
PASSING = [
    ("non-file declaration", MANIFEST, edit_manifest(not_applicable), "PASS"),
    ("report cited by path", MANIFEST, edit_manifest(shorthand), "PASS"),
]
CASES = [
    ("P&R report of another route", MANIFEST, mixed_run,
     "other-run.md does not list the modexp.gds item 2 attests"),
    ("report cited by path, one byte", MANIFEST, shorthand_then_one_byte,
     f"{LVS}/lvs.json: changed"),
    ("RTL, one byte", "rtl/modexp.v", one_byte, "rtl/modexp.v"),
    ("testbench, one byte", "verification/cross_check.py", one_byte,
     "verification/cross_check.py"),
    ("bench dependency, one byte", "verification/_dut.py", one_byte,
     "verification/_dut.py"),
    ("netlist, one byte",
     "verification/records/synthesis-baseline/artifacts/"
     "20261223-082806-7495a2d/modexp-40ns.v", one_byte, "modexp-40ns.v"),
    ("layout, one byte", f"{PAR}/modexp.gds", one_byte, f"{PAR}/modexp.gds"),
    ("DRC report, one byte", f"{PAR}/drc.json", one_byte, f"{PAR}/drc.json"),
    ("P&R report, one byte", f"{PAR}/place-and-route.json", one_byte,
     f"{PAR}/place-and-route.json"),
    ("LVS report, one byte", f"{LVS}/lvs.json", one_byte, f"{LVS}/lvs.json"),
    ("ERC report, one byte", f"{LVS}/erc.json", one_byte, f"{LVS}/erc.json"),
    ("license, one byte", "LICENSE", one_byte, "LICENSE"),
    ("report: unmet item marked met", REPORT, set_status(5, "met"), "items.4.status"),
    ("report: met item marked unmet", REPORT, set_status(1, "unmet"), "items.0.status"),
    ("report missing", REPORT, Path.unlink, "could not check"),
    ("spec status changed", "spec/target-spec.md",
     change_spec_status, "spec/target-spec.md"),
    ("clock row status changed", "signoff/block-manifest.json",
     change_clock_status, "signoff/block-manifest.json"),
]


def run_case(files: list[str], target: str | None, change) -> tuple[int, str]:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp)
        for name in files:
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, copy / name)
        # klt binds tracked files only, so the copy needs an index.
        subprocess.run(["git", "init", "--quiet", tmp], check=True)
        subprocess.run(["git", "-C", tmp, "add", "--all", "--force"], check=True)
        if target:
            change(copy / target)
        run = subprocess.run(
            [sys.executable, str(CHECK), "--root", tmp], capture_output=True, text=True
        )
        return run.returncode, run.stdout + run.stderr


def main() -> int:
    listed = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout
    files = [name for name in listed.split("\0") if name and (ROOT / name).is_file()]
    failed = 0
    cases = [("unchanged copy", None, None, "PASS"), *PASSING, *CASES]
    for name, target, change, expected in cases:
        code, output = run_case(files, target, change)
        good = code == (0 if expected == "PASS" else 1) and expected in output
        failed += not good
        print(f"{'ok' if good else 'FAIL'}: {name} (exit {code})")
        if not good:
            print(output, file=sys.stderr)
    print("RESULT:", "FAIL" if failed else f"PASS ({len(cases)} cases)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
