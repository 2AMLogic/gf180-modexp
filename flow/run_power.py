#!/usr/bin/env python3
"""Estimate the power of the committed routed layout from simulated activity.

    python3 flow/run_power.py     # one process at a time; many minutes
    python3 flow/run_power.py --parasitics-only   # the SPEF coverage check alone

Simulates the as-built netlist with the PDK's cell models (zero delay) in three
cases, writes a VCD of each capture window, and runs OpenROAD `report_power` on
the committed DEF and SPEF at the five views, at 40 ns and, with the activity
captured again, at 80 ns. Needs Icarus Verilog, `openroad` and the pinned PDK.
It does not use klt: `klt sta` takes no VCD at the pin.

Controls, all of which have to behave:

- the densities OpenSTA reports for the port bits equal a count made here from
  the VCD (`read_vcd` misreads a shortened vector value, so it gets the VCD
  with every value padded; the unpadded one is run too and has to disagree);
- an 80 ns analysis of the 40 ns VCD leaves the logic's dynamic power as it
  was, so it is not a frequency scaling;
- a wrong VCD scope leaves pins unannotated;
- a SPEF holding only the supply nets is rejected.

Every accepted analysis also needs parasitics on every driver that has a load.

Files to keep land in `flow/build/power/evidence/`, and those of
`--parasitics-only` in `flow/build/power-parasitics/evidence/`. Exits non-zero if a tool or
the PDK is not the pinned one, a result differs from `pow`, or a check fails.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import random
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

from run_prelayout import FLOW, ROOT, FlowError, load, use_pinned_pdk  # adds verification/ to sys.path
from _repo_utils import sha256_of
from power_report import (
    Unreadable,
    activities,
    annotation,
    check_results,
    pad_vectors,
    parasitic_coverage,
    power_table,
    supply_only_spef,
    tcl_word,
    vcd_port_transitions,
)

BUILD = FLOW / "build" / "power"
EVIDENCE = BUILD / "evidence"
# `--parasitics-only` cleans its own directory, never the full run's evidence.
PARASITICS_BUILD = FLOW / "build" / "power-parasitics"
ARTIFACTS = ROOT / "verification" / "records" / "place-and-route" / "artifacts" / "20261225-121815-f3160b0"
NETLIST, DEF, SPEF = (ARTIFACTS / n for n in ("modexp.v", "modexp.def", "modexp_route.spef"))
TESTBENCH = ROOT / "verification" / "power" / "modexp_activity_tb.v"
OPENROAD_VERSION = "26Q3-1510-g6cb3f2b704"  # the place-and-route record's
CELLS = "gf180mcu_fd_sc_mcu9t5v0"

PERIODS_NS = (40, 80)
IDLE_CYCLES = 1000
# case -> (seed, exponentiations in the window, exponent or None for random)
OPERATIONS = {"random": (20261229001, 64, None), "max": (20261229002, 16, 0xFFFF)}
CASES = ("idle", *OPERATIONS)


def vectors_of(case: str) -> list[tuple[int, int, int]]:
    """One warm-up vector, then the ones in the window."""
    seed, count, exponent = OPERATIONS[case]
    rng = random.Random(seed)
    vectors = []
    for _ in range(count + 1):
        mod = rng.randint(2, 0xFFFF)
        base = rng.randint(0, mod - 1)
        exp = rng.randint(0, 0xFFFF) if exponent is None else exponent
        vectors.append((base, exp, mod))
    return vectors


def run(args: list[str], **kwargs) -> str:
    done = subprocess.run(args, capture_output=True, text=True, cwd=ROOT, **kwargs)
    if done.returncode != 0:
        raise FlowError(f"{args[0]} exited {done.returncode}:\n{done.stdout[-3000:]}{done.stderr[-3000:]}")
    return done.stdout + done.stderr


def cell_dir() -> Path:
    return Path(os.environ["PDK_ROOT"]) / os.environ["PDK"] / "libs.ref" / CELLS


def compile_testbench(period: int) -> Path:
    out = BUILD / f"activity-{period}ns.vvp"
    models = cell_dir() / "verilog"
    run([
        "iverilog", "-g2012", f"-Pactivity_tb.PERIOD_NS={period}", "-s", "activity_tb", "-o", str(out),
        str(TESTBENCH), str(NETLIST), str(models / "primitives.v"), str(models / f"{CELLS}.v"),
    ])
    return out


def capture(simulation: Path, case: str, period: int) -> dict:
    """Simulate one case and check every result it produced."""
    stem = f"{case}-{period}ns"
    vcd, out = BUILD / f"{stem}.vcd", BUILD / f"{stem}.out"
    args = ["vvp", "-n", str(simulation), f"+vcd={vcd}", f"+out={out}"]
    if case == "idle":
        args.append(f"+idle={IDLE_CYCLES}")
    else:
        vectors = vectors_of(case)
        path = EVIDENCE / f"vectors-{case}.hex"
        path.write_text("".join(f"{b:04x} {e:04x} {m:04x}\n" for b, e, m in vectors))
        args.append(f"+vectors={path}")
    log = run(args)
    if "FATAL" in log:
        raise FlowError(f"{stem}: {log}")
    lines = out.read_text().splitlines()
    if case == "idle":
        if lines != ["0 0"]:
            raise FlowError(f"idle: result and done count are {lines}, not zero")
        cycles, warmup = IDLE_CYCLES, 0
        operations = 0
    else:
        # The testbench writes only the window's results; the warm-up's is not read.
        taken = check_results(vectors[1:], lines)
        cycles, operations, warmup = sum(taken), len(taken), 1
        shutil.copy(out, EVIDENCE / f"results-{stem}.txt")
    with vcd.open() as handle:
        transitions, span_ps = vcd_port_transitions(handle)
    if span_ps != cycles * period * 1000:
        raise FlowError(f"{stem}: the VCD spans {span_ps} ps, not {cycles} cycles")
    if transitions["clk"] != 2 * cycles:
        raise FlowError(f"{stem}: clk has {transitions['clk']} transitions in {cycles} cycles")
    body = vcd.read_text().partition("$enddefinitions")[2]  # the header holds the date
    padded = BUILD / f"{stem}.padded.vcd"
    with vcd.open() as source, padded.open("w") as target:
        target.writelines(pad_vectors(source))
    return {
        "period_ns": period, "cycles": cycles, "window_ns": cycles * period,
        "exponentiations": operations, "warmup_exponentiations": warmup,
        "seed": OPERATIONS[case][0] if case != "idle" else None,
        "vcd_sha256_after_header": hashlib.sha256(body.encode()).hexdigest(),
        "vcd": padded, "unpadded_vcd": vcd, "transitions": transitions,
    }


DUMP = """
set pins [concat [get_ports *] [get_pins -hierarchical *]]
foreach pin $pins {
    if {![catch {get_property $pin activity} a]} { puts "ACT [get_full_name $pin] $a" }
}
"""


CONNECTIONS = """
set block [ord::get_db_block]
# A supply net has thousands of pins: list each net's once, not once per pin.
array set pins_on {}
foreach term [concat [$block getBTerms] [$block getITerms]] {
    set net [$term getNet]
    set others 0
    if {$net ne "NULL"} {
        if {![info exists pins_on($net)]} {
            set pins_on($net) [expr {[llength [$net getBTerms]] + [llength [$net getITerms]]}]
        }
        set others [expr {$pins_on($net) - 1}]
    }
    puts "CONN [$term getName] $others"
}
"""


def analyse(
    name: str, view: str, period: int, vcd: Path | None, *,
    scope: str = "activity_tb/dut", dump: bool = False, spef: Path = SPEF,
) -> str:
    """One OpenROAD process: one view, one period, one VCD.

    Fails when the SPEF leaves a driver that has a load without parasitics.
    """
    cells = cell_dir()
    script = BUILD / f"{name}.tcl"
    power = "" if vcd is None else f"""read_vcd -scope {tcl_word(scope)} {tcl_word(vcd)}
report_activity_annotation
report_power -digits 6
{DUMP if dump else ""}"""
    script.write_text(f"""read_liberty {tcl_word(cells / "lib" / f"{CELLS}__{view}.lib")}
read_lef {tcl_word(cells / "techlef" / f"{CELLS}__nom.tlef")}
read_lef {tcl_word(cells / "lef" / f"{CELLS}.lef")}
read_def {tcl_word(DEF)}
create_clock -name clk -period {period} [get_ports clk]
set_propagated_clock [get_clocks clk]
set_input_delay 0 -clock clk [all_inputs -no_clocks]
set_output_delay 0 -clock clk [all_outputs]
read_spef {tcl_word(spef)}
puts "=== REPORT {name}"
report_parasitic_annotation -report_unannotated
{CONNECTIONS}{power}""")
    log = run(["openroad", "-no_splash", "-no_init", "-exit", script.relative_to(ROOT).as_posix()])
    _, marker, report = log.partition(f"=== REPORT {name}\n")
    if not marker or "\nError" in report:
        raise FlowError(f"{name}: OpenROAD gave no report:\n{log[-3000:]}")
    try:
        parasitic_coverage(report)
    except Unreadable as exc:
        raise Unreadable(f"{name}: {exc}") from None
    return report


def keep(name: str, report: str) -> None:
    """Keep the report without the per-pin lines."""
    kept = [line for line in report.splitlines() if not line.startswith(("ACT ", "CONN "))]
    (EVIDENCE / "reports" / f"{name}.txt").write_text("\n".join(kept) + "\n")


def activity_use(name: str, report: str, captured: dict) -> dict:
    """Where each pin's activity came from, with the port bits counted here."""
    pins = activities(report)
    counts = annotation(report)
    span_s = captured["window_ns"] * 1e-9
    compared = 0
    for port, transitions in captured["transitions"].items():
        if port not in pins:
            continue  # nets of the top scope that are not ports
        density, _, origin = pins[port]
        expected = transitions / span_s
        if abs(density - expected) > 1e-4 * expected + 1e-6:
            raise FlowError(f"{name} {port} ({origin}): OpenSTA {density}/s, counted {expected}/s")
        compared += 1
    if compared != 68:
        raise FlowError(f"{name}: compared {compared} port bits, not 68")
    # Clock-network pins take the SDC clock, not the VCD. It has to be the clock
    # that was simulated.
    edges = 2 / (captured["period_ns"] * 1e-9)
    for pin, (density, duty, origin) in pins.items():
        if origin == "clock" and (abs(density - edges) > 1e-4 * edges or abs(duty - 0.5) > 1e-3):
            raise FlowError(f"{name} {pin}: clock activity {density}/s at duty {duty}, not {edges}/s")
    supplies = sorted(pin for pin, (_, _, origin) in pins.items() if origin == "unknown")
    if supplies != ["VDD", "VSS"]:
        raise FlowError(f"{name}: pins with no activity origin: {supplies}")
    origins = Counter(origin for _, _, origin in pins.values())
    if set(origins) != {"vcd", "clock", "unknown"} or origins["vcd"] + origins["clock"] != counts["vcd"]:
        raise FlowError(f"{name}: activity origins {dict(origins)} do not add up to {counts}")
    return {
        "share_of_pins_from_vcd": origins["vcd"] / (origins["vcd"] + origins["clock"]),
        "annotation": counts,
        "pins_by_activity_origin": dict(origins),
        "port_bits_checked_against_vcd": compared,
    }


def dynamic(row: dict) -> float:
    return row["internal"] + row["switching"]


def tables(results: dict, views: list[str]) -> str:
    lines = [
        "Power in mW (internal / switching / leakage / total).",
        "",
        "| Case | Period | View | Clock tree | Registers | Logic | Total |",
        "|---|---|---|---|---|---|---|",
    ]
    for case in CASES:
        for period in PERIODS_NS:
            for view in views:
                row = results["power_w"][case][str(period)][view]
                cells = [
                    " / ".join(f"{row[g][p] * 1e3:.4g}" for p in ("internal", "switching", "leakage", "total"))
                    for g in ("clock_tree", "registers", "logic", "total")
                ]
                lines.append(f"| {case} | {period} ns | `{view}` | " + " | ".join(cells) + " |")
    lines += [
        "",
        "| View | Random total, 40 ns | Cycles per exponentiation | Energy per exponentiation |",
        "|---|---|---|---|",
    ]
    for view, e in results["energy_random_40ns"].items():
        lines.append(f"| `{view}` | {e['power_w'] * 1e3:.4f} mW | {e['mean_cycles']} | {e['energy_j'] * 1e9:.3f} nJ |")
    lines += [
        "",
        "| View | Idle / random total | Idle / random logic dynamic | 80/40 ns dynamic (idle, random, max) "
        "| 80/40 ns leakage (idle, random, max) |",
        "|---|---|---|---|---|",
    ]
    for view in views:
        r = results["ratios"][view]
        lines.append(
            f"| `{view}` | {r['idle_over_random_total']:.3f} | {r['idle_over_random_logic_dynamic']:.4f} | "
            + ", ".join(f"{r['dynamic_80_over_40'][c]:.4f}" for c in CASES) + " | "
            + ", ".join(f"{r['leakage_80_over_40'][c]:.4f}" for c in CASES) + " |"
        )
    return "\n".join(lines) + "\n"


def supply_only_control(view: str, vcd: Path | None) -> str:
    """The error that rejects a SPEF holding only the supply nets."""
    supply = BUILD / "supply-only.spef"
    supply.write_text(supply_only_spef(SPEF.read_text()))
    try:
        analyse("control-supply-only-spef", view, 40, vcd, spef=supply)
    except Unreadable as exc:
        return str(exc)
    raise FlowError("a SPEF with only the supply nets was accepted")


def check_parasitics(views: list[str]) -> int:
    """The SPEF coverage at every view and its control, with no activity."""
    result = {
        "parasitics": {view: parasitic_coverage(analyse(f"parasitics-{view}", view, 40, None)) for view in views},
        "control_supply_only_spef": {"rejected_with": supply_only_control(views[0], None)},
        "inputs": {
            p.relative_to(ROOT).as_posix(): sha256_of(p, prefix=False)
            for p in (NETLIST, DEF, SPEF, FLOW / "run_power.py", FLOW / "power_report.py")
        },
    }
    text = json.dumps(result, indent=2) + "\n"
    (EVIDENCE / "parasitics.json").write_text(text)
    print(text)
    return 0


def main(argv: list[str]) -> int:
    global BUILD, EVIDENCE
    if argv not in ([], ["--parasitics-only"]):
        raise FlowError(f"unknown arguments: {argv}")
    use_pinned_pdk()
    openroad = run(["openroad", "-version"]).split()[0]
    if openroad != OPENROAD_VERSION:
        raise FlowError(f"openroad is {openroad}, not {OPENROAD_VERSION}")
    views = load(FLOW / "sta-signoff.json")["pdk"]["corners"]
    if argv:
        BUILD, EVIDENCE = PARASITICS_BUILD, PARASITICS_BUILD / "evidence"
    shutil.rmtree(BUILD, ignore_errors=True)
    (EVIDENCE / "reports").mkdir(parents=True)
    if argv:
        return check_parasitics(views)

    captures, power, use, coverage = {}, {}, {}, {}
    for period in PERIODS_NS:
        simulation = compile_testbench(period)
        for case in CASES:
            captured = captures[case, period] = capture(simulation, case, period)
            for view in views:
                name = f"{case}-{period}ns-{view}"
                first = view == views[0]
                report = analyse(name, view, period, captured["vcd"], dump=first)
                keep(name, report)
                if annotation(report)["unannotated"]:
                    raise FlowError(f"{name}: unannotated pins")
                coverage[name] = parasitic_coverage(report)
                if first:
                    use[f"{case}-{period}ns"] = activity_use(name, report, captured)
                power.setdefault(case, {}).setdefault(str(period), {})[view] = power_table(report)
                print(name, f"{power[case][str(period)][view]['total']['total'] * 1e3:.4f} mW", flush=True)

    # Controls.
    vcd = captures["random", 40]["vcd"]
    report = analyse("control-sdc-period-only", views[0], 80, vcd)
    keep("control-sdc-period-only", report)
    only_sdc = power_table(report)
    base = power["random"]["40"][views[0]]
    logic_ratio = dynamic(only_sdc["logic"]) / dynamic(base["logic"])
    if abs(logic_ratio - 1) > 0.001:
        raise FlowError(f"changing only the SDC period scaled the logic by {logic_ratio}")
    report = analyse("control-wrong-scope", views[0], 40, vcd, scope="activity_tb")
    keep("control-wrong-scope", report)
    wrong = annotation(report)
    if not wrong["unannotated"]:
        raise FlowError("a wrong VCD scope still annotated every pin")

    report = analyse("control-unpadded-vcd", views[0], 40, captures["random", 40]["unpadded_vcd"], dump=True)
    keep("control-unpadded-vcd", report)
    unpadded = power_table(report)
    try:
        activity_use("control-unpadded-vcd", report, captures["random", 40])
    except FlowError as exc:
        misread = str(exc)
    else:
        raise FlowError("the unpadded VCD was read correctly: the padding can go")

    rejected = supply_only_control(views[0], vcd)

    ratios = {}
    for view in views:
        idle, busy = power["idle"]["40"][view], power["random"]["40"][view]
        ratios[view] = {
            "idle_over_random_total": idle["total"]["total"] / busy["total"]["total"],
            "idle_over_random_logic_dynamic": dynamic(idle["logic"]) / dynamic(busy["logic"]),
            "dynamic_80_over_40": {
                c: dynamic(power[c]["80"][view]["total"]) / dynamic(power[c]["40"][view]["total"]) for c in CASES
            },
            "leakage_80_over_40": {
                c: power[c]["80"][view]["total"]["leakage"] / power[c]["40"][view]["total"]["leakage"]
                for c in CASES
            },
        }
        if ratios[view]["idle_over_random_total"] >= 1:
            raise FlowError(f"{view}: idle is not below the random case")

    random40 = captures["random", 40]
    mean_cycles = random40["cycles"] / random40["exponentiations"]
    energy = {
        view: {
            "power_w": power["random"]["40"][view]["total"]["total"],
            "mean_cycles": mean_cycles,
            "period_ns": 40,
            "energy_j": power["random"]["40"][view]["total"]["total"] * mean_cycles * 40e-9,
        }
        for view in views
    }
    results = {
        "kind": "simulated estimate",
        "tools": {
            "openroad": openroad,
            "iverilog": run(["iverilog", "-V"]).splitlines()[0],
            "python": platform.python_version(),
            "pdk": f"{os.environ['PDK']}, open_pdks {os.environ['OPEN_PDKS_REV']}",
        },
        "inputs": {
            p.relative_to(ROOT).as_posix(): sha256_of(p, prefix=False)
            for p in (
                NETLIST, DEF, SPEF, TESTBENCH, FLOW / "run_power.py", FLOW / "power_report.py",
                FLOW / "sta-signoff.json", FLOW / "pdk.env",
            )
        },
        "pdk_files": {
            p.relative_to(cell_dir()).as_posix(): sha256_of(p, prefix=False)
            for p in [cell_dir() / "lib" / f"{CELLS}__{v}.lib" for v in views]
            + [cell_dir() / "verilog" / f"{CELLS}.v", cell_dir() / "verilog" / "primitives.v",
               cell_dir() / "lef" / f"{CELLS}.lef", cell_dir() / "techlef" / f"{CELLS}__nom.tlef"]
        },
        "captures": {
            f"{case}-{period}ns": {k: v for k, v in c.items() if k not in ("vcd", "unpadded_vcd", "transitions")}
            for (case, period), c in captures.items()
        },
        "activity": use,
        "parasitics": coverage,
        "power_w": power,
        "energy_random_40ns": energy,
        "ratios": ratios,
        "control_sdc_period_only": {"logic_dynamic_ratio": logic_ratio, "power_w": only_sdc},
        "control_wrong_scope": wrong,
        "control_supply_only_spef": {"rejected_with": rejected},
        "control_unpadded_vcd": {"first_disagreement": misread, "power_w": unpadded},
    }
    (EVIDENCE / "summary.json").write_text(json.dumps(results, indent=2) + "\n")
    (EVIDENCE / "tables.md").write_text(tables(results, views))
    print(tables(results, views))
    print(json.dumps(use, indent=1))
    print(f"Evidence: {EVIDENCE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except (FlowError, Unreadable) as exc:
        raise SystemExit(f"FATAL: {exc}")
