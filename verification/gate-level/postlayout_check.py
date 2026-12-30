#!/usr/bin/env python3
"""Run the bit-exact and interface regressions on the routed netlist with delays.

    ./scripts/setup-env.sh
    python3 verification/gate-level/postlayout_check.py --out DIR   # about 40 minutes

DIR must be inside the repository, so that the reports name their inputs by
repository path; it must not exist. It needs the PDK of `flow/pdk.env`, the
pinned `klt`, Icarus Verilog and OpenROAD.

For each view (`ss_125C_3v00`, `ff_n40C_3v60`):

1. `klt sta` exports SDF from the committed DEF and SPEF. OpenSTA disables the
   flip-flops' set and reset arcs by default and writes 0 for them, so the
   script `klt` generated is run a second time with those arcs enabled, and
   every other delay has to agree with the first export.
2. `postlayout_sdf.py` merges each cell arc to one entry, once with the largest
   values (`max`) and once with the smallest (`min`).
3. Through `klt functional-verification`: every arc of every instance is
   measured against the SDF (`postlayout_arcs_tb.py`), then the 500 vectors and
   the ten interface checks run at 40 ns, with `max` and with `min`.
4. The outputs' delays are measured, also on a run without delays.

Then two controls on the `ss_125C_3v00` `max` file: a clock the layout cannot
meet, and a copy of the netlist with one NAND2 turned into a NOR2.

This is a bounded-delay experiment. The merge of step 2 drops the dependence of
a delay on the input state and edge, so the runs do not show the transitions of
the extracted export, and signoff item 7 does not cite them.

Exits 0 only when every run and both controls behave.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

GATE_DIR = Path(__file__).resolve().parent
ROOT = GATE_DIR.parent.parent
sys.path[:0] = [str(ROOT / "flow"), str(GATE_DIR), str(GATE_DIR.parent)]

from run_prelayout import FlowError, load, pinned_klt, run_klt, use_pinned_pdk  # noqa: E402
from _repo_utils import (  # noqa: E402
    KltInvocationError,
    read_transcript,
    reexec_into_venv_if_needed,
    run_klt_functional_verification,
    sha256_of,
)
import postlayout_arcs  # noqa: E402
import postlayout_sdf  # noqa: E402
import postlayout_timing  # noqa: E402

VIEWS = ("ss_125C_3v00", "ff_n40C_3v60")
ROUTED = ROOT / "verification/records/place-and-route/artifacts/20261225-121815-f3160b0"
DEF, SPEF, NETLIST = (ROUTED / n for n in ("modexp.def", "modexp_route.spef", "modexp.v"))
STA = ROOT / "verification/records/signoff-sta/artifacts/20261225-142941-fdb66d4"
BUILD_ROOT = ROOT / "flow/build/post-layout"
# `main` replaces this with a new directory of its own under BUILD_ROOT, the only
# thing it ever deletes.
BUILD = BUILD_ROOT
CASES = 500
SEED = 20260807016
PERIOD_NS = postlayout_timing.DEFAULT_PERIOD_NS
CONTROL_PERIOD_NS = 20
CONTROL_CASES = 100
INTERFACE_TESTS = 10
ASYNC = re.compile(r"\(IOPATH (RN|SETN) ")
# The only entries `klt` may leave out: checks, which Icarus cannot enforce, and
# interconnect whose every value is 0.
ALLOWED_DROPS = {
    "timingcheck",
    "zero_delay_bus_port_source_interconnect",
    "zero_delay_internal_bus_net_interconnect",
}


def need(condition, message: str) -> None:
    if not condition:
        raise FlowError(message)


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def zipped(source: Path, target: Path) -> None:
    target.write_bytes(gzip.compress(source.read_bytes(), mtime=0))


def export_sdf(klt: str, view: str, out: Path) -> dict:
    """The export of one view: `klt sta`'s, then the one with set/reset arcs."""
    run_dir = BUILD / f"sta-{view}"
    run_dir.mkdir(parents=True)
    request = load(ROOT / "flow/sta-signoff.json")
    request["def"] = os.path.relpath(DEF, run_dir)
    request["spef"] = os.path.relpath(SPEF, run_dir)
    del request["constraints"]["report_ports"]
    del request["pdk"]["corners"]
    request["pdk"]["corner"] = view
    request.update(sdf=True, sdf_time_unit="1ns")
    path = run_dir / "request.json"
    path.write_text(json.dumps(request, indent=2) + "\n")
    shutil.copy(path, out / f"sta-{view}.request.json")
    response = run_klt(klt, "sta", path, out / f"sta-{view}.json")
    need(response["provenance"]["input"]["content_hash"] == sha256_of(DEF), "STA read another DEF")
    need(response["spef_content_hash"] == sha256_of(SPEF), "STA read another SPEF")

    work = run_dir / ".klt/sta"
    first = work / f"modexp.{view}.sdf"
    need(sha256_of(first) == response["sdf"]["content_hash"], "not the SDF klt reported")
    (script,) = work.glob("sta_*.tcl")
    # The second run is klt's script as generated, so its quoting holds: it
    # writes the same file, whose first content is kept here.
    zipped(first, out / f"modexp.{view}.klt.sdf.gz")
    klt_text = first.read_text()
    first.unlink()
    patched = work / "arcs.tcl"
    patched.write_text("set sta_preset_clear_arcs_enabled 1\n" + script.read_text())
    done = subprocess.run(
        ["openroad", "-no_splash", "-exit", str(patched)], cwd=ROOT, capture_output=True, text=True
    )
    need(done.returncode == 0 and first.is_file(), f"openroad:\n{done.stdout[-2000:]}")
    shutil.copy(patched, out / f"sta-{view}.arcs.tcl")
    zipped(first, out / f"modexp.{view}.arcs.sdf.gz")
    return {"klt": klt_text, "arcs": first.read_text()}


def account(exports: dict, netlist_text: str) -> dict:
    """What the export holds, and how the merged files relate to it."""
    klt, arcs = (postlayout_sdf.cell_arcs(exports[k]) for k in ("klt", "arcs"))
    need(klt.keys() == arcs.keys(), "the two exports name different arcs")
    other = added = 0.0
    zero_async = []
    spread = 0.0
    for key, entries in arcs.items():
        high = postlayout_sdf.merged(entries, max)
        low = postlayout_sdf.merged(entries, min)
        for hi, lo in zip(high, low):
            if hi != "()":
                spread = max(spread, float(hi.split(":")[1]) - float(lo.split(":")[1]))
        if key[1] in ("RN", "SETN"):
            if not any(float(v.split(":")[1]) > 0 for v in high if v != "()"):
                zero_async.append(key)
            continue
        for pick in (max, min):
            for a, b in zip(postlayout_sdf.merged(klt[key], pick), postlayout_sdf.merged(entries, pick)):
                need((a == "()") == (b == "()"), f"{key}: transitions differ between the exports")
                if a != "()":
                    other = max(other, *(abs(float(x) - float(y)) for x, y in zip(a.strip("()").split(":"), b.strip("()").split(":"))))
    need(other <= 0.0055, f"enabling set/reset arcs moved another delay by {other} ns")
    need(not zero_async, f"set/reset arcs still without delay: {zero_async}")

    wires = [l for l in exports["arcs"].splitlines() if "(INTERCONNECT " in l]
    nonzero = [l for l in wires if any(float(v) for t in re.findall(r"\(([\d.:-]+)\)", l) for v in t.split(":"))]
    checks = {}
    for kind in ("SETUP", "HOLD", "RECOVERY", "REMOVAL", "WIDTH", "PERIOD"):
        checks[kind] = len(re.findall(rf"\({kind} ", exports["arcs"]))

    in_netlist = {name: cell for cell, name, _ in postlayout_arcs.instances(netlist_text)}
    in_sdf = {key[0] for key in arcs}
    typed = {n: c for c, n in re.findall(r'\(CELLTYPE "gf180mcu_fd_sc_mcu9t5v0__(\w+)"\)\s*\(INSTANCE ([^\s)]+)\)', exports["arcs"])}
    need(in_sdf == in_netlist.keys(), f"instances differ: {sorted(in_sdf ^ in_netlist.keys())[:5]}")
    need(all(typed[n] == c for n, c in in_netlist.items()), "cell types differ between SDF and netlist")
    clamped = {
        variant: dict(zip(("values", "lowest_ns"), postlayout_sdf.negative_values(arcs, pick)))
        for variant, pick in (("max", max), ("min", min))
    }
    return {
        "negative_delays_written_as_zero": clamped,
        "netlist_instances": len(in_netlist),
        "sdf_instances": len(in_sdf),
        "instance_map": "identity: SDF instance names and cell types equal the netlist's",
        "cell_arcs": len(arcs),
        "iopath_entries": sum(map(len, arcs.values())),
        "set_reset_arcs": sum(1 for k in arcs if k[1] in ("RN", "SETN")),
        "largest_change_of_other_delays_from_enabling_set_reset_ns": round(other, 3),
        "largest_state_or_edge_spread_of_one_arc_ns": round(spread, 3),
        "interconnect_entries": len(wires),
        "interconnect_entries_nonzero": len(nonzero),
        "timing_checks_not_enforced": checks,
    }


def request_for(out: Path, module: str, sources: list[Path], top: str, sdf: Path | None) -> dict:
    request = {
        "schema": "klt.functional_verification.request/1",
        "engine": "icarus",
        "sources": [os.path.relpath(s, out) for s in sources],
        "hdl_toplevel": top,
        "testbench": {
            "module": module,
            "search_path": [os.path.relpath(p, out) for p in (GATE_DIR, GATE_DIR.parent)],
        },
        "options": {"timescale": ["1ns", "1ps"], "random_seed": SEED},
    }
    if sdf is None:
        request["options"]["defines"] = {"FUNCTIONAL": ""}
    else:
        request["options"]["sdf"] = {"file": os.path.relpath(sdf, out), "corner": "typ"}
    return request


def new_scratch() -> Path:
    """A scratch directory that no other invocation uses."""
    BUILD_ROOT.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="run-", dir=BUILD_ROOT))


def simulate(klt: str, out: Path, name: str, request: dict, env: dict | None = None) -> dict:
    """One run; its request, report and logs are kept in `out` under `name`."""
    path = out / f"{name}.request.json"
    path.write_text(json.dumps(request, indent=2) + "\n")
    run_dir = BUILD / "run" / name
    run_dir.mkdir(parents=True)
    report, stderr = run_klt_functional_verification(
        klt, path, run_dir,
        env={**os.environ, "POSTLAYOUT_PERIOD_NS": str(PERIOD_NS), **(env or {})},
    )
    (out / f"{name}.json").write_text(json.dumps(report, indent=2) + "\n")
    for log in ("test_icarus.log", "build_icarus.log"):
        if (run_dir / log).is_file():
            zipped(run_dir / log, out / f"{name}.{log}.gz")
    need("tests" in report, f"{name}: no verdict from klt: {json.dumps(report)[:1500]} {stderr[-1500:]}")
    print(f"{name}: {report['status']} {report['passed_count']}/{report['test_count']}", flush=True)
    return report


def git_ignored(path: Path) -> bool:
    """Whether git excludes `path`, a file in the repository."""
    done = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "--", rel(path)])
    need(done.returncode in (0, 1), f"git check-ignore failed on {path}")
    return done.returncode == 0


def require_annotated(name: str, report: dict, sdf: Path) -> dict:
    block = report["environment"]["sdf"]
    need(block["annotated"] is True, f"{name}: not annotated")
    # klt gives no path for a file git ignores, wherever it is.
    path = None if git_ignored(sdf) else rel(sdf)
    need(block["file"]["path"] == path and block["file"]["sha256"] == sha256_of(sdf),
         f"{name}: another SDF: {block['file']}")
    dropped = {k: v["count"] for k, v in block.get("dropped", {}).items()}
    need(set(dropped) <= ALLOWED_DROPS, f"{name}: delays were left out: {dropped}")
    return dropped


def require_pass(name: str, report: dict, tests: int) -> None:
    need(
        report["status"] == "pass" and report["passed_count"] == report["test_count"] == tests
        and report["failed_count"] == report["skipped_count"] == 0,
        f"{name}: not {tests} passes",
    )


def vectors(klt, out, name, netlist, cells, sdf, *, cases=CASES, period=PERIOD_NS):
    transcript = out / f"{name}.jsonl"
    report = simulate(
        klt, out, name,
        request_for(out, "postlayout_vectors_tb", [netlist, *cells], "modexp", sdf),
        {
            "CROSS_CHECK_SEED": str(SEED),
            "CROSS_CHECK_CASES": str(cases),
            "CROSS_CHECK_TRANSCRIPT": str(transcript),
            "POSTLAYOUT_PERIOD_NS": str(period),
        },
    )
    seen = read_transcript(transcript) if transcript.is_file() else None
    if transcript.is_file():
        zipped(transcript, out / f"{name}.jsonl.gz")
        transcript.unlink()
    return report, seen


def different_delays(expected: dict, measured: dict) -> dict:
    """Arcs with a measured delay that is not the SDF's, in whole ps (one tick)."""
    return {
        k: (expected[k], v) for k, v in measured.items()
        if k in expected and any(round(x * 1000) != round(expected[k] * 1000) for x in v)
    }


def check_arcs(klt, out, view, variant, sdf_text, netlist_text, cells) -> dict:
    name = f"arcs-{view}-{variant}"
    work = BUILD / name
    work.mkdir()
    outputs: dict[str, set] = {}
    for instance, _, pin in postlayout_sdf.cell_arcs(sdf_text):
        outputs.setdefault(instance, set()).add(pin)
    module, table = postlayout_arcs.harness(netlist_text, outputs)
    (work / "modexp_arcs.v").write_text(module)
    (work / "table.json").write_text(json.dumps(table))
    sdf = work / "arcs.sdf"
    sdf.write_text(postlayout_arcs.without_interconnect(sdf_text))
    measured_path = work / "measured.json"
    report = simulate(
        klt, out, name,
        request_for(out, "postlayout_arcs_tb", [work / "modexp_arcs.v", *cells], "modexp_arcs", sdf),
        {"POSTLAYOUT_ARCS_TABLE": str(work / "table.json"), "POSTLAYOUT_ARCS_OUT": str(measured_path)},
    )
    require_pass(name, report, 1)
    require_annotated(name, report, sdf)
    measured = json.loads(measured_path.read_text())
    zipped(measured_path, out / f"{name}.measured.json.gz")

    expected = {}
    for (instance, source, target), entries in postlayout_sdf.cell_arcs(sdf_text).items():
        rise, fall = postlayout_sdf.merged(entries, max)
        for edge, value in (("rise", rise), ("fall", fall)):
            if value != "()":
                expected[f"{instance} {source}>{target} {edge}"] = float(value.split(":")[1])
    missing = sorted(set(expected) - set(measured))
    extra = sorted(set(measured) - set(expected))
    wrong = different_delays(expected, measured)
    result = {
        "sdf_delays": len(expected),
        "measured_equal": len(expected) - len(missing) - len(wrong),
        "not_exercised": missing,
        "unexpected": extra,
        "different": wrong,
    }
    (out / f"{name}.result.json").write_text(json.dumps(result, indent=2) + "\n")
    need(not (missing or extra or wrong),
         f"{name}: {len(missing)} not exercised, {len(extra)} unexpected, {len(wrong)} different, "
         f"e.g. {missing[:3]} {extra[:3]} {list(wrong.items())[:3]}")
    return {k: result[k] for k in ("sdf_delays", "measured_equal")}


def check_offsets(view: str) -> dict:
    """The bench's offsets against the STA record's port figures of `view`."""
    offsets = postlayout_timing.offsets(PERIOD_NS)
    drive, release, sample = (offsets[k] for k in ("drive_ns", "reset_release_ns", "sample_ns"))
    ports = load(STA / "signoff.table.json")["views"][view]["ports"]
    value = {k: v["value_ns"] for k, v in ports.items()}
    margins = {
        "drive_after_input_hold_ns": drive - value["input_hold"],
        "drive_before_input_setup_ns": PERIOD_NS - value["input_setup"] - drive,
        "release_after_removal_ns": release - value["removal"],
        "release_before_recovery_ns": PERIOD_NS - value["recovery"] - release,
        "sample_after_clock_to_output_ns": sample - value["clock_to_output_latest"],
        "sample_before_next_change_ns": PERIOD_NS + value["clock_to_output_earliest"] - sample,
    }
    need(all(m > 0 for m in margins.values()), f"{view}: an offset misses the STA figure: {margins}")
    return {
        "period_ns": PERIOD_NS, **offsets, "reset_settle_ns": postlayout_timing.RESET_SETTLE_NS,
        "sta_ns": value, "margins_ns": {k: round(v, 3) for k, v in margins.items()},
    }


def probe(klt, out, name, cells, sdf) -> dict:
    result = out / f"{name}.measured.json"
    report = simulate(
        klt, out, name, request_for(out, "postlayout_probe_tb", [NETLIST, *cells], "modexp", sdf),
        {"POSTLAYOUT_PROBE": str(result)},
    )
    # The bench may fail after writing its measurements: they count on a pass only.
    require_pass(name, report, 1)
    if sdf is not None:
        require_annotated(name, report, sdf)
    need(result.is_file(), f"{name}: no measurements")
    return load(result)


def require_delayed(name: str, measured: dict) -> None:
    """An annotated run's outputs move after their cause, unlike a zero-delay run's."""
    need(
        measured["clock_to_output_ns"]["min"] > 0 and measured["reset_to_result_ns"]["first"] > 0,
        f"{name}: an output moved without delay: {measured}",
    )


def check_view(klt, out, view, netlist_text, cells) -> dict:
    exports = export_sdf(klt, view, out)
    result = {"export": account(exports, netlist_text), "offsets": check_offsets(view)}
    for variant, pick in (("max", max), ("min", min)):
        text = postlayout_sdf.merge_iopaths(exports["arcs"], pick)
        sdf = out / f"modexp.{view}.{variant}.sdf"
        sdf.write_text(text)
        entry = result[variant] = {"sdf_sha256": sha256_of(sdf)}
        entry["arcs"] = check_arcs(klt, out, view, variant, text, netlist_text, cells)

        name = f"vectors-{view}-{variant}"
        report, seen = vectors(klt, out, name, NETLIST, cells, sdf)
        entry["dropped"] = require_annotated(name, report, sdf)
        require_pass(name, report, 1)
        need(seen and seen["total"] == CASES and not seen["mismatches"], f"{name}: {seen}")
        entry["vectors"] = f"{seen['total'] - seen['mismatches']}/{CASES}"

        name = f"interface-{view}-{variant}"
        report = simulate(
            klt, out, name,
            request_for(out, "postlayout_interface_tb", [NETLIST, *cells], "modexp", sdf),
        )
        require_annotated(name, report, sdf)
        require_pass(name, report, INTERFACE_TESTS)
        entry["interface"] = f"{report['passed_count']}/{INTERFACE_TESTS}, 0 skipped"

        measured = entry["probe"] = probe(klt, out, f"probe-{view}-{variant}", cells, sdf)
        require_delayed(f"probe-{view}-{variant}", measured)
        if variant == "max":
            sta = result["offsets"]["sta_ns"]
            clock = measured["clock_to_output_ns"]
            need(clock["min"] >= sta["clock_to_output_earliest"] - 0.01
                 and clock["max"] <= sta["clock_to_output_latest"] + 0.01,
                 f"{view}: measured {clock} is outside STA's clock-to-output")
    return result


def controls(klt, out, netlist_text, cells) -> dict:
    view = VIEWS[0]
    sdf = out / f"modexp.{view}.max.sdf"

    report, seen = vectors(
        klt, out, "control-period", NETLIST, cells, sdf, cases=CONTROL_CASES, period=CONTROL_PERIOD_NS
    )
    require_annotated("control-period", report, sdf)
    need(report["status"] == "fail", "the short-period control passed")
    period = {
        "period_ns": CONTROL_PERIOD_NS,
        "status": report["status"],
        "cases_run": seen["total"] if seen else 0,
        "mismatches": seen["mismatches"] if seen else None,
        "first_mismatches": seen["examples"][:3] if seen else None,
        "failures": [t for t in report["tests"] if t["status"] != "passed"],
    }
    need(period["mismatches"], f"the short period gave no wrong result: {period}")

    # A gate change keeps every pin and net. Icarus checks the cell type, so the
    # SDF copy renames that one instance's type and keeps all its delays.
    before, cell, after = netlist_text.partition("gf180mcu_fd_sc_mcu9t5v0__nand2_1 ")
    need(cell, "no nand2_1 in the netlist")
    instance = after.split(maxsplit=1)[0]
    bad = out / "control-fault.modexp.v"
    bad.write_text(before + cell.replace("nand2", "nor2") + after)
    old = f'(CELLTYPE "{cell.strip()}")\n  (INSTANCE {instance})'
    text = sdf.read_text()
    need(text.count(old) == 1, f"no single SDF cell for {instance}")
    bad_sdf = out / "control-fault.sdf"
    bad_sdf.write_text(text.replace(old, old.replace("__nand2_1", "__nor2_1")))
    report, seen = vectors(klt, out, "control-fault", bad, cells, bad_sdf, cases=CONTROL_CASES)
    require_annotated("control-fault", report, bad_sdf)
    fault = {
        "fault": f"nand2_1 instance {instance} replaced by nor2_1 in a copy of the netlist",
        "status": report["status"],
        "cases_run": seen["total"] if seen else 0,
        "mismatches": seen["mismatches"] if seen else None,
        "first_mismatches": seen["examples"][:3] if seen else None,
    }
    need(report["status"] == "fail" and fault["mismatches"], f"the seeded fault was not caught: {fault}")
    return {"view": view, "variant": "max", "short_period": period, "seeded_fault": fault}


def write_checksums(out: Path) -> None:
    """Checksums of the evidence files in `out`, which may hold the scratch directory."""
    (out / "sha256sums.txt").write_text("".join(
        f"{sha256_of(p, prefix=False)}  {p.name}\n"
        for p in sorted(out.iterdir()) if p.is_file() and p.name != "sha256sums.txt"
    ))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True, help="evidence directory, inside the repository")
    out = parser.parse_args().out.resolve()
    use_pinned_pdk()
    klt = pinned_klt()
    need(ROOT in out.parents, "--out has to be inside the repository")
    out.mkdir(parents=True)
    global BUILD
    BUILD = new_scratch()

    recorded = load(STA / "summary.json")["inputs"]
    inputs = {rel(p): sha256_of(p, prefix=False) for p in (DEF, SPEF, NETLIST)}
    need(all(recorded[k] == v for k, v in inputs.items()), "not the files the STA record timed")

    library = Path(os.environ["PDK_ROOT"]) / os.environ["PDK"] / "libs.ref/gf180mcu_fd_sc_mcu9t5v0/verilog"
    cells = [BUILD / "cells" / n for n in ("primitives.v", "gf180mcu_fd_sc_mcu9t5v0.v")]
    cells[0].parent.mkdir()
    shutil.copy(library / cells[0].name, cells[0])
    fixed, pairs = postlayout_sdf.fix_cell_models((library / cells[1].name).read_text())
    cells[1].write_text(fixed)

    netlist_text = NETLIST.read_text()
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {v: pool.submit(check_view, klt, out, v, netlist_text, cells) for v in VIEWS}
        views = {v: j.result() for v, j in jobs.items()}

    zero = probe(klt, out, "probe-zero-delay", cells, None)
    need(zero["clock_to_output_ns"]["max"] == 0 and zero["reset_to_result_ns"]["last"] == 0,
         f"the run without delays moved later than its edges: {zero}")

    summary = {
        "klt": subprocess.run([klt, "--version"], capture_output=True, text=True).stdout.strip(),
        "klt_git_commit": load(ROOT / "layout/toolchain.json")["klt_last_verified_commit"],
        "iverilog": subprocess.run(["iverilog", "-V"], capture_output=True, text=True).stdout.splitlines()[0],
        "openroad": load(out / f"sta-{VIEWS[0]}.json")["engine_version"],
        "cocotb": __import__("importlib.metadata").metadata.version("cocotb"),
        "python": platform.python_version(),
        "pdk": f"{os.environ['PDK']}, open_pdks {os.environ['OPEN_PDKS_REV']}",
        "inputs": inputs,
        "cell_models": {
            "pdk": {p.name: sha256_of(library / p.name, prefix=False) for p in cells},
            "simulated": {p.name: sha256_of(p, prefix=False) for p in cells},
            "ifnone_edge_pairs_rewritten": pairs,
        },
        "seed": SEED,
        "views": views,
        "zero_delay_probe": zero,
        "controls": controls(klt, out, netlist_text, cells),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    write_checksums(out)
    # A failed run keeps its scratch directory for inspection.
    shutil.rmtree(BUILD)
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    reexec_into_venv_if_needed(Path(__file__), "POSTLAYOUT_CHECK_NO_REEXEC")
    try:
        raise SystemExit(main())
    except (FlowError, KltInvocationError) as exc:
        raise SystemExit(f"FATAL: {exc}")
