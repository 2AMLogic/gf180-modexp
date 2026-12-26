# gf180-modexp

An RSA modular-exponentiation core on the [gf180mcu](https://github.com/google/gf180mcu-pdk) open PDK,
designed by AI agents driving
[klayout-tools](https://github.com/2AMLogic/klayout-tools) and the open-source
flow — cocotb + Icarus for verification, Yosys and OpenROAD for implementation.

It computes `base^exp mod m` by square-and-multiply over one shared, bit-serial
modular multiplier, and its answer is checked bit for bit against Python's
`pow(base, exp, mod)`. It is the GF180 port of
[`sky130-modexp`](https://github.com/2AMLogic/sky130-modexp): the RTL is taken
from that repo at a pinned commit, and everything that depends on the process is
redone here.

## Status

```
Area (measured, post-layout): not yet measured
Design stage: spec
```

<!-- The two fields above are correct as they stand for a repo where nothing is
     built yet, so there is nothing to fill in here — only to keep current. They
     are a fixed-location summary a chip-level integrator reads without parsing
     the prose below, so the keys, their spelling, and their order do not change.

     Area (measured, post-layout): the as-built area of a DRC-clean,
     LVS-matched layout, as a number with units (e.g. 1.059 mm²), taken from
     this repo's own committed measurement. Never a target, a plan, or an
     estimate — the ratified bound is the AREA row of the target-specification
     table below. Until a layout exists, the literal "not yet measured".

     Design stage: exactly one token, from this ladder, in order —
     spec | schematic-sim | layout-DRC-LVS-clean | extracted-verified | silicon
     — describing what this repo has produced and recorded evidence for, never
     what it is aiming at. One token; not a range, not a hedge, not prose. -->

**Specification phase.** The RTL is in `rtl/modexp.v`, a byte-for-byte copy from
`sky130-modexp` at the commit pinned in `reuse.lock.json`. CI checks it bit for
bit against Python's `pow` at widths 4, 6, 8 and 16, checks its interface, and
shows that seeded faults are caught
([how to reproduce](verification/README.md)). The core has been synthesized on
`gf180mcu_fd_sc_mcu9t5v0` and timed before layout at five 3.3 V corners
([record](verification/records/synthesis-baseline/records/20261223-082806-7495a2d.md)). It has been placed, routed and checked for DRC
([record](verification/records/place-and-route/records/20261225-121815-f3160b0.md)), and the routed layout timed at the same corners (records in
[`verification/records/signoff-sta/`](verification/records/signoff-sta/records/)). On the routed layout, LVS matches in signal and power and the supply check is clean; no antenna result is claimed
([record](verification/records/lvs-supply/records/20261225-153438-368d7b6.md)). It is not signed off: the [signoff report](signoff/README.md) claims no tier. Nothing has been taped out.

**Not being built yet:**

- **No sky130 result carries over.** Cell count, clock rate, area, DRC and LVS
  results measured on sky130 say nothing about GF180. Each is measured again here.
- **No clock rate is ratified.** The clock row below is a proposal that issue #1
  decides. The measured timing is in the records above.
- **No side-channel protection.** Latency and switching activity may depend on
  the operands. The core must not be used with secret exponents without a
  separate review.
- **No Montgomery variant and no width above 16 bits** in the first version.

## Built agent-native

Every specification, decision record, testbench, and line of documentation in
this repo is produced by AI agents working from a ratified spec and an
append-only evidence trail — not human-authored work that agents merely
assisted with. Verification is the product: every claim traces to a recorded
result. Where the agents hit friction with the open-source tooling — most often
[klayout-tools](https://github.com/2AMLogic/klayout-tools) — that friction gets
filed as a public issue against the tool itself, so the fix benefits everyone
using gf180mcu, not just this repo.

## Target specification (DRAFT — proposed in `spec/target-spec.md`, see issue #1)

| Parameter | Target | Stretch |
|---|---|---|
| Operation | `base^exp mod m`, square-and-multiply | — |
| Operand width (`WIDTH`) | 16; 4, 6 and 8 also verified | 32 |
| Correctness | bit-exact against `pow(base, exp, mod)` for `base < mod` and `mod > 1`, randomized, on every commit | formal equivalence to the pinned source RTL |
| Interface | same ports, handshake and reset behaviour as the pinned `sky130-modexp` RTL | — |
| Standard-cell library | `gf180mcu_fd_sc_mcu9t5v0` | — |
| Supply | 3.3 V, 3.0 V to 3.6 V | — |
| Junction temperature | −40 °C to 125 °C | — |
| Clock | 25 MHz with setup and hold met at every required corner (not yet measured) | 50 MHz |
| Physical signoff | DRC clean, LVS match including power connectivity, one electrical island per supply | — |
| Area | no target until the first routed layout is measured | — |

The table summarizes [`spec/target-spec.md`](spec/target-spec.md), which is
`Status: proposed` and agrees with it row for row. The spec gives each row's
measurement: the tool, the input, the corner set and the pass condition. The
supply, corner matrix and clock decisions, and the source block's decision
records this port adopts, are in
[`spec/decision-records/0001-port-scope-and-operating-point.md`](spec/decision-records/0001-port-scope-and-operating-point.md).

Issue #1 takes the spec through review. A separate EE reviewer and a
separate market reviewer, neither the author of the PR or of the design, read centrally pinned
instructions and record their reviews against the PR's current head; the
operator then ratifies, and the `2am/ratification` status turns green. The
review instructions are not stored in this repo, and a new push to the PR
starts the reviews over.

## Repo layout

```
flow/          synthesis + place-and-route (Yosys, OpenROAD)
layout/        physical verification (DRC/LVS) + its tooling; artifact locations set by the adopted flow
measurements/  silicon characterization (empty until tape-out)
rtl/           Verilog sources
scripts/       environment setup
signoff/       block manifest and graded klt signoff report
spec/          ratified spec + decision records
verification/  cocotb testbenches
```

## License

Apache License 2.0 — see [LICENSE](LICENSE).
