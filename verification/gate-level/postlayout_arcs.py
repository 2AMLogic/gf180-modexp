"""Build the per-instance delay harness of `postlayout_arcs_tb.py`.

`harness` turns the routed netlist into one module holding the same cell
instances, under the same names, with every input pin and every output pin
brought to a port bit. The design's SDF, without its `INTERCONNECT` entries,
then annotates each instance exactly as it does in the routed netlist, and
each arc's delay can be measured on its own.
"""

from __future__ import annotations

import re

LIBRARY = "gf180mcu_fd_sc_mcu9t5v0__"
OUTPUT_PINS = {"Z", "ZN", "Q"}


def instances(netlist: str) -> list[tuple[str, str, dict[str, str]]]:
    """`(cell, instance, {pin: net})` of every cell instance."""
    found = re.findall(rf"^\s*{LIBRARY}(\w+)\s+(\S+)\s+\((.*?)\);", netlist, re.M | re.S)
    return [
        (cell, name, dict(re.findall(r"\.(\w+)\(([^()]*)\)", body)))
        for cell, name, body in found
    ]


def harness(netlist: str, outputs: dict[str, set]) -> tuple[str, list[dict]]:
    """The module text and, per instance, the port bit of each pin. `outputs`
    names, per instance, the pins its SDF arcs end on."""
    ni = no = 0
    lines, table = [], []
    for cell, name, pins in instances(netlist):
        # A clock-load cell has its output unconnected in the netlist but
        # still a delay in the SDF, so it gets a port here like any other.
        pins = [*pins, *sorted(outputs.get(name, set()) - pins.keys())]
        entry = {"cell": cell, "name": name, "inputs": {}, "outputs": {}}
        connections = []
        for pin in pins:
            if pin in OUTPUT_PINS:
                entry["outputs"][pin] = no
                connections.append(f".{pin}(o[{no}])")
                no += 1
            else:
                entry["inputs"][pin] = ni
                connections.append(f".{pin}(i[{ni}])")
                ni += 1
        lines.append(f"  {LIBRARY}{cell} {name} ({', '.join(connections)});")
        table.append(entry)
    text = (
        f"module modexp_arcs (input [{ni - 1}:0] i, output [{no - 1}:0] o);\n"
        + "\n".join(lines)
        + "\nendmodule\n"
    )
    return text, table


def without_interconnect(sdf: str) -> str:
    """The SDF without its top cell, which holds the `INTERCONNECT` entries."""
    head, *cells = sdf.split("\n (CELL\n")
    if '(CELLTYPE "modexp")' not in cells[0] or "(IOPATH" in cells[0]:
        raise ValueError("the first cell of the SDF is not the interconnect cell")
    return "\n (CELL\n".join([head, *cells[1:]])
