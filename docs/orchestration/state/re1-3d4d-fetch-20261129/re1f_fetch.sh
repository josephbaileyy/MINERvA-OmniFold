#!/bin/bash
# RE1F fetch (minerva-lib, 2026-11-29; the director's request of 2026-11-29): one read-only login-node connect that
# streams RE-1 run 2's four refined 3D/4D products to the laptop as a tar, through O_RDONLY|O_NOATIME|O_NOFOLLOW reads
# (re1f_remote.py). Nothing is written on NERSC: no file, directory, cache or job. The four, under
# /pscratch/sd/j/josephrb/methods-paper/re1-20261022/out:
#   3d/p3.npz, 4d/p4.npz, f/new/xsec_3d_p3.root, f/new/xsec_4d_p4.root
# Then re1f_verify.py checks the tar on the laptop against the remote manifest and the committed RE-1 pins (two per
# file: SHA256SUMS.nd or SHA256SUMS.f1, and conv3.json or conv4.json, each fetched from origin/main and checked by its
# blob id), and writes OUT_DIR/data/, OUT_DIR/MANIFEST.tsv and OUT_DIR/SHA256SUMS, which `shasum -a 256 -c` rechecks.
#
# usage: re1f_fetch.sh OUT_DIR COV2D_ACK [--check-only]
#   OUT_DIR must not exist (claimed with plain mkdir; the binding names ~/re1-3d4d-data). COV2D_ACK is cov2d's fresh
#   ack token for this connect, recorded in OUT_DIR/ack.txt. --check-only runs every local gate, the cert included,
#   and exits before any mkdir or ssh.
# Exit codes: 0 FETCH OK; 2 usage; 3 a local gate refused; 4 the cert; 5 the fence; 6 the connect; 7 the verifier.
# No trap, no kill, no signal: every refusal is a plain exit with its code.
umask 077
set -C
[ "$#" -ge 2 ] || { echo "REFUSED: usage: re1f_fetch.sh OUT_DIR COV2D_ACK [--check-only]"; exit 2; }
[ "$#" -le 3 ] || { echo "REFUSED: too many arguments"; exit 2; }
OUT=$1
ACK=$2
MODE=${3:-}
case "$MODE" in ""|--check-only) ;; *) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;; esac
[[ "$ACK" =~ ^[A-Za-z0-9._:@/+=-]{8,200}$ ]] || { echo "REFUSED: a fresh cov2d ack (a token of 8-200 characters) is required"; exit 2; }
[ -n "$OUT" ] || { echo "REFUSED: empty OUT_DIR"; exit 2; }

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
REMOTE=$D/re1f_remote.py
VERIFY=$D/re1f_verify.py
FENCE=$D/re1f_fence.py
REMOTE_SHA=dfa2a1f3c3ec81a71373aa6b3e6fa23ec323039297501890dec1c2baf07871a5
VERIFY_SHA=dc7324434114f858f0d72c2454e79c80c4e3dc87745533f73368634067212980
FENCE_SHA=ee696ee63877cd2ee52719d42fa63fcfa79dee8d1b6f5c3d9c8cd7fa588db9d6
R=docs/orchestration/state/2d-closeout/stageF/methods/re1/run2
PIN_PATHS=("$R/receipts/SHA256SUMS.nd" "$R/f/SHA256SUMS.f1" "$R/f/new/conv3.json" "$R/f/new/conv4.json")
PIN_NAMES=(SHA256SUMS.nd SHA256SUMS.f1 conv3.json conv4.json)
PIN_BLOBS=(e664a5e3a3787799b680c84707b5d69b4ecd9b66 1759b66ce9074f4065e15f04aaad145c9f3ecff1 9f4f275c7060dd01f1f71c8d031d861db9524225 cbcfa6b8cabf61e063a6384c3c28934dff056e69)
BASE=/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out
N=4
FAMILIES="re1 cov2d t2a rpd precharge_c geanttw_ oofvc_ covfix_ ibuchi_ ptmc_ rdx_ center2d ibucovf_ a3r16"
HOST=saul.nersc.gov
KEY=$HOME/.ssh/nersc
CERT=$HOME/.ssh/nersc-cert.pub
# every ssh uses exactly the key and the certificate the timer reads (no ~/.ssh/config identity can stand in)
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR
     -o IdentitiesOnly=yes -o "IdentityFile=$KEY" -o "CertificateFile=$CERT")
REMOTE_CMD="env -i PATH=/usr/bin:/bin HOME=\$HOME OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 19 ionice -c 3 /usr/bin/python3 -I -B - $BASE"
# the sender: the helper's bytes are read once, hashed, and only those bytes are written, to OUT/sent_remote.py; ssh
# starts only after it has finished and its status is 0, and reads that file
SEND='import hashlib, sys
b = open(sys.argv[1], "rb").read()
if hashlib.sha256(b).hexdigest() != sys.argv[2]:
    sys.stderr.write("SEND-REFUSED: the helper is not its pin\n"); sys.exit(9)
sys.stdout.buffer.write(b); sys.stdout.buffer.flush()'
# a git blob id computed here (sha1 of "blob <len>\0" + bytes), not by git, so no git binary or config can vouch for it
BLOBID='import hashlib, sys
b = open(sys.argv[1], "rb").read()
print(hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest())'
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

CLAIMED=
# after OUT_DIR is claimed, every refusal also leaves OUT_DIR/FAILED (exit code and reason)
refuse() {
    echo "REFUSED: $2"
    [ -z "$CLAIMED" ] || printf 'exit %s: %s\n' "$1" "$2" > "$OUT/FAILED" 2>/dev/null
    exit "$1"
}

# --- local gates: the three helpers and the four committed pins, each by command, never typed
s=$(shasum -a 256 "$REMOTE") && [ "${s%% *}" = "$REMOTE_SHA" ] || refuse 3 "re1f_remote.py is not $REMOTE_SHA (${s%% *})"
s=$(shasum -a 256 "$VERIFY") && [ "${s%% *}" = "$VERIFY_SHA" ] || refuse 3 "re1f_verify.py is not $VERIFY_SHA (${s%% *})"
s=$(shasum -a 256 "$FENCE") && [ "${s%% *}" = "$FENCE_SHA" ] || refuse 3 "re1f_fence.py is not $FENCE_SHA (${s%% *})"
[ -f "$KEY" ] && [ -f "$CERT" ] || refuse 3 "the NERSC key $KEY or certificate $CERT is missing"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
for i in 0 1 2 3; do
    b=$(git --no-replace-objects -C "$D" rev-parse "origin/main:${PIN_PATHS[$i]}") && [ "$b" = "${PIN_BLOBS[$i]}" ] \
        || refuse 3 "origin/main's ${PIN_PATHS[$i]} is not blob ${PIN_BLOBS[$i]} ($b)"
done
py=$(python3 -I -c 'import sys; print(sys.version.split()[0])') || refuse 3 "local python3"
echo "local gates passed: remote $REMOTE_SHA, verify $VERIFY_SHA, fence $FENCE_SHA, pins ${PIN_BLOBS[*]}; python $py"

# two steps, not a pipeline: ssh-keygen's own exit status counts
ck=$(TZ=UTC ssh-keygen -L -f "$CERT") || refuse 4 "ssh-keygen -L failed on $CERT"
left=$(printf '%s\n' "$ck" | python3 -I -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    && [ "$left" -gt 1800 ] 2>/dev/null || refuse 4 "the NERSC cert has under 30 minutes left, or could not be read ($left)"
echo "cert: ${left} s left"

if [ "$MODE" = --check-only ]; then echo "check-only: every local gate passed; no connect made"; exit 0; fi

mkdir "$OUT" || refuse 3 "OUT_DIR $OUT exists or cannot be created"
CLAIMED=1
mkdir "$OUT/pins" || refuse 3 "cannot create $OUT/pins"
date -u +%Y-%m-%dT%H:%M:%SZ > "$OUT/start_utc.txt" || refuse 3 "cannot write start_utc.txt"
echo "cov2d=$ACK utc=$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$OUT/ack.txt" || refuse 3 "cannot write ack.txt"
# the pin bytes are the checked blob itself, re-hashed after the write
for i in 0 1 2 3; do
    f="$OUT/pins/${PIN_NAMES[$i]}"
    git --no-replace-objects -C "$D" cat-file blob "${PIN_BLOBS[$i]}" > "$f" || refuse 3 "cannot write the pin ${PIN_NAMES[$i]}"
    h=$(python3 -I -c "$BLOBID" "$f") && [ "$h" = "${PIN_BLOBS[$i]}" ] \
        || refuse 3 "the written pin ${PIN_NAMES[$i]} hashes to $h, not ${PIN_BLOBS[$i]}"
done
w=$(shasum -a 256 "$0") || refuse 3 "cannot hash the wrapper"
{ echo "remote $REMOTE_SHA"; echo "verify $VERIFY_SHA"; echo "fence $FENCE_SHA"; echo "wrapper ${w%% *}";
  echo "pins ${PIN_BLOBS[*]}"; echo "origin/main $(git -C "$D" rev-parse origin/main)"; } \
    > "$OUT/code.txt" || refuse 3 "cannot write code.txt"

# --- the fence: sacct (no -s) and squeue, both recorded. re1f_fence.py (byte-identical to center2d_fence.py) refuses
# on a fenced-family row whose State is not terminal, on any fenced-family row squeue lists, and on a malformed row.
"${SSH[@]}" "$HOST" 'sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State' \
    < /dev/null > "$OUT/fence_sacct.txt" 2> "$OUT/fence_sacct.err"
frc=$?
[ "$frc" -eq 0 ] || refuse 5 "the sacct fence failed (rc $frc); see $OUT/fence_sacct.err"
"${SSH[@]}" "$HOST" 'squeue -h -u josephrb -o "%i|%j|%T"' < /dev/null > "$OUT/fence_squeue.txt" 2> "$OUT/fence_squeue.err"
qrc=$?
[ "$qrc" -eq 0 ] || refuse 5 "the squeue fence failed (rc $qrc); see $OUT/fence_squeue.err"
hit=$(python3 -I -B "$FENCE" "$FAMILIES" "$OUT/fence_sacct.txt" "$OUT/fence_squeue.txt" 2> "$OUT/fence_hits.txt") \
    && [ "$hit" = 0 ] || refuse 5 "the fence found ${hit:-an undecidable} refusing row(s); see $OUT/fence_hits.txt"
echo "fence clear at $(date -u +%T)Z (families: $FAMILIES; $(wc -l < "$OUT/fence_sacct.txt" | tr -d ' ') sacct and $(wc -l < "$OUT/fence_squeue.txt" | tr -d ' ') squeue rows recorded, none refusing)"

# --- the fetch: the sender runs to completion first; then one ssh, whose stdin is the sent copy. The remote reader
# writes only to its stdout and stderr.
python3 -I -c "$SEND" "$REMOTE" "$REMOTE_SHA" > "$OUT/sent_remote.py" 2> "$OUT/send.err"
sst=$?
[ "$sst" -eq 0 ] || refuse 3 "the sender refused (rc $sst); see $OUT/send.err"
s=$(shasum -a 256 "$OUT/sent_remote.py") && [ "${s%% *}" = "$REMOTE_SHA" ] || refuse 3 "the sent copy is not $REMOTE_SHA (${s%% *})"
"${SSH[@]}" "$HOST" "$REMOTE_CMD" < "$OUT/sent_remote.py" > "$OUT/fetch.tar" 2> "$OUT/remote.err"
rc=$?
date -u +%Y-%m-%dT%H:%M:%SZ > "$OUT/end_utc.txt" || refuse 6 "cannot write end_utc.txt"
echo "$rc" > "$OUT/rc.txt" || refuse 6 "cannot write rc.txt"
[ "$rc" -eq 0 ] || refuse 6 "the connect returned rc $rc; see $OUT/remote.err"
last=$(tail -n 1 "$OUT/remote.err") && [ "$last" = "FETCH-DONE $N files" ] || refuse 6 "the remote reader did not finish ($last)"

# --- verify on the laptop, then recheck the written files with shasum
python3 -I -B "$VERIFY" "$OUT" > "$OUT/verify.out" 2>&1
vrc=$?
v=$(tail -n 1 "$OUT/verify.out") && [ "$vrc" -eq 0 ] && [ "$v" = "VERIFY OK $N" ] || refuse 7 "the verifier refused (rc $vrc): $v"
(cd "$OUT" && shasum -a 256 -c SHA256SUMS) > "$OUT/shasum-c.txt" 2>&1 || refuse 7 "shasum -c SHA256SUMS failed; see $OUT/shasum-c.txt"
[ "$(grep -c ': OK$' "$OUT/shasum-c.txt")" = "$N" ] || refuse 7 "shasum -c did not report $N OK lines"
t=$(shasum -a 256 "$OUT/fetch.tar") || refuse 7 "cannot hash fetch.tar"
u=$(shasum -a 256 "$OUT/SHA256SUMS") || refuse 7 "cannot hash SHA256SUMS"
echo "RE1F FETCH OK: $N files, fetch.tar ${t%% *}, SHA256SUMS ${u%% *}, $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
exit 0
