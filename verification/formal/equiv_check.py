#!/usr/bin/env python3
"""Prove the committed mapped GF180 `modexp` netlist equivalent to the pinned RTL.

    python3 verification/formal/equiv_check.py

Needs Yosys on `PATH` and the PDK that `flow/pdk.env` pins. A missing tool or
input is an error, never a skip.

Method. Both designs are flattened and every flip-flop is cut: its output
becomes a free input, and its data, clock and reset pins become outputs. Yosys
`sat` then proves one point at a time about the two combinational circuits.
The relation between them is: every register other than `state` holds the same
value, the RTL `state` is one of the six `S_*` codes, and the netlist `state`
is the one-hot code `state-map.json` gives for it. The points are

* wiring: every flip-flop's clock is `clk` and its asynchronous reset `rst_n`;
* reset: the reset values satisfy the relation;
* step: from any pair of register values satisfying the relation, under any
  inputs, the next values satisfy it again;
* outputs: `done` and every bit of `result` are equal.

Reset and step are an induction, so the relation, the state invariant included,
holds in every state reachable from reset and the outputs agree there. The map
is only a hypothesis: a wrong one leaves points unproven. Nothing is claimed
before the first reset, about delays, or about X propagation. A step point's
counterexample starts from a state that satisfies the relation and need not be
reachable, so `not_equivalent` means the induction has a counterexample.

The run also repeats the proof on two faults and one deadline that must not
pass (`--no-controls` skips them). Exit: 0 equivalent and every control as
expected, 1 not equivalent or a control misbehaved, 4 inconclusive, 2 the
check could not run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RTL = ROOT / "rtl" / "modexp.v"
ARTIFACTS = ROOT / "verification/records/synthesis-baseline/artifacts/20261223-082806-7495a2d"
NETLIST = ARTIFACTS / "modexp-40ns.v"
SYNTH_REPORT = ARTIFACTS / "synthesize-modexp.json"
STATE_MAP = Path(__file__).resolve().parent / "state-map.json"
CELLS = "gf180mcu_fd_sc_mcu9t5v0"
LIBERTY_VIEW = f"{CELLS}__tt_025C_3v30.lib"
WIDTH = 16

# Every register of the RTL with its width at WIDTH=16. A flip-flop of either
# design that is not exactly one bit of one of these stops the check.
REGISTERS = {
    "state": 3, "mm_phase": 1, "base_r": WIDTH, "exp_r": WIDTH, "mod_r": WIDTH,
    "outer": 5, "mm_a": WIDTH, "mm_b": WIDTH, "mm_p": WIDTH, "j": 5,
    "done": 1, "result": WIDTH,
}
INPUTS = {"clk": 1, "rst_n": 1, "start": 1, "base_in": WIDTH, "exp_in": WIDTH, "mod_in": WIDTH}
OUTPUTS = {"done": 1, "result": WIDTH}
# Posedge clock, active-low asynchronous reset, to the value given. Any other
# storage cell (a latch, a negedge or enabled flip-flop) stops the check.
FLIPFLOPS = {"$_DFF_PN0_": 0, "$_DFF_PN1_": 1}

EXIT = {"equivalent": 0, "not_equivalent": 1, "inconclusive": 4}


class CheckError(Exception):
    """The check could not run. This is not a verdict about the netlist."""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pinned_rtl_sha256() -> str:
    lock = json.loads((ROOT / "reuse.lock.json").read_text())
    for entry in lock["imports"]:
        for item in entry["files"]:
            if item["local"] == "rtl/modexp.v":
                return item["sha256"]
    raise CheckError("reuse.lock.json does not pin rtl/modexp.v")


def pinned_liberty() -> Path:
    """The pinned PDK's Liberty view, through `flow/pdk.env`."""
    run = subprocess.run(
        ["bash", "-c", '. "$1" && printf %s "$PDK_ROOT/$PDK"', "bash", str(ROOT / "flow/pdk.env")],
        capture_output=True, text=True,
    )
    if run.returncode:
        raise CheckError(f"flow/pdk.env failed: {run.stderr.strip()}")
    liberty = Path(run.stdout) / "libs.ref" / CELLS / "lib" / LIBERTY_VIEW
    if not liberty.is_file():
        raise CheckError(f"no Liberty view at {liberty}")
    return liberty


def load_state_codes(map_path: Path = STATE_MAP) -> dict[int, int]:
    """`{RTL code: netlist bit}`. The codes are read from the RTL itself."""
    codes = {
        name: int(value)
        for name, value in re.findall(r"\b(S_\w+)\s*=\s*3'd(\d+)", RTL.read_text())
    }
    bits = json.loads(map_path.read_text())["gate_bit_of_rtl_state"]
    if set(codes) != set(bits) or sorted(bits.values()) != list(range(len(codes))):
        raise CheckError(f"{map_path} is not a one-hot map of the RTL states {sorted(codes)}")
    return {codes[name]: bit for name, bit in bits.items()}


def run_yosys(script: str, cwd: Path, timeout: float | None) -> str:
    """Run a Yosys script and return its log. Raises `TimeoutExpired`."""
    yosys = shutil.which("yosys")
    if yosys is None:
        raise CheckError("yosys is not on PATH")
    (cwd / "run.ys").write_text(script)
    run = subprocess.run(
        [yosys, "-s", "run.ys"], cwd=cwd, capture_output=True, text=True, timeout=timeout
    )
    if run.returncode:
        raise CheckError(f"yosys failed:\n{(run.stdout + run.stderr)[-3000:]}")
    return run.stdout


def elaborate(netlist: Path, liberty: Path, work: Path, timeout: float | None) -> tuple[dict, dict]:
    """Flatten the RTL and the netlist to gates and flip-flops."""
    run_yosys(
        f'read_verilog "{RTL}"\n'
        f"chparam -set WIDTH {WIDTH} modexp\n"
        "hierarchy -check -top modexp\nproc\nflatten\nclean\ntechmap\nclean\n"
        "check -assert\nwrite_json gold.json\n",
        work, timeout,
    )
    run_yosys(
        f'read_liberty -ignore_miss_func "{liberty}"\n'
        f'read_verilog "{netlist}"\n'
        "hierarchy -check -top modexp\nflatten\nproc\ntechmap\nclean\n"
        "check -assert\nwrite_json gate.json\n",
        work, timeout,
    )
    return tuple(
        json.loads((work / f"{side}.json").read_text())["modules"]["modexp"]
        for side in ("gold", "gate")
    )


def cut_registers(module: dict, widths: dict[str, int]) -> dict[tuple[str, int], int]:
    """Cut every flip-flop of `module` in place. Returns `{(reg, i): reset value}`."""
    names: dict[int, list[tuple[str, int]]] = {}
    for name, net in module["netnames"].items():
        if name in widths:
            for index, bit in enumerate(net["bits"]):
                names.setdefault(bit, []).append((name, index))
    resets: dict[tuple[str, int], int] = {}
    for cell_name, cell in list(module["cells"].items()):
        kind = cell["type"]
        if kind == "$scopeinfo":
            del module["cells"][cell_name]
            continue
        if kind not in FLIPFLOPS:
            if re.search(r"DFF|LATCH|_SR_|_FF_|\$dff|\$mem", kind, re.IGNORECASE):
                raise CheckError(f"unsupported storage cell {kind}")
            continue
        pins = cell["connections"]
        found = names.get(pins["Q"][0], [])
        if len(found) != 1 or found[0] in resets:
            raise CheckError(f"flip-flop {cell_name} is not one register bit: {found}")
        reg, index = found[0]
        resets[reg, index] = FLIPFLOPS[kind]
        for port, direction, pin in (
            ("q", "input", "Q"), ("d", "output", "D"), ("ck", "output", "C"), ("rn", "output", "R"),
        ):
            module["ports"][f"{port}_{reg}_{index}"] = {"direction": direction, "bits": pins[pin]}
            module["netnames"][f"{port}_{reg}_{index}"] = {
                "hide_name": 0, "bits": pins[pin], "attributes": {},
            }
        del module["cells"][cell_name]
    expected = {(reg, i) for reg, width in widths.items() for i in range(width)}
    if set(resets) != expected:
        raise CheckError(
            f"register bits do not match: missing {sorted(expected - set(resets))}, "
            f"extra {sorted(set(resets) - expected)}"
        )
    return resets


def miter(codes: dict[int, int], gold_resets: dict, gate_resets: dict) -> tuple[str, list]:
    """The miter and its points `(name, signal, needs_relation)`.

    A point is proven when its signal cannot be 1.
    """
    gate_widths = {**REGISTERS, "state": len(codes)}
    shared = [(r, i) for r, w in REGISTERS.items() if r != "state" for i in range(w)]
    legal_codes = lambda signal: " | ".join(f"({signal} == 3'd{c})" for c in sorted(codes))
    onehot = {bit: code for code, bit in codes.items()}

    ports = [f"input [{w - 1}:0] {n}" for n, w in INPUTS.items()]
    ports += ["input [2:0] state"] + [f"input r_{r}_{i}" for r, i in shared]
    body = [f"wire legal = {legal_codes('state')};"]
    points: list[tuple[str, str, bool]] = []
    declared = ["legal"]

    def point(name: str, expression: str, related: bool) -> None:
        body.append(f"wire p_{name} = {expression};")
        declared.append(f"p_{name}")
        points.append((name, f"p_{name}", related))

    for side, widths in (("gold", REGISTERS), ("gate", gate_widths)):
        pins = [f".{n}({n})" for n in INPUTS]
        for name, width in OUTPUTS.items():
            body.append(f"wire [{width - 1}:0] {side}_{name};")
            pins.append(f".{name}({side}_{name})")
        for reg, width in widths.items():
            for i in range(width):
                if reg != "state":
                    q = f"r_{reg}_{i}"
                elif side == "gold":
                    q = f"state[{i}]"
                else:
                    q = f"(state == 3'd{onehot[i]})"
                for kind in ("d", "ck", "rn"):
                    body.append(f"wire {side}_{kind}_{reg}_{i};")
                    pins.append(f".{kind}_{reg}_{i}({side}_{kind}_{reg}_{i})")
                pins.append(f".q_{reg}_{i}({q})")
        body.append(f"{side} u_{side} ({', '.join(pins)});")
        for reg, width in widths.items():
            for i in range(width):
                point(f"clock_{side}_{reg}_{i}", f"{side}_ck_{reg}_{i} ^ clk", False)
                point(f"reset_pin_{side}_{reg}_{i}", f"{side}_rn_{reg}_{i} ^ rst_n", False)

    reset_state = "{" + ", ".join(f"1'b{gold_resets['state', i]}" for i in (2, 1, 0)) + "}"
    point("reset_state_is_legal", f"!({legal_codes(reset_state)})", False)
    for bit in range(len(codes)):
        point(
            f"reset_state_{bit}",
            f"1'b{gate_resets['state', bit]} ^ ({reset_state} == 3'd{onehot[bit]})", False,
        )
    for reg, i in shared:
        point(f"reset_{reg}_{i}", f"1'b{gold_resets[reg, i]} ^ 1'b{gate_resets[reg, i]}", False)

    body.append("wire [2:0] next_state = {gold_d_state_2, gold_d_state_1, gold_d_state_0};")
    point("next_state_is_legal", f"!({legal_codes('next_state')})", True)
    for bit in range(len(codes)):
        point(f"next_state_{bit}", f"gate_d_state_{bit} ^ (next_state == 3'd{onehot[bit]})", True)
    for reg, i in shared:
        point(f"next_{reg}_{i}", f"gold_d_{reg}_{i} ^ gate_d_{reg}_{i}", True)
    for name, width in OUTPUTS.items():
        for i in range(width):
            point(f"output_{name}_{i}", f"gold_{name}[{i}] ^ gate_{name}[{i}]", True)

    outputs = [f"output {name}" for name in declared]
    text = "module miter (\n  " + ",\n  ".join(ports + outputs) + "\n);\n"
    # The outputs are declared in the header, so the body only assigns them.
    text += "".join(
        "  " + re.sub(r"^wire (legal|p_\w+) =", r"assign \1 =", line) + "\n" for line in body
    )
    return text + "endmodule\n", points


def classify(log: str, names: list[str]) -> dict[str, str]:
    """`proven`, `refuted` or `unknown` for each point, from the Yosys log.

    Only an explicit success line proves a point, so a timeout, a truncated
    log or a changed message is never a pass.
    """
    sections = dict(re.findall(r"^@@BEGIN (\S+)$(.*?)^@@END \1$", log, re.M | re.S))
    status = {}
    for name in names:
        text = sections.get(name, "")
        if "TIMEOUT" in text:
            status[name] = "unknown"
        elif "no model found: SUCCESS!" in text:
            status[name] = "proven"
        elif "model found: FAIL!" in text:
            status[name] = "refuted"
        else:
            status[name] = "unknown"
    return status


def verdict(status: dict[str, str]) -> str:
    if "refuted" in status.values():
        return "not_equivalent"
    if status and all(s == "proven" for s in status.values()):
        return "equivalent"
    return "inconclusive"


def prove(
    netlist: Path, liberty: Path, codes: dict[int, int], work: Path,
    *, sat_timeout: int, deadline: float,
) -> dict:
    """One whole proof. A deadline that expires gives `inconclusive`."""
    work.mkdir(parents=True, exist_ok=True)
    result = {"verdict": "inconclusive", "points": 0, "proven": 0, "unproven": {}}
    try:
        modules = dict(zip(("gold", "gate"), elaborate(netlist, liberty, work, deadline)))
        resets = {
            "gold": cut_registers(modules["gold"], REGISTERS),
            "gate": cut_registers(modules["gate"], {**REGISTERS, "state": len(codes)}),
        }
        (work / "cut.json").write_text(json.dumps({"modules": modules}))
        text, points = miter(codes, resets["gold"], resets["gate"])
        (work / "miter.v").write_text(text)
        # The relation must be satisfiable, or every step proof would be empty.
        script = [
            "read_json cut.json", "read_verilog miter.v", "hierarchy -check -top miter",
            "flatten", "opt_clean", "check -assert",
            "log @@BEGIN relation", "sat -set legal 1 miter", "log @@END relation",
        ]
        for name, signal, related in points:
            assume = "-set legal 1 " if related else ""
            # The fan-in cone of the point and of the assumption. A driver left
            # out would leave a free signal, which cannot make a proof pass.
            cone = f"miter/w:legal miter/w:{signal} %u %ci*"
            script += [
                f"log @@BEGIN {name}",
                f"sat -enable_undef -set-def-inputs {assume}-prove {signal} 0 "
                f"-timeout {sat_timeout} {cone}",
                f"log @@END {name}",
            ]
        log = run_yosys("\n".join(script) + "\n", work, deadline)
    except subprocess.TimeoutExpired:
        result["reason"] = f"yosys exceeded the {deadline} s deadline"
        return result
    (work / "yosys.log").write_text(log)
    relation = re.search(r"^@@BEGIN relation$(.*?)^@@END relation$", log, re.M | re.S)
    if not relation or "SAT solving finished - model found" not in relation.group(1):
        result["reason"] = "the register relation was not shown to be satisfiable"
        return result
    status = classify(log, [name for name, _, _ in points])
    result.update(
        verdict=verdict(status),
        points=len(status),
        proven=sum(s == "proven" for s in status.values()),
        unproven={name: s for name, s in status.items() if s != "proven"},
    )
    return result


def plant_gate_fault(netlist: Path, out: Path) -> str:
    """A scratch copy of `netlist` with its first NAND2 turned into a NOR2."""
    before, cell, after = netlist.read_text().partition(f"{CELLS}__nand2_1 ")
    if not cell:
        raise CheckError(f"no nand2_1 in {netlist}")
    out.write_text(before + cell.replace("nand2", "nor2") + after)
    return after.split(maxsplit=1)[0]


def swapped(codes: dict[int, int], a: int, b: int) -> dict[int, int]:
    return {**codes, a: codes[b], b: codes[a]}


def summary(label: str, result: dict) -> str:
    line = (
        f"{label}: {result['verdict']}: {result['proven']} proven, "
        f"{len(result['unproven'])} unproven of {result['points']} points"
    )
    if "reason" in result:
        line += f" ({result['reason']})"
    return line


def check(args: argparse.Namespace, work: Path) -> tuple[dict, int]:
    rtl_hash, netlist_hash = sha256(RTL), sha256(args.netlist)
    if rtl_hash != pinned_rtl_sha256():
        raise CheckError(f"{RTL} is not the file reuse.lock.json pins")
    described = json.loads(SYNTH_REPORT.read_text())["netlist_sha256"]
    if args.netlist == NETLIST and netlist_hash != described:
        raise CheckError(f"{NETLIST} is not the file {SYNTH_REPORT.name} describes")
    liberty = pinned_liberty()
    codes = load_state_codes(args.state_map)
    options = {"sat_timeout": args.sat_timeout, "deadline": args.deadline}

    main_run = prove(args.netlist, liberty, codes, work / "main", **options)
    print(summary("netlist against RTL", main_run))
    for name, status in main_run["unproven"].items():
        print(f"  {status}: {name}")
    yosys = subprocess.run(["yosys", "-V"], capture_output=True, text=True, check=True)
    report = {
        "schema": "gf180-modexp.formal-equivalence/1",
        "width": WIDTH,
        "inputs": {
            "rtl": {"path": "rtl/modexp.v", "sha256": rtl_hash},
            "netlist": {"path": os.path.relpath(args.netlist, ROOT), "sha256": netlist_hash},
            "liberty": {"file": liberty.name, "sha256": sha256(liberty)},
            "state_map": {"file": args.state_map.name, "sha256": sha256(args.state_map)},
            "script_sha256": sha256(Path(__file__)),
        },
        "yosys": yosys.stdout.strip(),
        "state_bit_of_rtl_code": {str(code): bit for code, bit in sorted(codes.items())},
        **main_run,
    }
    code = EXIT[main_run["verdict"]]

    if not args.no_controls:
        faulty = work / "faulty.v"
        instance = plant_gate_fault(args.netlist, faulty)
        controls = {
            f"gate {instance} NAND2 to NOR2": (
                "not_equivalent", prove(faulty, liberty, codes, work / "fault", **options)),
            # RTL codes 1 and 2 are S_MM_LOAD and S_MM_RUN.
            "S_MM_LOAD and S_MM_RUN swapped in the map": (
                "not_equivalent",
                prove(args.netlist, liberty, swapped(codes, 1, 2), work / "map", **options)),
            "deadline of 0.01 s": (
                "inconclusive",
                prove(args.netlist, liberty, codes, work / "deadline",
                      sat_timeout=args.sat_timeout, deadline=0.01)),
        }
        report["controls"] = []
        for label, (expected, result) in controls.items():
            as_expected = result["verdict"] == expected
            print(summary(f"control, {label}", result))
            print(f"  expected {expected}: {'ok' if as_expected else 'CONTROL FAILED'}")
            report["controls"].append(
                {"control": label, "expected": expected, "as_expected": as_expected, **result})
            if not as_expected:
                code = 1
    return report, code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--netlist", type=Path, default=NETLIST, help="mapped netlist")
    parser.add_argument("--state-map", type=Path, default=STATE_MAP)
    parser.add_argument("--report", type=Path, help="write the JSON report here")
    parser.add_argument("--work-dir", type=Path, help="keep scripts and logs here")
    parser.add_argument("--sat-timeout", type=int, default=60, help="seconds per point")
    parser.add_argument("--deadline", type=float, default=1800, help="seconds per yosys run")
    parser.add_argument("--no-controls", action="store_true")
    args = parser.parse_args(argv)
    args.netlist, args.state_map = args.netlist.resolve(), args.state_map.resolve()
    try:
        with tempfile.TemporaryDirectory(prefix="modexp-equiv-") as scratch:
            report, code = check(args, (args.work_dir or Path(scratch)).resolve())
    except (CheckError, OSError) as exc:
        print(f"ERROR: the check could not run: {exc}", file=sys.stderr)
        return 2
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print("RESULT:", "PASS" if code == 0 else "INCONCLUSIVE" if code == 4 else "FAIL")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
