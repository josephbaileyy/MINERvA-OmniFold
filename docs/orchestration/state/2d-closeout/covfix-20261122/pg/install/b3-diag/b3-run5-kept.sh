#!/bin/bash
# A read-only fetch of B3 run 5's kept coverage records (DESIGN-D3PRIME-II.md §3: the rule gates the sealed G only
# after run 5 has passed on both tunes and the director has read the kept records), for the director's GO.
# Usage: b3-run5-kept.sh replay-<YYYYMMDD>T<HHMMSS>Z   (run 5's replay dir under covfix-pg, named in the GO)
# For each slot, run/coverage/G21_11a_00_000/coverage_kept.json and run/coverage/G18_02a_00_000/coverage_kept.json, it
# prints the size and sha256 (to match the receipt's "kept" entry and deleted.json) and then the file whole. Each file
# is read O_NOATIME|O_NOFOLLOW, must be a regular file, and is refused above 64 MiB. A file that is absent is reported,
# not an error. The records are GENIE's spline keys, interaction codes and interpolated cross sections from the
# public-seed rehearsal; no seed other than the public one. Nothing is written on NERSC. The output stays on the laptop
# beside this script.
set -u
OUT="$(dirname "$0")/b3-run5-kept.out"
[ $# -eq 1 ] && [[ "$1" =~ ^replay-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "usage: $0 replay-<YYYYMMDD>T<HHMMSS>Z"; exit 2; }
[ -e "$OUT" ] && { echo "refusing: $OUT exists"; exit 5; }
H="$HOME"
exec /usr/bin/ssh -F /dev/null -o BatchMode=yes -o User=josephrb -o IdentitiesOnly=yes \
  -o IdentityFile="$H/.ssh/nersc" -o CertificateFile="$H/.ssh/nersc-cert.pub" \
  -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$H/.ssh/known_hosts" \
  -o ForwardAgent=no -o ForwardX11=no -o ClearAllForwardings=yes -o PermitLocalCommand=no \
  -o ControlMaster=no -o ControlPath=none -o ConnectTimeout=30 saul.nersc.gov \
  "env -i PATH=/usr/bin:/bin LC_ALL=C REPLAY=$1 /usr/bin/python3.11 -I -S -B -" > "$OUT" 2>&1 <<'REMOTE'
import hashlib, os, re, socket, stat
REPLAY = os.environ["REPLAY"]
if not re.fullmatch(r"replay-\d{8}T\d{6}Z", REPLAY):
    raise SystemExit("bad replay name")
BASE = "/pscratch/sd/j/josephrb/covfix-pg/" + REPLAY + "/run/coverage"
CAP = 64 << 20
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
print("host", socket.gethostname())
for tune in ("G21_11a_00_000", "G18_02a_00_000"):
    p = f"{BASE}/{tune}/coverage_kept.json"
    print("==", tune, p)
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
print("== end")
REMOTE
