#!/usr/bin/env python3
"""Write `layout/erc-supply.json`, the `klt erc` supply spec of the routed layout.

    python3 layout/make_supply_spec.py DEF > layout/erc-supply.json

The layer, via and tie declarations are constants below. The expected conductor
boxes of VDD and VSS are every wire segment of the DEF's `SPECIALNETS`, the
power grid place-and-route says it drew. `klt erc` then reads the GDS and
reports any part of those boxes that has no metal, or metal that does not reach
the net's label. That is what finds a severed piece that carries no label.
Via arrays are not boxes; a missing one shows only if it cuts a box off.

`layout/run_checks.py` refuses a committed spec that differs from this output.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SEGMENT = re.compile(r"(Metal\d) (\d+) \+ SHAPE \w+ \( (\d+) (\d+) \) \( (\d+|\*) (\d+|\*) \)")

# gf180mcu GDS layers. Metal labels are on datatype 10; the routed GDS has none
# on Metal3 or Metal4.
STACKUP = [
    {"name": "Poly2", "layer": "30/0", "role": "gate", "active_layer": "22/0"},
    {"name": "Metal1", "layer": "34/0", "label_layer": "34/10"},
    {"name": "Metal2", "layer": "36/0", "label_layer": "36/10"},
    {"name": "Metal3", "layer": "42/0"},
    {"name": "Metal4", "layer": "46/0"},
    {"name": "Metal5", "layer": "81/0", "label_layer": "81/10"},
]
VIAS = [{"name": "Contact", "layer": "33/0", "between": ["Poly2", "Metal1"]}] + [
    {"name": f"Via{i}", "layer": layer, "between": [f"Metal{i}", f"Metal{i + 1}"]}
    for i, layer in enumerate(("35/0", "38/0", "40/0", "41/0"), start=1)
]
# A tap is COMP with the implant of its well's own type (Nplus in Nwell, Pplus in
# the p-well), which leaves out the transistor diffusions in the same well.
# `through` makes the tap reach Metal1 only by a drawn contact; without it klt
# joins the two by overlap, and a tap with Metal1 over it and no contact passes.
TIES = [
    {"name": "nwell_tie", "well_layer": "21/0", "tap_layer": "22/0", "tap_requires": ["32/0"],
     "connect_to": "Metal1", "through": "Contact", "net": "VDD"},
    {"name": "substrate_tie", "well_layer": "204/0", "tap_layer": "22/0", "tap_requires": ["31/0"],
     "connect_to": "Metal1", "through": "Contact", "net": "VSS"},
]


def grid_boxes(def_text: str) -> dict[str, dict[str, list[list[float]]]]:
    """Per net, per layer, the [left, bottom, right, top] of each segment in um."""
    units = int(re.search(r"UNITS DISTANCE MICRONS (\d+)", def_text)[1])
    section = def_text.split("\nSPECIALNETS ")[1].split("END SPECIALNETS")[0]
    nets = {}
    for block in section.split("\n    - ")[1:]:
        layers: dict[str, list[list[float]]] = {}
        for layer, width, x1, y1, x2, y2 in SEGMENT.findall(block):
            half, x1, y1 = int(width) // 2, int(x1), int(y1)
            x2 = x1 if x2 == "*" else int(x2)
            y2 = y1 if y2 == "*" else int(y2)
            if y1 == y2:
                box = [min(x1, x2), y1 - half, max(x1, x2), y1 + half]
            else:
                box = [x1 - half, min(y1, y2), x1 + half, max(y1, y2)]
            layers.setdefault(layer, []).append([value / units for value in box])
        nets[block.split()[0]] = layers
    return nets


def supply_spec(def_text: str) -> str:
    boxes = grid_boxes(def_text)
    if sorted(boxes) != ["VDD", "VSS"] or not all(boxes.values()):
        raise ValueError(f"the DEF does not give a VDD and a VSS grid: {sorted(boxes)}")
    nets = [{"name": name, "kind": "supply", "expected_conductor_boxes": boxes[name]} for name in ("VDD", "VSS")]
    return json.dumps({"stackup": STACKUP, "vias": VIAS, "nets": nets, "ties": TIES}, indent=1) + "\n"


if __name__ == "__main__":
    sys.stdout.write(supply_spec(Path(sys.argv[1]).read_text(encoding="utf-8")))
