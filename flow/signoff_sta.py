"""Read a signoff `klt sta` response the way `spec/target-spec.md` §5 asks.

Pure functions, with no klt, PDK or netlist needed. `run_signoff_sta.py` runs
the requests and calls these; `verification/test_signoff_sta.py` tests them.

`evaluate` separates two kinds of finding. A **problem** means the response
cannot be read as the signoff result (wrong corners, parasitics not annotated,
ideal clock, an unreported register or port). A **miss** means it can, and a
view fails §5.2 or §5.3, or the five views share no reset release window (§3.3).
"""

from __future__ import annotations

from decimal import Decimal
from math import isfinite

VIEWS = ("tt_025C_3v30", "ss_125C_3v00", "ss_n40C_3v00", "ff_125C_3v60", "ff_n40C_3v60")

WIDTH = 16


def _bits(name: str) -> list[str]:
    return [f"{name}[{i}]" for i in range(WIDTH)]


DATA_INPUTS = ["start", *_bits("base_in"), *_bits("exp_in"), *_bits("mod_in")]
OUTPUTS = ["done", *_bits("result")]
PORTS = ["rst_n", *DATA_INPUTS, *OUTPUTS]

# §5.4: quantity -> (ports, side of the port record, check type, slack to number)
QUANTITIES = {
    "input_setup": (DATA_INPUTS, "setup", "setup", lambda slack, period: period - slack),
    "input_hold": (DATA_INPUTS, "hold", "hold", lambda slack, period: max(0.0, -slack)),
    "removal": (["rst_n"], "hold", "removal", lambda slack, period: -slack),
    "recovery": (["rst_n"], "setup", "recovery", lambda slack, period: period - slack),
    "clock_to_output_latest": (OUTPUTS, "setup", "output_setup", lambda slack, period: period - slack),
    "clock_to_output_earliest": (OUTPUTS, "hold", "output_hold", lambda slack, period: slack),
}

# The request uses a scalar for both sides of clock uncertainty. The response
# reports the setup and hold values separately.
CLOCK_UNCERTAINTY_NS = 0.25
TIMING_DERATE = {"early": 0.95, "late": 1.05}


def margin_problems(response: dict) -> list[str]:
    """Require the §5.2 margins on both sides, including in the clock-only control."""
    problems = []
    for effect, expected in (
        ("clock_uncertainty", {"setup_ns": CLOCK_UNCERTAINTY_NS, "hold_ns": CLOCK_UNCERTAINTY_NS}),
        ("timing_derate", TIMING_DERATE),
    ):
        reported = response.get(effect)
        if not isinstance(reported, dict) or reported.get("applied") is not True or any(
            reported.get(key) != value for key, value in expected.items()
        ):
            problems.append(f"{effect}: expected applied {expected}, got {reported}")
    transition = response.get("clock_transition")
    if not isinstance(transition, dict) or transition.get("applied") is not False:
        problems.append("clock_transition is not reported as unapplied")
    return problems


class Unreadable(ValueError):
    """A record the extraction needs is missing or not `ok`."""


def _record(record: dict | None, checks: tuple[str, ...], what: str) -> dict:
    if not record or record.get("status") != "ok" or record.get("slack_ns") is None:
        raise Unreadable(f"{what}: no `ok` path record ({record and record.get('status')})")
    slack = record["slack_ns"]
    if type(slack) not in (int, float) or not isfinite(slack):
        raise Unreadable(f"{what}: invalid slack {slack}")
    if record.get("check_type") not in checks:
        raise Unreadable(f"{what}: check_type is {record.get('check_type')}, expected {' or '.join(checks)}")
    if not record.get("startpoint") or not record.get("endpoint"):
        raise Unreadable(f"{what}: incomplete path")
    return record


def _name(pin: str, names: dict[str, str]) -> str:
    """`_1204_/Q` -> `reg <RTL bit>`, when known. A port stays as it is.

    The prefix keeps the register `done` apart from the port `done`.
    """
    instance = pin.split("/")[0]
    return f"reg {names[instance]}" if "/" in pin and instance in names else pin


def _path(record: dict, names: dict[str, str]) -> dict:
    return {
        "from": _name(record["startpoint"], names),
        "to": _name(record["endpoint"], names),
        "pins": [record["startpoint"], record["endpoint"]],
    }


def register_hold(corner: dict, registers: list[str], names: dict[str, str]) -> dict:
    """The worst hold slack of a path launched by a register (§5.3).

    Each register's `out_of.hold` is the worst hold path from its outputs, so
    the minimum over all registers bounds every register-to-register path from
    below. That includes a register whose worst path ends on an output port
    (`output_hold`): its paths to other registers have at least that slack. The
    minimum is a register-to-register path's own slack when it ends on a
    register, which `ends_on_register` says. The response's `worst_hold_slack_ns` is not used:
    with the ports constrained it is an input port's.
    """
    reported = corner.get("instance_paths") or {}
    worst = None
    for register in registers:
        record = _record((reported.get(register) or {}).get("out_of", {}).get("hold"), ("hold", "output_hold"), register)
        if worst is None or record["slack_ns"] < worst["slack_ns"]:
            worst = record
    if worst is None:
        raise Unreadable("no registers to read")
    return {
        "slack_ns": worst["slack_ns"],
        "ends_on_register": worst["endpoint"].split("/")[0] in registers,
        **_path(worst, names),
    }


def port_numbers(corner: dict, period_ns: float, names: dict[str, str]) -> dict:
    """The six quantities of §5.4, each with the port and path it came from.

    A quantity over several port bits is the worst bit: the smallest slack.
    """
    reported = corner.get("port_paths") or {}
    numbers = {}
    for quantity, (ports, side, check, convert) in QUANTITIES.items():
        records = {
            port: _record((reported.get(port) or {}).get(side), (check,), f"{port} {side}")
            for port in ports
        }
        port = min(records, key=lambda p: records[p]["slack_ns"])
        if port == "rst_n" and records[port]["startpoint"] != port:
            raise Unreadable(f"rst_n {side}: path starts at {records[port]['startpoint']}")
        slack = records[port]["slack_ns"]
        numbers[quantity] = {
            "value_ns": round(convert(slack, period_ns), 5),
            "slack_ns": slack,
            "port": port,
            **_path(records[port], names),
        }
    return numbers


def reset_release(views: dict, period_ns: float) -> dict:
    """R4 requires a common release instant, using signed limits from independent views."""
    # Both windows increase as slack decreases. Use the original slacks and
    # decimal arithmetic so rounding cannot turn equality into a pass.
    def worst_slack(quantity: str) -> tuple[str, Decimal]:
        slacks = {v: row["ports"][quantity]["slack_ns"] for v, row in views.items()}
        view = min(slacks, key=slacks.get)
        return view, Decimal(str(slacks[view]))

    removal_view, removal_slack = worst_slack("removal")
    recovery_view, recovery_slack = worst_slack("recovery")
    period = Decimal(str(period_ns))
    removal = -removal_slack
    recovery = period - recovery_slack
    return {
        "removal_view": removal_view,
        "max_removal_ns": float(removal),
        "recovery_view": recovery_view,
        "max_recovery_ns": float(recovery),
        "sum_ns": float(removal + recovery),
        "window_ns": float(period - removal - recovery),
    }


def evaluate(response: dict, period_ns: float, registers: list[str], names: dict[str, str]) -> dict:
    """The per-view table of a signoff response, with its problems and misses."""
    problems = margin_problems(response)
    misses: list[str] = []
    views: dict[str, dict] = {}

    corners = response.get("corners") or []
    if [c.get("corner") for c in corners] != list(VIEWS):
        problems.append(f"views are {[c.get('corner') for c in corners]}, not {list(VIEWS)}")
    if response.get("clock_mode") != "propagated":
        problems.append(f"clock_mode is {response.get('clock_mode')}, not propagated")

    for corner in corners:
        view = corner.get("corner")
        completeness = (corner.get("constraint_completeness") or {}).get("status")
        if corner.get("timing_status") != "constrained":
            problems.append(f"{view}: timing_status is {corner.get('timing_status')}")
        if completeness != "complete":
            problems.append(f"{view}: constraint_completeness is {completeness}")
        spef = corner.get("spef_annotation") or {}
        if spef.get("annotation_complete") is not True or spef.get("delay_changed") is False:
            problems.append(
                f"{view}: SPEF not shown to annotate the design (annotation_complete "
                f"{spef.get('annotation_complete')}, delay_changed {spef.get('delay_changed')})"
            )
        sinks = (corner.get("clock_propagation") or {}).get("clock_sinks")
        if sinks != len(registers):
            problems.append(f"{view}: {sinks} clock sinks for {len(registers)} registers")

        slack, violations = corner.get("worst_slack_ns"), corner.get("setup_violation_count")
        if slack is None or violations is None:
            problems.append(f"{view}: no setup result")
        elif slack < 0 or violations:
            misses.append(f"{view}: setup slack {slack} ns, {violations} violations")

        row = {
            "timing_status": corner.get("timing_status"),
            "constraint_completeness": completeness,
            "setup_slack_ns": slack,
            "setup_violation_count": violations,
            "clock_sinks": sinks,
            "max_clock_latency_ns": (corner.get("clock_propagation") or {}).get("max_network_latency_ns"),
        }
        try:
            hold = row["register_hold"] = register_hold(corner, registers, names)
            if hold["slack_ns"] < 0:
                misses.append(f"{view}: register-to-register hold slack {hold['slack_ns']} ns")
            row["ports"] = port_numbers(corner, period_ns, names)
        except Unreadable as exc:
            problems.append(f"{view}: {exc}")
        views[view] = row

    result = {"period_ns": period_ns, "views": views, "problems": problems, "misses": misses}
    if not problems:
        release = reset_release(views, period_ns)
        result["reset_release"] = release
        if release["window_ns"] <= 0:
            misses.append(
                f"R4: max removal {release['max_removal_ns']} ns ({release['removal_view']}) "
                f"+ max recovery {release['max_recovery_ns']} ns ({release['recovery_view']}) "
                f"must be less than {period_ns} ns"
            )
    return result


def tables(result: dict) -> str:
    """The result as the Markdown tables of the record."""
    lines = [
        "| View | Setup slack | Setup violations | Register-to-register hold slack | Worst hold path |",
        "|---|---|---|---|---|",
    ]
    for view, row in result["views"].items():
        hold = row.get("register_hold")
        lines.append(
            f"| `{view}` | {row['setup_slack_ns']} ns | {row['setup_violation_count']} | "
            + (f"{hold['slack_ns']} ns | `{hold['from']}` to `{hold['to']}` |" if hold else "not read | |")
        )
    lines += ["", "| View | Quantity | Value | Port | Path |", "|---|---|---|---|---|"]
    for view, row in result["views"].items():
        for quantity, n in row.get("ports", {}).items():
            lines.append(
                f"| `{view}` | {quantity.replace('_', ' ')} | {n['value_ns']:.3f} ns | `{n['port']}` "
                f"| `{n['from']}` to `{n['to']}` |"
            )
    if "reset_release" in result:
        release = result["reset_release"]
        lines += [
            "",
            f"R4: max removal {release['max_removal_ns']} ns (`{release['removal_view']}`) "
            f"+ max recovery {release['max_recovery_ns']} ns (`{release['recovery_view']}`) "
            f"= {release['sum_ns']} ns at a period of {result['period_ns']} ns. "
            f"Release window: {release['window_ns']} ns.",
        ]
    return "\n".join(lines) + "\n"
