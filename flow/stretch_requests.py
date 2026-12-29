#!/usr/bin/env python3
"""Write the 20 ns P&R and five-view STA requests under flow/build/."""

import json
import os
from pathlib import Path

from run_prelayout import FLOW, ROOT, load


def write_request(path: Path, request: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    build = FLOW / "build"
    requests = build / "stretch-requests"
    speed = ROOT / "verification/records/synthesis-baseline/artifacts/20261223-082806-7495a2d/modexp-speed.v"
    # Start at the baseline density, then change one routing knob per attempt.
    for name, utilization, seed, margin in (
        ("a", 35, 1, 0.0),
        ("b", 30, 1, 0.0),
        ("c", 30, 7, 0.0),
        ("d", 30, 7, 1.0),
        ("e", 40, 7, 1.0),
    ):
        route = load(FLOW / "request-par.json")
        route["netlist"] = os.path.relpath(speed, requests / "par")
        route["pdk"]["corner"] = "ss_125C_3v00"
        route["floorplan"]["utilization_pct"] = utilization
        route["seed"] = seed
        route["constraints"].update(clock_period_ns=20, setup_margin_ns=margin)
        route_dir = build / "par-runs" / name
        route["outputs"]["dir"] = os.path.relpath(route_dir / "run", requests / "par")
        write_request(requests / "par" / f"{name}.json", route)

        sta = load(FLOW / "sta-signoff.json")
        sta["def"] = os.path.relpath(route_dir / "evidence/modexp.def", requests / "sta")
        sta["spef"] = os.path.relpath(route_dir / "evidence/modexp_route.spef", requests / "sta")
        sta["constraints"].update(clock_period_ns=20, report_path_stages=True)
        write_request(requests / "sta" / f"{name}.json", sta)


if __name__ == "__main__":
    main()
