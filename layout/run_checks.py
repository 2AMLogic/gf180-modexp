#!/usr/bin/env python3
"""Power-aware LVS and the supply check of the routed `modexp` layout.

    ./scripts/setup-env.sh        # once
    python3 layout/run_checks.py  # about two minutes

Runs `klt lvs` (`layout/lvs-request.json`) and `klt erc`
(`layout/erc-supply.json`) on the committed GDS of one place-and-route record,
then repeats them on scratch copies of that GDS with one fault each, which must
be reported. Reports land in `layout/build/evidence/`, which git ignores.

Exits non-zero if klt or the PDK is not the pinned one, if an input is not the
file the place-and-route record hashed, if either check on the committed layout
fails or skips anything it was asked to check, or if a control is not caught as
expected. The evidence written up to that point stays where it is.
"""

from __future__ import annotations

import json
import shutil
import string
import subprocess
import sys
import os
from pathlib import Path

LAYOUT = Path(__file__).resolve().parent
ROOT = LAYOUT.parent
sys.path[:0] = [str(ROOT / "flow"), str(ROOT / "verification")]

from run_prelayout import FlowError, load, pinned_klt, use_pinned_pdk  # noqa: E402
from _repo_utils import reexec_into_venv_if_needed, sha256_of  # noqa: E402
from make_supply_spec import supply_spec  # noqa: E402

PNR_ID = "20261225-121815-f3160b0"
PNR = ROOT / "verification" / "records" / "place-and-route" / "artifacts" / PNR_ID
BUILD = LAYOUT / "build"
EVIDENCE = BUILD / "evidence"
EXPECTED_NETS = {"VDD": "VDD", "VNW": "VDD", "VSS": "VSS", "VPW": "VSS"}
TIE_CHECKS = {'erc.missing_tie:["nwell_tie"]', 'erc.missing_tie:["substrate_tie"]'}


def klt_json(klt: str, args: list[str], report: Path) -> tuple[int, dict]:
    """Run klt from the repository root and keep its JSON report."""
    done = subprocess.run([klt, *args, "--format", "json"], cwd=ROOT, capture_output=True, text=True)
    try:
        document = json.loads(done.stdout)
    except json.JSONDecodeError:
        raise FlowError(f"klt {args[0]} exited {done.returncode} with no report:\n{done.stderr}") from None
    report.write_text(done.stdout, encoding="utf-8")
    return done.returncode, document


def check_inputs() -> None:
    """The GDS, netlist and DEF are the ones the place-and-route run wrote."""
    hashed = load(PNR / "summary.json")["outputs"]
    for name in ("modexp.gds", "modexp.v", "modexp.def"):
        if sha256_of(PNR / name, prefix=False) != hashed[name]:
            raise FlowError(f"{name} is not the file of record {PNR_ID}")
    if (LAYOUT / "erc-supply.json").read_text() != supply_spec((PNR / "modexp.def").read_text()):
        raise FlowError("layout/erc-supply.json is not what make_supply_spec.py writes from this DEF")


def run_lvs(klt: str, name: str, gds: Path | None = None) -> tuple[int, dict]:
    """`klt lvs` on the committed request, or on the same request with another GDS."""
    text = (LAYOUT / "lvs-request.json").read_text()
    request = json.loads(string.Template(text).substitute(PDK_ROOT=os.environ["PDK_ROOT"], PDK=os.environ["PDK"]))
    for side, key in (("layout", "file"), ("reference", "netlist")):
        request[side][key] = str((LAYOUT / request[side][key]).resolve())
    committed = (Path(request["layout"]["file"]), Path(request["reference"]["netlist"]))
    if committed != (PNR / "modexp.gds", PNR / "modexp.v"):
        raise FlowError("lvs-request.json does not name the record this script checks")
    if gds:
        request["layout"]["file"] = str(gds)
    work = BUILD / "lvs" / name
    work.mkdir(parents=True)
    path = work / "request.json"
    path.write_text(json.dumps(request, indent=2) + "\n")
    return klt_json(klt, ["lvs", str(path.relative_to(ROOT))], EVIDENCE / f"{name}.json")


def run_erc(klt: str, name: str, gds: Path, spec: Path = LAYOUT / "erc-supply.json") -> tuple[int, dict]:
    args = ["erc", str(gds.relative_to(ROOT)), str(spec.relative_to(ROOT)), "--top", "modexp",
            "--deck", "gf180mcu", "--findings-only", "--compact"]
    return klt_json(klt, args, EVIDENCE / f"{name}.json")


def lvs_read(code: int, report: dict) -> dict:
    power = report["power_connectivity"]
    return {
        "exit_code": code,
        "status": report["status"],
        "error_count": report["error_count"],
        "power_status": power["status"],
        "instance_count": power["instance_count"],
        "expected_nets": power["expected_nets"],
        "excluded_pins": power["excluded_pins"],
        "unchecked_expected_pins": power["unchecked_expected_pins"],
        "findings": [
            {
                "rule": f["rule"], "pin": f["pin"],
                "nets": [{"net": n["net"], "instance_count": n["instance_count"]} for n in f["nets"]],
            }
            for f in power["findings"]
        ],
        "layout_sha256": report["environment"]["layout_sha256"],
        "reference_sha256": report["environment"]["reference_sha256"],
    }


def erc_read(code: int, report: dict) -> dict:
    coverage = report["erc_coverage"]
    return {
        "exit_code": code,
        "erc_status": report["erc_status"],
        "findings": sorted({(f["rule"], f.get("net") or "") for f in report["erc_findings"]}),
        "finding_count": report["erc_finding_count"],
        "islands": {n["name"]: n["matched_islands"] for n in report["nets"]},
        "ties_checked": sorted(TIE_CHECKS & set(coverage["checked"])),
        "skipped": coverage["skipped"],
        "inapplicable": coverage["inapplicable"],
        "unknown": coverage["unknown"],
        "layout_sha256": report["provenance"]["input"]["content_hash"],
    }


def check_committed(lvs: dict, erc: dict) -> list[str]:
    problems = []
    if (lvs["status"], lvs["error_count"], lvs["power_status"]) != ("match", 0, "match"):
        problems.append(f"LVS does not match: {lvs}")
    if lvs["expected_nets"] != EXPECTED_NETS or lvs["excluded_pins"] or lvs["unchecked_expected_pins"]:
        problems.append(f"LVS did not check all four supply pins: {lvs}")
    if erc["erc_status"] != "clean" or erc["finding_count"] or erc["islands"] != {"VDD": 1, "VSS": 1}:
        problems.append(f"the supply check is not clean: {erc}")
    if set(erc["ties_checked"]) != TIE_CHECKS or erc["skipped"] or erc["inapplicable"] or erc["unknown"]:
        problems.append(f"the supply check did not check everything: {erc}")
    return problems


def controls_run(klt: str) -> dict:
    """Each entry is (what was broken, what klt said, whether that is as expected)."""
    import controls  # needs klayout, installed with klt, so only inside .venv

    gds = PNR / "modexp.gds"
    results = {}

    def scratch(name: str) -> Path:
        return BUILD / "controls" / name / "modexp.gds"

    def lvs_control(name: str, fault, pins: set[str]) -> None:
        out = scratch(name)
        drawn = fault(out)
        read = lvs_read(*run_lvs(klt, name, out))
        caught = read["power_status"] == "mismatch" and {f["pin"] for f in read["findings"]} == pins
        results[name] = {"fault": drawn, "read": read, "caught": caught}

    def erc_control(name: str, fault, rules: set[tuple[str, str]], out: Path | None = None,
                    spec: Path = LAYOUT / "erc-supply.json") -> None:
        drawn = None
        if out is None:
            out = scratch(name)
            drawn = fault(out)
        read = erc_read(*run_erc(klt, name, out, spec))
        caught = set(read["findings"]) == rules
        results[name] = {"fault": drawn, "expected": sorted(rules), "read": read, "caught": caught}

    # Without taps in three rows, their n-wells float. The p-type substrate is one
    # piece under the whole die, so VPW floats only when every row loses its taps.
    no_taps = lambda out: controls.remove_taps(gds, out, (19, 20, 21))  # noqa: E731
    lvs_control("lvs-control-no-taps-3-rows", no_taps, {"VNW"})
    lvs_control("lvs-control-no-taps", lambda out: controls.remove_taps(gds, out, ()), {"VNW", "VPW"})
    lvs_control("lvs-control-rail-floating", lambda out: controls.cut_rail_vias(gds, out, 100.8), {"VDD", "VNW"})

    # A piece of the VDD followpin rail at y=100.8, between two straps: it keeps
    # the VDD labels of the cells on it.
    erc_control(
        "erc-control-severed-rail",
        lambda out: controls.cut_metal(gds, out, (34, 0), [[180, 99.85, 181, 101.75], [190, 99.85, 191, 101.75]]),
        {("erc.unconnected_net", "VDD"), ("erc.missing_conductor", "VDD")},
    )
    # A piece of a VDD Metal4 strap between two rails. Metal4 has no label here.
    strap = lambda out: controls.cut_metal(gds, out, (46, 0), [[119, 102, 124, 103], [119, 106, 124, 107]])  # noqa: E731
    erc_control(
        "erc-control-severed-strap", strap,
        {("erc.missing_conductor", "VDD"), ("erc.unreachable_conductor", "VDD")},
    )
    # The same scratch GDS with the expected boxes taken out of the spec: what
    # "one island per supply" sees on its own, which is nothing.
    bare = json.loads((LAYOUT / "erc-supply.json").read_text())
    for net in bare["nets"]:
        del net["expected_conductor_boxes"]
    bare_path = BUILD / "controls" / "erc-supply-no-boxes.json"
    bare_path.write_text(json.dumps(bare, indent=1) + "\n")
    erc_control("erc-control-severed-strap-no-boxes", None, set(), scratch("erc-control-severed-strap"), bare_path)

    erc_control(
        "erc-control-supply-short",
        lambda out: controls.draw_metal(gds, out, (34, 0), [180, 100.8, 181, 105.84]),
        {("erc.supply_short", "VDD")},
    )
    erc_control("erc-control-no-taps", no_taps, {("erc.missing_tie", "VDD"), ("erc.missing_tie", "VSS")})
    # Taps still drawn, with Metal1 over them, but no contact.
    for well, implant, net, band in (
        ("nwell", (32, 0), "VDD", [0, 96, 283, 106]),
        ("substrate", (31, 0), "VSS", [0, 101, 283, 111]),
    ):
        erc_control(
            f"erc-control-{well}-tap-contacts",
            lambda out: controls.remove_tap_contacts(gds, out, implant, band),
            {("erc.missing_tie", net)},
        )
    # The n-well scratch GDS with `through` taken out of the ties: klt then joins
    # tap and Metal1 by overlap and does not see the missing contacts.
    loose = json.loads((LAYOUT / "erc-supply.json").read_text())
    for tie in loose["ties"]:
        del tie["through"]
    loose_path = BUILD / "controls" / "erc-supply-no-through.json"
    loose_path.write_text(json.dumps(loose, indent=1) + "\n")
    erc_control("erc-control-nwell-tap-contacts-no-through", None, set(),
                scratch("erc-control-nwell-tap-contacts"), loose_path)
    return results


def main() -> int:
    use_pinned_pdk()
    klt = pinned_klt()
    shutil.rmtree(BUILD, ignore_errors=True)
    EVIDENCE.mkdir(parents=True)
    check_inputs()

    lvs = lvs_read(*run_lvs(klt, "lvs"))
    erc = erc_read(*run_erc(klt, "erc", PNR / "modexp.gds"))
    problems = check_committed(lvs, erc)
    controls = controls_run(klt)
    problems += [f"control not caught as expected: {name}: {c['read']}" for name, c in controls.items() if not c["caught"]]

    inputs = [PNR / "modexp.gds", PNR / "modexp.v", PNR / "modexp.def"]
    inputs += [LAYOUT / n for n in ("lvs-request.json", "erc-supply.json", "make_supply_spec.py", "controls.py",
                                    "run_checks.py", "toolchain.json")]
    summary = {
        "place_and_route_record": PNR_ID,
        "pdk": f"{os.environ['PDK']}, open_pdks {os.environ['OPEN_PDKS_REV']}",
        "klt_git_commit": load(LAYOUT / "toolchain.json")["klt_last_verified_commit"],
        "inputs": {p.relative_to(ROOT).as_posix(): sha256_of(p, prefix=False) for p in inputs},
        "lvs": lvs,
        "erc": erc,
        "controls": controls,
        "problems": problems,
    }
    text = json.dumps(summary, indent=2) + "\n"
    (EVIDENCE / "summary.json").write_text(text, encoding="utf-8")
    print(text)
    print(f"Evidence: {EVIDENCE.relative_to(ROOT)}")
    if problems:
        raise FlowError("\n".join(problems))
    return 0


if __name__ == "__main__":
    reexec_into_venv_if_needed(Path(__file__), "RUN_CHECKS_NO_REEXEC")
    try:
        raise SystemExit(main())
    except FlowError as exc:
        raise SystemExit(f"FATAL: {exc}")
