#!/usr/bin/env python3
"""The signoff-timing extraction (`flow/signoff_sta.py`) on a small fixture.

No PDK, klt or layout is needed. The fixture is a `klt sta` response with two
registers and made-up slacks; the real run is `flow/run_signoff_sta.py`, and
passing this test says nothing about the layout.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "flow"))

from signoff_sta import DATA_INPUTS, OUTPUTS, VIEWS, evaluate, tables  # noqa: E402

PERIOD = 40.0
REGISTERS = ["_1_", "_2_"]
NAMES = {"_1_": "state[0]", "_2_": "done"}


def path(check: str, start: str, end: str, slack: float) -> dict:
    return {"status": "ok", "check_type": check, "startpoint": start, "endpoint": end, "slack_ns": slack}


def corner(view: str) -> dict:
    ports = {
        # Every data input misses hold, as under zero input delay.
        port: {"setup": path("setup", port, "_1_/D", 37.0), "hold": path("hold", port, "_1_/D", -0.5)}
        for port in DATA_INPUTS
    }
    ports["exp_in[3]"]["hold"]["slack_ns"] = -0.9
    ports["mod_in[2]"]["setup"]["slack_ns"] = 36.0
    for port in OUTPUTS:
        ports[port] = {
            "setup": path("output_setup", "_2_/Q", port, 37.5),
            "hold": path("output_hold", "_2_/Q", port, 2.0),
        }
    ports["rst_n"] = {
        "setup": path("recovery", "rst_n", "_1_/RN", 41.0),
        "hold": path("removal", "rst_n", "_1_/RN", -1.5),
    }
    return {
        "corner": view,
        "timing_status": "constrained",
        "constraint_completeness": {"status": "complete"},
        "worst_slack_ns": 7.0,
        "setup_violation_count": 0,
        # The global figure is the reset port's and must not be read.
        "worst_hold_slack_ns": -1.5,
        "spef_annotation": {"annotation_complete": True, "delay_changed": True},
        "clock_propagation": {"clock_sinks": 2, "max_network_latency_ns": 1.0},
        "port_paths": ports,
        "instance_paths": {
            "_1_": {"out_of": {"hold": path("hold", "_1_/Q", "_2_/D", 0.4)}},
            "_2_": {"out_of": {"hold": path("output_hold", "_2_/Q", "done", 2.0)}},
        },
    }


def response() -> dict:
    return {
        "clock_mode": "propagated",
        "clock_uncertainty": {"applied": False},
        "clock_transition": {"applied": False},
        "timing_derate": {"applied": False},
        "corners": [corner(view) for view in VIEWS],
    }


def run(document: dict) -> dict:
    return evaluate(document, PERIOD, REGISTERS, NAMES)


class Extraction(unittest.TestCase):
    def test_negative_input_hold_leaves_the_internal_hold_passing(self):
        result = run(response())
        self.assertEqual((result["problems"], result["misses"]), ([], []))
        row = result["views"]["ss_125C_3v00"]
        self.assertEqual(row["register_hold"]["slack_ns"], 0.4)
        self.assertTrue(row["register_hold"]["ends_on_register"])
        self.assertEqual((row["register_hold"]["from"], row["register_hold"]["to"]), ("reg state[0]", "reg done"))
        self.assertEqual(row["ports"]["input_hold"]["value_ns"], 0.9)
        self.assertEqual(row["ports"]["input_hold"]["port"], "exp_in[3]")

    def test_six_numbers(self):
        ports = run(response())["views"]["tt_025C_3v30"]["ports"]
        self.assertEqual(
            {name: n["value_ns"] for name, n in ports.items()},
            {
                "input_setup": 4.0,
                "input_hold": 0.9,
                "removal": 1.5,
                "recovery": -1.0,
                "clock_to_output_latest": 2.5,
                "clock_to_output_earliest": 2.0,
            },
        )
        self.assertEqual(ports["input_setup"]["port"], "mod_in[2]")
        self.assertIn("| `ss_n40C_3v00` | removal | 1.500 ns |", tables(run(response())))

    def test_positive_input_hold_is_recorded_as_zero(self):
        document = response()
        for port in DATA_INPUTS:
            document["corners"][0]["port_paths"][port]["hold"]["slack_ns"] = 0.2
        self.assertEqual(run(document)["views"][VIEWS[0]]["ports"]["input_hold"]["value_ns"], 0.0)

    def test_register_hold_and_setup_misses(self):
        document = response()
        document["corners"][3]["instance_paths"]["_1_"]["out_of"]["hold"]["slack_ns"] = -0.01
        document["corners"][1].update(worst_slack_ns=-2.0, setup_violation_count=3)
        result = run(document)
        self.assertEqual(result["problems"], [])
        self.assertEqual(len(result["misses"]), 2)
        self.assertIn("ss_125C_3v00: setup", result["misses"][0])
        self.assertIn("ff_125C_3v60: register-to-register hold", result["misses"][1])

    def test_unusable_responses_are_problems(self):
        spoilers = {
            "SPEF": lambda d: d["corners"][0].update(spef_annotation=None),
            "delay_changed False": lambda d: d["corners"][0]["spef_annotation"].update(delay_changed=False),
            "clock_mode": lambda d: d.update(clock_mode="ideal"),
            "clock sinks": lambda d: d["corners"][0]["clock_propagation"].update(clock_sinks=1),
            "completeness": lambda d: d["corners"][0]["constraint_completeness"].update(status="partial"),
            "_2_: no `ok`": lambda d: d["corners"][0]["instance_paths"].pop("_2_"),
            "rst_n hold: check_type": lambda d: d["corners"][0]["port_paths"]["rst_n"]["hold"].update(
                check_type="hold"
            ),
            "timing_derate": lambda d: d.update(timing_derate={"applied": True}),
            "views are": lambda d: d["corners"].pop(),
        }
        for expected, spoil in spoilers.items():
            with self.subTest(expected):
                document = response()
                spoil(document)
                problems = run(document)["problems"]
                self.assertTrue(any(expected in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
