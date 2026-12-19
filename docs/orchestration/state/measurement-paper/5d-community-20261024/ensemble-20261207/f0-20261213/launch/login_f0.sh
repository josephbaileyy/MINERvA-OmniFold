#!/bin/bash
# F0 rows 1-4 launch driver, login step (saul), sent on stdin by connect_f0.sh as one of
#   bash -s <M> postfetch                             step 2: f0_gates.py postfetch on the staged f0b references
#   bash -s <M> smoke <bank verdict REPOPATH:SHA> <EXEMPT> <cpu|gpu>       step 3: the census + ONE smoke leg
#   bash -s <M> packsmoke <bank verdict REPOPATH:SHA> <EXEMPT> <cpu|gpu>   step 3b: the census + one packed debug node
#   bash -s <M> submit <bank verdict REPOPATH:SHA> <EXEMPT> <PARAMS REPOPATH:SHA>   step 4: the census + all 222
# EXEMPT is '-' or the cov2d ack's EAV139_EXEMPT_JOBS with commas for spaces: id:name pairs of OTHER lanes' live jobs
# the smoke's fence may ignore (connect_f0.sh passes it; the memory rule: every eav139 window lists it). No eav139_ job
# is ever exempt. An entry 'id:name' also covers that array's tasks (squeue prints a pending array as id_[0-4%5]);
# an entry 'id_N:name' covers that task only.
# M is the commit that merges this package's revision (named in the director's GO). The director, 2026-12-15: the
# smoke runs its GPU leg first and the CPU leg only if the GPU leg fails; step 4 is packed (f0_gates.py production:
# K members of one class per node, K <= 4 cpu, <= 2 gpu, sbatch_f0_pack.sh; K = 1 is the smoke's own job script,
# the fallback), after a packed smoke on one debug node. The pool, pack, time limit and pscratch need of step 4 come
# from a committed f0-step4-params/2 file (PARAMS) at a post-smoke M; its wall bound comes from the committed packed-smoke
# verdict it pins by sha256 (f0-packsmoke-verdict/1, checked by f0_gates.py production; read 3 finding 1).
# Built from arrays-a's login_arrays_a.sh: its cancel, trap, read-back and publish logic are carried unchanged; what
# differs: the modes, the job names (eav139_f0s_cpu / eav139_f0s_gpu, fixed by f0_gates.py smoke at #2160), the PW
# names, the bound list, the census, the m3246_g balance (every leg on a GPU node: DIR-RULING-F0-CPU-LEG-POOL-1217;
# no F0 line charges m3246 CPU), and the producer binding below.
# PRODUCER BINDING (the HISTS= fix, director 2026-12-14): the table's producer_commit is per producer group (each
# member's pkey: its class, or <class>-<n> where resolve_producers.py splits a class; f0r4-1 and f0r4-2 by
# DIR-RULING-F0R4-TWO-PRODUCERS-1217). A group's members run ONLY in the worktree made for that group's own commit,
# read once from the table at M; every job's members are one class and one group (checked against the table); a null
# commit for a group this mode needs is a STOP, never a fallback to another group's commit (no merge of pins across
# groups, which is what eavail139's HISTS= did: a later config's hist_pins overwrote an earlier one's in one dict).
# The worktree's directory is named by the commit, so one directory cannot hold two groups' different commits.
# In order, each refusing with STOP, and every command whose output a gate reads must itself succeed:
#   1. the arguments; ENS_DRY_RUN and the Slurm input variables are not in this shell's environment;
#   2. every mode but postfetch: the submit lock P/eav139-f0-submit.lock, taken by an exclusive mkdir (one smoke at a time; removed
#      on every exit this script reaches; a stale one is a STOP: check the queue, then remove it by hand);
#      no eav139_f0 job is queued (squeue); but postfetch: no job of ours at all is pending or running unless EXEMPT
#      names it (by id and exact name; squeue prints the name last, then an end mark '|', so a name with spaces or
#      a trailing space is never cut, and a row without the mark is a STOP); no cov2d job
#      is unended (sacct); the SQUEUE_/SACCT_/SCANCEL_/SCONTROL_ variables, which could filter what those print, are
#      not in this shell's environment;
#   3. the PW, new, named by the UTC second: eav139-f0-<mode>-<UTC> under /pscratch, reserved by an exclusive mkdir,
#      owner-private (umask 077); submit: no earlier eav139-f0-submit-<UTC> PW exists and sacct shows no eav139_f0p_ job
#      in 14 days (a second step 4 would rerun finished members; an earlier run is reconciled under a director ruling);
#   4. the deploy: a fresh clone at M, clean, the bound blobs (BOUND block);
#   5. postfetch: f0_gates.py postfetch (the receipt is the clone's committed delete receipt, pinned in f0_gates.py);
#      its JSON lines are the OUT; rc 0 only if it PASSes. Nothing is submitted.
#   6. smoke | packsmoke | submit: the mode's lines from f0_gates.py (smoke: one pool's leg; packsmoke: one packed
#      debug node; submit: production for the committed PARAMS, checked by f0_gates.py against their sha256), one
#      record per job in PW/job/jobs.tsv; the producer worktree for EACH group a line names, at the table's commit for
#      that group, clean at it (the producer binding above); f0_gates.py preflight (the census, written to
#      PW/census.json, its sha256 to PW/census.sha256); iris: the mode's node-h ceiling (jobs x time limit) is at most
#      half the pool's balance, compared exactly (integer job-seconds / 3600); lfs quota: exactly one /pscratch row with
#      numeric fields, its headroom holds the mode's need (smoke: SMOKE_UNIT_KIB x (1 + the line's members); PARAMS'
#      need_kib); PARAMS, its smoke verdict and the bank verdict are read as blobs of M (git ls-tree: a regular file in
#      M's tree), never as files the checkout left; submit: the verdict's packed-smoke fetch <commit>:<path> read as a
#      blob of that commit (an ancestor of M) and given to f0_gates.py production, which re-derives the walls from it
#      (read 4 finding 1); both job script copies checked against their bound digests; the mode's plan (f0_gates.py's
#      output) written once to PW/job/plan.json, its sha256 held in memory, and every later read of it checked against
#      that sha256; each plan line a held sbatch (`sbatch --parsable --hold`), its script and the script's arguments at
#      their exact positions, its members the plan's (submit: every table member exactly once; read 4 finding 2); each
#      line filled from the plan ({PW} {M} {PRODUCER_COMMIT} = its group's commit), checked by f0_gates.py sbatch, its
#      its name this mode's; the fence of step 2 again, just before the first sbatch; then each sbatch HELD (the argv
#      checked above, kept in memory), in order; then each job read back (ONE record, its JobId exactly the id; each of
#      JobId JobName JobState Reason Account QOS TimeLimit NumNodes exactly once: PENDING and held, name, account, the
#      pool's QOS, TimeLimit, one node, not an array, the constraint recorded); then ONE scontrol release; then SUBMITTED.
# DEADLINES: every Slurm, iris and lfs call runs under `timeout -k TO_K`: TERM at its deadline, KILL TO_K s later.
# CANCEL: from the first sbatch on, ANY way out but the final exit 0 cancels this run's jobs: ONE squeue of this run's
# names (each checked to be this package's; a name joins the list only just before its own sbatch, under the submit
# lock, so a job whose sbatch reply was lost is found by name), ONE scancel of ONLY the ids that squeue shows under
# this run's names (a recorded id it does not show is never cancelled; a failed lookup cancels nothing: read 4
# finding 3), ONE squeue read-back into PW/logs/cancel.txt: three calls of at most TO_Q + TO_K = 25 s, inside
# connect_f0.sh's 150 s. UNRESOLVED (read 4 finding 4): a failed or timed-out sbatch or release, a failed lookup or
# scancel, a recorded id not shown, or a job still queued writes the submit lock's UNRESOLVED file, so the lock (outside
# the PW) stays and every later smoke, packsmoke or submit STOPs on it until the director rules on the queue.
# Until the release every job is held, so none of them can have started.
# Writes only under PW, and the submit lock. Not under set -u.
M=$1; MODE=$2; BANKV=${3:-}; EXEMPT=${4:-}; ARG5=${5:-}
umask 077                                   # the PW and everything the login writes: owner-only (read 3 finding 5)
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/launch
GATES=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates
STAGE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/stage
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
J=eav139_f0
SMOKE_TL=00:15:00                           # f0_gates.SMOKE_TL: one node x 0:15 = 900/3600 node-h, each pool
SMOKE_UNIT_KIB=10485760                     # 10 GiB: the deploy and census, plus 10 GiB per member the smoke line runs
                                            # (the smoke 1: 20 GiB, as before; CPU packsmoke 4: 50 GiB; read 3 finding 12)
TO_K=5; TO_Q=20; TO_SB=60                   # per-call deadlines (s): queries TO_Q, sbatch, release, sacct, iris and lfs
                                            # TO_SB; each KILLed TO_K s after its TERM (read 4 finding 4)
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=; LOCKD=; AMBIG=
NAME_RE='^eav139_f0(s_(cpu|gpu)|k_(cpu|gpu)|p_(cpu|gpu)_[0-9]{3})$'   # this package's job names (f0_gates smoke,
                                            # packsmoke, production), and only those
inlist() { local x=$1 y; shift; for y; do [ "$x" = "$y" ] && return 0; done; return 1; }
unresolved() {   # unresolved <why>: a marker INSIDE the submit lock, so the EXIT trap's rmdir fails and the lock stays
  [ -n "$LOCKD" ] || return 0
  echo "$(date -u +%FT%TZ) $*" >> "$LOCKD/UNRESOLVED" || echo "WARNING could not write $LOCKD/UNRESOLVED"
  echo "UNRESOLVED: the submit lock $LOCKD stays until the director rules on the queue"
}
cancel_all() {   # idempotent and bounded (see CANCEL); never stops on its own output (PIPE ignored); nothing once DONE
  [ -n "$CANCELLED" ] || [ -n "$DONE" ] && return 0
  CANCELLED=1
  trap '' PIPE TERM INT HUP
  [ "${#JOBS[@]}" -gt 0 ] || [ "${#NAMES[@]}" -gt 0 ] || return 0
  local rc=0 n left= msg q= row id rest nm safe=() all=() x
  local -A seen=()
  for n in "${NAMES[@]}"; do
    if [[ $n =~ $NAME_RE ]]; then safe+=("$n"); else rc=1; fi   # never a name that could reach another lane's job
  done
  if [ "${#safe[@]}" -gt 0 ]; then
    if q=$(timeout -k "$TO_K" "$TO_Q" squeue -u josephrb -h -o '%i|%j|%T|' -n "$(IFS=,; echo "${safe[*]}")"); then
      while IFS= read -r row; do                   # a queued job of one of this run's names: recorded or not (a lost reply)
        [ -n "$row" ] || continue
        id=${row%%|*}; rest=${row#*|}; nm=${rest%%|*}
        if [[ $id =~ ^[0-9]+$ ]] && inlist "$nm" "${safe[@]}"; then
          [ -n "${seen[$id]}" ] || { seen[$id]=1; all+=("$id"); inlist "$id" "${JOBS[@]}" || echo "EAV139-LOG $id ${TLS:-0} $nm"; }
        else rc=1; fi
      done <<< "$q"
      for x in "${JOBS[@]}"; do
        [ -n "${seen[$x]}" ] || { rc=1; echo "recorded id $x is not queued under this run's names: never cancelled"; }
      done
    else rc=1; q="(squeue failed or timed out: nothing cancelled)"; fi
  fi
  if [ "${#all[@]}" -gt 0 ]; then timeout -k "$TO_K" "$TO_Q" scancel "${all[@]}" || rc=1; fi
  if [ "${#safe[@]}" -gt 0 ]; then
    q=$(timeout -k "$TO_K" "$TO_Q" squeue -u josephrb -h -o '%i|%j|%T|' -n "$(IFS=,; echo "${safe[*]}")") \
      || { rc=1; q="(squeue failed)"; }
    left=$(awk -F'|' '$3 != "CANCELLED" && $3 != "COMPLETING" && NF' <<< "$q") || { rc=1; left="(awk failed)"; }
    [ -z "$left" ] || rc=1
  fi
  [ -z "$AMBIG" ] || rc=1                          # a failed or timed-out sbatch or release: its effect is unknown
  q=${q//$'\n'/;}; left=${left//$'\n'/;}
  if [ "$rc" -eq 0 ]; then msg="cancelled ids=[${all[*]}] names=[${NAMES[*]}] queue after=[$q]"
  else msg="CANCEL FAILED ids=[${all[*]}] names=[${NAMES[*]}] still queued=[$left] ambiguous=[${AMBIG:-no}] queue after=[$q]"; fi
  [ -n "$CLOG" ] && echo "$(date -u +%FT%TZ) $msg" >> "$CLOG"
  echo "$msg"
  [ "$rc" -eq 0 ] || unresolved "$msg"
}
stop() {   # after SUBMITTED (DONE) the submit is complete: the jobs stay queued, and the STOP says so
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
  postfetch) [ "$#" -eq 2 ] || { echo "STOP usage: <M> postfetch"; exit 2; } ;;
  smoke|packsmoke|submit)
             [ "$#" -eq 5 ] || { echo "STOP usage: <M> $MODE <bank verdict REPOPATH:SHA> <EXEMPT> <POOL | PARAMS REPOPATH:SHA>"; exit 2; }
             if [ "$MODE" = submit ]; then
               [[ $ARG5 =~ ^docs/orchestration/state/[A-Za-z0-9_./+-]+:[0-9a-f]{64}$ ]] && [[ $ARG5 != *..* ]] \
                 || { echo "STOP the params are not <a committed docs/orchestration/state path>:<sha256>"; exit 2; }
             else
               case "$ARG5" in cpu|gpu) ;; *) echo "STOP the $MODE pool must be cpu or gpu"; exit 2 ;; esac
             fi
             [[ $BANKV =~ ^docs/orchestration/state/[A-Za-z0-9_./+-]+:[0-9a-f]{64}$ ]] && [[ $BANKV != *..* ]] \
               || { echo "STOP the bank verdict is not <a committed docs/orchestration/state path>:<sha256>"; exit 2; }
             XS=()
             if [ "$EXEMPT" != - ]; then
               XRE='^[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+(,[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+)*$'
               [[ $EXEMPT =~ $XRE ]] || { echo "STOP EXEMPT is not '-' or comma-separated id:name pairs"; exit 2; }
               IFS=, read -r -a XS <<< "$EXEMPT"
               for x in "${XS[@]}"; do
                 [[ ${x#*:} != eav139_* ]] || { echo "STOP EXEMPT may not exempt our own job $x"; exit 2; }
               done
             fi ;;
  *) echo "STOP mode must be postfetch, smoke, packsmoke or submit"; exit 2 ;;
esac
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login environment (sbatch would export it)"; exit 2; }
bad=; for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_JOB_ID|SLURM_JOBID) bad="$bad $v" ;; esac; done
[ -z "$bad" ] || { echo "STOP Slurm input variables in the login environment:$bad"; exit 2; }
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "login env: $v=[${!v}] (the job unsets it before its setup)"; done
TS=$(date -u +%Y%m%dT%H%M%SZ) && [[ $TS =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP date gave [$TS]"; exit 2; }
PW=$P/eav139-f0-$MODE-$TS
DD=$PW/deploy; W=$DD/wrapper
[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE PW=$PW"
if [ "$MODE" != postfetch ]; then
  mkdir -- "$P/eav139-f0-submit.lock" \
    || stop "the submit lock $P/eav139-f0-submit.lock exists (another run; or a stale lock; if it holds UNRESOLVED, an earlier run's submit or cancel was ambiguous: the director rules on the queue and sacct before it is removed)"
  LOCKD=$P/eav139-f0-submit.lock
fi
fence() {   # fence <when>: no eav139_f0 job queued; smoke: every live job of ours, less the cov2d ack's pairs
  # squeue prints '<id>|<state>|<name>|': the id and the state end at the first two '|', the name is everything between
  # them and the end mark, leading and trailing spaces kept (read 3 finding 9); the id is a job id, an array task id_N
  # or a pending array id_[...], the state capitals, or the row is a STOP
  local sq nq row rest id st name ok x xi xn i left= ids=() names=()
  sq=$(timeout -k "$TO_K" "$TO_Q" squeue --me -h -o '%i|%T|%j|') || stop "squeue failed or timed out ($1)"
  echo "squeue ($1): [${sq//$'\n'/;}]"
  while IFS= read -r row; do
    [ -n "$row" ] || continue
    [[ $row == *"|" ]] || stop "squeue printed a row without its end mark ($1): ${row%%|*}"
    id=${row%%|*}; rest=${row#*|}; st=${rest%%|*}; name=${rest#*|}; name=${name%|}
    [[ $id =~ ^[0-9]+(_[0-9]+|_\[[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*(%[0-9]+)?\])?$ && $st =~ ^[A-Z_]+$ && $rest == *"|"*"|" ]] \
      || stop "squeue printed a row that is not <id>|<state>|<name>| ($1): [$row]"
    ids+=("$id"); names+=("$name")
  done <<< "$sq"
  nq=0
  for name in "${names[@]}"; do [[ $name == "$J"* ]] && nq=$((nq + 1)); done
  [ "$nq" = 0 ] || stop "an $J job is queued or running ($1)"
  [ "$MODE" != postfetch ] || return 0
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
}
fence start
sa=$(timeout -k "$TO_K" "$TO_SB" sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
if [ "$MODE" = submit ]; then                   # read 3 finding 4: never a second step 4 beside an unreconciled one
  prev=$(find "$P" -maxdepth 1 -regextype posix-extended -regex "$P/eav139-f0-submit-[0-9]{8}T[0-9]{6}Z" -printf '%f ') \
    || stop "could not list earlier submit PWs"
  [ -z "$prev" ] || stop "an earlier step-4 PW exists: $prev(reconcile it under a director ruling first)"
  pj=$(awk -F'|' '$2 ~ /^eav139_f0p_/' <<< "$sa") || stop "could not read sacct's rows"
  [ -z "$pj" ] || stop "sacct shows an eav139_f0p_ job in 14 days: ${pj//$'\n'/;}"
fi
mkdir "$PW" || stop "could not reserve $PW (exists?)"
mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"
CLOG=$PW/logs/cancel.txt
exec 3>&1                                       # the connection itself, for publish() below
exec > >(tee -a "$PW/logs/login.log"; echo "$?" > "$PW/logs/tee.rc") 2>&1
TRC=
publish() {   # login_arrays_a.sh's publish, unchanged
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
  if [ "$MODE" != postfetch ]; then echo "AFTER SUBMITTED: the jobs stay queued; the login.log tee ended [${TRC:-none}], so login.log may be short"
  else echo "AFTER POSTFETCH PASS: the login.log tee ended [${TRC:-none}], so login.log may be short (nothing was submitted)"; fi
  exit 4
}
blob_at() {   # blob_at <commit> <repo path> <out>: the bytes of a regular file in that commit's tree (git ls-tree names
              # it once, mode 100644 or 100755; no link on the way), from git, never a file the checkout left
  local t re=$'^100(644|755) blob [0-9a-f]{40}\t(.*)$'
  t=$(git -C "$W" ls-tree "$1" -- "$2") || return 1
  [[ $t =~ $re ]] && [ "${BASH_REMATCH[2]}" = "$2" ] || return 1
  git -C "$W" cat-file blob "$1:$2" > "$3"
}
blob() { blob_at "$M" "$1" "$2"; }   # blob <repo path> <out>: a regular file in M's own tree (read 3 finding 13)
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE pid=$$"
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
# --- BOUND (written by fill_f0_launch_pins.py from the files at this commit; its --check fails on any drift)
cat > "$PW/bound.sha256" <<'SUMS'
7add0745871d9f7c226a346aabf618675f0ad8cd5ac8503068bebc8886aa595e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/f0_gates.py
20b0a84ef92ee78af4b5b84c389a0da04a55eeaa9b521856d7414b52f85048cb  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/sbatch_f0_member.sh
1319333fda64a6fca64ae966f6454d7b627532ea893da0aaa11c9394285524cc  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/sbatch_f0_pack.sh
25f4de3ac2fbbe3eb27374485925da2067ec693625cf9103e1ebef04592475e1  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/tables/SHA256SUMS
6cffc197a7e784d1a7e44f33fd14fcb4b5e149141e3eef694532e0b9e81ebf53  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/tables/delete-receipt-1123db85.tsv
75d86a1a25afb16b9bbae748ae874fb9f0d0eacc968d5f2d06ea9eb350da1c29  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/tables/f0-members.json
f5200a8468c3507cbbe74838ba2d623737a34506ef1541be1b79379568cc146f  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/tables/f0-reads.tsv
dbb40aec9db4428645f8bdb682d6e86038010d97318aab6f63197a84047e4ff4  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/stage/tables/f0-read-set.tsv
9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847  docs/orchestration/state/pscratch-listing-20261212/package/prot.txt
5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f  nd-unfolding/ensemble/ens_capture.py
5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f  nd-unfolding/ensemble/ens_ll5d_b.py
a9b41ee6d98fccc962c0f0c52a885046fa9a18c2556ea80af87ab0463217eb60  nd-unfolding/ensemble/ens_ll5d_lat.py
4acaf5d7b410a4df1271b1e63ac6b11e212bd2a76f64d9da65b0e727d296ff0b  nd-unfolding/ensemble/ens_pvl_unfold.py
313e8dcdfc43cbfc8f0cd8a3f7ffec37fd4620319d4f73ade4856cb4e392d255  nd-unfolding/ensemble/ens_s5n_pseudo.py
c18af2dea0e80d89bc0d597fa7c3038f6584364f5231b83652374fd96ebac2ee  nd-unfolding/ensemble/ens_s5p_nullexp.py
6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70  nd-unfolding/ensemble/ensemble_common.py
cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6  nd-unfolding/ensemble/ensemble_data.py
5152658a3a9e478affc64e751b37935f9bd4a2dd0b631794ebb110bcc0c3a22c  nd-unfolding/ensemble/overlay_check.py
ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48  setup_salloc_env.sh
SUMS
# --- end BOUND
[ -s "$PW/bound.sha256" ] || stop "the BOUND block is empty (fill_f0_launch_pins.py was not run)"
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
T=$W/$GATES/tables/f0-members.json
SUMSF=$W/$GATES/tables/SHA256SUMS
TH=$(awk '$2 == "f0-members.json" {print $1}' "$SUMSF")
# one gate for "exactly once": no line leaves TH empty, two lines join with a newline; [[ =~ ]] anchors ^ $ at the
# string's ends only, so both fail this match
[[ $TH =~ ^[0-9a-f]{64}$ ]] || stop "tables/SHA256SUMS does not name f0-members.json exactly once with a 64-hex sha"
th=$(sha256sum < "$T") || stop "hash the table"
[ "${th%% *}" = "$TH" ] || stop "the table is not tables/SHA256SUMS' line"
echo "table $T:$TH"
if [ "$MODE" = postfetch ]; then
  R=$W/$GATES/tables/delete-receipt-1123db85.tsv
  out=$(cd "$PW" && "$PYL" -I -B "$W/$GATES/f0_gates.py" postfetch --table "$T" --expect-table-sha256 "$TH" --receipt "$R"); prc=$?
  echo "$out"
  echo "postfetch rc=$prc"
  last=$(printf '%s\n' "$out" | tail -n 1)
  "$PYL" -I -B -c 'import json, sys
if not __debug__:
    sys.exit("STOP python is running with assertions disabled")
d = json.loads(sys.argv[1])
assert sorted(d) == ["failed", "n", "postfetch"] and d["postfetch"] == "PASS" and d["failed"] == 0, d
assert type(d["n"]) is int and d["n"] == 222, d' "$last" && [ "$prc" = 0 ] \
    || stop "postfetch did not PASS (rc $prc, last line [$last])"
  echo "end=$(date -u +%FT%TZ)"
  publish "POSTFETCH PASS PW=$PW"
  finish
fi
# ---- smoke | packsmoke | submit: one submit loop over the lines f0_gates.py prints for the mode
# smoke <POOL>: ONE leg of the smoke pair (the director, 2026-12-15: the GPU leg first; the CPU leg only if it fails);
# packsmoke <POOL>: one debug node running a full pack (sbatch_f0_pack.sh); submit <PARAMS>: step 4, every line of
# f0_gates.py production for the committed params (pool, pack, time limit, need_kib), all 222 members.
PLAN=$PW/job/plan.json
case "$MODE" in
  smoke)     "$PYL" -I -B "$W/$GATES/f0_gates.py" smoke --table "$T" --expect-table-sha256 "$TH" > "$PLAN" || stop "f0_gates.py smoke"
             POOL=$ARG5; TLW=$SMOKE_TL; QW=debug ;;
  packsmoke) "$PYL" -I -B "$W/$GATES/f0_gates.py" packsmoke --table "$T" --expect-table-sha256 "$TH" --pool "$ARG5" > "$PLAN" \
               || stop "f0_gates.py packsmoke"
             POOL=$ARG5; TLW=$SMOKE_TL; QW=debug ;;
  submit)    PF=${ARG5%%:*}; PFH=${ARG5##*:}
             blob "$PF" "$PW/job/params.json" || stop "the params $PF are not a regular file committed at M"
             sv=$("$PYL" -I -B -c 'import hashlib, json, re, sys
b = open(sys.argv[1], "rb").read()
assert hashlib.sha256(b).hexdigest() == sys.argv[2], "the params are not their sha256"
v = json.loads(b)["smoke_verdict"]
assert isinstance(v, str) and re.fullmatch(r"docs/orchestration/state/[A-Za-z0-9_./+-]+", v) and ".." not in v, v
print(v)' "$PW/job/params.json" "$PFH") || stop "the params' smoke verdict path: $sv"
             blob "$sv" "$PW/job/smoke-verdict.json" || stop "the smoke verdict $sv is not a regular file committed at M"
             # the packed smoke's fetch, named by the verdict (f0_gates.py checks the verdict's pin and re-derives its
             # walls from these bytes): a regular file in its own commit's tree, that commit an ancestor of M
             fr=$("$PYL" -I -B -c 'import json, re, sys
f = json.load(open(sys.argv[1])).get("fetch")
assert isinstance(f, str) and re.fullmatch(r"[0-9a-f]{40}:docs/orchestration/state/[A-Za-z0-9_./+-]+", f) and ".." not in f, f
print(f)' "$PW/job/smoke-verdict.json") || stop "the smoke verdict's fetch is not <commit>:<docs/orchestration/state path>"
             FC=${fr%%:*}; FP=${fr#*:}
             git -C "$W" merge-base --is-ancestor "$FC" "$M" || stop "the smoke verdict's fetch commit $FC is not an ancestor of M"
             blob_at "$FC" "$FP" "$PW/job/smoke-fetch.out" || stop "the smoke verdict's fetch $FP is not a regular file committed at $FC"
             "$PYL" -I -B "$W/$GATES/f0_gates.py" production --table "$T" --expect-table-sha256 "$TH" \
               --params "$PW/job/params.json" --expect-params-sha256 "$PFH" \
               --smoke-verdict "$PW/job/smoke-verdict.json" --smoke-fetch "$PW/job/smoke-fetch.out" > "$PLAN" \
               || stop "f0_gates.py production (its REFUSED line is above)"
             QW=regular ;;
esac
PLANH=$(sha256sum < "$PLAN") && PLANH=${PLANH%% *} && [[ $PLANH =~ ^[0-9a-f]{64}$ ]] && chmod 0444 "$PLAN" \
  || stop "hash the $MODE plan"
echo "plan $PLAN sha256=$PLANH"
# PLANPY: the plan's jobs, read from PW/job/plan.json only after its bytes match PLANH (held here, in memory). Each
# line is a held sbatch (`sbatch --parsable --hold`), its job script the one word under {PW}/job/, right after
# `-J <its name> -o {PW}/logs/%x_%j.out`, the script's arguments exactly the plan's: {PW} {M} <producer> then the
# pack's pool and members, or the member and its pool; submit: every table member exactly once (read 4 finding 2)
PLANPY='import hashlib, json, re, sys
if not __debug__:   # the checks below are asserts: refuse to run with them stripped (-O; read 1 of 7aef9bc9)
    sys.exit("STOP python is running with assertions disabled")
def plan(mode, f, h, pool, table):
    b = open(f, "rb").read()
    assert hashlib.sha256(b).hexdigest() == h, "the plan is not the bytes f0_gates.py printed (its sha256 is held in memory)"
    lj = json.loads(b)
    tm = {}
    for m in json.load(open(table))["members"]:
        assert m["name"] not in tm, ("the table names a member twice", m["name"])
        tm[m["name"]] = m
    if mode == "smoke":
        jobs = [{"name": "eav139_f0s_" + pool, "class": "f0r4", "pkey": lj["pkey"], "argv": lj["lines"][pool],
                 "members": [lj["member"]]}]
        meta = {"tl": "00:15:00"}
    elif mode == "packsmoke":
        jobs = [{"name": lj["name"], "class": "f0r4", "pkey": lj["pkey"], "argv": lj["line"], "members": lj["members"]}]
        meta = {"tl": "00:15:00"}
    else:
        assert mode == "submit", mode
        jobs = [{"name": x["name"], "class": x["class"], "pkey": x["pkey"], "argv": x["argv"], "members": x["members"]}
                for x in lj["lines"]]
        meta = {"tl": lj["time_limit"], "need_kib": lj["need_kib"], "node_h_exact": lj["node_h_exact"]}
        assert sorted(m for j in jobs for m in j["members"]) == sorted(tm), "the plan does not run every table member exactly once"
    p = lj.get("pool", pool)
    assert p in ("cpu", "gpu") and pool in ("", p), ("pool", p, pool)
    assert jobs and len({j["name"] for j in jobs}) == len(jobs), "the plan names a job twice"
    for j in jobs:
        a, ms, n = j["argv"], j["members"], j["name"]
        assert re.fullmatch(r"[A-Za-z0-9_]+", n) and j["class"] in ("f0r1", "f0r2", "f0r3", "f0r4"), ("job", n, j["class"])
        pk = re.fullmatch(r"(f0r[1-4])(-[1-9])?", j["pkey"]) if isinstance(j["pkey"], str) else None
        assert pk and pk.group(1) == j["class"], ("job", n, "producer group", j["pkey"])
        assert isinstance(a, list) and all(isinstance(w, str) for w in a), (n, "argv")
        assert isinstance(ms, list) and ms and all(isinstance(m, str) for m in ms), (n, "members")
        assert all(m in tm and tm[m]["class"] == j["class"] and tm[m]["pkey"] == j["pkey"] for m in ms), \
            (n, "its members are not all of the table class and producer group", j["class"], j["pkey"])
        assert a[:3] == ["sbatch", "--parsable", "--hold"], f"{n}: not a held sbatch: {a[:3]}"
        s = [i for i, w in enumerate(a) if w.startswith("{PW}/job/")]
        assert len(s) == 1 and s[0] >= 4, f"{n}: not one job script"
        i = s[0]
        assert a[i - 4:i] == ["-J", n, "-o", "{PW}/logs/%x_%j.out"], f"{n}: the job script is not right after -J and -o"
        t = a[i + 1:]
        assert len(t) >= 4 and t[:2] == ["{PW}", "{M}"] and (t[2] == "{PRODUCER_COMMIT}") == (mode != "submit"), \
            f"{n}: the job script arguments {t[:3]}"
        if a[i] == "{PW}/job/sbatch_f0_pack.sh":
            assert t[3:] == [p] + ms, f"{n}: the pack arguments are not the plan pool and members"
        else:
            assert a[i] == "{PW}/job/sbatch_f0_member.sh" and len(ms) == 1 and t[3:] == ms + [p], f"{n}: the member arguments"
    return p, jobs, meta
cmd = sys.argv[1]
if cmd == "norm":
    mode, pw, f, h, pool, unit, table = sys.argv[2:9]
    p, jobs, meta = plan(mode, f, h, pool, table)
    need = int(unit) * (1 + len(jobs[0]["members"])) if mode != "submit" else meta["need_kib"]
    m = re.fullmatch(r"([0-9]{2}):([0-5][0-9]):00", meta["tl"])
    assert m, ("not whole minutes", meta["tl"])
    secs = len(jobs) * (int(m.group(1)) * 3600 + int(m.group(2)) * 60)
    assert secs > 0
    if mode == "submit":
        assert meta["node_h_exact"] == f"{secs}/3600", (meta["node_h_exact"], secs)
    with open(pw + "/job/jobs.tsv", "x") as fh:
        for k, j in enumerate(jobs):
            fh.write("%03d\t%s\t%s\t%s\n" % (k, j["name"], j["class"], j["pkey"]))
    print(p, meta["tl"], f"{secs}/3600", need, len(jobs))
else:
    assert cmd == "fill", cmd
    mode, f, h, pool, table, k, name, cls, pk, pw, mm, pc = sys.argv[2:14]
    p, jobs, meta = plan(mode, f, h, pool, table)
    assert re.fullmatch(r"[0-9]{3}", k) and int(k) < len(jobs), ("line", k)
    j = jobs[int(k)]
    assert j["name"] == name and j["class"] == cls and j["pkey"] == pk, f"line {k} [{name} {cls} {pk}] is not the plan job {k}"
    sub = {"{PW}": pw, "{M}": mm, "{PRODUCER_COMMIT}": pc}
    out = []
    for w in j["argv"][1:]:
        for x, v in sub.items():
            w = w.replace(x, v)
        assert "{" not in w and "}" not in w, w
        out.append(w)
    sys.stdout.write("\0".join(out))'
# normalise to one record per job (name, class: PW/job/jobs.tsv; the argv stays in the plan); the node-h ceiling
# exactly, as integer job-seconds/3600 (read 3 finding 3); the smoke modes' pscratch need from the members their line
# runs; production carries its own pool, time limit and need_kib (from the params f0_gates.py checked)
norm=$("$PYL" -I -B -c "$PLANPY" norm "$MODE" "$PW" "$PLAN" "$PLANH" "${POOL:-}" "$SMOKE_UNIT_KIB" "$T") \
  || stop "normalise the $MODE lines (the plan's assertion is above): $norm"
read -r POOL TLR NODE_H NEED_KIB NJOBS <<< "$norm"
[ "$MODE" = submit ] && TLW=$TLR
[[ $POOL =~ ^(cpu|gpu)$ && $TLR == "$TLW" && $NJOBS =~ ^[0-9]+$ && $NEED_KIB =~ ^[1-9][0-9]*$ && $NODE_H =~ ^[1-9][0-9]*/3600$ ]] \
  || stop "the $MODE lines' pool, time limit or count [$norm] is not what this mode expects"
# the pool's QOS forms read back: CPU regular is regular_1 (lateral-redump run-20261210T033045Z s.out:37), CPU debug
# is debug (fix-study submit-62941560 connect log:51), GPU is gpu_<qos>
# both legs run on a GPU node under m3246_g (DIR-RULING-F0-CPU-LEG-POOL-1217): the cpu leg is the CPU-code leg,
# not a CPU node; packsmoke and submit are gpu only (f0_gates.py refuses a cpu pack or PARAMS). The read-back forms
# (read 1 of 7aef9bc9, finding 8): QOS gpu_<qos> (gpu_debug: ll5d-launch-run-20261213 debug-20261213T092550Z s.out;
# gpu_regular: refree-leg-20261210 receipts/submit-20261211T133825Z s.out), Features gpu&a100 for -C gpu
# (fs4-t0-fleet-20261214 receipts/smoke-20261217T133037Z/s.out.txt; STEP-A-REPIN-20261217-A2.txt) or gpu
case $POOL in cpu|gpu) ACCT=m3246_g; QRE="^gpu_$QW\$"; FRE='^gpu(&a100)?$' ;; esac
echo "$MODE: pool=$POOL jobs=$NJOBS time_limit=$TLW node_h_max=$NODE_H need_kib=$NEED_KIB"
# the producer binding: one commit per producer group, read once from the table (its keys exactly the members'
# groups); each group a line names must be resolved, and it runs ONLY in the worktree named by its own commit (the
# HISTS= fix)
pmap=$("$PYL" -I -B -c 'import json, re, sys
if not __debug__:
    sys.exit("STOP python is running with assertions disabled")
d = json.load(open(sys.argv[1]))
pc = d["producer_commit"]
assert isinstance(pc, dict) and sorted(pc) == sorted({m["pkey"] for m in d["members"]}), pc
for c, v in pc.items():
    g = re.fullmatch(r"(f0r[1-4])(-[1-9])?", c)
    assert g and (v is None or (isinstance(v, str) and re.fullmatch(r"[0-9a-f]{40}", v))), (c, v)
assert sorted({re.fullmatch(r"(f0r[1-4])(-[1-9])?", c).group(1) for c in pc}) == ["f0r1", "f0r2", "f0r3", "f0r4"], pc
need = sorted({l.rstrip("\n").split("\t")[3] for l in open(sys.argv[2])})
for c in need:
    assert pc[c] is not None, f"group {c} has no producer commit (run postfetch + resolve_producers.py first, new M)"
    print(c, pc[c])' "$T" "$PW/job/jobs.tsv") || stop "the producer binding: $pmap"
declare -A PCOF=()
while read -r pk pc; do
  [[ $pk =~ ^f0r[1-4](-[1-9])?$ && $pc =~ ^[0-9a-f]{40}$ ]] || stop "the producer binding row [$pk $pc]"
  PCOF[$pk]=$pc
  PROD=$DD/producer-$pc
  if [ ! -e "$PROD" ]; then git -C "$W" worktree add --quiet --detach "$PROD" "$pc" || stop "worktree $pc"; fi
  st=$(git -C "$PROD" status --porcelain) || stop "git status $pc"; h=$(git -C "$PROD" rev-parse HEAD) || stop "git rev-parse $pc"
  echo "producer $pk $pc porcelain=[$st] head=$h"
  [ -z "$st" ] && [ "$h" = "$pc" ] || stop "producer $pc is not clean at its commit"
done <<< "$pmap"
BV=${BANKV%%:*}; BVH=${BANKV##*:}
blob "$BV" "$PW/job/bank-verdict.txt" || stop "the bank verdict $BV is not a regular file committed at M"
RS=$W/$STAGE/tables/f0-read-set.tsv
RSH=$(awk -v f="$STAGE/tables/f0-read-set.tsv" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $RSH =~ ^[0-9a-f]{64}$ ]] || stop "the read set is not in the BOUND block"
pf=$(cd "$PW" && "$PYL" -I -B "$W/$GATES/f0_gates.py" preflight --table "$T" --expect-table-sha256 "$TH" \
     --read-set "$RS" --expect-read-set-sha256 "$RSH" --bank-verdict "$PW/job/bank-verdict.txt" --expect-bank-verdict-sha256 "$BVH" \
     --out "$PW/census.json") || { echo "$pf"; stop "the preflight (census)"; }
echo "$pf"
CH=$(sha256sum < "$PW/census.json") || stop "hash the census"
CH=${CH%% *}; [[ $CH =~ ^[0-9a-f]{64}$ ]] || stop "hash the census"
"$PYL" -I -B -c 'import json, sys
d = json.loads(sys.argv[1])
assert d.get("preflight") == "OK" and d.get("census_sha256") == sys.argv[2], d' "$pf" "$CH" \
  || stop "the preflight's census digest is not the written census"
echo "$CH" > "$PW/census.sha256" && chmod 0444 "$PW/census.json" "$PW/census.sha256" || stop "census.sha256"
ir=$(timeout -k "$TO_K" "$TO_SB" iris 2>&1) || stop "iris failed or timed out"
row=$(awk -v a="$ACCT" '$1 == a {print; exit}' <<< "$ir") || stop "could not read iris's rows"; echo "== iris $row"
bal=$("$PYL" -I -B -c 'import re, sys
from fractions import Fraction
rows = [l.split() for l in sys.stdin.read().splitlines() if l.split()[:1] == [sys.argv[2]]]
dec = re.compile(r"\d+(\.\d+)?")
assert len(rows) == 1 and len(rows[0]) >= 5 and dec.fullmatch(rows[0][3]) and dec.fullmatch(rows[0][4]), rows
assert re.fullmatch(r"[1-9][0-9]*/3600", sys.argv[1]), sys.argv[1]
b = Fraction(rows[0][4]) - Fraction(rows[0][3])
print(f"{rows[0][4]} - {rows[0][3]}")
sys.exit(0 if Fraction(sys.argv[1]) <= b / 2 else 3)' "$NODE_H" "$ACCT" <<< "$ir"); brc=$?
echo "$ACCT balance_node_h=$bal this=$NODE_H rc=$brc"
[ "$brc" = 0 ] || stop "iris: this $MODE's $NODE_H node-h is above half the $ACCT balance [$bal], or iris is unreadable (rc $brc)"
q=$(timeout -k "$TO_K" "$TO_SB" lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed or timed out"
echo "== lfs quota"; echo "$q"
# exactly one /pscratch row of nine fields (read 4 finding 10): used and files plain integers with a '*' when over,
# the quotas and hard limits plain integers, each hard limit at least its quota, the block quota above 0, the two
# grace fields '-' or a duration; the headroom in shell integer arithmetic
qv=$(awk '$1 == "/pscratch" {n++; u = $2; sub(/\*$/, "", u); f = $6; sub(/\*$/, "", f)
            if (NF == 9 && $5 ~ /^(-|[0-9A-Za-z]+)$/ && $9 ~ /^(-|[0-9A-Za-z]+)$/) r = u " " $3 " " $4 " " f " " $7 " " $8
            else bad = 1}
          END {if (n == 1 && !bad) print r}' <<< "$q") || stop "could not read the pscratch quota"
read -r QU QQ QL QF QFQ QFL <<< "$qv"
[[ $QU =~ ^[0-9]{1,15}$ && $QQ =~ ^[1-9][0-9]{0,14}$ && $QL =~ ^[0-9]{1,15}$ ]] || stop "could not read the pscratch quota (its block fields)"
[[ $QF =~ ^[0-9]{1,15}$ && $QFQ =~ ^[0-9]{1,15}$ && $QFL =~ ^[0-9]{1,15}$ ]] || stop "could not read the pscratch quota (its file fields)"
[ "$QL" -ge "$QQ" ] && [ "$QFL" -ge "$QFQ" ] || stop "the pscratch quota row's hard limits [$QL $QFL] are under its quotas [$QQ $QFQ]"
head=$((QQ - QU))
[ "$head" -ge "$NEED_KIB" ] || stop "pscratch headroom $head KiB is under $NEED_KIB"
for js in sbatch_f0_member.sh sbatch_f0_pack.sh; do
  cp "$W/$GATES/$js" "$PW/job/$js" && chmod 0500 "$PW/job/$js" || stop "copy the job script $js"
  want=$(awk -v f="$GATES/$js" '$2 == f {print $1}' "$PW/bound.sha256")
  jh=$(sha256sum < "$PW/job/$js") || stop "hash the job script copy $js"
  [[ $want =~ ^[0-9a-f]{64}$ ]] && [ "${jh%% *}" = "$want" ] || stop "the job script copy $js is not the bound one"
done
# fill {PW} {M} {PRODUCER_COMMIT} per job (its group's commit) from the plan (its sha256 checked again, every line);
# each argv checked by f0_gates.py sbatch
fill() {   # fill <k> <name> <class> <group> <producer commit>: prints the filled argv, NUL-separated
  "$PYL" -I -B -c "$PLANPY" fill "$MODE" "$PLAN" "$PLANH" "$POOL" "$T" "$1" "$2" "$3" "$4" "$PW" "$M" "$5"
}
KS=(); JN=(); LINES=()
while IFS=$'\t' read -r k name cls pk; do
  [[ $k =~ ^[0-9]{3}$ && $name =~ $NAME_RE && $cls =~ ^f0r[1-4]$ && $pk =~ ^f0r[1-4](-[1-9])?$ && ${pk%%-*} == "$cls" ]] \
    || stop "jobs.tsv row [$k $name $cls $pk]"
  [ "$k" = "$(printf '%03d' "${#KS[@]}")" ] || stop "jobs.tsv row $k is not row ${#KS[@]} (a repeated or skipped row)"
  case "$MODE" in
    smoke) [ "$name" = "${J}s_$POOL" ] ;; packsmoke) [ "$name" = "${J}k_$POOL" ] ;; submit) [[ $name == "${J}p_${POOL}_"* ]] ;;
  esac || stop "job $k's name [$name] is not this mode's"
  [ -n "${PCOF[$pk]:-}" ] || stop "line $k's group $pk has no bound producer"
  fill "$k" "$name" "$cls" "$pk" "${PCOF[$pk]}" > "$PW/job/$k.argv" || stop "fill line $k (the plan's assertion is above)"
  mapfile -d '' -t ARGV < "$PW/job/$k.argv" || stop "read line $k"
  [ "${#ARGV[@]}" -gt 10 ] || stop "line $k is too short"
  "$PYL" -I -B "$W/$GATES/f0_gates.py" sbatch -- sbatch "${ARGV[@]}" > /dev/null || stop "line $k fails f0_gates.py sbatch"
  if [ "$MODE" = submit ]; then
    for ((i = 0; i < ${#ARGV[@]}; i++)); do [[ ${ARGV[$i]} == */job/sbatch_f0_* ]] && break; done
    [ "${ARGV[$((i + 3))]}" = "${PCOF[$pk]}" ] || stop "line $k's producer commit is not group $pk's"
  fi
  printf '%s\n' "${ARGV[*]}" >> "$PW/logs/sbatch-lines.txt" || stop "sbatch-lines.txt"
  KS+=("$k"); JN+=("$name"); LINES+=("$(printf '%q ' "${ARGV[@]}")")   # the argv checked here is the argv submitted
done < "$PW/job/jobs.tsv"
[ "${#KS[@]}" = "$NJOBS" ] || stop "read ${#KS[@]} lines, not $NJOBS"
jobcheck() {   # jobcheck <job id> <job name> <account> <feature>: read back, ONE record, each gated field exactly once
  local sj n kv f c
  local -A V=()
  sj=$(timeout -k "$TO_K" "$TO_Q" scontrol show job "$1") || stop "scontrol show $1 failed or timed out"
  n=$(awk '/^JobId=/ {n++} END {print n + 0}' <<< "$sj") || stop "could not count job $1's records"
  kv=" $(tr '\n' ' ' <<< "$sj") "
  echo "$1 records=$n$(grep -oE ' (JobId|JobName|JobState|Reason|Account|QOS|TimeLimit|Features|NumNodes|ArrayJobId|ArrayTaskId)=[^ ]*' <<< "$kv" | tr -d '\n')"
  [ "$n" = 1 ] || stop "job $1 has $n records, not one"
  for f in JobId JobName JobState Reason Account QOS TimeLimit NumNodes; do   # read 4 finding 5: one value per field
    c=$(awk -v k=" $f=" '{n = 0; s = $0; while ((i = index(s, k)) > 0) {n++; s = substr(s, i + 1)}; print n}' <<< "$kv") \
      || stop "could not count job $1's $f"
    [ "$c" = 1 ] || stop "job $1's record has $c $f= fields, not one"
    [[ $kv =~ \ $f=([^ ]*)\  ]] || stop "job $1's $f"
    V[$f]=${BASH_REMATCH[1]}
  done
  [[ $sj =~ ^JobId=([0-9]+)\  ]] && [ "${BASH_REMATCH[1]}" = "$1" ] && [ "${V[JobId]}" = "$1" ] || stop "job $1's record is not JobId=$1"
  [ "${V[JobState]}" = PENDING ] && [[ ${V[Reason]} =~ ^(JobHeldUser|JobHeld)$ ]] || stop "job $1 is not pending and held"
  [ "${V[TimeLimit]}" = "$TLW" ] || stop "job $1's time limit is not $TLW"
  [[ ${V[QOS]} =~ $QRE ]] || stop "job $1's QOS is not $QW for the $POOL pool"
  [ "${V[JobName]}" = "$2" ] && [ "${V[Account]}" = "$3" ] || stop "job $1 is not $2 on $3"
  [[ ${V[NumNodes]} =~ ^1(-1)?$ ]] || stop "job $1 does not ask for exactly one node"
  # Features is gated (read 1 of 7aef9bc9, finding 8): exactly one field, GPU nodes only, in a form a committed
  # receipt shows (FRE above)
  c=$(awk -v k=" Features=" '{n = 0; s = $0; while ((i = index(s, k)) > 0) {n++; s = substr(s, i + 1)}; print n}' <<< "$kv") \
    || stop "could not count job $1's Features"
  [ "$c" = 1 ] && [[ $kv =~ \ Features=([^ ]*)\  ]] && [[ ${BASH_REMATCH[1]} =~ $FRE ]] \
    || stop "job $1's Features is not one $4 node feature ($FRE)"
  [[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop "job $1 is an array"
}
# DIR-RULING-EAV139-LOG-POT-1218: every job this run submits reaches the eav139 submission log. The login prints one
# "EAV139-LOG <id> <time limit s> <name>" line per job the moment sbatch returns its id (and cancel_all one per job
# it finds under this run's names whose reply was lost); connect_f0.sh appends exactly those lines to EAV139_LOG.
[[ $TLW =~ ^([0-9]{2}):([0-5][0-9]):([0-5][0-9])$ ]] || stop "the time limit [$TLW] is not HH:MM:SS"
TLS=$(( 10#${BASH_REMATCH[1]} * 3600 + 10#${BASH_REMATCH[2]} * 60 + 10#${BASH_REMATCH[3]} ))
fence "before sbatch"
IDS=()
for ((x = 0; x < ${#KS[@]}; x++)); do
  name=${JN[$x]}
  eval "ARGV=(${LINES[$x]})" || stop "line ${KS[$x]} from memory"
  NAMES+=("$name")
  echo "$(date -u +%FT%TZ) intent $name" >> "$PW/logs/submit-journal.txt" || stop "submit-journal.txt"
  c=$(timeout -k "$TO_K" "$TO_SB" sbatch "${ARGV[@]}") || { AMBIG=1; stop "sbatch $name failed or timed out (its job may exist)"; }
  c=${c%%;*}; [[ $c =~ ^[0-9]+$ ]] || { AMBIG=1; stop "sbatch $name printed [$c]"; }
  echo "EAV139-LOG $c $TLS $name"
  JOBS+=("$c"); IDS+=("$c"); echo "$c $name" >> "$PW/jobids.txt" || stop "jobids.txt"
  echo "$(date -u +%FT%TZ) held $c $name" >> "$PW/logs/submit-journal.txt" || stop "submit-journal.txt"
done
for ((x = 0; x < ${#IDS[@]}; x++)); do jobcheck "${IDS[$x]}" "${JN[$x]}" "$ACCT" gpu; done   # every leg on a GPU node
timeout -k "$TO_K" "$TO_SB" scontrol release "$(IFS=,; echo "${IDS[*]}")" \
  || { AMBIG=1; stop "scontrol release of the ${#IDS[@]} held jobs failed or timed out"; }
echo "$(date -u +%FT%TZ) released ${#IDS[@]}" >> "$PW/logs/submit-journal.txt" || stop "submit-journal.txt"
echo "released ${#IDS[@]} jobs"
sqs=$(timeout -k "$TO_K" "$TO_Q" squeue -j "$(IFS=,; echo "${IDS[*]}")" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
echo "end=$(date -u +%FT%TZ)"
publish "SUBMITTED mode=$MODE pool=$POOL jobs=${#IDS[@]} first=${IDS[0]} last=${IDS[$((${#IDS[@]} - 1))]} PW=$PW census=$CH"
finish
