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
    parasitic_coverage,
    power_table,
    supply_only_spef,
    tcl_word,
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

    def test_parasitic_coverage(self):
        text = (
            "Found 1 unannotated drivers.\n clkload0/ZN\nFound 0 partially unannotated drivers.\n"
            "CONN clkload0/ZN 0\nCONN u1/Z 2\n"
        )
        self.assertEqual(
            parasitic_coverage(text), {"unannotated": ["clkload0/ZN"], "partially_unannotated": []}
        )
        for bad in (
            text.replace("clkload0/ZN 0", "clkload0/ZN 1"),  # it has a load
            text.replace("CONN clkload0/ZN 0\n", ""),  # its load is unknown
            text.replace("Found 1 un", "Found 2 un"),  # the list is incomplete
            text.replace("Found 0 partially unannotated drivers.", "Found 1 partially unannotated drivers.\n u1/Z"),
            "",
        ):
            with self.assertRaises(Unreadable):
                parasitic_coverage(bad)

    def test_partially_unannotated_driver_lists_its_loads(self):
        # As OpenROAD prints it: the missing load sits under its driver.
        text = (
            "Found 0 unannotated drivers.\nFound 1 partially unannotated drivers.\n"
            " _0578_/ZN\n  _0579_/A2\n"
            "CONN _0578_/ZN 2\nCONN _0579_/A2 2\n"
        )
        with self.assertRaises(Unreadable) as caught:
            parasitic_coverage(text)
        self.assertIn("1 connected drivers are partially unannotated", str(caught.exception))
        self.assertIn("_0578_/ZN (missing loads: _0579_/A2)", str(caught.exception))

    def test_supply_only_spef(self):
        head = "*NAME_MAP\n*1 VDD\n*2 VSS\n*3 a\n"
        nets = [f"*D_NET *{i} 0\n*END\n" for i in (1, 2, 3)]
        kept = supply_only_spef(head + "".join(nets))
        self.assertIn(nets[0], kept)
        self.assertNotIn("*D_NET *3", kept)
        with self.assertRaises(Unreadable):
            supply_only_spef(head + nets[2])

    def test_tcl_word(self):
        self.assertEqual(tcl_word("/a/PDK installs/$x[1]{"), r"/a/PDK\ installs/\$x\[1\]\{")
        with self.assertRaises(Unreadable):
            tcl_word("a\nb")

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
