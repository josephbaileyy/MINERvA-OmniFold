"""Mutants for make_ratio_manifest.py v2.3: each mutates a copy outside the repository, runs test_make_ratio_manifest.py on
it (MANIFEST_GEN_MODULE), and is KILLED only if its named target test (Class.method) fails by assertion. Exact-count
anchors; exit 0 only if every mutant is killed."""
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


surv = err = 0
with tempfile.TemporaryDirectory() as td:
    # baseline: the unmutated copy, run exactly as the mutants are, must pass every test, or nothing is credited
    b = Path(td) / "make_ratio_manifest.py"; b.write_text(src)
    base = run_tests(b)
    ran = re.search(r"^Ran (\d+) tests?", base.stderr, re.M)
    if base.returncode != 0 or not ran or not re.search(r"^OK$", base.stderr, re.M):
        print(f"BASELINE: FAILED (rc {base.returncode}); {base.stderr.strip().splitlines()[-1:]}")
        print("RC=2"); sys.exit(2)
    print(f"BASELINE: {ran.group(1)} tests, all OK")
    for name, target, old, new in MUTANTS:
        if src.count(old) != 1:
            print(f"MUTANT {name}: ERROR (anchor count {src.count(old)})"); err += 1; continue
        m = Path(td) / "make_ratio_manifest.py"; m.write_text(src.replace(old, new))
        r = run_tests(m)
        # only an assertion FAILURE of the target counts; an ERROR (an exception) is never credited as a kill
        failed = [f"{c}.{t}" for t, c in re.findall(r"^FAIL: (\w+) \(__main__\.(\w+)\.", r.stderr, re.M)]
        if target in failed:
            print(f"MUTANT {name}: KILLED by {target} ({len(failed) - 1} other failing tests)")
        else:
            print(f"MUTANT {name}: SURVIVED (target {target}; failing: {sorted(set(failed))})"); surv += 1
print(f"MUTANTS {len(MUTANTS)}; not killed by their target: {surv}; anchor errors: {err}")
sys.exit(1 if surv or err else 0)
