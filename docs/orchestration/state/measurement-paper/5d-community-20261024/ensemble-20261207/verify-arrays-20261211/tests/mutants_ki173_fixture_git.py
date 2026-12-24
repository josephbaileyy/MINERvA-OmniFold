"""KI 173 mutants: each undoes one part of the fix in test_verify_guard.py; the FixtureGitStop class must FAIL.
Usage, from the package dir: python3 -I -B tests/mutants_ki173_fixture_git.py
It mutates tests/test_verify_guard.py in place and restores its original bytes after each mutant (and on any exit)."""
import subprocess
import sys
from pathlib import Path

F = Path(__file__).resolve().parent / "test_verify_guard.py"
ORIG = F.read_bytes()
MUTANTS = [
    ("K1-no-auto-flags-dropped", '["git", "-C", str(repo), *GIT_NO_AUTO, ', '["git", "-C", str(repo), ', "fail"),
    ("K2-maintenance-auto-flag-dropped", '("-c", "maintenance.auto=false", "-c", "gc.auto=0")', '("-c", "gc.auto=0")',
     "fail"),
    ("K3-gc-auto-flag-dropped", '("-c", "maintenance.auto=false", "-c", "gc.auto=0")',
     '("-c", "maintenance.auto=false")', "equivalent"),   # git >= 2.29 runs gc only via maintenance; kept for old git
    ("K4-vanished-entry-not-tolerated", "                except FileNotFoundError:       # KI 173",
     "                except ZeroDivisionError:       # KI 173", "fail"),
]


def run():
    r = subprocess.run([sys.executable, "-B", "tests/test_verify_guard.py", "FixtureGitStop"], cwd=F.parent.parent,
                       capture_output=True, text=True, timeout=120)
    tail = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.startswith(("FAIL:", "ERROR:", "OK", "FAILED"))]
    return r.returncode, " ".join(tail)


rc, tail = run()
print(f"BASELINE rc={rc} {tail}")
if rc != 0:
    sys.exit("baseline fails")
bad = 0
try:
    for name, old, new, want in MUTANTS:
        text = ORIG.decode()
        if text.count(old) != 1:
            print(f"{name}: UNAPPLIED ({text.count(old)} anchors)")
            bad += 1
            continue
        F.write_text(text.replace(old, new))
        rc, tail = run()
        got = "fail" if rc != 0 else "pass"
        verdict = ("KILLED" if got == "fail" else "SURVIVED") if want == "fail" else f"EQUIVALENT(expected; {got})"
        bad += want == "fail" and got != "fail"
        print(f"{name}: {verdict} rc={rc} {tail}")
finally:
    F.write_bytes(ORIG)
print(f"mutants={len(MUTANTS)} unexpected={bad} restored={F.read_bytes() == ORIG}")
sys.exit(1 if bad else 0)
