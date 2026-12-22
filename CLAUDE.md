# gf180-modexp — agent instructions

Open-source canary block: an RSA modular-exponentiation core on the gf180mcu PDK,
designed and verified by AI agents — a **digital** block.

- **PDK**: gf180mcu (open PDK).
  cocotb + Icarus for verification, Yosys for synthesis, OpenROAD for place-and-route.
  Layout, DRC, and LVS go through klayout-tools (`klt`).
- **Friction protocol (the canary's job)**: every time klayout-tools is
  awkward, missing a capability, or wrong for what you need, file an issue at
  `2AMLogic/klayout-tools` describing the tool gap generically — that tracker is
  scoped to the tool, so keep design-specific detail (spec values, this repo's
  content) out of it and describe the gap, not the design.
- **Verification is the product**: no claim without a testbench. Recorded
  results are append-only evidence; a result is not superseded by deletion, it
  is superseded by a later record that says why.
- Spec changes go through `spec/` with a decision record. Agents do not relax
  the ratified spec to make a result pass.
- **Ratification is a merged PR, and the status line merges with it.**
  Open the record's PR with `Status: proposed`. When ready, set
  `Status: RATIFIED` or mark only the ratified rows for a partial ratification.
  Push the status change in the ratifying PR before requesting any review.
  A change to a spec row or bound needs an EE review and a market review; a
  process record (no spec row or bound) needs only the EE review, and a record
  whose classification is unclear gets both. The reviewers must be distinct,
  and neither may have authored the PR or the design. They follow
  centrally pinned instructions and record their reviews against that head.
  Once the operator ratifies and `2am/ratification` turns green, merge that
  head. If you push again, repeat the reviews that apply on the new head
  before the operator ratifies it. Keep reviewer files out of this repo.

- **No sky130 number is a GF180 result.** The RTL comes from `sky130-modexp` by
  pinned commit; its cell counts, clock rates, areas and signoff verdicts do not.
  Never quote one as evidence or as a target here, and never compare cell counts
  across standard-cell libraries as if they measured the same thing.
- **The RTL has one source.** Take `rtl/modexp.v` from `sky130-modexp` by a pinned
  commit and content hash, and keep any GF180-specific logic in a separate
  wrapper. A fix to the core goes to `sky130-modexp` first and arrives here as a
  pin bump. A second version of the core needs a decision record.
- **Correctness gates everything.** A smaller or faster result on a design that
  fails the bit-exact check is not a result.

## Harness bootstrap

Two siblings supply the parts; copy their patterns rather than inventing new ones
(issue #2):

- [`sky130-modexp`](https://github.com/2AMLogic/sky130-modexp) supplies the
  verification half: the cocotb and Icarus bit-exact checks, the interface check,
  the seeded-mutant check and the evidence-record format under `verification/`.
- [`gf180-jpeg-codec`](https://github.com/2AMLogic/gf180-jpeg-codec) supplies the
  GF180 digital half: `gf180mcu_fd_sc_mcu9t5v0` at 3.3 V through synthesis,
  place-and-route and multi-corner timing.

<!-- BEGIN LOOM ORCHESTRATION -->
This repository uses [Loom](https://github.com/2AMLogic/loom) for AI-powered development orchestration — see the Loom repository for the full guide (roles, labels, worktrees, configuration). When installed, Loom also writes a locally-substituted copy of that guide to `.loom/CLAUDE.md`.

Work is coordinated through `loom:` labels on issues and pull requests, and the same roles run either under `loom-daemon` or by hand in an attended session — daemon mode is optional. Create the labels once with `.loom/scripts/sync-labels.sh` (an install ships `.github/labels.yml` but does not create the labels on the forge). A pull request ready for review carries `loom:review-requested`; Judge reviews it and applies `loom:pr` (approved) or `loom:changes-requested`; Doctor fixes a `loom:changes-requested` pull request and returns it to `loom:review-requested`. Only a `loom:pr` pull request gets merged, and always via this repo's merge script (`.loom/scripts/merge-pr.sh`) — never a raw forge merge command such as `gh pr merge`. Full state machine: `.loom/docs/label-state-machine.md`.
<!-- END LOOM ORCHESTRATION -->

<!-- BEGIN REPO-SKILLS -->
This repository has [Repo Skills](https://github.com/2AMLogic/repo) v0.29.59 installed —
general repository hygiene and environment commands invoked as `/repo:<command>`. Run
`/repo:help` for the command list, or see `.claude/skills/repo/SKILL.md` for the full
guide. Hygiene commands apply safe, reversible fixes by default and report each
change; run with `--ask` to review first, and `--prune` to allow irreversible
removals. Managed by `install.sh` — edit outside the markers only.
<!-- END REPO-SKILLS -->
