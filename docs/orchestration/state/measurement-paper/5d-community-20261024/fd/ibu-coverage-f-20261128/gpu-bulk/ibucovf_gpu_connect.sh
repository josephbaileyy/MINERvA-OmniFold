#!/bin/bash
# IBUCOV-F on m3246_g: the CPU-vs-GPU reproduction (declaration section 15, amendment 5). Each mode is ONE connect, on
# its own GO, after cov2d's ack:
#   estimate     sbatch --test-only (from stdin) of the reproduction job and of a 1-node 2-lane bulk-shaped job:
#                the start estimates only; nothing is written on NERSC                                   (0 node-h)
#   repro        the fence; no GPU-family job before (sacct since 2026-11-24, squeue, the log); the CPU pilot named by
#                IBUCOVF_PILOT_JOB logged once and COMPLETED 0:0, every other logged pilot terminal; its central_G18.done
#                on scratch; the deploy at M, clean, its unit and config at the bound digests; <namespace>/out-gpurepro
#                created; the reproduction job ibucovf_gpurepro submitted, 1 GPU node, 30 min, central_G18 on one lane
#                                                                                                 (0.5 GPU node-h held)
#   fetch-repro  its sacct row (COMPLETED 0:0, (gpu_)regular, m3246_g, gres/gpu) and the GPU node's billing; an O_NOATIME fetch
#                of central_G18's npz and .done and the node's SHA256SUMS-<job>; the bit-for-bit comparison with the
#                CPU pilot's (IBUCOVF_CPU_PILOT, the fetch-pilot extract directory)                       (0 node-h)
# usage: ibucovf_gpu_connect.sh MODE OUT_DIR M [--check-only]
# env: IBUCOVF_LOG (the submission log); IBUCOVF_PILOT_JOB (repro: the CPU pilot's JobID, checked against the log);
#      IBUCOVF_CPU_PILOT (fetch-repro: the directory holding the CPU pilot's central_G18.npz and .done, as fetch-pilot
#      extracted them). Amendment 2: repro writes jobs/ibucovf_gpurepro-<UTC>.sbatch (one name per submit), and every
#      remote call of repro and fetch-repro runs under a local wall (WALL s; TERM, then KILL 10 s later, recorded).
# Every remote command runs under /usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c, except
# sbatch (--test-only and --parsable), which runs in the login environment exactly as the bound driver submits the CPU
# pilot: a Slurm job copies the submitter's environment, and the reproduction must inherit what the pilot inherited.
# Exit codes: 0 OK (fetch-repro: identical); 2 usage; 3 a local gate; 4 the cert; 5 the fence, the first-GPU-job
#             rule or the CPU pilot's sacct row; 6 a connect;
#             7 a remote or local check (fetch-repro: the contents differ).
umask 077
set -C
MODE=${1:-}; OUT=${2:-}; M=${3:-}; FLAG=${4:-}
case "$MODE" in estimate|repro|fetch-repro) ;; *) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;; esac
[ -n "$OUT" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: usage: MODE OUT_DIR M [--check-only]"; exit 2; }
case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag '$FLAG'"; exit 2 ;; esac
[ "$#" -le 4 ] || { echo "REFUSED: too many arguments"; exit 2; }

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
P=$(cd "$D/.." && pwd -P) || { echo "REFUSED: cannot resolve the package directory"; exit 3; }
GPU=$D/ibucovf_gpu.py; DECIDE=$P/ibucov_f_decide.py; JOBS=$P/ibucov_f_jobs.py; REMOTE=$P/ibucov_f_remote.py
CONFIG=$P/config.json
GPU_SHA=af8c389565349f0e36229012b6f0292d94ad911eeed93566a758a1567528d4a5
DECIDE_SHA=a080e7ac9dd796bc96044814d7888cf642e3a31c9ff236ce852df9064b58d833
JOBS_SHA=2ab9db705b5d4ebde189ef52a630b172eb19a4e2bd8b355d66c363b0b42e38f2
REMOTE_SHA=697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892
CONFIG_SHA=b0a70cc3c21325bc08121e5f6c5a55526471749e45a221ac15332c6554cc2e38
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
HERE_REL=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128
NAME=ibucovf_gpurepro
LIMIT_S=1800
UNIT=central_G18
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

GPU_SINCE=2026-11-24T00:00:00   # GPU use was first allowed on 2026-11-24: no GPU-family job can be older
refuse() { echo "REFUSED: $2"; exit "$1"; }
row_ok() {  # FILE JID NAME ROLE: one 8-field sacct row, that job and name, COMPLETED 0:0, and by ROLE (amendment 3;
            # sacct records the ROUTED QOS, not the -q given):
            #   cpu  QOS exactly regular or regular_1 (the recorded spelling), Account m3246
            #   gpu  QOS ^(gpu_)?regular(_[0-9]+)?$ (no recorded m3246_g regular row yet; debug, shared, premium and
            #        anything else fail closed), Account m3246_g, AllocTRES with a gres/gpu=N item
  python3 -I -B -c '
import re, sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
role = sys.argv[4]
ok = len(rows) == 1 and len(rows[0]) == 8 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0"
if ok and role == "cpu":
    ok = rows[0][5] in ("regular", "regular_1") and rows[0][6] == "m3246"
elif ok and role == "gpu":
    ok = re.fullmatch(r"(gpu_)?regular(_[0-9]+)?", rows[0][5]) is not None and rows[0][6] == "m3246_g" \
        and any(re.fullmatch(r"gres/gpu=[1-9][0-9]*", x) for x in rows[0][7].split(","))
else:
    ok = False
sys.exit(0 if ok else 1)' "$@"
}
pin() { local s; s=$(shasum -a 256 "$1") && [ "${s%% *}" = "$2" ] || refuse 3 "$(basename "$1") is not $2 (${s%% *})"; }
WALL=180     # local wall (s) on each remote call of repro and fetch-repro (amendment 2): TERM, then KILL 10 s later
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
pin "$GPU" "$GPU_SHA"; pin "$DECIDE" "$DECIDE_SHA"; pin "$JOBS" "$JOBS_SHA"; pin "$REMOTE" "$REMOTE_SHA"
pin "$CONFIG" "$CONFIG_SHA"
[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"
st=$(git -C "$D" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"
[ -n "${IBUCOVF_LOG:-}" ] || refuse 3 "IBUCOVF_LOG (the submission log) is required"
LOG=$IBUCOVF_LOG
[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"
if [ "$MODE" = repro ]; then
  PJ=${IBUCOVF_PILOT_JOB:-}                # the CPU pilot this reproduction compares against (amendment 2): explicit
  [[ "$PJ" =~ ^[0-9]+$ ]] || refuse 3 "IBUCOVF_PILOT_JOB (the CPU pilot's JobID) is required and numeric"
  [ -f "$LOG" ] || refuse 3 "no submission log"
  [ "$(awk -v j="$PJ" '$1 == j' "$LOG" | wc -l | tr -d ' ')" = 1 ] && [ "$(awk -v j="$PJ" '$1 == j {print $3}' "$LOG")" = ibucovf_pilot ] \
      || refuse 3 "job $PJ is not exactly one logged ibucovf_pilot row"
  OTHERS=$(awk -v j="$PJ" '$3 == "ibucovf_pilot" && $1 != j {print $1}' "$LOG" | paste -sd, -)
fi
if [ "$MODE" = fetch-repro ]; then
  [ -n "${IBUCOVF_CPU_PILOT:-}" ] || refuse 3 "IBUCOVF_CPU_PILOT (the CPU pilot extract directory) is required"
  REF=$IBUCOVF_CPU_PILOT
  for e in npz done; do
    [ -f "$REF/$UNIT.$e" ] && [ ! -L "$REF/$UNIT.$e" ] || refuse 3 "no regular $REF/$UNIT.$e"
  done
  [ -f "$LOG" ] || refuse 3 "no submission log"
fi
NS=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["namespace"])' "$CONFIG") || refuse 3 "config"
[[ "$NS" =~ ^/pscratch/sd/j/josephrb/ibucov-f-[a-z0-9-]+$ ]] || refuse 3 "namespace $NS"
echo "local gates passed: gpu $GPU_SHA, decide $DECIDE_SHA, jobs $JOBS_SHA, remote $REMOTE_SHA, config $CONFIG_SHA, M $M"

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
{ echo "gpu $GPU_SHA"; echo "decide $DECIDE_SHA"; echo "jobs $JOBS_SHA"; echo "remote $REMOTE_SHA";
  echo "config $CONFIG_SHA"; echo "M $M"; echo "wrapper ${W%% *}"; } > "$OUT/code.txt" || refuse 3 "code.txt"

case "$MODE" in
estimate)
  python3 -I -B "$GPU" repro-sbatch "$CONFIG" "$M" > "$OUT/$NAME.sbatch" || refuse 3 "the reproduction script"
  python3 -I -B "$GPU" estimate-sbatch "$CONFIG" "$M" > "$OUT/estimate.sbatch" || refuse 3 "the estimate script"
  for s in "$NAME" estimate; do
    "${SSH[@]}" "$HOST" "sbatch --test-only" < "$OUT/$s.sbatch" > "$OUT/test-only-$s.txt" 2>&1 \
        || refuse 6 "sbatch --test-only refused $s.sbatch; see test-only-$s.txt"
    grep -h "to start at" "$OUT/test-only-$s.txt" || refuse 7 "no start estimate for $s.sbatch"
  done
  ;;
repro)
  [ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  walled sacct /dev/null "$OUT/sacct.txt" "$OUT/sacct.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State,ElapsedRaw,AllocTRES\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct.err"
  walled squeue /dev/null "$OUT/squeue.txt" "$OUT/squeue.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"squeue -h -u josephrb -o '%i|%j|%T'\"" || refuse 6 "squeue failed (rc $?; 124 = local wall); see squeue.err"
  python3 -I -B "$DECIDE" fence "$OUT/sacct.txt" "$OUT/squeue.txt" "$LOG" > "$OUT/fence.txt" \
      || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
  # the reproduction is the first and only GPU-family job: none in the log, in sacct since GPU_SINCE, or in squeue
  walled sacct-gpu /dev/null "$OUT/sacct-gpu.txt" "$OUT/sacct-gpu.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -u josephrb -S $GPU_SINCE -o JobID,JobName\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-gpu.err"
  grep -q "ibucovf_gpu" "$LOG" "$OUT/sacct.txt" "$OUT/sacct-gpu.txt" "$OUT/squeue.txt"; g=$?
  [ "$g" = 1 ] || refuse 5 "a GPU-family job exists already, or a fence file is unreadable (grep $g)"
  echo "fence clear at $(date -u +%T)Z"
  # the CPU pilot ran first: IBUCOVF_PILOT_JOB, one logged ibucovf_pilot, COMPLETED 0:0, regular(_1)/m3246 (its .done
  # is checked below); every OTHER logged ibucovf_pilot (a failed earlier pilot) must be terminal (amendment 2)
  walled sacct-pilot /dev/null "$OUT/sacct-pilot.txt" "$OUT/sacct-pilot.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -j $PJ -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-pilot.err"
  echo "sacct row of the CPU pilot $PJ: $(head -3 "$OUT/sacct-pilot.txt")"      # printed pass or fail (amendment 3)
  row_ok "$OUT/sacct-pilot.txt" "$PJ" ibucovf_pilot cpu \
      || refuse 5 "the CPU pilot $PJ is not one COMPLETED 0:0 row with QOS regular or regular_1 on m3246: $(head -2 "$OUT/sacct-pilot.txt")"
  if [ -n "$OTHERS" ]; then
    walled sacct-others /dev/null "$OUT/sacct-other-pilots.txt" "$OUT/sacct-other-pilots.err" "${SSH[@]}" "$HOST" \
        "${RB[*]} \"sacct -X -n -P -j $OTHERS -o JobID,JobName,State\"" \
        || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-other-pilots.err"
    python3 -I -B -c '
import sys
sys.path.insert(0, sys.argv[1]); import ibucov_f_jobs as j
want = sys.argv[3].split(",")
rows = [l.split("|") for l in open(sys.argv[2]).read().splitlines() if l.strip()]
got = {r[0]: r for r in rows if len(r) == 3}
ok = len(rows) == len(want) and sorted(got) == sorted(want) and all(got[w][1] == "ibucovf_pilot" and j.terminal(got[w][2]) for w in want)
sys.exit(0 if ok else 1)' "$P" "$OUT/sacct-other-pilots.txt" "$OTHERS" \
        || refuse 5 "another logged ibucovf_pilot ($OTHERS) is not one terminal row each: $(head -3 "$OUT/sacct-other-pilots.txt")"
  fi
  UNIT_SHA=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["code_sha256"][sys.argv[2] + "/ibucov_f_unit.py"])' \
      "$CONFIG" "$HERE_REL") || refuse 3 "the config has no unit digest"
  walled deploy-check /dev/null "$OUT/deploy-check.txt" "$OUT/deploy-check.txt" "${SSH[@]}" "$HOST" "${RB[*]} \"set -e; git -C $NS/deploy rev-parse HEAD; s=\\\$(git -C $NS/deploy status --porcelain) || exit 1; echo \\\${#s}; sha256sum $NS/deploy/$HERE_REL/ibucov_f_unit.py $NS/deploy/$HERE_REL/config.json; if test -f $NS/out/$UNIT.done && test ! -L $NS/out/$UNIT.done; then echo PILOT-DONE; else echo PILOT-MISSING; fi\"" \
      || refuse 6 "the deploy check failed (rc $?; 124 = local wall); see deploy-check.txt"
  want=$(printf '%s\n0\n%s  %s\n%s  %s\nPILOT-DONE' "$M" "$UNIT_SHA" "$NS/deploy/$HERE_REL/ibucov_f_unit.py" \
      "$CONFIG_SHA" "$NS/deploy/$HERE_REL/config.json")
  [ "$(cat "$OUT/deploy-check.txt")" = "$want" ] \
      || refuse 7 "the deploy is not M, clean, with the bound unit and config, or the pilot's $UNIT.done is missing"
  python3 -I -B "$GPU" repro-sbatch "$CONFIG" "$M" > "$OUT/$NAME.sbatch" || refuse 3 "the reproduction script"
  walled test-only "$OUT/$NAME.sbatch" "$OUT/test-only.txt" "$OUT/test-only.txt" "${SSH[@]}" "$HOST" "sbatch --test-only" \
      || refuse 6 "sbatch --test-only refused the script (rc $?; 124 = local wall); see test-only.txt"
  JOBF="$NS/jobs/$NAME-$(date -u +%Y%m%dT%H%M%SZ).sbatch"      # one name per submit (amendment 2)
  echo "$JOBF" > "$OUT/jobfile.txt" || refuse 3 "jobfile.txt"
  walled put "$OUT/$NAME.sbatch" "$OUT/put.txt" "$OUT/put.txt" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"set -eC; { test -d $NS && test ! -L $NS && test -d $NS/jobs && test ! -L $NS/jobs && test ! -L $NS/out-gpurepro && test ! -e $NS/out-gpurepro; } || exit 1; mkdir -m 700 $NS/out-gpurepro; f=$JOBF; test ! -L \\\$f; test ! -e \\\$f; cat > \\\$f\"" \
      || refuse 6 "writing the script failed (rc $?; 124 = local wall); see put.txt"
  walled submit /dev/null "$OUT/submit.txt" "$OUT/submit.err" "${SSH[@]}" "$HOST" "sbatch --parsable $JOBF" \
      || refuse 6 "the submission failed (rc $?; 124 = local wall); see submit.err. A job may exist unlogged: the next fence refuses on it"
  raw=$(cat "$OUT/submit.txt") || refuse 6 "submit.txt"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw' (an unlogged ibucovf_ job refuses the next fence)"
  jid=${BASH_REMATCH[1]}
  echo "submitted job $jid"
  echo "$jid $LIMIT_S $NAME" >> "$LOG" || refuse 7 "job $jid is submitted but the log append failed: log it before any connect"
  echo "$jid" > "$OUT/jobid.txt" || refuse 7 "job $jid is submitted and logged, but jobid.txt failed"
  ;;
fetch-repro)
  jid=$(awk -v n="$NAME" '$3 == n {print $1}' "$LOG" | tail -1)
  [[ "$jid" =~ ^[0-9]+$ ]] || refuse 3 "no $NAME job in the submission log"
  [ "$(awk -v n="$NAME" '$3 == n' "$LOG" | wc -l | tr -d ' ')" = 1 ] || refuse 3 "more than one $NAME job is logged"
  walled sacct-repro /dev/null "$OUT/sacct-repro.txt" "$OUT/sacct-repro.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"sacct -X -n -P -j $jid -o JobID,JobName,State,ExitCode,ElapsedRaw,QOS,Account,AllocTRES\"" \
      || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct-repro.err"
  echo "sacct row of $NAME $jid: $(head -3 "$OUT/sacct-repro.txt")"      # printed pass or fail: pins the GPU QOS (amendment 3)
  row_ok "$OUT/sacct-repro.txt" "$jid" "$NAME" gpu \
      || refuse 7 "job $jid is not one COMPLETED 0:0 $NAME row with a (gpu_)regular QOS, m3246_g and gres/gpu: $(head -2 "$OUT/sacct-repro.txt")"
  python3 -I -B "$GPU" billing "$OUT/sacct-repro.txt" "$jid" > "$OUT/gpu-node-billing.txt" \
      || refuse 7 "the GPU node's billing value: $(tail -1 "$OUT/gpu-node-billing.txt")"
  echo "GPU node billing value: $(cat "$OUT/gpu-node-billing.txt")"
  walled fetch "$REMOTE" "$OUT/repro.tar" "$OUT/fetch.err" "${SSH[@]}" "$HOST" \
      "${RB[*]} \"/usr/bin/python3 -I -B - fetch $NS out-gpurepro $UNIT.npz $UNIT.done SHA256SUMS-$jid\"" \
      || refuse 6 "the fetch failed (rc $?; 124 = local wall); see fetch.err"
  [ "$(tail -n 1 "$OUT/fetch.err")" = "FETCH-DONE 3 files" ] || refuse 7 "the fetch did not finish"
  mkdir -m 700 "$OUT/gpu" || refuse 3 "OUT/gpu"
  python3 -I -B -c '
import hashlib, os, sys, tarfile
tar, dest, jid, unit = sys.argv[1:5]
want = {unit + ".npz", unit + ".done", "SHA256SUMS-" + jid, "MANIFEST.tsv"}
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
for n in (unit + ".npz", unit + ".done"):
    h = hashlib.sha256(got[n]).hexdigest()
    if man.get(n) != h or node.get(n) != h:
        sys.exit("REFUSED: %s is not at the digest the node and the fetch recorded" % n)
for n, b in got.items():
    fd = os.open(os.path.join(dest, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
    with os.fdopen(fd, "wb") as f:
        f.write(b)
print("extracted", len(got))' "$OUT/repro.tar" "$OUT/gpu" "$jid" "$UNIT" > "$OUT/extract.txt" 2>&1 \
      || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
  python3 -I -B "$GPU" compare "$REF/$UNIT.npz" "$OUT/gpu/$UNIT.npz" "$REF/$UNIT.done" "$OUT/gpu/$UNIT.done" \
      > "$OUT/compare.txt"; crc=$?
  cat "$OUT/compare.txt"
  [ "$crc" = 0 ] || refuse 7 "the GPU reproduction differs from the CPU pilot: the bulk stays on CPU"
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "IBUCOV-F GPU $MODE OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
exit 0
