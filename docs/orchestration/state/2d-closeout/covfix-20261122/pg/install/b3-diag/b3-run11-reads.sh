#!/bin/bash
# A read-only, count-and-name-only fetch of B3 run 11's reads_check_makeflux.json (RULINGS-A2.md, round 16, B3 run 11:
# the director's ruling on the STOP), for round 17's list or code fix. Only that file: not the trace, not the log.
# Usage: b3-run11-reads.sh replay-<YYYYMMDD>T<HHMMSS>Z   (run 11's replay dir under covfix-pg, named in the GO)
# On NERSC the file is read O_NOATIME|O_NOFOLLOW, must be a regular file, and is refused above 1 MiB. Before anything
# is printed, the record must be a JSON object, and every string in it is filtered:
#   - each absolute path token whose own path or any ancestor's sha256 (of the path's UTF-8 bytes, no trailing slash)
#     is in PROTECTED_SHA256 (cov2d's protected paths, as digests only) becomes <protected>; so does any run of
#     non-delimiters with such a path starting at any of its "/" (a path glued to another character; cov2d's fix);
#   - each path token that matches BANNED (this lane's read ban, full-path, case-insensitive) becomes <banned>;
#   - each relative name of more than one component (unresolved by the check, or a failed call's) becomes <relative>.
# The counts of each kind of redaction are printed; nothing else about a redacted path is. Then the filtered record,
# its size and the sha256 of the original bytes. Nothing is written on NERSC. The output stays on the laptop.
set -u
OUT="$(dirname "$0")/b3-run11-reads.out"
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
P = "/pscratch/sd/j/josephrb/covfix-pg/" + REPLAY + "/reads_check_makeflux.json"
CAP = 1 << 20
PROTECTED_SHA256 = frozenset("""
__PROTECTED_SHA256__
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


print("host", socket.gethostname())
try:
    st = os.lstat(P)
except FileNotFoundError:
    print("== absent")
    raise SystemExit(0)
if not stat.S_ISREG(st.st_mode):
    raise SystemExit("not a regular file")
if st.st_size > CAP:
    raise SystemExit(f"{st.st_size} bytes, above the 1 MiB cap")
fd = os.open(P, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
try:
    data = b""
    while True:
        c = os.read(fd, 1 << 16)
        if not c:
            break
        data += c
        if len(data) > CAP:
            raise SystemExit("grew above the 1 MiB cap while read")
finally:
    os.close(fd)
try:
    rec = json.loads(data.decode("utf-8"))
except (UnicodeDecodeError, ValueError):
    raise SystemExit("not JSON: nothing printed")
if not isinstance(rec, dict):
    raise SystemExit("the record's top level is not an object: nothing printed")
out = scrub(rec)
print("== bytes", len(data), "sha256", hashlib.sha256(data).hexdigest(), "mtime", int(st.st_mtime))
print("== redacted", json.dumps(counts, sort_keys=True))
print("-- begin")
print(json.dumps(out, indent=1, sort_keys=True))
print("-- end")
REMOTE
