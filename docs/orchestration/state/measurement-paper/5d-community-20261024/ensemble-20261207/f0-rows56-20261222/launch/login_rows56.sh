#!/bin/bash
# F0 rows 5-6 launch driver, login step (saul), sent on stdin by connect_rows56.sh as one of
#   bash -s <M> postrefs                                                    after the stage: reads all 8,323 references, submits nothing
#   bash -s <M> packsmoke <bank verdict REPOPATH:SHA> <EXEMPT>              the census + one debug node, two waves of 4
#   bash -s <M> submit <bank verdict REPOPATH:SHA> <EXEMPT> <PARAMS REPOPATH:SHA>     the census + the one array job
# Built from rows 1-4's ../../f0-20261213/launch/login_f0.sh: its submit lock, queue fence, exemptions, blob reads, cancel rule,
# deadlines, log tee and read-back are kept (its header explains each). Every line that differs is in carryover-login.diff. What is new:
#   - ONE sbatch per run, an array for submit, so there is no list of jobs. The line comes from rows56_gates.py, whose plan is
#     hashed when it is made and checked again at each later read;
#   - the read-back requires the array's task list and throttle to be the plan's, or no array at all for packsmoke;
#   - submit: the earlier submit folders must be exactly those PARAMS names, and no task to be run may have a tar in one of them
#     (rows56_gates.py earlier); a first submit also requires that sacct shows no such job in 14 days;
#   - the free inodes as well as the free space must hold the plan's need;
#   - one producer worktree, at the plan's commit.
# EXEMPT is '-' or the cov2d ack's EAV139_EXEMPT_JOBS with commas for spaces: id:name pairs of OTHER lanes' live jobs.
# M is the commit named in the director's GO. Each refusal prints STOP and exits 2. From the sbatch on, any way out but the final
# exit 0 cancels this run's job, which is held until the last check has passed. Writes only under PW, and the submit lock.
# Not under set -u.
M=$1; MODE=$2; BANKV=${3:-}; EXEMPT=${4:-}; ARG5=${5:-}
umask 077                                   # the PW and everything the login writes: owner-only (read 3 finding 5)
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-rows56-20261222
OLD=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
J=eav139_f0
declare -A JN=([packsmoke]=eav139_f0k56 [submit]=eav139_f0p56)     # rows56_gates.NAME
TO_K=5; TO_Q=20; TO_SB=60                   # per-call deadlines (s): queries TO_Q, sbatch, release, sacct, iris and lfs
                                            # TO_SB; each KILLed TO_K s after its TERM (read 4 finding 4)
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=; LOCKD=; AMBIG=
NAME_RE='^eav139_f0(k|p)56$'                # this package's job names, and only those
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
        [[ $id =~ ^[0-9]+_(\[[0-9,%.-]+\]|[0-9]+)$ ]] && id=${id%%_*}          # an array: its job id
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
  postrefs)  [ "$#" -eq 2 ] || { echo "STOP usage: <M> postrefs"; exit 2; } ;;
  packsmoke|submit)
             if [ "$MODE" = submit ]; then
               [ "$#" -eq 5 ] && [[ $ARG5 =~ ^docs/orchestration/state/[A-Za-z0-9_./+-]+:[0-9a-f]{64}$ ]] && [[ $ARG5 != *..* ]] \
                 || { echo "STOP usage: <M> submit <bank verdict REPOPATH:SHA> <EXEMPT> <PARAMS REPOPATH:SHA>"; exit 2; }
             else
               [ "$#" -eq 4 ] || { echo "STOP usage: <M> packsmoke <bank verdict REPOPATH:SHA> <EXEMPT>"; exit 2; }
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
  *) echo "STOP mode must be postrefs, packsmoke or submit"; exit 2 ;;
esac
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login environment (sbatch would export it)"; exit 2; }
bad=; for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_JOB_ID|SLURM_JOBID) bad="$bad $v" ;; esac; done
[ -z "$bad" ] || { echo "STOP Slurm input variables in the login environment:$bad"; exit 2; }
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "login env: $v=[${!v}] (the job unsets it before its setup)"; done
TS=$(date -u +%Y%m%dT%H%M%SZ) && [[ $TS =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP date gave [$TS]"; exit 2; }
PW=$P/eav139-f0r56-$MODE-$TS
DD=$PW/deploy; W=$DD/wrapper
[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE PW=$PW"
if [ "$MODE" != postrefs ]; then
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
  [ "$MODE" != postrefs ] || return 0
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
  if [ "$MODE" != postrefs ]; then echo "AFTER SUBMITTED: the jobs stay queued; the login.log tee ended [${TRC:-none}], so login.log may be short"
  else echo "AFTER POSTREFS PASS: the login.log tee ended [${TRC:-none}], so login.log may be short (nothing was submitted)"; fi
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
# --- BOUND (written by fill_rows56_pins.py from the files at this commit; its --check fails on any drift)
cat > "$PW/bound.sha256" <<'SUMS'
7add0745871d9f7c226a346aabf618675f0ad8cd5ac8503068bebc8886aa595e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/f0_gates.py
562d859376e325f5f2472c26767ed61097f841551b10687fee9f5b41fedb6bb1  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/make_f0_tables.py
6cffc197a7e784d1a7e44f33fd14fcb4b5e149141e3eef694532e0b9e81ebf53  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates/tables/delete-receipt-1123db85.tsv
dbb40aec9db4428645f8bdb682d6e86038010d97318aab6f63197a84047e4ff4  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/stage/tables/f0-read-set.tsv
d240256eb1ad506b3a1924b27abf6a8fcf8b77f85b423b3056eb68fe06f127ce  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-rows56-20261222/gates/rows56_gates.py
c31ed4c1108ed5478f9dbf2bf946739877d0ffda055af85f79d9feb450451fcc  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-rows56-20261222/gates/sbatch_rows56.sh
0940e748738cb524a8e9a85c20cc3e06ed233840ad7eff7aad26a40cd0fdede2  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-rows56-20261222/make_rows56_tables.py
4b84b3ee8038be5851d98749ee78d9e8f11e3a818acb7bf8b474716aa135155a  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-rows56-20261222/tables/SHA256SUMS
29adeae8c25c67feab5cd757068b3694a8b716e0628e55e6fa6e60a017c2aaa8  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-rows56-20261222/tables/rows56-groups.json
45643287d385e206cf068041bd8151ee7f1c6f41b248253a411d327805c30376  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-rows56-20261222/tables/rows56-members.tsv
e55315b99fbb1d86a50876d99add1c4800e53ca11293e6c5ef86aa4dd39f1cae  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-rows56-20261222/task_tar.py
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
[ -s "$PW/bound.sha256" ] || stop "the BOUND block is empty (fill_rows56_pins.py was not run)"
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
G=$W/$PKG/gates/rows56_gates.py
TH=$(sha256sum < "$W/$PKG/tables/SHA256SUMS") || stop "hash the tables' SHA256SUMS"; TH=${TH%% *}
[[ $TH =~ ^[0-9a-f]{64}$ ]] || stop "hash the tables' SHA256SUMS"
TB=(--tables "$W/$PKG/tables" --expect-sums-sha256 "$TH")
echo "tables $TH"
if [ "$MODE" = postrefs ]; then
  echo "== postrefs"
  "$PYL" -I -B "$G" postrefs "${TB[@]}" --receipt "$W/$OLD/gates/tables/delete-receipt-1123db85.tsv" > "$PW/postrefs.txt"; prc=$?
  cat "$PW/postrefs.txt"
  echo "postrefs rc=$prc"
  last=$(tail -n 1 "$PW/postrefs.txt") || stop "read postrefs.txt"
  "$PYL" -I -B -c 'import json, sys
if not __debug__:
    sys.exit("STOP python is running with assertions disabled")
d = json.loads(sys.argv[1])
assert d["postrefs"] == "PASS" and d["failed"] == 0 and type(d["n"]) is int and d["n"] == 8323, d' "$last" && [ "$prc" = 0 ] \
    || stop "postrefs did not PASS (rc $prc)"
  echo "end=$(date -u +%FT%TZ)"
  publish "POSTREFS PASS PW=$PW"
  finish
fi
# ---- packsmoke | submit: one plan, one line
PLAN=$PW/job/plan.json
if [ "$MODE" = submit ]; then
  PF=${ARG5%%:*}; PFH=${ARG5##*:}
  blob "$PF" "$PW/job/params.json" || stop "the params $PF are not a regular file committed at M"
  PRM=(--params "$PW/job/params.json" --expect-params-sha256 "$PFH")
  "$PYL" -I -B "$G" earlier "${TB[@]}" "${PRM[@]}" --pscratch "$P" --this "${PW##*/}" || stop "the earlier runs (the REFUSED line is above)"
  fr=$("$PYL" -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["smoke_fetch"])' "$PW/job/params.json") || stop "the params' smoke_fetch"
  FC=${fr%%:*}; FP=${fr#*:}                       # its form was checked by the earlier step (load_params)
  git -C "$W" merge-base --is-ancestor "$FC" "$M" || stop "the smoke's fetch commit $FC is not an ancestor of M"
  blob_at "$FC" "$FP" "$PW/job/smoke-fetch.out" || stop "the smoke's fetch $FP is not a regular file committed at $FC"
  "$PYL" -I -B "$G" production "${TB[@]}" "${PRM[@]}" --smoke-fetch "$PW/job/smoke-fetch.out" > "$PLAN" || stop "production (the REFUSED line is above)"
  QW=regular
else
  "$PYL" -I -B "$G" packsmoke "${TB[@]}" > "$PLAN" || stop "packsmoke (the REFUSED line is above)"
  QW=debug
fi
PLANH=$(sha256sum < "$PLAN") && PLANH=${PLANH%% *} && [[ $PLANH =~ ^[0-9a-f]{64}$ ]] && chmod 0444 "$PLAN" || stop "hash the $MODE plan"
echo "plan $PLAN sha256=$PLANH"
# PLANPY reads the plan only if its bytes still match PLANH. `norm` prints its numbers; `fill` prints the sbatch arguments, NUL-separated,
# with {PW} {M} {PRODUCER_COMMIT} filled in.
PLANPY='import hashlib, json, re, sys
if not __debug__:
    sys.exit("STOP python is running with assertions disabled")
cmd, f, h, mode, name = sys.argv[1:6]
b = open(f, "rb").read()
assert hashlib.sha256(b).hexdigest() == h, "the plan is not the bytes rows56_gates.py printed"
p = json.loads(b)
assert p["schema"] == "f0-rows56-plan/1" and p["mode"] == mode and p["name"] == name, (p["mode"], p["name"])
a, arr = p["line"], None if p["tasks"] is None else "%s%%%d" % (p["tasks"], p["throttle"])
assert (arr is None) == (mode == "packsmoke"), arr
assert a[:3] == ["sbatch", "--parsable", "--hold"] and [w for w in a if w.startswith("--array")] == ([] if arr is None else ["--array=" + arr]), a
out = "{PW}/logs/%x_%j.out" if arr is None else "{PW}/logs/%x_%A_%a.out"
assert a[-9:] == ["-J", name, "-o", out, "{PW}/job/sbatch_rows56.sh", "{PW}", "{M}", "{PRODUCER_COMMIT}", "smoke" if arr is None else "array"], a
m = re.fullmatch(r"([0-9]{2}):([0-5][0-9]):00", p["time_limit"])
secs = p["n_tasks"] * (int(m[1]) * 3600 + int(m[2]) * 60)
assert secs > 0 and p["node_h_exact"] == f"{secs}/3600", p["node_h_exact"]
assert re.fullmatch(r"[0-9a-f]{40}", p["producer_commit"]), p["producer_commit"]
if cmd == "norm":
    print(p["time_limit"], p["node_h_exact"], p["need_kib"], p["need_inodes"], p["n_tasks"], p["producer_commit"], p["tasks"] or "-", p["throttle"] or "-", len(p["earlier"]))
else:
    assert cmd == "fill", cmd
    sub = {"{PW}": sys.argv[6], "{M}": sys.argv[7], "{PRODUCER_COMMIT}": p["producer_commit"]}
    res = []
    for w in a[1:]:
        for x, v in sub.items():
            w = w.replace(x, v)
        assert "{" not in w and "}" not in w, w
        res.append(w)
    sys.stdout.write("\0".join(res))'
name=${JN[$MODE]}
norm=$("$PYL" -I -B -c "$PLANPY" norm "$PLAN" "$PLANH" "$MODE" "$name") || stop "the $MODE plan (the assertion is above): $norm"
read -r TLW NODE_H NEED_KIB NEED_INODES NTASKS PC TASKS THR NEARLIER <<< "$norm"
[[ $TLW =~ ^[0-9]{2}:[0-5][0-9]:00$ && $NODE_H =~ ^[1-9][0-9]*/3600$ && $NEED_KIB =~ ^[1-9][0-9]*$ && $NEED_INODES =~ ^[1-9][0-9]*$ && $NTASKS =~ ^[1-9][0-9]*$ \
   && $PC =~ ^[0-9a-f]{40}$ && $TASKS =~ ^(-|[0-9,-]+)$ && $THR =~ ^(-|[1-9][0-9]?)$ && $NEARLIER =~ ^[0-9]+$ ]] || stop "the $MODE plan's numbers [$norm]"
if [ "$MODE" = submit ] && [ "$NEARLIER" = 0 ]; then       # a first submit: no such job may have run, even in a folder that is gone
  pj=$(awk -F'|' -v n="$name" '$2 == n' <<< "$sa") || stop "could not read sacct's rows"
  [ -z "$pj" ] || stop "sacct shows a $name job in 14 days, and PARAMS names no earlier run: ${pj//$'\n'/;}"
fi
ACCT=m3246_g; QRE="^gpu_$QW\$"; FRE='^gpu(&a100)?$'          # the read-back forms, as for rows 1-4 (login_f0.sh)
echo "$MODE: tasks=$NTASKS [$TASKS] throttle=$THR time_limit=$TLW node_h_max=$NODE_H need_kib=$NEED_KIB need_inodes=$NEED_INODES producer=$PC"
PROD=$DD/producer-$PC
git -C "$W" worktree add --quiet --detach "$PROD" "$PC" || stop "worktree $PC"
st=$(git -C "$PROD" status --porcelain) || stop "git status $PC"; h=$(git -C "$PROD" rev-parse HEAD) || stop "git rev-parse $PC"
echo "producer $PC porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$PC" ] || stop "producer $PC is not clean at its commit"
BV=${BANKV%%:*}; BVH=${BANKV##*:}
blob "$BV" "$PW/job/bank-verdict.txt" || stop "the bank verdict $BV is not a regular file committed at M"
RS=$W/$OLD/stage/tables/f0-read-set.tsv
RSH=$(awk -v f="$OLD/stage/tables/f0-read-set.tsv" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $RSH =~ ^[0-9a-f]{64}$ ]] || stop "the read set is not in the BOUND block"
pf=$(cd "$PW" && "$PYL" -I -B "$G" preflight "${TB[@]}" \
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
[ "$QFQ" -gt 0 ] && [ $((QFQ - QF)) -ge "$NEED_INODES" ] || stop "pscratch has $((QFQ - QF)) free inodes, under $NEED_INODES"
js=sbatch_rows56.sh
cp "$W/$PKG/gates/$js" "$PW/job/$js" && chmod 0500 "$PW/job/$js" || stop "copy the job script $js"
want=$(awk -v f="$PKG/gates/$js" '$2 == f {print $1}' "$PW/bound.sha256")
jh=$(sha256sum < "$PW/job/$js") || stop "hash the job script copy $js"
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "${jh%% *}" = "$want" ] || stop "the job script copy $js is not the bound one"
"$PYL" -I -B -c "$PLANPY" fill "$PLAN" "$PLANH" "$MODE" "$name" "$PW" "$M" > "$PW/job/line.argv" || stop "fill the line (the assertion is above)"
mapfile -d '' -t ARGV < "$PW/job/line.argv" || stop "read the line"
"$PYL" -I -B "$G" sbatch -- sbatch "${ARGV[@]}" > /dev/null || stop "the line fails the sbatch gate"
printf '%s\n' "${ARGV[*]}" > "$PW/logs/sbatch-lines.txt" || stop "sbatch-lines.txt"
jobcheck() {   # jobcheck <job id> <job name> <account>: read back, ONE record, each gated field exactly once
  local sj n kv f c
  local -A V=()
  sj=$(timeout -k "$TO_K" "$TO_Q" scontrol show job "$1") || stop "scontrol show $1 failed or timed out"
  n=$(awk '/^JobId=/ {n++} END {print n + 0}' <<< "$sj") || stop "could not count job $1's records"
  kv=" $(tr '\n' ' ' <<< "$sj") "
  echo "$1 records=$n$(grep -oE ' (JobId|JobName|JobState|Reason|Account|QOS|TimeLimit|Features|NumNodes|ArrayJobId|ArrayTaskId|ArrayTaskThrottle)=[^ ]*' <<< "$kv" | tr -d '\n')"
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
  [[ ${V[QOS]} =~ $QRE ]] || stop "job $1's QOS is not $QW"
  [ "${V[JobName]}" = "$2" ] && [ "${V[Account]}" = "$3" ] || stop "job $1 is not $2 on $3"
  [[ ${V[NumNodes]} =~ ^1(-1)?$ ]] || stop "job $1 does not ask for exactly one node"
  # Features is gated (read 1 of 7aef9bc9, finding 8): exactly one field, GPU nodes only, in a form a committed
  # receipt shows (FRE above)
  c=$(awk -v k=" Features=" '{n = 0; s = $0; while ((i = index(s, k)) > 0) {n++; s = substr(s, i + 1)}; print n}' <<< "$kv") \
    || stop "could not count job $1's Features"
  [ "$c" = 1 ] && [[ $kv =~ \ Features=([^ ]*)\  ]] && [[ ${BASH_REMATCH[1]} =~ $FRE ]] \
    || stop "job $1's Features is not one gpu node feature ($FRE)"
  if [ "$TASKS" = - ]; then
    [[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop "job $1 is an array"
    return 0
  fi
  [[ $kv =~ \ ArrayJobId=([^ ]*)\  ]] && [ "${BASH_REMATCH[1]}" = "$1" ] || stop "job $1's ArrayJobId"
  [[ $kv =~ \ ArrayTaskId=([^ ]*)\  ]] || stop "array $1 shows no ArrayTaskId"
  local t=${BASH_REMATCH[1]} th=()
  [[ $t == *%* ]] && { th+=("${t#*%}"); t=${t%%%*}; }      # the throttle in one form or the other, or both; all must agree
  [[ $kv =~ \ ArrayTaskThrottle=([^ ]*)\  ]] && th+=("${BASH_REMATCH[1]}")
  [ "$t" = "$TASKS" ] || stop "array $1's ArrayTaskId is [$t], not $TASKS"
  [ "${#th[@]}" -ge 1 ] || stop "array $1 shows no throttle"
  for c in "${th[@]}"; do [ "$c" = "$THR" ] || stop "array $1's throttle is [$c], not $THR"; done
}
# DIR-RULING-EAV139-LOG-POT-1218: every job this run submits reaches the eav139 submission log. The login prints one
# "EAV139-LOG <id> <time limit s> <name>" line per job the moment sbatch returns its id (and cancel_all one per job
# it finds under this run's names whose reply was lost); connect_rows56.sh appends exactly those lines to EAV139_LOG.
[[ $TLW =~ ^([0-9]{2}):([0-5][0-9]):([0-5][0-9])$ ]] || stop "the time limit [$TLW] is not HH:MM:SS"
TLS=$(( 10#${BASH_REMATCH[1]} * 3600 + 10#${BASH_REMATCH[2]} * 60 + 10#${BASH_REMATCH[3]} ))
fence "before sbatch"
NAMES+=("$name")
echo "$(date -u +%FT%TZ) intent $name" >> "$PW/logs/submit-journal.txt" || stop "submit-journal.txt"
c=$(timeout -k "$TO_K" "$TO_SB" sbatch "${ARGV[@]}") || { AMBIG=1; stop "sbatch $name failed or timed out (its job may exist)"; }
c=${c%%;*}; [[ $c =~ ^[0-9]+$ ]] || { AMBIG=1; stop "sbatch $name printed [$c]"; }
echo "EAV139-LOG $c $TLS $name"
JOBS+=("$c"); echo "$c $name" >> "$PW/jobids.txt" || stop "jobids.txt"
echo "$(date -u +%FT%TZ) held $c $name" >> "$PW/logs/submit-journal.txt" || stop "submit-journal.txt"
jobcheck "$c" "$name" "$ACCT"
timeout -k "$TO_K" "$TO_SB" scontrol release "$c" || { AMBIG=1; stop "scontrol release of job $c failed or timed out"; }
echo "$(date -u +%FT%TZ) released $c" >> "$PW/logs/submit-journal.txt" || stop "submit-journal.txt"
echo "released $c"
sqs=$(timeout -k "$TO_K" "$TO_Q" squeue -j "$c" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
echo "end=$(date -u +%FT%TZ)"
publish "SUBMITTED mode=$MODE job=$c tasks=$NTASKS PW=$PW census=$CH"
finish
