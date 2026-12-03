#!/bin/bash
# A read-only, count-and-name-only fetch of every program B3 run 11's make-flux trace ran (RULINGS-A2.md, round 16,
# B3 run 11: the director's (i) of 2026-12-03), to confirm or refute the ldd chain behind "child-exit: process
# 1245298 exited 1" before any rule changes. From run/traces/makeflux.trace, per pid that ran an execve: each
# execve's path, its argv[0] basename (taken after the scrub), its argv[1] only when it starts with "-" (any other
# argv[1] is the token <arg>; no later argument is read), its return, and the pid's exit record. The pids that ran no
# execve are counted by exit record only. The ppid is not in the trace (the trace set has no clone or fork).
# Usage: b3-run11-execs.sh replay-<YYYYMMDD>T<HHMMSS>Z   (run 11's replay dir under covfix-pg, named in the GO)
# The path is the producer's: pg_replay.sh runs the flux mode with PG_TRACE_DIR="$R/traces" (R = the runner's
# --workdir <replay>/run), and run_gevgen_v3.sh's pg_trace writes "$PG_TRACE_DIR/makeflux.trace". On NERSC the trace
# is read O_NOATIME|O_NOFOLLOW, line by line, must be a regular file, and is refused above 256 MiB. Every printed
# string goes through b3-run11-reads.sh's scrub, unchanged, with cov2d's PROTECTED_SHA256 block copied verbatim:
# <protected>, <banned>, <relative>, with counts. The output is refused above 1 MiB. Nothing is written on NERSC.
set -u
OUT="$(dirname "$0")/b3-run11-execs.out"
[ $# -eq 1 ] && [[ "$1" =~ ^replay-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "usage: $0 replay-<YYYYMMDD>T<HHMMSS>Z"; exit 2; }
[ -e "$OUT" ] && { echo "refusing: $OUT exists"; exit 5; }
H="$HOME"
exec /usr/bin/ssh -F /dev/null -o BatchMode=yes -o User=josephrb -o IdentitiesOnly=yes \
  -o IdentityFile="$H/.ssh/nersc" -o CertificateFile="$H/.ssh/nersc-cert.pub" \
  -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$H/.ssh/known_hosts" \
  -o ForwardAgent=no -o ForwardX11=no -o ClearAllForwardings=yes -o PermitLocalCommand=no \
  -o ControlMaster=no -o ControlPath=none -o ConnectTimeout=30 saul.nersc.gov \
  "env -i PATH=/usr/bin:/bin LC_ALL=C REPLAY=$1 /usr/bin/python3.11 -I -S -B -" > "$OUT" 2>&1 <<'REMOTE'
import hashlib, json, os, re, socket, stat
REPLAY = os.environ["REPLAY"]
if not re.fullmatch(r"replay-\d{8}T\d{6}Z", REPLAY):
    raise SystemExit("bad replay name")
P = "/pscratch/sd/j/josephrb/covfix-pg/" + REPLAY + "/run/traces/makeflux.trace"
CAP_IN = 256 << 20
CAP_OUT = 1 << 20
PROTECTED_SHA256 = frozenset("""
08084f37adfceff26be24260bd92b2d41e057895398039808bdeacb108631651
8963487ccf599807e45eaa7a872eb5a97831ec020101e2c0e37a04b426983694
ee1e2c026a2f1e44d7a95518dacfc17ce939030763ba601f496bfc94e5e237d4
f1a99d69bf925b54dfd66d631bc2de1175055555652de3aa7ec970b7fafd9417
a04036e7c0455420afabbce80808405fb114f9bf9a44de63c311fbca365bb724
07b62e32758d3e7093cf8af299d82ba3653e222126c109198760af322a4e73a5
0fc9b97107b598fbdc41fe039788056c575b953b6db150f4f3e97b8889b93c0f
055f56a044a4856f8704149b0c55a7347bfd8e26429caaadfcd21b069ff69d9d
0a36e0480a132e841c763cbdc7f2bf5b48aaddb6ff526bc1401c26478c593511
25ecd170db2d7f9af7b511af57ef10a2eb269cd21bf449a067cac5592ea66153
9ac27012c27dee4f6aac634bc057b9fe02e4e74869a391a5acfeca17a10bcdba
b3f1b6648d30336b879173c3eaa265deb3747f6ee622eb9c89537adae06e5aa8
0011d0857beb036b786446c85c69ced4f4d73362ac0f99c9794eb1efe2d0425e
5142f6f9ceddeca7cb9951648f0bd88f5e58a4e0e85ea57afc43e65f05236a16
81065f6498b148d88ffb28374f9627ca98e8b73c617102575eec93ff9348a072
5eed43cafe9dfe8c059672394b6f92b283fa82bc38eb635f2b427e976a7addb3
0fc1aa8ff65f1f773ceb537dee56a4f5def14bf77257b8c2ecf3aeca52d65e82
0324b23aee2ad9278b6f6813d977ed18d66bee0efad2a8453ca54c395de2f9bb
0348d7faedfb3004629bc8a7ce97910257d4dc95bb96e686d7f3a150aee0478b
3db1ec196da27717a51a8817647b8cf81441f5dce58a9e726530992ac5e5292e
eb582ea191a91b89141e6d6ef5050975d828994051f20921b04737753644dd2e
5b4bbbf8bcad303d65201a6148f6d854772952c5e5be1ac8763a4a4e8e14ea0c
83f83201b85fd9857002865654b7c92ecffc3bc4cde693d88b2873c5e3678fbd
a44fcafcb236f63ebe6e9dce3127378855585ecca6b7dda59cb616c81ab26751
5840a940a5ad725062ceac66ee7e970d0aaddf44f7a8837f23b2261e8d7eb9c3
b0cb9cc811406af37da1b998b8d65e13d377355f4318fbbac7dcf9d6e918f8e7
9ce6fa543250cf80e80c4982ab49bdcfa9c1d89ccbc2ca3d77d94e7cb233128a
7208f82e666645cce463ddbe1bc13dee79fe8801eb79bca6f0c280efbe0412f9
c8c0a828672a16418f8f18ccac72b1b1363df354661617b4af62dfa911446ea3
ed5ad6ddfea6740286e80604ecd52b622a5393a3d969617f086bcc2dcbc0a4cb
1116fba9de044d733bcbb421e7aea9e3514f4f8555e358d5953668d10c39a825
c3616c8bd997c61dd8966be9e90ff957d1aca171dea07d82908fdb079dfb2c24
a390adbf6a6e41d68d5a5246ebdda55307db9bfa34aa16256d209107904467b7
1b3d005b6af647a7d35f4d251c92060b21c2ef3eb927a7f4f644d6dd4c50f1e1
e15dea8f0929de16d2ab562107478372fa121ca298f422b783720a4a40093d34
c159e530b8f71c9359cd6cf419305b0e7bba57a80f165d14bb86d1b81d05abc2
9be18ee95d280bbc0cd1a23285ae0ce1896101fa9cbca3564e721c4fdc28753e
efdae9f1e1528bc1c7f9823389f538638aea1d5b5ecb44bccbbfaf7b01fa380b
73e2ebf95efc42d8fe930bd4c8483d604ee475fe9487c6c3a850b5caf4624710
""".split())
BANNED = re.compile(r"cov2d|/t2a|regrade|g2r|ibu-coverage-[pf]-|COVFIX-DECLARATION\.md|covfix-20261122/reads/|"
                    r"receipts-f1/run/cluster/logs|ptmc|center2d|q_205|production_cov|ibucov", re.I)
TOKEN = re.compile(r"(?:^|(?<=[\s\"'`=(\[{:,;|<>]))/[^\s\"'`)\]},;|<>]*")
RELATIVE = re.compile(r"'([^'/\s][^'\s]*/[^'\s]*)'")
RUN = re.compile(r"[^\s\"'`)\]},;|<>]+")      # cov2d's fix: a path glued to any other character
if not PROTECTED_SHA256 or not all(re.fullmatch(r"[0-9a-f]{64}", h) for h in PROTECTED_SHA256):
    raise SystemExit("the protected digests are missing or malformed: nothing read")
counts = {"protected": 0, "banned": 0, "relative": 0}


def protected(p):
    q = os.path.normpath(p)
    while True:
        if hashlib.sha256(q.encode("utf-8", "surrogateescape")).hexdigest() in PROTECTED_SHA256:
            return True
        if q in ("/", ""):
            return False
        q = os.path.dirname(q)


def path_token(m):
    t = m.group(0)
    if protected(t):
        counts["protected"] += 1
        return "<protected>"
    if BANNED.search(t):
        counts["banned"] += 1
        return "<banned>"
    return t


def residual(m):                                # every "/" inside a run starts a candidate path
    r = m.group(0)
    if any(ch == "/" and protected(r[i:]) for i, ch in enumerate(r)):
        counts["protected"] += 1
        return "<protected>"
    return r


def relative(m):
    if BANNED.search(m.group(1)):
        counts["banned"] += 1
        return "'<banned>'"
    counts["relative"] += 1
    return "'<relative>'"


def scrub(v):
    if isinstance(v, str):
        if "/" in v and not v.startswith("/") and not re.search(r"\s", v):   # a bare relative name (a failed call's)
            if BANNED.search(v):
                counts["banned"] += 1
                return "<banned>"
            counts["relative"] += 1
            return "<relative>"
        v = TOKEN.sub(path_token, v)
        v = RUN.sub(residual, v)
        v = RELATIVE.sub(relative, v)
        if BANNED.search(v):
            counts["banned"] += 1
            return "<banned>"
        return v
    if isinstance(v, list):
        return [scrub(x) for x in v]
    if isinstance(v, dict):
        return {scrub(k): scrub(x) for k, x in v.items()}
    return v


EXEC = re.compile(r'^execve(?:at)?\((?:[^,]*, )?"((?:[^"\\]|\\.)*)", '      # the path, then argv[0] and argv[1]
                  r'\["((?:[^"\\]|\\.)*)"(?:\.\.\.)?(?:, "((?:[^"\\]|\\.)*)")?')
RET = re.compile(r"\) += (-?\d+)(?: [A-Z]+ \(.*\))?$")
print("host", socket.gethostname())
try:
    st = os.lstat(P)
except FileNotFoundError:
    print("== absent")
    raise SystemExit(0)
if not stat.S_ISREG(st.st_mode):
    raise SystemExit("not a regular file")
if st.st_size > CAP_IN:
    raise SystemExit(f"{st.st_size} bytes, above the 256 MiB cap")
fd = os.open(P, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
h, n_lines, execs, exits, pending = hashlib.sha256(), 0, {}, {}, {}
with os.fdopen(fd, "rb") as f:
    for raw in f:
        h.update(raw)
        n_lines += 1
        line = raw.decode("utf-8", "surrogateescape").rstrip("\n")
        pid, _, rest = line.partition(" ")
        if not pid.isdigit():
            continue
        m = EXEC.match(rest)
        if m:
            a1 = m.group(3)
            e = {"path": m.group(1), "argv0": m.group(2)}             # argv[0]'s basename only after the scrub
            if a1 is not None:
                e["argv1"] = a1 if a1.startswith("-") else "<arg>"
            r = RET.search(rest)
            if r:
                e["ret"] = int(r.group(1))
                execs.setdefault(pid, []).append(e)
            else:
                pending[pid] = e
            continue
        if rest.startswith("<... execve") and pid in pending:
            r = RET.search(rest)
            e = pending.pop(pid)
            e["ret"] = int(r.group(1)) if r else None
            execs.setdefault(pid, []).append(e)
            continue
        if rest.startswith("+++ "):
            exits.setdefault(pid, []).append(rest)
for pid, e in pending.items():
    e["ret"] = None
    execs.setdefault(pid, []).append(e)
others = {}
for pid, x in exits.items():
    if pid not in execs:
        for r in x:
            others[r] = others.get(r, 0) + 1
out = scrub({"ppid": "not in the trace (no clone or fork is traced)",
             "pids": [{"pid": int(p), "execve": execs[p], "exit": exits.get(p, [])} for p in sorted(execs, key=int)],
             "pids_without_execve_by_exit": others})
for p in out["pids"]:                      # a redacted argv[0] stays a token; any other keeps its basename only
    for e in p["execve"]:
        if not re.fullmatch(r"<(protected|banned|relative)>", e["argv0"]):
            e["argv0"] = os.path.basename(e["argv0"])
text = json.dumps(out, indent=1, sort_keys=True)
if len(text) > CAP_OUT:
    raise SystemExit("the output is above the 1 MiB cap: nothing printed")
print("== bytes", st.st_size, "lines", n_lines, "sha256", h.hexdigest(), "mtime", int(st.st_mtime))
print("== redacted", json.dumps(counts, sort_keys=True))
print("-- begin")
print(text)
print("-- end")
REMOTE
