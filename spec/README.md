# spec

The target specification and its decision records. See the repo README for
scope.

| Document | Content | Recorded status |
|---|---|---|
| [target-spec.md](target-spec.md) | The target specification: operation, input domain, interface, library, supply and corners, timing, physical signoff, area. Every row names its tool, input, corner set and pass condition | RATIFIED |
| [decision-records/0001-port-scope-and-operating-point.md](decision-records/0001-port-scope-and-operating-point.md) | Port scope and operating point: supply, corner matrix, clock target, what the timing rows time, and the source block's decision records adopted, adapted or set aside | RATIFIED |

Recorded statuses are transcribed from each document's status line as
committed. Ratification changes the status line on the document itself
(`CLAUDE.md`); it is not edited here. A change to a ratified row needs a new
decision record, not an edit.

The ratification covers the Target column of all ten rows of the spec's §1.1
(no Stretch cell) and Decisions 1 to 5 of record 0001. Row 8 of the spec, the
clock, and Decision 3 of record 0001, the clock target, are ratified through
issue #46. Their routed signoff evidence is
[record `20261230-171122-daf2ce0`](../verification/records/signoff-sta/records/20261230-171122-daf2ce0.md),
the 40 ns run with the uncertainty and derates of §5.2. It also gives the
common reset release window for R4.
