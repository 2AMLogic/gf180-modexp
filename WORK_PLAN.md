# Work Plan

Backlog snapshot from current GitHub label state, maintained by the Guide role.

The body below is a snapshot of GitHub label state as of the last merged docs-maintenance PR — it may lag live labels until the next one merges. The `_Generated:` stamp at the top of the generated region dates the snapshot; `git log -1 -- WORK_PLAN.md` finds the merge that wrote it.

<!-- Maintained automatically by the Guide triage agent. Manual edits are fine but may be overwritten. -->

<!-- guide:plan-body:start -->
_Generated: 2026-12-25T06:30:39Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

- **#14**: docs: bring the target spec up to date and partially ratify it *(held: champion ratification hold)*

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

_None._

## Important

`loom:important`; taken before unlabelled work.

- **#1**: Ratify the target specification: bring it up to date and take one head through review
- **#16**: Place and route modexp at WIDTH=16 and commit a DRC-clean GDS, as-built netlist and SPEF

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

- **#16**: Place and route modexp at WIDTH=16 and commit a DRC-clean GDS, as-built netlist and SPEF
- **#19**: Prove the mapped GF180 modexp netlist equivalent to the pinned RTL across the one-hot state recoding

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#1**: Ratify the target specification: bring it up to date and take one head through review

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides).

- **#14**: docs: bring the target spec up to date and partially ratify it — closes #1 *(held: champion ratification hold)*

## Proposed

Issues carrying `loom:curated`.

- **#1**: Ratify the target specification: bring it up to date and take one head through review *(curated)*
- **#16**: Place and route modexp at WIDTH=16 and commit a DRC-clean GDS, as-built netlist and SPEF *(curated)*
- **#17**: Check the routed modexp layout with power-aware LVS and a klt erc supply specification *(curated)* *(held)*
- **#18**: Time the routed modexp layout at five views and record the six port-timing numbers *(curated)* *(held)*
- **#19**: Prove the mapped GF180 modexp netlist equivalent to the pinned RTL across the one-hot state recoding *(curated)*
- **#20**: Add a block manifest and a graded klt signoff baseline for modexp, with an offline drift check *(curated)*

## Proposed (Architect / Hermit)

_None._

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 1 |
| Very important | 0 |
| Important | 2 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 2 |
| In Progress (`loom:building`) | 1 |
| Held, no other bucket | 1 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 1 |
| Curated | 6 |
| Architect / Hermit proposals | 0 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
