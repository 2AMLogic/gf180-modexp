"""Measure when the outputs move, to tell an annotated run from a zero-delay one.

Writes, to `$POSTLAYOUT_PROBE`, the time from each rising `clk` edge to every
change of `done` and `result` over a few computations, and the time from
`rst_n` falling between edges to the last output change. Without delays all of
these are 0.
"""

import json
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge, Timer, ValueChange
from cocotb.utils import get_sim_time

from postlayout_timing import bench_period_ns
from postlayout_vectors_tb import reset, run_modexp

PERIOD_NS = bench_period_ns()
VECTORS = ((3, 5, 13), (65534, 65535, 65535), (2, 32769, 13), (1234, 54321, 60001))


@cocotb.test()
async def test_output_delays(dut):
    cocotb.start_soon(Clock(dut.clk, PERIOD_NS, unit="ns").start())
    await reset(dut)

    edge = 0.0
    changes = []

    async def edges():
        nonlocal edge
        while True:
            await RisingEdge(dut.clk)
            edge = get_sim_time("ns")

    async def watch(name):
        while True:
            await ValueChange(getattr(dut, name))
            changes.append((name, round(get_sim_time("ns") - edge, 3)))

    tasks = [cocotb.start_soon(edges())]
    tasks += [cocotb.start_soon(watch(name)) for name in ("done", "result")]
    for operands in VECTORS:
        assert await run_modexp(dut, *operands) == pow(*operands)
    for task in tasks:
        task.cancel()

    # Asynchronous reset with a non-zero result on the port.
    await FallingEdge(dut.clk)
    await Timer(3, unit="ns")
    await ReadOnly()
    before = int(dut.result.value)
    assert before != 0
    await Timer(1, unit="ns")
    struck = get_sim_time("ns")
    moved = []

    async def watch_reset():
        while True:
            await ValueChange(dut.result)
            moved.append(round(get_sim_time("ns") - struck, 3))

    task = cocotb.start_soon(watch_reset())
    dut.rst_n.value = 0
    await Timer(10, unit="ns")
    task.cancel()
    assert int(dut.result.value) == 0 and moved

    clock = [t for _, t in changes]
    with open(os.environ["POSTLAYOUT_PROBE"], "w", encoding="utf-8") as out:
        json.dump(
            {
                "clock_to_output_ns": {"min": min(clock), "max": max(clock), "changes": len(clock)},
                "reset_to_result_ns": {"first": moved[0], "last": moved[-1]},
            },
            out,
            indent=2,
        )
        out.write("\n")
