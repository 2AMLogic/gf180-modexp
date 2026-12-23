#!/usr/bin/env python3
"""Self-test of `check_reuse_lock.py`: the pin check has to be able to fail.

Each case copies `reuse.lock.json` and the files it pins to a temporary
directory, damages the copy, and runs the real command on it with `--root`.
The checkout itself is only read. Needs Python alone:

    python3 verification/test_check_reuse_lock.py
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CHECK = REPO_ROOT / "verification" / "check_reuse_lock.py"
LOCK = "reuse.lock.json"
RTL = "rtl/modexp.v"


def flip_one_byte(path: Path) -> None:
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 0x01
    path.write_bytes(data)


class CheckReuseLock(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory(prefix="modexp-reuse-lock-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        shutil.copyfile(REPO_ROOT / LOCK, self.root / LOCK)
        self.lock = json.loads((self.root / LOCK).read_text(encoding="utf-8"))
        self.files = [f for entry in self.lock["imports"] for f in entry["files"]]
        for name in {f["local"] for f in self.files} | {
            f["diverged"] for f in self.files if "diverged" in f
        }:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / name, self.root / name)

    def check(self) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(CHECK), "--root", str(self.root)],
            check=False,
            capture_output=True,
            text=True,
        )

    def write_lock(self) -> None:
        (self.root / LOCK).write_text(json.dumps(self.lock), encoding="utf-8")

    def entry(self, local: str) -> dict:
        return next(f for f in self.files if f["local"] == local)

    def assert_fails(self, *mentions: str) -> None:
        done = self.check()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        for text in mentions:
            self.assertIn(text, done.stderr)

    def test_an_undamaged_copy_passes(self) -> None:
        done = self.check()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn(RTL, done.stdout)

    def test_one_changed_byte_in_any_pinned_file_fails(self) -> None:
        for name in (f["local"] for f in self.files):
            with self.subTest(file=name):
                pristine = (self.root / name).read_bytes()
                flip_one_byte(self.root / name)
                self.assert_fails(name, hashlib.sha256(pristine).hexdigest())
                (self.root / name).write_bytes(pristine)

    def test_a_missing_pinned_file_fails(self) -> None:
        (self.root / RTL).unlink()
        self.assert_fails(RTL)

    def test_an_edited_rtl_fails_even_when_the_lock_records_the_edit(self) -> None:
        flip_one_byte(self.root / RTL)
        entry = self.entry(RTL)
        entry["local_sha256"] = hashlib.sha256(
            (self.root / RTL).read_bytes()
        ).hexdigest()
        entry["diverged"] = LOCK
        self.write_lock()
        self.assert_fails(RTL, "sky130-modexp")

    def test_a_divergence_that_names_no_document_fails(self) -> None:
        entry = next(f for f in self.files if f["local"] != RTL)
        entry["sha256"] = "0" * 64
        for named in (None, "verification/no-such-file.md"):
            with self.subTest(diverged=named):
                entry.pop("diverged", None)
                if named is not None:
                    entry["diverged"] = named
                self.write_lock()
                self.assert_fails(entry["local"], "diverged")

    def test_a_lock_that_does_not_pin_the_rtl_fails(self) -> None:
        for imports in (
            [],
            [
                {**e, "files": [f for f in e["files"] if f["local"] != RTL]}
                for e in self.lock["imports"]
            ],
        ):
            with self.subTest(imports=len(imports)):
                self.lock["imports"] = imports
                self.write_lock()
                self.assert_fails(RTL)

    def test_a_malformed_lock_fails_without_a_traceback(self) -> None:
        self.lock["imports"][0]["commit"] = "main"
        cases = {
            "not JSON": "{",
            "a branch for a commit": json.dumps(self.lock),
            "no file entries": json.dumps({"schema": 1, "imports": [{}]}),
        }
        for label, text in cases.items():
            with self.subTest(label):
                (self.root / LOCK).write_text(text, encoding="utf-8")
                self.assert_fails(LOCK)
                self.assertNotIn("Traceback", self.check().stderr)


if __name__ == "__main__":
    unittest.main()
