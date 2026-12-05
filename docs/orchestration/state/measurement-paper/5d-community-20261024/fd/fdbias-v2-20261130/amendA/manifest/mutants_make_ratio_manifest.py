"""Mutants for make_ratio_manifest.py v2.3: each mutates a copy outside the repository, runs test_make_ratio_manifest.py on
it (MANIFEST_GEN_MODULE), and is KILLED only if its named target test (Class.method) fails by assertion. Exact-count
anchors; exit 0 only if every mutant is killed. v2.3: an infrastructure error (an errno-bearing OSError or a full
disk in a run's output, an incomplete run, or an OSError while preparing or running a mutant) is INVALID and stops the
campaign (exit 3); test_mutant_runners.py tests this without running the tests."""
import os
import shutil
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
# v2.3 round 2 (read v23-1, findings 11 and 12; the director's rulings of 2026-12-04): every run goes through
# ../unittest_json_shim.py with a real deadline, and its verdict comes from ../mutant_verdicts.py: the parent's exact JSON
# result, never stderr text; an ERROR of the target is INVALID; infrastructure checks on both streams, baseline included.
sys.path.insert(0, str(HERE.parent))
import mutant_verdicts as mv  # noqa: E402

TEST = "test_make_ratio_manifest.py"
TIMEOUT = 600   # s. The measured baseline wall 5.039 s (receipts-v2.3-faeee6de/manifest/tests-gen-v2.3.txt) x3 = 15.1 s, below the 600 s floor.


def invalid_line(name, r, low):
    tail = (r.stderr.strip() or r.stdout.strip()).splitlines()[-1:]
    return f"MUTANT {name}: INVALID (an infrastructure error, an incomplete or abnormal run, or an ERROR of the target; rc {r.returncode}; least free {low}; {tail})"


def env_for(module: Path) -> dict:
    return {**os.environ, "MANIFEST_GEN_MODULE": str(module), "MANIFEST_GEN_REPO": str(HERE)}


def run(module: Path):
    """(CompletedProcess, the shim's JSON result or None) for the copy at module; the result file is removed after."""
    result = module.parent / "result.json"
    try:
        return mv.run_suite(HERE / TEST, result, env_for(module), TIMEOUT)
    finally:
        if result.exists():
            result.unlink()


def campaign(mutants, src: str, td: Path, n_base: int, runner=run, out=print, watch=None) -> int:
    """Run each mutant; stop at the first INVALID. Exit code: 0 every mutant killed, 1 a survivor or anchor error,
    3 stopped INVALID (nothing after it is run or credited)."""
    surv = err = 0
    for name, target, old, new in mutants:
        if src.count(old) != 1:
            out(f"MUTANT {name}: ERROR (anchor count {src.count(old)})"); err += 1; continue
        low = None
        try:
            m = td / "make_ratio_manifest.py"
            m.write_text(src.replace(old, new))
            (r, res), low = (watch or mv.watched)(runner, m, paths=(str(td), str(HERE)))
            verdict, failed = mv.classify(r, res, n_base, target, low)
        except (OSError, subprocess.TimeoutExpired) as e:
            verdict, failed, r = "INVALID", [], subprocess.CompletedProcess([], -1, "", f"{type(e).__name__}: {e}")
        if verdict == "INVALID":
            out(invalid_line(name, r, low))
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
        ok, free = mv.start_ok((td, str(HERE)))
        if not ok:
            print(f"START GATE: {free[0]} bytes and {free[1]} inodes free, below {mv.START_GATE} / {mv.INODE_FLOOR}; refusing")
            print("RC=2")
            return 2
        b = Path(td) / "make_ratio_manifest.py"
        b.write_text(src)
        try:
            (base, res), low = mv.watched(run, b, paths=(td, str(HERE)))
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f"BASELINE: INVALID ({type(e).__name__}: {e})")
            print("RC=2")
            return 2
        if not mv.baseline_ok(base, res, low):
            print(f"BASELINE: FAILED (rc {base.returncode}; result {res}; least free {low}); {base.stderr.strip().splitlines()[-3:]}")
            print("RC=2")
            return 2
        print(f"BASELINE: {res['testsRun']} tests, all OK; least free {low[0]} bytes and {low[1]} inodes (f_favail)")
        return campaign(MUTANTS, src, Path(td), res["testsRun"])


if __name__ == "__main__":
    sys.exit(main())
