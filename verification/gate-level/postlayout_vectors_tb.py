"""The bit-exact cross-check of `cross_check_tb.py`, at the post-layout timing.

The vectors, the comparison with `pow` and the transcript are those of
`cross_check_tb.test_cross_check`, run unchanged. Its clock period, reset and
start/done driver are replaced here: its own drive inputs on the rising edge,
which violates input hold once the netlist has delays.
"""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly

import cross_check_tb
from postlayout_timing import bench_period_ns, offsets

PERIOD_NS = bench_period_ns()
DRIVE_NS, RESET_RELEASE_NS, SAMPLE_NS = offsets(PERIOD_NS).values()

# Everything below happens at the falling edge.
assert DRIVE_NS == RESET_RELEASE_NS == SAMPLE_NS == PERIOD_NS / 2


def _resolved(handle, name: str) -> int:
    value = handle.value
    assert value.is_resolvable, f"`{name}` carries an unresolved bit: {value}"
    return int(value)


async def reset(dut):
    dut.rst_n.value = 0
    dut.start.value = 0
    dut.base_in.value = 0
    dut.exp_in.value = 0
    dut.mod_in.value = 0
    for _ in range(3):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await FallingEdge(dut.clk)
    await ReadOnly()
    assert (_resolved(dut.done, "done"), _resolved(dut.result, "result")) == (0, 0)


async def run_modexp(dut, base, exp, mod, timeout_cycles=20000):
    """One start/done handshake. `done` is checked for X/Z in every cycle and
    `result` on the `done` cycle; while busy the contract leaves it open."""
    await FallingEdge(dut.clk)
    dut.base_in.value = base
    dut.exp_in.value = exp
    dut.mod_in.value = mod
    dut.start.value = 1
    await FallingEdge(dut.clk)
    dut.start.value = 0
    for _ in range(timeout_cycles):
        await ReadOnly()
        if _resolved(dut.done, "done"):
            return _resolved(dut.result, "result")
        await FallingEdge(dut.clk)
    raise RuntimeError(f"modexp({base}, {exp}, {mod}) did not assert done")


cross_check_tb.Clock = lambda signal, _period, unit: Clock(signal, PERIOD_NS, unit=unit)
cross_check_tb._reset = reset
cross_check_tb._run_modexp = run_modexp
test_cross_check = cross_check_tb.test_cross_check
