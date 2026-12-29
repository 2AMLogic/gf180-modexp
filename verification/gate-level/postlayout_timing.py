"""Clock period and port offsets of the post-layout benches.

The same values serve both views. `$POSTLAYOUT_PERIOD_NS` replaces the period,
for the short-period control only; the offsets stay at half of it. `postlayout_check.py` checks them against the
input setup/hold, removal/recovery and clock-to-output figures of the signoff
STA record for each view, and records the margins. All offsets are in ns after
a rising `clk` edge; the falling edge is at 20 ns.
"""

import os

PERIOD_NS = int(os.environ.get("POSTLAYOUT_PERIOD_NS", "40"))
# Inputs change here.
DRIVE_NS = PERIOD_NS / 2
# `rst_n` is released here.
RESET_RELEASE_NS = PERIOD_NS / 2
# Outputs are read here.
SAMPLE_NS = PERIOD_NS / 2
# Time from an asynchronous `rst_n` fall to reading the outputs.
RESET_SETTLE_NS = 10
