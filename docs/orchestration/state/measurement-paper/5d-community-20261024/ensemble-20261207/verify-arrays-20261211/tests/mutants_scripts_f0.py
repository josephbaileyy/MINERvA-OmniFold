#!/usr/bin/env python3
"""Mutation run for the f0 shell code (login_verify.sh, sbatch_verify.sh, connect_verify.sh, fetch_verify.sh) against
tests/test_scripts_f0.py (F0 PR-2; the director, 2026-12-19: #2373 merges only after this runner is OK'd by sha and its
run receipted, all killed).

Run:  python3 -B tests/mutants_scripts_f0.py --rev <commit> [--check] [--only NAME ...] [--out results.tsv]

The harness is mutants_scripts_second_reader.py's (imported, not copied), with its fail-closed rules: ONE `git archive
<rev>` copy of this package, each mutation applied exactly as declared, the unmutated copy passing before and after,
any survivor a gap (exit 1).

Not declared: removing the login's `echo "$fok"` line (the suite cuts its block at that line, so the mutant only breaks
the cut); dropping `rows and` from the jobids.txt assert (equivalent: `$(cat ...)` strips the trailing newlines and the
`<<<` here-string adds one, so stdin is at least "\n" and rows at least [['']], which `len(r) == 2` already refuses;
it survived run f0g-pr2-mut-1, 2026-12-19).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutants_scripts_second_reader as base  # noqa: E402

base.TEST_REL = base.PKG_REL + "/tests/test_scripts_f0.py"
FETCH = "fetch_verify.sh"
base.FILES = (base.LOGIN, base.SBATCH, base.CONNECT, FETCH)
base.M.clear()
mut = base.mut
L, S, C = base.LOGIN, base.SBATCH, base.CONNECT

# login: the arguments, the gate and the PW name
mut("login-f0-count-any", L, '  || { [ "$MODE" = f0 ] && [ "$#" -eq 6 ]; } \\', '  || { [ "$MODE" = f0 ] && [ "$#" -ge 5 ]; } \\')
mut("login-gate-dir-unchecked", L, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]] || { echo "STOP the gate dir',
    '  true || { echo "STOP the gate dir')
mut("login-gate-dir-unanchored", L, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]] || { echo "STOP the gate dir',
    '  [[ $GD =~ preverdict-run-[0-9]{8}(-[a-z])? ]] || { echo "STOP the gate dir')
mut("login-gate-sha-unchecked", L, '  [[ $GSHA =~ ^[0-9a-f]{64}$ ]] || { echo "STOP the gate sha256',
    '  true || { echo "STOP the gate sha256')
mut("login-gate-from-wrong-args", L, "  GD=$MV; GSHA=$MSHA; MV=; MSHA=\n", "  GD=$MSHA; GSHA=$MV; MV=; MSHA=\n")
mut("login-gate-args-kept", L, "  GD=$MV; GSHA=$MSHA; MV=; MSHA=\n", "  GD=$MV; GSHA=$MSHA\n")
mut("login-class-any", L, '  [ "$CLS" = f0 ] || { echo "STOP f0 verifies', '  true || { echo "STOP f0 verifies')
mut("login-pw-any", L, '  [[ $PWN =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP $PWN is not an eav139-f0-submit',
    '  [[ $PWN =~ ^eav139-f0- ]] || { echo "STOP $PWN is not an eav139-f0-submit')
mut("login-pw-unanchored-end", L, '  [[ $PWN =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP $PWN',
    '  [[ $PWN =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z ]] || { echo "STOP $PWN')
mut("login-f0-tag", L, "  TAG=f0\n", "  TAG=f0x\n")
mut("login-jobid-files-read", L, '[ "$MODE" = f0 ] && JF=()  ', '[ "$MODE" = never ] && JF=()  ')
# login: jobids.txt
mut("login-jobids-link-unchecked", L, '[ -f "$JL" ] && [ ! -L "$JL" ] && [ "$(stat -c %h "$JL")" = 1 ] ||',
    '[ -f "$JL" ] && [ ! -L "$JL" ] ||')
mut("login-jobids-plain-unchecked", L, '[ -f "$JL" ] && [ ! -L "$JL" ] && [ "$(stat -c %h "$JL")" = 1 ] ||', "true ||")
mut("login-jobids-field-count", L, "assert rows and all(len(r) == 2 and", "assert rows and all(len(r) >= 2 and")
mut("login-jobids-id-loose", L, 're.fullmatch(r"[0-9]+", r[0]) and re.fullmatch(r"eav139_f0p_',
    're.fullmatch(r".+", r[0]) and re.fullmatch(r"eav139_f0p_')
mut("login-jobids-name-loose", L, 're.fullmatch(r"eav139_f0p_[A-Za-z0-9_]+", r[1])', 're.fullmatch(r"[A-Za-z0-9_]+", r[1])')
mut("login-jobids-name-unanchored", L, 're.fullmatch(r"eav139_f0p_[A-Za-z0-9_]+", r[1])',
    're.match(r"eav139_f0p_[A-Za-z0-9_]+", r[1])')
mut("login-jobids-dup-allowed", L, '\nassert len({r[0] for r in rows}) == len(rows), "a job id is listed twice"', "")
# login: sacct
mut("login-sacct-not-bare", L, 'st=$(sacct -n -P -X -j "$fids" -o JobID,JobName,State)', 'st=$(sacct -n -P -j "$fids" -o JobID,JobName,State)')
mut("login-sacct-rc-ignored", L,
    'st=$(sacct -n -P -X -j "$fids" -o JobID,JobName,State) || { echo "STOP sacct failed"; exit 2; }',
    'st=$(sacct -n -P -X -j "$fids" -o JobID,JobName,State) || true')
mut("login-fok-rows-not-exact", L,
    'assert sorted(r[0] for r in rows) == sorted(want), f"sacct rows are not exactly one bare row per listed job"',
    'assert set(r[0] for r in rows) <= set(want), f"sacct rows are not exactly one bare row per listed job"')
mut("login-fok-rows-set", L,
    'assert sorted(r[0] for r in rows) == sorted(want), f"sacct rows are not exactly one bare row per listed job"',
    'assert set(r[0] for r in rows) == set(want), f"sacct rows are not exactly one bare row per listed job"')
mut("login-fok-name-unchecked", L,
    '    assert name == want[jid], f"job {jid} is named {name}, not {want[jid]}"\n    assert END.match(state)',
    "    assert END.match(state)")
mut("login-fok-ended-unchecked", L, '    assert END.match(state), f"job {jid} has not ended ({state})"', "    pass")
mut("login-fok-running-ends", L, 'PREEMPTED|BOOT_FAIL|DEADLINE)\\b")\nrows = [line.split("|")',
    'PREEMPTED|BOOT_FAIL|DEADLINE|RUNNING|PENDING)\\b")\nrows = [line.split("|")')
mut("login-finding-dropped", L, 'for j, n, s in sorted(rows) if s != "COMPLETED") or "none"',
    'for j, n, s in sorted(rows) if False) or "none"')
mut("login-finding-every-job", L, 'for j, n, s in sorted(rows) if s != "COMPLETED") or "none"',
    'for j, n, s in sorted(rows)) or "none"')
mut("login-finding-unnamed", L, 'f"FINDING {j} {n} {s}"', 'f"FINDING {j} {s}"')
mut("login-fok-stop-ignored", L, '''  || { echo "STOP the PW's jobs are not all ended and accounted"; exit 2; }\necho "$fok"''',
    '''  || true\necho "$fok"''')
# login: the job
mut("login-f0-job-name", L, '  SRARGS=(f0 "$GD" "$GSHA"); JN=${J}_f0', '  SRARGS=(f0 "$GD" "$GSHA"); JN=${J}_ff')
mut("login-f0-sbatch-args", L, '  SRARGS=(f0 "$GD" "$GSHA"); JN=${J}_f0', '  SRARGS=(f0 "$GSHA" "$GD"); JN=${J}_f0')
mut("login-f0-publish", L, 'publish "SUBMITTED f0=$vj PW=$PW VDIR=$VDIR"', 'publish "SUBMITTED verify=$vj PW=$PW VDIR=$VDIR"')
# sbatch
mut("sbatch-f0-count-any", S, 'elif [ "$#" -eq 7 ] && [ "$GMODE" = f0 ]; then', 'elif [ "$GMODE" = f0 ]; then')
mut("sbatch-gate-dir-unchecked", S, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]] || stop', "  true || stop")
mut("sbatch-gate-sha-unchecked", S, '  [[ $GSHA =~ ^[0-9a-f]{64}$ ]] || stop "the gate sha256', '  true || stop "the gate sha256')
mut("sbatch-class-any", S, '  [ "$CLS" = f0 ] || stop', "  true || stop")
mut("sbatch-guard-args", S, '  GARGS=(--mode f0 --gate-dir "$GD" --expect-gate-sha256 "$GSHA")', '  GARGS=(--mode f0 --gate-dir "$GD")')
mut("sbatch-gate-args-swapped", S, "  GD=$6; GSHA=$7\n", "  GD=$7; GSHA=$6\n")
mut("sbatch-pw-any", S, '  [[ $PW =~ ^/pscratch/sd/j/josephrb/eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || stop',
    '  [[ $PW == /pscratch/sd/j/josephrb/eav139-f0-* ]] || stop')
mut("sbatch-pw-check-arrays-a-for-f0", S, 'elif [ "$GMODE" = f0 ]; then\n  [[ $PW =~', 'elif [ "$GMODE" = never ]; then\n  [[ $PW =~')
# connect
mut("connect-f0-count-any", C, '  f0)     [ "$#" -eq 7 ] || { [ "$#" -eq 8 ] && [ "$8" = --check-only ]; } ||', '  f0)     [ "$#" -ge 7 ] ||')
mut("connect-f0-flag-any", C, '  f0)     [ "$#" -eq 7 ] || { [ "$#" -eq 8 ] && [ "$8" = --check-only ]; } ||',
    '  f0)     [ "$#" -eq 7 ] || [ "$#" -eq 8 ] ||')
mut("connect-f0-m-unchecked", C,
    "          M=$4; PWN=$5; GD=$6; GSHA=$7; FLAG=${8:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800\n"
    '          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M\' is not 40 hex"; exit 2; }\n',
    "          M=$4; PWN=$5; GD=$6; GSHA=$7; FLAG=${8:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800\n")
mut("connect-f0-pw-any", C, '          [[ "$PWN" =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production F0',
    '          true || { echo "REFUSED: not a production F0')
mut("connect-f0-gate-dir-unchecked", C, '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]] || { echo "REFUSED: the gate dir',
    '          true || { echo "REFUSED: the gate dir')
mut("connect-f0-gate-sha-unchecked", C, '          [[ "$GSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the gate sha256',
    '          true || { echo "REFUSED: the gate sha256')
mut("connect-f0-rcmd-class", C, 'bash -s $M f0 f0 $PWN $GD $GSHA"', 'bash -s $M f0 $PWN $GD $GSHA"')
mut("connect-f0-rcmd-gate-swapped", C, 'bash -s $M f0 f0 $PWN $GD $GSHA"', 'bash -s $M f0 f0 $PWN $GSHA $GD"')
mut("connect-f0-flag-from-wrong-arg", C, "GSHA=$7; FLAG=${8:-}; SCRIPT=$SL", "GSHA=$7; FLAG=${7:-}; SCRIPT=$SL")
mut("connect-f0-sends-fetch", C, "GSHA=$7; FLAG=${8:-}; SCRIPT=$SL; PIN=$SL_SHA", "GSHA=$7; FLAG=${8:-}; SCRIPT=$SF; PIN=$SF_SHA")
mut("connect-fetch-f0-any", C, '|| "$PWN" =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production arrays-a',
    '|| "$PWN" =~ ^eav139-f0- ]] || { echo "REFUSED: not a production arrays-a')
mut("connect-fetch-f0-refused", C, ' || "$PWN" =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production arrays-a',
    ' ]] || { echo "REFUSED: not a production arrays-a')
# fetch
mut("fetch-f0-any", FETCH, '|| $2 =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]]', "|| $2 =~ ^eav139-f0- ]]")
mut("fetch-f0-refused", FETCH, ' || $2 =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]]', " ]]")
mut("fetch-f0-files-dropped", FETCH,
    ' \\\n         "$VDIR"/out/f0/{f0-class.json,class-verify.json,class-manifest.tsv,class-inputs.tsv}; do', "; do")
mut("fetch-f0-inputs-dropped", FETCH, "{f0-class.json,class-verify.json,class-manifest.tsv,class-inputs.tsv}",
    "{f0-class.json,class-verify.json,class-manifest.tsv}")
mut("fetch-f0-class-json-dropped", FETCH, "{f0-class.json,class-verify.json,class-manifest.tsv,class-inputs.tsv}",
    "{class-verify.json,class-manifest.tsv,class-inputs.tsv}")

# DIR-RULING-F0-GATEDIR-SUFFIX-1220: the suffix, at each script
mut('login-gate-dir-suffix-dropped', L, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}$ ]]')
mut('login-gate-dir-suffix-any-case', L, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-zA-Z])?$ ]]')
mut('login-gate-dir-suffix-many', L, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z]+)?$ ]]')
mut('login-gate-dir-suffix-hyphen-optional', L, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-?[a-z])?$ ]]')
mut('login-gate-dir-suffix-end-open', L, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])? ]]')
mut('sbatch-gate-dir-suffix-dropped', S, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}$ ]]')
mut('sbatch-gate-dir-suffix-any-case', S, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-zA-Z])?$ ]]')
mut('sbatch-gate-dir-suffix-many', S, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z]+)?$ ]]')
mut('sbatch-gate-dir-suffix-hyphen-optional', S, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-?[a-z])?$ ]]')
mut('sbatch-gate-dir-suffix-end-open', S, '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])? ]]')
mut('connect-f0-gate-dir-suffix-dropped', C, '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}$ ]]')
mut('connect-f0-gate-dir-suffix-any-case', C, '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-zA-Z])?$ ]]')
mut('connect-f0-gate-dir-suffix-many', C, '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-z]+)?$ ]]')
mut('connect-f0-gate-dir-suffix-hyphen-optional', C, '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-?[a-z])?$ ]]')
mut('connect-f0-gate-dir-suffix-end-open', C, '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]]', '          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-z])? ]]')

# D02: each script pins LC_ALL=C before its first gate regex (killed by LcAllStatic and the *Utf8 re-runs)
for _n, _f in (("login", L), ("sbatch", S), ("connect", C)):
    mut(f"{_n}-lc-all-dropped", _f, "export LC_ALL=C   # D02:", "true              # D02:")
    mut(f"{_n}-lc-all-as-lang", _f, "export LC_ALL=C   # D02:", "export LANG=C     # D02:")

if __name__ == "__main__":
    sys.exit(base.main())
