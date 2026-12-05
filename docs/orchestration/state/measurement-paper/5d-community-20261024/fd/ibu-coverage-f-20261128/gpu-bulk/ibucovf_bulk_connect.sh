#!/bin/bash
# IBUCOV-F bulk (BINDING-3 amendment 5, rev 4.1) on m3246_g (IBUCOVF_ROUTE=gpu) or m3246 (IBUCOVF_ROUTE=cpu). Each mode
# is ONE connect, on its own GO, after cov2d's ack. Every mode first requires: the 12-02 stage receipt (its SHA256SUMS
# at the pinned digest and verifying; staged-check and remap-check GO); the submission log parsed strictly (one
# snapshot feeds every later read); and every submit intent reconciled with a logged job.
#   smoke        (gpu) the fence; no ibucovf_gpu_smoke before (exact names: the log, sacct since 2026-11-24, squeue);
#                the GPU gate; the deploy at M; the 19 staged copies in place (remote stat); a zero-cost --test-only
#                of bulk job 1 at --qos=premium records qos-path.txt (premium only on rc 0 with a start estimate);
#                <namespace>/out-smoke created; the smoke job submitted (two C08 replica units on two concurrent
#                lanes, 1:05:00, regular)                                                      (1.08 GPU node-h held)
#   fetch-smoke  (IBUCOVF_SMOKE_SUBMIT_DIR = the smoke OUT, whose verified submit record and recorded premium probe
#                are required; the QOS path is derived from that probe) its sacct row (COMPLETED 0:0, gpu_regular, m3246_g,
#                gres/gpu=4); steps .0 and .1 COMPLETED 0:0 with OVERLAPPING Start-End (sacct -o JobID,JobName,State,
#                ExitCode,Start,End,Elapsed: the recorded order of 62487548); the deploy at M; the two .done fetched at
#                the node's digests, both PASS by this job at M. Writes smoke-verdict.json (jid, pair, steps, QOS path,
#                plan sha, deploy). Serial lanes STOP: no bulk                                            (0 node-h)
#   bulk         (gpu: IBUCOVF_SMOKE_VERDICT = that verdict, committed and clean in its own checkout) the fence; no
#                plan job already present; the gate with every plan job charged at its QOS's factor (premium 2,
#                regular 1); the deploy at M; the staged copies; <namespace>/out-bulk created; each plan job: an
#                intent line, --test-only, upload, then ONE remote call that unsets SBATCH_*/SLURM_*, checks (status
#                captured) that no job of that name is queued or recorded, copies the upload privately, checks the
#                copy's sha256 and submits it with every directive on the command line; the reply must be a bare id;
#                squeue (up to 3 polls) must then show exactly the plan, or the job is cancelled, confirmed CANCELLED,
#                and the connect stops. Only then: one "<jid> <name>" per job, in exempt-pairs.txt and submit-record.tsv
#   fetch-bulk   (IBUCOVF_BULK_DIR = the bulk OUT; gpu: IBUCOVF_SMOKE_VERDICT) the pairs against the log, the QOS of
#                the submit record against the verdict's; each job's sacct row (exact QOS pin, account, gres/gpu=4,
#                COMPLETED 0:0); the deploy at M; per job, its products fetched O_NOATIME, extracted at their
#                digests, merged into x/units with one SHA256SUMS; every marker checked (unit, PASS, job, M, digests,
#                read_unit); bound.json only after that
# usage: IBUCOVF_ROUTE=gpu|cpu ibucovf_bulk_connect.sh MODE OUT_DIR M [--check-only]
# Exit codes: 0 OK; 2 usage; 3 a local gate; 4 the cert; 5 the fence, the gate or a sacct row; 6 a connect or a
#             cancelled mismatching submit; 7 a remote or local check (fetch-smoke: the lanes ran serially);
#             8 a mismatching submit was cancelled but is NOT confirmed CANCELLED (it may still be live).
umask 077
set -C
set -o pipefail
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
GPU_SHA=e03fc849a468205bdc876c71ff7f0aeffccff9bf4b4833b8366f5da04cbf9f9e
BULK_SHA=f24548fea47ce10cdadb10fe12656db49d2bcbf0306f2f8525f025bd5a679cac
PLAN_GPU_SHA=711f9280ecef5a9d8c8e689879c9b5957c855c5a1d65625cb1a8a3a76d26d382
PLAN_CPU_SHA=1e6870b72cf13e543e25d9c04b4c508d3e84f386359dde6532ae9c21a9f934dc
DECIDE_SHA=a080e7ac9dd796bc96044814d7888cf642e3a31c9ff236ce852df9064b58d833
JOBS_SHA=2ab9db705b5d4ebde189ef52a630b172eb19a4e2bd8b355d66c363b0b42e38f2
REMOTE_SHA=697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892
CONFIG_SHA=b0a70cc3c21325bc08121e5f6c5a55526471749e45a221ac15332c6554cc2e38
READOUT_SHA=fa0317ec8705f239ca94c987f832f948cd67064c89323affd5770f011fd78433
CORE_SHA=f5534316e02b9b2a3c2cd38576907f73cb866fe4186eb3471f0650067f885f6f
STAGE=$P/receipts/connects-20261202/stage-20261202T130521Z
STAGE_SUMS_SHA=e51f400ae4f70b664acc717a0498deb0be29b17be4945eaf0d1b097deea0b66c
GPU_NODE_BILLING=128   # measured: job 62555107's AllocTRES billing=128 (receipts/connects-20261204/fetch-repro-20261204T002721Z/)
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
HERE_REL=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128
GPU_SINCE=2026-11-24T00:00:00   # GPU use was first allowed on 2026-11-24: no GPU-family job can be older
SMOKE=ibucovf_gpu_smoke
SMOKE_LIMIT_S=3900   # the director's ruling: 1:05:00, so the smoke's squeue %l row has the H:MM:SS form
SMOKE_UNITS="rep_G18_s48_1 rep_G18_s51_1"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
refuse() { echo "REFUSED: $2"; exit "$1"; }
row_ok() {  # FILE JID NAME ROLE [PIN]: one 8-field sacct row, that job and name, COMPLETED 0:0, and by ROLE:
            #   cpu  QOS exactly regular or regular_1 (the recorded spelling), Account m3246
            #   gpu  QOS exactly PIN, gpu_regular (the recorded 62555107 row) or gpu_premium (the premium path; no
            #        recorded row: fails closed), Account m3246_g, an AllocTRES item exactly gres/gpu=4 (recorded)
  python3 -I -B -c '
import sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
role = sys.argv[4]
ok = len(rows) == 1 and len(rows[0]) == 8 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0"
if ok and role == "cpu" and len(sys.argv) == 5:
    ok = rows[0][5] in ("regular", "regular_1") and rows[0][6] == "m3246"
elif ok and role == "gpu" and len(sys.argv) == 6:
    ok = sys.argv[5] in ("gpu_regular", "gpu_premium") and rows[0][5] == sys.argv[5] \
        and rows[0][6] == "m3246_g" \
        and "gres/gpu=4" in rows[0][7].split(",")
else:
    ok = False
sys.exit(0 if ok else 1)' "$@"
}
committed() {   # committed DIR FILE...: each FILE tracked and clean at HEAD in DIR's checkout
  local d=$1 f; shift
  for f in "$@"; do
    git -C "$d" ls-files --error-unmatch "$f" > /dev/null 2>&1 && git -C "$d" diff --quiet HEAD -- "$f" || return 1
  done
}
blob() { git -C "$1" show "HEAD:./$2"; }   # blob DIR FILE: FILE's committed bytes (never the working tree)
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
pin "$P/ibucov_f_readout.py" "$READOUT_SHA"; pin "$P/ibucov_f_core.py" "$CORE_SHA"   # read by the marker check (read_unit)
if [ "$ROUTE" = gpu ]; then pin "$PLAN" "$PLAN_GPU_SHA"; PLAN_SHA=$PLAN_GPU_SHA; else pin "$PLAN" "$PLAN_CPU_SHA"; PLAN_SHA=$PLAN_CPU_SHA; fi
[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"
st=$(git -C "$D" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"
if [ "$FLAG" != --check-only ]; then git -C "$D" fetch -q origin || refuse 3 "git fetch origin"; fi
git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"
[ -n "${IBUCOVF_LOG:-}" ] || refuse 3 "IBUCOVF_LOG (the submission log) is required"
LOG=$IBUCOVF_LOG
INTENT=$LOG.intent       # "pending <name> <limit_s>" before every sbatch: the bound log readers never see it
[ ! -L "$LOG" ] && [ ! -L "$INTENT" ] || refuse 3 "the submission log or its intent file is a symlink"
# the stage receipt (cov2d's condition 2: the protected reads happened only in that connect, closed before any submit)
[ -d "$STAGE" ] && [ ! -L "$STAGE" ] || refuse 3 "no stage receipt at $STAGE"
RCK=$(python3 -I -B "$BULK" receipt-check "$STAGE" "$STAGE_SUMS_SHA") || refuse 3 "the stage receipt: $RCK"
if [ "$MODE" != smoke ]; then [ -f "$LOG" ] || refuse 3 "no submission log"; fi
LOGSHA=$(python3 -I -B "$BULK" log-check "$LOG") || refuse 3 "the submission log: $LOGSHA"
IC=$(python3 -I -B "$BULK" intent-check "$INTENT" "$LOG" "$LOGSHA") || refuse 3 "$IC"
NJ=$(python3 -I -B "$BULK" jobs "$PLAN" | wc -l | tr -d ' ') || refuse 3 "the plan's jobs"
[ "$NJ" -ge 1 ] || refuse 3 "an empty plan"
if [ "$MODE" = fetch-smoke ] || { [ "$MODE" = bulk ] && [ "$ROUTE" = gpu ]; }; then
  SJ=$(python3 -I -B "$BULK" log-find "$LOG" "$LOGSHA" "$SMOKE") || refuse 3 "not exactly one logged $SMOKE job: $SJ"
fi
QP=regular; PIN=gpu_regular      # the QOS path: the cpu route is always regular
if { [ "$MODE" = bulk ] || [ "$MODE" = fetch-bulk ]; } && [ "$ROUTE" = gpu ]; then
  V=${IBUCOVF_SMOKE_VERDICT:-}
  [ -n "$V" ] && [ -f "$V" ] && [ ! -L "$V" ] || refuse 3 "IBUCOVF_SMOKE_VERDICT (the committed smoke-verdict.json) is required on the gpu route"
  VD=$(cd "$(dirname "$V")" && pwd -P) || refuse 3 "the verdict's directory"
  [ "$(basename "$V")" = smoke-verdict.json ] || refuse 3 "IBUCOVF_SMOKE_VERDICT must name a smoke-verdict.json"
  committed "$VD" smoke-verdict.json test-only-premium.rc test-only-premium.txt \
      || refuse 3 "the smoke verdict and its probe files are not committed and clean in its checkout"
  [ -n "${SJ:-}" ] || SJ=$(python3 -I -B "$BULK" log-find "$LOG" "$LOGSHA" "$SMOKE") || refuse 3 "not exactly one logged $SMOKE job: $SJ"
  # the committed blob, not the working-tree file
  QP=$(python3 -I -B "$BULK" verdict-check <(blob "$VD" smoke-verdict.json) <(blob "$VD" test-only-premium.rc) \
      <(blob "$VD" test-only-premium.txt) "$SJ" "$M" "$PLAN_SHA") || refuse 3 "the smoke verdict: $QP"
  PIN=$(python3 -I -B -c 'import sys; sys.path.insert(0, sys.argv[1]); import ibucovf_bulk as b; print(b.QOS_PIN[sys.argv[2]])' "$D" "$QP") \
      || refuse 3 "the QOS pin"
fi
if [ "$MODE" = fetch-smoke ]; then
  SD=${IBUCOVF_SMOKE_SUBMIT_DIR:-}
  [ -n "$SD" ] && [ -d "$SD" ] || refuse 3 "IBUCOVF_SMOKE_SUBMIT_DIR (the smoke connect's OUT) is required"
  committed "$SD" exempt-pairs.txt submit-record.tsv test-only-premium.rc test-only-premium.txt \
      || refuse 3 "the smoke OUT's records are not committed and clean in its checkout"
  [ "$(blob "$SD" exempt-pairs.txt)" = "$SJ $SMOKE" ] || refuse 3 "the smoke OUT's exempt-pairs.txt is not '$SJ $SMOKE'"
  # the QOS path is derived from the smoke connect's recorded premium probe (its rc and output), never a token
  QP=$(python3 -I -B "$BULK" probe-qos <(blob "$SD" test-only-premium.rc) <(blob "$SD" test-only-premium.txt)) \
      || refuse 3 "the premium probe record: $QP"
  [ "$(blob "$SD" submit-record.tsv)" = "$(printf '%s\t%s\tm3246_g\tgpu_regular\t1:05:00\t1\tverified' "$SJ" "$SMOKE")" ] \
      || refuse 3 "the smoke OUT has no verified submit record for $SJ"
fi
if [ "$MODE" = fetch-bulk ]; then
  BD=${IBUCOVF_BULK_DIR:-}
  [ -n "$BD" ] && [ -d "$BD" ] || refuse 3 "IBUCOVF_BULK_DIR (the bulk OUT with its pairs and submit record) is required"
  committed "$BD" exempt-pairs.txt submit-record.tsv || refuse 3 "the bulk OUT's pairs and submit record are not committed and clean in its checkout"
fi
NS=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["namespace"])' "$CONFIG") || refuse 3 "config"
[[ "$NS" =~ ^/pscratch/sd/j/josephrb/ibucov-f-[a-z0-9-]+$ ]] || refuse 3 "namespace $NS"
echo "local gates passed: route $ROUTE, gpu $GPU_SHA, bulk $BULK_SHA, plan $PLAN_SHA, log $LOGSHA, M $M"

# the cert must outlast every wall this mode can spend, plus 10 min
case "$MODE" in
  smoke) CALLS=15; FETCHES=0 ;;
  fetch-smoke) CALLS=4; FETCHES=0 ;;
  bulk) CALLS=$((10 + 7 * NJ)); FETCHES=0 ;;
  fetch-bulk) CALLS=$((1 + NJ)); FETCHES=$NJ ;;
esac
NEED=$((CALLS * (WALL + 10) + FETCHES * (FETCH_WALL + 10) + 600))
left=$(TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    || refuse 4 "the NERSC cert could not be read"
[ "$left" -ge "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has $left s left, under the $NEED s this mode's walls can spend"
echo "cert: ${left} s left (need $NEED)"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

if [ "$MODE" = smoke ] || [ "$MODE" = bulk ]; then   # one writer of the log and intent file at a time
  mkdir "$LOG.lock" 2>/dev/null || refuse 3 "the ledger lock $LOG.lock exists (another connect, or a stale lock: a human clears it)"
  trap 'rmdir "$LOG.lock" 2>/dev/null' EXIT
fi
mkdir "$OUT" || refuse 3 "OUT_DIR $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt" || refuse 3 "start_utc.txt"
if [ "$MODE" = smoke ] && [ ! -e "$LOG" ]; then : > "$LOG" || refuse 3 "cannot create the submission log"; fi
cp "$LOG" "$OUT/log.snapshot" && [ "$(python3 -I -B "$BULK" log-check "$OUT/log.snapshot")" = "$LOGSHA" ] \
    || refuse 3 "the submission log changed after its check"
SNAP=$OUT/log.snapshot
W=$(shasum -a 256 "$0") || refuse 3 "the wrapper's sha256"
{ echo "route $ROUTE"; echo "gpu $GPU_SHA"; echo "bulk $BULK_SHA"; echo "plan $PLAN_SHA";
  echo "decide $DECIDE_SHA"; echo "jobs $JOBS_SHA"; echo "remote $REMOTE_SHA"; echo "config $CONFIG_SHA";
  echo "stage $STAGE_SUMS_SHA"; echo "log $LOGSHA"; echo "M $M"; echo "wrapper ${W%% *}"; echo "qos-path $QP"; } > "$OUT/code.txt" \
    || refuse 3 "code.txt"
python3 -I -B "$BULK" jobs "$PLAN" > "$OUT/jobs.txt" || refuse 3 "the plan's jobs"

fence() {   # the fence, as the bound pilot's: our own family only in the log, no foreign fenced job queued or running
  walled sacct /dev/null "$OUT/sacct.txt" "$OUT/sacct.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State,ElapsedRaw,AllocTRES\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct.err"
  walled squeue /dev/null "$OUT/squeue.txt" "$OUT/squeue.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"squeue -h -u josephrb -o '%i|%j|%T'\"" || refuse 6 "squeue failed (rc $?; 124 = local wall); see squeue.err"
  python3 -I -B "$DECIDE" fence "$OUT/sacct.txt" "$OUT/squeue.txt" "$SNAP" > "$OUT/fence.txt" \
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
staged_check() {   # the 19 staged copies: the receipt read ONCE (verified bytes) into staged-plan.tsv, then stat'ed
  local SP
  SP=$(python3 -I -B "$BULK" staged-plan "$STAGE" "$STAGE_SUMS_SHA" "$OUT/staged-plan.tsv") || refuse 3 "staged paths: $SP"
  walled stat "$REMOTE" "$OUT/staged-stat.tsv" "$OUT/staged-stat.err" "${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B - stat $SP" \
      || refuse 6 "the stat of the staged copies failed (rc $?; 124 = local wall); see staged-stat.err"
  python3 -I -B "$BULK" staged-check-plan "$OUT/staged-plan.tsv" "$OUT/staged-stat.tsv" > "$OUT/staged-check.txt" \
      || refuse 7 "the staged copies: $(head -3 "$OUT/staged-check.txt")"
  # rev 4.1: no staged path may pass through a symlinked ancestor (each must resolve to itself)
  walled realpath /dev/null "$OUT/staged-real.txt" "$OUT/staged-real.err" "${SSH[@]}" "$HOST" "realpath -e -- $SP" \
      || refuse 6 "realpath of the staged copies failed (rc $?; 124 = local wall); see staged-real.err"
  python3 -I -B "$BULK" staged-real-check "$OUT/staged-plan.tsv" "$OUT/staged-real.txt" > "$OUT/staged-real-check.txt" \
      || refuse 7 "the staged copies: $(head -3 "$OUT/staged-real-check.txt")"
}
sbatch_opts() {   # sbatch_opts NAME LIMIT_S QOS: every directive on the command line (overrides SBATCH_* and the script)
  if [ "$ROUTE" = cpu ]; then
    printf '%s' "--account=m3246 --qos=$3 --time=$(( $2 / 60 )) --job-name=$1 -N 1 --exclusive --no-requeue -C cpu"
  else
    printf '%s' "--account=m3246_g --qos=$3 --time=$(( $2 / 60 )) --job-name=$1 -N 1 --exclusive --no-requeue -C gpu --gpus-per-node=4"
  fi
}
UNSETENV="vs=\$(compgen -e) || exit 1; for v in \$vs; do case \$v in SBATCH_*|SLURM_*) unset \$v ;; esac; done;"   # every remote Slurm call
SQFMT='%i|%j|%a|%q|%l|%D|%b'
submit_one() {   # submit_one NAME LIMIT_S SCRIPT QOS: intent, --test-only, upload, one checked submit, squeue check
  local name=$1 lim=$2 sb=$3 q=$4 jobf raw jid ssha opts crc ok
  opts=$(sbatch_opts "$name" "$lim" "$q")
  walled "test-only-$name" "$sb" "$OUT/test-only-$name.txt" "$OUT/test-only-$name.txt" "${SSH[@]}" "$HOST" \
      "$UNSETENV sbatch --test-only $opts" \
      || refuse 6 "sbatch --test-only refused $name (rc $?; 124 = local wall); see test-only-$name.txt"
  jobf="$NS/jobs/$name-$(date -u +%Y%m%dT%H%M%SZ).sbatch"
  echo "$jobf" >> "$OUT/jobfiles.txt" || refuse 3 "jobfiles.txt"
  ssha=$(shasum -a 256 "$sb" | cut -c1-64) || refuse 3 "the script's sha256"
  walled "put-$name" "$sb" "$OUT/put-$name.txt" "$OUT/put-$name.txt" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"set -eC; { test -d $NS/jobs && test ! -L $NS/jobs; } || exit 1; f=$jobf; test ! -L \\\$f; test ! -e \\\$f; cat > \\\$f\"" \
      || refuse 6 "writing $name's script failed (rc $?; 124 = local wall); see put-$name.txt"
  python3 -I -B "$BULK" append "$INTENT" "pending $name $lim" || refuse 3 "the intent line for $name could not be appended: nothing submitted"
  # ONE remote call: no SBATCH_*/SLURM_* in the environment; no job of this name queued or recorded (a failed query
  # refuses); a private copy of the upload, checked at its digest just before sbatch submits that copy
  walled "submit-$name" /dev/null "$OUT/submit-$name.txt" "$OUT/submit-$name.err" "${SSH[@]}" "$HOST" \
      "set -e; $UNSETENV q=\$(squeue --me -h --name=$name) || exit 1; test -z \"\$q\"; q=\$(sacct -X -n --name=$name -S $GPU_SINCE) || exit 1; test -z \"\$q\"; test -f $jobf; test ! -L $jobf; test ! -L $NS/jobs; c=\$(mktemp $NS/jobs/.submit-XXXXXX); cp $jobf \$c; echo \"$ssha  \$c\" | sha256sum -c --status -; sbatch --parsable $opts \$c" \
      || refuse 6 "submitting $name failed (rc $?; 124 = local wall); see submit-$name.err. If Slurm took it, it is unlogged: the intent file names it and every later connect refuses until it is reconciled"
  raw=$(cat "$OUT/submit-$name.txt") || refuse 6 "submit-$name.txt"
  [[ "$raw" =~ ^[1-9][0-9]*$ ]] || refuse 6 "sbatch returned '$raw' for $name, not a bare job id (the intent file names it: every later connect refuses until it is reconciled)"
  jid=$raw
  python3 -I -B "$BULK" log-append "$LOG" "$jid" "$lim" "$name" || refuse 7 "job $jid ($name) is submitted but could not be logged (malformed, already logged, or the append failed): log it before any connect"
  # the job's identity: poll squeue up to 3 times, 5 s apart; each poll's output and rc recorded
  walled "squeue-$name" /dev/null "$OUT/squeue-$name.txt" "$OUT/squeue-$name.err" "${SSH[@]}" "$HOST" \
      "$UNSETENV for k in 1 2 3; do o=\$(squeue -h -j $jid -o '$SQFMT'); r=\$?; echo \"@@poll \$k rc=\$r\"; echo \"\$o\"; if [ \$r = 0 ] && [ -n \"\$o\" ]; then exit 0; fi; [ \$k = 3 ] || sleep 5; done; exit 0"
  src=$?
  : > "$OUT/seen-$name.txt" || refuse 7 "seen-$name.txt"
  if [ "$src" = 0 ]; then   # a transport failure trusts no row: the job counts as unobserved
    python3 -I -B "$BULK" polls "$OUT/squeue-$name.txt" "$OUT/squeue-$name" >> "$OUT/seen-$name.txt" || : > "$OUT/seen-$name.txt"
  fi
  if python3 -I -B "$BULK" squeue-check "$OUT/seen-$name.txt" "$jid" "$name" "$ROUTE" "$q" "$lim" > /dev/null; then
    printf '%s\t%s\t%s\tverified\n' "$jid" "$name" "$(cut -d'|' -f3-6 "$OUT/seen-$name.txt" | tr '|' '\t')" >> "$OUT/submit-record.tsv" \
        || refuse 7 "submit-record.tsv"
    if [ -e "$OUT/exempt-pairs.txt" ] && cut -d' ' -f1 "$OUT/exempt-pairs.txt" | grep -qx "$jid"; then
      refuse 7 "job id $jid is already in exempt-pairs.txt"
    fi
    echo "$jid $name" >> "$OUT/exempt-pairs.txt" || refuse 7 "job $jid ($name) is verified and logged, but exempt-pairs.txt failed"
    echo "$jid $name"
    return 0
  fi
  # THE DIRECTOR'S RULINGS (2026-12-04): a submit whose squeue row does not match the plan, OR whose identity was never
  # observed (all 3 polls failed or empty), is cancelled (only this call's digits-only jid), confirmed, and stops
  # the connect: no further submit.
  walled "cancel-$name" /dev/null "$OUT/cancel-$name.txt" "$OUT/cancel-$name.txt" "${SSH[@]}" "$HOST" "$UNSETENV scancel $jid"; crc=$?
  walled "confirm-$name" /dev/null "$OUT/confirm-$name.txt" "$OUT/confirm-$name.txt" "${SSH[@]}" "$HOST" \
      "$UNSETENV for k in 1 2 3 4 5 6; do o=\$(sacct -X -n -P -j $jid -o JobID,State); r=\$?; echo \"@@try \$k rc=\$r\"; echo \"\$o\"; if [ \$r = 0 ] && printf '%s\\n' \"\$o\" | grep -qxE '$jid[|]CANCELLED( by [0-9]+)?'; then exit 0; fi; [ \$k = 6 ] || sleep 5; done; exit 1"
  frc=$?
  AUDIT_FAIL=0
  audit() { printf '%s\n' "$1" | tee -a "$OUT/cancelled.txt" >&2 || AUDIT_FAIL=1; }
  audit "MISMATCH job $jid at $(date -u +%FT%TZ): $(head -1 "$OUT/seen-$name.txt")"
  audit "scancel $jid rc $crc"
  audit "confirm ssh rc $frc; attempts: $(tr '\n' ' ' < "$OUT/confirm-$name.txt")"
  echo "REPORT this to cov2d and the director: job $jid ($name) did not match the plan in squeue, or was never seen"
  if [ "$crc" = 0 ] && [ "$frc" = 0 ] && python3 -I -B "$BULK" cancelled "$OUT/confirm-$name.txt" "$jid" > /dev/null; then
    echo "job $jid cancelled (confirmed CANCELLED)"
    [ "$AUDIT_FAIL" = 0 ] || refuse 8 "job $jid ($name) is cancelled (confirmed CANCELLED), but the cancelled.txt audit could not be written"
    refuse 6 "job $jid ($name) did not match the plan or was never seen; it is cancelled (confirmed CANCELLED); no further submit in this connect"
  fi
  refuse 8 "job $jid ($name) did not match the plan or was never seen; scancel rc $crc, confirm rc $frc, and sacct does not show CANCELLED: the job may still be live"
}
make_out_dir() {   # make_out_dir SUB: <namespace>/SUB must not exist (nor be a link); then it is created
  walled "mkdir-$1" /dev/null "$OUT/mkdir-$1.txt" "$OUT/mkdir-$1.txt" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"set -eC; { test -d $NS && test ! -L $NS && test ! -L $NS/$1 && test ! -e $NS/$1; } || exit 1; mkdir -m 700 $NS/$1\"" \
      || refuse 6 "$NS/$1 exists, or creating it failed (rc $?; 124 = local wall); see mkdir-$1.txt"
}

case "$MODE" in
smoke)
  [ -w "$LOG" ] || refuse 3 "the submission log is not writable"
  fence
  walled sacct-gpu /dev/null "$OUT/sacct-gpu.txt" "$OUT/sacct-gpu.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -u josephrb -S $GPU_SINCE -o JobID,JobName\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-gpu.err"
  cat "$OUT/sacct-gpu.txt" >> "$OUT/sacct-all.txt" && cat "$OUT/sacct.txt" >> "$OUT/sacct-all.txt" || refuse 3 "sacct-all.txt"
  python3 -I -B "$BULK" names-present "$SNAP" "$LOGSHA" "$OUT/sacct-all.txt" "$OUT/squeue.txt" "$SMOKE" > "$OUT/present.txt"; g=$?
  [ "$g" = 0 ] || refuse 5 "a smoke job exists already, or a fence file is unreadable (rc $g: $(cat "$OUT/present.txt"))"
  python3 -I -B "$GPU" gate "$OUT/sacct.txt" "$SNAP" "$GPU_NODE_BILLING" "$SMOKE_LIMIT_S" > "$OUT/gate.txt" \
      || refuse 5 "the GPU gate (smoke): $(tail -1 "$OUT/gate.txt")"
  echo "fence and gate clear at $(date -u +%T)Z"
  deploy_check
  staged_check
  # the premium probe (no cost): bulk job 1 rendered with --qos=premium on the command line, --test-only
  read -r J1 L1 < "$OUT/jobs.txt" || refuse 3 "the plan's first job"
  python3 -I -B "$BULK" sbatch "$PLAN" "$J1" "$CONFIG" "$M" premium > "$OUT/premium-test.sbatch" || refuse 3 "the premium probe script"
  QP=regular
  if walled test-only-premium "$OUT/premium-test.sbatch" "$OUT/test-only-premium.txt" "$OUT/test-only-premium.txt" \
      "${SSH[@]}" "$HOST" "$UNSETENV sbatch --test-only $(sbatch_opts "$J1" "$L1" premium)"; then
    echo 0 > "$OUT/test-only-premium.rc" || refuse 3 "test-only-premium.rc"
  else
    echo "$?" > "$OUT/test-only-premium.rc" || refuse 3 "test-only-premium.rc"
  fi
  QP=$(python3 -I -B "$BULK" probe-qos "$OUT/test-only-premium.rc" "$OUT/test-only-premium.txt") || refuse 3 "the probe record"
  echo "$QP" > "$OUT/qos-path.txt" || refuse 3 "qos-path.txt"
  echo "QOS path: $QP"
  python3 -I -B "$BULK" smoke-sbatch "$CONFIG" "$M" > "$OUT/$SMOKE.sbatch" || refuse 3 "the smoke script"
  make_out_dir out-smoke
  submit_one "$SMOKE" "$SMOKE_LIMIT_S" "$OUT/$SMOKE.sbatch" regular
  ;;
fetch-smoke)
  walled sacct-smoke /dev/null "$OUT/sacct-smoke.txt" "$OUT/sacct-smoke.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -j $SJ -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-smoke.err"
  echo "sacct row of $SMOKE $SJ: $(head -3 "$OUT/sacct-smoke.txt")"
  row_ok "$OUT/sacct-smoke.txt" "$SJ" "$SMOKE" gpu gpu_regular \
      || refuse 5 "job $SJ is not one COMPLETED 0:0 $SMOKE row with QOS gpu_regular, m3246_g and gres/gpu=4: $(head -2 "$OUT/sacct-smoke.txt")"
  walled sacct-steps /dev/null "$OUT/sacct-steps.txt" "$OUT/sacct-steps.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -n -P -j $SJ -o JobID,JobName,State,ExitCode,Start,End,Elapsed\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-steps.err"
  cat "$OUT/sacct-steps.txt"
  python3 -I -B "$BULK" steps "$OUT/sacct-steps.txt" "$SJ" > "$OUT/steps.txt" \
      || refuse 7 "$(grep -h '^STOP' "$OUT/steps.txt" || head -2 "$OUT/steps.txt")"
  deploy_check
  set -- $SMOKE_UNITS
  walled fetch "$REMOTE" "$OUT/smoke.tar" "$OUT/fetch.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"/usr/bin/python3 -I -B - fetch $NS out-smoke $1.done $2.done SHA256SUMS-$SJ\"" \
      || refuse 6 "the fetch failed (rc $?; 124 = local wall); see fetch.err"
  [ "$(tail -n 1 "$OUT/fetch.err")" = "FETCH-DONE 3 files" ] || refuse 7 "the fetch did not finish"
  mkdir -m 700 "$OUT/smoke" || refuse 3 "OUT/smoke"
  python3 -I -B -c '
import hashlib, json, os, re, sys, tarfile
tar, dest, jid, deploy = sys.argv[1:5]
units = sys.argv[5:]
want = {u + ".done" for u in units} | {"SHA256SUMS-" + jid, "MANIFEST.tsv"}
got = {}
with tarfile.open(tar) as t:
    for m in t.getmembers():
        if not m.isreg() or m.name not in want or m.name in got:
            sys.exit("REFUSED: tar member %r" % m.name)
        got[m.name] = t.extractfile(m).read()
if set(got) != want:
    sys.exit("REFUSED: the tar holds %s" % sorted(got))
def table(raw, pat, key, val, what):
    out = {}
    for ln in raw.decode().splitlines():
        m = re.fullmatch(pat, ln)
        if not m or m.group(key) in out:
            sys.exit("REFUSED: %s line %r is malformed or a duplicate" % (what, ln))
        out[m.group(key)] = m.group(val)
    return out
man = table(got["MANIFEST.tsv"], r"(?P<n>[^\t]+)\t(?P<s>[0-9]+)\t(?P<h>[0-9a-f]{64})", "n", "h", "MANIFEST.tsv")
sizes = table(got["MANIFEST.tsv"], r"(?P<n>[^\t]+)\t(?P<s>[0-9]+)\t(?P<h>[0-9a-f]{64})", "n", "s", "MANIFEST.tsv")
node = table(got["SHA256SUMS-" + jid], r"(?P<h>[0-9a-f]{64})  (?P<n>[^ ].*)", "n", "h", "SHA256SUMS-" + jid)
if set(man) != want - {"MANIFEST.tsv"} or any(int(sizes[n]) != len(got[n]) for n in man):
    sys.exit("REFUSED: MANIFEST.tsv names %s or sizes differ from the members" % sorted(man))
if set(node) != {u + "." + e for u in units for e in ("done", "npz", "root")}:
    sys.exit("REFUSED: SHA256SUMS-%s names %s, not the products of the two units" % (jid, sorted(node)))
def nodupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            sys.exit("REFUSED: a .done has a duplicate key %r" % k)
        d[k] = v
    return d
if man.get("SHA256SUMS-" + jid) != hashlib.sha256(got["SHA256SUMS-" + jid]).hexdigest():
    sys.exit("REFUSED: SHA256SUMS-%s is not at the digest the fetch recorded" % jid)
for u in units:
    b = got[u + ".done"]
    h = hashlib.sha256(b).hexdigest()
    if man.get(u + ".done") != h or node.get(u + ".done") != h:
        sys.exit("REFUSED: %s.done is not at the digest the node and the fetch recorded" % u)
    d = json.loads(b, object_pairs_hook=nodupes)
    if not isinstance(d, dict) or d.get("unit") != u or d.get("verdict") != "PASS" or str(d.get("job")) != jid or d.get("deploy_head") != deploy:
        sys.exit("REFUSED: %s.done is not its own PASS by job %s at %s (%r, %r, %r, %r)"
                 % (u, jid, deploy, d.get("unit"), d.get("verdict"), d.get("job"), d.get("deploy_head")))
for n, b in got.items():
    fd = os.open(os.path.join(dest, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
    with os.fdopen(fd, "wb") as f:
        f.write(b)
print("both smoke units PASS")' "$OUT/smoke.tar" "$OUT/smoke" "$SJ" "$M" $SMOKE_UNITS > "$OUT/extract.txt" 2>&1 \
      || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
  echo "$QP" > "$OUT/qos-path.txt" || refuse 3 "qos-path.txt"
  blob "$SD" test-only-premium.rc > "$OUT/test-only-premium.rc" && blob "$SD" test-only-premium.txt > "$OUT/test-only-premium.txt" \
      || refuse 3 "the probe files"
  python3 -I -B "$BULK" verdict-write "$OUT/smoke-verdict.json" "$SJ" "$OUT/sacct-steps.txt" "$QP" "$PLAN_SHA" "$M" \
      "$OUT/test-only-premium.rc" "$OUT/test-only-premium.txt" \
      || refuse 3 "smoke-verdict.json"
  echo "SMOKE PASS $SJ (qos path $QP): commit $OUT/smoke-verdict.json with its test-only-premium.rc/.txt before the bulk"
  ;;
bulk)
  [ -w "$LOG" ] || refuse 3 "the submission log is not writable"
  if [ "$ROUTE" = gpu ]; then   # the smoke itself, live: the verdict's stored rows authorize nothing on their own
    walled sacct-smoke /dev/null "$OUT/sacct-smoke.txt" "$OUT/sacct-smoke.err" "${SSH[@]}" "$HOST" \
        "${RB[*]} \"sacct -X -n -P -j $SJ -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\"" \
        || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-smoke.err"
    row_ok "$OUT/sacct-smoke.txt" "$SJ" "$SMOKE" gpu gpu_regular \
        || refuse 5 "the smoke $SJ is not, live, one COMPLETED 0:0 gpu_regular m3246_g row: $(head -2 "$OUT/sacct-smoke.txt")"
    walled sacct-steps /dev/null "$OUT/sacct-steps.txt" "$OUT/sacct-steps.err" "${SSH[@]}" "$HOST" \
        "${RB[*]} \"sacct -n -P -j $SJ -o JobID,JobName,State,ExitCode,Start,End,Elapsed\"" \
        || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-steps.err"
    python3 -I -B "$BULK" steps "$OUT/sacct-steps.txt" "$SJ" > "$OUT/steps.txt" \
        || refuse 7 "the smoke, live: $(grep -h '^STOP' "$OUT/steps.txt" || head -2 "$OUT/steps.txt")"
  fi
  fence
  # rev 4.1: the one-shot inventory reaches back to GPU_SINCE, not only the fence's 14 days
  walled sacct-gpu /dev/null "$OUT/sacct-gpu.txt" "$OUT/sacct-gpu.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -u josephrb -S $GPU_SINCE -o JobID,JobName\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-gpu.err"
  cat "$OUT/sacct-gpu.txt" "$OUT/sacct.txt" > "$OUT/sacct-all.txt" || refuse 3 "sacct-all.txt"
  python3 -I -B "$BULK" names-present "$SNAP" "$LOGSHA" "$OUT/sacct-all.txt" "$OUT/squeue.txt" $(cut -d' ' -f1 "$OUT/jobs.txt") \
      > "$OUT/present.txt"; g=$?
  [ "$g" = 0 ] || refuse 5 "a plan job exists already, or a fence file is unreadable (rc $g: $(cat "$OUT/present.txt"))"
  if [ "$ROUTE" = gpu ]; then
    CHARGED=$(python3 -I -B "$BULK" charged "$PLAN" "$QP") || refuse 3 "the charged limits"
    echo "the bulk's limits charged at the $QP factor: $CHARGED s"
    python3 -I -B "$GPU" gate "$OUT/sacct.txt" "$SNAP" "$GPU_NODE_BILLING" "$CHARGED" > "$OUT/gate.txt" \
        || refuse 5 "the GPU gate: $(tail -1 "$OUT/gate.txt")"
  else
    python3 -I -B "$BULK" cpu-gate "$OUT/sacct.txt" "$SNAP" "$LOGSHA" "$PLAN" > "$OUT/gate.txt" 2>&1 \
        || refuse 5 "the CPU gate: $(tail -1 "$OUT/gate.txt")"
  fi
  echo "fence and gate clear at $(date -u +%T)Z"
  deploy_check
  staged_check
  make_out_dir out-bulk
  while read -r name lim; do
    python3 -I -B "$BULK" sbatch "$PLAN" "$name" "$CONFIG" "$M" "$QP" > "$OUT/$name.sbatch" || refuse 3 "the script of $name"
    submit_one "$name" "$lim" "$OUT/$name.sbatch" "$QP"
  done < "$OUT/jobs.txt"
  [ "$(cut -d' ' -f1 "$OUT/exempt-pairs.txt" | sort -u | wc -l | tr -d ' ')" = "$NJ" ] \
      && [ "$(wc -l < "$OUT/exempt-pairs.txt" | tr -d ' ')" = "$NJ" ] || refuse 7 "exempt-pairs.txt does not hold $NJ unique jobs"
  ;;
fetch-bulk)
  blob "$BD" exempt-pairs.txt > "$OUT/exempt-pairs.txt" && blob "$BD" submit-record.tsv > "$OUT/submit-record.tsv" \
      || refuse 3 "the bulk OUT's committed records"
  python3 -I -B "$BULK" pairs-check "$OUT/exempt-pairs.txt" "$SNAP" "$LOGSHA" "$PLAN" > "$OUT/jobmap.tsv" \
      || refuse 3 "the exempt pairs: $(tail -1 "$OUT/jobmap.tsv")"
  RQ=$(python3 -I -B "$BULK" record-qos "$OUT/submit-record.tsv" "$OUT/jobmap.tsv" "$ROUTE" "$PLAN") || refuse 3 "the submit record: $RQ"
  if [ "$ROUTE" = gpu ]; then [ "$RQ" = "$PIN" ] || refuse 3 "the submit record's QOS $RQ is not the verdict's $PIN"; fi
  while IFS=$'\t' read -r name jid; do
    walled "sacct-$name" /dev/null "$OUT/sacct-$name.txt" "$OUT/sacct-$name.err" "${SSH[@]}" "$HOST" \
        "${RB[*]} \"sacct -X -n -P -j $jid -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\"" \
        || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-$name.err"
    echo "sacct row of $name $jid: $(head -3 "$OUT/sacct-$name.txt")"
    if [ "$ROUTE" = gpu ]; then rok=(gpu "$PIN"); else rok=(cpu); fi
    row_ok "$OUT/sacct-$name.txt" "$jid" "$name" "${rok[@]}" \
        || refuse 5 "job $jid is not one COMPLETED 0:0 $name row for the $ROUTE route: $(head -2 "$OUT/sacct-$name.txt")"
    [ "$(awk -F'\t' -v j="$jid" '$1 == j {print $4}' "$OUT/submit-record.tsv")" = "$(cut -d'|' -f6 "$OUT/sacct-$name.txt")" ] \
        || refuse 5 "job $jid: the submit record's QOS is not sacct's"
  done < "$OUT/jobmap.tsv"
  deploy_check
  mkdir -m 700 "$OUT/tar" "$OUT/x" || refuse 3 "OUT/tar, OUT/x"
  while IFS=$'\t' read -r name jid; do
    python3 -I -B "$BULK" names "$PLAN" "$name" > "$OUT/names-$jid.txt" || refuse 3 "the product names of $name"
    n=$(( $(wc -w < "$OUT/names-$jid.txt") + 1 ))
    WALL=$FETCH_WALL walled "fetch-$name" "$REMOTE" "$OUT/tar/$jid.tar" "$OUT/fetch-$jid.err" "${SSH[@]}" "$HOST" \
        "${RB[*]} \"/usr/bin/python3 -I -B - fetch $NS out-bulk $(cat "$OUT/names-$jid.txt") SHA256SUMS-$jid\"" \
        || refuse 6 "the fetch of $name failed (rc $?; 124 = local wall); see fetch-$jid.err"
    [ "$(tail -n 1 "$OUT/fetch-$jid.err")" = "FETCH-DONE $n files" ] || refuse 7 "the fetch of $name did not finish"
    python3 -I -B "$BULK" manifest-unique "$OUT/tar/$jid.tar" > "$OUT/manifest-$jid.txt" 2>&1 \
        || refuse 7 "the fetch of $name: $(tail -1 "$OUT/manifest-$jid.txt")"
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
json.dump(m, open(sys.argv[2], "x"), sort_keys=True)' "$OUT/jobmap.tsv" "$OUT/jobmap.json" || refuse 3 "jobmap.json"
  python3 -I -B "$BULK" merge "$PLAN" "$OUT/jobmap.json" "$OUT/x" > "$OUT/merge.txt" \
      || refuse 7 "merge: $(tail -1 "$OUT/merge.txt")"
  python3 -I -B "$BULK" verify-markers "$PLAN" "$OUT/jobmap.json" "$OUT/x/units" "$M" > "$OUT/markers.txt" 2>&1 \
      || refuse 7 "the markers: $(tail -1 "$OUT/markers.txt")"
  python3 -I -B -c '
import json, sys
m = json.load(open(sys.argv[1]))
json.dump({"jobs": sorted(m.values()), "deploy_head": sys.argv[2]}, open(sys.argv[3], "x"), sort_keys=True)' \
      "$OUT/jobmap.json" "$M" "$OUT/bound.json" || refuse 3 "bound.json"
  cat "$OUT/merge.txt"
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt" || refuse 3 "end_utc.txt"
echo "IBUCOV-F bulk $MODE ($ROUTE) OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
exit 0
