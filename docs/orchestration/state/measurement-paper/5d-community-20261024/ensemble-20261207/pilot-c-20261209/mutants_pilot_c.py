"""Mutants of the combined re-pilot's NEW logic (the director, 2026-12-09: the --input-root refusal, the inner-pin
check, the cert gates, and the mode parameters), run on a MIRROR worktree, never the live tree.

Each mutant edits one file of the mirror by an exact substitution (its count asserted), regenerates the package there
(make_pilot_c.py, so a mutant is not killed only by generator drift), runs test_pilot_c.py, and resets the mirror to its
base. Nothing is committed. A mutant of a bound file always fails the HEAD-pin test
(test_every_inner_pin_is_the_blob_at_head), so that test does not count: a mutant is KILLED only if another test fails.
The baseline runs first and must pass. The log names every failing test.

    python3 -B mutants_pilot_c.py <mirror worktree, clean, detached> <output file>
"""
import os
import re
import subprocess
import sys
from pathlib import Path

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209"
CIR, GEN = f"{PKG}/check_input_roots.py", f"{PKG}/make_pilot_c.py"

MUTANTS = [
    ("MA a missing or reordered --input-root accepted (subset test)", CIR,
     "    if roots != ROOTS:\n", "    if not set(roots) <= set(ROOTS):\n"),
    ("MB every named path counted inside the roots", CIR,
     "    norm = posixpath.normpath(path)\n", "    return True\n    norm = posixpath.normpath(path)\n"),
    ("MC the committed --argv-json/--relocation/--read-pins files not read (inline fields only)", CIR,
     "    if not values:\n        return None\n", "    if True:\n        return None\n"),
    ("MD an empty check passes (no ensemble_data entry)", CIR,
     '    if not entries:\n        raise Refused("no ensemble_data entry in the tables")\n', ""),
    ("ME the login runs no --input-root check", GEN,
     """        ("\\nPRODUCERS=$(", '\\n"$PYL" -I -B "$W/$HC/check_input_roots.py" "${TF[@]}" || stop "the committed tables\\' --input-root pairs"\\nPRODUCERS=$(', 1),\n""",
     ""),
    ("MF the launcher's pin check compares nothing", GEN,
     """    [ "${b%% *}" = "$want" ] || { echo "REFUSED: pins: $rel at M is""", """    true || { echo "REFUSED: pins: $rel at M is"""),
    ("MG the launcher's pin check does not require M to be a commit here", GEN,
     """  "$GIT" -C "$ROOT" cat-file -e "$M^{commit}" 2>/dev/null || {""", """  true || {"""),
    ("MH step()'s cert gate as the pilot's (a non-number passes)", GEN,
     """         '  if ! [[ $lft =~ ^[0-9]+$ ]] || [ "$lft" -lt $(( wall + 300 )) ]; then', 1),""",
     """         '  if [ "$lft" -lt $(( wall + 300 )) ]; then', 1),"""),
    ("MI the squeue gate sees only this mode's prefix", GEN,
     """("awk -v j=\\"${J}_\\" 'index($2, j) == 1'", "awk -v j=enspilot 'index($2, j) == 1'", 1),""",
     """("awk -v j=\\"${J}_\\" 'index($2, j) == 1'", "awk -v j=\\"${J}_\\" 'index($2, j) == 1'", 1),"""),
    ("MJ the smoke runs on the regular QOS", GEN,
     "FLUX_SCHEDULED=$FLUX_SMOKE; QOS=debug;", "FLUX_SCHEDULED=$FLUX_SMOKE; QOS=regular;"),
    ("MK the smoke's roster carries no LR member", GEN,
     'ROSTER_SMOKE = "m1-float32,m5,m6,m7"', 'ROSTER_SMOKE = "m1-float32"'),
]


def git(mirror, *args):
    return subprocess.run(["git", "-C", str(mirror), *args], capture_output=True, text=True)


def run_tests(mirror):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    r = subprocess.run([sys.executable, "-B", "test_pilot_c.py"], cwd=mirror / PKG, capture_output=True, text=True,
                       env=env, timeout=900)
    failed = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+) \(", r.stderr, re.M)))
    summary = (r.stderr.strip().splitlines() or ["(no output)"])[-1]
    return r.returncode, summary, failed


PIN_TEST = "test_every_inner_pin_is_the_blob_at_head"


def regenerate(mirror):
    g = subprocess.run([sys.executable, "-I", "make_pilot_c.py"], cwd=mirror / PKG, capture_output=True, text=True)
    return None if g.returncode == 0 else f"generator refused: {(g.stdout + g.stderr).strip().splitlines()[-1]}"


def main():
    mirror, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    base = git(mirror, "rev-parse", "HEAD").stdout.strip()
    if git(mirror, "status", "--porcelain").stdout.strip():
        raise SystemExit("REFUSED: the mirror is not clean")
    lines = [f"mirror {mirror} base {base}"]
    rc, summary, failed = run_tests(mirror)
    lines.append(f"BASELINE rc={rc} {summary}")
    if rc != 0:
        out.write_text("\n".join(lines) + "\n")
        raise SystemExit("REFUSED: the baseline fails")
    killed = 0
    try:
        for name, rel, old, new in MUTANTS:
            f = mirror / rel
            src = f.read_text()
            if src.count(old) != 1:
                lines.append(f"{name}: ANCHOR NOT FOUND ({src.count(old)} matches)")
                continue
            f.write_text(src.replace(old, new))
            err = regenerate(mirror)
            if err:
                lines.append(f"{name}: KILLED at generation ({err})")
                killed += 1
            else:
                rc, summary, failed = run_tests(mirror)
                hit = [t for t in failed if t != PIN_TEST]
                killed += bool(hit)
                lines.append(f"{name}: {'KILLED' if hit else 'SURVIVED'} (rc={rc}; {summary}; failed: {', '.join(failed) or '-'})")
            git(mirror, "reset", "-q", "--hard", base)
            git(mirror, "clean", "-qfd", PKG)
    finally:
        git(mirror, "reset", "-q", "--hard", base)
    restored = git(mirror, "rev-parse", "HEAD").stdout.strip()
    clean = not git(mirror, "status", "--porcelain").stdout.strip()
    lines.append(f"SUMMARY {killed}/{len(MUTANTS)} killed; mirror restored to {restored} clean={clean}")
    out.write_text("\n".join(lines) + "\n")
    print(lines[-1])
    return 0 if killed == len(MUTANTS) and restored == base and clean else 1


if __name__ == "__main__":
    sys.exit(main())
