#!/bin/bash
# The POT_Total discriminating read, login step (saul), sent on stdin by connect_potread.sh as
#   bash -s <M> submit <EXEMPT>
# EXEMPT is '-' or the cov2d ack's EAV139_EXEMPT_JOBS with commas for spaces: id:name pairs of OTHER lanes' live jobs
# the fence may ignore (every eav139 window lists it). No eav139_ job is ever exempt. An entry 'id:name' also covers
# that array's tasks; an entry 'id_N:name' covers that task only.
# M is the commit that merges this package (named in the director's GO). Spec: POT-TOTAL-SPEC.txt (d8182039,
# approved); route R2, a direct ROOT open on compute (DIR-RULING-POTREAD-ROUTE-20261214). Built from login_f0.sh
# (lane/eav139-f0-launch-20261214): its cancel, trap and publish logic are carried unchanged; the fence and the
# read-back are extended (README, "Changed after read 1"); also different: one mode, one GPU-node job (eav139_potread; m3246_g, the
# director's GPU-only rule of 2026-12-15: no new m3246 CPU) whose sbatch line is written here (so this script's sha256 binds
# it), the bound list, and job_fence_check (A0-N) over the bound readset, on the clone, just before sbatch.
# In order, each refusing with STOP, and every command whose output a gate reads must itself succeed:
#   1. the arguments; ENS_DRY_RUN, BASH_ENV, ENV and the Slurm input variables are not in this shell's environment;
#   2. the submit lock P/eav139-potread-submit.lock, taken by an exclusive mkdir (removed on every exit this script
#      reaches; a stale one is a STOP: check the queue, then remove it by hand); no eav139_potread job is queued; no
#      job of ours at all is pending or running unless EXEMPT names it (by id and exact name; squeue prints the name
#      last, then an end mark '|'; a row without the mark is a STOP); no cov2d job is unended and no eav139_potread
#      job ran in the last 14 days (sacct: this read is one submit, so any earlier one, ended or not, is a STOP);
#   3. the PW, new, named by the UTC second: eav139-potread-<UTC> under /pscratch, reserved by an exclusive mkdir 0700;
#   4. the deploy: a fresh clone at M, clean, the bound blobs (BOUND block, exactly N_BOUND rows, sha256sum --strict);
#   5. iris: the job's held node-h (one GPU node x 0:30) is at most half m3246_g's balance; lfs quota: headroom holds
#      NEED_KIB; the job script copy is its bound digest;
#   6. job_fence_check.py --repo <clone> --readset <bound readset>: rc 0, 0 hits, 1818 rows, no read-mode mismatch;
#      then the fence of step 2 again (last, so no queue change hides behind the scan); then sbatch (its output is the
#      bare job id), read back (ONE record, JobId the id: name, Account=m3246_g, QOS=gpu_debug exactly, TimeLimit, one
#      node, Features exactly gpu or gpu&a100, TresPerNode=gres/gpu:4, not an array; Requeue and OverSubscribe recorded), then SUBMITTED. The job gets <PW> <M> <BSHA>, BSHA the sha256 of
#      bound.sha256, so the job refuses a bound list changed after this check.
# CANCEL (login_f0.sh's): from the sbatch on, ANY way out but the final exit 0 cancels this run's job, by id AND by
# name (the name joins the cancel list only just before its sbatch, under the submit lock), then reads the queue back
# into PW/logs/cancel.txt. Writes only under PW, and the submit lock. Not under set -u.
M=$1; MODE=$2; EXEMPT=${3:-}
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
PKG=docs/orchestration/state/v2-20261130/eavail139/potread-20261214
A0N=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
J=eav139_potread
N_BOUND=9                                   # the BOUND block's rows (fill_potread_pins.py writes them)
TL=00:30:00; NODE_H=0.5                     # the spec's budget: one GPU debug node (m3246_g), at most 0.5 GPU node-h
NEED_KIB=1048576                            # 1 GiB: the deploy and two text outputs
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=; LOCKD=
NAME_RE='^eav139_potread$'                  # this package's job name, and only that
cancel_all() {   # idempotent; never stops on its own output (PIPE ignored); nothing once the run is DONE
  [ -n "$CANCELLED" ] || [ -n "$DONE" ] && return 0
  CANCELLED=1
  trap '' PIPE TERM INT HUP
  [ "${#JOBS[@]}" -gt 0 ] || [ "${#NAMES[@]}" -gt 0 ] || return 0
  local rc=0 n left msg
  local q=
  if [ "${#JOBS[@]}" -gt 0 ]; then timeout 20 scancel "${JOBS[@]}" || rc=1; fi
  for n in "${NAMES[@]}"; do
    [[ $n =~ $NAME_RE ]] || { rc=1; continue; }          # never a name that could reach another lane's job
    timeout 20 scancel -u josephrb -n "$n" || rc=1
  done
  if [ "${#NAMES[@]}" -gt 0 ]; then
    q=$(timeout 20 squeue -u josephrb -h -o '%i %j %T' -n "$(IFS=,; echo "${NAMES[*]}")") || { rc=1; q="(squeue failed)"; }
    left=$(awk '$3 != "CANCELLED" && $3 != "COMPLETING" && NF' <<< "$q") || { rc=1; left="(awk failed)"; }
    [ -z "$left" ] || rc=1
  fi
  q=${q//$'\n'/;}; left=${left//$'\n'/;}
  if [ "$rc" -eq 0 ]; then msg="cancelled ids=[${JOBS[*]}] names=[${NAMES[*]}] queue after=[$q]"
  else msg="CANCEL FAILED ids=[${JOBS[*]}] names=[${NAMES[*]}] still queued=[$left] queue after=[$q]"; fi
  [ -n "$CLOG" ] && echo "$(date -u +%FT%TZ) $msg" >> "$CLOG"
  echo "$msg"
}
stop() {   # after SUBMITTED (DONE) the submit is complete: the job stays queued, and the STOP says so
  trap '' PIPE; cancel_all
  if [ -n "$DONE" ]; then
    msg="AFTER SUBMITTED: ids=[${JOBS[*]}] stay queued (the submit completed); STOP $*"
    [ -n "$CLOG" ] && echo "$(date -u +%FT%TZ) $msg" >> "$CLOG"; echo "$msg"
  fi
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
trap 'stop "signal TERM"' TERM
trap 'stop "signal INT"' INT
trap 'stop "signal HUP"' HUP
trap 'trap "" PIPE; exec >> "${CLOG:-/dev/null}" 2>&1; echo "SIGPIPE: the console is gone; the rest is here"
      stop "SIGPIPE (the log tee or the connection is gone)"' PIPE
trap '[ -n "$DONE" ] || cancel_all; [ -z "$LOCKD" ] || rmdir -- "$LOCKD" 2>/dev/null' EXIT
case "$MODE" in
  submit) [ "$#" -eq 3 ] || { echo "STOP usage: <M> submit <EXEMPT>"; exit 2; }
          XS=()
          if [ "$EXEMPT" != - ]; then
            XRE='^[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+(,[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+)*$'
            [[ $EXEMPT =~ $XRE ]] || { echo "STOP EXEMPT is not '-' or comma-separated id:name pairs"; exit 2; }
            IFS=, read -r -a XS <<< "$EXEMPT"
            for x in "${XS[@]}"; do
              [[ ${x#*:} != eav139_* ]] || { echo "STOP EXEMPT may not exempt our own job $x"; exit 2; }
            done
          fi ;;
  *) echo "STOP mode must be submit"; exit 2 ;;
esac
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login environment (sbatch would export it)"; exit 2; }
[ -z "${BASH_ENV+x}${ENV+x}" ] || { echo "STOP BASH_ENV or ENV is set in the login environment (sbatch would export it)"; exit 2; }
bad=; for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_JOB_ID|SLURM_JOBID|SLURM_CLUSTERS|SLURM_CONF) bad="$bad $v" ;; esac; done
[ -z "$bad" ] || { echo "STOP Slurm input variables in the login environment:$bad"; exit 2; }
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "login env: $v=[${!v}] (cleared for this script's python; the job unsets it too)"; done
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
TS=$(date -u +%Y%m%dT%H%M%SZ) && [[ $TS =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP date gave [$TS]"; exit 2; }
PW=$P/eav139-potread-$TS
DD=$PW/deploy; W=$DD/wrapper
[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE PW=$PW"
mkdir -- "$P/eav139-potread-submit.lock" \
  || stop "the submit lock $P/eav139-potread-submit.lock exists (another submit, or a stale lock: check the queue, then rmdir it)"
LOCKD=$P/eav139-potread-submit.lock
fence() {   # fence <when>: no eav139_potread job queued; every live job of ours, less the cov2d ack's pairs
  local sq nq id st tl nd name ok x xi xn i left= ids=() names=()
  sq=$(squeue --me -h -o '%i %T %l %D %j|') || stop "squeue failed ($1)"
  echo "squeue ($1): [${sq//$'\n'/;}]"
  while read -r id st tl nd name; do                # read keeps the rest of the line: the name, then the end mark
    [ -n "$id" ] || continue
    [[ $name == *"|" ]] || stop "squeue printed a row without its end mark ($1): $id"
    ids+=("$id"); names+=("${name%|}")
  done <<< "$sq"
  nq=0
  for name in "${names[@]}"; do [[ $name == "$J"* ]] && nq=$((nq + 1)); done
  [ "$nq" = 0 ] || stop "an $J job is queued or running ($1)"
  for ((i = 0; i < ${#ids[@]}; i++)); do
    id=${ids[$i]}; name=${names[$i]}
    ok=
    for x in "${XS[@]}"; do
      xi=${x%%:*}; xn=${x#*:}
      [ "$name" = "$xn" ] || continue
      { [ "$id" = "$xi" ] || { [[ $xi != *_* ]] && [ "${id%%_*}" = "$xi" ]; }; } && ok=1
    done
    if [ -n "$ok" ]; then echo "exempt by the cov2d ack: $id $name"; else left="$left $id:$name"; fi
  done
  [ -z "$left" ] || stop "a job of ours is pending or running and not exempt ($1):$left"
  local sa cv pr
  sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed ($1)"
  cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
    || stop "could not read sacct's rows ($1)"
  [ -z "$cv" ] || stop "a cov2d job is unended ($1): ${cv//$'\n'/;}"
  pr=$(awk -F'|' -v j="$J" '$2 == j' <<< "$sa") || stop "could not read sacct's rows ($1)"
  [ -z "$pr" ] || stop "an $J job is in sacct's last 14 days ($1): ${pr//$'\n'/;} (one submit only: a second needs a new GO)"
}
fence start
mkdir -m 0700 "$PW" || stop "could not reserve $PW (exists?)"
mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"
CLOG=$PW/logs/cancel.txt
exec 3>&1                                       # the connection itself, for publish() below
exec > >(tee -a "$PW/logs/login.log"; echo "$?" > "$PW/logs/tee.rc") 2>&1
TRC=
publish() {   # login_f0.sh's publish, unchanged
  exec 1>&3 2>&3
  local i
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
    [ -s "$PW/logs/tee.rc" ] && { TRC=$(cat "$PW/logs/tee.rc"); break; }; sleep 1
  done
  echo "RELAYED tee_rc=${TRC:-none}" || stop "the connection is gone (RELAYED)"
  echo "$1" || stop "the connection is gone (the result line [$1] not delivered)"
  DONE=1
  echo "$1" >> "$PW/logs/login.log" || echo "WARNING login.log append failed (this output is the receipt)"
}
finish() {   # after DONE: rc 0, or rc 4 if the tee did not end cleanly
  [ "$TRC" = 0 ] && exit 0
  echo "AFTER SUBMITTED: the job stays queued; the login.log tee ended [${TRC:-none}], so login.log may be short"
  exit 4
}
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE pid=$$"
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
# --- BOUND (written by fill_potread_pins.py from the files at this commit; its --check fails on any drift)
cat > "$PW/bound.sha256" <<'SUMS'
68a44b6f321303e0d590ee332681007503454c2f28eb4ee58458bc4077ff44a3  2d-unfolding/playlist_manifests/MEFHC_Data.txt
793fa5ea523267d9af1d1ae8ae75c87f73a1a6f7069a51bff4f8e9d0644164ff  docs/orchestration/state/2d-closeout/playlist-spread-20261014/outputs/potcheck.json
7f254f1e7843b5d63003319b59bb9d40cca049e6f18cb7d6204b79471f7fa973  docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/job_fence_check.py
6bdd1239b921cb5f13ef11e2b0fcd8433a7c1ea81c75e6c05ea36a84981ef672  docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/make_readset.py
f53a86f6dec50965d1d45cb77bcfc904228ebd96ffa18eb9f87babeb53d1ba1d  docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/flux4-20261126/production-config.ready.json
5ad344bc7d9e6b9fdc4be81255e7ff7cad9b18d5b195f16b8fbb81329f7bd14c  docs/orchestration/state/v2-20261130/eavail139/potread-20261214/expected-u.json
961ebc9bf1aa56e59d9cc2b67accd93e5d59c26731f7473a122d6d7a73227400  docs/orchestration/state/v2-20261130/eavail139/potread-20261214/pot_meta_sum.py
7cdc5cc6741bcded5889e78158336f90406e18fd57f54ca4fcd328d1b33d5001  docs/orchestration/state/v2-20261130/eavail139/potread-20261214/readset-potread.tsv
4c08a2fc6fcdf1002e3fea93b5c5b317c4d5b16b57d283b6bbc7ce83ac43a44f  docs/orchestration/state/v2-20261130/eavail139/potread-20261214/sbatch_potread.sh
SUMS
# --- end BOUND
[ -s "$PW/bound.sha256" ] || stop "the BOUND block is empty (fill_potread_pins.py was not run)"
nb=$(wc -l < "$PW/bound.sha256") || stop "count the BOUND rows"
[ "$nb" -eq "$N_BOUND" ] || stop "the BOUND block has $nb rows, not $N_BOUND"
(cd "$W" && sha256sum -c --strict "$PW/bound.sha256") || stop "bound blobs differ"
BSHA=$(sha256sum < "$PW/bound.sha256") || stop "hash bound.sha256"; BSHA=${BSHA%% *}
[[ $BSHA =~ ^[0-9a-f]{64}$ ]] || stop "hash bound.sha256 gave [$BSHA]"
ir=$(iris 2>&1) || stop "iris failed"
row=$(awk '$1 == "m3246_g" {print; exit}' <<< "$ir") || stop "could not read iris's rows"; echo "== iris $row"
bal=$("$PYL" -I -B -c 'import re, sys
from fractions import Fraction
rows = [l.split() for l in sys.stdin.read().splitlines() if l.split()[:1] == ["m3246_g"]]
dec = re.compile(r"\d+(\.\d+)?")
assert len(rows) == 1 and len(rows[0]) >= 5 and dec.fullmatch(rows[0][3]) and dec.fullmatch(rows[0][4]), rows
assert dec.fullmatch(sys.argv[1]), sys.argv[1]
b = Fraction(rows[0][4]) - Fraction(rows[0][3])
print(f"{rows[0][4]} - {rows[0][3]}")
sys.exit(0 if Fraction(sys.argv[1]) <= b / 2 else 3)' "$NODE_H" <<< "$ir"); brc=$?
echo "m3246_g balance_node_h=$bal this=$NODE_H rc=$brc"
[ "$brc" = 0 ] || stop "iris: the job's $NODE_H node-h is above half the m3246_g balance [$bal], or iris is unreadable (rc $brc)"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
echo "== lfs quota"; echo "$q"
head=$(awk 'NR==1 && NF>=4 && $1 == "/pscratch" && $2 ~ /^[0-9]+[*]?$/ {u=$2; sub(/[*]$/,"",u); if ($3 ~ /^[0-9]+$/ && $3 > 0) print $3-u}' <<< "$q") \
  || stop "could not read the pscratch quota"
[[ $head =~ ^-?[0-9]+$ ]] || stop "could not read the pscratch quota"
[ "$head" -ge "$NEED_KIB" ] || stop "pscratch headroom $head KiB is under $NEED_KIB"
JOB=$PW/job/sbatch_potread.sh
cp "$W/$PKG/sbatch_potread.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$PKG/sbatch_potread.sh" '$2 == f {print $1}' "$PW/bound.sha256") || stop "read the job script's bound digest"
jh=$(sha256sum < "$JOB") || stop "hash the job script copy"
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "${jh%% *}" = "$want" ] || stop "the job script copy is not the bound one"
ARGV=(--parsable -A m3246_g -C gpu --gpus-per-node=4 -q debug -t "$TL" -N 1 --exclusive --no-requeue -J "$J"   # login_t0.sh's SB
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$JOB" "$PW" "$M" "$BSHA")
printf '%s\n' "sbatch ${ARGV[*]}" >> "$PW/logs/sbatch-line.txt" || stop "sbatch-line.txt"
jobcheck() {   # jobcheck <job id>: read back, ONE record
  local sj n kv
  sj=$(scontrol show job "$1") || stop "scontrol show $1"
  n=$(awk '/^JobId=/ {n++} END {print n + 0}' <<< "$sj") || stop "could not count job $1's records"
  kv=$(tr '\n' ' ' <<< "$sj") || stop "could not flatten job $1's record"; kv=" $kv "
  echo "$1 records=$n$(grep -oE ' (JobId|JobName|Account|QOS|TimeLimit|Features|TresPerNode|NumNodes|Requeue|OverSubscribe|ArrayJobId|ArrayTaskId)=[^ ]*' <<< "$kv" | tr -d '\n')"
  [ "$n" = 1 ] || stop "job $1 has $n records, not one"
  [[ $sj == "JobId=$1 "* ]] || stop "job $1's record does not begin JobId=$1"
  [[ $kv == *" TimeLimit=$TL "* ]] || stop "job $1's time limit is not $TL"
  [[ $kv == *" QOS=gpu_debug "* ]] || stop "job $1's QOS is not gpu_debug"   # exact: -C gpu -q debug reads back gpu_debug
  [[ $kv == *" JobName=$J "* && $kv == *" Account=m3246_g "* ]] || stop "job $1 is not $J on m3246_g"
  [[ $kv =~ \ NumNodes=1(-1)?\  ]] || stop "job $1 does not ask for exactly one node"
  # exact: -C gpu reads back Features=gpu&a100 on Perlmutter (power-predicate's T0 smoke, receipt 3a52e673
  # smoke-20261217T133037Z/s.out.txt:17); plain gpu is the -C value itself; any other value STOPs
  [[ $kv == *" Features=gpu "* || $kv == *" Features=gpu&a100 "* ]] || stop "job $1's Features is not gpu or gpu&a100"
  [[ $kv == *" TresPerNode=gres/gpu:4 "* ]] || stop "job $1 does not hold four GPUs (TresPerNode)"
  [[ $kv =~ \ Requeue=([^ ]*)\  ]] && echo "$1 Requeue=[${BASH_REMATCH[1]}] (want 0; recorded; the job refuses a restart)"
  [[ $kv =~ \ OverSubscribe=([^ ]*)\  ]] && echo "$1 OverSubscribe=[${BASH_REMATCH[1]}] (want NO; recorded)"
  [[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop "job $1 is an array"
}
RS=$W/$PKG/readset-potread.tsv
fc=$(cd "$PW" && "$PYL" -I -B "$W/$A0N/job_fence_check.py" --repo "$W" --readset "$RS"); frc=$?
echo "job_fence_check rc=$frc: $fc"
"$PYL" -I -B -c 'import json, sys
def nodup(p):
    k = [a for a, _ in p]
    assert len(k) == len(set(k)), ("duplicate keys", k)
    return dict(p)
d = json.loads(sys.argv[1], object_pairs_hook=nodup)
assert all(type(d[k]) is int for k in ("hits", "rows", "protected_paths")) and type(d["read_mode_mismatch"]) is list, d
assert d["hits"] == 0 and d["rows"] == 1818 and d["read_mode_mismatch"] == [] and d["protected_paths"] == 36, d
assert "refused" not in d and d["atime_hits_remaining"] == [], d' "$fc" && [ "$frc" = 0 ] \
  || stop "job_fence_check did not pass on the bound readset (rc $frc)"
fence "before sbatch"
NAMES+=("$J")
c=$(sbatch "${ARGV[@]}") || stop "sbatch"
[[ $c =~ ^[0-9]+$ ]] || stop "sbatch printed [$c], not a bare job id"
JOBS+=("$c"); echo "$c" > "$PW/job.jobid" || stop "job.jobid"
jobcheck "$c"
sqs=$(squeue -j "$c" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
scontrol show job "$c" | grep -oE "(JobId|JobName|JobState|Reason|TimeLimit|Partition|QOS|NumNodes|Account|Features|TresPerNode|SubmitLine)=[^ ]*" | tr '\n' ' '; echo
echo "end=$(date -u +%FT%TZ)"
publish "SUBMITTED job=$c PW=$PW"
finish
