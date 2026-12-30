"""Compare two routed cell instances against their original, state-selected SDF."""

import argparse
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

GATE = Path(__file__).resolve().parent
ROOT = GATE.parents[1]
sys.path[:0] = [str(ROOT / "flow"), str(GATE.parent)]
from _repo_utils import run_klt_functional_verification, sha256_of
from run_prelayout import use_pinned_pdk

LIB = "gf180mcu_fd_sc_mcu9t5v0"
EXPORTS = (
    ROOT
    / "verification/records/post-layout-functional/artifacts/20261229-194947-977ae0f"
)
WITNESSES = (
    ("ss_125C_3v00", "_0880_", "xnor3_1", ("A1", "A2", "A3")),
    ("ff_n40C_3v60", "_1148_", "oai22_1", ("A1", "A2", "B1", "B2")),
)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def one_cell(path, instance, cell):
    with gzip.open(path, "rt") as handle:
        header, *blocks = handle.read().split("\n (CELL\n")
    (body,) = [
        b for b in blocks if f"  (INSTANCE {instance})\n" in b.split("  (DELAY", 1)[0]
    ]
    if (
        not body.startswith(f'  (CELLTYPE "{cell}")\n')
        or "(TIMESCALE 1ns)" not in header
    ):
        raise ValueError(f"unexpected cell or timescale for {instance} in {path}")
    # Keep the routed instance name, time unit, and original CELL bytes.
    return (
        header.replace('(DESIGN "modexp")', '(DESIGN "probe")')
        + "\n (CELL\n"
        + body
        + "\n)\n"
    )


def specialize(model, sdf, cell):
    """Put typ literals on the matching existing conditioned specify paths.

    This experiment uses one instance per compilation. It handles only
    these two models with a single isolated binary input transition.
    """
    start = model.index(f"module {cell}(")
    end = model.index("endmodule", start)
    module = model[start:end]
    changes = []
    pattern = (
        r"\(COND ([^()\n]+)\n\s*\(IOPATH (\w+) (\w+) \(([-\d.:]+)\) \(([-\d.:]+)\)\)\)"
    )
    for cond, src, dst, rise, fall in re.findall(pattern, sdf):
        path = rf"(\bif\({re.escape(cond)}\)\s*//[^\n]*\n\s*\({src} => {dst}\) = )\(1\.0,1\.0\)"
        values = [v.split(":")[1] for v in (rise, fall)]
        module, count = re.subn(path, rf"\g<1>({','.join(values)})", module)
        if count != 1:
            raise ValueError(f"{cell} {cond} {src} => {dst} matched {count} paths")
        changes.append({"condition": cond, "path": [src, dst], "typ_ns": values})
    if len(changes) != 12 or sdf.count("(COND ") != len(changes):
        raise ValueError("unexpected conditional entries in witness block")
    return model[:start] + module + model[end:], changes


def run(out, klt, mode, witness):
    view, instance, gate, inputs = witness
    cell = f"{LIB}__{gate}"
    export = EXPORTS / f"modexp.{view}.klt.sdf.gz"
    pdk = (
        Path(os.environ["PDK_ROOT"]) / os.environ["PDK"] / "libs.ref" / LIB / "verilog"
    )
    model = pdk / f"{LIB}.v"
    work = out / instance
    work.mkdir()
    # The bench has an independent table for these exact archived exports.
    expected_hashes = (EXPORTS / "sha256sums.txt").read_text().splitlines()
    if f"{sha256_of(export, prefix=False)}  {export.name}" not in expected_hashes:
        raise ValueError(f"{export.name} differs from the routed record")
    library_hashes = json.loads((EXPORTS / "summary.json").read_text())["cell_models"][
        "pdk"
    ]
    for name, digest in library_hashes.items():
        if sha256_of(pdk / name, prefix=False) != digest:
            raise ValueError(f"{pdk / name} differs from the routed record")
    sdf = one_cell(export, instance, cell)
    (work / "cell.sdf").write_text(sdf)
    ports = ", ".join(f".{p}({p})" for p in (*inputs, "ZN"))
    declarations = ", ".join(f"input {pin}" for pin in inputs)
    (work / "probe.v").write_text(
        "`timescale 1ns/1ps\n"
        f"module probe({declarations}, output ZN);\n"
        f"  {cell} {instance}({ports});\nendmodule\n"
    )
    shutil.copyfile(pdk / "primitives.v", work / "primitives.v")
    shutil.copyfile(
        GATE / "cell_delay_witness_tb.py", work / "cell_delay_witness_tb.py"
    )
    options = {"timescale": ["1ns", "1ps"], "random_seed": 7}
    changes = []
    if mode == "specify":
        rewritten, changes = specialize(model.read_text(), sdf, cell)
        (work / model.name).write_text(rewritten)
        options["build_args"] = ["-gspecify"]
    else:
        shutil.copyfile(model, work / model.name)
        options["sdf"] = {"file": "cell.sdf", "corner": "typ"}
        if mode == "bound":
            options["sdf"]["bound_iopaths"] = True
    request = {
        "schema": "klt.functional_verification.request/1",
        "engine": "icarus",
        "sources": ["probe.v", "primitives.v", model.name],
        "hdl_toplevel": "probe",
        "testbench": {"module": "cell_delay_witness_tb", "search_path": ["."]},
        "options": options,
    }
    write_json(work / "request.json", request)
    report, stderr = run_klt_functional_verification(
        klt,
        work / "request.json",
        work / "sim",
        env={**os.environ, "CELL_DELAY_MEASUREMENTS": str(work / "measurements.json")},
    )
    write_json(work / "report.json", report)
    if not (work / "measurements.json").is_file():
        raise RuntimeError(
            f"{instance}: no measurements; see {work}/report.json\n{stderr}"
        )
    rows = json.loads((work / "measurements.json").read_text())
    for r in rows:
        print(
            instance,
            r["side"],
            "rise" if r["zn"] else "fall",
            f"{r['measured_ps']} ps (export {r['expected_ps']} ps)",
        )
    measured_all = len(rows) == (8 if gate == "xnor3_1" else 2)
    exact = measured_all and all(r["measured_ps"] == r["expected_ps"] for r in rows)
    return {
        "instance": instance,
        "cell": cell,
        "export": export.name,
        "export_sha256": sha256_of(export),
        "pdk_model_sha256": sha256_of(model),
        "sha256": {
            p: sha256_of(work / p)
            for p in request["sources"]
            + ["cell.sdf", "request.json", "cell_delay_witness_tb.py"]
        },
        "request": request,
        "conditioned_paths_compiled": changes,
        "measurements": rows,
        "report": report,
        "passed": report["status"] == "pass" and report["passed_count"] == 1 and exact,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--klt", type=Path, default=ROOT / ".venv/bin/klt")
    parser.add_argument(
        "--mode", choices=["native", "bound", "specify"], default="native"
    )
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    use_pinned_pdk()
    klt = str(args.klt.absolute())
    out = args.out.resolve()
    out.mkdir(parents=True)
    version = json.loads(subprocess.check_output([klt, "version", "--format", "json"]))
    results = [run(out, klt, args.mode, w) for w in WITNESSES]
    passed = all(r["passed"] for r in results)
    write_json(
        out / "evidence.json",
        {
            "mode": args.mode,
            "klt_commit": version["git_commit"],
            "open_pdks": os.environ["OPEN_PDKS_REV"],
            "iverilog": subprocess.check_output(
                ["iverilog", "-V"], stderr=subprocess.DEVNULL, text=True
            ).splitlines()[0],
            "results": results,
            "passed": passed,
        },
    )
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
