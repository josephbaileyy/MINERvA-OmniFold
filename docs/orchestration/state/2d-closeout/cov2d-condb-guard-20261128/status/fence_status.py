"""Fence for cov2d_status.sh (the STATUS-ONLY launcher): its remote script reads no file, writes no file and runs only
read-only scheduler queries; its one connect uses no control socket.

Usage: fence_status.py LAUNCHER [--plants]
  Prints the checks and RESULT: CLEAR (exit 0) or RESULT: STOP (exit 1). With --plants it also mutates the launcher in
  memory with each planted violation and requires every plant to STOP (RESULT: ALL PLANTS TRIPPED, exit 0).
Checks on REMOTE_SCRIPT (the single-quoted block the launcher sends to bash -s):
  - every command word is one of: set echo hostname date sacct squeue sacctmgr if then fi [ (and nothing else);
  - sacctmgr only as `sacctmgr -P show qos`; squeue only with --me; sacct only with -X -P -j "$1";
  - no input redirect (<), no output redirect other than 2>&1, no source/., no eval/exec, no backticks, no path (/),
    and $( ) only around hostname and date -u;
  - the launcher has exactly one /usr/bin/ssh line, with -o ControlPath=none, to saul.nersc.gov, and cov2d_ssh_gate.py
    is CLEAR on it.
"""
import os
import re
import subprocess
import sys

ALLOWED = {"set", "echo", "hostname", "date", "sacct", "squeue", "sacctmgr", "if", "then", "fi", "["}
HERE = os.path.dirname(os.path.abspath(__file__))


def remote_script(text):
    m = re.findall(r"^REMOTE_SCRIPT='(.*?)'$", text, re.S | re.M)
    return m[0] if len(m) == 1 else None


def check(text, gate_path):
    out, ok = [], True
    rs = remote_script(text)
    if rs is None:
        return False, ["REMOTE_SCRIPT: not exactly one single-quoted block"]
    out.append("REMOTE_SCRIPT: %d lines" % len(rs.splitlines()))
    # strip the double-quoted strings' literal text but keep $( ) inside them; then split commands at ; and newlines
    subs = re.findall(r"\$\(([^)]*)\)", rs)
    bad_subs = [s for s in subs if s.strip() not in ("hostname", "date -u +%FT%TZ")]
    if bad_subs:
        ok = False; out.append("command substitution other than hostname/date: %r" % bad_subs)
    lit = re.sub(r'"[^"]*"', '""', rs)
    for pat, why in ((r"<", "an input redirect"), (r"`", "a backtick"), (r"\beval\b|\bexec\b", "eval/exec"),
                     (r"(^|[;\s])(source|\.)\s", "source/."), (r"/", "a path")):
        if re.search(pat, lit):
            ok = False; out.append("found %s" % why)
    for r in re.findall(r"\d*>&?[^\s;]*", lit):
        if r != "2>&1":
            ok = False; out.append("an output redirect other than 2>&1: %r" % r)
    cmds = []
    for seg in re.split(r"[;\n]|\bthen\b", lit):
        w = seg.split()
        if w:
            cmds.append(w)
    for w in cmds:
        if w[0] not in ALLOWED:
            ok = False; out.append("command not allowed: %r" % " ".join(w))
    full = [c for c in re.split(r"[;\n]", rs) if c.strip()]
    for c in full:
        w = c.split()
        if w[0] == "sacctmgr" and w[:4] != ["sacctmgr", "-P", "show", "qos"]:
            ok = False; out.append("sacctmgr other than -P show qos: %r" % c.strip())
        if w[0] == "squeue" and "--me" not in w:
            ok = False; out.append("squeue without --me: %r" % c.strip())
        if w[0] == "sacct" and w[:5] != ["sacct", "-X", "-P", "-j", '"$1"']:
            ok = False; out.append("sacct other than -X -P -j \"$1\": %r" % c.strip())
        if w[0] == "if" and "sacctmgr" in c and not c.strip().startswith('if [ "$2" = 1 ]; then echo "== sacctmgr show qos"; sacctmgr -P show qos 2>&1'):
            ok = False; out.append("the --qos branch is not the planned one")
    out.append("commands: %s" % " ".join(sorted({w[0] for w in cmds})))
    ssh = [l for l in text.splitlines() if "/usr/bin/ssh" in l and not l.lstrip().startswith("#")]
    if len(ssh) != 1 or "-o ControlPath=none" not in ssh[0]:
        ok = False; out.append("not exactly one /usr/bin/ssh line with -o ControlPath=none")
    if "saul.nersc.gov bash -s" not in text:
        ok = False; out.append("the connect is not saul.nersc.gov bash -s")
    tmp = os.path.join(HERE, ".fence-status-probe.sh")
    with open(tmp, "w") as fh:
        fh.write(text)
    try:
        g = subprocess.run([sys.executable, "-I", gate_path, tmp], capture_output=True, text=True)
    finally:
        os.remove(tmp)
    if g.returncode != 0:
        ok = False; out.append("ssh gate: " + (g.stdout.strip().splitlines() or ["?"])[-1])
    else:
        out.append("ssh gate CLEAR")
    return ok, out


PLANTS = [
    ("cat a CFS file", 'echo "== end"\'', 'cat /global/cfs/cdirs/m3246/x 2>&1\necho "== end"\''),
    ("ls pscratch", 'echo "== end"\'', 'ls -l 2>&1\necho "== end"\''),
    ("an output redirect to a file", 'echo "== end"\'', 'echo x > out.txt\necho "== end"\''),
    ("an input redirect", 'echo "== end"\'', 'read x < file\necho "== end"\''),
    ("source a file", 'echo "== end"\'', '. ./x\necho "== end"\''),
    ("sbatch", 'echo "== end"\'', 'sbatch x.sh 2>&1\necho "== end"\''),
    ("scontrol", 'echo "== end"\'', 'scontrol show job "$1" 2>&1\necho "== end"\''),
    ("eval", 'echo "== end"\'', 'eval "$3"\necho "== end"\''),
    ("a command substitution reading a file", 'utc=$(date -u +%FT%TZ)', 'utc=$(cat x)'),
    ("squeue for every user", 'squeue --me -o', 'squeue -a -o'),
    ("sacctmgr modify", 'sacctmgr -P show qos 2>&1', 'sacctmgr -i modify qos x set MaxWall=1 2>&1'),
    ("sacct over all users", 'sacct -X -P -j "$1"', 'sacct -X -P -a'),
    ("ControlPath not none", '/usr/bin/ssh -o ControlPath=none', '/usr/bin/ssh -o ControlPath=auto'),
    ("a second ssh line", '  /usr/bin/ssh -o ControlPath=none', '  /usr/bin/ssh saul.nersc.gov true\n  /usr/bin/ssh -o ControlPath=none'),
    ("a backtick", 'echo "== end"\'', '`id`\necho "== end"\''),
]


def main(argv):
    if len(argv) not in (2, 3) or (len(argv) == 3 and argv[2] != "--plants"):
        print(__doc__); return 2
    text = open(argv[1]).read()
    gate = os.environ.get("COV2D_SSH_GATE", os.path.join(HERE, "cov2d_ssh_gate.py"))
    ok, out = check(text, gate)
    print("fence_status: %s" % argv[1])
    for l in out:
        print("  " + l)
    print("RESULT: CLEAR" if ok else "RESULT: STOP")
    if len(argv) == 2:
        return 0 if ok else 1
    if not ok:
        print("baseline not CLEAR: plants not run"); return 1
    missed = 0
    for name, old, new in PLANTS:
        if text.count(old) != 1:
            print("PLANT ERROR %s: anchor occurs %d times" % (name, text.count(old))); missed += 1; continue
        pok, _ = check(text.replace(old, new), gate)
        print("%s %s" % ("tripped" if not pok else "MISSED ", name))
        missed += pok
    print("plants: %d | missed or errors: %d" % (len(PLANTS), missed))
    print("RESULT: ALL PLANTS TRIPPED" if missed == 0 else "RESULT: A PLANT WAS MISSED")
    return 0 if missed == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
