#!/usr/bin/env python3
"""Place and route `modexp` at WIDTH=16 and run DRC on the routed GDS.

    ./scripts/setup-env.sh     # once
    python3 flow/run_par.py    # about five minutes

Synthesizes with `flow/synthesize-modexp.json`, routes that netlist with
`flow/request-par.json`, and runs `klt drc --deck gf180mcu` on the GDS. It also
checks the netlist before and after place-and-route bit for bit against `pow`,
and shows that the same DRC command reports a violation drawn into a copy of
the GDS. The files to keep land in `flow/build/par/evidence/`.

Exits non-zero if klt or the PDK is not the pinned one, if a step gives no
result, if the run stops short of `route` or lacks a power grid, if a netlist
gives a wrong result, if DRC is not clean, or if the DRC control is not caught.
The evidence written up to that point stays where it is.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from run_prelayout import (  # also puts verification/ on sys.path
    FLOW,
    ROOT,
    FlowError,
    load,
    netlist_path,
    pinned_klt,
    use_pinned_pdk,
)
from _repo_utils import KltInvocationError, reexec_into_venv_if_needed, sha256_of
from netlist_check import check_netlist

BUILD = FLOW / "build" / "par"
EVIDENCE = BUILD / "evidence"
REQUEST = FLOW / "request-par.json"

# The control: two Metal1 squares 0.1 um apart, well clear of the routed die.
CONTROL_LAYER = (34, 0)
CONTROL_BOXES_UM = ((-20.0, 0.0, -19.0, 1.0), (-18.9, 0.0, -17.9, 1.0))


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def klt_json(klt: str, args: list[str], report: Path) -> tuple[int, dict]:
    """Run klt from the repository root and keep its JSON report.

    A non-zero exit with a report is a verdict for the caller to read.
    """
    done = subprocess.run([klt, *args, "--format", "json"], cwd=ROOT, capture_output=True, text=True)
    try:
        document = json.loads(done.stdout)
    except json.JSONDecodeError:
        raise FlowError(f"klt {args[0]} exited {done.returncode} with no report:\n{done.stderr}") from None
    report.write_text(done.stdout, encoding="utf-8")
    return done.returncode, document


def bit_exact(klt: str, synth_report: Path, netlist: Path, name: str) -> dict:
    out_dir = BUILD / f"check-{name}"
    result = check_netlist(klt, synth_report, netlist, out_dir)
    shutil.copy(out_dir / "transcript.jsonl", EVIDENCE / f"netlist-check-{name}.jsonl")
    shutil.copy(out_dir / "report.json", EVIDENCE / f"netlist-check-{name}.json")
    if result.pop("problems"):
        raise FlowError(f"the {name} netlist is not bit-exact: see {out_dir}")
    return result


def synthesize(klt: str) -> tuple[Path, Path]:
    netlist = netlist_path("40ns")
    if (FLOW / load(REQUEST)["netlist"]).resolve() != netlist.resolve():
        raise FlowError(f"{REQUEST.name} does not read the netlist synthesis writes")
    shutil.rmtree(netlist.parent, ignore_errors=True)
    report = EVIDENCE / "synthesize-modexp.json"
    code, _ = klt_json(klt, ["synthesize", rel(FLOW / "synthesize-modexp.json")], report)
    if code != 0:
        raise FlowError(f"klt synthesize exited {code}")
    return report, netlist


def place_and_route(klt: str, netlist: Path) -> tuple[dict, dict[str, Path]]:
    """Run the request and copy the run's own output files to the evidence."""
    code, response = klt_json(klt, ["place-and-route", rel(REQUEST)], EVIDENCE / "place-and-route.json")
    if code != 0 or response.get("status") != "ok" or response.get("stage_reached") != "route":
        raise FlowError(f"place-and-route did not finish: exit {code}, see place-and-route.json")
    power = response["power"]
    if power.get("pdn") is not True or not power.get("tapcell_master"):
        raise FlowError(f"no power grid or tapcell: {power}")
    if response["provenance"]["input"]["content_hash"] != sha256_of(netlist):
        raise FlowError("place-and-route did not read the synthesized netlist")

    outputs = {
        "gds": response["gds_path"],
        "def": response["def_path"],
        "verilog": response["verilog_path"],
        "spef": (response.get("spef_sta") or {}).get("spef_path"),
    }
    if not all(outputs.values()):
        raise FlowError(f"missing outputs: {outputs}")
    # The floorplan script holds the strap widths and pitches the response omits.
    outputs["floorplan_tcl"] = Path(outputs["def"]).with_name("pnr_modexp_floorplan.tcl")
    kept = {}
    for kind, source in outputs.items():
        source = ROOT / source
        kept[kind] = EVIDENCE / source.name
        shutil.copy(source, kept[kind])
    return response, kept


def check_as_built(klt: str, synth_report: Path, verilog: Path) -> dict:
    """The bit-exact check on the netlist place-and-route wrote.

    `check_netlist` takes a synthesis report and refuses a netlist with another
    hash, so it gets a copy of that report carrying the as-built hash.
    """
    report = load(synth_report)
    report["netlist_sha256"] = sha256_of(verilog, prefix=False)
    staged = BUILD / "as-built-synthesize.json"
    staged.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return bit_exact(klt, staged, verilog, "as-built")


def run_drc(klt: str, gds: Path, report: Path) -> tuple[int, dict]:
    args = ["drc", rel(gds), "--deck", "gf180mcu", "--top", "modexp", "--pdk", os.environ["PDK"]]
    return klt_json(klt, args, report)


def drc_control(klt: str, gds: Path) -> dict:
    """The same DRC command on a copy with one spacing violation drawn in."""
    import klayout.db as kdb  # installed with klt, so only inside .venv

    layout = kdb.Layout()
    layout.read(str(gds))
    shapes = layout.cell("modexp").shapes(layout.layer(*CONTROL_LAYER))
    for box in CONTROL_BOXES_UM:
        shapes.insert(kdb.DBox(*box))
    scratch = BUILD / "drc-control" / gds.name
    scratch.parent.mkdir()
    layout.write(str(scratch))
    code, report = run_drc(klt, scratch, EVIDENCE / "drc-control.json")
    result = {
        "drawn": {"layer": "/".join(map(str, CONTROL_LAYER)), "boxes_um": CONTROL_BOXES_UM},
        "exit_code": code,
        "status": report["status"],
        "violation_count": report["violation_count"],
        "rule_counts": report["rule_counts"],
    }
    if result["rule_counts"] != {"metal1.space.1": 1}:
        raise FlowError(f"the DRC control was not caught as drawn: {result}")
    return result


def main() -> int:
    use_pinned_pdk()
    klt = pinned_klt()
    shutil.rmtree(BUILD, ignore_errors=True)
    EVIDENCE.mkdir(parents=True)

    synth_report, netlist = synthesize(klt)
    shutil.copy(netlist, EVIDENCE / "modexp_synth.v")
    checks = {"synthesized": bit_exact(klt, synth_report, netlist, "synthesized")}
    response, kept = place_and_route(klt, netlist)
    checks["as_built"] = check_as_built(klt, synth_report, kept["verilog"])
    drc_code, drc = run_drc(klt, kept["gds"], EVIDENCE / "drc.json")
    control = drc_control(klt, kept["gds"])

    inputs = [ROOT / "rtl" / "modexp.v", FLOW / "synthesize-modexp.json", REQUEST]
    spef = response["spef_sta"]
    summary = {
        "klt_git_commit": response["provenance"]["klt_git_commit"],
        "openroad": response["engine_version"],
        "pdk": f"{os.environ['PDK']}, open_pdks {os.environ['OPEN_PDKS_REV']}",
        "inputs": {rel(path): sha256_of(path, prefix=False) for path in inputs},
        "outputs": {
            path.name: sha256_of(path, prefix=False)
            for path in sorted([EVIDENCE / "modexp_synth.v", EVIDENCE / "place-and-route.json", *kept.values()])
        },
        "area": {key: response[key] for key in ("core_area_um2", "die_area_um2", "utilization_pct")},
        "power": {key: response["power"][key] for key in ("pdn", "tapcell_master")},
        "route_drc_violation_count": response["route_drc_violation_count"],
        "antenna_violation_count": response["antenna_violation_count"],
        "spef_annotation": {key: spef[key] for key in ("annotation_complete", "annotation_warning")},
        "bit_exact": checks,
        "drc": {
            "exit_code": drc_code,
            "status": drc["status"],
            "violation_count": drc["violation_count"],
            "deck_content_hash": drc["provenance"]["deck"]["content_hash"],
        },
        "drc_control": control,
    }
    text = json.dumps(summary, indent=2) + "\n"
    (EVIDENCE / "summary.json").write_text(text, encoding="utf-8")
    print(text)
    print(f"Evidence: {rel(EVIDENCE)}")
    if drc["status"] != "clean" or drc["violation_count"] != 0:
        raise FlowError(f"DRC is not clean: {drc['violation_count']} violations")
    return 0


if __name__ == "__main__":
    reexec_into_venv_if_needed(Path(__file__), "RUN_PAR_NO_REEXEC")
    try:
        raise SystemExit(main())
    except (FlowError, KltInvocationError) as exc:
        raise SystemExit(f"FATAL: {exc}")
