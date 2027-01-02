# Target spec: `modexp` on gf180mcu

- **Status: RATIFIED**
- **Ratified scope**: all ten rows of §1.1 are `ratified`, in their Target
  column only. No Stretch cell is ratified or required. Row 8, the clock,
  rests on the 40 ns run with the margins of §5.2 recorded in §5.1.
- **Source block**: [`sky130-modexp`](https://github.com/2AMLogic/sky130-modexp) at `8945992fef55770a70f38409a4e9b43b18b9696c` (short `8945992` below), `rtl/modexp.v`, sha256 `109db84055efe603af2e71506aa7630483696d84653b1de4c0c1d05171b8ed93`
- **Decision record**: [0001, port scope and operating point](decision-records/0001-port-scope-and-operating-point.md)
- **Issue**: #1; row 8, the clock: #46

The block is a 16-bit arithmetic demonstration core. It computes modular
exponentiation, the operation RSA is built on, but it supports no real RSA
key length, so it is not usable for RSA.

This file turns the draft table in `README.md` into the specification this
repo builds and verifies against. Ratification is a status change on this
file, and the status line merges with the pull request that carries it
(`CLAUDE.md`). Rows 1 to 7, 9 and 10 were ratified on merge of PR #14
(issue #1). Row 8 is ratified on merge of the pull request for issue #46,
after the EE review and the market review are recorded against its head. A
change to a `ratified` row is a new decision record, never an edit made to
make a result pass.

Every row states how it is measured: the tool, the input, the corner set and
the pass condition. The GF180 records cover pre-layout timing (2026-12-23)
and, on 2026-12-25, [place and route, DRC and area](../verification/records/place-and-route/records/20261225-121815-f3160b0.md),
[LVS and supply ERC](../verification/records/lvs-supply/records/20261225-153438-368d7b6.md)
and [routed timing](../verification/records/signoff-sta/records/20261225-142941-fdb66d4.md).
The [2026-12-30 timing record](../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md)
repeats the routed run with the margins of §5.2.
No number from another process stands in for a measurement here. Three
kinds of value appear:

- **Specified**: a requirement, checked by the named tool.
- **Derived**: arithmetic from a stated formula, reproducible from this page.
- **Measured**: a value from a cited run, subject to that run's constraints.

The RTL has one source: the pinned file, used unchanged. It does not depend
on the process, so what the source block established about its function
(operation, input domain, interface) is adopted here with citation. What it
established about silicon (clock, corners, area, signoff) is not a result
here. Those rows are decided in the decision record and measured here.

## 1. Specification table

### 1.1 The `README.md` rows

Each row is measured by the row of §1.2 with the same number. The Status
column covers the Target cell alone. A Stretch cell is a goal: it is not
ratified, and this version does not require it.

| # | Parameter | Target | Stretch | Status |
|---|---|---|---|---|
| 1 | Operation | `base^exp mod m`, square-and-multiply | — | ratified |
| 2 | Operand width (`WIDTH`) | 16; 4, 6 and 8 also verified | 32 | ratified |
| 3 | Correctness | bit-exact against `pow(base, exp, mod)` for `base < mod` and `mod > 1`, randomized, on every commit | formal equivalence to the pinned source RTL | ratified |
| 4 | Interface | same ports, handshake and reset behaviour as the pinned `sky130-modexp` RTL | — | ratified |
| 5 | Standard-cell library | `gf180mcu_fd_sc_mcu9t5v0` | — | ratified |
| 6 | Supply | 3.3 V, 3.0 V to 3.6 V | — | ratified |
| 7 | Junction temperature | −40 °C to 125 °C | — | ratified |
| 8 | Clock | 25 MHz with setup and hold met at every required corner | 50 MHz | ratified |
| 9 | Physical signoff | DRC clean, LVS match including power connectivity, one electrical island per supply | — | ratified |
| 10 | Area | measured, with no area bound | — | ratified |

### 1.2 How each row is measured

Row numbers are those of §1.1. "The five views" means the Liberty views of
§4. "None" means the check does not depend on process, supply or
temperature.

| # | Tool | Input | Corners | Pass condition |
|---|---|---|---|---|
| 1 | Bit-exact check (§6): cocotb + Icarus against Python `pow` | Pinned `rtl/modexp.v`, `WIDTH=16` | none | 0 mismatches on every vector of the stimulus set |
| 2 | Bit-exact check and interface check (§6, §3.6) | The pinned RTL at `WIDTH` 16, 8, 6 and 4 | none | Both checks pass at each of the four widths |
| 3 | Bit-exact check in CI (§6) | The pinned RTL at the four widths, and the seeded mutants | none | 0 mismatches at every width; every seeded mutant that is not proven equivalent fails the check |
| 4 | Interface check (§3.6): cocotb + Icarus. For R4, `klt sta` in the signoff run (§5.2) | The pinned RTL at the four widths. For R4, the routed `DEF` with extracted `SPEF`, `WIDTH=16` | none; for R4 the five views | All port widths match §3.1 and every clause's test passes at every width. R4: the removal and recovery checks on `rst_n` are both reported at each view, and the largest removal window of §5.4 over the five views plus the largest recovery window over the five views is less than the clock period of the run |
| 5 | The library named in each flow response (`klt synthesize`, `klt sta`, `klt place-and-route`) | Every request in `flow/` | — | Every response names this library |
| 6 | The Liberty views each timing report ran with | Every timing report | the five views | The report's views are exactly the five of §4 |
| 7 | Same | Same | the five views | Same: they cover −40 °C to 125 °C |
| 8 | `klt sta` on the routed layout (§5) | Routed `DEF`, extracted `SPEF`, the constraint set of §5.2 | the five views | At each view: setup slack ≥ 0 with 0 setup violations, and hold slack ≥ 0 on every register-to-register path |
| 9 | `klt drc`, `klt lvs`, `klt erc` (§7) | The GDS of one place-and-route run, `WIDTH=16` | none | `clean`, with its coverage gaps listed; `match` with power connectivity `match` and all four cell supply and bias pins checked; supply check `clean` with 0 findings, one island per supply, both ties checked and nothing skipped (§7) |
| 10 | `klt place-and-route` response (§8) | The routed layout of row 9 | none | No pass condition. The value is recorded |

## 2. Operation, width and input domain

Adopted from the source block's
[record 0001](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0001-input-domain-interface-and-corner-matrix.md),
Decisions 1 and 2 (status `ratified` at `8945992`). These are properties of
the pinned RTL. They are verified here by the bit-exact check, not taken on
trust.

| Item | Requirement | Tool | Input | Corners | Pass condition |
|---|---|---|---|---|---|
| Operation | `result = base^exp mod m` by left-to-right square-and-multiply over one bit-serial modular multiplier | Bit-exact check | Pinned RTL, `WIDTH=16` | none | 0 mismatches |
| Exponent | `exp_in` is any `WIDTH`-bit value. `exp_in = 0` gives `result = 1` | Bit-exact check | Vectors with `exp_in` 0 and with all bits set | none | 0 mismatches |
| Input domain | `base_in < mod_in` and `mod_in > 1` | Bit-exact check | In-domain vectors only (§6) | none | 0 mismatches |
| Outside the domain | Unspecified. No correctness guarantee and no range guarantee: `result` need not be below `mod_in` | None. The stimulus never samples there | — | none | No pass condition. Nothing is claimed |

The block does not check its operands and has no output that flags an
illegal input. A caller that cannot guarantee the domain by construction
checks it before asserting `start`. `mod_in = 0` has no reference value
(`pow(base, exp, 0)` raises in Python), so no test could call that case
bit-exact.

**Width.** `WIDTH` is a module parameter with default 16. The function rows
of §1 (1 to 4) are required at `WIDTH` 16, 8, 6 and 4. The physical rows
(5 to 10) are for `WIDTH=16` alone: nothing is claimed about timing, area or
signoff at another width. `WIDTH=32` is a stretch item with no verification
behind it and is not claimed.

## 3. Interface

Adopted from the source block's record 0001 Decision 3 (`ratified`), with
two later records of that repo: record
[0023](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0023-result-is-unspecified-while-the-core-is-busy-record-0001-decision-3-result-row-superseded-in-part.md)
(status **`proposed`**) for what `result` does while the core is busy, and
record
[0026](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0026-data-inputs-and-the-rst_n-release-need-a-hold-window-after-the-clk-edge-a-number-record-0001-does-not-carry.md)
(status **`proposed`**) for the timing at the ports.

Record 0001 says `result` "holds the previous result at all other times,
including during a computation". The pinned RTL does not do that: `result`
is the working register of the loop. Record 0023 corrects the row, and this
spec follows the correction, because a spec may not promise what the block
does not do. Both records are `proposed` upstream at `8945992`; adopting or
adapting them here is this repo's own decision, taken in
[decision record 0001](decision-records/0001-port-scope-and-operating-point.md),
Decision 5.

### 3.1 Ports

`WIDTH` defaults to 16.

Every row is checked by the interface check (§3.6): cocotb + Icarus, the
pinned RTL at `WIDTH` 16, 8, 6 and 4, no corners. Before driving the DUT
the bench checks each port's declared width against the requested `WIDTH`
or one bit as listed below. A port that is missing, renamed or resized
fails. Each port's behaviour is checked by the clauses
that name it, in §3.2 and §3.3.

| Port | Direction | Width | Function |
|---|---|---|---|
| `clk` | in | 1 | Clock. All sequential logic is `posedge clk`. One clock; no gated clocks |
| `rst_n` | in | 1 | Reset, active low, asynchronous assert (R1 to R4) |
| `start` | in | 1 | Launches one computation (H1 to H4) |
| `base_in` | in | `WIDTH` | Base. In the input domain, below `mod_in` |
| `exp_in` | in | `WIDTH` | Exponent, any value |
| `mod_in` | in | `WIDTH` | Modulus. In the input domain, above 1 |
| `done` | out | 1 | High for one cycle when `result` holds the answer (H5) |
| `result` | out | `WIDTH` | The answer, in the cycle `done` is high (H6 to H8) |

### 3.2 Handshake

A cycle is counted as a synchronous consumer sees it. Cycle 0 is the cycle
in which `start` is high; the core samples `start` on the `clk` edge that
ends cycle 0. The latency `L` is the index of the cycle in which `done` is
high. The core is busy in cycles 1 to `L−1`.

Every clause in §3.2 and §3.3 is measured by the interface check (§3.6):
cocotb + Icarus, the pinned RTL at the four widths, no corners. A clause
passes when the test in its last column passes. R4 is the exception: only
STA can measure it, and §3.3 gives its pass condition.

| Clause | Requirement | Test |
|---|---|---|
| H1 | `start` is asserted for exactly one cycle, with `base_in`, `exp_in` and `mod_in` valid in that cycle | T9 |
| H2 | The core samples `start` and the three operands at the `clk` edge that ends that cycle, and only when idle. The operands are captured there and may change afterwards | T9 |
| H3 | A `start` while the core is busy is dropped, not queued. There is no `busy` or `ready` output | T3 |
| H4 | The core is idle again in the cycle `done` is high, so a `start` in that cycle starts the next computation. A `start` held high for longer restarts the core with whatever the operand ports carry at that moment. Pulsing `start` is the caller's job | T10 |
| H5 | `done` is high for exactly one cycle per accepted `start` | T2 |
| H6 | In the cycle `done` is high, `result` is the answer and is below `mod_in` | T6 |
| H7 | While the core then stays idle, `result` keeps that value until a `start` is accepted or `rst_n` falls | T7 |
| H8 | From the cycle after `start` is accepted up to the cycle before `done` is high, `result` is unspecified. A consumer registers `result` when it samples `done` high | T8 records the busy window and asserts nothing about it |

### 3.3 Reset

| Clause | Requirement | Test |
|---|---|---|
| R1 | `rst_n` low forces the core idle, with `done = 0` and `result = 0`, and clears every internal register. It acts at once, independent of `clk` | T1 |
| R2 | A computation in progress is abandoned. It produces no `done` and leaves no `result` | T4 |
| R3 | After `rst_n` rises the core is idle and takes a `start` on the first `clk` edge | T1, T4 |
| R4 | The RTL does not synchronize the release of `rst_n`. The caller supplies a release synchronized to `clk` that meets the removal and recovery windows of §5.4 | §5.4, by STA; not by simulation |

The [2026-12-30 run](../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md#reset-release-r4)
reported both checks at all five views with the margins of §5.2. The
largest removal window was 3.72669 ns at `ss_125C_3v00`. The largest
signed recovery window was −0.46397 ns at `ff_n40C_3v60`. Their sum,
3.26272 ns, is less than the 40 ns period. A release 20 ns after the
clock edge meets both limits at all five views.

- **Tool**: `klt sta` with per-port path reporting on `rst_n`.
  [The runner](../flow/run_signoff_sta.py) checks the signed sum and
  records both limiting views and the remaining window.
- **Input**: as §5.2, `WIDTH=16`.
- **Corners**: the five views.
- **Pass condition**: a removal check and a recovery check on `rst_n` are
  both reported at each view, and the largest removal window of §5.4 over the
  five views plus the largest recovery window over the five views is less
  than the clock period of the run. A release instant that meets both at all
  five views then exists. The two maxima may come from different views. A
  missing check fails the row.

### 3.4 Latency

**Derived** from the state machine and checked cycle by cycle by T5:

```
cycles(WIDTH, exp_in) = WIDTH*(WIDTH + 3) + popcount(exp_in)*(WIDTH + 2) + 2
```

counted from the `clk` edge that samples `start` to the `clk` edge at which
a consumer samples `done` high. The count depends on the exponent alone.

Measured by T5 (§3.6): cocotb + Icarus, the pinned RTL at the four widths,
directed and random exponents, no corners. It passes when the counted cycles
equal the formula for every exponent tried.

| `WIDTH` | Fewest cycles (`exp_in = 0`) | Most cycles (all bits set) | At 25 MHz | At 50 MHz |
|---|---|---|---|---|
| 16 | 306 | 594 | 12.24 µs to 23.76 µs | 6.12 µs to 11.88 µs |
| 8 | 90 | 170 | — | — |
| 6 | 56 | 104 | — | — |
| 4 | 30 | 54 | — | — |

Over exponents chosen uniformly at random the average at `WIDTH=16` is 450
cycles (derived). The times follow from the clock row: 25 MHz is the
target and 50 MHz the stretch. Both have pre-layout readings.
The routed signoff run timed 25 MHz (§5.1). The times move with the clock row.

### 3.5 What the ports expose

The core has no side-channel protection, and this version adds none.

| Observable | What it reveals | Tool | Input | Corners | Pass condition |
|---|---|---|---|---|---|
| Latency | `popcount(exp_in)`: a counter of cycles to `done` learns the number of set bits of the exponent | T5 | Directed and random exponents | none | None. T5 shows the dependence; nothing is required of it |
| `result` while busy | As built, 1 after `start` and the running power after each multiply. With the base and modulus known, that is enough in the general case to follow the exponent bit by bit. This is analysis of the source block; no attack was run | T8 | Four computations back to back | none | None. T8 records the values and asserts nothing |

These are described, not specified (source record 0023, item 4): a later
datapath may suppress them. Until then the core must not be used with a
secret exponent without a separate review (`README.md`).

### 3.6 Measurement: the interface check

The interface check is the source block's ten-test inventory
([`verification/test_modexp_interface.py`](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/verification/test_modexp_interface.py)
at `8945992`), brought over by issue #2. The local bench checks the
port widths at bring-up. The [mutant set](../verification/interface-mutants.json)
includes a `base_in` widened to `[WIDTH:0]`.

- **Tool**: cocotb + Icarus. The [interface driver](../verification/interface_check.py)
  passes the expected width to the bench independently of the port declarations.
- **Input**: the pinned RTL, at `WIDTH` 16 (the default), 8, 6 and 4.
- **Corners**: none.
- **Pass condition**: every test passes at every width, and every interface
  mutant is caught by the test named for it.

R4 has no test here. It is part of row 4 and passes by STA (§3.3).

| Test | Name in the source block | Clauses |
|---|---|---|
| T1 | `test_reset_leaves_outputs_cleared_and_the_core_ready` | R1, R3 |
| T2 | `test_done_is_a_single_cycle_pulse` | H5 |
| T3 | `test_start_while_busy_is_dropped` | H3 |
| T4 | `test_reset_mid_computation_clears_outputs_and_recovers` | R2, R3 |
| T5 | `test_latency_matches_the_dr0001_formula` | §3.4 |
| T6 | `test_result_is_valid_and_below_the_modulus_on_the_done_cycle` | H6 |
| T7 | `test_result_holds_while_idle_after_done` | H7 |
| T8 | `test_result_while_busy_is_reported` | H8, §3.5 (records only) |
| T9 | `test_operands_are_captured_on_the_start_cycle` | H1, H2 |
| T10 | `test_start_held_through_done_restarts_from_the_ports` | H4 |

The names are those of the source block. This repo's check may rename a
test as long as every clause keeps one.

## 4. Library, supply and corners

Decided in [decision record 0001](decision-records/0001-port-scope-and-operating-point.md),
Decisions 1 and 2.

**Library**: `gf180mcu_fd_sc_mcu9t5v0`. **Supply**: 3.3 V nominal.
**Operating range**: exactly what the five views cover, 3.0 V to 3.6 V and
−40 °C to 125 °C junction. Nothing outside that range is claimed.

The block has one supply rail, `VDD`, and one ground, `VSS`. The standard
cells also carry two bulk pins, `VNW` and `VPW`.

| View (`gf180mcu_fd_sc_mcu9t5v0__<view>.lib`) | Process | Junction temperature | Supply | Role |
|---|---|---|---|---|
| `ss_125C_3v00` | slow | 125 °C | 3.00 V | Setup and hold |
| `ss_n40C_3v00` | slow | −40 °C | 3.00 V | Setup and hold |
| `tt_025C_3v30` | typical | 25 °C | 3.30 V | Setup and hold. Synthesis target |
| `ff_125C_3v60` | fast | 125 °C | 3.60 V | Setup and hold |
| `ff_n40C_3v60` | fast | −40 °C | 3.60 V | Setup and hold |

- **Tool**: the Liberty file headers of the installed library.
- **Input**: the five files, in `libs.ref/gf180mcu_fd_sc_mcu9t5v0/lib/`.
- **Corners**: the five views are the corner set.
- **Pass condition**: each view exists with the nominal voltage and
  temperature above, and every timing report in this repo runs exactly
  these five.

The table was read on 2026-12-23 from the PDK installed as variant
`gf180mcuD` at `open_pdks` `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`: each
header carries `nom_voltage` 3, 3, 3.3, 3.6, 3.6 and `nom_temperature` 125,
−40, 25, 125, −40. The same library installs five views at 1.8 V and five
at 5 V. They are not used (decision record 0001, Decision 1).

No view is named the worst case. All five are checked, for setup and for
hold, at every stage that reports timing. Which view limits the design is
something a run shows; it is not guessed from the names.

Statistical corners do not apply. Every row of this spec is deterministic,
so there is no Monte Carlo claim to check.

## 5. Timing

All timing rows are for `WIDTH=16`, on the library and views of §4.

### 5.1 Clock

The target is 25 MHz, a 40 ns period, with setup and hold met at every
view. Its routed signoff evidence is
[record `20261230-171122-daf2ce0`](../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md),
and its ratification is issue #46. The stretch is 50 MHz, 20 ns. It is not
ratified and not required. The pre-layout and routed readings below cover
different constraints.

Two runs settle the row:

1. **Feasibility** (issue #3). `klt sta` on the synthesized netlist at the
   five views and a 40 ns period, plus a netlist mapped for speed for the
   50 MHz statement. It has no wire parasitics and an ideal clock. A miss
   here is strong evidence that the target fails after routing. A pass is
   not closure.

   **Result, recorded 2026-12-23**: [record
   `20261223-082806-7495a2d`](../verification/records/synthesis-baseline/records/20261223-082806-7495a2d.md),
   pre-layout, `WIDTH=16`, no wires, ideal clock. The slowest of the five
   views is `ss_125C_3v00`:

   | Clock | Netlist | Shortest period at `ss_125C_3v00` | Margin |
   |---|---|---|---|
   | 25 MHz (40 ns) | `40ns` | 25.66 ns | +14.34 ns |
   | 50 MHz (20 ns) | `speed` | 22.04 ns | −2.04 ns |

   Before layout, 25 MHz fits at all five views and 50 MHz misses at
   `ss_125C_3v00`. This is a feasibility reading, not signoff. It does not
   show that the row is met, and it does not choose the clock target. The
   run applied no clock uncertainty and no timing derate, which §5.2 requires
   of signoff.

   The same record reports `rst_n` removal slack on the `40ns` netlist, from
   its run with zero port delays. It is negative at all five views, from
   −0.29 ns (`ff_n40C_3v60`) to −1.00 ns (`ss_125C_3v00`): `rst_n` has to rise
   at least that long after the clock edge. This is a provisional pre-layout
   figure with no wires and an ideal clock, not a value of §5.4. The record
   gives no recovery figure.

   **Input drift, noted 2026-12-24**: `verification/gate-level/netlist_check.py`
   has changed since the record was made (commit `cbc2cad`, which pins the PDK
   install the check reads cell models from), so its hash no longer matches the
   one the record lists. It is the record's functional netlist check and
   computes none of the timing figures above. The other inputs the record lists
   still match their hashes.
2. **Signoff**. The run of §5.2 to §5.4 on the routed layout. This is the
   row's pass condition.

   **Result, recorded 2026-12-25**: [record `20261225-142941-fdb66d4`](../verification/records/signoff-sta/records/20261225-142941-fdb66d4.md)
   timed the routed `DEF` with extracted `SPEF` and a propagated clock.
   At 40 ns all five views met setup with zero violations and every
   register-to-register path met hold. The worst setup slack was 7.386 ns
   at `ss_125C_3v00` and the smallest register-to-register hold slack was
   0.532 ns at `ff_n40C_3v60`. The run made no claim about 50 MHz.

   The run used §5.2 as it stood on `main` at `8a9d46e`. It applied neither
   clock uncertainty nor timing derate.

   **Result, recorded 2026-12-30**: [record `20261230-171122-daf2ce0`](../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md)
   repeated the run on the same layout with 0.25 ns uncertainty and
   0.95 early and 1.05 late derates. All five views met setup with zero
   violations and met register-to-register hold. The worst setup slack was
   5.4593 ns at `ss_125C_3v00` and the smallest register-to-register hold
   slack was 0.22786 ns at `ff_n40C_3v60`. All six port timings were
   recorded at each view. This is the run row 8 is ratified on.

The result under §5.2 is the number later work is held to. If it does not
support 25 MHz, the row changes by decision record. A check is never
relaxed to keep the number.

### 5.2 Setup

The signoff run and its constraint set, under which every timing row is
read:

- **Tool**: `klt sta` (OpenSTA through the `klt` build pinned in
  `layout/toolchain.json`).
- **Input**: the routed `DEF` of the committed layout; the `SPEF` extracted
  from that layout; the views of §4.
- **Constraints**: `clk` at 40 ns (20 ns for the stretch), propagated
  through the routed clock tree. Every input constrained with zero input
  delay and every output with zero output delay, so no port path is left
  unconstrained. Clock uncertainty of 0.25 ns on setup and on hold
  (`clock_uncertainty_ns`), and a timing derate of 0.95 early and 1.05 late
  (`timing_derate`); the record shows both as applied. No input transition,
  output load, false path, multicycle path or case analysis; the record
  states that none was applied.
- **Margin basis**: 0.25 ns and 5% are the defaults that the pinned
  `gf180mcuD` install ships for its own flow
  (`libs.tech/librelane/config.tcl`, `CLOCK_UNCERTAINTY_CONSTRAINT` and
  `TIME_DERATING_CONSTRAINT`). This repo has not measured clock jitter or
  on-chip variation on this library, so they are adopted, not derived.
- **Corners**: the five views.
- **Pass condition**: at each view, `timing_status` is `constrained`,
  `constraint_completeness.status` is `complete`, `worst_slack_ns` is ≥ 0
  and `setup_violation_count` is 0.

### 5.3 Hold

- **Tool, input, constraints, corners**: as §5.2.
- **Pass condition**: at each view, every path from a register inside the
  core to a register inside the core has hold slack ≥ 0, read from the
  per-path results of the response.
- **Not a failure**: a negative hold slack on an input port. Under zero
  input delay the input is modelled as changing exactly at the launching
  edge, before the capture register's clock arrives through the clock tree.
  A real driver launches later, after its own clock-to-output. That slack is
  the input's hold requirement (§5.4), so the response's global worst hold
  slack is not the figure this row is read from.

### 5.4 Port timing

The [2026-12-30 port timing table](../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md#port-timing-54)
reports all six numbers at each view under §5.2. At `ss_125C_3v00`,
removal was 3.72669 ns and recovery was −1.98469 ns. Recovery was
negative at all five views because the routed clock reaches the registers
after the port edge. At this view the recovery limit falls 1.98469 ns
after that edge. The pre-layout removal reading is provisional.

The signoff run under §5.2 yields six numbers per view. They are the
contract an integrator designs to, and no value is required of
them by row 8: that row passes when they are recorded for all five views.
Row 4 (R4, §3.3) does require that the largest removal window over the five
views plus the largest recovery window over the five views is less than the
clock period of the run, which leaves room for one release instant that
meets both at all five views. All six include the uncertainty and derate of §5.2.

| Quantity | Ports | Meaning for the caller | Read from the signoff response |
|---|---|---|---|
| Input setup | `start`, `base_in`, `exp_in`, `mod_in` | Latest arrival before the capturing edge that still meets setup | Period minus the port's worst setup slack |
| Input hold | Same four | Keep each stable for this long after the edge that samples it | The port's worst hold slack, negated; 0 if it is not negative |
| Removal | `rst_n` | Do not release `rst_n` within this time after a `clk` edge | The worst removal slack on `rst_n`, negated |
| Recovery | `rst_n` | Release `rst_n` no later than this before a `clk` edge | Period minus the worst recovery slack on `rst_n` |
| Clock to output, latest | `done`, `result` | Valid this long after the edge that launches them | Period minus the port's worst setup slack |
| Clock to output, earliest | `done`, `result` | The previous value stays this long after the edge | The port's worst hold slack |

- **Tool**: `klt sta` with per-port path reporting, in the signoff run.
- **Input**: as §5.2. Outputs are unloaded and inputs have no external
  transition, so a loaded output is slower than the number recorded here.
- **Corners**: the five views.
- **Pass condition**: the six numbers are recorded for each view.

Sampling and holding are two different requirements. That the inputs are
sampled at the `clk` edge is a property of the RTL and is verified by
simulation (H2). How long they must then be held is a property of the
layout, and only the GF180 layout can measure it. The source block's record
0026 found the same gap in its own contract. Its numbers belong to its
layout in its process and are not used here.

### 5.5 What each timing run can establish

| Run | Tool | Input | Corners | Pass condition |
|---|---|---|---|---|
| Pre-layout feasibility (issue #3) | `klt sta` | The synthesized netlist at `WIDTH=16`. Cell delays only; ideal clock | the five views | All five views are reported, including any that fail. A miss is strong evidence of failure; a pass is not closure |
| Signoff | `klt sta` | The routed `DEF` with extracted `SPEF`, a propagated clock and the ports constrained (§5.2) | the five views | §5.2 and §5.3. This run also yields the numbers of §5.4 |

## 6. Correctness checks

The bit-exact check compares `result` in the cycle `done` is high with
Python's `pow(base, exp, mod)`, for every vector of a stimulus set.

| Check | Tool | Input | Corners | Pass condition |
|---|---|---|---|---|
| Random, seeded | cocotb + Icarus | In-domain `(base, exp, mod)` vectors from a seeded generator at each of the four widths. The seed and the count are committed; the source block uses 500 per width | none | 0 mismatches |
| Exhaustive at `WIDTH=4` | cocotb + Icarus | Every in-domain vector: 119 `(base, mod)` pairs times 16 exponents, 1,904 in all (derived) | none | 0 mismatches |
| Seeded mutants | The bit-exact checks and the interface check on one-line changes of the RTL | The committed mutant set | none | Every mutant that is not proven equivalent fails at least one check. An equivalent one carries its argument |
| Pin | sha256 of `rtl/modexp.v` against the lock file | The pinned file | none | The hashes are equal, and a one-byte change fails the check |
| Stretch: formal equivalence | [`verification/formal/equiv_check.py`](../verification/formal/equiv_check.py): every flip-flop of both designs is cut and Yosys `sat` proves each point, including the clock and reset wiring, the reset values, preservation of the state encoding and output equality | The mapped GF180 netlist against the pinned RTL, `WIDTH=16`, with the FSM state-encoding map of that mapping (`verification/formal/state-map.json`). Yosys recodes `state` as one-hot, so without the map the state registers do not correspond | none | Every point proven, 0 unproven |

The [2026-12-25 equivalence record](../verification/records/formal-equivalence/records/20261225-104314-45b872f.md)
reports this proof, with its controls, for the `40ns` mapped netlist only. It
does not cover the `speed` netlist or a routed netlist. The row stays optional.

"Randomized, on every commit" means CI runs the random leg on every pull
request and every push to `main`. The exhaustive leg is the only one that
covers every in-domain input at a width.

## 7. Physical signoff

All three checks run on the GDS of one `klt place-and-route` run at
`WIDTH=16`, with the `power` block of `flow/request-par.json`. None has
corners: each is a geometric check on one layout, and the DRC deck encodes
the rules of the 3.3 V supply.

Every place-and-route run commits its as-built netlist next to its `DEF` and
GDS. LVS needs it (second check), and a layout without one cannot be
verified against anything but itself.

| Check | Tool | Input | Corners | Pass condition |
|---|---|---|---|---|
| DRC | `klt drc`, deck `gf180mcu` | The routed GDS | none | `status` is `clean` and `violation_count` is 0. The deck's content hash is recorded, and so are `coverage.layers_in_stream_without_rules`, `coverage.rules_skipped` and `coverage.deck_scope`, each in full |
| LVS with power connectivity | `klt lvs`, reference form `gate-level-verilog`, library `gf180mcu_fd_sc_mcu9t5v0`, `options.power_connectivity.expected_nets` set to `VDD`: `VDD`, `VNW`: `VDD`, `VSS`: `VSS`, `VPW`: `VSS` | The routed GDS as `layout.file`, which this `klt lvs` run extracts itself with the standard cells abstracted from the library LEF (`layout.abstract_cell_lef`), against the as-built netlist of the same run | none | `status` is `match` with 0 errors, **and** `power_connectivity.status` is `match`; both are required, since the exit code carries the signal verdict only. `power_connectivity.excluded_pins` and `power_connectivity.unchecked_expected_pins` are both empty |
| Supply islands and ties | `klt erc --deck gf180mcu` with the supply spec `layout/erc-supply.json`, which [`layout/make_supply_spec.py`](../layout/make_supply_spec.py) writes from the `DEF` of the same run. It declares `VDD` and `VSS` as `kind: supply`, an expected conductor box for every wire segment of each in the `DEF`'s `SPECIALNETS`, and the well and substrate ties, each `through` `Contact` | The routed GDS | none | `erc_status` is `clean` and `erc_finding_count` is 0; `VDD` and `VSS` each resolve to one island; both `erc.missing_tie` checks, `nwell_tie` and `substrate_tie`, are in `erc_coverage.checked`; `erc_coverage.skipped`, `inapplicable` and `unknown` are all empty |

The supply check needs the expected boxes and `through`. Island counts see
labelled metal only, so a severed strap with no label still leaves one island
per supply, and without the boxes that damaged layout reports `clean`. Without
`through`, a tap with no contact passes. The
[recorded controls](../verification/records/lvs-supply/records/20261225-153438-368d7b6.md#negative-controls)
show both. The row reads `erc_status`, not the exit code, because the antenna
half is not run.

A `clean` DRC verdict covers only the rules the deck has and ran. The three
`coverage` fields say what it did not look at, so every statement that the
layout is DRC clean carries them. A non-empty list does not fail the row.

Each standard cell has four supply pins: `VDD` and `VSS`, and the n-well and
substrate bias pins `VNW` and `VPW`. `klt lvs` checks `VPW` only when it is
named in `expected_nets` and the run extracts the GDS itself, and checks `VNW`
only where the extraction binds the n-well. A pre-extracted netlist can
therefore reach `match` with a bias net unchecked, so it is not an input of
this row.

The LVS reference is the as-built netlist of the same run, never one derived
from the `DEF` being checked and never the netlist before place-and-route.
The first would compare the layout with itself. The second lacks every cell
the flow inserts (taps, fillers, buffers), so it can only mismatch.

Together with `power.pdn: true` and a named tapcell master in the
place-and-route response, these are the three reads `flow/README.md` gates a
power claim on.

## 8. Area

**Measured, with no target.** The [2026-12-25 place-and-route record](../verification/records/place-and-route/records/20261225-121815-f3160b0.md#area)
reports a core area of 74680.7 µm², a die area of 80055 µm² and utilization
of 41.3001%.

- **Tool**: the `klt place-and-route` response.
- **Input**: the routed layout of §7.
- **Corners**: none. There is one layout, placed and routed against the
  typical view.
- **Pass condition**: none. `core_area_um2` is the area, recorded with
  `die_area_um2` and `utilization_pct` beside it.

The README status line `Area (measured, post-layout)` takes the core area
from that record. The [DRC result and coverage](../verification/records/place-and-route/records/20261225-121815-f3160b0.md)
show `clean` with zero violations and list the layers without rules, skipped
rules and deck scope. On the same GDS, [LVS and supply ERC](../verification/records/lvs-supply/records/20261225-153438-368d7b6.md)
report signal and power matches, one island per supply and no missing ties.
A bound on area would be a later decision record.

## 9. Not claimed in this version

- No side-channel protection (§3.5).
- No operand checking, and nothing outside the input domain (§2).
- No real RSA key length. The block is a 16-bit arithmetic demonstration
  core (`WIDTH=16`).
- No width above 16 and no Montgomery variant.
- No timing, area or signoff result at 1.8 V or 5 V, or at any width other
  than 16.
- No power target. The [power record](../verification/records/power/records/20261229-190644-4d724b0.md)
  gives simulated estimates.
- No pass condition on antenna ratio, maximum transition or maximum
  capacitance. The tools report them; this spec does not grade them.
- No functional verdict for the extracted SDF delays as exported. The
  [bounded-delay experiment](../verification/records/post-layout-functional/records/20261229-194947-977ae0f.md)
  merged each cell arc's delays to its largest or smallest value. The
  pre-layout run of §5.1 includes a check on each mapped netlist.
  The [as-built check](../verification/records/place-and-route/records/20261225-121815-f3160b0.md#bit-exact-check)
  used zero-delay cell models.

## 10. Who measures what

| Measurement | Owner | State on 2026-12-30 |
|---|---|---|
| RTL pin, bit-exact check, interface check, mutants, CI | Issue #2 | Closed 2026-12-23. The checks run in CI (§6) |
| Pre-layout timing at the five views | Issue #3 | Closed 2026-12-23. Recorded, pre-layout only (§5.1) |
| Place and route, DRC, area | Issue #16 | Closed 2026-12-25. [Layout, deck coverage and area](../verification/records/place-and-route/records/20261225-121815-f3160b0.md) (§7, §8) |
| LVS and supply ERC | Issue #17 | Closed 2026-12-25. [Signal, power, islands and ties](../verification/records/lvs-supply/records/20261225-153438-368d7b6.md) (§7) |
| Routed timing | Issue #18 | Closed 2026-12-25. [Five views at 40 ns](../verification/records/signoff-sta/records/20261225-142941-fdb66d4.md) under the earlier constraints (§5.1) |
| Routed timing with §5.2 margins | PR #14; ratification of row 8 in issue #46 | [Five views at 40 ns](../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md) with the R4 comparison (§3.3, §5.1) |
| PDK pin (`flow/pdk.env`) | Issue #3 | Closed 2026-12-23. `flow/pdk.env` is committed |
