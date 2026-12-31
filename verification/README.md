# verification

cocotb testbenches. Recorded results are append-only evidence.

The checks below run on `rtl/modexp.v` in simulation, on every pull request. They
are functional checks of the RTL. They say nothing about GF180 timing, area or
layout. The [netlist check](#bit-exact-check-of-a-mapped-netlist) and the
[records](#records) cover the GF180 netlist. CI does not run them, because they
need the PDK.

## Reproduce from a clean checkout

You need Python 3.10 or later, Icarus Verilog (`apt-get install iverilog`) and
network access to GitHub and PyPI.

```bash
./scripts/setup-env.sh   # .venv with klt and cocotb at their pins
npm run check:ci         # everything CI runs
```

`setup-env.sh` installs `klt` from the commit in `layout/toolchain.json` and
cocotb from `verification/requirements.txt`. The scripts switch to `.venv` by
themselves, so there is nothing to activate. `npm` only names the commands; each
one also runs directly:

| Check | Command | Expected result |
|---|---|---|
| `npm run test:pin` | `python3 verification/check_reuse_lock.py`, then `python3 verification/test_check_reuse_lock.py` | 11 pinned files match; the self-test passes |
| `npm run test` | `python3 verification/cross_check.py` | 2000/2000 match, 500 at each of `WIDTH` 4, 6, 8 and 16 |
| `npm run test:interface` | `python3 verification/interface_check.py` | 10 tests pass at the default `WIDTH` and at 4, 6, 8 and 16 |
| `npm run test:interface:mutants` | `python3 verification/interface_check.py --mutants` | 15 of 15 mutants killed, each by the test it names |
| `npm run test:signoff` | `python3 signoff/check_signoff.py`, then `python3 signoff/test_check_signoff.py` | The signoff record reproduces; the self-test passes ([what it checks](../signoff/README.md)) |
| `npm run test:mutation` | `python3 verification/mutation_check.py` | 11 mutants: 10 killed, 1 documented equivalent, 0 survived |

Every script exits 0 only on the expected result. These results were obtained
with `klt` 0.10.9, cocotb 2.1.0 and Icarus Verilog 13.0. CI installs Ubuntu's
Icarus package, which may be a different version; `cross_check.py` prints the
versions it used.

Every simulation goes through `klt functional-verification`. A failing run keeps
its files and prints where they are.

## Pin check

`check_reuse_lock.py` compares every file in `reuse.lock.json` with its recorded
sha256, and refuses a lock that records a local edit to the RTL.
`test_check_reuse_lock.py` runs it on temporary copies that must fail: one byte
changed in each pinned file in turn, a missing file, an edited RTL whose edit is
written into the lock, and a malformed lock.

## Bit-exact cross-check

`cross_check.py` draws random `(base, exp, mod)` with `base < mod` and `mod > 1`,
and compares each result with Python's `pow(base, exp, mod)`.

- **Seed**: base seed `20260807`. Each width uses `base seed * 1000 + WIDTH`, so
  `WIDTH` 16 uses `20260807016`.
- **Cases**: 500 per width.

Both are constants in `_repo_utils.py` (`PINNED_BASE_SEED`, `DEFAULT_CASES`), and
the script prints them. The same seed gives the same vectors on every run. A run
fails if its transcript is short, or if the simulated design has a different
width from the one requested.

`python3 verification/cross_check.py --exhaustive` runs every in-domain vector
instead: 1,904 at `WIDTH` 4 and 15,840 at `WIDTH` 5.

To check another copy of the RTL, pass its path as `rtl_source` to
`cross_check.run_width()`. There is no command-line flag for it, so the CI check is
always of `rtl/modexp.v`. This does not work on a mapped netlist: `run_width()`
compiles one file, so the cells are undefined, and it sets `WIDTH`, which a netlist
no longer has. Use the netlist check below.

## Bit-exact check of a mapped netlist

`gate-level/netlist_check.py` runs the `WIDTH` 16 vectors above, with the same seed
and the same 500 cases, on a netlist from `klt synthesize`.
`flow/run_prelayout.py` runs it on every netlist it times
([how to run it](../flow/README.md#synthesis-and-pre-layout-timing)).

It fails on a wrong result, a short transcript, a width other than 16, or a netlist
whose hash is not the one in the synthesis report. `run_prelayout.py` also changes
one gate in a copy of the netlist and stops if the check does not notice.

The cell models run without delays, so this checks function and not timing.

The request names the PDK install `$PDK_ROOT` points to, so klt does not stop when
the host has a second `gf180mcuD` install. `gate-level/test_netlist_check.py` checks
that, and with klt installed also hands the block to klt's own validator
(`npm run test:netlist-check`, part of `check:ci`). It needs no PDK.

## Post-layout bounded-delay experiment

```bash
./scripts/setup-env.sh
python3 verification/gate-level/postlayout_check.py --out DIR   # about 30 to 40 minutes
```

`DIR` is a new directory inside the repository. The script exports SDF for
`ss_125C_3v00` and `ff_n40C_3v60` from the committed DEF and SPEF, and runs the
500 vectors and the ten interface checks on the routed netlist at 40 ns through
`klt functional-verification`. It also times every arc of every cell instance in
simulation against the SDF, and runs two controls. It needs the PDK and
OpenROAD, so CI does not run it.

Two adaptations are made for Icarus, both in `gate-level/postlayout_sdf.py`: the
entries of each cell arc are merged to one (a `max` and a `min` file, so the
delays are not kept per input state or edge), and edge-sensitive `ifnone` paths of
the cell models become plain paths. The result and its limits are in
[record `post-layout-functional`](records/post-layout-functional/).

Because of that merge the runs do not show the transitions of the extracted
export, and signoff item 7 is unmet: the manifest does not cite them.
`npm run test:postlayout-check` tests the runner's clock period and scratch
handling without the PDK or a simulator.

Icarus enforces no timing check. Setup, hold, recovery and removal are the
evidence of the [signoff STA](#records), not of this run.

## Signoff-timing extraction

`test_signoff_sta.py` checks the signoff request and `flow/signoff_sta.py`, which reads a `klt sta` response
of the routed layout, on a small made-up response: a negative input-port hold slack
with a passing register-to-register result, setup and hold misses, and responses
that must be rejected (`npm run test:signoff-sta`, part of `check:ci`). It needs no
PDK and says nothing about the layout; the real run is
[`flow/run_signoff_sta.py`](../flow/README.md#signoff-timing).
The fixture checks both sides of each margin, signed reset limits from
different views and rejection when their sum reaches or exceeds the period.

## Interface-contract regression

`interface_check.py` runs `test_modexp_interface.py`. Before driving the DUT,
each test checks the four single-bit ports and the four vector ports against
the requested width. The request passes that width to cocotb as
`MODEXP_EXPECTED_WIDTH` (16 by default). The bench samples the ports in
every cycle. It covers `start` (dropped while busy, operands captured on the start
cycle), `done` (high for one cycle), reset (asynchronous, and usable
mid-computation) and latency:

```
WIDTH*(WIDTH+3) + popcount(exp)*(WIDTH+2) + 2   cycles from start to done
```

The contract is the source repo's: its decision records
[0001](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0001-input-domain-interface-and-corner-matrix.md)
(Decision 3) and
[0023](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/spec/decision-records/0023-result-is-unspecified-while-the-core-is-busy-record-0001-decision-3-result-row-superseded-in-part.md).
Record 0023 leaves `result` unspecified while the core is busy, so the tests report
it there and assert nothing. Issue #1 sets this repo's own specification. If it
changes the contract, these tests change with it.

With `--mutants`, each one-line fault in `interface-mutants.json` is applied to a
temporary copy of the RTL. The test that the fault names must fail on it.
The `base-in-one-bit-wider` control changes `base_in` to `[WIDTH:0]`. At
`--mutant-width 4` the bench sees five bits where it expects four.

## Seeded-mutant check

`mutation_check.py` shows that the bit-exact check can fail. It applies 11
single-edit faults to temporary copies of the RTL. Each copy runs the random
vectors at `WIDTH` 4 and 6, then all 1,904 in-domain vectors at `WIDTH` 4. The
unmodified RTL has to pass the same runs first.

A mutant is killed when a run records a wrong result. A mutant that survives fails
the check, unless it carries a written argument that the edit cannot change any
result. Two entries need explaining:

- **`gt-for-ge-2m` is killed only by the exhaustive sweep.** It matches `pow` on
  every random vector above, at all four widths. The sweep finds 2 wrong results in
  1,904; the first is `modexp(6, 2, 9)`, which returns 9 instead of 0. Do not drop
  the sweep to save time.
- **`narrow-mm-red` is equivalent and must survive.** It narrows a net whose upper
  two bits nothing reads. The argument is in `MUTANTS`, and the check fails if a run
  ever contradicts it.

`python3 verification/mutation_check.py --list` prints the table. `--only NAME`
runs one mutant.

## Files taken from `sky130-modexp`

The harness comes from the same pinned commit as the RTL, and `reuse.lock.json`
lists every file. These files differ from upstream:

| File | Local change |
|---|---|
| `cross_check.py` | Evidence-record minting removed (`--mint-record`, `--author`, `--supersedes`). It needs upstream's artifact-store modules, which are not here. Messages point to this file instead of `docs/environment.md`. |
| `interface_check.py` | Messages point to this file instead of `docs/environment.md`. Width overrides also set `MODEXP_EXPECTED_WIDTH`. |
| `request-modexp-interface.json` | Sets the expected default width to 16. |
| `test_modexp_interface.py` | Checks each port's declared width at bring-up. |
| `interface-mutants.json` | Adds the widened `base_in` control. |
| `mutation_check.py` | Messages point to this file instead of `docs/environment.md`. |

Comments in the copied files still refer to upstream's issue numbers, decision
records and scripts. Look those up in `sky130-modexp` at the pinned commit. The
self-tests of the copied scripts stay upstream.

## Formal equivalence of the mapped netlist

```bash
python3 verification/formal/equiv_check.py   # about two minutes
```

It proves the committed `40ns` netlist of the synthesis baseline equivalent to
`rtl/modexp.v` at `WIDTH=16`, and prints the number of proven and unproven
points. It needs Yosys (the record used 0.67) and the PDK that `flow/pdk.env`
pins, and fails when either is missing. It does not need `.venv`. `--report
FILE` writes the JSON report, with the SHA-256 of the inputs.

Synthesis recoded the 3-bit `state` as six one-hot bits, so registers cannot be
paired by name there. `formal/state-map.json` states which netlist bit stands
for which RTL state. Every flip-flop of both designs is cut, and Yosys `sat`
proves that the relation between the two register sets holds at reset, is kept
by every step and gives equal outputs. The script's docstring lists the points.

`klt equiv` has no input for a state map
([klayout-tools#10176](https://github.com/2AMLogic/klayout-tools/issues/10176)).
The same issue shows that Yosys `equiv_make -encfile` without undef modelling
can report a netlist with a two-hot state as proven. Here the netlist's six
state bits are compared one by one with the encoded RTL state, and no decoder
stands between them.

The run ends with three controls: one gate changed, two states swapped in the
map, and a deadline too short to finish. The first two must be
`not_equivalent` and the third `inconclusive`. CI runs only the self-test of
the verdict logic (`npm run test:formal-check`), which needs neither Yosys nor
the PDK. It does not run the proof.

## Records

Records follow the
[format of `sky130-modexp`](https://github.com/2AMLogic/sky130-modexp/blob/8945992fef55770a70f38409a4e9b43b18b9696c/verification/README.md#record-format):
`records/<kind>/records/<id>.md`, with the raw files in
`records/<kind>/artifacts/<id>/`. The id is the UTC time and the short commit the
run was made from. A record is never edited or deleted. A later record supersedes
it and says why.

| Kind | What it holds |
|---|---|
| `formal-equivalence` | The proof of the mapped netlist against the RTL, from `formal/equiv_check.py` |
| `synthesis-baseline` | Synthesis, pre-layout timing and the netlist check from `flow/run_prelayout.py` |
| `place-and-route` | The routed layout, its DRC report and control, and area from `flow/run_par.py` |
| `lvs-supply` | Power-aware LVS and the supply check of a routed layout, with their controls, from `layout/run_checks.py` |
| `signoff-sta` | Timing of the routed layout at five views, and its controls, from `flow/run_signoff_sta.py` |
| `post-layout-functional` | The functional suite on the routed netlist with extracted delays, and its controls, from `gate-level/postlayout_check.py` |
| `power` | Simulated power estimates of the routed layout at five views, and their controls, from `flow/run_power.py` |
| [`stretch-20ns`](records/stretch-20ns/records/20261229-200223-beb58eb.md) | Five 20 ns routes of the speed netlist, with extracted timing and controls at all five views |

The CI checks on this page have no records. They are gates that run again on every
pull request.
