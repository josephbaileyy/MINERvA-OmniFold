#!/usr/bin/env python3
"""Mutation run for the ll5d-rerun shell code (login_verify.sh, sbatch_verify.sh, connect_verify.sh, fetch_verify.sh)
against tests/test_scripts_ll5d.py.

Run:  python3 -B tests/mutants_scripts_ll5d.py --rev <commit> [--check] [--only NAME ...] [--out results.tsv]

The harness is mutants_scripts_second_reader.py's (imported, not copied), with its fail-closed rules: ONE `git archive
<rev>` copy, each mutation applied exactly as declared, the unmutated copy passing before and after, any survivor a gap
(exit 1). The archive also holds ll5d-launch's ll5d_login.sh, whose job names the suite checks.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutants_scripts_second_reader as base  # noqa: E402

base.TEST_REL = base.PKG_REL + "/tests/test_scripts_ll5d.py"
FETCH = "fetch_verify.sh"
base.FILES = (base.LOGIN, base.SBATCH, base.CONNECT, FETCH)
base.ARCHIVE = (base.PKG_REL, base.PKG_REL.rsplit("/", 1)[0] + "/ll5d-launch-20261209/ll5d_login.sh")
base.M.clear()
mut = base.mut
L, S, C = base.LOGIN, base.SBATCH, base.CONNECT

# login: the arguments and the PW name
mut("login-ll5d-count-any", L, '  || { [ "$MODE" = ll5d-rerun ] && [ "$#" -eq 5 ]; } \\', '  || { [ "$MODE" = ll5d-rerun ] && [ "$#" -ge 4 ]; } \\')
mut("login-plan-hex-dropped", L, '  [[ $PSHA =~ ^[0-9a-f]{64}$ ]] || { echo "STOP the plan sha256', '  true || { echo "STOP the plan sha256')
mut("login-plan-from-wrong-arg", L, "  PSHA=$MV; MV=\n", "  PSHA=$MSHA; MV=\n")
mut("login-mv-kept", L, "  PSHA=$MV; MV=\n", "  PSHA=$MV\n")
mut("login-set-any", L, '  [ "$CLS" = rerun ] || { echo "STOP ll5d-rerun', '  true || { echo "STOP ll5d-rerun')
mut("login-pw-any", L, '  [[ $PWN =~ ^ensemble-ll5d-rerun-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP $PWN is not an ensemble-ll5d-rerun',
    '  [[ $PWN =~ ^ensemble-ll5d- ]] || { echo "STOP $PWN is not an ensemble-ll5d-rerun')
mut("login-names-arrays-a", L, "  TAG=l5r; JFIRST=ensll5d_rerun_first; JMAIN=ensll5d_rerun_main; JREP=ensll5d_rerun_repeat",
    "  TAG=l5r; JFIRST=ensarra_first_l5r; JMAIN=ensarra_main_l5r; JREP=ensarra_rep_l5r")
mut("login-names-swapped", L, "JMAIN=ensll5d_rerun_main; JREP=ensll5d_rerun_repeat", "JMAIN=ensll5d_rerun_repeat; JREP=ensll5d_rerun_main")
mut("login-verify-names-ll5d", L, "  JFIRST=ensarra_first_$TAG; JMAIN=ensarra_main_$TAG; JREP=ensarra_rep_$TAG",
    "  JFIRST=ensll5d_rerun_first; JMAIN=ensll5d_rerun_main; JREP=ensll5d_rerun_repeat")
# login: the preflight
mut("login-preflight-plan-unchecked", L, ' and d["plan"].get("sha256") == psha\n', "\n")
mut("login-preflight-set-unchecked", L, '    assert d.get("set") == "rerun" and isinstance', "    assert isinstance")
mut("login-preflight-class-in-ll5d", L, 'if mode == "ll5d-rerun":                     # run_ll5d_launch.base_record',
    'if mode == "never":                     # run_ll5d_launch.base_record')
mut("login-preflight-schema-unchecked", L, '    assert d.get("schema") == "ensemble-ll5d-run/1"\n', "")
mut("login-ll5d-capped-at-1000", L, "x >= 1 for x in (n, m, k))\n", "x >= 1 for x in (n, m, k)) and n <= 1000\n")
mut("login-verify-cap-dropped", L, '    assert d.get("class") == cls and n <= 1000\n', '    assert d.get("class") == cls\n')
mut("fetch-show-digest-of-another-file", FETCH, '  h=$(sha256sum < "$1") &&', '  h=$(sha256sum < "$VDIR/out/guard.json") &&')
mut("fetch-hard-link-shown", FETCH, '  [ "$n" = 1 ]\n}', '  true\n}')
mut("login-preflight-args-shifted", L, '''print(n)' "$PF" "$MODE" "$CLS" "$PSHA")''', '''print(n)' "$PF" "$CLS" "$MODE" "$PSHA")''')
# login: sacct
mut("login-sacct-names-ignored", L, "want = {first: jf, main: jm, rep: jr}",
    'want = {first: "ensarra_first_uni", main: "ensarra_main_uni", rep: "ensarra_rep_uni"}')
mut("login-sacct-args-shifted", L, '''"$nt" "$JFIRST" "$JMAIN" "$JREP" <<< "$st"''', '''"$nt" "$JMAIN" "$JFIRST" "$JREP" <<< "$st"''')
# login: the job
mut("login-ll5d-job-name", L, '  SRARGS=(ll5d-rerun "$PSHA"); JN=${J}_l5r', '  SRARGS=(ll5d-rerun "$PSHA"); JN=${J}_ll5d')
mut("login-ll5d-sbatch-args", L, '  SRARGS=(ll5d-rerun "$PSHA"); JN=${J}_l5r', '  SRARGS=(ll5d-rerun); JN=${J}_l5r')
mut("login-ll5d-publish", L, 'publish "SUBMITTED ll5d-rerun=$vj PW=$PW VDIR=$VDIR"', 'publish "SUBMITTED verify=$vj PW=$PW VDIR=$VDIR"')
# sbatch
mut("sbatch-plan-hex-dropped", S, '  [[ $PSHA =~ ^[0-9a-f]{64}$ ]] || stop "the plan sha256', '  true || stop "the plan sha256')
mut("sbatch-set-any", S, '  [ "$CLS" = rerun ] || stop "ll5d-rerun', '  true || stop "ll5d-rerun')
mut("sbatch-guard-args", S, '  GARGS=(--mode ll5d-rerun --expect-plan-sha256 "$PSHA")', '  GARGS=(--mode ll5d-rerun)')
mut("sbatch-pw-any", S, '  [[ $PW =~ ^/pscratch/sd/j/josephrb/ensemble-ll5d-rerun-[0-9]{8}T[0-9]{6}Z$ ]] || stop',
    '  [[ $PW == /pscratch/sd/j/josephrb/ensemble-ll5d-rerun-* ]] || stop')
mut("sbatch-pw-check-arrays-a-for-ll5d", S, 'if [ "$GMODE" = ll5d-rerun ]; then\n  [[ $PW =~',
    'if [ "$GMODE" = never ]; then\n  [[ $PW =~')
mut("sbatch-count-any", S, 'elif [ "$#" -eq 6 ] && [ "$GMODE" = ll5d-rerun ]; then', 'elif [ "$GMODE" = ll5d-rerun ]; then')
# connect
mut("connect-count-any", C, '          [ "$#" -eq 6 ] || { [ "$#" -eq 7 ] && [ "$7" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> ll5d-rerun',
    '          [ "$#" -ge 6 ] || { echo "REFUSED: usage: <sha> <token> ll5d-rerun')
mut("connect-pw-any", C, '          [[ "$PWN" =~ ^ensemble-ll5d-rerun-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production LL5D',
    '          true || { echo "REFUSED: not a production LL5D')
mut("connect-plan-hex-dropped", C, '          [[ "$PSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the plan sha256', '          true || { echo "REFUSED: the plan sha256')
mut("connect-rcmd-set", C, "bash -s $M ll5d-rerun rerun $PWN $PSHA\"", "bash -s $M ll5d-rerun $PWN $PSHA\"")
mut("connect-fetch-ll5d-any", C, '^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*|ll5d-rerun)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production arrays-a or',
    '^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*|ll5d-[a-z]+)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production arrays-a or')
mut("connect-fetch-ll5d-refused", C, '^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*|ll5d-rerun)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production arrays-a or',
    '^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*)-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production arrays-a or')
# fetch
mut("fetch-ll5d-any", FETCH, '[[ $2 =~ ^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*|ll5d-rerun)-[0-9]{8}T[0-9]{6}Z$ ]]',
    '[[ $2 =~ ^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*|ll5d-[a-z-]+)-[0-9]{8}T[0-9]{6}Z$ ]]')
mut("fetch-ll5d-refused", FETCH, '[[ $2 =~ ^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*|ll5d-rerun)-[0-9]{8}T[0-9]{6}Z$ ]]',
    '[[ $2 =~ ^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*)-[0-9]{8}T[0-9]{6}Z$ ]]')
mut("fetch-class-json-dropped", FETCH, ' "$VDIR"/out/ll5d/ll5d-class.json \\', " \\")
mut("fetch-class-files-dropped", FETCH, '         "$VDIR"/out/ll5d/{toys,null-roles,extras}/{class-verify.json,class-manifest.tsv,class-repeats.tsv}; do',
    "         ; do")

if __name__ == "__main__":
    sys.exit(base.main())
