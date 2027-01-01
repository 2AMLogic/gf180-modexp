# Work Log

Chronological record of completed work in this repository, maintained by the Guide role.

Entries are grouped by date, newest first. Each entry references the merged PR or closed issue.

<!-- Maintained automatically by the Guide triage agent. Manual edits are fine but may be overwritten. -->

## Archives

## Entries

### 2026-12-31

- **PR #14**: docs: bring the target spec up to date and partially ratify it
- **Issue #1** (closed): Ratify the target specification: bring it up to date and take one head through review

### 2026-12-30

- **PR #40**: Run the functional suite on the routed netlist with extracted delays

### 2026-12-29

- **PR #38**: Measure the core's power at five views from simulated activity
- **PR #39**: Measure the 50 MHz stretch across five routed attempts
- **PR #37**: signoff: cite the committed layout, DRC, LVS and supply evidence
- **Issue #36** (closed): Measure the core's power at five views from simulated activity
- **Issue #35** (closed): Try to route the core at 20 ns and time it at five views for the 50 MHz stretch
- **Issue #34** (closed): Cite the committed layout, DRC, LVS and supply evidence in the signoff manifest

### 2026-12-26

- **PR #30**: ci: skip simulator setup for the Python-only verification rows
- **Issue #29** (closed): Skip simulator setup for Python-only CI checks

### 2026-12-25

- **PR #24**: feat: add block manifest and graded klt signoff baseline with offline drift check
- **PR #27**: Check the routed modexp layout with power-aware LVS and a klt erc supply spec
- **PR #25**: Time the routed modexp layout at five views and record the port-timing numbers
- **Issue #20** (closed): Add a block manifest and a graded klt signoff baseline for modexp, with an offline drift check
- **Issue #17** (closed): Check the routed modexp layout with power-aware LVS and a klt erc supply specification
- **Issue #18** (closed): Time the routed modexp layout at five views and record the six port-timing numbers
- **PR #22**: Prove the mapped GF180 modexp netlist equivalent to the pinned RTL
- **PR #23**: Place and route modexp at WIDTH=16; commit DRC-clean GDS, as-built netlist and SPEF
- **Issue #19** (closed): Prove the mapped GF180 modexp netlist equivalent to the pinned RTL across the one-hot state recoding
- **Issue #16** (closed): Place and route modexp at WIDTH=16 and commit a DRC-clean GDS, as-built netlist and SPEF

### 2026-12-24

- **PR #7**: docs: add proposed target spec and port-scope decision record

### 2026-12-23

- **PR #12**: fix: pin the PDK install in the netlist check request
- **PR #11**: fix: take the GF180 power grid from klt's gf180mcu_9t_6M preset
- **PR #8**: feat: synthesize modexp on GF180 and record pre-layout timing
- **PR #6**: feat: pin the modexp RTL and run its functional checks in CI
- **Issue #9** (closed): run_prelayout.py stops at the netlist check when a second gf180mcuD install is present
- **Issue #4** (closed): Use klt's gf180mcu_9t_6M power preset in flow/request-par.json instead of a hand-copied grid with DRC-dirty split_cuts
- **Issue #3** (closed): Synthesize modexp on gf180mcu_fd_sc_mcu9t5v0 and measure pre-layout timing at the five 3.3 V corners
- **Issue #2** (closed): Pin the sky130-modexp RTL and bring up the bit-exact, interface and mutant checks in CI
