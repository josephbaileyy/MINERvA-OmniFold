"""Plants for fence_stage_nullsF.py: each defect, in a copy of the package, must give RESULT: NOT CLEAR (rc 3)."""
import hashlib, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
REPO, M = sys.argv[1], sys.argv[2]
S, DR = "stage_nullsF_login.py", "fs4_stage_connect.sh"
P = [
 ("table sha changed (pin follows)", S, "d8f52112b010e5adb6a56fa4aa3629b4c98ab62a1cea3b4190af77c3ac33491b", "d8f52112b010e5adb6a56fa4aa3629b4c98ab62a1cea3b4190af77c3ac33491c", True),
 ("table size changed (pin follows)", S, '"rho-nuwro_cv-F.npz",42605', '"rho-nuwro_cv-F.npz",42606', True),
 ("S under the s5p forbid root", S, 'S = "/pscratch/sd/j/josephrb/fs4-stage-20261210"', 'S = "/pscratch/sd/j/josephrb/s5p-20260926/fs4-stage-20261210"', True),
 ("S in another namespace", S, 'S = "/pscratch/sd/j/josephrb/fs4-stage-20261210"', 'S = "/pscratch/sd/j/josephrb/fs4-20261210"', True),
 ("SRC is the protected bank_detector", S, 'SRC = "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF"', 'SRC = "/pscratch/sd/j/josephrb/s5p-20260926/bank_detector"', True),
 ("driver pin stale", S, "# --- end of the block", "# --- end of the block ", False),
 ("an extra delete", S, "    os.unlink(path)\n", "    os.unlink(path)\n    os.remove(path + '.x')\n", True),
 ("no O_NOATIME", S, "return os.O_RDONLY | na | os.O_NOFOLLOW", "return os.O_RDONLY | os.O_NOFOLLOW", True),
 ("remote command changed", DR, "nice -n 19 /usr/bin/python3 -I -B -S -'", "nice -n 19 python3 -I -B -S -'", False),
 ("driver sends the original", DR, '"$RCMD" < "$SNAP/s.py"', '"$RCMD" < "$SCRIPT"', False),
 ("subprocess added", S, "import errno, hashlib", "import subprocess, errno, hashlib", True),
]
n_ok = 0
for name, f, a, b, repin in P:
    d = tempfile.mkdtemp(dir=os.environ["T_BASE"])
    for x in (S, DR, "test_stage_nullsF.py", "mutants_stage_nullsF.py"):
        shutil.copy(os.path.join(HERE, x), d)
    p = os.path.join(d, f); t = open(p).read(); assert t.count(a) == 1, name
    open(p, "w").write(t.replace(a, b))
    if repin:
        dp = os.path.join(d, DR); dt = open(dp).read()
        dt = re.sub(r"(?m)^SCRIPT_SHA=.*$", "SCRIPT_SHA=" + hashlib.sha256(open(os.path.join(d, S), "rb").read()).hexdigest(), dt)
        open(dp, "w").write(dt)
    r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "fence_stage_nullsF.py"), REPO, M, d], capture_output=True, text=True)
    last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()[-200:]
    ok = r.returncode == 3 and last.startswith("RESULT: NOT CLEAR")
    n_ok += ok
    print("%s %-40s %s | %s" % ("CAUGHT" if ok else "MISSED", name, last, [l for l in r.stdout.splitlines() if l.startswith("FAIL")][:2]))
    shutil.rmtree(d)
print("PLANTS: %d/%d caught" % (n_ok, len(P)))
sys.exit(0 if n_ok == len(P) else 1)
