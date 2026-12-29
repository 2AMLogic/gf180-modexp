#!/usr/bin/env python3
"""Cases of `postlayout_check.py` that need no PDK and no simulator.

The period every simulation gets must not come from the caller's environment,
and one invocation must not share or delete another's scratch files.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

# The ambient value of a caller, set before anything reads it.
os.environ["POSTLAYOUT_PERIOD_NS"] = "60"

import postlayout_check as check  # noqa: E402


class Period(unittest.TestCase):
    def periods_of(self, run) -> str:
        """The period the simulator process is given by `run`."""
        seen = []

        def fake(klt, path, run_dir, env):
            seen.append(env["POSTLAYOUT_PERIOD_NS"])
            return {"status": "pass", "passed_count": 1, "test_count": 1, "tests": []}, ""

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(
            check, "BUILD", Path(tmp) / "build"
        ), mock.patch.object(check, "run_klt_functional_verification", fake):
            run(Path(tmp))
        (period,) = seen
        return period

    def test_interface_and_probe_runs_ignore_the_ambient_period(self):
        self.assertEqual(self.periods_of(lambda out: check.simulate("klt", out, "x", {})), "40")

    def test_vector_runs_ignore_the_ambient_period(self):
        run = lambda out: check.vectors("klt", out, "x", Path("n.v"), [], None)
        self.assertEqual(self.periods_of(run), "40")

    def test_the_short_period_control_keeps_its_period(self):
        run = lambda out: check.vectors(
            "klt", out, "x", Path("n.v"), [], None, period=check.CONTROL_PERIOD_NS
        )
        self.assertEqual(self.periods_of(run), "20")

    def test_recorded_offsets_are_those_of_the_passed_period(self):
        for view in check.VIEWS:
            offsets = check.check_offsets(view)
            self.assertEqual(
                [offsets[k] for k in ("period_ns", "drive_ns", "reset_release_ns", "sample_ns")],
                [40, 20, 20, 20],
            )


class Scratch(unittest.TestCase):
    def test_each_invocation_gets_its_own_directory_and_deletes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(check, "BUILD_ROOT", Path(tmp)):
            kept = Path(tmp) / "evidence" / "kept"
            kept.parent.mkdir()
            kept.write_text("x")
            first = check.new_scratch()
            (first / "file").write_text("x")
            second = check.new_scratch()
            self.assertNotEqual(first, second)
            self.assertTrue(kept.is_file() and (first / "file").is_file())
            self.assertEqual(list(second.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
