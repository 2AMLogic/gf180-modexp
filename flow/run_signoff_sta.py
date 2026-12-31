#!/usr/bin/env python3
"""Time a routed layout of `modexp` at the five views.

    ./scripts/setup-env.sh             # once
    python3 flow/run_signoff_sta.py    # about a minute

By default, runs `flow/sta-signoff.json` (the constraint set of `spec/target-spec.md` §5.2)
on the selected DEF and SPEF, writes the table of `flow/signoff_sta.py`, and
runs three more requests derived from it:

- `control-period`: 5 ns, which the layout cannot meet. It has to miss.
- `control-no-spef`: no SPEF. It has to be rejected.
- `clock-only`: ports unconstrained, so it times register-to-register paths
  only. Its hold slack has to equal the one read from the signoff response.

Each run has its own directory under `flow/build/sta-signoff/`, and the files
to keep land in `evidence/` there.

Exits non-zero if klt or the PDK is not the pinned one, if a run fails, if the
response cannot be read as the signoff result, if a control does not behave, or
if a view misses setup or hold or R4 has no common release window. Timing
misses leave complete evidence.
"""

from __future__ import annotations

import argparse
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
from signoff_sta import (
    CLOCK_UNCERTAINTY_NS, PORTS, TIMING_DERATE, VIEWS, evaluate, margin_problems, tables,
)

REQUEST = FLOW / "sta-signoff.json"
CONTROL_PERIOD_NS = 5.0

# What §5.2 allows in the constraint set, plus the two report selectors.
CONSTRAINTS = {
    "clock_port": "clk",
    "clock_period_ns": 40,
    "clock_uncertainty_ns": CLOCK_UNCERTAINTY_NS,
    "timing_derate": TIMING_DERATE,
    "input_delay_ns": 0,
    "output_delay_ns": 0,
    "propagated_clock": True,
}


def netlist_of(def_path: Path) -> Path:
    """The as-built netlist committed next to the DEF (§7)."""
    return def_path.with_suffix(".v")


def stage(klt: str, name: str, request: dict, build: Path) -> dict:
    """Run one request from a directory of its own.

    The pinned `klt sta` writes its scripts beside the request, and two runs in
    one directory overwrite each other's (see flow/README.md).
    """
    run_dir = build / name
    run_dir.mkdir()
    staged = dict(request)
    for key in ("def", "spef"):
        if key in staged:
            staged[key] = os.path.relpath(staged[key], run_dir)
    path = run_dir / "request.json"
    path.write_text(json.dumps(staged, indent=2) + "\n", encoding="utf-8")
    shutil.copy(path, build / "evidence" / f"{name}.request.json")
    response = run_klt(klt, "sta", path, build / "evidence" / f"{name}.json")
    clocks = (response.get("clock_targets") or {}).get("clocks")
    period = request["constraints"]["clock_period_ns"]
    if clocks != [{"port": "clk", "period_ns": period}]:
        raise FlowError(f"{name}: expected clk at {period} ns, got {clocks}")
    return response


def check_provenance(response: dict, def_path: Path, spef_path: Path) -> None:
    pin = load(ROOT / "layout" / "toolchain.json")["klt_last_verified_commit"]
    source = response["provenance"]
    pdk = source["pdk"]
    if source["klt_git_commit"] != pin:
        raise FlowError(f"made by klt {source['klt_git_commit']}")
    if (pdk["name"], pdk["version"]) != (os.environ["PDK"], f"open_pdks {os.environ['OPEN_PDKS_REV']}"):
        raise FlowError(f"made with {pdk['name']} {pdk['version']}")
    if source["input"]["content_hash"] != sha256_of(def_path):
        raise FlowError("the response is not of the selected DEF")
    if response.get("spef_content_hash") != sha256_of(spef_path):
        raise FlowError("the response is not of the selected SPEF")


def check_constraints(request: dict, request_path: Path) -> dict:
    """Return the checked §5.2 constraints without report selectors."""
    constraints = dict(request["constraints"])
    period = constraints.get("clock_period_ns")
    allowed_periods = (40,) if request_path == REQUEST else (20, 40)
    if period not in allowed_periods:
        raise FlowError(f"unexpected signoff period {period} ns")
    # Extra path detail is a report selector and changes no timing constraints.
    constraints.pop("report_path_stages", None)
    expected = dict(CONSTRAINTS, clock_period_ns=period)
    if constraints.pop("report_ports", None) != PORTS or constraints != expected:
        raise FlowError(f"{request_path.name} is not the constraint set of §5.2")
    return expected


def main() -> int:
    parser = argparse.ArgumentParser(description="Run five-view extracted timing and controls.")
    parser.add_argument("--request", type=Path, default=REQUEST, help="klt STA request")
    request_path = parser.parse_args().request.resolve()
    build = FLOW / "build" / "sta-signoff"
    if request_path != REQUEST:
        if request_path.stem in (".", ".."):
            parser.error("choose a request filename with a run name before its extension")
        build = FLOW / "build" / "sta-runs" / request_path.stem
    evidence = build / "evidence"
    use_pinned_pdk()
    klt = pinned_klt()

    request = load(request_path)
    expected = check_constraints(request, request_path)
    period = expected["clock_period_ns"]
    def_path = (request_path.parent / request["def"]).resolve()
    spef_path = (request_path.parent / request["spef"]).resolve()
    if any(p.is_relative_to(build) for p in (request_path, def_path, spef_path)):
        raise FlowError(f"place inputs outside the scratch directory {build}")
    shutil.rmtree(build, ignore_errors=True)
    evidence.mkdir(parents=True)
    names = registers(netlist_of(def_path))  # instance -> RTL register bit
    instances = sorted(names)
    request["constraints"]["report_instances"] = instances
    request["def"], request["spef"] = str(def_path), str(spef_path)

    # One run at a time: the host is shared and each takes under a minute.
    response = stage(klt, "signoff", request, build)
    check_provenance(response, def_path, spef_path)
    result = evaluate(response, period, instances, names)
    (evidence / "signoff.table.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (evidence / "signoff.tables.md").write_text(tables(result), encoding="utf-8")
    print(tables(result))
    if result["problems"]:
        raise FlowError(f"not a signoff result: {result['problems']}")

    tight = json.loads(json.dumps(request))
    tight["constraints"]["clock_period_ns"] = CONTROL_PERIOD_NS
    control = evaluate(stage(klt, "control-period", tight, build), CONTROL_PERIOD_NS, instances, names)
    violations = {v: row["setup_violation_count"] for v, row in control["views"].items()}
    if control["problems"] or not all(violations.values()):
        raise FlowError(f"the period control did not miss setup: {violations} {control['problems']}")

    bare = {k: v for k, v in request.items() if k != "spef"}
    rejected = evaluate(stage(klt, "control-no-spef", bare, build), period, instances, names)["problems"]
    if not any("SPEF" in p for p in rejected):
        raise FlowError(f"a run without SPEF was not rejected: {rejected}")

    clock_only = dict(request, constraints={
        k: v for k, v in expected.items() if k not in ("input_delay_ns", "output_delay_ns")
    })
    second = stage(klt, "clock-only", clock_only, build)
    problems = margin_problems(second)
    if problems or second.get("clock_mode") != "propagated":
        raise FlowError(f"clock-only: clock_mode {second.get('clock_mode')}, margin problems {problems}")
    cross = {c["corner"]: c["worst_hold_slack_ns"] for c in second["corners"]}
    if [c["corner"] for c in second["corners"]] != list(VIEWS):
        raise FlowError(f"clock-only: unexpected views {list(cross)}")
    for view, row in result["views"].items():
        if abs(cross[view] - row["register_hold"]["slack_ns"]) > 0.001:
            raise FlowError(f"{view}: clock-only hold {cross[view]} differs from {row['register_hold']}")

    summary = {
        "klt_git_commit": response["provenance"]["klt_git_commit"],
        "openroad": response["engine_version"],
        "pdk": f"{os.environ['PDK']}, open_pdks {os.environ['OPEN_PDKS_REV']}",
        "inputs": {
            p.relative_to(ROOT).as_posix(): sha256_of(p, prefix=False)
            for p in (def_path, spef_path, netlist_of(def_path), request_path)
        },
        "registers": len(instances),
        "problems": result["problems"],
        "misses": result["misses"],
        "reset_release": result["reset_release"],
        "control_period": {"period_ns": CONTROL_PERIOD_NS, "setup_violation_count": violations},
        "control_no_spef": rejected,
        "clock_only_hold_slack_ns": cross,
    }
    (evidence / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Evidence: {evidence.relative_to(ROOT)}")
    if result["misses"]:
        raise FlowError(f"timing is not met: {result['misses']}")
    return 0


if __name__ == "__main__":
    reexec_into_venv_if_needed(Path(__file__), "RUN_SIGNOFF_STA_NO_REEXEC")
    try:
        raise SystemExit(main())
    except (FlowError, KltInvocationError) as exc:
        raise SystemExit(f"FATAL: {exc}")
