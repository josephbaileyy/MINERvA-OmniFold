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
# from a committed f0-step4-params/1 file (PARAMS) made from the smoke's measured receipts at a post-smoke M.
# Built from arrays-a's login_arrays_a.sh: its cancel, trap, read-back and publish logic are carried unchanged; what
# differs: the modes, the job names (eav139_f0s_cpu / eav139_f0s_gpu, fixed by f0_gates.py smoke at #2160), the PW
# names, the bound list, the census, both balances (m3246 AND m3246_g), and the producer binding below.
# PRODUCER BINDING (the HISTS= fix, director 2026-12-14): the table's producer_commit is per class. A class's members
# run ONLY in the worktree made for that class's own commit, read once from the table at M; a null commit for a class
# this mode needs is a STOP, never a fallback to another class's commit (no merge of pins across classes, which is
# what eavail139's HISTS= did: a later config's hist_pins overwrote an earlier one's in one dict). The worktree's
# directory is named by the commit, so one directory cannot hold two classes' different commits.
# In order, each refusing with STOP, and every command whose output a gate reads must itself succeed:
#   1. the arguments; ENS_DRY_RUN and the Slurm input variables are not in this shell's environment;
#   2. every mode but postfetch: the submit lock P/eav139-f0-submit.lock, taken by an exclusive mkdir (one smoke at a time; removed
#      on every exit this script reaches; a stale one is a STOP: check the queue, then remove it by hand);
#      no eav139_f0 job is queued (squeue); but postfetch: no job of ours at all is pending or running unless EXEMPT
#      names it (by id and exact name; squeue prints the name last, then an end mark '|', so a name with spaces or
#      a trailing space is never cut, and a row without the mark is a STOP); no cov2d job
#      is unended (sacct); the SQUEUE_/SACCT_/SCANCEL_/SCONTROL_ variables, which could filter what those print, are
#      not in this shell's environment;
#   3. the PW, new, named by the UTC second: eav139-f0-<mode>-<UTC> under /pscratch, reserved by an exclusive mkdir;
#   4. the deploy: a fresh clone at M, clean, the bound blobs (BOUND block);
#   5. postfetch: f0_gates.py postfetch (the receipt is the clone's committed delete receipt, pinned in f0_gates.py);
#      its JSON lines are the OUT; rc 0 only if it PASSes. Nothing is submitted.
#   6. smoke | packsmoke | submit: the mode's lines from f0_gates.py (smoke: one pool's leg; packsmoke: one packed
#      debug node; submit: production for the committed PARAMS, checked by f0_gates.py against their sha256), one
#      record per job in PW/job/jobs.tsv; the producer worktree for EACH class a line names, at the table's commit for
#      that class, clean at it (the producer binding above); f0_gates.py preflight (the census, written to
#      PW/census.json, its sha256 to PW/census.sha256); iris: the mode's node-h ceiling (jobs x time limit) is at most
#      half the pool's balance; lfs quota: headroom holds the mode's need (SMOKE_NEED_KIB, or PARAMS' need_kib); both
#      job script copies checked against their bound digests; each line filled ({PW} {M} {PRODUCER_COMMIT} = its
#      class's commit), checked by f0_gates.py sbatch, its -J this mode's name; the fence of step 2 again, just before
#      the first sbatch; then each sbatch in order, then each job read back (ONE record: name, account, QOS, TimeLimit,
#      one node, not an array, the constraint recorded), then SUBMITTED.
# CANCEL (login_arrays_a.sh's): from the first sbatch on, ANY way out but the final exit 0 cancels this run's jobs, by
# id AND by name (each checked to be this package's; a name joins the cancel list only just before its own sbatch,
# under the submit lock), then reads the queue back into PW/logs/cancel.txt.
# Writes only under PW, and the submit lock. Not under set -u.
M=$1; MODE=$2; BANKV=${3:-}; EXEMPT=${4:-}; ARG5=${5:-}
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/launch
GATES=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates
STAGE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/stage
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
J=eav139_f0
SMOKE_TL=00:15:00; SMOKE_NODE_H=0.25        # f0_gates.SMOKE_TL / SMOKE_GPU_NODE_H: one node x 0:15, each pool
SMOKE_NEED_KIB=20971520                     # 20 GiB: the deploy, the census and two members' products
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=; LOCKD=
NAME_RE='^eav139_f0(s_(cpu|gpu)|k_(cpu|gpu)|p_(cpu|gpu)_[0-9]{3})$'   # this package's job names (f0_gates smoke,
                                            # packsmoke, production), and only those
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
    || stop "the submit lock $P/eav139-f0-submit.lock exists (another smoke, or a stale lock: check the queue, then rmdir it)"
  LOCKD=$P/eav139-f0-submit.lock
fi
fence() {   # fence <when>: no eav139_f0 job queued; smoke: every live job of ours, less the cov2d ack's pairs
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
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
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
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE pid=$$"
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
# --- BOUND (written by fill_f0_launch_pins.py from the files at this commit; its --check fails on any drift)
cat > "$PW/bound.sha256" <<'SUMS'
dd31f82b9cf6c858dfec7cfebc6fec91c40fd6ad48bb655cab8174a95f480719  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/f0_gates.py
20b0a84ef92ee78af4b5b84c389a0da04a55eeaa9b521856d7414b52f85048cb  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/sbatch_f0_member.sh
c6090c37e80f8acbb5643bbdf0cccb93aa4508f57669ea1b499cf3674bd30ea6  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/sbatch_f0_pack.sh
2338d9454a3e00adbec31d306f94f4e9d25e818c26add34819feee5ab6142f39  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/tables/SHA256SUMS
6cffc197a7e784d1a7e44f33fd14fcb4b5e149141e3eef694532e0b9e81ebf53  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/tables/delete-receipt-1123db85.tsv
cc7cfd8ea8bb5e26457ed4d6b41bc0995cd24d7bc9eb5407db5f2defb93da54d  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/tables/f0-members.json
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
d = json.loads(sys.argv[1])
assert sorted(d) == ["failed", "n", "postfetch"] and d["postfetch"] == "PASS" and d["failed"] == 0, d
assert type(d["n"]) is int and d["n"] >= 1, d' "$last" && [ "$prc" = 0 ] \
    || stop "postfetch did not PASS (rc $prc, last line [$last])"
  echo "end=$(date -u +%FT%TZ)"
  publish "POSTFETCH PASS PW=$PW"
  finish
fi
# ---- smoke | packsmoke | submit: one submit loop over the lines f0_gates.py prints for the mode
# smoke <POOL>: ONE leg of the smoke pair (the director, 2026-12-15: the GPU leg first; the CPU leg only if it fails);
# packsmoke <POOL>: one debug node running a full pack (sbatch_f0_pack.sh); submit <PARAMS>: step 4, every line of
# f0_gates.py production for the committed params (pool, pack, time limit, need_kib), all 222 members.
case "$MODE" in
  smoke)     lj=$("$PYL" -I -B "$W/$GATES/f0_gates.py" smoke --table "$T" --expect-table-sha256 "$TH") || stop "f0_gates.py smoke"
             POOL=$ARG5; TLW=$SMOKE_TL; QW=debug; NEED_KIB=$SMOKE_NEED_KIB ;;
  packsmoke) lj=$("$PYL" -I -B "$W/$GATES/f0_gates.py" packsmoke --table "$T" --expect-table-sha256 "$TH" --pool "$ARG5") \
               || stop "f0_gates.py packsmoke"
             POOL=$ARG5; TLW=$SMOKE_TL; QW=debug; NEED_KIB=$SMOKE_NEED_KIB ;;
  submit)    PF=${ARG5%%:*}; PFH=${ARG5##*:}
             [ -f "$W/$PF" ] && [ ! -L "$W/$PF" ] || stop "the params $PF are not a committed regular file at M"
             pfr=$(realpath -e -- "$W/$PF") && wr=$(realpath -e -- "$W") && [ "$pfr" = "$wr/$PF" ] \
               || stop "the params $PF are not at their own path in the clone"
             lj=$("$PYL" -I -B "$W/$GATES/f0_gates.py" production --table "$T" --expect-table-sha256 "$TH" \
                  --params "$W/$PF" --expect-params-sha256 "$PFH") || stop "f0_gates.py production: $lj"
             QW=regular ;;
esac
# normalise to one record per job: name, class, node-h, argv (NUL-joined in a file per job); production carries
# its own pool, time limit and need_kib (from the params f0_gates.py checked)
norm=$("$PYL" -I -B -c 'import json, re, sys
mode, pw, lj = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
if mode == "smoke":
    pool = sys.argv[4]
    jobs = [{"name": "eav139_f0s_" + pool, "class": "f0r4", "argv": lj["lines"][pool]}]
    meta = {"pool": pool, "tl": "00:15:00", "node_h": 0.25}
elif mode == "packsmoke":
    pool = lj["pool"]
    assert pool == sys.argv[4], (pool, sys.argv[4])
    jobs = [{"name": lj["name"], "class": "f0r4", "argv": lj["line"]}]
    meta = {"pool": pool, "tl": "00:15:00", "node_h": lj["node_h_max"]}
else:
    pool = lj["pool"]
    jobs = [{"name": x["name"], "class": x["class"], "argv": x["argv"]} for x in lj["lines"]]
    meta = {"pool": pool, "tl": lj["time_limit"], "node_h": lj["node_h_max"], "need_kib": lj["need_kib"]}
assert pool in ("cpu", "gpu") and jobs and len({j["name"] for j in jobs}) == len(jobs), (pool, len(jobs))
with open(pw + "/job/jobs.tsv", "x") as fh:
    for k, j in enumerate(jobs):
        assert j["argv"][0] == "sbatch" and j["class"] in ("f0r1", "f0r2", "f0r3", "f0r4"), j
        assert re.fullmatch(r"[A-Za-z0-9_]+", j["name"]), j["name"]
        with open(f"{pw}/job/{k:03d}.argv.json", "x") as a:
            json.dump(j["argv"], a)
        name, cls = j["name"], j["class"]
        fh.write(f"{k:03d}\t{name}\t{cls}\n")
print(meta["pool"], meta["tl"], meta["node_h"], meta.get("need_kib", 0), len(jobs))' \
  "$MODE" "$PW" "$lj" "${POOL:-}") || stop "normalise the $MODE lines: $norm"
read -r POOL TLR NODE_H PKIB NJOBS <<< "$norm"
[ "$MODE" = submit ] && { TLW=$TLR; NEED_KIB=$PKIB; }
[[ $POOL =~ ^(cpu|gpu)$ && $TLR == "$TLW" && $NJOBS =~ ^[0-9]+$ && $NEED_KIB =~ ^[0-9]+$ ]] \
  || stop "the $MODE lines' pool, time limit or count [$norm] is not what this mode expects"
case $POOL in cpu) ACCT=m3246 ;; gpu) ACCT=m3246_g ;; esac
echo "$MODE: pool=$POOL jobs=$NJOBS time_limit=$TLW node_h_max=$NODE_H need_kib=$NEED_KIB"
# the producer binding: one commit per class, read once from the table; each class a line names must be resolved,
# and it runs ONLY in the worktree named by its own commit (the HISTS= fix)
pmap=$("$PYL" -I -B -c 'import json, re, sys
d = json.load(open(sys.argv[1]))
pc = d["producer_commit"]
assert isinstance(pc, dict) and sorted(pc) == ["f0r1", "f0r2", "f0r3", "f0r4"], pc
for c, v in pc.items():
    assert v is None or (isinstance(v, str) and re.fullmatch(r"[0-9a-f]{40}", v)), (c, v)
need = sorted({l.split("\t")[2].strip() for l in open(sys.argv[2])})
for c in need:
    assert pc[c] is not None, f"class {c} has no producer commit (run postfetch + resolve_producers.py first, new M)"
    print(c, pc[c])' "$T" "$PW/job/jobs.tsv") || stop "the producer binding: $pmap"
declare -A PCOF=()
while read -r cls pc; do
  [[ $cls =~ ^f0r[1-4]$ && $pc =~ ^[0-9a-f]{40}$ ]] || stop "the producer binding row [$cls $pc]"
  PCOF[$cls]=$pc
  PROD=$DD/producer-$pc
  if [ ! -e "$PROD" ]; then git -C "$W" worktree add --quiet --detach "$PROD" "$pc" || stop "worktree $pc"; fi
  st=$(git -C "$PROD" status --porcelain) || stop "git status $pc"; h=$(git -C "$PROD" rev-parse HEAD) || stop "git rev-parse $pc"
  echo "producer $cls $pc porcelain=[$st] head=$h"
  [ -z "$st" ] && [ "$h" = "$pc" ] || stop "producer $pc is not clean at its commit"
done <<< "$pmap"
BV=${BANKV%%:*}; BVH=${BANKV##*:}
[ -f "$W/$BV" ] && [ ! -L "$W/$BV" ] || stop "the bank verdict $BV is not a committed regular file at M"
bvr=$(realpath -e -- "$W/$BV") && wr=$(realpath -e -- "$W") && [ "$bvr" = "$wr/$BV" ] \
  || stop "the bank verdict $BV is not at its own path in the clone (a link or a ./ component on the way)"
RS=$W/$STAGE/tables/f0-read-set.tsv
RSH=$(awk -v f="$STAGE/tables/f0-read-set.tsv" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $RSH =~ ^[0-9a-f]{64}$ ]] || stop "the read set is not in the BOUND block"
pf=$(cd "$PW" && "$PYL" -I -B "$W/$GATES/f0_gates.py" preflight --table "$T" --expect-table-sha256 "$TH" \
     --read-set "$RS" --expect-read-set-sha256 "$RSH" --bank-verdict "$W/$BV" --expect-bank-verdict-sha256 "$BVH" \
     --out "$PW/census.json") || { echo "$pf"; stop "the preflight (census)"; }
echo "$pf"
CH=$(sha256sum < "$PW/census.json") || stop "hash the census"
CH=${CH%% *}; [[ $CH =~ ^[0-9a-f]{64}$ ]] || stop "hash the census"
"$PYL" -I -B -c 'import json, sys
d = json.loads(sys.argv[1])
assert d.get("preflight") == "OK" and d.get("census_sha256") == sys.argv[2], d' "$pf" "$CH" \
  || stop "the preflight's census digest is not the written census"
echo "$CH" > "$PW/census.sha256" && chmod 0444 "$PW/census.json" "$PW/census.sha256" || stop "census.sha256"
ir=$(iris 2>&1) || stop "iris failed"
row=$(awk -v a="$ACCT" '$1 == a {print; exit}' <<< "$ir") || stop "could not read iris's rows"; echo "== iris $row"
bal=$("$PYL" -I -B -c 'import re, sys
from fractions import Fraction
rows = [l.split() for l in sys.stdin.read().splitlines() if l.split()[:1] == [sys.argv[2]]]
dec = re.compile(r"\d+(\.\d+)?")
assert len(rows) == 1 and len(rows[0]) >= 5 and dec.fullmatch(rows[0][3]) and dec.fullmatch(rows[0][4]), rows
assert dec.fullmatch(sys.argv[1]), sys.argv[1]
b = Fraction(rows[0][4]) - Fraction(rows[0][3])
print(f"{rows[0][4]} - {rows[0][3]}")
sys.exit(0 if Fraction(sys.argv[1]) <= b / 2 else 3)' "$NODE_H" "$ACCT" <<< "$ir"); brc=$?
echo "$ACCT balance_node_h=$bal this=$NODE_H rc=$brc"
[ "$brc" = 0 ] || stop "iris: this $MODE's $NODE_H node-h is above half the $ACCT balance [$bal], or iris is unreadable (rc $brc)"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
echo "== lfs quota"; echo "$q"
head=$(awk 'NR==1 && NF>=4 {u=$2; gsub(/\*/,"",u); if ($3 > 0 && u ~ /^[0-9]+$/) print $3-u}' <<< "$q") \
  || stop "could not read the pscratch quota"
[[ $head =~ ^-?[0-9]+$ ]] || stop "could not read the pscratch quota"
[ "$head" -ge "$NEED_KIB" ] || stop "pscratch headroom $head KiB is under $NEED_KIB"
for js in sbatch_f0_member.sh sbatch_f0_pack.sh; do
  cp "$W/$GATES/$js" "$PW/job/$js" && chmod 0500 "$PW/job/$js" || stop "copy the job script $js"
  want=$(awk -v f="$GATES/$js" '$2 == f {print $1}' "$PW/bound.sha256")
  jh=$(sha256sum < "$PW/job/$js") || stop "hash the job script copy $js"
  [[ $want =~ ^[0-9a-f]{64}$ ]] && [ "${jh%% *}" = "$want" ] || stop "the job script copy $js is not the bound one"
done
# fill {PW} {M} {PRODUCER_COMMIT} per job (its class's commit); each argv checked by f0_gates.py sbatch
fill() {   # fill <k> <producer commit>: prints the filled argv, NUL-separated
  "$PYL" -I -B -c 'import json, sys
a = json.load(open(sys.argv[1]))
assert a[0] == "sbatch", a
sub = {"{PW}": sys.argv[2], "{M}": sys.argv[3], "{PRODUCER_COMMIT}": sys.argv[4]}
out = []
for w in a[1:]:
    for k, v in sub.items():
        w = w.replace(k, v)
    assert "{" not in w and "}" not in w, w
    out.append(w)
sys.stdout.write("\0".join(out))' "$PW/job/$1.argv.json" "$PW" "$M" "$2"
}
KS=(); JN=()
while IFS=$'\t' read -r k name cls; do
  [[ $k =~ ^[0-9]{3}$ && $name =~ $NAME_RE && $cls =~ ^f0r[1-4]$ ]] || stop "jobs.tsv row [$k $name $cls]"
  case "$MODE" in
    smoke) [ "$name" = "${J}s_$POOL" ] ;; packsmoke) [ "$name" = "${J}k_$POOL" ] ;; submit) [[ $name == "${J}p_${POOL}_"* ]] ;;
  esac || stop "job $k's name [$name] is not this mode's"
  fill "$k" "${PCOF[$cls]}" > "$PW/job/$k.argv" || stop "fill line $k"
  mapfile -d '' -t ARGV < "$PW/job/$k.argv" || stop "read line $k"
  [ "${#ARGV[@]}" -gt 10 ] || stop "line $k is too short"
  "$PYL" -I -B "$W/$GATES/f0_gates.py" sbatch -- sbatch "${ARGV[@]}" > /dev/null || stop "line $k fails f0_gates.py sbatch"
  n=; for ((i = 0; i < ${#ARGV[@]}; i++)); do [ "${ARGV[$i]}" = -J ] && n=${ARGV[$((i + 1))]}; done
  [ "$n" = "$name" ] || stop "line $k's -J [$n] is not its name [$name]"
  if [ "$MODE" = submit ]; then
    for ((i = 0; i < ${#ARGV[@]}; i++)); do [[ ${ARGV[$i]} == */job/sbatch_f0_* ]] && break; done
    [ "${ARGV[$((i + 3))]}" = "${PCOF[$cls]}" ] || stop "line $k's producer commit is not class $cls's"
  fi
  printf '%s\n' "${ARGV[*]}" >> "$PW/logs/sbatch-lines.txt" || stop "sbatch-lines.txt"
  KS+=("$k"); JN+=("$name")
done < "$PW/job/jobs.tsv"
[ "${#KS[@]}" = "$NJOBS" ] || stop "read ${#KS[@]} lines, not $NJOBS"
jobcheck() {   # jobcheck <job id> <job name> <account> <feature>: read back, ONE record
  local sj n kv
  sj=$(scontrol show job "$1") || stop "scontrol show $1"
  n=$(awk '/^JobId=/ {n++} END {print n + 0}' <<< "$sj") || stop "could not count job $1's records"
  kv=" $(tr '\n' ' ' <<< "$sj") "
  echo "$1 records=$n$(grep -oE ' (JobName|Account|QOS|TimeLimit|Features|NumNodes|ArrayJobId|ArrayTaskId)=[^ ]*' <<< "$kv" | tr -d '\n')"
  [ "$n" = 1 ] || stop "job $1 has $n records, not one"
  [[ $kv == *" TimeLimit=$TLW "* ]] || stop "job $1's time limit is not $TLW"
  [[ $kv == *" QOS=$QW "* || $kv == *" QOS=gpu_$QW "* ]] || stop "job $1's QOS is not $QW"
  [[ $kv == *" JobName=$2 "* && $kv == *" Account=$3 "* ]] || stop "job $1 is not $2 on $3"
  [[ $kv =~ \ NumNodes=1(-1)?\  ]] || stop "job $1 does not ask for exactly one node"
  # Features is recorded, not gated: no committed receipt shows its form (sbatch_f0_member.sh; verify-arrays README
  # 207-209). The pool is bound by the account read back here and by f0_gates.py sbatch on the submit line.
  [[ $kv =~ \ Features=([^ ]*)\  ]] && echo "$1 Features=[${BASH_REMATCH[1]}] (want $4; recorded)"
  [[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop "job $1 is an array"
}
fence "before sbatch"
IDS=()
for ((x = 0; x < ${#KS[@]}; x++)); do
  k=${KS[$x]}; name=${JN[$x]}
  mapfile -d '' -t ARGV < "$PW/job/$k.argv" || stop "read line $k again"
  NAMES+=("$name")
  c=$(sbatch "${ARGV[@]}") || stop "sbatch $name"
  c=${c%%;*}; [[ $c =~ ^[0-9]+$ ]] || stop "sbatch $name printed [$c]"
  JOBS+=("$c"); IDS+=("$c"); echo "$c $name" >> "$PW/jobids.txt" || stop "jobids.txt"
done
for ((x = 0; x < ${#IDS[@]}; x++)); do jobcheck "${IDS[$x]}" "${JN[$x]}" "$ACCT" "$POOL"; done
sqs=$(squeue -j "$(IFS=,; echo "${IDS[*]}")" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
echo "end=$(date -u +%FT%TZ)"
publish "SUBMITTED mode=$MODE pool=$POOL jobs=${#IDS[@]} first=${IDS[0]} last=${IDS[$((${#IDS[@]} - 1))]} PW=$PW census=$CH"
finish
