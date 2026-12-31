# flow

Synthesis and place-and-route recipes (Yosys, OpenROAD), driven through klt.

## Synthesis and pre-layout timing

```bash
./scripts/setup-env.sh          # .venv with the pinned klt and cocotb
python3 flow/run_prelayout.py   # about a minute
```

`run_prelayout.py` maps `rtl/modexp.v` at `WIDTH=16` onto
`gf180mcu_fd_sc_mcu9t5v0`, times the netlists at the library's five 3.3 V
corners, and checks each timed netlist bit for bit against Python's `pow`. It
prints the tables and leaves the reports, netlists and `summary.json` in
`flow/build/prelayout/evidence/`, which git ignores. Recorded results are in
[`verification/records/synthesis-baseline/`](../verification/records/synthesis-baseline/).

`setup-env.sh` does not install these. The versions are the ones the record
used:

| Needed | Version | Checked by the script |
|---|---|---|
| gf180mcuD PDK | `open_pdks` `f6eeac7dad085ffcc829ccfd721f7b4ce39edcf7` | yes, through `pdk.env` |
| Yosys | 0.67 | no; `summary.json` names it |
| OpenROAD | 26Q3-1510-g6cb3f2b704 | no; `summary.json` names it |
| Icarus Verilog | 13.0 | no; `summary.json` names it |

`pdk.env` looks for the PDK in `~/.ciel` unless `PDK_ROOT` is set. If it is
missing, the error gives the install command. The script also refuses any `klt`
other than the commit in `layout/toolchain.json`.

| Request | What it does |
|---|---|
| `synthesize-modexp.json` | Netlist `40ns`: 40 ns delay target at `tt_025C_3v30` |
| `synthesize-modexp-speed.json` | Netlist `speed`: no delay target |
| `sta-modexp.json` | Times `40ns` with only the clock defined, so setup and hold are register to register |
| `sta-modexp-ports.json` | Times `40ns` with zero port delays. The worst hold slack is then the `rst_n` removal check |
| `sta-modexp-speed.json` | Times `speed` with only the clock defined |

- **`WIDTH` is set to 16 in the requests** although 16 is the default. Leaving it
  out gives a different netlist.
- **Do not run two `klt sta` requests from this directory at the same time.** At
  the pinned commit they overwrite each other's scripts and report wrong slacks
  without an error. The script gives each run its own directory.
- **These are estimates before layout.** They have no wire load and an ideal
  clock.

## Place and route, and DRC

```bash
./scripts/setup-env.sh     # once, as above
python3 flow/run_par.py    # about five minutes
```

`run_par.py` writes the `40ns` netlist with `synthesize-modexp.json`, routes it
with `request-par.json` and runs `klt drc --deck gf180mcu` on the routed GDS. It
needs the PDK, Yosys, OpenROAD and Icarus listed above. It checks the netlist
before and after place-and-route bit for bit against `pow`, and runs the same
DRC command on a copy of the GDS with one Metal1 spacing violation drawn in,
which has to be reported. The GDS, DEF, as-built Verilog, SPEF and reports land
in `flow/build/par/evidence/`, which git ignores. Recorded results are in
[`verification/records/place-and-route/`](../verification/records/place-and-route/).

## Signoff timing

```bash
./scripts/setup-env.sh             # once, as above
python3 flow/run_signoff_sta.py    # about a minute
```

`sta-signoff.json` is the constraint set of `spec/target-spec.md` §5.2 at 40 ns on
the committed DEF and SPEF of
[place-and-route record `20261225-121815-f3160b0`](../verification/records/place-and-route/records/20261225-121815-f3160b0.md).
To time another layout, copy the request, set `def` and `spef` relative to the
copy, and pass it with `--request`. The script
adds `report_instances` (every flip-flop of the as-built netlist) to a staged
copy, and `signoff_sta.py` turns the response into the §5 table. Recorded results
are in
[`verification/records/signoff-sta/`](../verification/records/signoff-sta/).

- **Margins.** The request sets 0.25 ns of clock uncertainty on setup and
  hold and 0.95 early and 1.05 late timing derates. The runner checks both
  the request and the values reported as applied, including in the clock-only
  control.
- **Reset release (R4).** The table and summary record the largest removal
  and signed recovery windows across all five views, the view for each and
  the time left for release. Their sum must be strictly less than the period.
- **Register-to-register hold is not `worst_hold_slack_ns`.** With the ports
  constrained that is an input port's slack, which §5.3 does not count. The table
  takes the minimum over every register's `instance_paths.out_of.hold`, and the
  script checks it against a second run with only the clock constrained.
- **Three more requests run as controls**: 5 ns has to miss setup, a run without
  the SPEF has to be rejected, and the clock-only run has to agree on hold.
- The script exits non-zero after writing the evidence if a view misses setup
  or hold or the five views share no reset release window.

## Power from simulated activity

```bash
python3 flow/run_power.py                # one process at a time; many minutes
python3 flow/run_power.py --parasitics-only   # SPEF coverage check alone
python3 verification/test_power_report.py   # self-test, no PDK or tools
```

`run_power.py` simulates the as-built netlist of the routed layout with the PDK's
cell models (zero delay) in three cases, idle, random exponentiations and
`exp_in = 16'hFFFF`, and runs OpenROAD `report_power` on each VCD with the
committed DEF and SPEF, at the five views of `sta-signoff.json`, at 40 ns and
80 ns. It needs Icarus Verilog, OpenROAD 26Q3-1510 and the pinned PDK, not klt:
`klt sta` takes no VCD ([klayout-tools#12032](https://github.com/2AMLogic/klayout-tools/issues/12032)).
The full run writes to `flow/build/power/` and `--parasitics-only` to
`flow/build/power-parasitics/`, so neither removes the other's evidence.
The results are **simulated estimates**, recorded in
[`verification/records/power/`](../verification/records/power/). The spec has no
power target.

## 20 ns stretch experiment

Run from the repository root with the same pinned environment and OpenROAD on
`PATH`. Generate the native klt requests once, then select a pair by name.
For example, these commands run attempt A. The
[comparison record](../verification/records/stretch-20ns/records/20261229-200223-beb58eb.md) gives the settings and measurements for A through E.

```bash
./scripts/setup-env.sh
python3 flow/stretch_requests.py
speed=verification/records/synthesis-baseline/artifacts/20261223-082806-7495a2d
run=a
python3 flow/run_par.py --request "flow/build/stretch-requests/par/$run.json" \
    --synth-report "$speed/synthesize-modexp-speed.json"
python3 flow/run_signoff_sta.py --request "flow/build/stretch-requests/sta/$run.json"
```

Repeat the last two commands with `run=b`, `run=c`, `run=d` and `run=e`. Each P&R request
reads the same committed speed netlist. The synthesis report binds that
netlist by SHA-256 for the bit-exact check. Each STA request points at the DEF
and SPEF from its own route. The runner reads the adjacent as-built Verilog
to select the register instances. The five views, port constraints, propagated
clock, and all three signoff controls come from the 40 ns flow. A measured
timing miss produces a nonzero exit after the controls and summary are written.

For a selected request `<name>.json`, the runners keep scratch and evidence in
`flow/build/par-runs/<name>/` and `flow/build/sta-runs/<name>/`. Give distinct
runs distinct filenames. The P&R request's `outputs.dir` points to the `run/`
directory of its scratch tree, relative to the request file. With no arguments
the runners use the 40 ns requests and their original directories.

## Structural power delivery (T1 item 11)

**Every `klt place-and-route` request in this directory carries a `power`
block, and every digital claim built on one is gated on three reads, not
one.** Without `request.power`, `klt place-and-route` still reaches
`target_stage: "route"` and reports `status: "ok"` having run no `tapcell`,
no `global_connect`, no `pdngen` and no filler placement — the routed DEF
has no `SPECIALNETS` section at all, and gate-level LVS still reports
`match`, because a signal-only compare has nothing to say about power. That
is the exact shape `sky130-fpga#41` and `sky130-usb2-phy#59` shipped with.

**`power.row_rail.emitted: true` in a response is not evidence of a PDN
either.** It is a `sky130_fd_sc_hd`-only routing-obstruction fallback
(klayout-tools issue #1442): a real, drawn row-rail shape that keeps the
router from treating a standard cell's own `VPWR`/`VGND` rail as open space
even when `request.power` was omitted entirely. It draws no strap grid, runs
no `tapcell`, and inserts no filler — `emitted: true` only means the
fallback fired, never that a PDN exists.

The three gates, and where each is read:

1. **`power.pdn: true`** in the P&R response, with a named tapcell master.
2. **`power_connectivity.status: "match"`** in a `klt lvs` response — which
   requires `reference.form: "gate-level-verilog"`, the only reference form
   for which `klt lvs` runs the power/ground half of the compare at all.
   Gate on **both** `status` and `power_connectivity.status`; the exit code
   reflects the signal verdict only.
3. **A `klt erc` supply read** declaring `power_net`/`ground_net` as
   `"kind": "supply"` over every strap layer, reporting one electrical
   island per supply and zero `missing_tie`.

`request-par.json` in this directory is a starter request for gate 1 above.
Its `power` block takes the grid from the pinned `klt`:
`"preset": "gf180mcu_9t_6M"` is the tool's own strap and via-stack recipe for
`gf180mcu_fd_sc_mcu9t5v0`, and `power_net`/`ground_net` name the supplies that
gate 3 reads. `klt` echoes the expansion in its response: `power.straps[]`
gives each strap's layer and spacing, and `power.connects[]` the via tuning.
Strap width, pitch and offset are not in the response. They are in the
`add_pdn_stripe` lines of `flow/build/par/run/pnr_modexp_floorplan.tcl`,
which the run writes; `run_par.py` keeps a copy with the evidence. A `klt` pin bump can change the
preset, so compare those lines after one.

A block that needs its own via tuning can set `power.connects` next to the
preset; it replaces the preset's entries. Leave `split_cuts` out of it:
klayout-tools
[measured that setting as DRC-dirty](https://github.com/2AMLogic/klayout-tools/blob/af4268097dde4c1abbd3bc862dd3fa95b6c5e952/docs/cli/place-and-route.md#split-cut-pitch-and-deck-checks-issue-9239)
on this library.

The utilization, IO layers, clock period and power preset are the starting
values, unchanged by the first routed run. Gates 2
and 3 are `klt lvs` and `klt erc` requests in [`layout/`](../layout/README.md).

## LVS and supply check

```bash
./scripts/setup-env.sh        # once, as above
python3 layout/run_checks.py  # about two minutes
```

It needs the pinned PDK and the committed place-and-route record; it needs no
Yosys, OpenROAD or Icarus. It runs these two commands on the committed GDS:

```bash
klt lvs <layout/lvs-request.json, with $PDK_ROOT and $PDK filled in>
klt erc <modexp.gds> layout/erc-supply.json --top modexp --deck gf180mcu --findings-only --compact
```

`klt erc` exits 4 on a clean run here, because `--findings-only` leaves the
antenna half `not_checked`. Read `erc_status` and `erc_coverage`, not the exit
code. `klt lvs` exits 0 on a signal match even when power mismatches, so read
`power_connectivity.status` too.

The script then breaks scratch copies of the GDS, one fault each, and fails
unless each fault is reported. Recorded results are in
[`verification/records/lvs-supply/`](../verification/records/lvs-supply/).
