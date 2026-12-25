#!/usr/bin/env python3
"""Self-test of how `equiv_check.py` reaches a verdict. Needs Python alone.

It does not run the proof. It checks that only an explicit success line proves
a point, so that nothing else, a timeout included, can give `equivalent`:

    python3 verification/formal/test_equiv_check.py
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import equiv_check  # noqa: E402

PROVEN = "SAT proof finished - no model found: SUCCESS!\n"
REFUTED = "SAT proof finished - model found: FAIL!\n"
TIMEOUT = "Interrupted SAT solver: TIMEOUT!\n"


def section(name: str, text: str) -> str:
    return f"@@BEGIN {name}\n\n{text}\n@@END {name}\n"


def verdict_of(*texts: str) -> str:
    names = [f"p{i}" for i in range(len(texts))]
    log = "".join(section(n, t) for n, t in zip(names, texts))
    return equiv_check.verdict(equiv_check.classify(log, names))


class Verdict(unittest.TestCase):
    def test_all_proven(self) -> None:
        self.assertEqual(verdict_of(PROVEN, PROVEN), "equivalent")

    def test_a_counterexample(self) -> None:
        self.assertEqual(verdict_of(PROVEN, REFUTED, TIMEOUT), "not_equivalent")

    def test_a_timeout_is_inconclusive(self) -> None:
        self.assertEqual(verdict_of(PROVEN, TIMEOUT), "inconclusive")

    def test_an_unrecognized_message_is_inconclusive(self) -> None:
        self.assertEqual(verdict_of(PROVEN, "something else"), "inconclusive")

    def test_a_point_missing_from_the_log_is_unknown(self) -> None:
        log = section("p0", PROVEN) + "@@BEGIN p1\n" + PROVEN
        self.assertEqual(
            equiv_check.classify(log, ["p0", "p1", "p2"]),
            {"p0": "proven", "p1": "unknown", "p2": "unknown"},
        )

    def test_no_points_is_not_a_pass(self) -> None:
        self.assertEqual(equiv_check.verdict({}), "inconclusive")

    def test_exit_codes_differ(self) -> None:
        self.assertEqual(equiv_check.EXIT["equivalent"], 0)
        self.assertNotIn(0, (equiv_check.EXIT["not_equivalent"], equiv_check.EXIT["inconclusive"]))


class Setup(unittest.TestCase):
    def test_the_committed_map_covers_the_rtl_states(self) -> None:
        codes = equiv_check.load_state_codes()
        self.assertEqual(sorted(codes), list(range(6)))
        self.assertEqual(sorted(codes.values()), list(range(6)))

    def test_a_map_that_is_not_one_hot_is_refused(self) -> None:
        document = json.loads(equiv_check.STATE_MAP.read_text())
        document["gate_bit_of_rtl_state"]["S_IDLE"] = 1
        with tempfile.TemporaryDirectory() as scratch:
            bad = Path(scratch) / "map.json"
            bad.write_text(json.dumps(document))
            with self.assertRaises(equiv_check.CheckError):
                equiv_check.load_state_codes(bad)

    def test_a_missing_yosys_is_an_error_not_a_skip(self) -> None:
        with mock.patch.object(equiv_check.shutil, "which", return_value=None):
            with tempfile.TemporaryDirectory() as scratch:
                with self.assertRaises(equiv_check.CheckError):
                    equiv_check.run_yosys("", Path(scratch), None)


if __name__ == "__main__":
    unittest.main()
