#!/usr/bin/env python3
"""Check a mapped `modexp` netlist bit for bit against Python's `pow`.

`cross_check.py` cannot do this: it compiles one file and sets `WIDTH`, and a
netlist needs the cell models and has no `WIDTH` left. This script runs the
same testbench, seed and case count on the netlist that a `klt synthesize`
report describes. klt adds the PDK's cell models and refuses a netlist whose
hash differs from the report.

It checks function only. The cell models run without delays.

`flow/run_prelayout.py` calls this. To run it alone, source `flow/pdk.env`
first:

    netlist_check.py --report SYNTH_REPORT --netlist NETLIST --out-dir DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

VERIFICATION_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(VERIFICATION_DIR))

from _repo_utils import (  # noqa: E402
    DEFAULT_CASES,
    PINNED_BASE_SEED,
    KltInvocationError,
    reexec_into_venv_if_needed,
    resolve_klt,
    run_klt_cross_check,
    transcript_width_error,
    width_seed,
)

# A netlist is one elaboration, so its width is fixed.
NETLIST_WIDTH = 16


def build_request(report: Path, netlist: Path, seed: int) -> dict:
    """The `klt functional-verification` request for one netlist.

    `pdk.root` is `$PDK_ROOT` as an absolute path. klt then takes the cell
    models from that install alone, where a search of its own roots stops when
    a second install of the variant is on the host. It has to be absolute
    because klt reads a relative `root` against the request file's directory,
    not the working directory. Without `PDK_ROOT` it is `null` and klt's own
    search applies.
    """
    root = os.environ.get("PDK_ROOT")
    return {
        "schema": "klt.functional_verification.request/1",
        "engine": "icarus",
        "sources": [],
        "hdl_toplevel": "modexp",
        "pdk": {
            "variant": "gf180mcuD",
            "cell_library": "gf180mcu_fd_sc_mcu9t5v0",
            "root": os.path.abspath(os.path.expanduser(root)) if root else None,
        },
        "testbench": {
            "module": "cross_check_tb",
            "testcase": None,
            "search_path": str(VERIFICATION_DIR),
        },
        "options": {
            "coverage": False,
            "timescale": ["1ns", "1ps"],
            "random_seed": seed,
            "from_synthesize": {"report": str(report), "netlist": str(netlist)},
        },
    }


def check_netlist(
    klt: str, report: Path, netlist: Path, out_dir: Path, *, cases: int = DEFAULT_CASES
) -> dict:
    """Run `cases` pinned vectors on `netlist`. An empty `problems` is a pass.

    Writes `transcript.jsonl` and klt's `report.json` to `out_dir`. Raises
    `KltInvocationError` when klt gives no verdict, for example because the
    netlist is not the one the report describes.
    """
    out_dir = out_dir.resolve()
    seed = width_seed(PINNED_BASE_SEED, NETLIST_WIDTH)
    envelope, _, observed, incomplete = run_klt_cross_check(
        klt,
        build_request(report.resolve(), netlist.resolve(), seed),
        run_dir=out_dir / "run",
        transcript_path=out_dir / "transcript.jsonl",
        seed=seed,
        cases=cases,
    )
    (out_dir / "report.json").write_text(json.dumps(envelope, indent=2) + "\n")

    total, mismatches = (observed["total"], observed["mismatches"]) if observed else (0, 0)
    problems = [p for p in (incomplete, transcript_width_error(observed, NETLIST_WIDTH)) if p]
    if mismatches:
        problems.append(f"{mismatches} wrong results, first: {observed['examples'][0]}")
    if envelope.get("status") != "pass" or not envelope.get("test_count"):
        problems.append(f"klt status {envelope.get('status')!r}")
    return {
        "cases": cases,
        "seed": seed,
        "matched": total - mismatches,
        "mismatches": mismatches,
        "problems": problems,
    }


def plant_fault(report: Path, netlist: Path, out_dir: Path) -> tuple[Path, Path, str]:
    """Copy `netlist` with its first NAND2 turned into a NOR2, and `report`
    with the copy's hash, so the simulation has to find the fault.

    Returns the new report, the new netlist and the changed instance.
    """
    before, cell, after = netlist.read_text().partition("gf180mcu_fd_sc_mcu9t5v0__nand2_1 ")
    if not cell:
        raise ValueError(f"no nand2_1 in {netlist}")
    out_dir.mkdir(parents=True, exist_ok=True)
    bad_netlist, bad_report = out_dir / netlist.name, out_dir / "synthesize.json"
    bad_netlist.write_text(before + cell.replace("nand2", "nor2") + after)
    document = json.loads(report.read_text())
    document["netlist_sha256"] = hashlib.sha256(bad_netlist.read_bytes()).hexdigest()
    bad_report.write_text(json.dumps(document, indent=2) + "\n")
    return bad_report, bad_netlist, after.split(maxsplit=1)[0]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--report", type=Path, required=True, help="klt synthesize report")
    parser.add_argument("--netlist", type=Path, required=True, help="the netlist it describes")
    parser.add_argument("--out-dir", type=Path, required=True, help="where to write the results")
    args = parser.parse_args()

    klt = resolve_klt()
    if klt is None:
        print("FATAL: no klt found. Run ./scripts/setup-env.sh first.", file=sys.stderr)
        return 1
    try:
        result = check_netlist(klt, args.report, args.netlist, args.out_dir)
    except KltInvocationError as exc:
        print(f"FATAL: {exc}", file=sys.stderr)
        return 1
    print(f"{result['matched']}/{result['cases']} match (seed {result['seed']})")
    for problem in result["problems"]:
        print(f"  {problem}")
    print("RESULT:", "FAIL" if result["problems"] else "PASS")
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    reexec_into_venv_if_needed(Path(__file__), "NETLIST_CHECK_NO_REEXEC")
    raise SystemExit(main())
