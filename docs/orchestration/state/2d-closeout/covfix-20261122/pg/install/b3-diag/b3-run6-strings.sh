#!/bin/bash
# A read-only diagnostic of B3 run 6's STOP at "spline coverage (slot 1)", for the director's GO: does the pinned GENIE
# build's create text differ from the tag's (text), or is the record cut by an extra line (shape)?
# It prints lib/libGFwEG-3.04.00.so (GEVGDriver's library, CVMFS), sha256'd against its pin, then every string in it
# that holds "sum-xsec", "using ", " knots", ") in E = [" or "logE". A string is a run of at least 4 bytes that are
# printable ASCII, tab or newline (the newline kept, unlike strings(1), so that a format piece ending in one shows).
# Each string is printed as its offset and Python repr, cut at 400 characters, at most 200 strings. The file is read
# O_NOFOLLOW (with O_NOATIME where allowed) and must be a regular file. CVMFS only; no pscratch. Nothing is written on
# NERSC. The output stays on the laptop beside this script.
set -u
OUT="$(dirname "$0")/b3-run6-strings.out"
[ -e "$OUT" ] && { echo "refusing: $OUT exists"; exit 5; }
H="$HOME"
exec /usr/bin/ssh -F /dev/null -o BatchMode=yes -o User=josephrb -o IdentitiesOnly=yes \
  -o IdentityFile="$H/.ssh/nersc" -o CertificateFile="$H/.ssh/nersc-cert.pub" \
  -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$H/.ssh/known_hosts" \
  -o ForwardAgent=no -o ForwardX11=no -o ClearAllForwardings=yes -o PermitLocalCommand=no \
  -o ControlMaster=no -o ControlPath=none -o ConnectTimeout=30 saul.nersc.gov \
  "env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3.11 -I -S -B -" > "$OUT" 2>&1 <<'REMOTE'
import hashlib, os, re, socket, stat
G = "/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_04_00/Linux64bit+3.10-2.17-e20-prof"
LIB = G + "/lib/libGFwEG-3.04.00.so"
PIN = "17a907b15fcef1edb5731d18cd046b77161e7b2c57e3e41b1f15a82d2ba38288"
def read(p):
    st = os.lstat(p)
    if not stat.S_ISREG(st.st_mode):
        raise SystemExit(f"{p} is not a regular file")
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
    except PermissionError:                     # O_NOATIME needs ownership
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        chunks = []
        while True:
            c = os.read(fd, 1 << 20)
            if not c:
                return b"".join(chunks)
            chunks.append(c)
    finally:
        os.close(fd)
print("host", socket.gethostname())
b = read(LIB)
h = hashlib.sha256(b).hexdigest()
print("==", LIB, "bytes", len(b), "sha256", h, "pin", "match" if h == PIN else "MISMATCH " + PIN)
hits = [(m.start(), m.group()) for m in re.finditer(rb"[\t\n\x20-\x7e]{4,}", b)
        if any(k in m.group() for k in (b"sum-xsec", b"using ", b" knots", b") in E = [", b"logE"))]
print("   strings holding 'sum-xsec', 'using ', ' knots', ') in E = [' or 'logE':", len(hits))
for off, s in hits[:200]:
    print(f"   {off:#010x} {repr(s.decode('ascii'))[:400]}")
if len(hits) > 200:
    print(f"   ... {len(hits) - 200} more")
print("== end")
REMOTE
