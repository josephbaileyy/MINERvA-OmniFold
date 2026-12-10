"""Mutants of the comparator test_a3_comparator.py guards, run on a COPY: argv[1] = the root of a detached checkout
of the commit holding A3's objects (never the live tree). Baseline: the test passes on the copy. Each mutant is an
exact one-occurrence substitution in one file of the copy; it counts as killed only if the test CLASS meant for it
fails (and, for the A3 pin, fails rather than skips)."""
import subprocess
import sys
from pathlib import Path

R = Path(sys.argv[1])
T = R / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/a3-comparator"
W, CAP, EC = "nd-unfolding/ensemble/ens_ll5d_b.py", "nd-unfolding/ensemble/ens_capture.py", "nd-unfolding/ensemble/ensemble_common.py"
MUTANTS = {
 # a changed node changed further: its committed diff no longer matches (Closure); the verdict changes (Differential)
 "X-member-set-loosened": (W, '    return {"schema": "ensemble-rerun/1", "pass": bool(ok and rows and not member_set["missing"]\n'
                              '                                                     and not member_set["extra"]),',
                           '    return {"schema": "ensemble-rerun/1", "pass": bool(ok and rows and not member_set["missing"]),', "Closure"),
 "X-member-set-loosened-verdict": (W, '    return {"schema": "ensemble-rerun/1", "pass": bool(ok and rows and not member_set["missing"]\n'
                                      '                                                     and not member_set["extra"]),',
                                   '    return {"schema": "ensemble-rerun/1", "pass": bool(ok and rows and not member_set["missing"]),', "Differential"),
 "X-pins-pair-off": (CAP, '"pass": got["saved"] == old and got["remade"] == new and relocation_verdict == "PASS"}',
                     '"pass": got["remade"] == new and relocation_verdict == "PASS"}', "Closure"),
 "X-pins-pair-off-verdict": (CAP, '"pass": got["saved"] == old and got["remade"] == new and relocation_verdict == "PASS"}',
                             '"pass": got["remade"] == new and relocation_verdict == "PASS"}', "Differential"),
 "X-presence-dropped": (EC, '        meta_ok = strip_per_run(ma) == strip_per_run(mb) and not out["per_run_presence_differs"]',
                        '        meta_ok = strip_per_run(ma) == strip_per_run(mb)', "Closure"),
 # an UNCHANGED node changed: the closure must name it (Closure), and the verdict moves (Differential)
 "X-strip-per-run-keeps-a-key": (EC, '    for f in PER_RUN:\n        _drop(m, f)', '    for f in PER_RUN[1:]:\n        _drop(m, f)', "Closure"),
 "X-strip-per-run-keeps-a-key-verdict": (EC, '    for f in PER_RUN:\n        _drop(m, f)', '    for f in PER_RUN[1:]:\n        _drop(m, f)', "Differential"),
 "X-arrays-dtype-ignored": (EC, 'out["arrays"][k] = bool(a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes())',
                            'out["arrays"][k] = bool(a.shape == b.shape and np.array_equal(a, b))', "Differential"),
 "X-per-run-constant": (EC, 'PER_RUN = ("slurm_job", ', 'PER_RUN = ("note", "slurm_job", ', "Closure"),
 "X-hex-check-loosened": (CAP, "def _hex64(", "def _hex64_unused(", "Closure"),
 # the CLI route (Closure)
 "X-route-always-0": (W, '    return 0 if res["pass"] else RC_STOP', '    return 0', "Closure"),
 # the test's own A3 pin: a missing commit must FAIL the closure, never skip it
 "T-a3-absent": ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/a3-comparator/test_a3_comparator.py",
                 'A3 = "af09d830a2eb3595a5b3f1881274fa131c999085"', 'A3 = "' + "0" * 40 + '"', "Closure"),
}


def run(cls=None):
    return subprocess.run([sys.executable, "-B", "test_a3_comparator.py", *([cls] if cls else [])], cwd=T,
                          capture_output=True, text=True, timeout=1800)


base = run()
if base.returncode:
    sys.exit("BASELINE FAILS on the copy: no mutant is meaningful\n" + base.stdout[-2000:] + base.stderr[-2000:])
out = ["BASELINE PASS"]
for name, (rel, old, new, cls) in MUTANTS.items():
    f = R / rel
    orig = f.read_text()
    n = orig.count(old)
    if n != 1:
        out.append(f"INVALID {name}: pattern occurs {n} times in {rel}")
        continue
    try:
        f.write_text(orig.replace(old, new))
        r = run(cls)
    finally:
        f.write_text(orig)
    text = r.stdout + r.stderr
    fails = [l for l in text.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
    skipped = "skipped" in text.splitlines()[-1] if text.strip() else False
    killed = r.returncode != 0 and not skipped
    out.append(f"{'KILLED' if killed else 'SURVIVED'} {name} [{Path(rel).name}, {cls}]: " + (fails[0] if fails else "tests passed"))
print("\n".join(out))
print(f"killed {sum(l.startswith('KILLED') for l in out)} of {len(MUTANTS)}")
