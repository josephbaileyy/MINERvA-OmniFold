#!/usr/bin/env python3
"""Mutants of the set-new hold/release pair (ens-build, 2026-12-18). Each mutant edits ONE copy of the launcher or the
remote script in a fresh 0700 directory under $HOME (never the checkout), re-pins SR_SHA when the remote script changes
(so the launcher's own pin cannot be what kills it), runs test_hold_setnew.sh on the copies and must make it FAIL. The
baseline (no edit) must PASS first. Derived from ../ll5d-throttle-setnew-20261218/mutants_throttle_setnew.py.
    python3 -I -B mutants_hold_setnew.py    -> "MUTANTS: N killed, 0 survived", exit 0 only then."""
import hashlib, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
REAL = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
L, R, TST = "connect_hold_setnew.sh", "ll5d_hold_setnew.sh", "test_hold_setnew.sh"
MUTANTS = [   # (name, file, old, new)
    ("L: skip the OUT sha check", L, '[ "$os" = "$OUTSHA" ] ||', 'true ||'),
    ("L: read the working file, not HEAD", L, 'git --no-replace-objects -C "$REPOROOT" cat-file blob "HEAD:$OUTP"; }', 'cat -- "$REPOROOT/$OUTP"; }'),
    ("L: skip the committed-file check", L, '[ "$ot" = blob ] ||', 'true ||'),
    ("L: any path for OUTREF", L, "OUTRE='^docs/", "OUTRE='^.*docs/"),
    ("L: any set's PW", L, "ensemble-ll5d-new-[0-9]{8}", "ensemble-ll5d-[a-z]+-[0-9]{8}"),
    ("L: unanchored SUBMITTED match (two lines pass)", L, "SUBRE='^SUBMITTED", "SUBRE='SUBMITTED"),
    ("L: SUBMITTED match not anchored at the end", L, "[0-9]{6}Z$'", "[0-9]{6}Z'"),
    ("L: accept the first job as main", L, 'if [ "$JOB" = "${BASH_REMATCH[2]}" ]; then ROLE=main', 'if [ "$JOB" = "${BASH_REMATCH[2]}" ] || [ "$JOB" = "${BASH_REMATCH[1]}" ]; then ROLE=main'),
    ("L: swap the roles", L, 'then ROLE=main\n', 'then ROLE=repeat\n'),
    ("L: drop the role from the remote command", L, 'bash -s $JOB $MODE $ROLE"', 'bash -s $JOB $ROLE"'),
    ("L: verb fixed to hold in the remote command", L, 'bash -s $JOB $MODE $ROLE"', 'bash -s $JOB hold $ROLE"'),
    ("L: a cancel verb accepted", L, '  hold|release) [ "$#" -eq 5 ]', '  hold|release|cancel) [ "$#" -eq 5 ]'),
    ("L: an extra argument accepted", L, '[ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; }', '[ "$#" -ge 5 ]'),
    ("L: no submit-out.txt", L, '> "$OUT/submit-out.txt"', '> /dev/null'),
    ("R: any job id", R, '[[ "$JOB" =~ ^[0-9]{8,9}$ ]] ||', 'true ||'),
    ("R: any verb", R, 'case "$VERB" in hold|release) ;;', 'case "$VERB" in *) ;;'),
    ("R: any role", R, 'case "$ROLE" in main|repeat) ;;', 'case "$ROLE" in *) ;;'),
    ("R: owner check always for main", R, 'NAME=ensll5d_new_$ROLE', 'NAME=ensll5d_new_main'),
    ("R: owner check skipped", R, '[ "$nrec" -ge 1 ] && [ "$nown" -eq "$nrec" ] \\', 'true \\'),
    ("R: owner check ignores the user", R, "| grep -c ' UserId=josephrb('", "| grep -c ."),
    ("R: no-record case passes the owner check", R, '[ "$nrec" -ge 1 ] && [ "$nown"', '[ "$nrec" -ge 0 ] && [ "$nown"'),
    ("R: unreadable job not caught at the read", R, """[ "$rc" -eq 0 ] || { printf '%s\\n' "$REC" | head -5; return 3; }""", 'true'),
    ("R: malformed record JobId not stopped", R, '[[ "$id" =~ ^[0-9]{8,9}$ ]] || { echo "STOP: a record', 'true || { echo "STOP: a record'),
    ("R: non-PENDING records targeted", R, '[ "$st" = PENDING ] || continue', 'true || continue'),
    ("R: hold names the already-held", R, 'if [ "$VERB" = hold ] && [ "$held" = no ]', 'if [ "$VERB" = hold ]'),
    ("R: release names the not-held", R, 'if [ "$VERB" = release ] && [ "$held" = yes ]', 'if [ "$VERB" = release ]'),
    ("R: held read from Priority only", R, 'held=no; { [ "$pr" = 0 ] || [ "$why" = JobHeldUser ]; } && held=yes', 'held=no; [ "$pr" = 0 ] && held=yes'),
    ("R: the array id named instead of each record's", R, 'scontrol "$VERB" "$id"; c=$?', 'scontrol "$VERB" "$JOB"; c=$?'),
    ("R: a failed call retried", R, '[ "$c" -eq 0 ] || { nfail=$((nfail + 1));', '[ "$c" -eq 0 ] || { scontrol "$VERB" "$id"; nfail=$((nfail + 1));'),
    ("R: no 30 s wait", R, 'sleep 30\n', '\n'),
    ("R: no squeue -r read-back", R, 'q=$(squeue --me -r -j "$JOB"', 'q=$(true'),
    ("R: final count over every record", R, '[ "$(field JobState "$r")" = PENDING ] || continue', 'true || continue'),
    ("R: hold judged without the read-back", R, '[ "$npend" -eq "$nheld" ] ||', 'true ||'),
    ("R: release judged without the read-back", R, '[ "$nheld" -eq 0 ] ||', 'true ||'),
]
def run(edit=None):
    base = tempfile.mkdtemp(prefix=".hldm.", dir=os.environ["HOME"])
    try:
        for f in (L, R, TST):
            shutil.copy2(os.path.join(HERE, f), os.path.join(base, f))
        if edit:
            _, f, old, new = edit
            p = os.path.join(base, f); t = open(p).read()
            if t.count(old) != 1:
                return "BAD-MUTANT"
            open(p, "w").write(t.replace(old, new))
            if f == R:
                pl = os.path.join(base, L); lt = open(pl).read()
                sha = hashlib.sha256(open(p, "rb").read()).hexdigest()
                lt2 = re.sub(r"^SR_SHA=[0-9a-f]{64}$", f"SR_SHA={sha}", lt, count=1, flags=re.M)
                assert lt2 != lt; open(pl, "w").write(lt2)
        env = dict(os.environ, HOLD_REAL_REPO=REAL)
        r = subprocess.run(["bash", os.path.join(base, TST)], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=600)
        last = (r.stdout.strip().splitlines() or ["(no output)"])[-1]
        return ("PASS" if r.returncode == 0 else "FAIL") + " :: " + last
    finally:
        shutil.rmtree(base, ignore_errors=True)
base = run()
print("BASELINE", base)
if not base.startswith("PASS"):
    sys.exit(2)
killed = survived = 0
for m in MUTANTS:
    res = run(m)
    k = res.startswith("FAIL")
    killed += k; survived += (not k)
    print(("KILLED  " if k else "SURVIVED"), m[0], "::", res)
print(f"MUTANTS: {killed} killed, {survived} survived")
sys.exit(0 if survived == 0 else 1)
