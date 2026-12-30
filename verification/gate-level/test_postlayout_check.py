#!/usr/bin/env python3
"""Cases of `postlayout_check.py` that need no PDK and no simulator.

A delay probe counts only if it passed and, with an SDF, measured delays. An
SDF report has to name the file supplied, in or out of a git-ignored directory.
The period every simulation gets must not come from the caller's environment,
and one invocation must not share or delete another's scratch files.

A measured arc delay one tick off the SDF's fails, the second SDF export keeps
the quoting of `klt`'s script, and the checksums list files only.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

# The ambient value of a caller, set before anything reads it. The runner must
# not parse it at all.
os.environ["POSTLAYOUT_PERIOD_NS"] = "40.0"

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


class Annotation(unittest.TestCase):
    """`klt` gives a null path for a git-ignored file and its path otherwise."""

    def report(self, path, sha256) -> dict:
        return {"environment": {"sdf": {"annotated": True, "file": {"path": path, "sha256": sha256}}}}

    def check_location(self, parent: Path, ignored: bool):
        parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as tmp:
            sdf = Path(tmp) / "x.sdf"
            sdf.write_text("x")
            path = None if ignored else check.rel(sdf)
            digest = check.sha256_of(sdf)
            check.require_annotated("x", self.report(path, digest), sdf)
            other = check.rel(sdf) if ignored else None
            for wrong in (self.report(path, "sha256:" + "0" * 64), self.report(other, digest)):
                with self.assertRaises(check.FlowError):
                    check.require_annotated("x", wrong, sdf)

    def test_an_sdf_in_a_git_ignored_evidence_directory(self):
        # Outside this invocation's scratch directory.
        self.check_location(check.BUILD_ROOT, ignored=True)

    def test_an_sdf_in_a_directory_git_does_not_ignore(self):
        self.check_location(check.ROOT / "verification", ignored=False)


class Probe(unittest.TestCase):
    DELAYED = {"clock_to_output_ns": {"min": 4.0, "max": 4.6}, "reset_to_result_ns": {"first": 0.9, "last": 1.1}}
    ZERO = {"clock_to_output_ns": {"min": 0.0, "max": 0.0}, "reset_to_result_ns": {"first": 0.0, "last": 0.0}}

    def probe(self, passed: int, measured: dict | None):
        """A zero-delay probe whose bench writes `measured` and then reports `passed`."""
        def fake(klt, out, name, request, env):
            if measured is not None:
                Path(env["POSTLAYOUT_PROBE"]).write_text(json.dumps(measured))
            return {"status": "pass" if passed else "fail", "passed_count": passed,
                    "test_count": 1, "failed_count": 1 - passed, "skipped_count": 0}

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(check, "simulate", fake):
            return check.probe("klt", Path(tmp), "x", [], None)

    def test_a_failed_probe_is_rejected_even_with_measurements(self):
        with self.assertRaises(check.FlowError):
            self.probe(0, self.ZERO)

    def test_a_probe_without_measurements_is_rejected(self):
        with self.assertRaises(check.FlowError):
            self.probe(1, None)

    def test_a_passing_probe_gives_its_measurements(self):
        self.assertEqual(self.probe(1, self.ZERO), self.ZERO)

    def test_an_annotated_variant_has_to_measure_delays(self):
        check.require_delayed("x", self.DELAYED)
        for key in self.ZERO:
            with self.assertRaises(check.FlowError):
                check.require_delayed("x", {**self.DELAYED, key: self.ZERO[key]})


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


class Arcs(unittest.TestCase):
    def test_a_delay_one_tick_off_is_different(self):
        expected = {"a": 0.468, "b": 2.289}
        self.assertEqual(check.different_delays(expected, {"a": [0.468], "b": [2.289]}), {})
        for wrong in (0.469, 0.467):
            found = check.different_delays(expected, {"a": [0.468, wrong], "b": [2.289]})
            self.assertEqual(list(found), ["a"])


class Export(unittest.TestCase):
    def test_the_second_export_runs_the_script_with_its_quoting(self):
        with tempfile.TemporaryDirectory(prefix="chip project ") as tmp:
            out = Path(tmp)
            work = out / "build/sta-v/.klt/sta"
            first = work / "modexp.v.sdf"
            command = f'write_sdf -corner v "{first}"\n'

            def fake_klt(klt, sub, path, report):
                work.mkdir(parents=True)
                first.write_text("disabled arcs")
                (work / "sta_v.tcl").write_text(command)
                return {
                    "provenance": {"input": {"content_hash": check.sha256_of(check.DEF)}},
                    "spef_content_hash": check.sha256_of(check.SPEF),
                    "sdf": {"content_hash": check.sha256_of(first)},
                }

            def fake_openroad(args, **kwargs):
                self.assertEqual(
                    Path(args[-1]).read_text(), "set sta_preset_clear_arcs_enabled 1\n" + command
                )
                first.write_text("enabled arcs")
                return subprocess.CompletedProcess(args, 0, "", "")

            with mock.patch.object(check, "BUILD", out / "build"), mock.patch.object(
                check, "run_klt", fake_klt
            ), mock.patch.object(check.subprocess, "run", fake_openroad):
                exports = check.export_sdf("klt", "v", out)
            self.assertEqual(exports, {"klt": "disabled arcs", "arcs": "enabled arcs"})


class Checksums(unittest.TestCase):
    def test_an_evidence_directory_that_holds_the_scratch_directory(self):
        # `--out` at BUILD_ROOT and above it, and below it.
        for root, evidence in (("e", "e"), ("e/post-layout", "e"), ("e", "e/evidence")):
            with self.subTest(root=root, out=evidence), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / evidence
                out.mkdir(parents=True)
                with mock.patch.object(check, "BUILD_ROOT", Path(tmp) / root):
                    check.new_scratch()
                (out / "summary.json").write_text("x")
                check.write_checksums(out)
                lines = (out / "sha256sums.txt").read_text().splitlines()
                self.assertEqual([line.split()[1] for line in lines], ["summary.json"])


if __name__ == "__main__":
    unittest.main()
