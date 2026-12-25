# signoff

The block manifest for `modexp` and the tier report `klt signoff` grades from
it, with the `klt` pinned in `layout/toolchain.json` (0.10.9).

**The report says `tier: none`, with 3 of 11 T1 items met. No tier is claimed.**
`spec/target-spec.md` is `Status: proposed`: every row of it is recorded in the
manifest as not ratified.

| File | What it is |
|---|---|
| `block-manifest.json` | What the block is, the spec rows and their status, and the evidence cited per item |
| `item{1,9,10}-inventory.json` | What each attestation checks |
| `envelopes/item{1,9,10}.json` | What `klt signoff --attest` wrote from the inventory |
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
| 9 Testbenches shipped | The bit-exact, interface, mutation, netlist-check and formal-equivalence benches and the files they use; each has a cold start | The netlist and timing bench needs the PDK, Yosys and OpenROAD. Its attested cold start only validates the netlist-check request; `python3 flow/run_prelayout.py` is the reproducing run. The equivalence proof needs Yosys and the PDK. Its attested cold start only tests the verdict logic; `python3 verification/formal/equiv_check.py` is the proof |
| 10 Repo hygiene | `LICENSE` by content, the README, spec and reproduction pages by presence, the `signoff` CI job, and the pin check with its failing cases | What the pages say. An edit to them is not drift |

## Unmet items

The tool's reason is `no_evidence` for all eight: the manifest cites nothing
for them.

The first routed layout and its DRC report (#16, record
[`20261225-121815-f3160b0`](../verification/records/place-and-route/records/20261225-121815-f3160b0.md))
merged while this baseline was being built. The manifest does not cite them yet,
so items 2 and 3 read `unmet` although that evidence is in the tree.

| Item | Why it is unmet | Work that would close it |
|---|---|---|
| 2 Layout | The routed GDS is committed but not cited | `klt signoff --attest 2` on that GDS, cited in the manifest. No issue covers it yet |
| 3 DRC clean | The `clean` DRC report is committed but not cited | Cite it, with the deck gaps its `coverage` block lists. No issue covers it yet |
| 4 LVS clean | No LVS run | `klt lvs` with power connectivity (#17) |
| 5 Corner verification vs a ratified spec | The spec is not ratified, and no routed timing exists. The synthesis record's pre-layout timing is not cited | Ratification (#1), five-view `klt sta` on the routed layout (#18), and a committed `klt functional-verification` report |
| 6 Monte Carlo | Nothing is declared either way. The checklist asks a block with no statistical spec row to say so | An explicit declaration once the spec is ratified (#1). No issue covers it yet |
| 7 Post-layout verification | No SDF-annotated run | The functional suite re-run on the routed netlist with SDF. No issue covers it yet |
| 8 Characterization report | No report | A per-row report with Fmax, area and power per corner, after items 5 and 7. No issue covers it yet |
| 11 Power delivery | No supply check | `klt erc` supply checks and the LVS of item 4 (#17) |

The equivalence proof of #19 would strengthen item 1's netlists; it closes no
item by itself.

## The drift check

`check_signoff.py` runs in the CI `signoff` job with no PDK and no simulator. It
fails when:

- a file bound by content changes, and names it;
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
.venv/bin/klt signoff --attest 9 --inventory signoff/item9-inventory.json \
    -o signoff/envelopes/item9.json
git add signoff                                  # klt binds tracked files only
.venv/bin/klt signoff --manifest signoff/block-manifest.json --repin
.venv/bin/klt signoff --manifest signoff/block-manifest.json -o signoff/tier-report.json
```

Item 1 also records digests in its inventory. They change only when the
netlists are regenerated from the changed source, never by copying a new hash
over an old netlist.
