#!/usr/bin/env python3
"""Self-test of the `pdk` block `netlist_check.py` puts in its klt request.

`klt functional-verification` takes the cell models from `$PDK_ROOT`, and only
when that is unset does it search its own roots (`~/.ciel`, `~/.volare`, ...).
It refuses to choose when a later root also holds the variant, so on a host
with two installs the request has to pin the one `$PDK_ROOT` names (issue #9).
The checkout is only read. Needs Python alone; the cases that hand the block to
klt's own validator are skipped when klt is not installed:

    python3 verification/gate-level/test_netlist_check.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

GATE_LEVEL = Path(__file__).resolve().parent
sys.path[:0] = [str(GATE_LEVEL.parent), str(GATE_LEVEL)]

from _repo_utils import reexec_into_venv_if_needed
from netlist_check import build_request

REPORT = Path("/synth/synthesize.json")
NETLIST = Path("/synth/modexp_synth.v")
VARIANT = "gf180mcuD"
CELL_LIBRARY = "gf180mcu_fd_sc_mcu9t5v0"


def klt_pdk_validator():
    """klt's `request.pdk` validator, or `None` when klt is not installed."""
    try:
        from klayout_tools.functional_verification_pdk import validate_pdk_request_block
    except ImportError:
        return None
    return validate_pdk_request_block


class PdkBlock(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory(prefix="modexp-netlist-check-")
        self.addCleanup(scratch.cleanup)
        self.scratch = Path(scratch.name)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.scratch)
        environ = mock.patch.dict(os.environ)
        environ.start()
        self.addCleanup(environ.stop)
        os.environ.pop("PDK_ROOT", None)

    def block(self) -> dict:
        return build_request(REPORT, NETLIST, 0)["pdk"]

    def test_pins_a_relative_pdk_root_as_an_absolute_path(self) -> None:
        os.environ["PDK_ROOT"] = "../pdk"
        self.assertEqual(self.block()["root"], str(self.scratch.parent / "pdk"))

    def test_pins_an_absolute_pdk_root_as_it_is(self) -> None:
        os.environ["PDK_ROOT"] = "/opt/pdk"
        self.assertEqual(self.block()["root"], "/opt/pdk")

    def test_expands_home_in_pdk_root(self) -> None:
        os.environ["PDK_ROOT"] = "~/pdk"
        self.assertEqual(self.block()["root"], os.path.expanduser("~/pdk"))

    def test_no_root_without_pdk_root(self) -> None:
        self.assertIsNone(self.block().get("root"))

    def test_no_root_for_an_empty_pdk_root(self) -> None:
        os.environ["PDK_ROOT"] = ""
        self.assertIsNone(self.block().get("root"))

    def test_the_rest_of_the_block_is_unchanged(self) -> None:
        os.environ["PDK_ROOT"] = "/opt/pdk"
        self.assertEqual(
            self.block(),
            {"variant": VARIANT, "cell_library": CELL_LIBRARY, "root": "/opt/pdk"},
        )

    def test_klt_accepts_the_block_with_a_root(self) -> None:
        validate = klt_pdk_validator()
        if validate is None:
            self.skipTest("klt is not installed; run ./scripts/setup-env.sh")
        os.environ["PDK_ROOT"] = "/opt/pdk"
        parsed = validate(self.block(), str(self.scratch))
        self.assertEqual(
            (parsed.variant, parsed.cell_library, parsed.root),
            (VARIANT, CELL_LIBRARY, "/opt/pdk"),
        )

    def test_klt_does_not_anchor_the_root_to_the_request_file(self) -> None:
        validate = klt_pdk_validator()
        if validate is None:
            self.skipTest("klt is not installed; run ./scripts/setup-env.sh")
        os.environ["PDK_ROOT"] = "pdk"
        block = self.block()
        roots = {
            validate(block, str(request_dir)).root
            for request_dir in (self.scratch, self.scratch / "a", "/")
        }
        self.assertEqual(roots, {str(self.scratch / "pdk")})

    def test_klt_accepts_the_block_without_a_root(self) -> None:
        validate = klt_pdk_validator()
        if validate is None:
            self.skipTest("klt is not installed; run ./scripts/setup-env.sh")
        parsed = validate(self.block(), str(self.scratch))
        self.assertIsNone(parsed.root)
        self.assertEqual((parsed.variant, parsed.cell_library), (VARIANT, CELL_LIBRARY))


if __name__ == "__main__":
    reexec_into_venv_if_needed(Path(__file__), "TEST_NETLIST_CHECK_NO_REEXEC")
    unittest.main()
