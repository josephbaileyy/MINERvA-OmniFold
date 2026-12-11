"""Mutants for the fs4 stage package: each is applied to a COPY of the package dir; the test must fail on each."""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
REPO, COMMIT, PY = sys.argv[1], sys.argv[2], sys.argv[3]
S, DR = "stage_nullsF_login.py", "fs4_stage_connect.sh"
M = [
 ("flags drops O_NOATIME", S, "return os.O_RDONLY | na | os.O_NOFOLLOW", "return os.O_RDONLY | os.O_NOFOLLOW"),
 ("no python check", S, "    if tuple(sys.version_info[:3]) != PY_WANT:\n", "    if False:\n"),
 ("namespace any name", S, 're.fullmatch(r"fs4-stage-[0-9]{8}", name)', 're.fullmatch(r".*", name)'),
 ("namespace no realpath", S, "and real == ROOTS[0] + \"/\" + name", "and True"),
 ("pass1 no size check", S, "if not st.S_ISREG(s.st_mode) or s.st_size != size:\n            end(9, \"%s/%s: mode", "if not st.S_ISREG(s.st_mode):\n            end(9, \"%s/%s: mode"),
 ("resume trusts a final", S, "            if got != sha:\n                end(1, \"%s exists", "            if False:\n                end(1, \"%s exists"),
 ("no final-dir listing check", S, "    if names != sorted(b[0] for b in NULLSF):", "    if False:"),
 ("table sha changed", S, "124e726163b38d24735bacfc67e2d88bec1e47634dc5d294f6460fe4223efb8b", "124e726163b38d24735bacfc67e2d88bec1e47634dc5d294f6460fe4223efb8c"),
 ("atime check dropped", S, "            if after.st_atime_ns != before.st_atime_ns:", "            if False:"),
 ("unguarded unlink", S, "        guarded_unlink(part, made)\n        copied += 1", "        os.unlink(part)\n        copied += 1"),
 ("driver no sha check", DR, '[ "$got" = "$SCRIPT_SHA" ] ||', 'true ||'),
 ("driver no DONE check", DR, '[[ $last == "FS4-STAGE-NULLSF DONE files=4 bytes=157927 "* ]] ||', 'true ||'),
 ("driver token family", DR, "^ACK-COV2D-FS4STAGE-", "^ACK-COV2D-"),
 ("driver no OUTDIR check", DR, '[ ! -e "$OUTDIR" ] ||', 'true ||'),
 ("driver sends the original", DR, '"$RCMD" < "$SNAP/s.py"', '"$RCMD" < "$SCRIPT"'),
]
base = os.environ["T_BASE"]
res = []
for name, f, a, b in M:
    d = tempfile.mkdtemp(dir=base)
    for x in (S, DR, "test_stage_nullsF.py"):
        shutil.copy(os.path.join(HERE, x), d)
    p = os.path.join(d, f); t = open(p).read()
    assert t.count(a) == 1, name
    open(p, "w").write(t.replace(a, b))
    if f == DR or name == "unguarded unlink":
        pass
    # the driver pins the script path and sha: point the copy at the copy
    dp = os.path.join(d, DR); dt = open(dp).read()
    dt = dt.replace("SCRIPT=" + os.path.join(HERE, S), "SCRIPT=" + os.path.join(d, S))
    import hashlib, re
    if f == S and name != "driver no sha check":
        dt = re.sub(r"(?m)^SCRIPT_SHA=.*$", "SCRIPT_SHA=" + hashlib.sha256(open(os.path.join(d, S), "rb").read()).hexdigest(), dt)
    open(dp, "w").write(dt)
    tp = os.path.join(d, "test_stage_nullsF.py"); tt = open(tp).read()
    open(tp, "w").write(tt)
    r = subprocess.run([PY, "-I", tp, REPO, COMMIT], capture_output=True, text=True, env=dict(os.environ))
    v = "KILLED" if r.returncode != 0 else "SURVIVED"
    res.append((v, name)); print(v, name, flush=True)
    shutil.rmtree(d)
print("SUMMARY: %d mutants, %d killed, %d survived" % (len(res), sum(v == "KILLED" for v, _ in res), sum(v == "SURVIVED" for v, _ in res)))
