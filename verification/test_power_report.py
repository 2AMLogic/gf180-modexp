#!/usr/bin/env python3
"""Self-test of `flow/power_report.py`. It needs no PDK, simulator or OpenROAD.

It says nothing about the design's power; the real run is `flow/run_power.py`.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "flow"))

from power_report import (  # noqa: E402
    Unreadable,
    activities,
    annotation,
    check_results,
    latency,
    pad_vectors,
    power_table,
    vcd_port_transitions,
)

TABLE = """\
Sequential           1.000e-03 2.000e-04 1.000e-08 1.200e-03  50.0%
Combinational        5.000e-04 1.000e-04 1.000e-08 6.000e-04  25.0%
Clock                3.000e-04 3.000e-04 1.000e-08 6.000e-04  25.0%
Macro                0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00   0.0%
Pad                  0.000000e+00 0.000000e+00 0.000000e+00 0.000000e+00   0.0%
Total                1.800e-03 6.000e-04 3.000e-08 2.400e-03 100.0%
"""

VCD = """\
$scope module activity_tb $end
$scope module dut $end
$var wire 4 ! result [3:0] $end
$var wire 1 " clk $end
$scope module u1 $end
$var wire 1 " CLK $end
$upscope $end
$upscope $end
$upscope $end
$enddefinitions $end
#100
b1111 !
0"
#120
1"
b1 !
#140
0"
b10 !
""".splitlines(keepends=True)


class PowerReportTest(unittest.TestCase):
    def test_results_and_cycles(self):
        vectors = [(3, 0xFFFF, 257)]
        line = f"{pow(3, 0xFFFF, 257)} {latency(0xFFFF)}"
        self.assertEqual(latency(0xFFFF), 594)
        self.assertEqual(check_results(vectors, [line]), [594])
        for bad in ([], [f"0 {594}"], [f"{pow(3, 0xFFFF, 257)} 593"]):
            with self.assertRaises(Unreadable):
                check_results(vectors, bad)

    def test_power_table(self):
        table = power_table(TABLE)
        self.assertEqual(table["registers"]["internal"], 1e-3)
        self.assertEqual(table["clock_tree"]["switching"], 3e-4)
        self.assertEqual(table["total"]["total"], 2.4e-3)
        with self.assertRaises(Unreadable):
            power_table(TABLE.replace("Total                1.800e-03", "Total                2.800e-03"))
        with self.assertRaises(Unreadable):
            power_table(TABLE.replace("Clock  ", "Clk    "))

    def test_annotation_and_activities(self):
        text = "Annotated 2 pin activities.\nvcd 2\nunannotated     0\n"
        self.assertEqual(annotation(text), {"vcd": 2, "unannotated": 0})
        nothing = "Annotated 0 pin activities.\nunannotated  2\n"
        self.assertEqual(annotation(nothing), {"vcd": 0, "unannotated": 2})
        self.assertEqual(activities("ACT u/Z 5.0e+07 0.500 clock\n"), {"u/Z": (5e7, 0.5, "clock")})

    def test_vectors_are_zero_extended(self):
        padded = [line.strip() for line in pad_vectors(VCD)]
        self.assertIn("b0001 !", padded)
        self.assertIn("b0010 !", padded)
        self.assertIn('1"', padded)

    def test_port_transitions(self):
        for lines in (VCD, list(pad_vectors(VCD))):
            changes, span = vcd_port_transitions(lines)
            self.assertEqual(span, 40)
            self.assertEqual(changes["clk"], 2)
            self.assertEqual([changes[f"result[{i}]"] for i in range(4)], [1, 2, 1, 1])
        self.assertNotIn("CLK", changes)


if __name__ == "__main__":
    unittest.main()
