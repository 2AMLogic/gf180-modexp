# layout

Physical verification (DRC/LVS) and its tooling. Where the artifacts land is decided by the flow this repo adopts.

The routed layout comes from [`flow/run_par.py`](../flow/README.md#place-and-route-and-drc).
Each recorded run keeps its GDS, DEF and as-built netlist in
[`verification/records/place-and-route/`](../verification/records/place-and-route/).

| File | What it is |
|---|---|
| `lvs-request.json` | `klt lvs` of the routed GDS against the as-built netlist, standard cells abstracted, the four supply pins declared. `$PDK_ROOT` and `$PDK` are filled in by the script |
| `erc-supply.json` | `klt erc` supply spec: `VDD` and `VSS`, their expected conductor boxes, and the two well ties. Written by `make_supply_spec.py`; do not edit |
| `run_checks.py` | Runs both, then the negative controls in `controls.py` ([how to run it](../flow/README.md#lvs-and-supply-check)) |

A new place-and-route record needs `PNR_ID` in `run_checks.py`, the two paths in
`lvs-request.json` and `erc-supply.json` moved to it. The control coordinates in
`run_checks.py` belong to the first record's floorplan too.
