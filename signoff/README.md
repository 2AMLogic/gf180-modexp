# signoff

The block manifest for `modexp` and the tier report `klt signoff` grades from
it, with the `klt` pinned in `layout/toolchain.json` (0.10.9).

**The report says `tier: none`, with 7 of 11 T1 items met. No tier is claimed.**
The manifest follows the `Partially Ratified` status in `spec/target-spec.md`.
The Target cells of rows 1–7, 9 and 10 are marked `ratified` on merge of the
ratification PR. Row 8 (clock) remains `proposed`.

| File | What it is |
|---|---|
| `block-manifest.json` | What the block is, the spec rows and their status, and the evidence cited per item |
| `item{1,2,9,10}-inventory.json` | What each attestation checks |
| `envelopes/item{1,2,9,10}.json` | What `klt signoff --attest` wrote from the inventory |
| `tier-report.json` | The graded report |

```bash
./scripts/setup-env.sh
.venv/bin/klt signoff --manifest signoff/block-manifest.json   # exit 3: below T1
npm run test:signoff                                           # the drift check
```

## Met items, and what "met" covers

| Item | Covers | Does not cover |
|---|---|---|
| 1 Design sources | `rtl/modexp.v`, the two synthesis requests and the two netlists of record `20261223-082806-7495a2d`, by recorded sha256 | Synthesis is not re-run |
| 2 Layout | The routed `modexp.gds` of record [`20261225-121815-f3160b0`](../verification/records/place-and-route/records/20261225-121815-f3160b0.md) (sha256 `c975f88a…9eec`) and the eight files `python3 flow/run_par.py` reads, by sha256. A local rerun on 2026-12-29 gave a byte-identical GDS | `klt` and CI do not re-run place-and-route. OpenROAD and Yosys are not pinned by the bound files. What is drawn is left to items 3, 4 and 11 |
| 3 DRC clean | `drc.json` of that record: `gf180mcu` deck `sha256:7c0dac60…f848c`, `clean`, 0 violations, on the GDS above | Everything under [DRC coverage gaps](#drc-coverage-gaps) |
| 4 LVS clean | [`lvs.json`](../verification/records/lvs-supply/artifacts/20261225-153438-368d7b6/lvs.json), KLayout engine, the GDS above against the routed `modexp.v`: `status` `match`, `power_connectivity.status` `match` | The inside of a standard cell; cells are black boxes. `body_verification` is `unchecked` |
| 9 Testbenches shipped | The bit-exact, interface, mutation, netlist-check, formal-equivalence and signoff-timing benches and the files they use; each has a cold start | The netlist and timing bench needs the PDK, Yosys and OpenROAD. Its attested cold start only validates the netlist-check request; `python3 flow/run_prelayout.py` is the reproducing run. The equivalence proof needs Yosys and the PDK. Its attested cold start only tests the verdict logic; `python3 verification/formal/equiv_check.py` is the proof. Signoff timing needs the PDK. Its attested cold start only tests the extraction on a made-up fixture; `python3 flow/run_signoff_sta.py` times the layout |
| 10 Repo hygiene | `LICENSE` by content, the README, spec and reproduction pages by presence, the `signoff` CI job, and the pin check with its failing cases | What the pages say. An edit to them is not drift |
| 11 Power delivery | The [`erc.json`](../verification/records/lvs-supply/artifacts/20261225-153438-368d7b6/erc.json), the `lvs.json` of item 4 and the routed `place-and-route.json`; see [below](#power-delivery) | IR drop, electromigration and antenna. A tie passes with one connected tap per well shape |

The reports of items 3, 4 and 11 were run on the GDS of item 2. Items 2, 4 and
11 are re-hashed against the file in the tree. For item 3 the text report says
`input: not re-hashed`: `drc.json` names no layout path, so `klt` compares its
recorded hash with the manifest pin and with the stream item 2 attests. The
`place-and-route.json` pin is the hash of the netlist it read (`3bbd1966…`), not
of the GDS; the run's `summary.json` lists both.

## DRC coverage gaps

From the `coverage` block of `drc.json`. The manifest repeats these three lists
in `coverage_disclosed` and sets `require_coverage_disclosure`, so item 3 grades
`unmet` if they stop matching the report.

**`layers_in_stream_without_rules`** (7 layers):
`0/0`, `21/10`, `34/10`, `36/10`, `63/63`, `81/10`, `204/10`

**`rules_skipped`** (56 rules, each with no geometry to apply to):
`bjt.separation.comp.1`, `cap_mk.ongrid.1`, `comp.separation.guard_ring_mk.1`,
`comp.tap_distance.nwell.lv.1`, `comp.tap_distance.psub.lv.1`,
`comp.width.moscap.1`, `diode_mk.ongrid.1`, `dnwell.ongrid.1`,
`drc_bjt.ongrid.1`, `efuse_mk.enclosing.lvs_source.1`, `efuse_mk.ongrid.1`,
`efuse_mk.space.1`, `esd.area.1`, `esd.holes_area.1`, `esd.overlap.comp.1`,
`esd.separation.nplus.1`, `esd.separation.pplus.1`, `esd.space.1`,
`esd.width.1`, `fusetop.ongrid.1`, `ldmos_xtor.enclosing.mvpsd.1`,
`metal1.separation.guard_ring_mk.1`, `metal2.separation.guard_ring_mk.1`,
`metal3.separation.guard_ring_mk.1`, `metal4.separation.guard_ring_mk.1`,
`metal5.separation.guard_ring_mk.1`, `metaltop.ongrid.1`,
`metaltop.separation.guard_ring_mk.1`, `metaltop.space.1`, `metaltop.width.1`,
`mim.enclosing.fusetop.1`, `mim.enclosing.via4.1`, `mim.space.1`,
`mim_l_mk.ongrid.1`, `mvpsd.ongrid.1`, `mvsd.ongrid.1`,
`mvsd.separation.dnwell.1`, `mvsd.width.1`, `nwell.separation.guard_ring_mk.1`,
`pad.enclosing.metal5.1`, `pad.ongrid.1`, `plfuse.ongrid.1`,
`plfuse.separation.comp.1`, `plfuse.separation.esd.1`,
`plfuse.separation.nplus.1`, `plfuse.separation.resistor.1`,
`plfuse.separation.sab.1`, `poly2.enclosing.sab.1`,
`poly2.separation.guard_ring_mk.1`, `res_mk.ongrid.1`, `resistor.ongrid.1`,
`sab.area.1`, `sab.ongrid.1`, `sab.separation.contact.1`, `sab.space.1`,
`sab.width.1`

**`deck_scope`**:
`10.4.2 MIM Option B`, `10.7 DRC_BJT Mark Layer`, `7.12 Contact`, `7.13 Metaln`, `7.14 Vian`, `7.15 MetalTop`, `7.4 Nwell`, `7.5 Comp`, `7.7 Poly2`, `7.8 Nplus`, `7.9 Pplus`, `9.1 Bond Pad`, `EF`, `ESD`, `GR`, `MDN`, `MDP`, `OFFGRID`, `SB`

The deck is `klt`'s curated one. The PDK's own KLayout deck was not run, no
metal density rule is evaluated, and the run record lists the unmodeled and
approximated rules and the voltage-domain limit.

## Power delivery

| Read | Value |
|---|---|
| `power.pdn` | `true` |
| `power.tapcell_master` | `gf180mcu_fd_sc_mcu9t5v0__filltie` |
| `power.straps` layers | Metal1, Metal4, Metal5, each in the stackup of [`layout/erc-supply.json`](../layout/erc-supply.json) |
| Matched islands, `VDD` / `VSS` | 1 / 1 |
| `erc_status` / `erc_finding_count` | `clean` / 0 |
| `erc_coverage.layers_in_stream_without_declaration` | `21/10`, `204/10` (well pin labels), `63/63` (cell text) |
| `status` | `not_checked`: antenna coverage, left out with `--findings-only` |

`layout/erc-supply.json` names no cells. Its `nwell_tie` and `substrate_tie`
check that the taps connect to `VDD` and `VSS`; both are in
`erc_coverage.checked`.


## Unmet items

The tool's reason is `no_evidence` for all four: the manifest cites nothing for
them.

| Item | Why it is unmet | Work that would close it |
|---|---|---|
| 5 Corner verification vs a ratified spec | The clock target is still proposed. The [40 ns timing record](../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md) uses the margins of §5.2. The manifest cites no timing or functional report for this item | Ratify the clock row, then cite the five-view `klt sta` report and a committed `klt functional-verification` report |
| 6 Monte Carlo | Nothing is declared either way. The checklist asks a block with no statistical spec row to say so | An explicit declaration once the spec is ratified (#1). No issue covers it yet |
| 7 Post-layout verification | No run with the extracted delays as exported. [Record `20261229-194947-977ae0f`](../verification/records/post-layout-functional/records/20261229-194947-977ae0f.md) is a bounded-delay experiment and is not cited: each cell arc was merged to its largest or smallest value, so its transitions differ from the conditional and edge-specific delays of the export | A run whose simulated transitions are verified against that export (#33) |
| 8 Characterization report | No report | A per-row report with Fmax, area and power per corner, after items 5 and 7. Power is recorded as a simulated estimate ([`20261229-190644-4d724b0`](../verification/records/power/records/20261229-190644-4d724b0.md), #36) and not cited. No issue covers the report yet |

The equivalence proof of #19 would strengthen item 1's netlists; it closes no
item by itself.

## Scope of the item-9 inventory

Item 9 attests the benches listed in `item9-inventory.json`, and no others.
**Adding a bench to `check:ci` obliges adding it to that inventory, with the
files it uses, and re-attesting item 9** (see [below](#regenerating-after-a-change)).
The drift check does not detect a bench that was never listed, so this is for
the author and reviewer of that change to check.

`layout/run_checks.py` is not listed. It is the LVS and supply check of one
routed layout, the evidence for items 4 and 11, not a testbench in `check:ci`.

## The drift check

`check_signoff.py` runs in the CI `signoff` job with no PDK and no simulator. It
fails when:

- a file bound by content changes, and names it;
- a cited run report (`drc.json`, `lvs.json`, `erc.json`,
  `place-and-route.json`) no longer has the sha256 its run record lists, and
  names it. `klt` pins what a report was run on, not the report's own bytes;
- a cited `place-and-route.json` comes from a run whose record does not list the
  `modexp.gds` item 2 attests. Its manifest pin is the input netlist, which two
  routes with different layouts can share;
- an envelope or the tier report no longer reproduces, including a status
  edited by hand;
- the manifest disagrees with the spec's status or rows, or with
  `reuse.lock.json`;
- `klt` itself fails.

The item-9 cold starts are `local_only`: the check does not re-run them, because
the CI `verification` jobs run the same scripts. `test_check_signoff.py` shows
the check failing on temporary copies.

## Regenerating after a change

A red check means the record no longer describes the tree. `klt`'s guidance
(`docs/cli/signoff.md`, "Attesting items") is that re-attesting is a sign-off by
the repo owner, not a way to turn CI green: make it a reviewed part of the change
and name the changed files in the pull request.

```bash
# for each item whose inventory or bound files changed (item 9 runs the benches)
# Item 2 also takes the layout. Add --generator "python3 flow/run_par.py" and
# --regenerated-hash only after rerunning it and finding the GDS byte-identical;
# the hash is then the envelope's provenance.input.content_hash.
.venv/bin/klt signoff --attest 2 \
    --input verification/records/place-and-route/artifacts/20261225-121815-f3160b0/modexp.gds \
    --inventory signoff/item2-inventory.json -o signoff/envelopes/item2.json
.venv/bin/klt signoff --attest 9 --inventory signoff/item9-inventory.json \
    -o signoff/envelopes/item9.json
git add signoff                                  # klt binds tracked files only
.venv/bin/klt signoff --manifest signoff/block-manifest.json --repin
.venv/bin/klt signoff --manifest signoff/block-manifest.json -o signoff/tier-report.json
```

Item 1 also records digests in its inventory. They change only when the
netlists are regenerated from the changed source, never by copying a new hash
over an old netlist.
