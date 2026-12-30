"""Measure the delay of every arc of every cell instance.

Runs on the harness of `postlayout_arcs.py`. For a combinational cell every
input is toggled under every value of its other inputs; a flip-flop is clocked,
reset and set. Each output change is timed from the input edge that caused it
and written to `$POSTLAYOUT_ARCS_OUT` as `{"instance pin>out rise|fall":
[delays in ns]}`. `$POSTLAYOUT_ARCS_TABLE` is the harness's pin table.
"""

import itertools
import json
import os

import cocotb
import cocotb.types
from cocotb.triggers import Timer, ValueChange
from cocotb.utils import get_sim_time

# Longer than any cell delay.
STEP_NS = 50


@cocotb.test()
async def test_every_arc(dut):
    with open(os.environ["POSTLAYOUT_ARCS_TABLE"], encoding="utf-8") as handle:
        table = json.load(handle)
    ni = len(dut.i)
    owner = {bit: (e["name"], pin) for e in table for pin, bit in e["outputs"].items()}
    drive = ["0"] * ni
    measured: dict = {}
    events: list = []

    async def watch():
        previous = str(dut.o.value)[::-1]
        while True:
            await ValueChange(dut.o)
            now = str(dut.o.value)[::-1]
            when = get_sim_time("ns")
            events.extend((bit, a, b, when) for bit, (a, b) in enumerate(zip(previous, now)) if a != b)
            previous = now

    def apply(values: dict):
        for bit, value in values.items():
            drive[bit] = str(value)
        dut.i.value = cocotb.types.LogicArray("".join(reversed(drive)))

    async def step(values: dict, causes: dict | None = None):
        """Change `values`; `causes` names the arc source per instance."""
        events.clear()
        start = get_sim_time("ns")
        apply(values)
        await Timer(STEP_NS, unit="ns")
        for bit, old, new, when in events:
            name, out = owner[bit]
            if causes and name in causes and old in "01" and new in "01":
                key = f"{name} {causes[name]}>{out} {'rise' if new == '1' else 'fall'}"
                measured.setdefault(key, set()).add(round(when - start, 3))

    dut.i.value = cocotb.types.LogicArray("0" * ni)
    cocotb.start_soon(watch())
    await Timer(STEP_NS, unit="ns")

    flops = [e for e in table if "CLK" in e["inputs"]]
    gates = [e for e in table if "CLK" not in e["inputs"]]

    for index in range(max(len(e["inputs"]) for e in gates)):
        active = [e for e in gates if index < len(e["inputs"])]
        for side in itertools.product((0, 1), repeat=max(len(e["inputs"]) for e in active) - 1):
            for start in (0, 1):
                setup, edge, causes = {}, {}, {}
                for e in active:
                    pins = sorted(e["inputs"])
                    pin = pins[index]
                    others = [p for p in pins if p != pin]
                    setup.update({e["inputs"][p]: v for p, v in zip(others, side)})
                    setup[e["inputs"][pin]] = start
                    edge[e["inputs"][pin]] = 1 - start
                    causes[e["name"]] = pin
                await step(setup)
                await step(edge, causes)

    def pins(name, value):
        return {e["inputs"][name]: value for e in flops if name in e["inputs"]}

    asynchronous = ("RN", "SETN")
    idle = {**pins("RN", 1), **pins("SETN", 1)}
    for data in (0, 1, 0):
        await step({**idle, **pins("CLK", 0), **pins("D", data)})
        await step(pins("CLK", 1), {e["name"]: "CLK" for e in flops})
    for control in asynchronous:
        users = [e for e in flops if control in e["inputs"]]
        for clock in (0, 1):
            for data in (0, 1):
                # Load the value the control has to change, then strike.
                load = 1 if control == "RN" else 0
                await step({**idle, **pins("CLK", 0), **pins("D", load)})
                await step(pins("CLK", 1))
                await step(pins("CLK", clock))
                await step(pins("D", data))
                await step(pins(control, 0), {e["name"]: control for e in users})
                await step(pins(control, 1))

    with open(os.environ["POSTLAYOUT_ARCS_OUT"], "w", encoding="utf-8") as out:
        json.dump({k: sorted(v) for k, v in sorted(measured.items())}, out, indent=1)
        out.write("\n")
