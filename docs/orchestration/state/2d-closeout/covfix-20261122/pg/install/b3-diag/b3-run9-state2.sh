#!/bin/bash
# A read-only look at B3 run 9's replay dir on NERSC after its ssh session dropped (no verdict): the director's ruling
# (a2), after b3-run9-state.sh (7fe0be22) found no replay-20261201T1738??Z dir. Same reads; the director's three changes:
# ps runs first and unconditionally; every replay-* name under covfix-pg is printed with its lstat mtime, even on a
# refusal; then the gate: the reads happen only if exactly one replay-* dir has an mtime in [17:38:07Z, 20:38:48Z]
# (run 9's launch to its client's disconnect). No argument. In order it prints:
#  - the host it landed on;
#  - `ps -u josephrb -o pid,etime,args`, and a LIVE line for each process outside this session whose args name a
#    replay-20261201 dir, pg_replay.sh, pg_generate.sh, run_gevgen, gevgen, gntpc, strace or `python3.11 -I -S -B -`,
#    then the verdict;
#  - every replay-* name under covfix-pg with its type and lstat mtime, and the gate's result;
#  then, past the gate only:
#  - the dir's tree: each entry's relative path, type, size and mtime, from lstat only (no file is opened);
#  - run/replay.json and run/deleted.json whole, if present (read O_NOATIME|O_NOFOLLOW, regular files, 64 MiB cap);
#  - the [replay] lines of driver.log, the last 40 (the filter the runner's own receipt uses; same read rules);
#  - an lstat of each public-seed event, status and coverage-log file the trap deletes (the runner's leftovers() rule),
#    present or absent; none is opened;
# It kills, deletes and writes nothing on NERSC. The output stays on the laptop beside this script. Then the laptop
# compares the login banner's node with run 9's (x3114c0s17b0n0) and says whether the ps was same-node.
set -u
OUT="$(dirname "$0")/b3-run9-state2.out"
RUN9_NODE=x3114c0s17b0n0
[ $# -eq 0 ] || { echo "usage: $0   (no arguments)"; exit 2; }
[ -e "$OUT" ] && { echo "refusing: $OUT exists"; exit 5; }
H="$HOME"
/usr/bin/ssh -F /dev/null -o BatchMode=yes -o User=josephrb -o IdentitiesOnly=yes \
  -o IdentityFile="$H/.ssh/nersc" -o CertificateFile="$H/.ssh/nersc-cert.pub" \
  -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$H/.ssh/known_hosts" \
  -o ForwardAgent=no -o ForwardX11=no -o ClearAllForwardings=yes -o PermitLocalCommand=no \
  -o ControlMaster=no -o ControlPath=none -o ConnectTimeout=30 saul.nersc.gov \
  "env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3.11 -I -S -B -" > "$OUT" 2>&1 <<'REMOTE'
import hashlib, os, re, socket, stat, subprocess, time
PARENT = "/pscratch/sd/j/josephrb/covfix-pg"
CAP = 64 << 20
MAX_ENTRIES = 20000
print("host", socket.gethostname())

def kind(m):
    return ("dir" if stat.S_ISDIR(m) else "file" if stat.S_ISREG(m) else "link" if stat.S_ISLNK(m) else "other")

def when(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))

def read(p):
    st = os.lstat(p)
    if not stat.S_ISREG(st.st_mode):
        raise SystemExit(f"{p} is not a regular file")
    if st.st_size > CAP:
        raise SystemExit(f"{p} is {st.st_size} bytes, above the 64 MiB cap")
    fd = os.open(p, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
    try:
        chunks, n = [], 0
        while True:
            c = os.read(fd, 1 << 20)
            if not c:
                return b"".join(chunks)
            n += len(c)
            if n > CAP:
                raise SystemExit(f"{p} grew above the 64 MiB cap while read")
            chunks.append(c)
    finally:
        os.close(fd)

print("== ps -u josephrb -o pid,etime,args")
PS = next((x for x in ("/usr/bin/ps", "/bin/ps") if os.path.isfile(x)), None)
if PS is None:
    raise SystemExit("no ps at /usr/bin/ps or /bin/ps")
ps = subprocess.run([PS, "-u", "josephrb", "-o", "pid,etime,args"], stdin=subprocess.DEVNULL,
                    capture_output=True, text=True)
print(ps.stdout.rstrip())
if ps.stderr.strip():
    print("   ps stderr:", ps.stderr.strip())
print("   ps rc", ps.returncode)
mine = os.getsid(0)
marks = ("replay-20261201", "pg_replay.sh", "pg_generate.sh", "run_gevgen", "gevgen", "gntpc", "strace", "python3.11 -I -S -B -")
live = []
for ln in ps.stdout.splitlines()[1:]:
    f = ln.split(None, 2)
    if len(f) < 3 or not f[0].isdigit():
        continue
    try:
        if os.getsid(int(f[0])) == mine:
            continue
    except ProcessLookupError:
        continue
    if any(m in f[2] for m in marks):
        live.append(ln)
for ln in live:
    print("   LIVE", ln)
print("== ps verdict", "RUN-9 PROCESS ALIVE: STOP (no kill; report to the director)" if live else "no run-9 process alive")
LO, HI = 1796146687, 1796157528   # 2026-12-01T17:38:07Z (run 9's launch) and 20:38:48Z (its client's disconnect)
print("== replay-* names under", PARENT, "(lstat mtime)")
cands = []
for n in sorted(os.listdir(PARENT)):
    if not n.startswith("replay-"):
        continue
    st = os.lstat(os.path.join(PARENT, n))
    inw = stat.S_ISDIR(st.st_mode) and LO <= st.st_mtime <= HI
    print(f"   {kind(st.st_mode):5} {when(st.st_mtime)} {'IN-WINDOW ' if inw else ''}{n}")
    if inw:
        cands.append(n)
print("== in window [2026-12-01T17:38:07Z, 2026-12-01T20:38:48Z]:", cands)
if len(cands) != 1:
    raise SystemExit(f"refusing: {len(cands)} replay-* dirs have an mtime in the window; nothing read")
W = os.path.join(PARENT, cands[0])
RUN = os.path.join(W, "run")

print("== tree", W)
count = 0
stack = [""]
while stack:
    rel = stack.pop()
    full = os.path.join(W, rel) if rel else W
    for n in sorted(os.listdir(full)):
        r = os.path.join(rel, n) if rel else n
        st = os.lstat(os.path.join(W, r))
        count += 1
        if count > MAX_ENTRIES:
            raise SystemExit(f"more than {MAX_ENTRIES} entries; stopped listing")
        print(f"   {kind(st.st_mode):5} {st.st_size:>12} {when(st.st_mtime)} {r}")
        if stat.S_ISDIR(st.st_mode):
            stack.append(r)
print("   entries", count)

for name, p in (("replay.json", os.path.join(RUN, "replay.json")), ("deleted.json", os.path.join(RUN, "deleted.json"))):
    print("==", name, p)
    try:
        os.lstat(p)
    except FileNotFoundError:
        print("   absent")
        continue
    data = read(p)
    print("   bytes", len(data), "sha256", hashlib.sha256(data).hexdigest())
    print("-- begin")
    print(data.decode("utf-8", "replace"))
    print("-- end")

p = os.path.join(W, "driver.log")
print("== driver.log [replay] lines, last 40", p)
try:
    os.lstat(p)
except FileNotFoundError:
    print("   absent")
else:
    data = read(p)
    print("   bytes", len(data), "sha256", hashlib.sha256(data).hexdigest())
    for ln in [x for x in data.decode("utf-8", "replace").splitlines() if x.startswith("[replay]")][-40:]:
        print("   " + ln)

print("== the trap's files (leftovers() rule), lstat only")
left = 0
for d in ("work/t0", "coverage/G21_11a_00_000", "coverage/G18_02a_00_000", "gst"):
    full = os.path.join(RUN, d)
    try:
        ns = sorted(os.listdir(full))
    except FileNotFoundError:
        print(f"   {d}/ absent")
        continue
    hits = [n for n in ns if n.endswith((".ghep.root", ".gst.root", ".status")) or n == "input-flux.root"
            or (d.startswith("coverage") and n in ("gevgen.log", "gevgen.err"))]
    print(f"   {d}/ {len(ns)} entries, {len(hits)} the trap deletes")
    for n in hits:
        st = os.lstat(os.path.join(full, n))
        left += 1
        print(f"   LEFT {kind(st.st_mode):5} {st.st_size:>12} {when(st.st_mtime)} {d}/{n}")
print("   left", left)

print("== end")
REMOTE
rc=$?
echo "# ssh rc $rc" >> "$OUT"
node=$(sed -nE 's/^Login connection to host ([A-Za-z0-9]+):$/\1/p' "$OUT" | head -1)
if [ "$node" = "$RUN9_NODE" ]; then
  echo "# same node as run 9: $node (same-node ps checked)" >> "$OUT"
else
  echo "# this session's node: ${node:-unknown}; run 9's node: $RUN9_NODE; same-node ps NOT checked" >> "$OUT"
fi
exit $rc
