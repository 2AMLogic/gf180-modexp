# 0001: Port scope and operating point

- **Status: RATIFIED**
- **Ratified scope**: Decisions 1 to 5 are `ratified`. Decisions 1, 2, 4
  and 5 were ratified on merge of PR #14 (issue #1). Decision 3, the clock
  target, is ratified on merge of the pull request for issue #46, after the
  EE review and the market review are recorded against its head. It covers
  the 25 MHz target and not the 50 MHz stretch.
- **Date**: 2026-12-23. Updated 2026-12-24, 2026-12-26, 2026-12-30 and
  2027-01-02
- **Decided by**: builder agent, from issue #1, and from issue #46 for the
  ratification of Decision 3. It sets spec rows and bounds, so it needs the
  EE review and the market review.
- **Spec**: `spec/target-spec.md` §2 to §5
- **Source block**: `sky130-modexp` at `8945992fef55770a70f38409a4e9b43b18b9696c`

**Update, 2026-12-24.** Issues #2 and #3 closed on 2026-12-23, after this
record was written, and the first GF180 timing exists. The sections below
keep their wording of 2026-12-23, in which both issues are open and no GF180
timing number exists. Dated updates in the Context and in Decisions 1 and 3
say what changed.

**Update, 2026-12-26.** The 2026-12-25 records cover the first routed
layout, its physical checks and timing. The Context and Decision 3 below
distinguish those results from the requirements of Decision 4.

**Update, 2026-12-30.** The [repeat on the same routed layout](../../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md)
uses Decision 4's uncertainty and derates. It supplies the port timing
and reset release limits for the interface row. The clock target retains
its proposed status.

**Update, 2027-01-02.** Decision 3 moves from `proposed` to `ratified`
(issue #46) on the 2026-12-30 run. The dated update in Decision 3 gives the
basis. No bound, corner or pass condition changes.

## Context

The `README.md` table is a draft. Its supply, corner and clock entries have
no decision behind them: 25 MHz is a placeholder with no GF180 timing run,
and the supply and the corners match the harness this repo copies without a
record saying why. The source block's own records decide the same three
questions, but for its process. None of their numbers is a result here
(`CLAUDE.md`).

The source block also has 26 decision records at `8945992`. The ones that
touch the interface or the meaning of an output have to be adopted, adapted
or set aside one by one. Most of them (17 of 26) are `proposed` there,
0023 and 0026 included.

Issue #3 would give the first pre-layout timing. It is blocked on #2, so
there is no GF180 timing number at any corner and at any supply.

**Update, 2026-12-24.** Issues #2 and #3 are closed. The first GF180 timing
is record
[`20261223-082806-7495a2d`](../../verification/records/synthesis-baseline/records/20261223-082806-7495a2d.md):
pre-layout, `WIDTH=16`, cell delays only, no wires, an ideal clock. The
slowest of the five 3.3 V views is `ss_125C_3v00`. At 25 MHz (40 ns) the
shortest period there is 25.66 ns on the `40ns` netlist, a margin of +14.34
ns, and 25 MHz fits at all five views. At 50 MHz (20 ns) it is 22.04 ns on
the `speed` netlist, a margin of −2.04 ns, so 50 MHz misses at
`ss_125C_3v00`. It is a feasibility reading, not signoff.

**Update, 2026-12-26.** Issues #16, #17 and #18 closed on 2026-12-25.
The [place-and-route record](../../verification/records/place-and-route/records/20261225-121815-f3160b0.md)
reports 74680.7 µm² of core area and a `clean` DRC result with the deck's
coverage gaps listed. The [LVS and supply record](../../verification/records/lvs-supply/records/20261225-153438-368d7b6.md)
reports matching signal and power connectivity on that GDS and one
electrical island per supply with no missing ties. The
[routed timing record](../../verification/records/signoff-sta/records/20261225-142941-fdb66d4.md)
uses the same layout and the five 3.3 V views of Decision 2.

Checked on 2026-12-23:

- **Library views.** The installed library `gf180mcu_fd_sc_mcu9t5v0` has 15
  Liberty views: three supply families with five views each. At 3.3 V:
  `tt_025C_3v30`, `ss_125C_3v00`, `ss_n40C_3v00`, `ff_125C_3v60`,
  `ff_n40C_3v60`. At 1.8 V: `tt_025C_1v80`, `ss_125C_1v62`, `ss_n40C_1v62`,
  `ff_125C_1v98`, `ff_n40C_1v98`. At 5 V: `tt_025C_5v00`, `ss_125C_4v50`,
  `ss_n40C_4v50`, `ff_125C_5v50`, `ff_n40C_5v50`. The install is variant
  `gf180mcuD` at `open_pdks` `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7`.
- **Sibling repo.** `gf180-jpeg-codec` at `8919b21` ratified a single 3.3 V
  rail on the same library and times against the same five views
  (`spec/codec.md` §10).
- **Pinned RTL.** `rtl/modexp.v` at `8945992` hashes to `109db84055efe603…`
  and is the square-and-multiply core that the source block's record 0001
  describes. No later design of that repo is in it.
- **Behaviour of the pinned file.** A one-off Icarus 13.0 run, not
  committed (issue #2 commits the test), reproduced the facts this record
  relies on: the latency formula of record 0001 on every vector tried at
  `WIDTH` 4, 6, 8 and 16, and the busy-window counts of record 0023.

## Decision

### 1. Supply: 3.3 V nominal

Status: `ratified`.

The block runs from a single 3.3 V rail, over 3.0 V to 3.6 V. The 1.8 V and
5 V views of the library are not used.

Reasons:

1. Everything committed so far assumes 3.3 V: the `README.md` draft, and
   `flow/request-par.json`, whose `power` block carries the default supply
   grid geometry of this PDK.
2. The sibling repo this one copies its digital flow from ratified 3.3 V on
   the same library.
3. No measurement favours another supply, and none could: no timing run
   exists at any supply.

This does not claim that 3.3 V is the best supply. 1.8 V should lower
dynamic power and 5 V should raise speed. Neither is measured and neither
is a spec row. A move is a new decision record, with synthesis and STA at
that supply.

Rejected:

- **1.8 V.** Lower dynamic power, and probably slower cells. Neither is
  measured.
- **5 V.** Probably faster cells. It is at the top of the library's range,
  and nothing here needs it.
- **All three supplies.** It triples the timing work for no row that uses
  it.

**Update, 2026-12-24.** A timing run now exists, at 3.3 V only: the
pre-layout reading in the Context. None exists at 1.8 V or 5 V, so no
measurement favours another supply, and the decision is unchanged.

### 2. Corner matrix: the five 3.3 V views

Status: `ratified`.

The corner set is `ss_125C_3v00`, `ss_n40C_3v00`, `tt_025C_3v30`,
`ff_125C_3v60` and `ff_n40C_3v60`. Setup and hold are checked at all five,
at every stage that reports timing. No view is named the worst case. The
operating range is exactly what the five cover: 3.0 V to 3.6 V, −40 °C to
125 °C junction.

Reasons:

1. The five are discrete, pre-characterized files. Covering all of them
   takes no judgment about which one limits the design, and nothing here has
   measured which one does.
2. One `klt sta` request carries all five, so the cost is one run per
   layout.
3. The source block's record 0001 covered every installed view for the same
   reason, and kept its operating range equal to its corner set so the two
   cannot disagree. The rule is reused. The views are not.
4. The sibling repo times against the same five.

Statistical corners do not apply: every row is deterministic.

Rejected:

- **The typical view alone.** One view cannot show the worst setup or the
  worst hold.
- **A hand-picked subset.** It guesses which view limits the design.
  Guessing wrong misses the worst one, and nothing here can check the guess.

### 3. Clock target: 25 MHz

Status: `ratified`. The text below keeps its wording of 2026-12-23, when the
target was provisional. The update of 2027-01-02 ratifies it.

25 MHz (40 ns) stays, marked provisional. 50 MHz (20 ns) stays the stretch.
Two runs settle the row:

1. **Issue #3**, pre-layout: it says whether the target is plausible. A miss
   is strong evidence of failure. A pass is not closure.
2. **Signoff**, post-route: its measured result is the number later work is
   held to.

If the signoff run does not support 25 MHz, the row changes by decision
record. A check is never relaxed to keep the number. The row can stay
`proposed` while the others are ratified.

Reasons:

1. No GF180 timing number exists, so no number can be ratified as measured.
2. Issue #3 needs a period to time against, and its scope names 40 ns.
3. The RTL checks use cycles. The physical reset release check (R4)
   uses the period of the routed run, independently of clock ratification.

Rejected:

- **The source block's clock.** A result on another process.
- **A number chosen to look competitive.** No evidence behind it.
- **Deferring the whole specification until issue #3 lands.** Unnecessary,
  given partial ratification.

**Update, 2026-12-24.** Run 1 exists: the pre-layout reading in the Context.
It says the target is plausible. Before layout, 25 MHz fits at all five
views, with a margin of +14.34 ns at `ss_125C_3v00`, the slowest. The
stretch misses there: on the netlist mapped for speed, 50 MHz is 2.04 ns
short. A pass is not closure. As of 2026-12-24, run 2 was still pending,
so this decision stayed `proposed` and no clock number was ratified as
measured.

**Update, 2026-12-26.** Run 2 is recorded in
[`20261225-142941-fdb66d4`](../../verification/records/signoff-sta/records/20261225-142941-fdb66d4.md).
At 25 MHz the routed layout met setup with zero violations and met
register-to-register hold at all five views. The worst setup slack was
7.386 ns and the smallest register-to-register hold slack was 0.532 ns.
The run reported all six port timings per view and made no claim about
50 MHz.

The [constraint set](../../verification/records/signoff-sta/records/20261225-142941-fdb66d4.md#constraint-set)
was §5.2 on `main` at `8a9d46e`. It omitted the 0.25 ns clock uncertainty
and the 0.95 early and 1.05 late derates of Decision 4.

**Update, 2026-12-30.** [Record `20261230-171122-daf2ce0`](../../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md)
repeated the 40 ns run with both margins. All five views met setup
with zero violations and met register-to-register hold. The smallest
setup and hold slacks were 5.4593 ns and 0.22786 ns respectively.
Decision 3 and row 8 remain `proposed` pending ratification.

**Update, 2027-01-02.** This decision and the Target cell of row 8 are
ratified through issue #46. The routed signoff evidence is
[record `20261230-171122-daf2ce0`](../../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md),
which is run 2 under Decision 4. It meets each pass condition of
`spec/target-spec.md` §5.2 to §5.4 at all five views of Decision 2:

- **Setup**: constraints complete, zero violations, and a smallest slack of
  5.4593 ns at `ss_125C_3v00`.
- **Hold**: a smallest register-to-register slack of 0.22786 ns at
  `ff_n40C_3v60`, after the 0.25 ns uncertainty and the derates.
- **Port timing**: all six quantities recorded at each view.

25 MHz is therefore supported by measurement and is no longer provisional.
This update changes no number, corner, margin or pass condition. 50 MHz stays
an unratified, optional stretch. It missed setup at `ss_125C_3v00` before layout
and on all five routes of the
[20 ns experiment](../../verification/records/stretch-20ns/records/20261229-200223-beb58eb.md).

### 4. What the timing rows time

Status: `ratified`.

"Setup and hold met at every corner" means post-route STA on the routed
layout, with the parasitics extracted from that layout, a clock propagated
through the routed clock tree, and every port constrained. No external delay
is allocated at the ports: inputs get zero input delay and outputs zero
output delay. The same run publishes six port-timing numbers per view
(`spec/target-spec.md` §5.4). Clock uncertainty of 0.25 ns on setup and hold
and a timing derate of 0.95 early and 1.05 late are applied, and the record
shows them.

The [signoff request](../../flow/sta-signoff.json) sets those margins.
The [runner](../../flow/run_signoff_sta.py) checks the request and the
[response reader](../../flow/signoff_sta.py) checks both sides of each
margin. For R4 it takes the largest removal and signed recovery windows
independently across the five views. Their sum must be strictly less than
the period of the run.

Reasons:

1. Three settings change a timing verdict in practice: the parasitics, the
   clock mode, and which paths are timed. The source block's records 0020,
   0021, 0024 and 0026 each hold a verdict or a requirement that moved when
   one of them changed. None of their numbers is used here. The lesson is.
2. Constraining the clock alone leaves the 17 output ports unconstrained
   and times no path through a port. "Met at every corner" would then mean
   register to register, while reading as the whole block.
3. An allocated input and output budget would be an invented requirement:
   no integration exists to take it from. Zero external delay times every
   port path and yields the numbers an integrator needs.
4. An ideal margin of zero assumes a jitter-free clock and no on-chip
   variation, and a hold failure cannot be repaired by slowing the clock. The
   pre-layout register-to-register hold slack is as low as 0.50 ns
   (`ff_n40C_3v60`), so the omission would matter most where it is thinnest.
   The two values are the pinned PDK install's own flow defaults
   (`libs.tech/librelane/config.tcl`). This repo has measured neither jitter
   nor variation, so they are adopted and not derived. A change to them is a
   new decision record.

Rejected:

- **No uncertainty and no derate.** Optimistic on setup and on hold, against
  the PDK's own defaults, with no measurement to support it.
- **Leaving the margin to the signoff record.** The margin would then be
  chosen after its effect on the result is known.
- **A fixed input and output budget.** The sibling allots 2 ns of each. It
  would invent a requirement here. A later record can adopt one when an
  integration exists.
- **An ideal clock, or no extracted parasitics.** Both are optimistic on
  setup, and the ideal clock hides what the clock tree does to hold.

### 5. Source decision records

Status: `ratified`.

The issue asks for each record that changes the interface or the meaning of
an output. All 26 are listed so that none is skipped. Paths are under
`spec/decision-records/` of the source block at `8945992`.

| Record | Status there | What it touches | Here |
|---|---|---|---|
| [0001](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0001-input-domain-interface-and-corner-matrix.md), Decisions 1 to 3 | ratified | Input domain, behaviour outside it, port table, reset, handshake, `start` while busy, latency | **Adopted.** All but one clause of the `result` row, which 0023 replaces |
| 0001, Decisions 4 to 6 | ratified | Its corner matrix, evidence mapping and operating conditions | Not applicable. Views of another process. Replaced by Decisions 1 and 2 here |
| [0023](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0023-result-is-unspecified-while-the-core-is-busy-record-0001-decision-3-result-row-superseded-in-part.md) | **proposed** | `result` while the core is busy | **Adopted.** Reason below |
| [0026](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0026-data-inputs-and-the-rst_n-release-need-a-hold-window-after-the-clk-edge-a-number-record-0001-does-not-carry.md) | **proposed** | Hold window on the inputs, removal and recovery on `rst_n` | **Adapted.** Reason below |
| [0017](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0017-pipelined-column-halves-cost-two-cycles-per-montgomery-iteration-a-priced-contingent-supersession-of-the-0001-latency-clause.md) | ratified | The latency clause, if a pipelined design lands | Not applicable. Reason below |
| [0019](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0019-pipelined-column-halves-do-not-meet-100-mhz-at-the-binding-corner-dr-0017-contingency-lapses.md) | proposed | Records that the 0017 condition failed | Not applicable. It confirms the line above |
| [0025](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0025-the-two-recorded-side-channel-exposures-are-priced-on-record-20261221-202228-17de4f5-and-neither-closure-is-adopted.md) | proposed | Prices two side-channel fixes; adopts neither | Not applicable as a measurement. Its standing matches `spec/target-spec.md` §3.5: no countermeasure |
| 0002, 0004, 0005 (ratified), 0007 (proposed) | as listed | Clock closure and cell selection of the source process | Not applicable |
| 0003, 0006 (ratified), 0010, 0012 (proposed) | as listed | LVS evidence of the source layout | Not applicable as verdicts. One rule is kept: LVS runs against the as-built netlist of the same run (0006, Decision 2) |
| 0008, 0009, 0022 | proposed | Re-qualification under a PDK revision | Not applicable |
| 0011, 0013, 0014, 0015, 0016, 0018 | proposed | Timing probes of a Montgomery kernel that is not in the pinned RTL | Not applicable |
| 0020, 0021 (ratified), 0024 (proposed) | as listed | The source block's clock row, per corner | Not applicable as numbers. Their measurement lessons are in Decision 4 |

**Why 0023 is adopted.** Record 0023 is `proposed` upstream, so upstream's
ratified text still says `result` holds during a computation. It is adopted
here anyway, for four reasons:

1. The pinned RTL is the file record 0023 measured. On it, `result` is the
   working register of the loop. The one-off run above reproduced the
   counts of its table: at `WIDTH=8`, `modexp(3, 5, 13)` differs from the
   previous result in 109 of 109 busy cycles, `modexp(5, 3, 7)` in 23 of
   109 and `modexp(6, 9, 13)` in 98 of 109.
2. A spec may not promise what the block does not do. Verification is the
   product.
3. It changes no RTL and no port. It narrows a promise to what the block
   meets, and the part that was true (the idle hold) is kept and tested.
4. The interface check that issue #2 brings over is written against it: one
   test per clause, and a test that records the busy window without
   asserting on it.

The alternative that keeps the promise, an output register, is an RTL
change. It goes to the source block first and arrives here as a pin bump.

**Why 0026 is adapted.** Record 0026 is `proposed` upstream. It measured,
on the source block's layout, that the inputs and the `rst_n` release need
windows after the clock edge once the clock tree's delay is propagated.
Those numbers belong to that layout in that process and are not used here.
Two things carry over, because they are properties of the interface and not
of a layout:

- **Sampling.** The inputs are sampled at the `clk` edge. That is a
  function of the RTL and is verified by simulation.
- **Holding.** The inputs must then be held, and `rst_n` released inside a
  removal and recovery window. Those are physical requirements. Their values
  are whatever the GF180 layout measures, and only the GF180 layout can
  measure them (`spec/target-spec.md` §5.4).

The record leaves its wording to the operator of that repo. Adopting the
requirement here settles it for this repo, by this record's own
ratification.

**Why 0017 is not applicable.** Record 0017 replaces the latency clause of
record 0001 if, and only if, a pipelined design lands in the RTL. None has:
record 0019 records its probe failing, and the pinned RTL is the
square-and-multiply core that record 0001's formula describes. The formula
stands (`spec/target-spec.md` §3.4). A pin bump that brings such a design
would need a new record here.

## Alternatives considered

- **Copy the source block's supply, corners and clock.** Rejected. They are
  results on another process, and `CLAUDE.md` forbids using one as a target.
- **Decide each row when it is first measured, with no record now.**
  Rejected. Issue #3 needs the corner set and the period before it can
  measure anything.
- **Ratify only after issue #3.** Rejected as a requirement. The status
  line allows a partial ratification, so the operator can hold row 8 and
  ratify the rest.

## Consequences

- Issue #3 has a period, a corner set, and a definition of what its numbers
  can and cannot claim.
- The interface is specified clause by clause, and each clause names a test.
- The clock row is ratified at 25 MHz (update of 2027-01-02 in Decision 3).
  If it moves, the `README.md` table moves with it, by record.
- The supply choice keeps the supply grid geometry already committed in
  `flow/request-par.json`. A later move to another supply re-derives it and
  re-runs DRC against that supply's rules.
- Signoff requires the as-built netlist of each place-and-route run. A
  layout without one cannot pass row 9.
- A signoff run that constrains only the clock does not satisfy row 8, even
  if every slack is positive.
- Adopting 0023 and 0026 here does not change their status upstream. If the
  source block later rules otherwise, this repo's text still describes the
  pinned file. It changes when a pin bump changes the file, by record.
- The port-timing numbers will be what the layout measures. If an integrator
  cannot meet them, the fix is an RTL change in the source block first.

**Update, 2026-12-26.** The [port timing table](../../verification/records/signoff-sta/records/20261225-142941-fdb66d4.md#port-timing-54)
gives the first routed readings under the earlier constraints.

**Update, 2026-12-30.** The [port timing table under Decision 4](../../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md#port-timing-54)
gives the six readings at each view. For R4, the largest removal window
of 3.72669 ns and the largest recovery window of −0.46397 ns sum to
3.26272 ns, below the 40 ns period.
