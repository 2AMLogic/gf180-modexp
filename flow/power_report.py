"""Read what `flow/run_power.py` gets from Icarus and OpenROAD.

Pure functions, with no PDK or tool needed. `verification/test_power_report.py`
tests them.
"""

from __future__ import annotations

import re

WIDTH = 16

# OpenSTA's `report_power` rows -> the names of this repo's record. `Sequential`
# holds the flip-flops, including the power their clock pins cause inside them.
GROUPS = {"Sequential": "registers", "Combinational": "logic", "Clock": "clock_tree"}
EMPTY_GROUPS = ("Macro", "Pad")
PARTS = ("internal", "switching", "leakage", "total")


class Unreadable(ValueError):
    """A tool output does not have what the record needs."""


def latency(exp: int) -> int:
    """Cycles per exponentiation when each `start` is in the previous `done`."""
    return WIDTH * (WIDTH + 3) + bin(exp).count("1") * (WIDTH + 2) + 2


def check_results(vectors: list[tuple[int, int, int]], lines: list[str]) -> list[int]:
    """The cycle count of every vector, once each result equals `pow`."""
    if len(lines) != len(vectors):
        raise Unreadable(f"{len(lines)} results for {len(vectors)} vectors")
    cycles = []
    for index, ((base, exp, mod), line) in enumerate(zip(vectors, lines)):
        result, taken = (int(field) for field in line.split())
        if result != pow(base, exp, mod):
            raise Unreadable(f"vector {index}: modexp({base}, {exp}, {mod}) gave {result}")
        if taken != latency(exp):
            raise Unreadable(f"vector {index}: {taken} cycles, expected {latency(exp)}")
        cycles.append(taken)
    return cycles


def power_table(text: str) -> dict[str, dict[str, float]]:
    """Group -> internal, switching, leakage and total in watts."""
    rows = {}
    for name in (*GROUPS, *EMPTY_GROUPS, "Total"):
        found = re.findall(rf"^{name}((?:\s+[0-9.]+e[-+][0-9]+){{4}})", text, re.M)
        if len(found) != 1:
            raise Unreadable(f"{len(found)} `{name}` rows in the power report")
        rows[name] = dict(zip(PARTS, map(float, found[0].split())))
    for name in EMPTY_GROUPS:
        if rows.pop(name)["total"] != 0:
            raise Unreadable(f"the `{name}` group is not empty")
    table = {GROUPS.get(name, "total"): row for name, row in rows.items()}
    for part in PARTS:
        split = sum(table[group][part] for group in GROUPS.values())
        if abs(split - table["total"][part]) > 1e-5 * table["total"][part] + 1e-15:
            raise Unreadable(f"the groups do not add up to the total {part} power")
    return table


def tcl_word(value) -> str:
    """The value as one literal Tcl word, whatever spaces or `$[]{}` it holds."""
    text = str(value)
    if "\n" in text:
        raise Unreadable(f"a newline in {text!r}")
    return re.sub(r"([^A-Za-z0-9_./+-])", r"\\\1", text)


def supply_only_spef(text: str) -> str:
    """The SPEF with only the VDD and VSS net sections, for the control."""
    head = text.partition("*D_NET")[0]
    names = dict(re.findall(r"^(\*\d+) (\S+)$", head, re.M))
    kept = [
        block for block in re.findall(r"^\*D_NET.*?^\*END\n", text, re.M | re.S)
        if names.get(block.split()[1], block.split()[1]) in ("VDD", "VSS")
    ]
    if len(kept) != 2:
        raise Unreadable(f"{len(kept)} supply net sections in the SPEF, not 2")
    return head + "\n".join(kept)


def parasitic_coverage(text: str) -> dict[str, list[str]]:
    """The drivers `read_spef` left without parasitics, once none has a load.

    Takes `report_parasitic_annotation -report_unannotated` and, for every port
    and instance pin, a `CONN <pin> <other pins on its net>` line. A driver
    with nothing else on its net, such as the output of a dummy `clkload` cell,
    has no wire to annotate. Activity annotation says nothing about this.
    Under a partially unannotated driver, one level deeper, are the loads it
    misses; they are not drivers, and the error names them with their driver.
    """
    loads = {pin: int(n) for pin, n in re.findall(r"^CONN (\S+) (\d+)$", text, re.M)}
    found = {}
    for key, kind in (("unannotated", "unannotated"), ("partially_unannotated", "partially unannotated")):
        head = re.search(rf"^Found (\d+) {kind} drivers\.\n((?:[ \t]+\S+\n)*)", text, re.M)
        if not head:
            raise Unreadable(f"no count of {kind} drivers")
        lines = head[2].splitlines()
        missed: dict[str, list[str]] = {}  # driver -> the loads listed under it
        for line in lines:
            if len(line) - len(line.lstrip()) > len(lines[0]) - len(lines[0].lstrip()):
                missed[driver].append(line.strip())
            else:
                driver = line.strip()
                missed[driver] = []
        pins = list(missed)
        if len(pins) != int(head[1]):
            raise Unreadable(f"{len(pins)} {kind} drivers listed, {head[1]} counted")
        connected = [pin for pin in pins if loads.get(pin) != 0]
        if connected:
            named = [
                f"{pin} (missing loads: {', '.join(missed[pin][:5])})" if missed[pin] else pin
                for pin in connected[:5]
            ]
            raise Unreadable(
                f"{len(connected)} connected drivers are {kind} by the SPEF, such as {named}"
            )
        found[key] = pins
    return found


def annotation(text: str) -> dict[str, int]:
    """The pin counts of `report_activity_annotation`.

    It prints no `vcd` line when it annotated nothing, so the count comes from
    its first line.
    """
    vcd = re.search(r"^Annotated (\d+) pin activities\.", text, re.M)
    missing = re.search(r"^unannotated\s+(\d+)\s*$", text, re.M)
    if not vcd or not missing:
        raise Unreadable("no activity annotation summary")
    return {"vcd": int(vcd[1]), "unannotated": int(missing[1])}


def activities(text: str) -> dict[str, tuple[float, float, str]]:
    """Pin -> (transitions per second, duty, origin) from the `ACT` lines."""
    return {
        pin: (float(density), float(duty), origin)
        for pin, density, duty, origin in re.findall(
            r"^ACT (\S+) (\S+) (\S+) (\S+)$", text, re.M
        )
    }


def pad_vectors(lines):
    """The VCD with every vector value written at its full width.

    A VCD may leave out leading bits, which are then zeros (IEEE 1364 §18.2).
    The `read_vcd` of OpenROAD 26Q3-1510 instead gives a one-digit value such
    as `b1` to every bit of the vector, so it must not see one.
    """
    widths: dict[str, int] = {}
    for line in lines:
        if line.startswith("$var"):
            fields = line.split()
            widths[fields[3]] = int(fields[2])
        elif line.startswith("b"):
            value, code = line[1:].split()
            pad = value[0] if value[0] in "xz" else "0"
            line = f"b{value.rjust(widths[code], pad)} {code}\n"
        yield line


def vcd_port_transitions(lines) -> tuple[dict[str, int], int]:
    """Transitions of each port bit of the top `dut` scope, and the VCD's span.

    Counts changes between 0 and 1 after the first value of each bit. The span
    is in the VCD's time unit.
    """
    lines = iter(lines)
    codes: dict[str, list[tuple[str, int]]] = {}
    depth = 0
    for line in lines:
        fields = line.split()
        if fields[:1] == ["$scope"]:
            depth += 1
        elif fields[:1] == ["$upscope"]:
            depth -= 1
        elif fields[:1] == ["$var"] and depth == 2:  # activity_tb/dut
            size, code, name = int(fields[2]), fields[3], fields[4]
            codes.setdefault(code, []).append((name, size))
        elif fields[:1] == ["$enddefinitions"]:
            break
    values: dict[str, str] = {}
    changes: dict[str, int] = {}
    for name, size in (v for found in codes.values() for v in found):
        for bit in range(size):
            changes[f"{name}[{bit}]" if size > 1 else name] = 0
    first = last = None
    for line in lines:
        line = line.strip()
        if line.startswith("#"):
            last = int(line[1:])
            first = last if first is None else first
            continue
        if line[:1] == "b":
            value, code = line[1:].split()
        elif line[:1] in "01xz":
            value, code = line[0], line[1:]
        else:
            continue
        for name, size in codes.get(code, ()):
            pad = value[0] if value[0] in "xz" else "0"
            new = value.rjust(size, pad)
            old = values.get(name)
            if old is not None:
                for bit in range(size):
                    before, after = old[size - 1 - bit], new[size - 1 - bit]
                    if before != after and {before, after} <= {"0", "1"}:
                        changes[f"{name}[{bit}]" if size > 1 else name] += 1
            values[name] = new
    if first is None or last == first:
        raise Unreadable("the VCD has no time span")
    return changes, last - first
