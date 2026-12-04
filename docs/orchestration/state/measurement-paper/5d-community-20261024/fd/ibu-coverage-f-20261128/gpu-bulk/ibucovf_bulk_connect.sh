#!/bin/bash
# IBUCOV-F bulk (BINDING-3 amendment 5) on m3246_g (IBUCOVF_ROUTE=gpu) or m3246 (IBUCOVF_ROUTE=cpu). Each mode is ONE
# connect, on its own GO, after cov2d's ack. Every mode first requires the 12-02 stage receipt (its SHA256SUMS at the
# pinned digest and verifying; staged-check GO; remap-check GO): the protected reads happened only there.
#   smoke        (gpu) the fence; no ibucovf_gpu_smoke before (the log, sacct since 2026-11-24, squeue); the GPU gate;
#                the deploy at M; the 19 staged copies in place (remote stat); <namespace>/out-smoke created; the smoke
#                job submitted: two C08 replica units on two concurrent lanes, 15 min       (0.25 GPU node-h held)
#   fetch-smoke  its sacct row (COMPLETED 0:0, gpu_regular, m3246_g, gres/gpu); steps .0 and .1 COMPLETED 0:0 with
#                (sacct -o JobID,JobName,State,ExitCode,Start,End,Elapsed: the recorded order of EAVAIL139's 62487548 row)
#                OVERLAPPING Start-End intervals; the two .done files fetched at the node's digests, both PASS. Writes
#                smoke-verdict.txt "SMOKE PASS <jid>". Serial lanes STOP: no bulk                        (0 node-h)
#                The smoke connect first runs sbatch --test-only of bulk job 1 with -q premium (no cost): accepted
#                writes qos-path.txt "premium", anything else "regular" (amendment 5, the director's premium ruling).
#                fetch-smoke (IBUCOVF_SMOKE_SUBMIT_DIR = the smoke OUT) carries qos-path.txt into its own OUT.
#   bulk         (gpu: a passing smoke and its qos-path.txt, IBUCOVF_SMOKE_DIR) the fence; the gate with every plan
#                job charged at its QOS's factor (premium 2, regular 1) against the GPU cap; the deploy at M;
#                the staged copies; <namespace>/out-bulk created; each plan job submitted and logged; prints one
#                "<jid> <name>" line per job, also in exempt-pairs.txt (cov2d's guard rev 7)  (the plan's held node-h)
#   fetch-bulk   every plan job's sacct row by route; per job, its products and SHA256SUMS-<jid> fetched O_NOATIME,
#                extracted at their digests, merged into x/units with one SHA256SUMS; bound.json for the readout
# usage: IBUCOVF_ROUTE=gpu|cpu ibucovf_bulk_connect.sh MODE OUT_DIR M [--check-only]
# Exit codes: 0 OK; 2 usage; 3 a local gate; 4 the cert; 5 the fence, the gate or a sacct row; 6 a connect;
#             7 a remote or local check (fetch-smoke: the lanes ran serially).
umask 077
set -C
MODE=${1:-}; OUT=${2:-}; M=${3:-}; FLAG=${4:-}
case "$MODE" in smoke|fetch-smoke|bulk|fetch-bulk) ;; *) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;; esac
[ -n "$OUT" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: usage: MODE OUT_DIR M [--check-only]"; exit 2; }
case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag '$FLAG'"; exit 2 ;; esac
[ "$#" -le 4 ] || { echo "REFUSED: too many arguments"; exit 2; }
ROUTE=${IBUCOVF_ROUTE:-}
case "$ROUTE" in gpu|cpu) ;; *) echo "REFUSED: IBUCOVF_ROUTE must be gpu or cpu"; exit 2 ;; esac
case "$MODE" in smoke|fetch-smoke) [ "$ROUTE" = gpu ] || { echo "REFUSED: $MODE is for the gpu route only"; exit 2; } ;; esac

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
P=$(cd "$D/.." && pwd -P) || { echo "REFUSED: cannot resolve the package directory"; exit 3; }
GPU=$D/ibucovf_gpu.py; BULK=$D/ibucovf_bulk.py; DECIDE=$P/ibucov_f_decide.py; JOBS=$P/ibucov_f_jobs.py
REMOTE=$P/ibucov_f_remote.py; CONFIG=$P/config.json; PLAN=$D/bulk-plan-$ROUTE.json
GPU_SHA=aa8d9968fd11852459fcfc828133d645a5810ae52ff8ad33b03b46069a765c0b
BULK_SHA=a18270695d2666fa606725b00ea1fea03f7b7172763015052e54c49a0847e2f4
PLAN_GPU_SHA=711f9280ecef5a9d8c8e689879c9b5957c855c5a1d65625cb1a8a3a76d26d382
PLAN_CPU_SHA=1e6870b72cf13e543e25d9c04b4c508d3e84f386359dde6532ae9c21a9f934dc
DECIDE_SHA=a080e7ac9dd796bc96044814d7888cf642e3a31c9ff236ce852df9064b58d833
JOBS_SHA=2ab9db705b5d4ebde189ef52a630b172eb19a4e2bd8b355d66c363b0b42e38f2
REMOTE_SHA=697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892
CONFIG_SHA=b0a70cc3c21325bc08121e5f6c5a55526471749e45a221ac15332c6554cc2e38
STAGE=$P/receipts/connects-20261202/stage-20261202T130521Z
STAGE_SUMS_SHA=e51f400ae4f70b664acc717a0498deb0be29b17be4945eaf0d1b097deea0b66c
GPU_NODE_BILLING=128   # measured: job 62555107's AllocTRES billing=128 (receipts/connects-20261204/fetch-repro-20261204T002721Z/)
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
HERE_REL=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128
GPU_SINCE=2026-11-24T00:00:00   # GPU use was first allowed on 2026-11-24: no GPU-family job can be older
SMOKE=ibucovf_gpu_smoke
SMOKE_LIMIT_S=900
SMOKE_UNITS="rep_G18_s48_1 rep_G18_s51_1"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
refuse() { echo "REFUSED: $2"; exit "$1"; }
row_ok() {  # FILE JID NAME ROLE: one 8-field sacct row, that job and name, COMPLETED 0:0, and by ROLE:
            #   cpu  QOS exactly regular or regular_1 (the recorded spelling), Account m3246
            #   gpu  QOS exactly the pin given as the 5th argument, gpu_regular (the recorded 62555107 row) or
            #        gpu_premium (the premium path; no recorded row: fails closed), Account m3246_g, a gres/gpu=N item
  python3 -I -B -c '
import re, sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
role = sys.argv[4]
ok = len(rows) == 1 and len(rows[0]) == 8 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0"
if ok and role == "cpu":
    ok = rows[0][5] in ("regular", "regular_1") and rows[0][6] == "m3246"
elif ok and role == "gpu":
    ok = len(sys.argv) == 6 and sys.argv[5] in ("gpu_regular", "gpu_premium") and rows[0][5] == sys.argv[5] \
        and rows[0][6] == "m3246_g" \
        and any(re.fullmatch(r"gres/gpu=[1-9][0-9]*", x) for x in rows[0][7].split(","))
else:
    ok = False
sys.exit(0 if ok else 1)' "$@"
}
pin() { local s; s=$(shasum -a 256 "$1") && [ "${s%% *}" = "$2" ] || refuse 3 "$(basename "$1") is not $2 (${s%% *})"; }
WALL=180     # local wall (s) on each remote call: TERM, then KILL 10 s later
FETCH_WALL=900   # the per-job fetch of fetch-bulk only (about 1000 files a job), under the same TERM/KILL rule
walled() {   # walled NAME IN OUT ERR CMD...: CMD in the background, stdin IN, stdout OUT, stderr ERR (ERR = OUT merges)
  local name=$1 in=$2 out=$3 err=$4 pid wd rc; shift 4
  if [ "$err" = "$out" ]; then "$@" < "$in" > "$out" 2>&1 & else "$@" < "$in" > "$out" 2> "$err" & fi
  pid=$!
  (   # the watchdog: sleeps WALL s unless cancelled; then TERM, and KILL 10 s later, each recorded
    trap 'kill "$s" 2>/dev/null; exit 0' TERM
    sleep "$WALL" & s=$!; wait "$s"
    kill -0 "$pid" 2>/dev/null || exit 0
    echo "local wall ${WALL} s on $name: TERM $pid at $(date -u +%FT%TZ)" >> "$OUT/local-wall.txt"
    kill -TERM "$pid" 2>/dev/null; sleep 10
    if kill -0 "$pid" 2>/dev/null; then echo "KILL $pid at $(date -u +%FT%TZ)" >> "$OUT/local-wall.txt"; kill -KILL "$pid" 2>/dev/null; fi
  ) & wd=$!
  wait "$pid"; rc=$?
  kill -TERM "$wd" 2>/dev/null; wait "$wd" 2>/dev/null
  if grep -q " on $name: TERM $pid " "$OUT/local-wall.txt" 2>/dev/null; then return 124; fi
  return "$rc"
}

# --- local gates
pin "$GPU" "$GPU_SHA"; pin "$BULK" "$BULK_SHA"; pin "$DECIDE" "$DECIDE_SHA"; pin "$JOBS" "$JOBS_SHA"
pin "$REMOTE" "$REMOTE_SHA"; pin "$CONFIG" "$CONFIG_SHA"
if [ "$ROUTE" = gpu ]; then pin "$PLAN" "$PLAN_GPU_SHA"; else pin "$PLAN" "$PLAN_CPU_SHA"; fi
[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"
st=$(git -C "$D" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"
[ -n "${IBUCOVF_LOG:-}" ] || refuse 3 "IBUCOVF_LOG (the submission log) is required"
LOG=$IBUCOVF_LOG
[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"
# the stage receipt (cov2d's condition 2: the protected reads happened only in that connect, closed before any submit)
[ -d "$STAGE" ] && [ ! -L "$STAGE" ] || refuse 3 "no stage receipt at $STAGE"
pin "$STAGE/SHA256SUMS" "$STAGE_SUMS_SHA"
( cd "$STAGE" && shasum -a 256 -c -s SHA256SUMS ) || refuse 3 "the stage receipt does not verify against its SHA256SUMS"
[ "$(cat "$STAGE/staged-check.txt")" = "GO: 18 copies staged at their digests" ] || refuse 3 "the stage receipt's staged-check is not GO"
[ "$(head -c 4 "$STAGE/remap-check.txt")" = "GO: " ] || refuse 3 "the stage receipt's remap-check is not GO"
if [ "$MODE" != smoke ]; then [ -f "$LOG" ] || refuse 3 "no submission log"; fi
if [ "$MODE" = fetch-smoke ] || { [ "$MODE" = bulk ] && [ "$ROUTE" = gpu ]; }; then
  SJ=$(awk -v n="$SMOKE" '$3 == n {print $1}' "$LOG")
  [[ "$SJ" =~ ^[0-9]+$ ]] || refuse 3 "not exactly one logged $SMOKE job"
fi
if [ "$MODE" = bulk ] && [ "$ROUTE" = gpu ]; then
  [ -n "${IBUCOVF_SMOKE_DIR:-}" ] || refuse 3 "IBUCOVF_SMOKE_DIR (the passing fetch-smoke OUT) is required on the gpu route"
  [ -f "$IBUCOVF_SMOKE_DIR/smoke-verdict.txt" ] && [ ! -L "$IBUCOVF_SMOKE_DIR/smoke-verdict.txt" ] \
      && [ "$(cat "$IBUCOVF_SMOKE_DIR/smoke-verdict.txt")" = "SMOKE PASS $SJ" ] \
      || refuse 3 "no passing smoke: smoke-verdict.txt is not 'SMOKE PASS $SJ'"
fi
QP=regular; PIN=gpu_regular      # the QOS path: the cpu route is always regular
if { [ "$MODE" = bulk ] || [ "$MODE" = fetch-bulk ]; } && [ "$ROUTE" = gpu ]; then
  [ -n "${IBUCOVF_SMOKE_DIR:-}" ] || refuse 3 "IBUCOVF_SMOKE_DIR (the qos path's one recorded source) is required on the gpu route"
  [ -f "$IBUCOVF_SMOKE_DIR/qos-path.txt" ] && [ ! -L "$IBUCOVF_SMOKE_DIR/qos-path.txt" ] || refuse 3 "no qos-path.txt in IBUCOVF_SMOKE_DIR"
  QPP=$(python3 -I -B "$BULK" qos-path "$IBUCOVF_SMOKE_DIR/qos-path.txt") || refuse 3 "the qos path: $QPP"
  QP=${QPP%% *}; PIN=${QPP#* }
fi
if [ "$MODE" = fetch-smoke ]; then
  SD=${IBUCOVF_SMOKE_SUBMIT_DIR:-}
  [ -n "$SD" ] || refuse 3 "IBUCOVF_SMOKE_SUBMIT_DIR (the smoke connect's OUT) is required"
  [ "$(cat "$SD/exempt-pairs.txt" 2>/dev/null)" = "$SJ $SMOKE" ] || refuse 3 "the smoke OUT's exempt-pairs.txt is not '$SJ $SMOKE'"
  [ -f "$SD/qos-path.txt" ] && [ ! -L "$SD/qos-path.txt" ] || refuse 3 "no qos-path.txt in the smoke OUT"
  QPP=$(python3 -I -B "$BULK" qos-path "$SD/qos-path.txt") || refuse 3 "the qos path: $QPP"
  QP=${QPP%% *}
fi
NS=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["namespace"])' "$CONFIG") || refuse 3 "config"
[[ "$NS" =~ ^/pscratch/sd/j/josephrb/ibucov-f-[a-z0-9-]+$ ]] || refuse 3 "namespace $NS"
echo "local gates passed: route $ROUTE, gpu $GPU_SHA, bulk $BULK_SHA, plan $(shasum -a 256 "$PLAN" | cut -c1-64), M $M"

left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    || refuse 4 "the NERSC cert could not be read"
[ "$left" -gt 1800 ] 2>/dev/null || refuse 4 "the NERSC cert has under 1800 s left ($left)"
echo "cert: ${left} s left"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

mkdir "$OUT" || refuse 3 "OUT_DIR $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt" || refuse 3 "start_utc.txt"
W=$(shasum -a 256 "$0") || refuse 3 "the wrapper's sha256"
{ echo "route $ROUTE"; echo "gpu $GPU_SHA"; echo "bulk $BULK_SHA"; echo "plan $(shasum -a 256 "$PLAN" | cut -c1-64)";
  echo "decide $DECIDE_SHA"; echo "jobs $JOBS_SHA"; echo "remote $REMOTE_SHA"; echo "config $CONFIG_SHA";
  echo "stage $STAGE_SUMS_SHA"; echo "M $M"; echo "wrapper ${W%% *}"; echo "qos-path $QP"; } > "$OUT/code.txt" \
    || refuse 3 "code.txt"

fence() {   # the fence, as the bound pilot's: our own family only in the log, no foreign fenced job queued or running
  walled sacct /dev/null "$OUT/sacct.txt" "$OUT/sacct.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State,ElapsedRaw,AllocTRES\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct.err"
  walled squeue /dev/null "$OUT/squeue.txt" "$OUT/squeue.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"squeue -h -u josephrb -o '%i|%j|%T'\"" || refuse 6 "squeue failed (rc $?; 124 = local wall); see squeue.err"
  python3 -I -B "$DECIDE" fence "$OUT/sacct.txt" "$OUT/squeue.txt" "$LOG" > "$OUT/fence.txt" \
      || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
}
deploy_check() {   # the deploy at M, clean, its unit and config at the bound digests (as repro)
  local UNIT_SHA want
  UNIT_SHA=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["code_sha256"][sys.argv[2] + "/ibucov_f_unit.py"])' \
      "$CONFIG" "$HERE_REL") || refuse 3 "the config has no unit digest"
  walled deploy-check /dev/null "$OUT/deploy-check.txt" "$OUT/deploy-check.txt" "${SSH[@]}" "$HOST" "${RB[*]} \"set -e; git -C $NS/deploy rev-parse HEAD; s=\\\$(git -C $NS/deploy status --porcelain) || exit 1; echo \\\${#s}; sha256sum $NS/deploy/$HERE_REL/ibucov_f_unit.py $NS/deploy/$HERE_REL/config.json\"" \
      || refuse 6 "the deploy check failed (rc $?; 124 = local wall); see deploy-check.txt"
  want=$(printf '%s\n0\n%s  %s\n%s  %s' "$M" "$UNIT_SHA" "$NS/deploy/$HERE_REL/ibucov_f_unit.py" \
      "$CONFIG_SHA" "$NS/deploy/$HERE_REL/config.json")
  [ "$(cat "$OUT/deploy-check.txt")" = "$want" ] || refuse 7 "the deploy is not M, clean, with the bound unit and config"
}
staged_check() {   # the 19 staged copies (the receipt's staged.txt and remap.txt) are regular files at their sizes
  local SP
  SP=$(python3 -I -B "$BULK" staged-paths "$STAGE/staged.txt" "$STAGE/remap.txt") || refuse 3 "staged paths: $SP"
  walled stat "$REMOTE" "$OUT/staged-stat.tsv" "$OUT/staged-stat.err" "${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B - stat $SP" \
      || refuse 6 "the stat of the staged copies failed (rc $?; 124 = local wall); see staged-stat.err"
  python3 -I -B "$BULK" staged-check "$STAGE/staged.txt" "$STAGE/remap.txt" "$OUT/staged-stat.tsv" > "$OUT/staged-check.txt" \
      || refuse 7 "the staged copies: $(head -3 "$OUT/staged-check.txt")"
}
submit_one() {   # submit_one NAME LIMIT_S SCRIPT: put the job file, --test-only, submit; log and print "<jid> <name>"
  local name=$1 lim=$2 sb=$3 jobf raw jid
  walled "test-only-$name" "$sb" "$OUT/test-only-$name.txt" "$OUT/test-only-$name.txt" "${SSH[@]}" "$HOST" "sbatch --test-only" \
      || refuse 6 "sbatch --test-only refused $name (rc $?; 124 = local wall); see test-only-$name.txt"
  jobf="$NS/jobs/$name-$(date -u +%Y%m%dT%H%M%SZ).sbatch"
  echo "$jobf" >> "$OUT/jobfiles.txt" || refuse 3 "jobfiles.txt"
  walled "put-$name" "$sb" "$OUT/put-$name.txt" "$OUT/put-$name.txt" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"set -eC; { test -d $NS/jobs && test ! -L $NS/jobs; } || exit 1; f=$jobf; test ! -L \\\$f; test ! -e \\\$f; cat > \\\$f\"" \
      || refuse 6 "writing $name's script failed (rc $?; 124 = local wall); see put-$name.txt"
  walled "submit-$name" /dev/null "$OUT/submit-$name.txt" "$OUT/submit-$name.err" "${SSH[@]}" "$HOST" "sbatch --parsable $jobf" \
      || refuse 6 "submitting $name failed (rc $?; 124 = local wall); see submit-$name.err. A job may exist unlogged: the next fence refuses on it"
  raw=$(cat "$OUT/submit-$name.txt") || refuse 6 "submit-$name.txt"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw' for $name (an unlogged ibucovf_ job refuses the next fence)"
  jid=${BASH_REMATCH[1]}
  echo "$jid $lim $name" >> "$LOG" || refuse 7 "job $jid ($name) is submitted but the log append failed: log it before any connect"
  echo "$jid $name" >> "$OUT/exempt-pairs.txt" || refuse 7 "job $jid ($name) is submitted and logged, but exempt-pairs.txt failed"
  echo "$jid $name"
}
make_out_dir() {   # make_out_dir SUB: <namespace>/SUB must not exist (nor be a link); then it is created
  walled "mkdir-$1" /dev/null "$OUT/mkdir-$1.txt" "$OUT/mkdir-$1.txt" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"set -eC; { test -d $NS && test ! -L $NS && test ! -L $NS/$1 && test ! -e $NS/$1; } || exit 1; mkdir -m 700 $NS/$1\"" \
      || refuse 6 "$NS/$1 exists, or creating it failed (rc $?; 124 = local wall); see mkdir-$1.txt"
}

case "$MODE" in
smoke)
  [ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  fence
  walled sacct-gpu /dev/null "$OUT/sacct-gpu.txt" "$OUT/sacct-gpu.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -u josephrb -S $GPU_SINCE -o JobID,JobName\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-gpu.err"
  grep -q "$SMOKE" "$LOG" "$OUT/sacct.txt" "$OUT/sacct-gpu.txt" "$OUT/squeue.txt"; g=$?
  [ "$g" = 1 ] || refuse 5 "a smoke job exists already, or a fence file is unreadable (grep $g)"
  python3 -I -B "$GPU" gate "$OUT/sacct.txt" "$LOG" "$GPU_NODE_BILLING" "$SMOKE_LIMIT_S" > "$OUT/gate.txt" \
      || refuse 5 "the GPU gate: $(tail -1 "$OUT/gate.txt")"
  echo "fence and gate clear at $(date -u +%T)Z"
  deploy_check
  staged_check
  # the premium probe (no cost): bulk job 1 rendered with -q premium, --test-only under the wall
  python3 -I -B "$BULK" jobs "$PLAN" > "$OUT/jobs.txt" || refuse 3 "the plan's jobs"
  J1=$(awk 'NR == 1 {print $1}' "$OUT/jobs.txt")
  python3 -I -B "$BULK" sbatch "$PLAN" "$J1" "$CONFIG" "$M" premium > "$OUT/premium-test.sbatch" || refuse 3 "the premium probe script"
  if walled test-only-premium "$OUT/premium-test.sbatch" "$OUT/test-only-premium.txt" "$OUT/test-only-premium.txt" \
      "${SSH[@]}" "$HOST" "sbatch --test-only" && grep -q "to start at" "$OUT/test-only-premium.txt"; then
    QP=premium
  else
    QP=regular
  fi
  echo "$QP" > "$OUT/qos-path.txt" || refuse 3 "qos-path.txt"
  echo "QOS path: $QP"
  python3 -I -B "$BULK" smoke-sbatch "$CONFIG" "$M" > "$OUT/$SMOKE.sbatch" || refuse 3 "the smoke script"
  make_out_dir out-smoke
  submit_one "$SMOKE" "$SMOKE_LIMIT_S" "$OUT/$SMOKE.sbatch"
  ;;
fetch-smoke)
  walled sacct-smoke /dev/null "$OUT/sacct-smoke.txt" "$OUT/sacct-smoke.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -j $SJ -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-smoke.err"
  echo "sacct row of $SMOKE $SJ: $(head -3 "$OUT/sacct-smoke.txt")"
  row_ok "$OUT/sacct-smoke.txt" "$SJ" "$SMOKE" gpu gpu_regular \
      || refuse 5 "job $SJ is not one COMPLETED 0:0 $SMOKE row with QOS gpu_regular, m3246_g and gres/gpu: $(head -2 "$OUT/sacct-smoke.txt")"
  walled sacct-steps /dev/null "$OUT/sacct-steps.txt" "$OUT/sacct-steps.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -n -P -j $SJ -o JobID,JobName,State,ExitCode,Start,End,Elapsed\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-steps.err"
  cat "$OUT/sacct-steps.txt"
  python3 -I -B "$BULK" steps "$OUT/sacct-steps.txt" "$SJ" > "$OUT/steps.txt" \
      || refuse 7 "$(grep -h '^STOP' "$OUT/steps.txt" || head -2 "$OUT/steps.txt")"
  set -- $SMOKE_UNITS
  walled fetch "$REMOTE" "$OUT/smoke.tar" "$OUT/fetch.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"/usr/bin/python3 -I -B - fetch $NS out-smoke $1.done $2.done SHA256SUMS-$SJ\"" \
      || refuse 6 "the fetch failed (rc $?; 124 = local wall); see fetch.err"
  [ "$(tail -n 1 "$OUT/fetch.err")" = "FETCH-DONE 3 files" ] || refuse 7 "the fetch did not finish"
  mkdir -m 700 "$OUT/smoke" || refuse 3 "OUT/smoke"
  python3 -I -B -c '
import hashlib, json, os, sys, tarfile
tar, dest, jid = sys.argv[1:4]
units = sys.argv[4:]
want = {u + ".done" for u in units} | {"SHA256SUMS-" + jid, "MANIFEST.tsv"}
got = {}
with tarfile.open(tar) as t:
    for m in t.getmembers():
        if not m.isreg() or m.name not in want or m.name in got:
            sys.exit("REFUSED: tar member %r" % m.name)
        got[m.name] = t.extractfile(m).read()
if set(got) != want:
    sys.exit("REFUSED: the tar holds %s" % sorted(got))
man = {r.split("\t")[0]: r.split("\t")[2] for r in got["MANIFEST.tsv"].decode().splitlines()}
node = {ln[66:]: ln[:64] for ln in got["SHA256SUMS-" + jid].decode().splitlines()}
if man.get("SHA256SUMS-" + jid) != hashlib.sha256(got["SHA256SUMS-" + jid]).hexdigest():
    sys.exit("REFUSED: SHA256SUMS-%s is not at the digest the fetch recorded" % jid)
for u in units:
    b = got[u + ".done"]
    h = hashlib.sha256(b).hexdigest()
    if man.get(u + ".done") != h or node.get(u + ".done") != h:
        sys.exit("REFUSED: %s.done is not at the digest the node and the fetch recorded" % u)
    d = json.loads(b)
    if d.get("unit") != u or d.get("verdict") != "PASS":
        sys.exit("REFUSED: %s.done is not its own PASS (%r, %r)" % (u, d.get("unit"), d.get("verdict")))
for n, b in got.items():
    fd = os.open(os.path.join(dest, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
    with os.fdopen(fd, "wb") as f:
        f.write(b)
print("both smoke units PASS")' "$OUT/smoke.tar" "$OUT/smoke" "$SJ" $SMOKE_UNITS > "$OUT/extract.txt" 2>&1 \
      || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
  echo "$QP" > "$OUT/qos-path.txt" || refuse 3 "qos-path.txt"
  echo "SMOKE PASS $SJ" > "$OUT/smoke-verdict.txt" || refuse 3 "smoke-verdict.txt"
  echo "SMOKE PASS $SJ"
  ;;
bulk)
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  python3 -I -B "$BULK" jobs "$PLAN" > "$OUT/jobs.txt" || refuse 3 "the plan's jobs"
  NEXT=$(awk '{s += $2} END {print s + 0}' "$OUT/jobs.txt")
  NJ=$(wc -l < "$OUT/jobs.txt" | tr -d ' ')
  [ "$NJ" -ge 1 ] && [ "$NEXT" -gt 0 ] || refuse 3 "an empty plan"
  fence
  if grep -q "_bulk_" "$LOG" "$OUT/sacct.txt" "$OUT/squeue.txt"; then refuse 5 "a bulk job exists already"; fi
  if [ "$ROUTE" = gpu ]; then
    CHARGED=$(python3 -I -B "$BULK" charged "$PLAN" "$QP") || refuse 3 "the charged limits"
    echo "the bulk's limits charged at the $QP factor: $CHARGED s"
    python3 -I -B "$GPU" gate "$OUT/sacct.txt" "$LOG" "$GPU_NODE_BILLING" "$CHARGED" > "$OUT/gate.txt" \
        || refuse 5 "the GPU gate: $(tail -1 "$OUT/gate.txt")"
  else
    python3 -I -B -c '
import sys
sys.path.insert(0, sys.argv[1]); import ibucov_f_jobs as j
log = {}
for ln in open(sys.argv[3]).read().splitlines():
    if ln.strip():
        jid, lim, _n = ln.split()
        log[jid] = int(lim)
nxt = [{"state": "PENDING", "limit_s": int(l.split()[1]), "elapsed_s": 0, "nodes": 1.0}
       for l in open(sys.argv[4]).read().splitlines() if l.strip()]
g = j.gate(j.attempts_from(open(sys.argv[2]).read().splitlines(), log) + nxt)
print(g)
print("GO: within the CPU cap" if g["pass"] else "REFUSED: the CPU cap")
sys.exit(0 if g["pass"] else 5)' "$P" "$OUT/sacct.txt" "$LOG" "$OUT/jobs.txt" > "$OUT/gate.txt" 2>&1 \
        || refuse 5 "the CPU gate: $(tail -1 "$OUT/gate.txt")"
  fi
  echo "fence and gate clear at $(date -u +%T)Z"
  deploy_check
  staged_check
  make_out_dir out-bulk
  while read -r name lim; do
    python3 -I -B "$BULK" sbatch "$PLAN" "$name" "$CONFIG" "$M" "$QP" > "$OUT/$name.sbatch" || refuse 3 "the script of $name"
    submit_one "$name" "$lim" "$OUT/$name.sbatch"
  done < "$OUT/jobs.txt"
  [ "$(wc -l < "$OUT/exempt-pairs.txt" | tr -d ' ')" = "$NJ" ] || refuse 7 "exempt-pairs.txt does not hold $NJ jobs"
  ;;
fetch-bulk)
  python3 -I -B "$BULK" jobs "$PLAN" > "$OUT/jobs.txt" || refuse 3 "the plan's jobs"
  ROLE=$ROUTE
  : > "$OUT/jobmap.tsv" || refuse 3 "jobmap.tsv"
  while read -r name lim; do
    [ "$(awk -v n="$name" '$3 == n' "$LOG" | wc -l | tr -d ' ')" = 1 ] || refuse 3 "$name is not logged exactly once"
    jid=$(awk -v n="$name" '$3 == n {print $1}' "$LOG")
    [[ "$jid" =~ ^[0-9]+$ ]] || refuse 3 "$name's logged id '$jid'"
    printf '%s\t%s\n' "$name" "$jid" >> "$OUT/jobmap.tsv"
  done < "$OUT/jobs.txt"
  while IFS=$'\t' read -r name jid; do
    walled "sacct-$name" /dev/null "$OUT/sacct-$name.txt" "$OUT/sacct-$name.err" "${SSH[@]}" "$HOST" \
        "${RB[*]} \"sacct -X -n -P -j $jid -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\"" \
        || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-$name.err"
    echo "sacct row of $name $jid: $(head -3 "$OUT/sacct-$name.txt")"
    if [ "$ROLE" = gpu ]; then rok=(gpu "$PIN"); else rok=(cpu); fi
    row_ok "$OUT/sacct-$name.txt" "$jid" "$name" "${rok[@]}" \
        || refuse 5 "job $jid is not one COMPLETED 0:0 $name row for the $ROUTE route: $(head -2 "$OUT/sacct-$name.txt")"
  done < "$OUT/jobmap.tsv"
  mkdir -m 700 "$OUT/tar" "$OUT/x" || refuse 3 "OUT/tar, OUT/x"
  while IFS=$'\t' read -r name jid; do
    NAMES=$(python3 -I -B "$BULK" names "$PLAN" "$name") || refuse 3 "the product names of $name"
    n=$(( $(echo $NAMES | wc -w) + 1 ))
    WALL=$FETCH_WALL walled "fetch-$name" "$REMOTE" "$OUT/tar/$jid.tar" "$OUT/fetch-$jid.err" "${SSH[@]}" "$HOST" \
        "${RB[*]} \"/usr/bin/python3 -I -B - fetch $NS out-bulk $NAMES SHA256SUMS-$jid\"" \
        || refuse 6 "the fetch of $name failed (rc $?; 124 = local wall); see fetch-$jid.err"
    [ "$(tail -n 1 "$OUT/fetch-$jid.err")" = "FETCH-DONE $n files" ] || refuse 7 "the fetch of $name did not finish"
    python3 -I -B -c '
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1]); import ibucov_f_decide as d
print(len(d.extract(sys.argv[2], Path(sys.argv[3]), "SHA256SUMS-" + sys.argv[4])), "files")' \
        "$P" "$OUT/tar/$jid.tar" "$OUT/x/$jid" "$jid" > "$OUT/extract-$jid.txt" 2>&1 \
        || refuse 7 "extract of $name: $(tail -1 "$OUT/extract-$jid.txt")"
  done < "$OUT/jobmap.tsv"
  python3 -I -B -c '
import json, sys
m = dict(l.split("\t") for l in open(sys.argv[1]).read().splitlines() if l.strip())
json.dump(m, open(sys.argv[2], "x"), sort_keys=True)
json.dump({"jobs": sorted(m.values()), "deploy_head": sys.argv[3]}, open(sys.argv[4], "x"), sort_keys=True)' \
      "$OUT/jobmap.tsv" "$OUT/jobmap.json" "$M" "$OUT/bound.json" || refuse 3 "jobmap.json, bound.json"
  python3 -I -B "$BULK" merge "$PLAN" "$OUT/jobmap.json" "$OUT/x" > "$OUT/merge.txt" \
      || refuse 7 "merge: $(tail -1 "$OUT/merge.txt")"
  cat "$OUT/merge.txt"
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "IBUCOV-F bulk $MODE ($ROUTE) OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
exit 0
