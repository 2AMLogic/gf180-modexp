"""The ten interface checks of `test_modexp_interface.py`, at the post-layout
timing.

The tests are imported unchanged. Two things differ: the clock period, and the
asynchronous-reset observation, which waits `RESET_SETTLE_NS` instead of 1 ns.
Both are still before the next rising edge. The bench already drives, releases
reset and samples at the falling edge.
"""

from cocotb.triggers import ReadOnly, RisingEdge, Timer

import test_modexp_interface as bench_module
from postlayout_timing import RESET_SETTLE_NS, bench_period_ns, offsets

PERIOD_NS = bench_period_ns()
DRIVE_NS, RESET_RELEASE_NS, SAMPLE_NS = offsets(PERIOD_NS).values()

assert DRIVE_NS == RESET_RELEASE_NS == SAMPLE_NS == PERIOD_NS / 2


async def assert_reset_between_edges(self, after_ns: int, *, clk_high: bool):
    # No rising edge separates the strike from the sample: in the high half
    # the sample is before the falling edge, in the low half before the rise.
    assert 0 < after_ns and after_ns + RESET_SETTLE_NS < PERIOD_NS / 2, after_ns
    dut = self.dut
    if clk_high:
        await RisingEdge(dut.clk)
    await Timer(after_ns, unit="ns")
    dut.rst_n.value = 0
    dut.start.value = 0
    await Timer(RESET_SETTLE_NS, unit="ns")
    await ReadOnly()
    return bench_module.Sample(
        0,
        bench_module._resolved(dut.done, "done"),
        bench_module._value_or_none(dut.result),
    )


bench_module.CLK_PERIOD_NS = PERIOD_NS
bench_module.Bench.assert_reset_between_edges = assert_reset_between_edges

for _name, _test in list(vars(bench_module).items()):
    if _name.startswith("test_"):
        globals()[_name] = _test
# A leftover `_test` global would be discovered as an eleventh test.
del _name, _test
