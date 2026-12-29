"""Prepare the exported SDF and the cell models for Icarus, and nothing else.

Two things the simulator cannot take as they are:

- **SDF.** OpenSTA writes several `IOPATH` entries for one cell arc: one per
  input edge sense, and `COND`-wrapped ones per state of the side inputs.
  Icarus applies no expression `COND`, and of two unconditional entries the
  second replaces the first. `merge_iopaths` writes one unconditional entry per
  arc with, per output transition, the largest (`max`) or smallest (`min`) of
  all the values. State and input-edge dependence is lost; every delay of the
  export lies between the `min` and the `max` file, except that a negative one
  is written as 0.
- **Cell models.** Icarus discards `ifnone` paths that are edge sensitive, which
  is how the gf180mcu models declare XOR, XNOR and mux-select arcs, so those
  would run with no delay. `fix_cell_models` turns each such posedge/negedge
  pair into one plain path between the same pins.

`INTERCONNECT` entries and `TIMINGCHECK` sections are left as they are.
"""

from __future__ import annotations

import re

TRIPLE = re.compile(r"\(([^()]*)\)")
IOPATH = re.compile(r"^\s*\(IOPATH (\S+) (\S+) (\([^()]*\))(?: (\([^()]*\)))?\){1,2}\s*$")


def _merge(values: list[str], pick) -> str:
    triples = [v.split(":") for v in values if v]
    if not triples:
        return "()"
    # A simulator cannot apply a negative delay and uses 0; write that here, so
    # that the file holds what runs. `negative_values` counts what this changes.
    return "(" + ":".join(f"{max(0.0, pick(float(t[k]) for t in triples)):.3f}" for k in range(3)) + ")"


def negative_values(arcs: dict, pick) -> tuple[int, float]:
    """How many merged `typ` values are below 0, and the lowest one."""
    found = [
        low
        for entries in arcs.values()
        for k in (0, 1)
        if (values := [float(e[k].split(":")[1]) for e in entries if e[k]])
        and (low := pick(values)) < 0
    ]
    return len(found), min(found, default=0.0)


def cell_arcs(sdf: str) -> dict:
    """`{(instance, from, to): [(rise, fall), ...]}` of every `IOPATH`."""
    arcs: dict = {}
    instance = None
    for line in sdf.splitlines():
        found = re.match(r"\s*\(INSTANCE ?(.*)\)\s*$", line)
        if found:
            instance = found.group(1).strip()
        elif "(IOPATH" in line:
            path = IOPATH.match(line)
            # One value alone is how OpenSTA writes a set arc, whose output
            # only rises.
            if not path or (path.group(4) is None and path.group(1) != "SETN"):
                raise ValueError(f"unreadable IOPATH line: {line!r}")
            rise, fall = (TRIPLE.match(g).group(1) for g in (path.group(3), path.group(4) or "()"))
            arcs.setdefault((instance, path.group(1), path.group(2)), []).append((rise, fall))
    return arcs


def merged(entries: list, pick) -> tuple[str, str]:
    return tuple(_merge([e[k] for e in entries], pick) for k in (0, 1))


def merge_iopaths(sdf: str, pick) -> str:
    """`sdf` with each cell's `IOPATH` entries merged to one per arc."""
    arcs = cell_arcs(sdf)
    out: list[str] = []
    instance = None
    written: set = set()
    lines = iter(sdf.splitlines())
    for line in lines:
        found = re.match(r"\s*\(INSTANCE ?(.*)\)\s*$", line)
        if found:
            instance = found.group(1).strip()
        if line.lstrip().startswith("(COND ") and "(IOPATH" not in line:
            line = next(lines)  # the wrapped IOPATH, closing the COND too
        if "(IOPATH" not in line:
            out.append(line)
            continue
        path = IOPATH.match(line)
        key = (instance, path.group(1), path.group(2))
        if key not in written:
            written.add(key)
            rise, fall = merged(arcs[key], pick)
            out.append(f"    (IOPATH {key[1]} {key[2]} {rise} {fall})")
    return "\n".join(out) + "\n"


def fix_cell_models(verilog: str) -> tuple[str, int]:
    """The models with edge-sensitive `ifnone` paths made plain, and how many
    input-to-output pairs were rewritten."""
    pair = re.compile(
        r"ifnone\s*(?://[^\n]*\n\s*)*\(posedge (\w+) => \((\w+):\1\)\)\s*=\s*(\([^)]*\));\s*"
        r"ifnone\s*(?://[^\n]*\n\s*)*\(negedge \1 => \(\2:\1\)\)\s*=\s*\3;"
    )
    fixed, count = pair.subn(r"(\1 => \2) = \3;", verilog)
    # The sequential cells' `(posedge CLK => (Q : D))` paths name another data
    # source and are not part of this.
    if re.search(r"ifnone\s*(?://[^\n]*\n\s*)*\((?:pos|neg)edge (\w+) => \(\w+:\1\)\)", fixed):
        raise ValueError("an edge-sensitive ifnone path is left in the cell models")
    return fixed, count
