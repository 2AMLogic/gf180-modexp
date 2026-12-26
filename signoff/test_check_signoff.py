#!/usr/bin/env python3
"""Show that `check_signoff.py` fails when it should.

Each case changes a temporary copy of the tracked files and runs the check on
it. The unchanged copy has to pass, and each changed one has to fail and name
what changed. Needs the pinned `klt` (`./scripts/setup-env.sh`).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from check_signoff import spec_rows

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "signoff" / "check_signoff.py"
REPORT = "signoff/tier-report.json"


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


# (name, file to change, change, text the failure must contain)
CASES = [
    ("RTL, one byte", "rtl/modexp.v", one_byte, "rtl/modexp.v"),
    ("testbench, one byte", "verification/cross_check.py", one_byte,
     "verification/cross_check.py"),
    ("bench dependency, one byte", "verification/_dut.py", one_byte,
     "verification/_dut.py"),
    ("netlist, one byte",
     "verification/records/synthesis-baseline/artifacts/"
     "20261223-082806-7495a2d/modexp-40ns.v", one_byte, "modexp-40ns.v"),
    ("license, one byte", "LICENSE", one_byte, "LICENSE"),
    ("report: unmet item marked met", REPORT, set_status(3, "met"), "items.2.status"),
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
    for name, target, change, expected in [("unchanged copy", None, None, "PASS"), *CASES]:
        code, output = run_case(files, target, change)
        good = code == (1 if target else 0) and expected in output
        failed += not good
        print(f"{'ok' if good else 'FAIL'}: {name} (exit {code})")
        if not good:
            print(output, file=sys.stderr)
    print("RESULT:", "FAIL" if failed else f"PASS ({len(CASES) + 1} cases)")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
