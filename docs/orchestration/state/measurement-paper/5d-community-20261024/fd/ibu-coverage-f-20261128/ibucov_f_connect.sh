#!/bin/bash
# IBUCOV-F connect driver (IBUCOV-F-DECLARATION.md sections 5, 8, 10, 11). Each mode is ONE connect, on its own GO.
#   purge        stat only (no open) of every declared input, plus the fence; before cov2d's ack        (0 node-h)
#   stage        the fence; showquota and the projected use (<= 90 %, $UNI included); the deploy clone at M; the
#                O_NOATIME copies into the namespace, each at its digest, through ibucov_f_stage_guard.py running
#                the deploy's ibucov_f_remote.py (697e3099): every pscratch source but $UNI on the login node
#                (f82440e2), every /global/cfs source and $UNI on dtn01 (bac9e099); then ibucov_f_remap.py on
#                the login node re-paths G2R's miss map to the staged $UNI                               (0 node-h)
#   redeploy     the fence and no live ibucovf_ job; the existing deploy clone fetched and checked out at M (detached);
#                then HEAD = M, clean, and its config, remote and unit at the bound digests; writes only in deploy/ (0 node-h)
#   pilot        the fence and the gate (submit_ok); the deploy at M, clean, its unit and config at the bound digests;
#                the pilot job (ibucovf_pilot, 00:30:00) submitted from jobs/ibucovf_pilot-<UTC>.sbatch (one name per submit);
#                every remote call of the fence and of pilot under a local wall (WALL s; TERM, KILL 10 s later)
#                                                                                                 (0.5 node-h held)
#   fetch-pilot  sacct of the pilot (COMPLETED), its MaxRSS/elapsed steps and billing, and an O_NOATIME tar of the six
#                units' products plus the node's SHA256SUMS-<job>; then the pilot verdict                  (0 node-h)
#   drop-run1    lists RUN1 (the 2026-12-01 stage STOP's namespace), refuses unless it is exactly the STOP's
#                leftovers (deploy/ and empty out/, jobs/, stage/), then rm -rf of that one path and test ! -e (0 node-h)
# usage: ibucov_f_connect.sh MODE OUT_DIR M [--check-only]
#   OUT_DIR must not exist (claimed with plain mkdir). M is the bound commit: the local checkout's HEAD and origin's.
#   --check-only runs every local gate and exits before any ssh.
# env: IBUCOVF_LOG (the local submission log, required), IBUCOVF_STAT (purge's stat.tsv, required by stage),
#      IBUCOVF_EXTRA_FAMILIES (optional, comma-separated job-name prefixes the fence adds to the bound list).
# Exit codes: 0 OK; 2 usage; 3 a local gate; 4 the cert; 5 the fence or gate; 6 a connect; 7 a remote or local check.
umask 077
set -C
MODE=${1:-}; OUT=${2:-}; M=${3:-}; FLAG=${4:-}
case "$MODE" in purge|stage|redeploy|pilot|fetch-pilot|drop-run1) ;; *) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;; esac
[ -n "$OUT" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: usage: MODE OUT_DIR M [--check-only]"; exit 2; }
case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag '$FLAG'"; exit 2 ;; esac
[ "$#" -le 4 ] || { echo "REFUSED: too many arguments"; exit 2; }

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
REMOTE=$D/ibucov_f_remote.py; DECIDE=$D/ibucov_f_decide.py; JOBS=$D/ibucov_f_jobs.py
READOUT=$D/ibucov_f_readout.py; CONFIG=$D/config.json
GUARD=$D/ibucov_f_stage_guard.py; REMAP=$D/ibucov_f_remap.py
REMOTE_SHA=697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892
GUARD_SHA=b5533122a29cda8ef45ea36c6754d92bdf44852a27cc8144ebd9893f2ede90c8
REMAP_SHA=2f5ed13a487ec51c4bdb52ce07b6273290fe33c6c23f8bc2f726f6dda18984e9
DECIDE_SHA=a080e7ac9dd796bc96044814d7888cf642e3a31c9ff236ce852df9064b58d833
JOBS_SHA=2ab9db705b5d4ebde189ef52a630b172eb19a4e2bd8b355d66c363b0b42e38f2
READOUT_SHA=fa0317ec8705f239ca94c987f832f948cd67064c89323affd5770f011fd78433
CONFIG_SHA=b0a70cc3c21325bc08121e5f6c5a55526471749e45a221ac15332c6554cc2e38
HOST=saul.nersc.gov
RUN1=/pscratch/sd/j/josephrb/ibucov-f-run1
DTN=dtn01.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
PILOT_LIMIT_S=1800
HERE_REL=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

refuse() { echo "REFUSED: $2"; exit "$1"; }
pin() { local s; s=$(shasum -a 256 "$1") && [ "${s%% *}" = "$2" ] || refuse 3 "$(basename "$1") is not $2 (${s%% *})"; }
WALL=180     # local wall (s) on each remote call of the fence and of pilot (amendment 2): TERM, then KILL 10 s later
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

# --- local gates: the helpers and the config by sha256; the checkout at M, clean, and M on origin
pin "$REMOTE" "$REMOTE_SHA"; pin "$DECIDE" "$DECIDE_SHA"; pin "$JOBS" "$JOBS_SHA"; pin "$READOUT" "$READOUT_SHA"
pin "$CONFIG" "$CONFIG_SHA"; pin "$GUARD" "$GUARD_SHA"; pin "$REMAP" "$REMAP_SHA"
[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"
st=$(git -C "$D" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"
LOG=${IBUCOVF_LOG:?IBUCOVF_LOG (the submission log) is required}
[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"
if [ "$MODE" = stage ]; then STAT=${IBUCOVF_STAT:?IBUCOVF_STAT is required for stage}; [ -f "$STAT" ] || refuse 3 "no stat.tsv"; fi
NS=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["namespace"])' "$CONFIG") || refuse 3 "config"
[[ "$NS" =~ ^/pscratch/sd/j/josephrb/ibucov-f-[a-z0-9-]+$ ]] || refuse 3 "namespace $NS"
[ "$NS" != "$RUN1" ] || refuse 3 "the namespace is RUN1, which only drop-run1 touches"
echo "local gates passed: remote $REMOTE_SHA, guard $GUARD_SHA, remap $REMAP_SHA, decide $DECIDE_SHA, jobs $JOBS_SHA, readout $READOUT_SHA, config $CONFIG_SHA, M $M"

left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    && [ "$left" -gt 1800 ] 2>/dev/null || refuse 4 "the NERSC cert has under 30 minutes left, or could not be read ($left)"
echo "cert: ${left} s left"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

mkdir "$OUT" || refuse 3 "OUT_DIR $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt"
{ echo "remote $REMOTE_SHA"; echo "guard $GUARD_SHA"; echo "remap $REMAP_SHA"; echo "decide $DECIDE_SHA"; echo "jobs $JOBS_SHA"; echo "readout $READOUT_SHA";
  echo "config $CONFIG_SHA"; echo "M $M"; echo "wrapper $(shasum -a 256 "$0" | cut -d' ' -f1)";
  echo "extra_families ${IBUCOVF_EXTRA_FAMILIES:-}"; } > "$OUT/code.txt" || refuse 3 "code.txt"
[ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
[ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"

# --- the fence (every mode): sacct without -s, and squeue; decided locally
walled sacct /dev/null "$OUT/sacct.txt" "$OUT/sacct.err" "${SSH[@]}" "$HOST" \
    'sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State,ElapsedRaw,AllocTRES' \
    || refuse 6 "sacct failed (rc $?; 124 = local wall); see sacct.err"
walled squeue /dev/null "$OUT/squeue.txt" "$OUT/squeue.err" "${SSH[@]}" "$HOST" 'squeue -h -u josephrb -o "%i|%j|%T"' \
    || refuse 6 "squeue failed (rc $?; 124 = local wall); see squeue.err"
python3 -I -B "$DECIDE" fence "$OUT/sacct.txt" "$OUT/squeue.txt" "$LOG" > "$OUT/fence.txt" || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
echo "fence clear at $(date -u +%T)Z"

case "$MODE" in
purge)
  python3 -I -B -c '
import json, sys
sys.path.insert(0, sys.argv[2]); import ibucov_f_decide as d
print("\n".join(sorted(d.inputs(json.load(open(sys.argv[1]))))))' "$CONFIG" "$D" > "$OUT/paths.txt" || refuse 3 "path list"
  PATHS=(); while IFS= read -r x; do PATHS+=("$x"); done < "$OUT/paths.txt"      # no mapfile: /bin/bash 3.2 on macOS
  [ "${#PATHS[@]}" -gt 0 ] || refuse 3 "empty path list"
  "${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B - stat ${PATHS[*]}" < "$REMOTE" > "$OUT/stat.tsv" 2> "$OUT/stat.err" \
      || refuse 6 "the stat connect failed; see stat.err"
  python3 -I -B "$DECIDE" purge "$CONFIG" "$OUT/stat.tsv" > "$OUT/purge.txt" || refuse 7 "purge: $(tail -1 "$OUT/purge.txt")"
  ;;
stage)
  "${SSH[@]}" "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed"
  python3 -I -B "$DECIDE" quota "$CONFIG" "$STAT" "$OUT/showquota.txt" > "$OUT/quota.txt" || refuse 7 "quota: $(tail -1 "$OUT/quota.txt")"
  "${SSH[@]}" "$HOST" "set -e; test ! -e '$NS'; mkdir -m 700 '$NS' '$NS/out' '$NS/jobs'; \
      git clone -q https://github.com/josephbaileyy/MINERvA-OmniFold.git '$NS/deploy'; \
      git -C '$NS/deploy' -c advice.detachedHead=false checkout -q '$M'; \
      test \"\$(git -C '$NS/deploy' rev-parse HEAD)\" = '$M'; test -z \"\$(git -C '$NS/deploy' status --porcelain)\"; \
      sha256sum '$NS/deploy/$HERE_REL/config.json' '$NS/deploy/$HERE_REL/ibucov_f_remote.py'" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the deploy failed; see deploy.txt"
  grep -q "^$CONFIG_SHA " "$OUT/deploy.txt" || refuse 7 "the deploy's config.json is not $CONFIG_SHA"
  grep -q "^$REMOTE_SHA " "$OUT/deploy.txt" || refuse 7 "the deploy's ibucov_f_remote.py is not $REMOTE_SHA"
  python3 -I -B "$DECIDE" plan "$CONFIG" login > "$OUT/plan-login.txt" || refuse 3 "login stage plan: $(tail -1 "$OUT/plan-login.txt")"
  python3 -I -B "$DECIDE" plan "$CONFIG" dtn > "$OUT/plan-dtn.txt" || refuse 3 "dtn stage plan: $(tail -1 "$OUT/plan-dtn.txt")"
  python3 -I -B "$DECIDE" remap-args "$CONFIG" > "$OUT/remap-args.txt" || refuse 3 "remap arguments"
  LOGIN=(); while IFS= read -r x; do LOGIN+=("$x"); done < "$OUT/plan-login.txt"
  DTNP=(); while IFS= read -r x; do DTNP+=("$x"); done < "$OUT/plan-dtn.txt"
  RARGS=(); while IFS= read -r x; do RARGS+=("$x"); done < "$OUT/remap-args.txt"
  [ "${#LOGIN[@]}" -gt 0 ] && [ "${#DTNP[@]}" -gt 0 ] && [ "${#RARGS[@]}" = 7 ] || refuse 3 "an empty stage plan or remap"
  for x in "${LOGIN[@]}" "${DTNP[@]}" "${RARGS[@]}"; do     # each goes unquoted into a remote shell's command line
    [[ "$x" =~ ^[A-Za-z0-9._/+=-]+$ ]] || refuse 3 "a planned argument holds a character outside [A-Za-z0-9._/+=-]: $x"
  done
  RDEP="$NS/deploy/$HERE_REL/ibucov_f_remote.py"
  "${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B - '$RDEP' stage '$NS' ${LOGIN[*]}" < "$GUARD" > "$OUT/stage-login.txt" \
      2> "$OUT/stage-login.err" || refuse 6 "the login staging failed; see stage-login.err"
  "${SSH[@]}" "$DTN" "/usr/bin/python3 -I -B - '$RDEP' stage '$NS' ${DTNP[*]}" < "$GUARD" > "$OUT/stage-dtn.txt" \
      2> "$OUT/stage-dtn.err" || refuse 6 "the DTN staging failed; see stage-dtn.err"
  cat "$OUT/stage-login.txt" "$OUT/stage-dtn.txt" > "$OUT/staged.txt" || refuse 7 "staged.txt"
  python3 -I -B "$DECIDE" staged "$CONFIG" "$OUT/staged.txt" > "$OUT/staged-check.txt" || refuse 7 "staged: $(tail -1 "$OUT/staged-check.txt")"
  "${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B - ${RARGS[*]}" < "$REMAP" > "$OUT/remap.txt" 2> "$OUT/remap.err" \
      || refuse 6 "the map re-path failed; see remap.err"
  python3 -I -B "$DECIDE" remapped "$CONFIG" "$OUT/remap.txt" > "$OUT/remap-check.txt" || refuse 7 "remap: $(tail -1 "$OUT/remap-check.txt")"
  ;;
drop-run1)
  "${SSH[@]}" "$HOST" "find '$RUN1' -xdev -printf '%y\t%P\n'" < /dev/null > "$OUT/run1-tree.txt" 2> "$OUT/run1-tree.err" \
      || refuse 6 "the run1 listing failed; see run1-tree.err"
  python3 -I -B "$DECIDE" run1-tree "$OUT/run1-tree.txt" > "$OUT/run1-check.txt" || refuse 7 "run1: $(tail -1 "$OUT/run1-check.txt")"
  "${SSH[@]}" "$HOST" "rm -rf -- '$RUN1' && test ! -e '$RUN1' && echo GONE" < /dev/null > "$OUT/drop.txt" 2> "$OUT/drop.err" \
      || refuse 6 "the run1 removal failed; see drop.err"
  [ "$(cat "$OUT/drop.txt")" = GONE ] || refuse 7 "run1 is not gone"
  ;;
redeploy)
  live=$(awk -F'|' 'tolower($2) ~ /^ibucovf_/ {print $1}' "$OUT/squeue.txt") || refuse 3 "reading squeue.txt"
  [ -z "$live" ] || refuse 5 "ibucovf_ job(s) $live are live: the deploy is never moved under a queued or running job"
  UNIT_SHA=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["code_sha256"][sys.argv[2] + "/ibucov_f_unit.py"])' \
      "$CONFIG" "$HERE_REL") || refuse 3 "the config has no unit digest"
  "${SSH[@]}" "$HOST" "set -e; test -d '$NS/deploy' && test ! -L '$NS/deploy'; git -C '$NS/deploy' fetch -q origin; \
      git -C '$NS/deploy' -c advice.detachedHead=false checkout -q --detach '$M'; \
      git -C '$NS/deploy' rev-parse HEAD; s=\$(git -C '$NS/deploy' status --porcelain) || exit 1; echo \${#s}; \
      sha256sum '$NS/deploy/$HERE_REL/config.json' '$NS/deploy/$HERE_REL/ibucov_f_remote.py' '$NS/deploy/$HERE_REL/ibucov_f_unit.py'" \
      < /dev/null > "$OUT/redeploy.txt" 2> "$OUT/redeploy.err" || refuse 6 "the redeploy failed; see redeploy.txt and redeploy.err"
  want=$(printf '%s\n0\n%s  %s\n%s  %s\n%s  %s' "$M" "$CONFIG_SHA" "$NS/deploy/$HERE_REL/config.json" \
      "$REMOTE_SHA" "$NS/deploy/$HERE_REL/ibucov_f_remote.py" "$UNIT_SHA" "$NS/deploy/$HERE_REL/ibucov_f_unit.py")
  [ "$(cat "$OUT/redeploy.txt")" = "$want" ] || refuse 7 "the deploy is not M, clean, with the bound config, remote and unit"
  ;;
pilot)
  python3 -I -B "$DECIDE" submit "$OUT/sacct.txt" "$OUT/squeue.txt" "$LOG" "$PILOT_LIMIT_S" > "$OUT/gate.txt" \
      || refuse 5 "the gate: $(tail -1 "$OUT/gate.txt")"
  UNIT_SHA=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["code_sha256"][sys.argv[2] + "/ibucov_f_unit.py"])' \
      "$CONFIG" "$HERE_REL") || refuse 3 "the config has no unit digest"
  walled deploy-check /dev/null "$OUT/deploy-check.txt" "$OUT/deploy-check.txt" "${SSH[@]}" "$HOST" \
      "set -e; git -C '$NS/deploy' rev-parse HEAD; s=\$(git -C '$NS/deploy' status --porcelain) || exit 1; echo \${#s}; \
      sha256sum '$NS/deploy/$HERE_REL/ibucov_f_unit.py' '$NS/deploy/$HERE_REL/config.json'" \
      || refuse 6 "the deploy check failed (rc $?; 124 = local wall); see deploy-check.txt"
  want=$(printf '%s\n0\n%s  %s\n%s  %s' "$M" "$UNIT_SHA" "$NS/deploy/$HERE_REL/ibucov_f_unit.py" \
      "$CONFIG_SHA" "$NS/deploy/$HERE_REL/config.json")
  [ "$(cat "$OUT/deploy-check.txt")" = "$want" ] || refuse 7 "the deploy is not M, clean, with the bound unit and config"
  python3 -I -B "$DECIDE" pilot-sbatch "$CONFIG" "$M" > "$OUT/ibucovf_pilot.sbatch" || refuse 3 "the pilot job script"
  JOBF="$NS/jobs/ibucovf_pilot-$(date -u +%Y%m%dT%H%M%SZ).sbatch"      # one name per submit (amendment 2)
  echo "$JOBF" > "$OUT/jobfile.txt" || refuse 3 "jobfile.txt"
  walled submit "$OUT/ibucovf_pilot.sbatch" "$OUT/submit.txt" "$OUT/submit.err" "${SSH[@]}" "$HOST" \
      "set -eC; f='$JOBF'; test ! -L \"\$f\"; test ! -e \"\$f\"; cat > \"\$f\"; sbatch --parsable \"\$f\"" \
      || refuse 6 "the submission failed (rc $?; 124 = local wall); see submit.err. A job may exist unlogged: the next fence refuses on it"
  raw=$(cat "$OUT/submit.txt") || refuse 6 "submit.txt"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw' (an unlogged ibucovf_ job refuses the next fence)"
  jid=${BASH_REMATCH[1]}
  echo "submitted job $jid"
  echo "$jid $PILOT_LIMIT_S ibucovf_pilot" >> "$LOG" || refuse 7 "job $jid is submitted but the log append failed: log it before any connect"
  echo "$jid" > "$OUT/jobid.txt" || refuse 7 "job $jid is submitted and logged, but jobid.txt failed"
  ;;
fetch-pilot)
  jid=$(awk '$3 == "ibucovf_pilot" {print $1}' "$LOG" | tail -1)
  [[ "$jid" =~ ^[0-9]+$ ]] || refuse 3 "no pilot job in the submission log"
  "${SSH[@]}" "$HOST" "sacct -j $jid -n -P -o JobID,JobName,State,ExitCode,ElapsedRaw,MaxRSS,NodeList,AllocTRES" < /dev/null \
      > "$OUT/sacct-pilot.txt" 2> "$OUT/sacct-pilot.err" || refuse 6 "sacct of the pilot failed"
  st=$(awk -F'|' -v j="$jid" '($1 "") == (j "") {print $3}' "$OUT/sacct-pilot.txt")     # string, not numeric: 777.0 != 777
  [ "$st" = COMPLETED ] || refuse 7 "the pilot's state is '$st', not COMPLETED"
  python3 -I -B -c '
import sys; sys.path.insert(0, sys.argv[1]); import ibucov_f_readout as r
for n in r.PILOT:
    for e in ("done", "npz", "root"): print(f"{n}.{e}")
print(f"SHA256SUMS-{sys.argv[2]}")' "$D" "$jid" > "$OUT/names.txt" || refuse 3 "pilot names"
  NAMES=(); while IFS= read -r x; do NAMES+=("$x"); done < "$OUT/names.txt"
  [ "${#NAMES[@]}" = 19 ] || refuse 3 "pilot names: ${#NAMES[@]}, not 19"
  "${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B - fetch '$NS' out ${NAMES[*]}" < "$REMOTE" > "$OUT/pilot.tar" \
      2> "$OUT/fetch.err" || refuse 6 "the fetch failed; see fetch.err"
  [ "$(tail -n 1 "$OUT/fetch.err")" = "FETCH-DONE ${#NAMES[@]} files" ] || refuse 7 "the fetch did not finish"
  python3 -I -B "$DECIDE" pilot-verdict "$CONFIG" "$OUT/pilot.tar" "$OUT/sacct-pilot.txt" "$jid" "$M" "$OUT/pilot" \
      > "$OUT/pilot-verdict.txt" || refuse 7 "the pilot verdict: $(tail -1 "$OUT/pilot-verdict.txt")"
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "IBUCOV-F $MODE OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
exit 0
