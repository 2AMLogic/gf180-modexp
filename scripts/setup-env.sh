#!/usr/bin/env bash
#
# Create .venv with the pinned tools the verification checks need:
#   klt     from the commit in layout/toolchain.json (`klt_install`)
#   cocotb  from verification/requirements.txt
#
# CI and a local checkout both use this script, so they install the same pins.
# Icarus Verilog is a system package; this script only reports whether it is
# there. Set PYTHON to choose the interpreter (default: python3).
#
# Exit codes: 0 installed; 1 the pins disagree or klt does not run; otherwise
# the exit code of the venv or pip step that failed.

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

klt_install="$("${PYTHON:-python3}" - <<'PY'
import json
import sys

pin = json.load(open("layout/toolchain.json", encoding="utf-8"))
if pin["klt_install"].rpartition("@")[2] != pin["klt_last_verified_commit"]:
    sys.exit("FATAL: layout/toolchain.json: klt_install and klt_last_verified_commit disagree")
print(pin["klt_install"])
PY
)"

"${PYTHON:-python3}" -m venv .venv
.venv/bin/python3 -m pip install --quiet --disable-pip-version-check \
  "${klt_install}" -r verification/requirements.txt

.venv/bin/python3 --version
.venv/bin/klt --version
.venv/bin/python3 -m pip list --disable-pip-version-check 2>/dev/null | grep -iE '^(cocotb|klayout) '
if command -v iverilog >/dev/null 2>&1; then
  iverilog -V 2>/dev/null | sed -n 1p
else
  echo "MISSING: iverilog. Install Icarus Verilog (Debian/Ubuntu: apt-get install iverilog)." >&2
fi
