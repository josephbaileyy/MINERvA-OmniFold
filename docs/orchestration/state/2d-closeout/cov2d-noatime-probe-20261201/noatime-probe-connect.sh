#!/bin/bash
# cov2d O_NOATIME probe: the local driver (director's GO 2026-12-01). Usage:
#   noatime-probe-connect.sh <new-out-dir> <code-dir>
# <code-dir> holds the six files below at their pinned sha256 (the four probe files from this directory, remote.py
# from tier3-design's commit 877e85ac (697e3099: rev 4, the DTN-namespace fix; its source side is byte-identical to
# 38eb4099's), eavail139_patch.py and eavail_pion_mass.py from ibu-chi's commit eadd05eb).
# Steps, each one ssh session, stopping at the first failure:
#   1 guard (cov2d_condb_guard.sh rev 5, from origin/main, pinned) must print GUARD CLEAR
#   2 deploy: the three probe roots must not exist; mkdir; copy the six files (noclobber); re-hash them remotely
#   3 setup on the login node (every probe file, CFS and pscratch, is created from the login node; times set by
#     path after close, then a 20 s wait; the four SAC files are only lstat'ed and read, never written)
#   4 the login probe; 5 the DTN probe (dtn01); 6 sbatch the compute probe (job cov2dprobe, options on the command
#     line so no SBATCH_* variable can override them)
#   7 wait for that exact job to be terminal (sacct, one session, 40 min wall-clock); on timeout scancel it and
#     wait for it to be terminal before anything else
#   8 fetch its transcript; 9 the login sweep; 10 guard again; 11 cleanup (from the login node)
# A failure after setup and before the job runs still runs cleanup. The classification is written to table.tsv
# only when every gate passed (job COMPLETED 0:0, all steps, both guards CLEAR, cleanup left nothing, and the
# per-node gate: on dtn and on compute the SAC control moved, so that node's remote-SAC verdict is UNSAFE or SAFE);
# otherwise
# it goes to table-NOT-BINDING.tsv. Exit 0 only in the first case.
set -u
set -o pipefail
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
    noatime_probe.py) echo d5c8b8a6d30d867ed9c498d64d78cb83a5900e1516a8f40240309406253e55e0 ;;
    probe-node.sh) echo 406a5bbb4d5a3e5ae9f0dcd3fe141beaa36ed3dcfcccd63369d08b26572bd126 ;;
    cov2dprobe.sbatch) echo c44d3a38ab9b0b2d60ff68800ffa114440d11f58d2203f3e0027f2b61bbd439c ;;
    ibucov_f_remote.py) echo 697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892 ;;
    ibuchi/nd-unfolding/eavail139_patch.py) echo 9a502665ed7ae4daaf9fc7d7112b0c3cebefeda2d18d91c5829082f2085daf06 ;;
    ibuchi/nd-unfolding/eavail_pion_mass.py) echo f151eb9dcf286e4ce0bd2d514f2e6b367591d6515445ab6f4930b20850af8c85 ;;
  esac
}
SETUP_DONE=0
JOB_LIVE=0
JID=
log() { echo "$*" | tee -a "$OUT/driver.log"; }
cleanup_now() {
  "${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B $P/code/noatime_probe.py cleanup $JID" < /dev/null > "$OUT/cleanup.txt" 2>&1
}
refuse() {
  echo "REFUSED: $2" | tee -a "$OUT/driver.log"
  if [ "$SETUP_DONE" = 1 ] && [ "$JOB_LIVE" = 0 ]; then
    cleanup_now; echo "cleanup after refusal rc $?: $(tail -1 "$OUT/cleanup.txt")" | tee -a "$OUT/driver.log"
  elif [ "$JOB_LIVE" = 1 ]; then
    echo "job $JID may still be live: no cleanup; check sacct" | tee -a "$OUT/driver.log"
  fi
  exit "$1"
}

[ ! -e "$OUT" ] && [ ! -L "$OUT" ] || { echo "REFUSED: $OUT exists"; exit 3; }
mkdir -p "$OUT" || exit 3
for f in $FILES; do
  h=$(shasum -a 256 "$CODE/$f" | cut -d' ' -f1) || refuse 3 "hash $f"
  [ "$h" = "$(pin "$f")" ] || refuse 3 "$f is $h, pinned $(pin "$f")"
  echo "local $f $h" >> "$OUT/driver.log"
done
git -C "$HERE" fetch -q origin main || refuse 3 "git fetch"
git -C "$HERE" show origin/main:docs/orchestration/state/2d-closeout/cov2d-condb-guard-20261128/cov2d_condb_guard.sh \
  > "$OUT/guard.sh" || refuse 3 "guard from origin/main"
[ "$(shasum -a 256 "$OUT/guard.sh" | cut -d' ' -f1)" = "$GUARD_SHA" ] || refuse 3 "the guard on main is not $GUARD_SHA"
ck=$(TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub") || refuse 4 "ssh-keygen -L"
left=$(printf '%s\n' "$ck" | python3 -I -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') || refuse 4 "cert parse"
[ "$left" -gt 5400 ] 2>/dev/null || refuse 4 "the NERSC cert has under 90 min left ($left s)"
log "local gates passed; cert $left s; utc $(date -u +%FT%TZ)"

step() { log "== step $1 utc $(date -u +%FT%TZ)"; }
step 1-guard
"${SSH[@]}" "$HOST" bash -s < "$OUT/guard.sh" > "$OUT/guard-pre.txt" 2>&1; rc=$?
[ $rc -eq 0 ] && grep -qx 'GUARD CLEAR' "$OUT/guard-pre.txt" || refuse 5 "guard (rc $rc)"
step 2-deploy
"${SSH[@]}" "$HOST" "set -eC; for x in $P $CFSR $NS; do if [ -e \$x ] || [ -L \$x ]; then echo exists \$x; exit 1; fi; done; mkdir -m 700 $P; test \"\$(realpath $P)\" = $P; mkdir -m 700 $P/code $P/out $P/code/ibuchi $P/code/ibuchi/nd-unfolding" \
  < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "deploy mkdir (a probe root exists, or a path is redirected)"
for f in $FILES; do
  "${SSH[@]}" "$HOST" "set -C; cat > $P/code/$f" < "$CODE/$f" 2>> "$OUT/deploy.txt" || refuse 6 "copy $f"
done
"${SSH[@]}" "$HOST" "cd $P/code && sha256sum $FILES" < /dev/null > "$OUT/remote-sha.txt" 2>&1 || refuse 6 "remote sha256sum"
for f in $FILES; do
  grep -qx "$(pin "$f")  $f" "$OUT/remote-sha.txt" || refuse 7 "remote $f is not at its pin"
done
step 3-setup
SETUP_DONE=1
"${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B $P/code/noatime_probe.py setup login dtn compute" < /dev/null \
  > "$OUT/setup.txt" 2>&1 || refuse 7 "setup"
[ "$(grep -c '^SETUP' "$OUT/setup.txt")" = 29 ] || refuse 7 "setup made $(grep -c '^SETUP' "$OUT/setup.txt") files, not 29"
step 4-login
"${SSH[@]}" "$HOST" "bash $P/code/probe-node.sh login" < /dev/null > "$OUT/node-login.txt" 2>&1 || refuse 7 "login probe"
step 5-dtn
"${SSH[@]}" "$DTN" "bash $P/code/probe-node.sh dtn" < /dev/null > "$OUT/node-dtn.txt" 2>&1 || refuse 7 "DTN probe"
step 6-submit
JOB_LIVE=1     # from here until the job is shown terminal, a refusal must not clean up under it
"${SSH[@]}" "$HOST" "sbatch --parsable -A m3246 -q debug -C cpu -N 1 -t 00:05:00 -J cov2dprobe --no-requeue --chdir=$P/out -o $P/out/compute-%j.out -e $P/out/compute-%j.out $P/code/cov2dprobe.sbatch" \
  < /dev/null > "$OUT/sbatch.txt" 2>&1 || refuse 6 "sbatch (if it reached Slurm, a cov2dprobe job may exist: check sacct)"
[ "$(wc -l < "$OUT/sbatch.txt" | tr -d ' ')" = 1 ] || refuse 6 "sbatch said: $(tr '\n' ' ' < "$OUT/sbatch.txt")"
JID=$(cut -d';' -f1 "$OUT/sbatch.txt")
[[ "$JID" =~ ^[0-9]+$ ]] || refuse 6 "sbatch said '$(cat "$OUT/sbatch.txt")'"
log "jobid $JID"
step 7-wait
WAIT='T=$((SECONDS+2400)); while [ $SECONDS -lt $T ]; do r=$(sacct -X -n -P -j JID -o JobID,JobName,State,ExitCode,ElapsedRaw 2>&1); s=$?; echo "$(date -u +%T) rc=$s $r"; if [ $s -eq 0 ]; then case "$r" in "JID|cov2dprobe|COMPLETED|"*|"JID|cov2dprobe|FAILED|"*|"JID|cov2dprobe|CANCELLED"*|"JID|cov2dprobe|TIMEOUT|"*|"JID|cov2dprobe|OUT_OF_MEMORY|"*|"JID|cov2dprobe|NODE_FAIL|"*|"JID|cov2dprobe|BOOT_FAIL|"*|"JID|cov2dprobe|PREEMPTED|"*|"JID|cov2dprobe|DEADLINE|"*) exit 0 ;; esac; fi; sleep 20; done; exit 1'
"${SSH[@]}" "$HOST" "${WAIT//JID/$JID}" < /dev/null > "$OUT/sacct-wait.txt" 2>&1; wrc=$?
if [ $wrc -ne 0 ]; then
  log "job $JID not terminal within 40 min: scancel and wait"
  "${SSH[@]}" "$HOST" "scancel $JID; ${WAIT//JID/$JID}" < /dev/null >> "$OUT/sacct-wait.txt" 2>&1 \
    || refuse 7 "job $JID still not terminal after scancel: check sacct; nothing cleaned up"
fi
JOB_LIVE=0
final=$(tail -1 "$OUT/sacct-wait.txt")
JOB_OK=0
case "$final" in *" rc=0 $JID|cov2dprobe|COMPLETED|0:0|"*) JOB_OK=1 ;; esac
log "job $JID final: $final (ok=$JOB_OK)"
step 8-fetch
"${SSH[@]}" "$HOST" "f=$P/out/compute-$JID.out; test -f \$f && test ! -L \$f && cat \$f" < /dev/null > "$OUT/node-compute.txt" 2>&1 \
  || refuse 6 "fetch compute output"
step 9-sweep
"${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B $P/code/noatime_probe.py sweep login dtn compute" < /dev/null \
  > "$OUT/sweep.txt" 2>&1 || refuse 7 "sweep"
step 10-guard
"${SSH[@]}" "$HOST" bash -s < "$OUT/guard.sh" > "$OUT/guard-post.txt" 2>&1; grc=$?
step 11-cleanup
cleanup_now; crc=$?
SETUP_DONE=0
python3 -I -B "$CODE/noatime_probe.py" classify "$OUT" > "$OUT/classify.txt" 2>&1; krc=$?
GATES=0
REPRO=$(cat "$OUT/repro.txt" 2>/dev/null)
# the per-node gate (director 2026-12-01): the table binds only if, on dtn and on compute, the SAC control moved at
# every observation, so that node's remote-SAC verdict is UNSAFE or SAFE
ROK=1
for lab in dtn compute; do
  case "$(grep "^REPRO $lab " "$OUT/repro.txt" 2>/dev/null)" in "REPRO $lab UNSAFE"|"REPRO $lab SAFE") ;; *) ROK=0 ;; esac
done
[ "$(wc -l < "$OUT/repro.txt" 2>/dev/null | tr -d ' ')" = 2 ] || ROK=0
[ $JOB_OK = 1 ] && [ $grc -eq 0 ] && grep -qx 'GUARD CLEAR' "$OUT/guard-post.txt" && [ $crc -eq 0 ] && [ $krc -eq 0 ] \
  && [ $ROK = 1 ] && GATES=1
[ $GATES = 1 ] || { [ -f "$OUT/table.tsv" ] && mv "$OUT/table.tsv" "$OUT/table-NOT-BINDING.tsv"; }
log "job ok $JOB_OK; guard-post rc $grc; cleanup rc $crc; classify rc $krc; $(echo ${REPRO:-REPRO none}); gates $GATES; utc-end $(date -u +%FT%TZ)"
(cd "$OUT" && shasum -a 256 $(ls | grep -v '^SHA256SUMS$') > SHA256SUMS) || { echo "REFUSED: SHA256SUMS"; exit 8; }
[ $GATES = 1 ] || exit 8
echo "NOATIME-PROBE OK out=$OUT"
