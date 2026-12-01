#!/bin/bash
# cov2d O_NOATIME probe: the local driver (director's GO 2026-12-01). Usage:
#   noatime-probe-connect.sh <new-out-dir> <code-dir>
# <code-dir> holds the six files below at their pinned sha256 (the four probe files from this directory, remote.py
# from IBUCOV-F M ac6d6257, eavail139_patch.py and eavail_pion_mass.py from ibu-chi's commit eadd05eb).
# Steps, each one ssh session, stopping at the first failure:
#   1 guard (cov2d_condb_guard.sh rev 5, from origin/main, pinned) must print GUARD CLEAR
#   2 deploy: the three probe roots must not exist; mkdir; copy the six files (noclobber); re-hash them remotely
#   3 setup on the login node (all files, CFS and pscratch, are created from the login node)
#   4 the login probe; 5 the DTN probe (dtn01); 6 sbatch the compute probe (job cov2dprobe)
#   7 wait for that job to be terminal (sacct, one session, at most 40 min); 8 fetch its stdout
#   9 the login sweep (lstat every probe file); 10 guard again; 11 cleanup (from the login node)
# then classifies locally into table.tsv. Exit 0 only if every step passed and cleanup left nothing.
set -u
OUT=${1:?usage: noatime-probe-connect.sh <new-out-dir> <code-dir>}
CODE=${2:?usage: noatime-probe-connect.sh <new-out-dir> <code-dir>}
HERE=$(cd "$(dirname "$0")" && pwd)
HOST=saul.nersc.gov
DTN=dtn01.nersc.gov
SSH=(ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 -o LogLevel=ERROR)
P=/pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201
CFSR=/global/cfs/cdirs/m3246/josephrb/cov2d-noatime-probe-20261201
NS=/pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201
GUARD_SHA=9989b902991548c5e6d06143656108fccbb2698e9942b8896f64920de57d67ab
FILES="noatime_probe.py probe-node.sh cov2dprobe.sbatch ibucov_f_remote.py ibuchi/nd-unfolding/eavail139_patch.py ibuchi/nd-unfolding/eavail_pion_mass.py"
pin() {
  case "$1" in
    noatime_probe.py) echo 084ec0859842f04e44356784cd204d7258a9c51c95a19dcd600aa4d30142985e ;;
    probe-node.sh) echo 5356dae505a26e3b1b8fa5bb6bdf5ba335485641b9a175e90dc2f1ae3163e98c ;;
    cov2dprobe.sbatch) echo c44d3a38ab9b0b2d60ff68800ffa114440d11f58d2203f3e0027f2b61bbd439c ;;
    ibucov_f_remote.py) echo 38eb409945a03f1d807d3e6502ea4e39caf1605ed065b68d9dd30e1675e8e729 ;;
    ibuchi/nd-unfolding/eavail139_patch.py) echo 9a502665ed7ae4daaf9fc7d7112b0c3cebefeda2d18d91c5829082f2085daf06 ;;
    ibuchi/nd-unfolding/eavail_pion_mass.py) echo f151eb9dcf286e4ce0bd2d514f2e6b367591d6515445ab6f4930b20850af8c85 ;;
  esac
}
refuse() { echo "REFUSED: $2"; echo "REFUSED: $2" >> "$OUT/driver.log" 2>/dev/null; exit "$1"; }

[ ! -e "$OUT" ] || { echo "REFUSED: $OUT exists"; exit 3; }
mkdir -p "$OUT" || exit 3
for f in $FILES; do
  h=$(shasum -a 256 "$CODE/$f" | cut -d' ' -f1)
  [ "$h" = "$(pin "$f")" ] || refuse 3 "$f is $h, pinned $(pin "$f")"
  echo "local $f $h" >> "$OUT/driver.log"
done
git -C "$HERE" fetch -q origin main || refuse 3 "git fetch"
git -C "$HERE" show origin/main:docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/cov2d_condb_guard.sh \
  > "$OUT/guard.sh" || refuse 3 "guard from origin/main"
[ "$(shasum -a 256 "$OUT/guard.sh" | cut -d' ' -f1)" = "$GUARD_SHA" ] || refuse 3 "the guard on main is not $GUARD_SHA"
left=$(TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))')
[ "${left:-0}" -gt 5400 ] 2>/dev/null || refuse 4 "the NERSC cert has under 90 min left ($left s)"
echo "local gates passed; cert $left s; utc $(date -u +%FT%TZ)" | tee -a "$OUT/driver.log"

step() { echo "== step $1 utc $(date -u +%FT%TZ)" | tee -a "$OUT/driver.log"; }
step 1-guard
"${SSH[@]}" "$HOST" bash -s < "$OUT/guard.sh" > "$OUT/guard-pre.txt" 2>&1; rc=$?
[ $rc -eq 0 ] && grep -qx 'GUARD CLEAR' "$OUT/guard-pre.txt" || refuse 5 "guard (rc $rc)"
step 2-deploy
"${SSH[@]}" "$HOST" "set -eC; test ! -e $P; test ! -e $CFSR; test ! -e $NS; mkdir -m 700 $P $P/code $P/out $P/code/ibuchi $P/code/ibuchi/nd-unfolding" \
  < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "deploy mkdir (a probe root exists?)"
for f in $FILES; do
  "${SSH[@]}" "$HOST" "set -C; cat > $P/code/$f" < "$CODE/$f" 2>> "$OUT/deploy.txt" || refuse 6 "copy $f"
done
"${SSH[@]}" "$HOST" "cd $P/code && sha256sum $FILES" < /dev/null > "$OUT/remote-sha.txt" 2>&1 || refuse 6 "remote sha256sum"
for f in $FILES; do
  grep -qx "$(pin "$f")  $f" "$OUT/remote-sha.txt" || refuse 7 "remote $f is not at its pin"
done
step 3-setup
"${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B $P/code/noatime_probe.py setup login dtn compute" < /dev/null \
  > "$OUT/setup.txt" 2>&1 || refuse 7 "setup"
[ "$(grep -c '^SETUP' "$OUT/setup.txt")" = 24 ] || refuse 7 "setup made $(grep -c '^SETUP' "$OUT/setup.txt") files, not 24"
step 4-login
"${SSH[@]}" "$HOST" "bash $P/code/probe-node.sh login" < /dev/null > "$OUT/node-login.txt" 2>&1 || refuse 7 "login probe"
step 5-dtn
"${SSH[@]}" "$DTN" "bash $P/code/probe-node.sh dtn" < /dev/null > "$OUT/node-dtn.txt" 2>&1 || refuse 7 "DTN probe"
step 6-submit
"${SSH[@]}" "$HOST" "sbatch --parsable $P/code/cov2dprobe.sbatch" < /dev/null > "$OUT/sbatch.txt" 2>&1 || refuse 6 "sbatch"
jid=$(head -1 "$OUT/sbatch.txt" | cut -d';' -f1)
[[ "$jid" =~ ^[0-9]+$ ]] || refuse 6 "sbatch said '$(head -1 "$OUT/sbatch.txt")'"
echo "jobid $jid" | tee -a "$OUT/driver.log"
step 7-wait
"${SSH[@]}" "$HOST" "for i in \$(seq 1 120); do r=\$(sacct -X -n -P -j $jid -o JobID,JobName,State,ElapsedRaw,NNodes 2>&1); echo \"\$(date -u +%T) \$r\"; case \"\$r\" in *'|COMPLETED|'*|*'|FAILED|'*|*'|CANCELLED'*|*'|TIMEOUT|'*|*'|OUT_OF_MEMORY|'*|*'|NODE_FAIL|'*|*'|BOOT_FAIL|'*|*'|PREEMPTED|'*|*'|DEADLINE|'*) exit 0 ;; esac; sleep 20; done; exit 1" \
  < /dev/null > "$OUT/sacct-wait.txt" 2>&1 || refuse 7 "job $jid not terminal within 40 min; it may still run: check sacct, do not clean up"
grep -q "|COMPLETED|" "$OUT/sacct-wait.txt" || echo "NOTE: job $jid did not complete: $(tail -1 "$OUT/sacct-wait.txt")" | tee -a "$OUT/driver.log"
step 8-fetch
"${SSH[@]}" "$HOST" "cat $P/out/compute-$jid.out" < /dev/null > "$OUT/node-compute.txt" 2>&1 || refuse 6 "fetch compute output"
step 9-sweep
"${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B $P/code/noatime_probe.py sweep login dtn compute" < /dev/null \
  > "$OUT/sweep.txt" 2>&1 || refuse 7 "sweep"
step 10-guard
"${SSH[@]}" "$HOST" bash -s < "$OUT/guard.sh" > "$OUT/guard-post.txt" 2>&1; grc=$?
step 11-cleanup
"${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B $P/code/noatime_probe.py cleanup" < /dev/null > "$OUT/cleanup.txt" 2>&1; crc=$?
python3 -I -B "$CODE/noatime_probe.py" classify "$OUT" > "$OUT/classify.txt" 2>&1 || refuse 7 "classify"
echo "guard-post rc $grc; cleanup rc $crc; utc-end $(date -u +%FT%TZ)" | tee -a "$OUT/driver.log"
(cd "$OUT" && shasum -a 256 * > SHA256SUMS)
[ $grc -eq 0 ] && grep -qx 'GUARD CLEAR' "$OUT/guard-post.txt" && [ $crc -eq 0 ] || exit 8
echo "NOATIME-PROBE OK out=$OUT"
