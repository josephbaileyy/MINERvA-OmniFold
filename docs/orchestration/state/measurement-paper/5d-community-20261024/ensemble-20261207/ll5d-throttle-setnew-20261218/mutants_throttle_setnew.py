#!/usr/bin/env python3
"""Mutants of the set-new throttle pair (ens-build, 2026-12-18). Each mutant edits ONE copy of the launcher or the remote
script in a fresh 0700 directory under $HOME (never the checkout), re-pins SR_SHA when the remote script changes (so the
launcher's own pin cannot be what kills it), runs test_throttle_setnew.sh on the copies and must make it FAIL. The
baseline (no edit) must PASS first.
    python3 -I -B mutants_throttle_setnew.py    -> "MUTANTS: N killed, 0 survived", exit 0 only then."""
import hashlib, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
REAL = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
L, R, TST = "connect_throttle_setnew.sh", "ll5d_throttle_setnew.sh", "test_throttle_setnew.sh"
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
    ("L: drop the role from the remote command", L, 'bash -s $JOB $N $ROLE"', 'bash -s $JOB $N"'),
    ("L: no submit-out.txt", L, '> "$OUT/submit-out.txt"', '> /dev/null'),
    ("R: any job id", R, '[[ "$JOB" =~ ^[0-9]{8,9}$ ]] ||', 'true ||'),
    ("R: any role", R, 'case "$ROLE" in main|repeat) ;;', 'case "$ROLE" in *) ;;'),
    ("R: owner check always for main", R, 'NAME=ensll5d_new_$ROLE', 'NAME=ensll5d_new_main'),
    ("R: owner check skipped", R, '[ "$nrec" -ge 1 ] && [ "$nown" -eq "$nrec" ] \\', 'true \\'),
]
def run(edit=None):
    base = tempfile.mkdtemp(prefix=".thrm.", dir=os.environ["HOME"])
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
        env = dict(os.environ, THR_REAL_REPO=REAL)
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
