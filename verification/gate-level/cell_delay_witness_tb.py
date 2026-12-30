"""Measure the GF180 issue-42 witnesses at the DUT pins, including the pre-edge window."""

import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import Timer, ValueChange
from cocotb.utils import get_sim_time


@cocotb.test()
async def measure(dut):
    # Independent of the model preparation. Rise/fall typ values (ps) read
    # from the original _0880_ and _1148_ SDF blocks at 590eeb2.
    xnor = hasattr(dut, "A3")
    cases = []
    if xnor:
        timing = {
            (0, 0): (2321, 2124),
            (0, 1): (2744, 2534),
            (1, 0): (1221, 1673),
            (1, 1): (2289, 1448),
        }
        for (a2, a3), (rise, fall) in timing.items():
            for end, delay in ((1, rise), (0, fall)):
                a1 = 1 ^ a2 ^ a3 ^ end  # A1 after the edge
                cases.append(({"A2": a2, "A3": a3}, a1, end, delay))
    else:
        # Neighboring state on the same pin pair. Its positive fall delay
        # distinguishes state selection from a zero-delay OAI22 model.
        cases.append(({"A2": 0, "B1": 1, "B2": 0}, 1, 0, 5))
        cases.append(({"A2": 0, "B1": 1, "B2": 1}, 1, 0, -43))

    async def watch(pin, events):
        while True:
            await ValueChange(pin)
            events.append((int(get_sim_time(unit="ps")), str(pin.value)))

    inputs, outputs, rows = [], [], []
    cocotb.start_soon(watch(dut.A1, inputs))
    cocotb.start_soon(watch(dut.ZN, outputs))
    for side, new_a1, new_zn, expected in cases:
        for name, value in side.items():
            getattr(dut, name).value = value
        dut.A1.value = 1 - new_a1
        await Timer(20, unit="ns")
        assert int(dut.ZN.value) == 1 - new_zn
        inputs.clear()
        outputs.clear()
        await Timer(5, unit="ns")  # observe before the input edge as well
        dut.A1.value = new_a1
        await Timer(20, unit="ns")
        assert len(inputs) == len(outputs) == 1, (inputs, outputs)
        t_in, a1 = inputs[0]
        t_out, zn = outputs[0]
        assert (a1, zn) == (str(new_a1), str(new_zn))
        rows.append(
            {
                "side": side,
                "a1": int(a1),
                "zn": int(zn),
                "input_ps": t_in,
                "output_ps": t_out,
                "measured_ps": t_out - t_in,
                "expected_ps": expected,
            }
        )

    Path(os.environ["CELL_DELAY_MEASUREMENTS"]).write_text(
        json.dumps(rows, indent=2) + "\n"
    )
    mismatches = [r for r in rows if r["measured_ps"] != r["expected_ps"]]
    assert not mismatches, mismatches
