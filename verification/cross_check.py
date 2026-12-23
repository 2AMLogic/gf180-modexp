#!/usr/bin/env python3
"""Run a deterministic multi-width cross-check of rtl/modexp.v.

At every requested WIDTH, klt must report a pass and the transcript must
show a bit-exact match with Python's pow(base, exp, mod) for every requested
case, each row reporting that WIDTH as the width the simulator elaborated.
See verification/README.md for the procedure.

With --exhaustive the cases are not drawn at random: every vector of the
input domain (base < mod, mod > 1, every exp) is run, at WIDTH 4 and 5 only.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _repo_utils import (
    DEFAULT_CASES,
    PINNED_BASE_SEED,
    REPO_ROOT,
    KltInvocationError,
    klt_error_message,
    reexec_into_venv_if_needed,
    resolve_klt,
    run_git,
    run_klt_cross_check,
    tail,
    transcript_width_error,
    width_seed,
)

SCRIPT_DIR = Path(__file__).resolve().parent
RTL_SOURCE = REPO_ROOT / "rtl" / "modexp.v"
TESTBENCH_SOURCE = SCRIPT_DIR / "cross_check_tb.py"
# The enumerating testbench `--exhaustive` requests instead.
EXHAUSTIVE_TESTBENCH_SOURCE = SCRIPT_DIR / "cross_check_exhaustive_tb.py"

DEFAULT_WIDTHS = (4, 6, 8, 16)
# The only WIDTHs `--exhaustive` accepts, and what it runs without
# `--widths`. WIDTH=6 is already 128,960 vectors. The testbench carries the
# same pair as `SUPPORTED_WIDTHS` and refuses any other WIDTH itself.
EXHAUSTIVE_WIDTHS = (4, 5)


class CrossCheckError(RuntimeError):
    """A `klt functional-verification` run could not be carried out at all.

    Distinct from a run that completed and *failed*: that comes back in the
    klt response envelope as `status: "fail"` and is reported per-`WIDTH`
    like any other mismatch. This is "the request never produced a verdict"
    -- klt missing, the request rejected, or stdout that is not the
    documented JSON envelope. Raised by `run_width()` as the `WIDTH`-named
    wrapper around the shared runner's `KltInvocationError`.
    """


def _failing_test_entries(envelope: dict) -> list[dict]:
    """The response envelope's failed testcase entries, trimmed to what a
    red gate must surface: the testcase name, cocotb's `error_type` and the
    assertion `error_message`. Passing and skipped entries are dropped --
    they are not the reason the run went red.
    """
    return [
        {
            "name": test.get("name"),
            "error_type": test.get("error_type"),
            "error_message": test.get("error_message"),
        }
        for test in (envelope.get("tests") or [])
        if test.get("status") == "failed"
    ]


def _failing_tests_block(
    entries: list[dict], limit: int = 600, per_entry: int = 300
) -> str:
    """The failed testcases as printable lines, bounded to `limit`.

    Rendered here rather than printed inline in `run_width()` so the caller
    owns the output shape and a test can assert on the rendering without
    running any simulation. Each entry's message is tail-truncated to
    `per_entry` *first* so a single huge assertion cannot push earlier
    entries' names out of the block; the whole block is then tail-truncated
    to `limit` like every other diagnostic this script prints.
    """
    lines = []
    for test in entries:
        line = test.get("name") or "<unnamed testcase>"
        if test.get("error_type"):
            line += f": {test['error_type']}"
        if test.get("error_message"):
            line += f": {tail(test['error_message'], per_entry)}"
        lines.append(line)
    return tail("\n".join(lines), limit)


def _git_revision() -> str:
    try:
        return run_git("rev-parse", "HEAD")
    except subprocess.CalledProcessError:
        return "unknown"


def _tool_versions(klt: str) -> dict:
    versions = {}
    try:
        out = subprocess.run(
            ["iverilog", "-V"], capture_output=True, text=True, check=True
        ).stdout
        versions["iverilog"] = out.splitlines()[0].strip() if out else "unknown"
    except (FileNotFoundError, subprocess.CalledProcessError):
        versions["iverilog"] = "not found"

    try:
        import cocotb

        versions["cocotb"] = cocotb.__version__
    except Exception:
        versions["cocotb"] = "unknown"

    try:
        out = subprocess.run(
            [klt, "--version"], capture_output=True, text=True, check=True
        ).stdout.strip()
        # `klt --version` prints "klt <version>"; keep just the version.
        versions["klt"] = out.removeprefix("klt ").strip() if out else "unknown"
    except (FileNotFoundError, subprocess.CalledProcessError):
        versions["klt"] = "not found"

    return versions


def exhaustive_case_count(width: int) -> int:
    """Size of the input domain at `width`, in closed form.

    The domain is `mod` in 2..2^width-1, `base` in 0..mod-1 and `exp` in
    0..2^width-1. With n = 2^width, the `(mod, base)` pairs number
    2 + 3 + ... + (n-1) = n(n-1)/2 - 1, each with n exponents:
    n * (n(n-1)/2 - 1). That is 1,904 at WIDTH=4 and 15,840 at WIDTH=5.

    Deliberately not shared with the testbench, which reaches the same
    number by enumerating: `run_klt_cross_check()` fails a run whose
    transcript does not hold exactly this many lines, so the two
    derivations check each other.
    """
    n = 1 << width
    return n * (n * (n - 1) // 2 - 1)


def build_request(
    width: int,
    seed: int,
    testbench_module: str | None = None,
    *,
    rtl_source: Path | None = None,
) -> dict:
    """The `klt functional-verification` request for one `WIDTH`.

    `rtl_source` names another copy of the design to elaborate instead of
    `rtl/modexp.v`: `verification/mutation_check.py` passes a seeded-mutant
    copy in a temp dir. It is a keyword argument only -- `main()` has no
    flag for it, so the gate is always of `rtl/modexp.v`.

    `parameters` is what retired this script's old direct-`Runner` bypass:
    klt forwards the mapping verbatim to `Runner.build(parameters=...)` and
    `Runner.test(parameters=...)`, and cocotb's Icarus backend turns it into
    `-Pmodexp.WIDTH=<n>` at elaboration. Every path is absolute so the
    request does not depend on where klt resolves request-relative paths
    from.

    `options.random_seed` pins cocotb's *own* `random` module seeding and is
    deliberately set to the same per-`WIDTH` value as `CROSS_CHECK_SEED`,
    which is a separate knob: the transcript's vectors come from the
    testbench's own `random.Random(CROSS_CHECK_SEED)` instance, never from
    cocotb's global state. Pinning both leaves nothing in the run drawing
    from OS entropy.

    `testbench_module` names the cocotb module under `verification/` to
    run; the default is the randomized `TESTBENCH_SOURCE`. `--exhaustive`
    names `EXHAUSTIVE_TESTBENCH_SOURCE` instead. That module's vectors
    depend on no seed; `random_seed` is pinned for it all the same, so
    cocotb's own `random` still draws nothing from OS entropy.
    """
    return {
        "schema": "klt.functional_verification.request/1",
        "engine": "icarus",
        "sources": [str(RTL_SOURCE if rtl_source is None else rtl_source)],
        "hdl_toplevel": "modexp",
        "parameters": {"WIDTH": width},
        "testbench": {
            "module": testbench_module or TESTBENCH_SOURCE.stem,
            "testcase": None,
            "search_path": str(SCRIPT_DIR),
        },
        "options": {
            "coverage": False,
            "timescale": ["1ns", "1ps"],
            "random_seed": seed,
        },
    }


def run_width(
    width: int,
    cases: int,
    seed: int,
    build_root: Path,
    klt: str,
    testbench_module: str | None = None,
    *,
    rtl_source: Path | None = None,
) -> dict:
    """Elaborate `rtl/modexp.v` at `WIDTH=width` through `klt
    functional-verification` and run the cross-check testbench against it.

    `cases` is how many transcript lines the run must produce: the number
    of vectors to draw for the randomized testbench, the whole domain's
    size for the exhaustive one (`testbench_module`, see `build_request`).

    Returns a summary dict. Raises `CrossCheckError` when the run produced
    no verdict at all; a run that produced a *failing* verdict comes back in
    the summary with `klt_pass` false. `rtl_source` is `build_request()`'s:
    the copy of the design to elaborate in place of `rtl/modexp.v`.
    """
    run_dir = build_root / f"klt-width{width}"
    transcript_path = build_root / f"width-{width}.jsonl"
    try:
        envelope, stderr, observed, incomplete = run_klt_cross_check(
            klt,
            build_request(width, seed, testbench_module, rtl_source=rtl_source),
            run_dir=run_dir,
            transcript_path=transcript_path,
            seed=seed,
            cases=cases,
        )
    except KltInvocationError as exc:
        raise CrossCheckError(
            f"`klt functional-verification` (WIDTH={width}) exited "
            f"{exc.returncode} without a response envelope on stdout: "
            f"{exc.detail}"
        ) from None
    mismatches = observed["mismatches"] if observed else 0

    # Diagnosability (issue #361): a verdict that is not a pass must not
    # come back as bare counts. The failing testcases (names + cocotb's
    # assertion text), klt's stderr tail and the run dir travel out of this
    # function so `main()` can print the bounded detail and keep the run's
    # evidence instead of deleting it with the build root. On a pass these
    # are empty -- the gate's output for a green run is unchanged.
    not_pass = envelope.get("status") != "pass"
    return {
        "width": width,
        "cases": cases,
        "seed": seed,
        "mismatches": mismatches,
        "observed": observed["total"] if observed else 0,
        "transcript_error": incomplete,
        # Measured, not requested (issue #676): the testbench writes the
        # width the simulator elaborated into every row, so this is what
        # says the `parameters` override reached the DUT -- not `width`
        # above, which is only what the request asked for.
        "width_error": transcript_width_error(observed, width),
        "klt_pass": envelope.get("status") == "pass"
        and envelope.get("test_count", 0) > 0,
        "klt_status": envelope.get("status"),
        "transcript_path": transcript_path,
        "klt_run_dir": run_dir,
        "klt_failing_tests": _failing_test_entries(envelope) if not_pass else [],
        "klt_stderr_tail": klt_error_message(stderr) if not_pass else "",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--widths",
        type=int,
        nargs="+",
        default=None,
        help=(
            f"WIDTH values to check (default: {list(DEFAULT_WIDTHS)}; with "
            f"--exhaustive: {list(EXHAUSTIVE_WIDTHS)}, the only ones it accepts)"
        ),
    )
    # --cases and --seed default to None, resolved below, so that
    # --exhaustive can tell "not given" from "given at the default value".
    parser.add_argument(
        "--cases",
        type=int,
        default=None,
        help=f"random cases per WIDTH (default: {DEFAULT_CASES})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help=(
            "base seed (default: pinned constant "
            f"{PINNED_BASE_SEED}; any other value is for exploratory runs only)"
        ),
    )
    parser.add_argument(
        "--exhaustive",
        action="store_true",
        help=(
            "run every in-domain vector (base < mod, mod > 1, every exp) "
            "instead of a random sample: "
            + ", ".join(
                f"{exhaustive_case_count(w)} at WIDTH={w}" for w in EXHAUSTIVE_WIDTHS
            )
            + ". Cannot be combined with --cases or --seed"
        ),
    )
    parser.add_argument(
        "--transcript-dir",
        type=Path,
        default=None,
        help=(
            "write the per-WIDTH JSONL vector transcripts (and sim build "
            "dirs) into this directory instead of a temp dir that is deleted "
            "on exit. Used to diff two runs' transcripts and prove the seed "
            "is pinned rather than defaulted."
        ),
    )
    args = parser.parse_args()

    # --exhaustive conflicts are usage errors, raised before anything runs:
    # --cases and --seed have no meaning for an enumeration.
    if args.exhaustive:
        conflicts = [
            flag
            for flag, given in (
                ("--cases", args.cases is not None),
                ("--seed", args.seed is not None),
            )
            if given
        ]
        if conflicts:
            parser.error(
                f"--exhaustive cannot be combined with {', '.join(conflicts)}"
            )
        if args.widths is None:
            args.widths = list(EXHAUSTIVE_WIDTHS)
        unsupported = [w for w in args.widths if w not in EXHAUSTIVE_WIDTHS]
        if unsupported:
            parser.error(
                f"--exhaustive supports only WIDTH {list(EXHAUSTIVE_WIDTHS)}, "
                f"got {unsupported}"
            )
    if args.widths is None:
        args.widths = list(DEFAULT_WIDTHS)
    if args.cases is None:
        args.cases = DEFAULT_CASES
    if args.seed is None:
        args.seed = PINNED_BASE_SEED

    # One WIDTH, one run: `run_width()` derives both the per-WIDTH seed and
    # the transcript path from the width alone, so a repeated --widths value
    # is the same run twice, counted twice in the TOTAL. Refuse it before any
    # tool runs.
    repeated = sorted({w for w in args.widths if args.widths.count(w) > 1})
    if repeated:
        parser.error(
            "--widths given the same WIDTH twice: "
            + ", ".join(str(w) for w in repeated)
            + " -- each WIDTH is one run whose seed and transcript path "
            "derive from the width alone, so a repeat would count that "
            "transcript twice"
        )

    if not RTL_SOURCE.exists():
        print(f"FATAL: {RTL_SOURCE} not found", file=sys.stderr)
        return 1

    klt = resolve_klt()
    if klt is None:
        print(
            "FATAL: no `klt` executable beside "
            f"{sys.executable} or on $PATH -- the cross-check drives Icarus "
            "through `klt functional-verification`.\n"
            "  -> provision the pinned environment first:\n"
            "       ./scripts/setup-env.sh\n"
            "     then re-run. See verification/README.md for the pinned\n"
            "     klt/cocotb versions and the toolchain this needs.",
            file=sys.stderr,
        )
        raise SystemExit(1)
    if shutil.which("iverilog") is None:
        print(
            "FATAL: `iverilog` is not on $PATH -- the cross-check drives "
            "Icarus.\n"
            "  -> 'brew install icarus-verilog' (macOS) or "
            "'apt-get install iverilog' (Debian/Ubuntu);\n"
            "     ./scripts/setup-env.sh reports this too. See "
            "verification/README.md.",
            file=sys.stderr,
        )
        return 1

    tool_versions = _tool_versions(klt)
    print("== multi-WIDTH cross-check ==", flush=True)
    print(f"git revision: {_git_revision()}", flush=True)
    print(f"tool versions: {tool_versions}", flush=True)
    if args.exhaustive:
        print(
            f"widths: {args.widths}  mode: exhaustive in-domain "
            "(base < mod, mod > 1, every exp)",
            flush=True,
        )
    else:
        print(
            f"widths: {args.widths}  cases/width: {args.cases}  base seed: {args.seed}",
            flush=True,
        )
    print(flush=True)

    if args.transcript_dir is not None:
        build_root = args.transcript_dir.resolve()
        build_root.mkdir(parents=True, exist_ok=True)
        keep_build = True
    else:
        build_root = Path(tempfile.mkdtemp(prefix="modexp-cross-check-"))
        keep_build = os.environ.get("CROSS_CHECK_KEEP_BUILD") == "1"
    summaries = []
    overall_ok = True
    # Run dirs + transcripts of the WIDTHs that did not pass (issue #361):
    # the `finally` below deletes everything else in the temp build root but
    # keeps these, so a red gate leaves evidence to diagnose instead of
    # counts only. Empty on an all-pass run -> cleanup is unchanged.
    failed_artifacts: set[Path] = set()
    try:
        for width in args.widths:
            # Distinct, deterministic per-width seed derived from the base
            # seed so different widths never draw identical vector streams.
            per_width_seed = width_seed(args.seed, width)
            # Exhaustive: the vectors depend on no seed (it only pins
            # cocotb's own `random`), and the required transcript length is
            # the whole domain, counted in closed form.
            if args.exhaustive:
                cases = exhaustive_case_count(width)
                testbench_module = EXHAUSTIVE_TESTBENCH_SOURCE.stem
                drawn = "exhaustive in-domain"
            else:
                cases = args.cases
                testbench_module = None
                drawn = f"seed={per_width_seed}"
            try:
                summary = run_width(
                    width, cases, per_width_seed, build_root, klt, testbench_module
                )
            except CrossCheckError as exc:
                print(f"WIDTH={width}: FAIL -- {exc}")
                overall_ok = False
                # No verdict at all -- keep what the attempt left behind
                # (request.json, whatever klt wrote first) for the same
                # diagnosability reason as a failing verdict.
                failed_artifacts.add(build_root / f"klt-width{width}")
                continue
            summaries.append(summary)
            status = (
                "PASS"
                if summary["mismatches"] == 0
                and summary["klt_pass"]
                and summary["transcript_error"] is None
                and summary["width_error"] is None
                else "FAIL"
            )
            if status == "FAIL":
                overall_ok = False
                failed_artifacts.add(summary["klt_run_dir"])
                failed_artifacts.add(summary["transcript_path"])
                # klt's own verdict detail, bounded: the failing testcase
                # name(s) and cocotb's assertion text -- the two things a
                # counts-only report used to swallow -- plus any stderr klt
                # logged outside the envelope.
                block = _failing_tests_block(summary["klt_failing_tests"])
                if block:
                    print("  failing testcase(s):")
                    print("    " + block.replace("\n", "\n    "))
                if summary["klt_stderr_tail"]:
                    print("  klt stderr (bounded tail):")
                    print("    " + summary["klt_stderr_tail"].replace("\n", "\n    "))
            # A run can be 0-mismatch and still not a pass -- e.g. the
            # testbench raised before writing every vector. Naming klt's own
            # verdict keeps that case from reading as a clean result.
            verdict = (
                ""
                if summary["klt_pass"]
                else f", klt status={summary['klt_status']!r}"
            )
            if summary["transcript_error"] is not None:
                verdict += f", INCOMPLETE: {summary['transcript_error']}"
            # Likewise bit-exact, complete and still not this WIDTH's pass:
            # the rows report a DUT elaborated at another width (issue #676).
            if summary["width_error"] is not None:
                verdict += f", WRONG WIDTH: {summary['width_error']}"
            print(
                f"WIDTH={width}: {status} -- "
                f"{summary['observed'] - summary['mismatches']}/{summary['cases']} "
                f"match, {summary['mismatches']} mismatches "
                f"({drawn}{verdict})",
                flush=True,
            )

        if not summaries:
            print("\nFATAL: no WIDTH runs completed")
            return 1

        # Measured, not requested: an incomplete transcript must not be
        # reported as the requested case count (issue #418).
        total_cases = sum(s["observed"] for s in summaries)
        total_mismatches = sum(s["mismatches"] for s in summaries)
        print()
        print(
            f"TOTAL: {total_cases - total_mismatches}/{total_cases} match, "
            f"{total_mismatches} mismatches across WIDTH={args.widths}"
        )
        print("RESULT:", "PASS" if overall_ok else "FAIL")
    finally:
        if keep_build:
            print(f"\n(build artifacts kept at {build_root})")
        elif failed_artifacts:
            # A red gate keeps the failing runs' own evidence (issue #361).
            for entry in build_root.iterdir():
                if entry in failed_artifacts:
                    continue
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink(missing_ok=True)
            print("\n(failing-run artifacts kept -- diagnose before deleting):")
            for path in sorted(failed_artifacts, key=str):
                print(f"  {path}")
        else:
            shutil.rmtree(build_root, ignore_errors=True)

    return 0 if overall_ok else 1


if __name__ == "__main__":
    reexec_into_venv_if_needed(Path(__file__), "CROSS_CHECK_NO_REEXEC")
    raise SystemExit(main())
