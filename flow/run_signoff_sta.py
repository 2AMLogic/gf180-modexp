#!/usr/bin/env python3
"""Time the committed routed layout of `modexp` at the five views.

    ./scripts/setup-env.sh             # once
    python3 flow/run_signoff_sta.py    # about a minute

Runs `flow/sta-signoff.json` (the constraint set of `spec/target-spec.md` §5.2)
on the committed DEF and SPEF, writes the table of `flow/signoff_sta.py`, and
runs three more requests derived from it:

- `control-period`: 5 ns, which the layout cannot meet. It has to miss.
- `control-no-spef`: no SPEF. It has to be rejected.
- `clock-only`: ports unconstrained, so it times register-to-register paths
  only. Its hold slack has to equal the one read from the signoff response.

Each run has its own directory under `flow/build/sta-signoff/`, and the files
to keep land in `evidence/` there.

Exits non-zero if klt or the PDK is not the pinned one, if a run fails, if the
response cannot be read as the signoff result, if a control does not behave, or
if a view misses setup or hold. In the last case the evidence is still complete.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from run_prelayout import (  # also puts verification/ on sys.path
    FLOW,
    ROOT,
    FlowError,
    load,
    pinned_klt,
    registers,
    run_klt,
    use_pinned_pdk,
)
from _repo_utils import KltInvocationError, reexec_into_venv_if_needed, sha256_of
from signoff_sta import PORTS, evaluate, tables

BUILD = FLOW / "build" / "sta-signoff"
EVIDENCE = BUILD / "evidence"
REQUEST = FLOW / "sta-signoff.json"
CONTROL_PERIOD_NS = 5.0

# What §5.2 allows in the constraint set, plus the two report selectors.
CONSTRAINTS = {
    "clock_port": "clk",
    "clock_period_ns": 40,
    "input_delay_ns": 0,
    "output_delay_ns": 0,
    "propagated_clock": True,
}


def netlist_of(def_path: Path) -> Path:
    """The as-built netlist committed next to the DEF (§7)."""
    return def_path.with_suffix(".v")


def stage(klt: str, name: str, request: dict) -> dict:
    """Run one request from a directory of its own.

    The pinned `klt sta` writes its scripts beside the request, and two runs in
    one directory overwrite each other's (see flow/README.md).
    """
    run_dir = BUILD / name
    run_dir.mkdir()
    staged = dict(request)
    for key in ("def", "spef"):
        if key in staged:
            staged[key] = os.path.relpath((FLOW / staged[key]).resolve(), run_dir)
    path = run_dir / "request.json"
    path.write_text(json.dumps(staged, indent=2) + "\n", encoding="utf-8")
    shutil.copy(path, EVIDENCE / f"{name}.request.json")
    return run_klt(klt, "sta", path, EVIDENCE / f"{name}.json")


def check_provenance(response: dict, def_path: Path, spef_path: Path) -> None:
    pin = load(ROOT / "layout" / "toolchain.json")["klt_last_verified_commit"]
    source = response["provenance"]
    pdk = source["pdk"]
    if source["klt_git_commit"] != pin:
        raise FlowError(f"made by klt {source['klt_git_commit']}")
    if (pdk["name"], pdk["version"]) != (os.environ["PDK"], f"open_pdks {os.environ['OPEN_PDKS_REV']}"):
        raise FlowError(f"made with {pdk['name']} {pdk['version']}")
    if source["input"]["content_hash"] != sha256_of(def_path):
        raise FlowError("the response is not of the committed DEF")
    if response.get("spef_content_hash") != sha256_of(spef_path):
        raise FlowError("the response is not of the committed SPEF")


def main() -> int:
    use_pinned_pdk()
    klt = pinned_klt()
    shutil.rmtree(BUILD, ignore_errors=True)
    EVIDENCE.mkdir(parents=True)

    request = load(REQUEST)
    constraints = dict(request["constraints"])
    if constraints.pop("report_ports") != PORTS or constraints != CONSTRAINTS:
        raise FlowError(f"{REQUEST.name} is not the constraint set of §5.2")
    def_path = (FLOW / request["def"]).resolve()
    spef_path = (FLOW / request["spef"]).resolve()
    names = registers(netlist_of(def_path))  # instance -> RTL register bit
    instances = sorted(names)
    request["constraints"]["report_instances"] = instances
    period = CONSTRAINTS["clock_period_ns"]

    # One run at a time: the host is shared and each takes under a minute.
    response = stage(klt, "signoff", request)
    check_provenance(response, def_path, spef_path)
    result = evaluate(response, period, instances, names)
    (EVIDENCE / "signoff.table.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (EVIDENCE / "signoff.tables.md").write_text(tables(result), encoding="utf-8")
    print(tables(result))
    if result["problems"]:
        raise FlowError(f"not a signoff result: {result['problems']}")

    tight = json.loads(json.dumps(request))
    tight["constraints"]["clock_period_ns"] = CONTROL_PERIOD_NS
    control = evaluate(stage(klt, "control-period", tight), CONTROL_PERIOD_NS, instances, names)
    violations = {v: row["setup_violation_count"] for v, row in control["views"].items()}
    if control["problems"] or not all(violations.values()):
        raise FlowError(f"the period control did not miss setup: {violations} {control['problems']}")

    bare = {k: v for k, v in request.items() if k != "spef"}
    rejected = evaluate(stage(klt, "control-no-spef", bare), period, instances, names)["problems"]
    if not any("SPEF" in p for p in rejected):
        raise FlowError(f"a run without SPEF was not rejected: {rejected}")

    clock_only = dict(request, constraints={
        k: v for k, v in CONSTRAINTS.items() if k not in ("input_delay_ns", "output_delay_ns")
    })
    second = stage(klt, "clock-only", clock_only)
    cross = {c["corner"]: c["worst_hold_slack_ns"] for c in second["corners"]}
    for view, row in result["views"].items():
        if abs(cross[view] - row["register_hold"]["slack_ns"]) > 0.001:
            raise FlowError(f"{view}: clock-only hold {cross[view]} differs from {row['register_hold']}")

    summary = {
        "klt_git_commit": response["provenance"]["klt_git_commit"],
        "openroad": response["engine_version"],
        "pdk": f"{os.environ['PDK']}, open_pdks {os.environ['OPEN_PDKS_REV']}",
        "inputs": {
            p.relative_to(ROOT).as_posix(): sha256_of(p, prefix=False)
            for p in (def_path, spef_path, netlist_of(def_path), REQUEST)
        },
        "registers": len(instances),
        "problems": result["problems"],
        "misses": result["misses"],
        "control_period": {"period_ns": CONTROL_PERIOD_NS, "setup_violation_count": violations},
        "control_no_spef": rejected,
        "clock_only_hold_slack_ns": cross,
    }
    (EVIDENCE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Evidence: {EVIDENCE.relative_to(ROOT)}")
    if result["misses"]:
        raise FlowError(f"timing is not met: {result['misses']}")
    return 0


if __name__ == "__main__":
    reexec_into_venv_if_needed(Path(__file__), "RUN_SIGNOFF_STA_NO_REEXEC")
    try:
        raise SystemExit(main())
    except (FlowError, KltInvocationError) as exc:
        raise SystemExit(f"FATAL: {exc}")
