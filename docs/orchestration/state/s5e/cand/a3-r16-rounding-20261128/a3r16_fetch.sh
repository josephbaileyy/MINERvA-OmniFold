#!/bin/bash
# A3R16 fetch (ibu-chi, 2026-11-28; A3R16-DECLARATION.md section 5): one read-only login-node connect that streams A3's
# 103 data products (s5e assess/data: data_R_upcast, data_R_jitteredge1/2, boot/boot_b1..b100) to the laptop as a tar,
# through O_NOATIME|O_NOFOLLOW reads (a3r16_remote.py). Nothing is written on NERSC: no file, directory, cache or job.
# Then a3r16_verify.py checks the tar on the laptop against the remote manifest and the 2026-11-09 pins
# (a3_rounding_shifts.json on origin/main), and writes OUT_DIR/data/, OUT_DIR/MANIFEST.tsv and OUT_DIR/SHA256SUMS.
# The analysis (a3r16_analyze.py) is a separate, local step.
#
# usage: a3r16_fetch.sh OUT_DIR [--check-only]
#   OUT_DIR must not exist (claimed with plain mkdir). --check-only runs every local gate and exits before any ssh.
# Exit codes: 0 FETCH OK; 2 usage; 3 a local gate refused; 4 the cert; 5 the fence; 6 the connect; 7 the verifier.
umask 077
set -C
[ "$#" -ge 1 ] || { echo "REFUSED: usage: a3r16_fetch.sh OUT_DIR [--check-only]"; exit 2; }
OUT=$1
MODE=${2:-}
case "$MODE" in ""|--check-only) ;; *) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;; esac
[ "$#" -le 2 ] || { echo "REFUSED: too many arguments"; exit 2; }

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
REMOTE=$D/a3r16_remote.py
VERIFY=$D/a3r16_verify.py
REMOTE_SHA=ec5d1332051732e680d0874207fbbc9d7bc3dca406e5c6436f202d1c69641611
VERIFY_SHA=27dfa8a40397d278ad50a2eab64bc4d34a38e6b24d1885bbdbf6b5d5dfb051d8
PINS_PATH=docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json
PINS_BLOB=455ec80a55c17c3d2570a660392a40b0eac3e6a3
DATA=/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

refuse() { echo "REFUSED: $2"; exit "$1"; }

# --- local gates: the two helpers and the committed pins, each by command, never typed
s=$(shasum -a 256 "$REMOTE") && [ "${s%% *}" = "$REMOTE_SHA" ] || refuse 3 "a3r16_remote.py is not $REMOTE_SHA (${s%% *})"
s=$(shasum -a 256 "$VERIFY") && [ "${s%% *}" = "$VERIFY_SHA" ] || refuse 3 "a3r16_verify.py is not $VERIFY_SHA (${s%% *})"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
b=$(git -C "$D" rev-parse "origin/main:$PINS_PATH") && [ "$b" = "$PINS_BLOB" ] \
    || refuse 3 "origin/main's a3_rounding_shifts.json is not blob $PINS_BLOB ($b)"
py=$(python3 -I -c 'import sys; print(sys.version.split()[0])') || refuse 3 "local python3"
echo "local gates passed: remote $REMOTE_SHA, verify $VERIFY_SHA, pins blob $PINS_BLOB; python $py"

left=$(TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    && [ "$left" -gt 1800 ] 2>/dev/null || refuse 4 "the NERSC cert has under 30 minutes left, or could not be read ($left)"
echo "cert: ${left} s left"

if [ "$MODE" = --check-only ]; then echo "check-only: every local gate passed; no connect made"; exit 0; fi

mkdir "$OUT" || refuse 3 "OUT_DIR $OUT exists or cannot be created"
date -u +%Y-%m-%dT%H:%M:%SZ > "$OUT/start_utc.txt" || refuse 3 "cannot write start_utc.txt"
git -C "$D" show "origin/main:$PINS_PATH" > "$OUT/pins.committed.json" || refuse 3 "cannot write the committed pins"
w=$(shasum -a 256 "$0") || refuse 3 "cannot hash the wrapper"
{ echo "remote $REMOTE_SHA"; echo "verify $VERIFY_SHA"; echo "wrapper ${w%% *}"; echo "pins blob $PINS_BLOB"; } \
    > "$OUT/code.txt" || refuse 3 "cannot write code.txt"

# --- the fence: sacct and squeue, both recorded. Refuse while any s5e or a3r16 job of mine is pending or running.
# Chained with &&: a failing sacct or squeue makes the ssh status non-zero, and the two markers must both appear.
"${SSH[@]}" "$HOST" 'sacct -X -n -P -u josephrb -S now-14days -s PD,R,RQ,S -o JobID,JobName,State && echo "--- squeue" && squeue --me -h -o "%i|%j|%T" && echo "--- fence end"' \
    < /dev/null > "$OUT/fence.txt" 2> "$OUT/fence.err"
frc=$?
[ "$frc" -eq 0 ] || refuse 5 "the sacct/squeue fence failed (rc $frc); see $OUT/fence.err"
grep -qx -- '--- squeue' "$OUT/fence.txt" || refuse 5 "the fence output has no squeue section"
grep -qx -- '--- fence end' "$OUT/fence.txt" || refuse 5 "the fence output has no end marker"
hit=$(python3 -I -c '
import sys
rows = [l.rstrip("\n").split("|") for l in open(sys.argv[1]) if "|" in l]
print(sum(1 for r in rows if len(r) > 1 and r[1].startswith(("s5e", "a3r16"))))' "$OUT/fence.txt") && [ "$hit" = 0 ] \
    || refuse 5 "the fence found an s5e or a3r16 job ($hit); see $OUT/fence.txt"
echo "fence clear at $(date -u +%T)Z ($(grep -c '|' "$OUT/fence.txt" | tr -d ' ') other pending/running rows recorded)"

# --- the fetch: one ssh; the remote reader writes only to its stdout and stderr
"${SSH[@]}" "$HOST" "env -i PATH=/usr/bin:/bin HOME=\$HOME OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 19 ionice -c 3 /usr/bin/python3 -I -B - $DATA" \
    < "$REMOTE" > "$OUT/fetch.tar" 2> "$OUT/remote.err"
rc=$?
date -u +%Y-%m-%dT%H:%M:%SZ > "$OUT/end_utc.txt" || refuse 6 "cannot write end_utc.txt"
echo "$rc" > "$OUT/rc.txt" || refuse 6 "cannot write rc.txt"
[ "$rc" -eq 0 ] || refuse 6 "the connect returned rc $rc; see $OUT/remote.err"
last=$(tail -n 1 "$OUT/remote.err") && [ "$last" = "FETCH-DONE 103 files" ] || refuse 6 "the remote reader did not finish ($last)"

# --- verify on the laptop
python3 -I -B "$VERIFY" "$OUT" "$OUT/pins.committed.json" > "$OUT/verify.out" 2>&1
vrc=$?
v=$(tail -n 1 "$OUT/verify.out") && [ "$vrc" -eq 0 ] && [ "$v" = "VERIFY OK 103" ] || refuse 7 "the verifier refused (rc $vrc): $v"
t=$(shasum -a 256 "$OUT/fetch.tar") || refuse 7 "cannot hash fetch.tar"
t0=$(cat "$OUT/start_utc.txt") && t1=$(cat "$OUT/end_utc.txt") || refuse 7 "cannot read the timestamps"
echo "A3R16 FETCH OK: 103 files, fetch.tar ${t%% *}, $t0 to $t1"
exit 0
