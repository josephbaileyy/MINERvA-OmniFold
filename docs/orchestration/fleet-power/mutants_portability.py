#!/usr/bin/env python3
"""Mutant runner for the fleet portability guard: portable.sh (the rendered helper) and render_portable.py (its renderer).

usage: mutants_portability.py [REV]          (REV defaults to HEAD of the checkout this file sits in)

The mirror is a `git clone --shared` of this repository checked out at REV in a private temp dir, so fleet-power/ comes
whole (COPY-CHECK compares its file list with `git ls-tree REV`) along with every launcher and fleet-hosts.txt the tests
read. BASELINE: the full test_portability.py must pass in the unmutated mirror, or the run stops (exit 2) before any
mutant. Then each mutant edits one exact, once-occurring span in the mirror, runs its test selection, and is restored
with `git checkout`. portable.sh mutants run the Helpers class, which sources a copy of portable.sh directly (no sha
pin), so a kill there is behavioural, never a pin or drift refusal. render_portable.py mutants run the whole file.
Exit 0 = baseline passed and every mutant killed; 1 = a mutant survived; 2 = setup or baseline failure.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
FP = "docs/orchestration/fleet-power"

P, R = FP + "/portable.sh", FP + "/render_portable.py"
H, ALL = "test_portability.Helpers", "test_portability"
MUTANTS = [
    ("umask-077-removed", P, "\numask 077\n", "\n", H),
    ("uname-failure-reads-as-linux", P, "|| pf_os=\n", "|| pf_os=Linux\n", H),
    ("lock-not-mapped", P, '[ "$LOCK" = /Users/josephbailey/.cov2d/window.lock ] && LOCK=/home/agent/.cov2d/window.lock',
     ":", H),
    ("caff-not-mapped", P, '[ "$CAFF" = "/usr/bin/caffeinate -is" ] && CAFF=/usr/bin/env', ":", H),
    ("snaproot-not-mapped", P, "  SNAPROOT=/home/agent/.fleet-snap/${SNAPROOT##*/}\n", "", H),
    ("snaproot-mode-unchecked", P, '[ "$pf_st" = "$pf_me 700" ] ||', "true ||", H),
    ("snaproot-symlink-allowed", P, '[ -d "$pf_d" ] && [ ! -L "$pf_d" ] ||', '[ -d "$pf_d" ] ||', H),
    ("snaproot-made-0755", P, "/bin/mkdir -m 0700", "/bin/mkdir -m 0755", H),
    ("epoch-input-unvalidated", P,
     "  [[ $1 =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || return 1\n", "", H),
    ("epoch-output-not-integer-checked", P, "  [[ $e =~ ^[0-9]+$ ]] || return 1\n", "", H),
    ("stat-mp-symbolic-mode", P, "pf_stat_mp() { \"$STAT\" -c '%u %a' -- \"$1\"; }",
     "pf_stat_mp() { \"$STAT\" -c '%u %A' -- \"$1\"; }", H),
    ("stat-lp-unmasked", P, " & 8#777", "", H),
    ("unknown-os-passes", P, '*) echo "REFUSED: portability: unsupported OS"; exit 3 ;;', "*) ;;", H),
    ("residual-check-off", R,
     'raise SystemExit("render_portable: macOS-only commands outside a Darwin arm: " + " | ".join(bad[:5]))',
     "pass", ALL),
    ("unrender-tamper-unchecked", R,
     'raise SystemExit("render_portable: the portability rendering is not apply() of its raw text")', "pass", ALL),
    ("helper-drift-unchecked", R, 'raise SystemExit(f"render_portable: {REL}{name} is {got}, not the pinned {pin}")',
     "pass", ALL),
    ("block-placement-unchecked", R,
     "raise SystemExit(\"render_portable: the portability block is not right after '# --- end of the block'\")",
     "pass", ALL),
    ("constant-count-unchecked", R,
     'raise SystemExit(f"render_portable: the constants block defines {k} {n} times, not once")', "pass", ALL),
]


def sh(*a, **k):
    return subprocess.run(a, capture_output=True, text=True, **k)


def tests(m, sel):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = sh(sys.executable, "-m", "unittest", "-q", sel, cwd=m / FP, env=env, timeout=1200)
    return r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]


def main():
    rev = sh("git", "-C", str(REPO), "rev-parse", "--verify", (sys.argv[1:] or ["HEAD"])[0] + "^{commit}").stdout.strip()
    if len(rev) != 40:
        print("SETUP: cannot resolve the revision"); return 2
    base = Path(tempfile.mkdtemp(prefix="mut-pf-")).resolve()
    os.chmod(base, 0o700)
    m = base / "m"
    r = sh("git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(m))
    r2 = sh("git", "-C", str(m), "checkout", "-q", "--detach", rev) if r.returncode == 0 else r
    if r2.returncode != 0:
        print("SETUP: mirror clone failed:", r.stderr.strip(), r2.stderr.strip()); return 2
    u = os.umask(0)
    os.umask(u)
    print(f"mirror: git clone --shared at {rev}; python {sys.version.split()[0]}; umask {u:04o}")
    want = sorted(sh("git", "-C", str(REPO), "ls-tree", "-r", "--name-only", rev, FP + "/").stdout.split())
    have = sorted(str(p.relative_to(m)) for p in (m / FP).rglob("*") if p.is_file())
    if not want or want != have:
        print("COPY-CHECK FAIL: fleet-power/ in the mirror differs from git ls-tree", rev); return 2
    print(f"COPY-CHECK OK: fleet-power/ whole in the mirror ({len(have)} files = git ls-tree {rev[:12]})")
    rc, tail = tests(m, ALL)
    print(f"BASELINE {'PASS' if rc == 0 else 'FAIL'}: {ALL} rc={rc} :: {tail[0]}")
    if rc != 0:
        return 2
    survived = 0
    for name, f, old, new, sel in MUTANTS:
        p = m / f
        t = p.read_text()
        n = t.count(old)
        if n != 1:
            print(f"SETUP: mutant {name}: its span occurs {n} times in {f}, not once"); return 2
        p.write_text(t.replace(old, new, 1))
        rc, tail = tests(m, sel)
        sh("git", "-C", str(m), "checkout", "--", f)
        if p.read_text() != t:
            print(f"SETUP: mutant {name}: restore failed"); return 2
        killed = rc != 0
        survived += not killed
        print(f"{'KILLED  ' if killed else 'SURVIVED'} {name:34} {f.rsplit('/', 1)[1]:18} {sel:26} rc={rc} :: {tail[0]}")
    k = len(MUTANTS) - survived
    print(f"RESULT: {k}/{len(MUTANTS)} killed at {rev}" + ("" if not survived else f"; {survived} SURVIVED"))
    sh("rm", "-rf", "--", str(base))
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
