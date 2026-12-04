"""Mutants for make_ratio_manifest.py v2.3: each mutates a copy outside the repository, runs test_make_ratio_manifest.py on
it (MANIFEST_GEN_MODULE), and is KILLED only if its named target test (Class.method) fails by assertion. Exact-count
anchors; exit 0 only if every mutant is killed. v2.3: an infrastructure error (an errno-bearing OSError or a full
disk in a run's output, an incomplete run, or an OSError while preparing or running a mutant) is INVALID and stops the
campaign (exit 3); test_mutant_runners.py tests this without running the tests."""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = (HERE / "make_ratio_manifest.py").read_text()
MUTANTS = [
    ("pins-not-compared", "ClosureRow.test_placed_file_changed_is_refused", "        if pins != [got]:\n",
     "        if False:\n"),
    ("pins-any-equal", "ClosureRow.test_regrade_line_duplicated_is_refused", "        if pins != [got]:\n",
     "        if got not in pins:\n"),
    ("regrade-record-dropped", "ClosureRow.test_regrade_line_changed_is_refused",
     '        "fd_f0_regrade RATIO": _REGRADE_LINE.findall(regrade.decode()),\n', ""),
    ("prep-record-dropped", "ClosureRow.test_prep_line_changed_is_refused",
     '        "prep-SHA256SUMS": sums_entries(prep.decode(), "./ratios/L-5D-PV/nuwro.json"),\n', ""),
    ("fetch-record-dropped", "ClosureRow.test_fetch_line_changed_is_refused",
     '        "fetch SHA256SUMS": sums_entries(get(PLACED_COMMIT, FETCH_SUMS).decode(), "nuwro.json"),\n', ""),
    ("sums-name-suffix", "ClosureRow.test_fetch_name_must_match_exactly", "        if len(f) == 2 and f[1] == name:\n",
     "        if len(f) == 2 and f[1].endswith(name):\n"),
    ("sums-missing-ok", "ClosureRow.test_prep_line_missing_is_refused", "        if pins != [got]:\n",
     "        if pins and pins != [got]:\n"),
    ("regrade-unpinned", "ClosureRow.test_unpinned_regrade_is_refused",
     "    if sha256(regrade) != REGRADE_SHA256:\n", "    if False:\n"),
    ("prep-unpinned", "ClosureRow.test_unpinned_prep_sums_is_refused",
     "    if sha256(prep) != PREP_SUMS_SHA256:\n", "    if False:\n"),
    ("record-pin-unchecked", "Manifest.test_record_pin_must_equal_the_placed_file",
     '    if rec["truths"]["closure_nuwro"]["pin_sha256"] != closure_row(get).split("\\t")[2]:\n', "    if False:\n"),
    ("closure-row-not-appended", "Manifest.test_eleven_rows_closure_last", "    rows.append(closure_row(get))\n",
     "    closure_row(get)\n"),
]
def run_tests(module: Path) -> subprocess.CompletedProcess:
    # the copy lives outside the repository, so it is told where the repository is (MANIFEST_GEN_REPO)
    return subprocess.run([sys.executable, "-I", str(HERE / "test_make_ratio_manifest.py")], capture_output=True,
                          text=True, env={**os.environ, "MANIFEST_GEN_MODULE": str(module), "MANIFEST_GEN_REPO": str(HERE)})


# v2.3 (the director's rule of 2026-12-04): an infrastructure error is never a verdict. Any errno-bearing OSError line
# ("<Name>: [Errno N] ...") or a full disk anywhere in a run's output, or a run that did not run exactly the baseline's
# tests, is INVALID, and the campaign stops there.
INFRA = re.compile(r"^\w*Error: \[Errno \d+\]|No space left on device|\bENOSPC\b", re.M)


def classify(r: subprocess.CompletedProcess, n_base: int, target: str) -> tuple[str, list]:
    """("KILLED" | "SURVIVED" | "INVALID", failing tests); KILLED only by an assertion FAILURE of the target."""
    ran = re.search(r"^Ran (\d+) tests?", r.stderr, re.M)
    if INFRA.search(r.stderr) or INFRA.search(r.stdout) or not ran or int(ran.group(1)) != n_base:
        return "INVALID", []
    # only an assertion FAILURE of the target counts; an ERROR (an exception) is never credited as a kill
    failed = [f"{c}.{t}" for t, c in re.findall(r"^FAIL: (\w+) \(__main__\.(\w+)\.", r.stderr, re.M)]
    return ("KILLED" if target in failed else "SURVIVED"), failed


def campaign(mutants, src: str, td: Path, n_base: int, runner=run_tests, out=print) -> int:
    """Run each mutant; stop at the first INVALID (an OSError while preparing or running it counts too). Exit code:
    0 every mutant killed, 1 a survivor or anchor error, 3 stopped INVALID (nothing after it is run or credited)."""
    surv = err = 0
    for name, target, old, new in mutants:
        if src.count(old) != 1:
            out(f"MUTANT {name}: ERROR (anchor count {src.count(old)})"); err += 1; continue
        try:
            m = td / "make_ratio_manifest.py"
            m.write_text(src.replace(old, new))
            r = runner(m)
            verdict, failed = classify(r, n_base, target)
        except OSError as e:
            verdict, failed, r = "INVALID", [], subprocess.CompletedProcess([], -1, "", f"{type(e).__name__}: {e}")
        if verdict == "INVALID":
            out(f"MUTANT {name}: INVALID (an infrastructure error or an incomplete run: "
                f"{(r.stderr.strip() or r.stdout.strip()).splitlines()[-1:]})")
            out(f"CAMPAIGN STOPPED at {name}: INVALID; nothing after it is run or credited")
            return 3
        if verdict == "KILLED":
            out(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing tests)")
        else:
            out(f"MUTANT {name}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
    out(f"MUTANTS {len(mutants)}; not killed by their target: {surv}; anchor errors: {err}")
    return 1 if surv or err else 0


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        # baseline: the unmutated copy, run exactly as the mutants are, must pass every test, or nothing is credited
        b = Path(td) / "make_ratio_manifest.py"
        b.write_text(src)
        base = run_tests(b)
        ran = re.search(r"^Ran (\d+) tests?", base.stderr, re.M)
        if base.returncode != 0 or not ran or not re.search(r"^OK", base.stderr, re.M) or INFRA.search(base.stderr):
            print(f"BASELINE: FAILED (rc {base.returncode}); {base.stderr.strip().splitlines()[-1:]}")
            print("RC=2")
            return 2
        print(f"BASELINE: {ran.group(1)} tests, all OK")
        return campaign(MUTANTS, src, Path(td), int(ran.group(1)))


if __name__ == "__main__":
    sys.exit(main())
