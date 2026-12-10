"""Mutants of the combined re-pilot's NEW logic (the director, 2026-12-09: the --input-root refusal, the inner-pin
check, the cert gates, the mode parameters, read 1's four BLOCKING fixes and the power rule), run on a MIRROR worktree, never the live tree.

Each mutant edits one file of the mirror by an exact substitution (its count asserted), regenerates the package there
(make_pilot_c.py, so a mutant is not killed only by generator drift), runs test_pilot_c.py, and resets the mirror to its
base. Nothing is committed. A mutant of a bound file always fails the HEAD-pin test
(test_every_inner_pin_is_the_blob_at_head), so that test does not count: a mutant is KILLED only if another test fails.
The baseline runs first and must pass. The log names every failing test.

    python3 -B mutants_pilot_c.py <mirror worktree, clean, detached> <output file> [--only PREFIX,PREFIX,...]

--only runs the mutants whose name starts with one of the prefixes (the --gres=none fix, 2026-12-09: MU-MZ).
"""
import os
import re
import subprocess
import sys
from pathlib import Path

PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209"
CIR, GEN = f"{PKG}/check_input_roots.py", f"{PKG}/make_pilot_c.py"
CPK, GPU = f"{PKG}/check_packing.py", f"{PKG}/gpu_free.py"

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
    ("MG the launcher's pin check does not require M to be an object here", GEN,
     """  ty=$("$GIT" -C "$ROOT" cat-file -t "$M" 2>/dev/null) || {""", """  ty=commit || {"""),
    ("MH step()'s cert gate as the pilot's (a non-number passes)", GEN,
     """         '  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( wall + 300 )) ]; }; then', 1),""",
     """         '  if [ "$lft" -lt $(( wall + 300 )) ]; then', 1),"""),
    ("MI the squeue gate sees only this mode's prefix", GEN,
     """("awk -v j=\\"${J}_\\" 'index($2, j) == 1'", "awk -v j=enspilot 'index($2, j) == 1'", 1),""",
     """("awk -v j=\\"${J}_\\" 'index($2, j) == 1'", "awk -v j=\\"${J}_\\" 'index($2, j) == 1'", 1),"""),
    ("MJ the smoke runs on the regular QOS", GEN,
     "FLUX_SCHEDULED=$FLUX_SMOKE; QOS=debug;", "FLUX_SCHEDULED=$FLUX_SMOKE; QOS=regular;"),
    ("MK the smoke's roster carries no LR member", GEN,
     'ROSTER_SMOKE = "m1-float32,m5,m6,m7"', 'ROSTER_SMOKE = "m1-float32"'),
    # read 1's BLOCKING findings (the cap rule: a STOP test and a mutant each)
    ("ML B1 another spelling of ensemble_data escapes the check", CIR,
     "            elif runs_ensemble_data(cmd):\n", "            elif False:\n"),
    ("MM B1 a relative producer file option accepted", CIR,
     "            file_values(argv, label)\n", ""),
    ("MN B2 submit without a passing smoke", GEN,
     """if [ "$MODE" = submit ]; then\n  # read 1 B2""", """if false; then\n  # read 1 B2"""),
    ("MO B2 the smoke record's M not compared", GEN,
     """  [ "$first" = "smoke PASS M=$M" ] || {""", """  [ "${first%% M=*}" = "smoke PASS" ] || {"""),
    ("MP B3 step()'s gate as read 1 found it (an overflowing number passes)", GEN,
     """         '  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( wall + 300 )) ]; }; then', 1),""",
     """         '  if ! [[ $lft =~ ^[0-9]+$ ]] || [ "$lft" -lt $(( wall + 300 )) ]; then', 1),"""),
    ("MQ B4 an annotated tag accepted as M", GEN,
     """  [ "$ty" = commit ] || {""", """  [ -n "$ty" ] || {"""),
    ("MR B4 the hasher's status ignored (the pipeline as read 1 found it)", GEN,
     """    "$GIT" -C "$ROOT" cat-file blob "$M:$rel" >| "$SNAPDIR/blob" || { echo "REFUSED: pins: $rel is not a file at M"; exit 7; }
    b=$(shasum -a 256 "$SNAPDIR/blob") || { echo "REFUSED: pins: cannot hash $rel at M"; exit 7; }""",
     """    b=$("$GIT" -C "$ROOT" cat-file blob "$M:$rel" | shasum -a 256; exit "${PIPESTATUS[0]}") || { echo "REFUSED: pins: $rel is not a file at M"; exit 7; }"""),
    # the director's power rule (2026-12-09): AC, or battery >= 25%
    ("MS the battery's percentage not checked", GEN,
     """[[ $pct =~ ^[0-9]{1,3}$ ]] && [ "$pct" -ge 25 ] && [ "$pct" -le 100 ]; }""", """true; }"""),
    ("MT AC only, as the pilot's gate", GEN,
     """  "Now drawing from 'Battery Power'"*)\n""", """  "Now drawing from 'Battery Power' NEVER"*)\n"""),
    # the --gres=none fix (the director, 2026-12-09, after smoke 62927881)
    ("MU1 SRUN without --gres=none (the steps take the job's GPUs again)", GEN,
     """         f'SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G", "{GRES_NONE}"]\\n', 1),""",
     """         f'SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]\\n', 1),"""),
    ("MU2 launch() does not refuse a launcher without --gres=none", GEN,
     """         f'    if "{GRES_NONE}" not in srun:\\n'""", """         f'    if False:\\n'"""),
    ("MU3 the job script still runs the pilot's run_pilot.py", GEN,
     """        (f"\\nRUN={PREL}/run_pilot.py\\n", f"\\nRUN={REL}/run_pilot_c.py\\n", 1),""",
     """        (f"\\nRUN={PREL}/run_pilot.py\\n", f"\\nRUN={PREL}/run_pilot.py\\n", 1),"""),
    ("MU4 the login copies the pilot's sbatch_pilot.sh", GEN,
     """        ('cp "$W/$HERE/sbatch_pilot.sh" "$JOB"', 'cp "$W/$HC/sbatch_c.sh" "$JOB"', 1),""",
     """        ('cp "$W/$HERE/sbatch_pilot.sh" "$JOB"', 'cp "$W/$HERE/sbatch_pilot.sh" "$JOB"', 1),"""),
    ("MV the smoke keeps m7 in wave 2", GEN,
     """            a["wave"] = 1\n""", """            a["wave"] = 2\n"""),
    ("MW packing: any start spread passes", CPK,
     """            good = spread <= TOL_S\n""", """            good = True\n"""),
    ("MX packing: a step holding GPUs passes", CPK,
     """            if "gres/gpu" in r["AllocTRES"]:\n""", """            if False:\n"""),
    ("MY gpu_free: a module-level GPU import is not fatal", GPU,
     """            self.note(node, f"import {name.split('.')[0]}", fatal=not in_function)\n""",
     """            self.note(node, f"import {name.split('.')[0]}", fatal=False)\n"""),
    ("MZ1 gpu_free: a device= keyword is not judged", GPU,
     """            if kw.arg in DEVICE_KW and not (const and kw.value.value == "cpu"):\n""",
     """            if False:\n"""),
    ("MZ2 gpu_free: every finding counts as allowed", GPU,
     """            why = None if fatal else ALLOW.get((path, scope, what))\n""",
     """            why = "allowed"\n"""),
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
    only = sys.argv[4].split(",") if len(sys.argv) == 5 and sys.argv[3] == "--only" else None
    if len(sys.argv) not in (3, 5) or (len(sys.argv) == 5 and only is None):
        raise SystemExit("usage: mutants_pilot_c.py <mirror> <out> [--only PREFIX,...]")
    chosen = [m for m in MUTANTS if only is None or any(m[0].startswith(p) for p in only)]
    if not chosen:
        raise SystemExit("REFUSED: --only selects no mutant")
    base = git(mirror, "rev-parse", "HEAD").stdout.strip()
    if git(mirror, "status", "--porcelain").stdout.strip():
        raise SystemExit("REFUSED: the mirror is not clean")
    lines = [f"mirror {mirror} base {base}; mutants: {len(chosen)} of {len(MUTANTS)}"
             + (f" (--only {','.join(only)})" if only else "")]
    rc, summary, failed = run_tests(mirror)
    lines.append(f"BASELINE rc={rc} {summary}")
    if rc != 0:
        out.write_text("\n".join(lines) + "\n")
        raise SystemExit("REFUSED: the baseline fails")
    killed = 0
    try:
        for name, rel, old, new in chosen:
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
    lines.append(f"SUMMARY {killed}/{len(chosen)} killed; mirror restored to {restored} clean={clean}")
    out.write_text("\n".join(lines) + "\n")
    print(lines[-1])
    return 0 if killed == len(chosen) and restored == base and clean else 1


if __name__ == "__main__":
    sys.exit(main())
