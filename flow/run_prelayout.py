#!/usr/bin/env python3
"""Synthesize `modexp` at WIDTH=16 and measure its pre-layout timing.

    ./scripts/setup-env.sh          # once
    python3 flow/run_prelayout.py   # about a minute

Runs the committed `flow/synthesize-modexp*.json` and `flow/sta-modexp*.json`
requests, checks each timed netlist bit for bit against `pow`, and prints the
tables. The files to keep land in `flow/build/prelayout/evidence/`.
`summary.json` there has no run-specific content, so two runs with the same
tools can be compared with `diff`.

Exits non-zero if klt or the PDK is not the pinned one, if a run fails, or if a
netlist gives a wrong result. Negative slack is a result, not a failure.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FLOW = Path(__file__).resolve().parent
ROOT = FLOW.parent
sys.path[:0] = [str(ROOT / "verification"), str(ROOT / "verification" / "gate-level")]

from _repo_utils import (  # noqa: E402
    KltInvocationError,
    reexec_into_venv_if_needed,
    resolve_klt,
    sha256_of,
)
from netlist_check import check_netlist, plant_fault  # noqa: E402

BUILD = FLOW / "build" / "prelayout"
EVIDENCE = BUILD / "evidence"

# netlist name -> the synthesis request that makes it
SYNTHESIS = {"40ns": "synthesize-modexp", "speed": "synthesize-modexp-speed"}
# timing request -> the netlist it times
TIMING = {"sta-modexp": "40ns", "sta-modexp-ports": "40ns", "sta-modexp-speed": "speed"}
TARGETS_NS = {"25 MHz": 40.0, "50 MHz": 20.0}
CONTROL_CASES = 50


class FlowError(RuntimeError):
    """The run cannot be used as evidence."""


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def netlist_path(name: str) -> Path:
    return FLOW / load(FLOW / f"{SYNTHESIS[name]}.json")["outputs"]["dir"] / "modexp_synth.v"


def use_pinned_pdk() -> None:
    """Take the environment from `flow/pdk.env`, which checks the revision."""
    sourced = subprocess.run(
        ["bash", "-c", '. "$1" && env -0', "bash", str(FLOW / "pdk.env")],
        stdout=subprocess.PIPE, text=True,
    )
    if sourced.returncode != 0:
        raise FlowError("the pinned PDK is not available (see above)")
    os.environ.update(e.split("=", 1) for e in sourced.stdout.split("\0") if "=" in e)


def pinned_klt() -> str:
    """The klt executable, once it is the build `layout/toolchain.json` pins."""
    pin = load(ROOT / "layout" / "toolchain.json")
    klt = resolve_klt()
    if klt is None:
        raise FlowError("no klt found. Run ./scripts/setup-env.sh first")
    version = json.loads(
        subprocess.run([klt, "version", "--format", "json"], capture_output=True, text=True, check=True).stdout
    )
    if version["git_commit"] != pin["klt_last_verified_commit"]:
        raise FlowError(
            f"{klt} is commit {version['git_commit']}, the pin is "
            f"{pin['klt_last_verified_commit']}. Run ./scripts/setup-env.sh"
        )
    missing = set(pin["klt_required_commands"]) - {c["name"] for c in version["commands"]}
    if missing:
        raise FlowError(f"{klt} lacks the required commands {sorted(missing)}")
    return klt


def run_klt(klt: str, verb: str, request: Path, report: Path) -> dict:
    done = subprocess.run([klt, verb, str(request), "--format", "json"], capture_output=True, text=True)
    if done.returncode != 0:
        raise FlowError(f"klt {verb} {request.name} exited {done.returncode}:\n{done.stderr}")
    report.write_text(done.stdout, encoding="utf-8")
    return json.loads(done.stdout)


def run_sta(klt: str, name: str) -> dict:
    """Run one timing request in a directory of its own.

    The pinned `klt sta` writes its scripts beside the request, and two runs in
    one directory overwrite each other's and mix up their corners.
    """
    request = load(FLOW / f"{name}.json")
    run_dir = BUILD / name
    run_dir.mkdir()
    request["verilog"] = os.path.relpath(FLOW / request["verilog"], run_dir)
    staged = run_dir / "request.json"
    staged.write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")
    return run_klt(klt, "sta", staged, EVIDENCE / f"{name}.json")


def run_check(klt: str, name: str) -> dict:
    """Check one netlist against `pow` and keep its transcript and report."""
    out_dir = BUILD / f"check-{name}"
    result = check_netlist(klt, EVIDENCE / f"{SYNTHESIS[name]}.json", netlist_path(name), out_dir)
    shutil.copy(out_dir / "transcript.jsonl", EVIDENCE / f"netlist-check-{name}.jsonl")
    shutil.copy(out_dir / "report.json", EVIDENCE / f"netlist-check-{name}.json")
    if result.pop("problems"):
        raise FlowError(f"the {name} netlist is not bit-exact: see {out_dir}")
    return result


def run_control(klt: str) -> dict:
    """The same check on a netlist with one wrong gate. It has to fail."""
    out_dir = BUILD / "check-control"
    report, netlist, instance = plant_fault(
        EVIDENCE / f"{SYNTHESIS['40ns']}.json", netlist_path("40ns"), out_dir
    )
    result = check_netlist(klt, report, netlist, out_dir, cases=CONTROL_CASES)
    if not result["mismatches"]:
        raise FlowError(f"the check missed a planted fault at {instance}: {result}")
    return {
        "fault": f"{instance}: nand2_1 replaced by nor2_1",
        "cases": result["cases"],
        "mismatches": result["mismatches"],
    }


def registers(netlist: Path) -> dict[str, str]:
    """Flip-flop instance -> the RTL register bit on its Q pin."""
    found = re.findall(
        r"^\s*gf180mcu_fd_sc_mcu9t5v0__\w+\s+(\S+)\s+\(([^;]*?\.Q\(([^)]*)\)[^;]*?)\);",
        netlist.read_text(encoding="utf-8"), re.M,
    )
    return {instance: q.strip().lstrip("\\") for instance, _, q in found}


def path_ends(path: dict, names: dict[str, str]) -> dict:
    """A klt worst-path record with its instances named as RTL registers."""

    def rtl_name(pin: str) -> str:
        return names[pin.split("/")[0]] if "/" in pin else pin

    return {
        "check": path["check_type"],
        "from": rtl_name(path["startpoint"]),
        "to": rtl_name(path["endpoint"]),
        "pins": [path["startpoint"], path["endpoint"]],
    }


def corner_rows(name: str, report: dict) -> list[dict]:
    request = load(FLOW / f"{name}.json")
    if [c["corner"] for c in report["corners"]] != request["pdk"]["corners"]:
        raise FlowError(f"{name}: the report does not cover the requested corners")
    names = registers(netlist_path(TIMING[name]))
    rows = []
    for c in report["corners"]:
        shortest = 1000 / c["fmax_mhz"]
        from_slack = request["constraints"]["clock_period_ns"] - c["worst_slack_ns"]
        if c["timing_status"] != "constrained" or abs(shortest - from_slack) > 0.002:
            raise FlowError(f"{name} {c['corner']}: slack and fmax_mhz disagree")
        rows.append({
            "corner": c["corner"],
            "setup_slack_ns": c["worst_slack_ns"],
            "shortest_period_ns": round(shortest, 3),
            "critical_path": path_ends(c["worst_setup_path"], names),
            "hold_slack_ns": c["worst_hold_slack_ns"],
            "hold_path": path_ends(c["worst_hold_path"], names),
            "unconstrained_endpoints": c["constraint_completeness"]["unconstrained_endpoints"]["count"],
            "electrical_violations": sum(
                v["violation_count"] for v in c["electrical_checks"].values() if isinstance(v, dict)
            ),
        })
    return rows


def check_provenance(reports: dict[str, dict]) -> None:
    """Every report must name the pinned klt and PDK and the right netlist."""
    commit = load(ROOT / "layout" / "toolchain.json")["klt_last_verified_commit"]
    for name, report in reports.items():
        source = report["provenance"]
        pdk = source["pdk"]
        if source["klt_git_commit"] != commit:
            raise FlowError(f"{name}: made by klt {source['klt_git_commit']}")
        if (pdk["name"], pdk["version"]) != (os.environ["PDK"], f"open_pdks {os.environ['OPEN_PDKS_REV']}"):
            raise FlowError(f"{name}: made with {pdk['name']} {pdk['version']}")
    for netlist, request in SYNTHESIS.items():
        digest = sha256_of(netlist_path(netlist), prefix=False)
        seen = {
            request: reports[request]["netlist_sha256"],
            f"netlist-check-{netlist}": reports[f"netlist-check-{netlist}"]["from_synthesize"]["netlist_sha256"],
            **{s: reports[s]["provenance"]["input"]["content_hash"].removeprefix("sha256:")
               for s, n in TIMING.items() if n == netlist},
        }
        for name, value in seen.items():
            if value != digest:
                raise FlowError(f"{name}: not made from the {netlist} netlist")


def summarize(reports: dict[str, dict], checks: dict[str, dict], control: dict) -> dict:
    synthesis, sta = reports["synthesize-modexp"], reports["sta-modexp"]
    simulation = reports["netlist-check-40ns"]["environment"]
    timing = {name: corner_rows(name, reports[name]) for name in TIMING}
    slowest = {
        TIMING[name]: max(timing[name], key=lambda row: row["shortest_period_ns"])
        for name in ("sta-modexp", "sta-modexp-speed")
    }
    return {
        "tools": {
            "klt": f"{synthesis['provenance']['klt_version']} ({synthesis['provenance']['klt_git_commit']})",
            "yosys": synthesis["engine_version"],
            "openroad": sta["engine_version"],
            "icarus": simulation["engine_version"],
            "cocotb": simulation["cocotb_version"],
        },
        "pdk": f"{os.environ['PDK']}, open_pdks {os.environ['OPEN_PDKS_REV']}",
        "rtl_sha256": sha256_of(ROOT / "rtl" / "modexp.v", prefix=False),
        "netlists": {
            name: {
                "delay_target_ns": load(FLOW / f"{request}.json")["constraints"]["clock_period_ns"],
                "cells": reports[request]["instance_count"],
                "cell_area_um2": reports[request]["area_um2"],
                "sequential_area_um2": reports[request]["sequential_area_um2"],
                "sha256": reports[request]["netlist_sha256"],
                "bit_exact": checks[name],
            }
            for name, request in SYNTHESIS.items()
        },
        "negative_control": control,
        "timing": timing,
        "margin_at_slowest_corner_ns": {
            netlist: {
                "corner": row["corner"],
                **{t: round(ns - row["shortest_period_ns"], 3) for t, ns in TARGETS_NS.items()},
            }
            for netlist, row in slowest.items()
        },
    }


def tables(summary: dict) -> str:
    lines = [
        "| Netlist | Delay target | Cells | Cell area | Bit-exact at WIDTH=16 |",
        "|---|---|---|---|---|",
    ]
    for name, n in summary["netlists"].items():
        target = f"{n['delay_target_ns']} ns" if n["delay_target_ns"] else "none (speed)"
        exact = n["bit_exact"]
        lines.append(
            f"| `{name}` | {target} | {n['cells']} | {n['cell_area_um2']:.1f} µm² "
            f"| {exact['matched']} of {exact['cases']} |"
        )
    for name, rows in summary["timing"].items():
        lines += [
            "",
            f"`flow/{name}.json`, netlist `{TIMING[name]}`:",
            "",
            "| Corner | Setup slack at 40 ns | Shortest period | Critical path | Hold-side slack | Hold-side check and path |",
            "|---|---|---|---|---|---|",
        ]
        for r in rows:
            setup, hold = r["critical_path"], r["hold_path"]
            lines.append(
                f"| `{r['corner']}` | {r['setup_slack_ns']:.2f} ns | {r['shortest_period_ns']:.2f} ns "
                f"| `{setup['from']}` to `{setup['to']}` | {r['hold_slack_ns']:.2f} ns "
                f"| {hold['check']}, `{hold['from']}` to `{hold['to']}` |"
            )
    lines += ["", "| Netlist | Slowest corner | Margin at 25 MHz | Margin at 50 MHz |", "|---|---|---|---|"]
    for name, m in summary["margin_at_slowest_corner_ns"].items():
        lines.append(f"| `{name}` | `{m['corner']}` | {m['25 MHz']:+.2f} ns | {m['50 MHz']:+.2f} ns |")
    return "\n".join(lines)


def main() -> int:
    use_pinned_pdk()
    klt = pinned_klt()
    shutil.rmtree(BUILD, ignore_errors=True)
    EVIDENCE.mkdir(parents=True)

    # Two jobs at a time: enough to finish in about a minute on a shared host.
    with ThreadPoolExecutor(max_workers=2) as pool:
        made = [
            pool.submit(run_klt, klt, "synthesize", FLOW / f"{r}.json", EVIDENCE / f"{r}.json")
            for r in SYNTHESIS.values()
        ]
        for job in made:
            job.result()
        timed = [pool.submit(run_sta, klt, name) for name in TIMING]
        checked = {name: pool.submit(run_check, klt, name) for name in SYNTHESIS}
        control = pool.submit(run_control, klt)
        for job in timed:
            job.result()
        checks = {name: job.result() for name, job in checked.items()}
        fault = control.result()

    for name in SYNTHESIS:
        shutil.copy(netlist_path(name), EVIDENCE / f"modexp-{name}.v")
    reports = {p.stem: load(p) for p in sorted(EVIDENCE.glob("*.json"))}
    check_provenance(reports)
    summary = summarize(reports, checks, fault)
    (EVIDENCE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(tables(summary))
    print(f"\nPlanted fault: {fault['mismatches']} of {fault['cases']} wrong, as required ({fault['fault']})")
    print(f"Evidence: {EVIDENCE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    reexec_into_venv_if_needed(Path(__file__), "RUN_PRELAYOUT_NO_REEXEC")
    try:
        raise SystemExit(main())
    except (FlowError, KltInvocationError) as exc:
        raise SystemExit(f"FATAL: {exc}")
