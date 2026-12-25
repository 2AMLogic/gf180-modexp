# layout

Physical verification (DRC/LVS) and its tooling. Where the artifacts land is decided by the flow this repo adopts.

The routed layout comes from [`flow/run_par.py`](../flow/README.md#place-and-route-and-drc).
Each recorded run keeps its GDS, DEF and as-built netlist in
[`verification/records/place-and-route/`](../verification/records/place-and-route/).
