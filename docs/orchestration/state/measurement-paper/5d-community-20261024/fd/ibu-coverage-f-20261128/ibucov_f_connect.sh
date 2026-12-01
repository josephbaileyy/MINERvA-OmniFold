#!/bin/bash
# IBUCOV-F connect driver (IBUCOV-F-DECLARATION.md sections 5, 8, 10, 11). Each mode is ONE connect, on its own GO.
#   purge        stat only (no open) of every declared input, plus the fence; before cov2d's ack        (0 node-h)
#   stage        the fence; showquota and the projected use (<= 90 %); the deploy clone at M; the login-node
#                O_NOATIME copies and the DTN lateral copies into the namespace, each at its digest      (0 node-h)
#   pilot        the fence and the gate (submit_ok); the deploy at M, clean, its unit and config at the bound digests;
#                the pilot job (ibucovf_pilot, 00:30:00) submitted                                       (0.5 node-h held)
#   fetch-pilot  sacct of the pilot (COMPLETED), its MaxRSS/elapsed steps and billing, and an O_NOATIME tar of the six
#                units' products plus the node's SHA256SUMS-<job>; then the pilot verdict                  (0 node-h)
# usage: ibucov_f_connect.sh MODE OUT_DIR M [--check-only]
#   OUT_DIR must not exist (claimed with plain mkdir). M is the bound commit: the local checkout's HEAD and origin's.
#   --check-only runs every local gate and exits before any ssh.
# env: IBUCOVF_LOG (the local submission log, required), IBUCOVF_STAT (purge's stat.tsv, required by stage),
#      IBUCOVF_EXTRA_FAMILIES (optional, comma-separated job-name prefixes the fence adds to the bound list).
# Exit codes: 0 OK; 2 usage; 3 a local gate; 4 the cert; 5 the fence or gate; 6 a connect; 7 a remote or local check.
umask 077
set -C
MODE=${1:-}; OUT=${2:-}; M=${3:-}; FLAG=${4:-}
case "$MODE" in purge|stage|pilot|fetch-pilot) ;; *) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;; esac
[ -n "$OUT" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: usage: MODE OUT_DIR M [--check-only]"; exit 2; }
case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag '$FLAG'"; exit 2 ;; esac
[ "$#" -le 4 ] || { echo "REFUSED: too many arguments"; exit 2; }

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
REMOTE=$D/ibucov_f_remote.py; DECIDE=$D/ibucov_f_decide.py; JOBS=$D/ibucov_f_jobs.py
READOUT=$D/ibucov_f_readout.py; CONFIG=$D/config.json
REMOTE_SHA=d7b7c636ac5f7ee46403b95170f42856bf05fad8f93d40ef841f607258769951
DECIDE_SHA=b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34
JOBS_SHA=0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327
READOUT_SHA=eaadc323098b18f8a93b450186e3ed1daf56a1c8a3ffe40b8737bb36c08acb6c
CONFIG_SHA=aabae6a4e94cceb227a2c85853955079de3f63f6920f10dfa3f136d3bf141c1d
HOST=saul.nersc.gov
DTN=dtn01.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
PILOT_LIMIT_S=1800
HERE_REL=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

refuse() { echo "REFUSED: $2"; exit "$1"; }
pin() { local s; s=$(shasum -a 256 "$1") && [ "${s%% *}" = "$2" ] || refuse 3 "$(basename "$1") is not $2 (${s%% *})"; }

# --- local gates: the helpers and the config by sha256; the checkout at M, clean, and M on origin
pin "$REMOTE" "$REMOTE_SHA"; pin "$DECIDE" "$DECIDE_SHA"; pin "$JOBS" "$JOBS_SHA"; pin "$READOUT" "$READOUT_SHA"
pin "$CONFIG" "$CONFIG_SHA"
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
echo "local gates passed: remote $REMOTE_SHA, decide $DECIDE_SHA, jobs $JOBS_SHA, readout $READOUT_SHA, config $CONFIG_SHA, M $M"

left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    && [ "$left" -gt 1800 ] 2>/dev/null || refuse 4 "the NERSC cert has under 30 minutes left, or could not be read ($left)"
echo "cert: ${left} s left"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

mkdir "$OUT" || refuse 3 "OUT_DIR $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt"
{ echo "remote $REMOTE_SHA"; echo "decide $DECIDE_SHA"; echo "jobs $JOBS_SHA"; echo "readout $READOUT_SHA";
  echo "config $CONFIG_SHA"; echo "M $M"; echo "wrapper $(shasum -a 256 "$0" | cut -d' ' -f1)";
  echo "extra_families ${IBUCOVF_EXTRA_FAMILIES:-}"; } > "$OUT/code.txt" || refuse 3 "code.txt"
[ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
[ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"

# --- the fence (every mode): sacct without -s, and squeue; decided locally
"${SSH[@]}" "$HOST" 'sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State,ElapsedRaw,AllocTRES' \
    < /dev/null > "$OUT/sacct.txt" 2> "$OUT/sacct.err" || refuse 6 "sacct failed; see sacct.err"
"${SSH[@]}" "$HOST" 'squeue -h -u josephrb -o "%i|%j|%T"' < /dev/null > "$OUT/squeue.txt" 2> "$OUT/squeue.err" \
    || refuse 6 "squeue failed; see squeue.err"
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
      sha256sum '$NS/deploy/$HERE_REL/config.json'" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the deploy failed; see deploy.txt"
  grep -q "^$CONFIG_SHA " "$OUT/deploy.txt" || refuse 7 "the deploy's config.json is not $CONFIG_SHA"
  python3 -I -B -c '
import json, sys
sys.path.insert(0, sys.argv[2]); import ibucov_f_decide as d
for s, t, h in d.stage_plan(json.load(open(sys.argv[1]))):
    if "/laterals/" not in t: print(s); print(t); print(h)' "$CONFIG" "$D" > "$OUT/plan-login.txt" || refuse 3 "login stage plan"
  python3 -I -B -c '
import json, sys
sys.path.insert(0, sys.argv[2]); import ibucov_f_decide as d
for s, t, h in d.stage_plan(json.load(open(sys.argv[1]))):
    if "/laterals/" in t: print(s); print(t); print(h)' "$CONFIG" "$D" > "$OUT/plan-dtn.txt" || refuse 3 "dtn stage plan"
  LOGIN=(); while IFS= read -r x; do LOGIN+=("$x"); done < "$OUT/plan-login.txt"
  DTNP=(); while IFS= read -r x; do DTNP+=("$x"); done < "$OUT/plan-dtn.txt"
  [ "${#LOGIN[@]}" -gt 0 ] && [ "${#DTNP[@]}" -gt 0 ] || refuse 3 "an empty stage plan"
  "${SSH[@]}" "$HOST" "/usr/bin/python3 -I -B - stage '$NS' ${LOGIN[*]}" < "$REMOTE" > "$OUT/stage-login.txt" \
      2> "$OUT/stage-login.err" || refuse 6 "the login staging failed; see stage-login.err"
  "${SSH[@]}" "$DTN" "/usr/bin/python3 -I -B - stage '$NS' ${DTNP[*]}" < "$REMOTE" > "$OUT/stage-dtn.txt" \
      2> "$OUT/stage-dtn.err" || refuse 6 "the DTN staging failed; see stage-dtn.err"
  cat "$OUT/stage-login.txt" "$OUT/stage-dtn.txt" > "$OUT/staged.txt" || refuse 7 "staged.txt"
  python3 -I -B "$DECIDE" staged "$CONFIG" "$OUT/staged.txt" > "$OUT/staged-check.txt" || refuse 7 "staged: $(tail -1 "$OUT/staged-check.txt")"
  ;;
pilot)
  python3 -I -B "$DECIDE" submit "$OUT/sacct.txt" "$OUT/squeue.txt" "$LOG" "$PILOT_LIMIT_S" > "$OUT/gate.txt" \
      || refuse 5 "the gate: $(tail -1 "$OUT/gate.txt")"
  UNIT_SHA=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["code_sha256"][sys.argv[2] + "/ibucov_f_unit.py"])' \
      "$CONFIG" "$HERE_REL") || refuse 3 "the config has no unit digest"
  "${SSH[@]}" "$HOST" "set -e; git -C '$NS/deploy' rev-parse HEAD; s=\$(git -C '$NS/deploy' status --porcelain) || exit 1; echo \${#s}; \
      sha256sum '$NS/deploy/$HERE_REL/ibucov_f_unit.py' '$NS/deploy/$HERE_REL/config.json'" \
      < /dev/null > "$OUT/deploy-check.txt" 2>&1 || refuse 6 "the deploy check failed; see deploy-check.txt"
  want=$(printf '%s\n0\n%s  %s\n%s  %s' "$M" "$UNIT_SHA" "$NS/deploy/$HERE_REL/ibucov_f_unit.py" \
      "$CONFIG_SHA" "$NS/deploy/$HERE_REL/config.json")
  [ "$(cat "$OUT/deploy-check.txt")" = "$want" ] || refuse 7 "the deploy is not M, clean, with the bound unit and config"
  python3 -I -B "$DECIDE" pilot-sbatch "$CONFIG" "$M" > "$OUT/ibucovf_pilot.sbatch" || refuse 3 "the pilot job script"
  raw=$("${SSH[@]}" "$HOST" "set -eC; f='$NS/jobs/ibucovf_pilot.sbatch'; test ! -e \"\$f\"; cat > \"\$f\"; sbatch --parsable \"\$f\"" \
      < "$OUT/ibucovf_pilot.sbatch" 2> "$OUT/submit.err") || refuse 6 "the submission failed; see submit.err"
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
