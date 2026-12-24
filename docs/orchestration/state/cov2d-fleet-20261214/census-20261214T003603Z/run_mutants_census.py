#!/usr/bin/env python3
# run_mutants_census.py (the local-wall gate is not mutated: EQUIVALENT, the wall kill makes the connect rc 143, caught by the
# ssh rc gate; it stays as belt-and-braces): each mutant removes or weakens ONE gate of cov2d_census.sh (in a temp copy); the test must FAIL.
import os, subprocess, sys, tempfile, shutil
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, "cov2d_census.sh")).read()
M = [
 ("ssh rc gate", '[ "$rc" = 0 ] || fail "connect rc $rc"', ':'),
 ("header user", 'user=josephrb$\' "$OUT")" = 1 ]', 'user=[a-z]*$\' "$OUT")" = 1 ]'),
 ("one census line", '[ "$(/usr/bin/grep -c \'^census \' "$OUT")" = 1 ] || fail "more than one census line"', ':'),
 ("section order", '==\\ end$ ]] || fail', '==\\ end ]] || fail'),
 ("query rc gate", "/usr/bin/grep '^== rc ' \"$OUT\" | /usr/bin/grep -qvx '== rc 0' && fail \"a query exited non-zero\"", ':'),
 ("squeue header exact", '[ "$(printf \'%s\\n\' "$sq" | head -n 1)" = "$SQ_HDR" ] || fail', ': || fail'),
 ("sacct header exact", '[ "$(printf \'%s\\n\' "$sa" | head -n 1)" = "$SA_HDR" ] || fail', ': || fail'),
 ("sacct row shape", "NF != 10 ||", "NF < 2 ||"),
 ("squeue rows ignored", 'if [ "$n_sq" = 0 ] && [ "$n_live_sa" = 0 ]', 'if [ "$n_live_sa" = 0 ]'),
 ("RUNNING terminal", "^(COMPLETED|FAILED", "^(RUNNING|PENDING|REQUEUED|WEIRD|COMPLETED|FAILED"),
 ("window lock gate", '{ [ -e "$LOCK" ] || [ -L "$LOCK" ]; } && die', '{ [ -L "$LOCK" ]; } && die'),
 ("dangling lock", '{ [ -e "$LOCK" ] || [ -L "$LOCK" ]; } && die', '{ [ -e "$LOCK" ]; } && die'),
 ("test vars w/o test", '&& die "test variables set without COV2D_TEST=1"', '&& :'),
]
killed = 0
for name, a, b in M:
    assert src.count(a) == 1, (name, src.count(a))
    d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
    try:
        p = os.path.join(d, "cov2d_census.sh"); open(p, "w").write(src.replace(a, b))
        r = subprocess.run(["bash", os.path.join(here, "test_cov2d_census.sh"), p], capture_output=True, text=True)
        k = r.returncode != 0
        killed += k
        print(("KILLED  " if k else "SURVIVED"), name, "|", [l for l in r.stdout.splitlines() if l.startswith("FAIL")][:2])
    finally:
        shutil.rmtree(d)
print("MUTANTS killed=%d/%d" % (killed, len(M)))
sys.exit(0 if killed == len(M) else 1)
