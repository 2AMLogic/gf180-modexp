"""Clock period and port offsets of the post-layout benches.

The same values serve both views. `postlayout_check.py`
sets `$POSTLAYOUT_PERIOD_NS` for every run it starts (the default period, or the
short one of the control), so a value from the caller's environment never reaches
a bench. The offsets stay at half the period. The runner checks them against the
input setup/hold, removal/recovery and clock-to-output figures of the signoff
STA record for each view, and records the margins. All offsets are in ns after
a rising `clk` edge; the falling edge is at 20 ns.
"""

import os

DEFAULT_PERIOD_NS = 40


def offsets(period_ns: int) -> dict:
    """Where the bench drives, releases reset and samples at `period_ns`."""
    return {
        # Inputs change here.
        "drive_ns": period_ns / 2,
        # `rst_n` is released here.
        "reset_release_ns": period_ns / 2,
        # Outputs are read here.
        "sample_ns": period_ns / 2,
    }


def bench_period_ns() -> int:
    """The period the runner gave this simulator process. Only a bench calls
    this: the runner imports the module too and must not read the variable."""
    return int(os.environ.get("POSTLAYOUT_PERIOD_NS", DEFAULT_PERIOD_NS))


# Time from an asynchronous `rst_n` fall to reading the outputs.
RESET_SETTLE_NS = 10
