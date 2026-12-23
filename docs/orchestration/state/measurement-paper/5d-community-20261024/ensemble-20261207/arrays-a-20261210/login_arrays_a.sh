#!/bin/bash
# The §7 (A) array package's login step (saul), sent on stdin by connect_arrays_a.sh as one of
#   bash -s <M> debug  <class>                    the debug-QOS smoke (real members), in a fresh debug PW
#   bash -s <M> submit <class> <receipt PATH:SHA> the production arrays; the receipt is the smoke's, at the SAME M
# M is the commit that merges this package (named in the director's GO); the smoke and the submit of a class run at the
# same M, and the submit GO names the smoke's receipt only after its OUT is committed on main. Built from ll5d-launch's
# ll5d_login.sh (its cancel, trap, read-back and release logic carried unchanged); what differs: the class argument, the
# job names (ensarra*: a NEW family, README), the PW names, the table (COMMITTED, so copied from the clone and checked
# against tables/SHA256SUMS, never regenerated), no tape references, and the repeat array's own time limit.
# In order, each refusing with STOP, and every command whose output a gate reads must itself succeed:
#   1. the arguments; ENS_DRY_RUN is not in this shell's environment (sbatch would export it to the job; this class has
#      no dry run), nor any Slurm input variable (SBATCH_*, SALLOC_*, SRUN_*), nor SLURM_JOB_ID;
#   2. the live-job rule (DIR-RULING ENSARRA-OVERLAP-1222): every live ensarra job must have exactly one of this package's
#      names, be of ANOTHER class (exact tag, any mode), and both classes must be on OVERLAP below. Anything else, or a
#      squeue line that cannot be read, STOPs. No cov2d job is unended (squeue, sacct). The rule runs AGAIN just before
#      the first sbatch, and the balance gate counts the other live classes' reserved node-h;
#   3. the PW, new and named by the UTC second: ensemble-debug-arraysa-<class>-<UTC> (debug; it gets ENS-DEBUG-PW.json)
#      or ensemble-arraysa-<class>-<UTC> (submit), reserved by an exclusive mkdir;
#   4. the deploy: a fresh clone at M, clean, the bound blobs; one detached worktree at the table's producer commit,
#      clean at it; both SPARSE (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): git 2.36 or later, cone mode, no sparse index, the
#      wrapper's cone deploy-cone-wrapper.txt and the worktree's own cone deploy-cone-producer.txt (both bound; the
#      CONE blocks are their bytes), set before each checkout; the deploy's inodes at most DEPLOY_INODE_CAP;
#   5. the class table: the clone's committed tables/arrays-a-<class>.json copied into PW/tables and checked against
#      the committed tables/SHA256SUMS (itself a bound blob); its producer_commit is PRODUCER;
#   6. submit only: the PREFLIGHT (run_arrays_a.py --pass preflight: the plan bound, every gate, the smoke's receipt);
#      it prints the plan's tasks, limits, concurrency, held node-h and scratch need, which steps 7-8 use;
#   7. iris: this submit's held node-h (debug: 1 node x TL) is at most half the m3246_g balance;
#      lfs quota: the pscratch headroom holds the need (debug: DEBUG_NEED_KIB; submit: the plan's scratch_need_kib);
#   8. sbatch of a PRIVATE copy of the job script whose sha256 is the bound one. debug: ONE job, QOS debug, TL at
#      most 30 min, pass debug. submit: the first job HELD, the main array after it (afterok), the repeat array after
#      the main array element by element (aftercorr), every id written at once, every job read back (a plain job ONE record, an array all its records:
#      its name, account, QOS, TimeLimit; the arrays' ArrayTaskId is exactly 0-(tasks-1) at the plan's throttle; the
#      smoke and the first job are no array), then the first job released. Then squeue --start into the OUT (a failure
#      is reported, not a STOP: the jobs exist), then the read-backs for the record.
# CANCEL (ll5d_login.sh's, #1916 read 1, BLOCKER 1): from the first sbatch on, ANY way out but the final exit 0 cancels
# this run's jobs, by id (JOBS) AND by this mode's job names, each checked to be this package's (ensarra*), then reads
# the queue back into PW/logs/cancel.txt ("CANCEL FAILED" if a scancel failed or a job is still queued).
# Writes only under PW. Reads, besides the deploy: the staged inputs (6: lstat, through the driver's gates).
# Not under set -u.
M=$1; MODE=$2; CLS=$3; RECEIPT=${4:-}
J=ensarra
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
PRODUCER=4231b14de5ea693e92cb31b1358a816b5c2f6625    # the universes classes' producer code set (README, "Class")
# the seeds: the KI-113 fix's merge (PR 2116), M' (fix-files-ki113.json); every seeds member is a fix validation
if [ "$CLS" = seeds ]; then PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69; fi
# setA (LANE 2, the director's ruling (1), 2026-12-12): P'' = abdc88c5 + the fix's declared files (producer_ki113.py),
# reachable only through the protected tag producer-abdc88c5-ki113, which must name exactly this commit
PTAG=
if [ "$CLS" = setA ]; then PRODUCER=1a08792570e688c0ff428a5d0c57848559b49531; PTAG=producer-abdc88c5-ki113; fi
# set A's DEF 139 production: the SAME P'' and tag (C-SAMECODE binds the setA fix validation's code set;
# DIR-RULING-SETA139-SCOPE-20261215 (a))
if [ "$CLS" = setA139 ]; then PRODUCER=1a08792570e688c0ff428a5d0c57848559b49531; PTAG=producer-abdc88c5-ki113; fi
# set A's added replicas b51-b2000 (DIR-RULING SETA139-BATCHES-1222): setA139's producer and tag
if [[ "$CLS" =~ ^setA139b[234]$ ]]; then PRODUCER=1a08792570e688c0ff428a5d0c57848559b49531; PTAG=producer-abdc88c5-ki113; fi
# C_resp's 135 validation: the commit whose files hash to its references' recorded code set (the laterals' set)
if [ "$CLS" = cresp135 ]; then PRODUCER=c1cba7bfb214a82abde5580c72c9ef3c4704e73f; fi
# C_resp's DEF 139 array: the same producer (the director, 2026-12-14); U-B's executed code differs only in s5p_truths
if [ "$CLS" = cresp139 ]; then PRODUCER=c1cba7bfb214a82abde5580c72c9ef3c4704e73f; fi
# the rebind classes (DIR-RULING-INPUTS-139-REBIND-20261216): laterals139 at section 8 run 3's deploy (C-SAMECODE vs
# its executed set), periods139 at the 5B deploy (P's and U-B lane 0's; DIR-RULING-PERIODS-P-VALIDATION-20261216)
if [ "$CLS" = laterals139 ]; then PRODUCER=c1cba7bfb214a82abde5580c72c9ef3c4704e73f; fi
if [ "$CLS" = periods139 ]; then PRODUCER=2c96065956d59b29a1ec0e7c611d52536f92a785; fi
# the run periods' KI-113 fix validation and their 30 replicas rerun on it (DIR-RULING PERIODS139-RERUN-1222): the seeds' M', whose files are the 5B
# products' recorded code set with the fix's declared files
if [[ "$CLS" =~ ^periods(fix|139r)$ ]]; then PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69; fi
# the seeds' DEF 139 production: the seeds' M' (C-SAMECODE binds seeds135's executed set; DIR-RULING-SEEDS135-RUN-1218)
if [ "$CLS" = seeds139 ]; then PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69; fi
DEBUG_TL=00:30:00; DEBUG_NODE_H=0.5         # the director, 2026-12-10: the smoke is -q debug, TL 0:30
DEBUG_NEED_KIB=20971520                     # 20 GiB: the deploy, the table step and four members' products
DEPLOY_INODE_CAP=30000                      # the sparse deploy (wrapper + producer worktree) at most: 15834 + 7001 at
                                            # 7ceea281/4231b14d (DIR-OK-SPARSE-DEPLOY-DESIGN-1220), +30%; more: STOP
# the classes (by exact job tag) that may be live beside each other: cresp139, periods139, setA139 and its batches b2-b4
# (DIR-RULING ENSARRA-OVERLAP-1222; another class needs the director's OK), and (the director, 2026-12-22) periodsfix (pfx) and periods139r (p39r)
OVERLAP='c39 p39 a39 a39b2 a39b3 a39b4 pfx p39r'
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=
NAME_RE='^ensarra(dbg|_(first|main|rep))_(uni|see|u39|cre|set|c39|a39|a39b2|a39b3|a39b4|l39|p39|pfx|p39r|s39)$'   # this package's job names (run_arrays_a.job_names), and only those
cancel_all() {   # idempotent; never stops on its own output (PIPE ignored); nothing once the run is DONE
  [ -n "$CANCELLED" ] || [ -n "$DONE" ] && return 0
  CANCELLED=1
  trap '' PIPE TERM INT HUP
  [ "${#JOBS[@]}" -gt 0 ] || [ "${#NAMES[@]}" -gt 0 ] || return 0
  local rc=0 n left msg
  local q=
  # each command is bounded (20 s), so the whole cleanup ends inside the launcher's kill grace (connect_arrays_a.sh -k)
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
LIVE_TAGS=                                      # the other classes live at the last overlap_gate, by tag
overlap_gate() {   # the live-job rule (header, 2): read the queue now; STOP unless every live ensarra job may run beside this
  local sq live n t x
  sq=$(squeue --me -h -o '%i %j %T %l %D') || stop "squeue failed"
  echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
  live=$(awk -v j=" $J" 'index(" " $0, j) {print (NF == 5 ? $2 : "(unreadable)")}' <<< "$sq") || stop "could not read the queued jobs"
  LIVE_TAGS=
  while IFS= read -r n; do
    [ -n "$n" ] || continue
    [[ $n =~ $NAME_RE ]] || stop "a live $J job's name is not this package's: $n"
    t=${BASH_REMATCH[3]}
    [ "$t" != "$TAG" ] || stop "a job of this class ($CLS) is queued or running: $n"
    for x in "$t" "$TAG"; do
      case " $OVERLAP " in *" $x "*) ;; *) stop "the live job $n and this class ($CLS) may not overlap: tag $x is not on the list" ;; esac
    done
    case " $LIVE_TAGS " in *" $t "*) ;; *) LIVE_TAGS="${LIVE_TAGS:+$LIVE_TAGS }$t" ;; esac
  done <<< "$live"
}
trap 'stop "signal TERM"' TERM
trap 'stop "signal INT"' INT
trap 'stop "signal HUP"' HUP
trap 'trap "" PIPE; exec >> "${CLOG:-/dev/null}" 2>&1; echo "SIGPIPE: the console is gone; the rest is here"
      stop "SIGPIPE (the log tee or the connection is gone)"' PIPE
trap '[ -n "$DONE" ] || cancel_all' EXIT
case "$MODE" in
  debug)  [ "$#" -eq 3 ] || { echo "STOP usage: <M> debug <class>"; exit 2; } ;;
  submit) [ "$#" -eq 4 ] || { echo "STOP usage: <M> submit <class> <receipt PATH:SHA>"; exit 2; }
          DCLS=$CLS; case "$CLS" in setA139b[34]) DCLS=setA139b2 ;; esac     # one smoke for the batches (run_arrays_a.DEBUG_OF)
          [[ $RECEIPT =~ ^$P/ensemble-debug-arraysa-$DCLS-[0-9]{8}T[0-9]{6}Z/debug/debug-run\.json:[0-9a-f]{64}$ ]] \
            || { echo "STOP the receipt is not <a debug PW of class $DCLS>/debug/debug-run.json:<sha256>"; exit 2; } ;;
  *) echo "STOP mode must be debug or submit"; exit 2 ;;
esac
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
case "$CLS" in universes|seeds|universes139|cresp135|setA|cresp139|setA139|setA139b2|setA139b3|setA139b4|laterals139|periods139|periods139r|periodsfix|seeds139) ;; *) echo "STOP class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, periods139, periods139r, periodsfix or seeds139"; exit 2 ;; esac
# its table and finished PWs stay (fetch is another script); its 30 replicas ran without the KI-113 fix
[ "$CLS" != periods139 ] || { echo "STOP periods139 is superseded by periods139r: it is never submitted again"; exit 2; }
case "$CLS" in universes139) TAG=u39 ;; cresp139) TAG=c39 ;; setA139) TAG=a39 ;; setA139b[234]) TAG=a39${CLS#setA139} ;; laterals139) TAG=l39 ;; periods139) TAG=p39 ;; periods139r) TAG=p39r ;; periodsfix) TAG=pfx ;; seeds139) TAG=s39 ;; *) TAG=${CLS:0:3} ;; esac     # run_arrays_a.job_names' tag
[[ $PRODUCER =~ ^[0-9a-f]{40}$ ]] || { echo "STOP the producer commit is not filled"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login environment (sbatch would export it)"; exit 2; }
bad=; for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) bad="$bad $v" ;; esac; done
[ -z "$bad" ] || { echo "STOP Slurm input variables in the login environment:$bad"; exit 2; }
# Slurm's query commands take default filters and formats from these; none may hide a live job (review of #2560, 3)
for v in $(compgen -e); do case "$v" in
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_BITSTR_LEN|SLURM_TIME_FORMAT) echo "login env: $v=[${!v}] (unset here)"; unset "$v" ;;
esac; done
# sbatch exports this environment to the job; the job clears these before its setup script (read 1, #9). Shown here.
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "login env: $v=[${!v}] (the job unsets it before its setup)"; done
awk -v t="$DEBUG_TL" 'BEGIN{split(t, a, ":"); exit !(a[1]*3600 + a[2]*60 + a[3] <= 1800)}' \
  || { echo "STOP the debug time limit $DEBUG_TL is above 30 min"; exit 2; }
TS=$(date -u +%Y%m%dT%H%M%SZ)
if [ "$MODE" = debug ]; then PW=$P/ensemble-debug-arraysa-$CLS-$TS; else PW=$P/ensemble-arraysa-$CLS-$TS; fi
DD=$PW/deploy; W=$DD/wrapper
[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE class=$CLS PW=$PW"
overlap_gate
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
mkdir "$PW" || stop "could not reserve $PW (exists?)"
mkdir "$PW/logs" "$PW/job" "$PW/tables" || stop "mkdir under $PW"
CLOG=$PW/logs/cancel.txt
exec 3>&1                                       # the connection itself, for relayed() below
exec > >(tee -a "$PW/logs/login.log"; echo "$?" > "$PW/logs/tee.rc") 2>&1
TRC=
publish() {   # publish <SUBMITTED line>: the act that sets DONE (reads 2, 3 and 5, r1 #5). The tee is closed and drained
  # first (30 s at most, its own exit status; portable, no wait on a pid), so every earlier line has reached the
  # connection; then the SUBMITTED line is written STRAIGHT to the connection, its status checked: a failed write
  # stops and cancels (DONE is not yet set). It is appended to login.log too.
  exec 1>&3 2>&3
  local i
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
    [ -s "$PW/logs/tee.rc" ] && { TRC=$(cat "$PW/logs/tee.rc"); break; }; sleep 1
  done
  echo "RELAYED tee_rc=${TRC:-none}" || stop "the connection is gone (RELAYED)"
  echo "$1" || stop "the connection is gone (SUBMITTED not delivered)"
  DONE=1                                        # at once: nothing after the checked write may cancel (read 5)
  echo "$1" >> "$PW/logs/login.log" || echo "WARNING login.log append failed (this output is the receipt)"
}
finish() {   # after DONE: rc 0, or rc 4 if the tee did not end cleanly (the submit stands; login.log may be short)
  [ "$TRC" = 0 ] && exit 0
  echo "AFTER SUBMITTED: the jobs stay queued; the login.log tee ended [${TRC:-none}], so login.log may be short"
  exit 4
}
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE class=$CLS pid=$$"
if [ "$MODE" = debug ]; then
  printf '{"schema": "ensemble-debug-pw/1", "package": "arrays-a", "class": "%s", "M": "%s", "created_utc": "%s"}\n' \
    "$CLS" "$M" "$(date -u +%FT%TZ)" > "$PW/ENS-DEBUG-PW.json" || stop "the debug PW marker"
fi
gv=$(git --version) || stop "git --version"
echo "git: $gv"
[[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] \
  && { [ "${BASH_REMATCH[1]}" -gt 2 ] || { [ "${BASH_REMATCH[1]}" -eq 2 ] && [ "${BASH_REMATCH[2]}" -ge 36 ]; }; } \
  || stop "git [$gv] is not 2.36 or later (the sparse deploy needs it)"
# --- CONE (written by fill_arrays_a_pins.py from deploy-cone-wrapper.txt and deploy-cone-producer.txt at this commit)
cat > "$PW/cone-wrapper.txt" <<'CONE'
2d-unfolding
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126
docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207
docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly
docs/orchestration/state/measurement-paper/phase1/mp1/s1-receipts/verify
docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-20261213-ub
docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-ua-20261206
docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-uc-20261209
docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203
docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/pilot2-fetch-20261210T161657Z
docs/orchestration/state/v2-20261130/eavail139/binding2/receipts/prod-fetchend-20261210T235317Z
nd-unfolding
CONE
cat > "$PW/cone-producer.txt" <<'CONE'
2d-unfolding
nd-unfolding
CONE
# --- end CONE
[ -s "$PW/cone-wrapper.txt" ] && [ -s "$PW/cone-producer.txt" ] || stop "a CONE block is empty (fill_arrays_a_pins.py was not run)"
git clone --quiet --no-checkout "$URL" "$W" \
  && git -C "$W" sparse-checkout set --cone --no-sparse-index --stdin < "$PW/cone-wrapper.txt" \
  && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
sl=$(git -C "$W" sparse-checkout list) || stop "git sparse-checkout list"
xs=$(git -C "$W" config --get index.sparse) || stop "the wrapper has no index.sparse setting"
echo "wrapper cone=[$(tr '\n' ' ' <<< "$sl")] index.sparse=$xs"
[ "$sl" = "$(cat "$PW/cone-wrapper.txt")" ] && [ "$xs" = false ] || stop "the wrapper is not the bound cone, or its index is sparse"
# --- BOUND (written by fill_arrays_a_pins.py from the files at this commit; its --check fails on any drift)
cat > "$PW/bound.sha256" <<'SUMS'
cebde3d1597352fda6260196ea5bfc85c67625b80ed80fb0f8079a712ef5240e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/cap_arrays_a.py
1239a8a503aeaa011ac353147eeaa78ab1fbc6e7536e0b905ad766b68ccc6a07  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/check_packing_arrays_a.py
b9cec5bf03c42e075b165dd8eee9c9374fc506279609014258de0c8cc0f1365c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/deploy-cone-producer.txt
be326cdcc74e4c4a9d6b5df90a937ed4dda8b62faff7d26ca18d66d5a64d8ce9  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/deploy-cone-wrapper.txt
47e312ba96c823f95c4269f7f9d2031686496b73c9964d4b2422301b06044e98  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/fix-files-ki113.json
74180b4f70cecc7a319ce184bb58b767ab41c5c52bf69d4f932aadb65777062e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/make_arrays_a_tables.py
32cc8ef3e6cb76e2450aafed47fd784c5ad855f30e50dd785175569a296f8c7f  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/plan.json
8ebc2ee6648cb082ac7780514677210776a331c08cd2c0bc2d9e8861034ef924  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/run_arrays_a.py
bad96d60e49911e0bb61e12800c0100bf245776b88a679a266e0fbbdaed5ba6c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/sbatch_arrays_a.sh
8500925caf07954978794e90b65f8b3b7029ed14ec9d9628452b8c4e1e425d97  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/SHA256SUMS
dd13a0f237e983bcd9e848c029a14236d3b6f157c7dc112153c6f5bccc3b4829  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-cresp135.json
55e63b2ac493075ec8cc070c88a5b3b1ce69882bc3ddc559e9faff499d9738f7  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-cresp139.json
d1ca64f3e7e7caffc2fdcf9e4b114ecde0f19f5778dee87cf425e578429eed69  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-laterals139.json
d11ecd0035251c0322fefffd2bfc1847544fb8d000f28de43a3469101cc17a74  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-periods139.json
73f5119af093ef8766f3731e3c05e7c0e40dd38484f10d69ed645ea76e8b1a93  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-periods139r.json
c12ac173a12a79d48efedd4b5a329974e5ab9612f275e0bf57a36e9c64be3426  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-periodsfix.json
601723daf962d7fe64f38cf0870d64df4b9a4d845b47da81e571071c0907401b  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-seeds.json
7ef52e5a53d806cb56ed9b43dc743136463921b98a96494c2465c20d2f935c98  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-seeds139.json
4405971ebe869f9eab4019abaca5ea6ddfe34c840029e8b4843212d7f802cb7b  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-setA.json
560eba115a7230d15d333d5441a6415f75d859c359cd5a314dd9b6c04d37fbb2  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-setA139.json
32fb996a69739c89f1b4786d0ef57a372fb41027d084b3cadeaf5499b5bbe05c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-setA139b2.json
b93149fcdf0b48fddd8faf7304edc0cfcdae8e72f493e13891d096eae3259d41  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-setA139b3.json
f0a429cec2dc040f54b9d6ba36ad0a59f5685534a1f198b957b4c1eabb456d80  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-setA139b4.json
0d4963ac5dfc20dc6a9a053ad8cacd11305c4c459e56146bce802298ba2f72da  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-universes.json
dca59e51b8fb07acc4649d97d2a9cf1c2b72b8af27a451007309fd7c8e11f9df  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/arrays-a-universes139.json
7c1b94e542d08f12be435906165a06c4a33cf0aa6fb2aa3542b1609d5ddb4967  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/make_pilot_tables.py
108246335f7cbba7cd16bba16d99b41011710e7760daa52b37c208cd5222812c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/run_pilot.py
5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f  nd-unfolding/ensemble/ens_capture.py
5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f  nd-unfolding/ensemble/ens_ll5d_b.py
a9b41ee6d98fccc962c0f0c52a885046fa9a18c2556ea80af87ab0463217eb60  nd-unfolding/ensemble/ens_ll5d_lat.py
4acaf5d7b410a4df1271b1e63ac6b11e212bd2a76f64d9da65b0e727d296ff0b  nd-unfolding/ensemble/ens_pvl_unfold.py
313e8dcdfc43cbfc8f0cd8a3f7ffec37fd4620319d4f73ade4856cb4e392d255  nd-unfolding/ensemble/ens_s5n_pseudo.py
c18af2dea0e80d89bc0d597fa7c3038f6584364f5231b83652374fd96ebac2ee  nd-unfolding/ensemble/ens_s5p_nullexp.py
6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70  nd-unfolding/ensemble/ensemble_common.py
cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6  nd-unfolding/ensemble/ensemble_data.py
579560eea43c278536bc54ced6cbe3c7ab14443b54876051205511b0cd5c5fad  nd-unfolding/ensemble/fixval/ens_data_fix.py
29a3abb120d9f38e91b01740f649ab1c4b6b198d1ea617bd377d0d30b1a251f7  nd-unfolding/ensemble/fixval/ens_identity.py
4b5dc7a6f9ab96169ad44c00f3c9c078e1889107fe9a22d73837ebcc99bdf613  nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py
f2613c3f069dccfc36353a69a2bf7f3de4c41468d6265445215a92f3f5766074  nd-unfolding/ensemble/fixval/ens_ll5d_fix.py
0d787a85a56aced284f0dcbf96ee2e5e598ec04f605b7068ddea42063c73f5a8  nd-unfolding/ensemble/fixval/fixval_core.py
5152658a3a9e478affc64e751b37935f9bd4a2dd0b631794ebb110bcc0c3a22c  nd-unfolding/ensemble/overlay_check.py
b2c0c24526b6ac3db67887e8c49a3d778c6fff7ac99a78f3d0409660ab0ef484  nd-unfolding/ensemble/periodfix/ens_period_fix.py
4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da  nd-unfolding/ess_e/ess_capture.py
f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990  nd-unfolding/evw5d/evw5d.py
ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48  setup_salloc_env.sh
SUMS
# --- end BOUND
[ -s "$PW/bound.sha256" ] || stop "the BOUND block is empty (fill_arrays_a_pins.py was not run)"
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
cmp -s "$PW/cone-wrapper.txt" "$W/$HERE/deploy-cone-wrapper.txt" && cmp -s "$PW/cone-producer.txt" "$W/$HERE/deploy-cone-producer.txt" \
  || stop "a CONE block is not the clone's deploy-cone file"
PROD=$DD/producer-$PRODUCER
if [ -n "$PTAG" ]; then
  tc=$(git -C "$W" rev-parse --verify --quiet "refs/tags/$PTAG^{commit}") || stop "the clone has no tag $PTAG"
  [ "$tc" = "$PRODUCER" ] || stop "tag $PTAG is $tc, not $PRODUCER"
fi
git -C "$W" worktree add --quiet --no-checkout --detach "$PROD" "$PRODUCER" \
  && git -C "$PROD" sparse-checkout set --cone --no-sparse-index --stdin < "$PW/cone-producer.txt" \
  && git -C "$PROD" checkout --quiet --detach "$PRODUCER" || stop "worktree $PRODUCER"
st=$(git -C "$PROD" status --porcelain) || stop "git status $PRODUCER"; h=$(git -C "$PROD" rev-parse HEAD) || stop "git rev-parse $PRODUCER"
echo "producer $PRODUCER porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$PRODUCER" ] || stop "producer $PRODUCER is not clean at its commit"
sl=$(git -C "$PROD" sparse-checkout list) || stop "git sparse-checkout list $PRODUCER"
xs=$(git -C "$PROD" config --get index.sparse) || stop "producer $PRODUCER has no index.sparse setting"
echo "producer cone=[$(tr '\n' ' ' <<< "$sl")] index.sparse=$xs"
[ "$sl" = "$(cat "$PW/cone-producer.txt")" ] && [ "$xs" = false ] || stop "producer $PRODUCER is not the bound cone, or its index is sparse"
ni=$(set -o pipefail; find "$DD" -xdev | wc -l) || stop "count the deploy's inodes"
echo "deploy_inodes=$ni cap=$DEPLOY_INODE_CAP"
[ "$ni" -le "$DEPLOY_INODE_CAP" ] || stop "the deploy holds $ni inodes, over the cap $DEPLOY_INODE_CAP"
TN=arrays-a-$CLS.json
cp "$W/$HERE/tables/$TN" "$PW/tables/$TN" && chmod 0400 "$PW/tables/$TN" || stop "copy the class table"
SUMS=$W/$HERE/tables/SHA256SUMS   # one '<sha256>  <name>' line per table, each name once (run_arrays_a.SUMS_LINE)
[ -s "$SUMS" ] && ! grep -q -v -E -x '[0-9a-f]{64}  [A-Za-z0-9_.+-]+' "$SUMS" \
  && [ -z "$(cut -c67- "$SUMS" | sort | uniq -d)" ] || stop "tables/SHA256SUMS is not one '<sha256>  <name>' line per table"
tsha=$(awk -v t="$TN" '$2 == t {print $1}' "$SUMS")
[ "$(awk -v t="$TN" '$2 == t' "$SUMS" | wc -l)" -eq 1 ] || stop "tables/SHA256SUMS names $TN not exactly once"
(cd "$PW/tables" && printf '%s  %s\n' "$tsha" "$TN" | sha256sum -c -) || stop "the class table is not tables/SHA256SUMS' $TN line"
[[ $tsha =~ ^[0-9a-f]{64}$ ]] || stop "tables/SHA256SUMS names no $TN"
tp=$("$PYL" -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["producer_commit"])' "$PW/tables/$TN") \
  || stop "could not read the table's producer commit"
[ "$tp" = "$PRODUCER" ] || stop "the table's producer commit $tp is not $PRODUCER"
TABLE=$PW/tables/$TN:$tsha
echo "table $TABLE"
if [ "$MODE" = submit ]; then
  psha=$(sha256sum "$W/$HERE/plan.json" | cut -d' ' -f1) || stop "hash the plan"
  PLAN=$W/$HERE/plan.json:$psha
  echo "plan $PLAN"
  pf=$(cd "$PW" && "$PYL" -I -B "$W/$HERE/run_arrays_a.py" --pass preflight --class "$CLS" --pw "$PW" --wrapper "$W" \
       --producer "$PROD" --table "$TABLE" --plan "$PLAN" --debug-receipt "$RECEIPT") || { echo "$pf"; stop "the preflight"; }
  echo "$pf"
  vals=$(printf '%s\n' "$pf" | "$PYL" -I -B -c 'import json, re, sys
d = [json.loads(l) for l in sys.stdin if l.startswith("{\"preflight\"")]
assert len(d) == 1 and d[0]["preflight"] == "PASS", d
d = d[0]
tl = re.compile(r"\d{1,2}:[0-5]\d:[0-5]\d")
assert all(isinstance(d[k], int) and not isinstance(d[k], bool) and d[k] >= 1 for k in ("n_tasks", "array_max_concurrent", "scratch_need_kib"))
assert all(tl.fullmatch(d[k]) for k in ("time_limit", "repeat_time_limit", "first_time_limit"))
assert isinstance(d["held_node_h"], (int, float)) and not isinstance(d["held_node_h"], bool) and d["held_node_h"] > 0
print(d["n_tasks"], d["time_limit"], d["repeat_time_limit"], d["first_time_limit"], d["array_max_concurrent"], d["held_node_h"], d["scratch_need_kib"])') \
    || stop "could not read the preflight's plan values"
  read -r NT TL RTL FTL CONC THIS NEED_KIB <<< "$vals"
  echo "plan: tasks=$NT tl=$TL repeat_tl=$RTL first_tl=$FTL concurrent=$CONC held_node_h=$THIS scratch_need_kib=$NEED_KIB"
else
  # the plan committed at M must be submittable before a smoke is spent on it (read 2, #8): the driver's own check
  dp=$(cd "$PW" && "$PYL" -I -B -c 'import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import run_arrays_a as r
print(json.dumps(r.debug_plan(Path(sys.argv[2]).resolve(), sys.argv[3], r.CLASSES[sys.argv[3]]["n_members"])))' \
       "$W/$HERE" "$W" "$CLS") || { echo "$dp"; stop "the plan committed at M is not submittable (debug_plan)"; }
  echo "committed plan: $dp"
  TL=$DEBUG_TL; THIS=$DEBUG_NODE_H; NEED_KIB=$DEBUG_NEED_KIB
fi
# the other live classes' node-hours, in full, as their plan rows reserve them: iris may not have charged them yet (review of
# #2560, 2). A tag with no one plan row STOPs.
OTHERS=0; COUNTED=$LIVE_TAGS
if [ -n "$COUNTED" ]; then
  OTHERS=$(cd "$PW" && "$PYL" -I -B -c 'import json, sys
from fractions import Fraction
sys.path.insert(0, sys.argv[1])
import run_arrays_a as r
rows = json.load(open(sys.argv[1] + "/plan.json"), parse_float=str, parse_int=str)["classes"]
total = Fraction(0)
for tag in sys.argv[2:]:
    [cls] = [c for c in r.CLASSES if r.job_names(c)["main"] == "ensarra_main_" + tag]
    held = Fraction(rows[cls]["reservation_node_h"])
    assert held > 0 and held * 100 % 1 == 0, (cls, held)
    total += held
print(f"{int(total * 100) // 100}.{int(total * 100) % 100:02d}")' \
    "$W/$HERE" $COUNTED) || stop "could not read the live classes' reserved node-h [$COUNTED]"
fi
ir=$(iris 2>&1) || stop "iris failed"
row=$(awk '$1 == "m3246_g" {print; exit}' <<< "$ir") || stop "could not read iris's rows"; echo "== iris"; echo "$row"
# exactly one m3246_g row; its used and allocated fields plain decimals; compared in exact decimal arithmetic,
# unrounded (reads 1 and 2: a rounded or float balance could admit or refuse at the boundary)
bal=$("$PYL" -I -B -c 'import re, sys
from fractions import Fraction
rows = [l.split() for l in sys.stdin.read().splitlines() if l.split()[:1] == ["m3246_g"]]
dec = re.compile(r"\d+(\.\d+)?")
assert len(rows) == 1 and len(rows[0]) >= 5 and dec.fullmatch(rows[0][3]) and dec.fullmatch(rows[0][4]), rows
assert dec.fullmatch(sys.argv[1]) and dec.fullmatch(sys.argv[2]), sys.argv
b = Fraction(rows[0][4]) - Fraction(rows[0][3])
print(f"{rows[0][4]} - {rows[0][3]}")   # the exact fields, never a rounded display
sys.exit(0 if Fraction(sys.argv[1]) + Fraction(sys.argv[2]) <= b / 2 else 3)' "$THIS" "$OTHERS" <<< "$ir"); brc=$?
echo "balance_node_h=$bal this=$THIS live_others=$OTHERS [$COUNTED] rc=$brc"
[ "$brc" = 0 ] || stop "iris: this submit's $THIS node-h plus the live classes' $OTHERS is above half the m3246_g balance [$bal], or iris is unreadable (rc $brc)"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
echo "== lfs quota"; echo "$q"
head=$(awk 'NR==1 && NF>=4 {u=$2; gsub(/\*/,"",u); if ($3 > 0 && u ~ /^[0-9]+$/) print $3-u}' <<< "$q") \
  || stop "could not read the pscratch quota"
[[ $head =~ ^-?[0-9]+$ ]] || stop "could not read the pscratch quota"
[ "$head" -ge "$NEED_KIB" ] || stop "pscratch headroom $head KiB is under $NEED_KIB"
JOB=$PW/job/sbatch_arrays_a.sh
cp "$W/$HERE/sbatch_arrays_a.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HERE/sbatch_arrays_a.sh" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d' ' -f1)" = "$want" ] || stop "the job script copy is not the bound one"
SB=(-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue)
RECS=()
records() {   # records <job id>: every record scontrol shows of it, one line each, into RECS; none is a STOP
  local sj r kv
  sj=$(scontrol show job "$1") || stop "scontrol show $1"
  r=$(awk '/^JobId=/ {if (n++) print ""} n {printf " %s ", $0}' <<< "$sj") || stop "could not split job $1's records"
  RECS=()
  while IFS= read -r kv; do [ -z "$kv" ] || RECS+=("$kv"); done <<< "$r"
  [ "${#RECS[@]}" -gt 0 ] || stop "job $1 shows no record"
}
# jobcheck <job id> <qos> <time limit> <job name> [<array range> <throttle>]: read back. A plain job is ONE record. An
# array may be several, because Slurm splits tasks off a waiting aftercorr array (README, "The read-back and Slurm's
# split"): every record must be PENDING, of this array and alike in all that is checked, and together their task
# numbers must be exactly the range, each once
jobcheck() {
  local kv t x a b i got want th=() ps=() ids=()
  records "$1"
  echo "$1 records=${#RECS[@]}$(grep -oE ' (JobName|Account|QOS|TimeLimit|ArrayJobId|ArrayTaskId|ArrayTaskThrottle)=[^ ]*' <<< "${RECS[*]}" | tr -d '\n')"
  [ "$#" -eq 6 ] || [ "${#RECS[@]}" = 1 ] || stop "job $1 has ${#RECS[@]} records, not one"
  for kv in "${RECS[@]}"; do
    [[ $kv == *" TimeLimit=$3 "* ]] || stop "job $1's time limit is not $3"
    [[ $kv == *" QOS=$2 "* || $kv == *" QOS=gpu_$2 "* ]] || stop "job $1's QOS is not $2"
    [[ $kv == *" JobName=$4 "* && $kv == *" Account=m3246_g "* ]] || stop "job $1 is not $4 on m3246_g"
    [[ $kv =~ \ NumNodes=1(-1)?\  ]] || stop "job $1 does not ask for exactly one node"
    if [ "$#" -eq 4 ]; then
      [[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop "job $1 is an array"
      return 0
    fi
    [[ $kv == *" JobState=PENDING "* ]] || stop "array $1 has a record that is not PENDING"
    [[ $kv == *" ArrayJobId=$1 "* ]] || stop "array $1 has a record of another array"
    [[ $kv =~ \ ArrayTaskId=([^ ]+)\  ]] || stop "array $1 shows no ArrayTaskId"
    t=${BASH_REMATCH[1]}; th=()
    if [[ $t == *%* ]]; then th+=("${t##*%}"); t=${t%\%*}; fi
    [[ $kv =~ \ ArrayTaskThrottle=([^ ]+)\  ]] && th+=("${BASH_REMATCH[1]}")
    [ "${#th[@]}" -gt 0 ] || stop "array $1 shows no throttle"
    for x in "${th[@]}"; do [ "$x" = "$6" ] || stop "array $1's throttle is [${th[*]}], not $6"; done
    IFS=, read -ra ps <<< "$t"
    for x in "${ps[@]}"; do
      [[ $x =~ ^(0|[1-9][0-9]{0,4})(-([1-9][0-9]{0,4}))?$ ]] || stop "array $1's ArrayTaskId [$t] is not a list of tasks"
      a=${BASH_REMATCH[1]}; b=${BASH_REMATCH[3]:-$a}
      for ((i = a; i <= b; i++)); do ids+=("$i"); done
    done
  done
  got=$(printf '%s\n' "${ids[@]}" | sort -n | tr '\n' ' '); want=$(seq "${5%-*}" "${5#*-}" | tr '\n' ' ')
  [ "$got" = "$want" ] || stop "array $1's ArrayTaskIds are [$got], not exactly $5 once each"
}
# the queue again, at the last moment (review of #2560, 1): the deploy took minutes. Before NAMES is set, so a STOP here
# cancels nothing. A login that submits in the second after this is not seen: one GO and one window per launch cover that.
overlap_gate
for t in $LIVE_TAGS; do case " $COUNTED " in *" $t "*) ;; *) stop "class tag $t went live after the balance check" ;; esac; done
if [ "$MODE" = debug ]; then NAMES=("${J}dbg_$TAG"); else NAMES=("${J}_first_$TAG" "${J}_main_$TAG" "${J}_rep_$TAG"); fi
for n in "${NAMES[@]}"; do [[ $n =~ $NAME_RE ]] || stop "job name $n is not this package's"; done
if [ "$MODE" = debug ]; then
  dbg=$(sbatch --parsable "${SB[@]}" -q debug -t "$TL" -J "${J}dbg_$TAG" -o "$PW/logs/%x_%j.out" \
        "$JOB" "$PW" "$M" "$CLS" debug "$TABLE") || stop "sbatch debug"
  dbg=${dbg%%;*}; [[ $dbg =~ ^[0-9]+$ ]] || stop "sbatch debug printed [$dbg]"
  JOBS+=("$dbg"); echo "$dbg" > "$PW/debug.jobid" || stop "debug.jobid"
  jobcheck "$dbg" debug "$TL" "${J}dbg_$TAG"
  sqs=$(squeue -j "$dbg" --start -o '%i %T %r %S' 2>&1); sqrc=$?
  echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
  scontrol show job "$dbg" | grep -oE "(JobId|JobName|JobState|Reason|TimeLimit|Partition|QOS|NumNodes|Account|OverSubscribe|TresPerNode)=[^ ]*" | tr '\n' ' '; echo
  echo "end=$(date -u +%FT%TZ)"
  publish "SUBMITTED debug=$dbg PW=$PW receipt=$PW/debug/debug-run.json"
  finish
fi
ARR=0-$((NT - 1))%$CONC
first=$(sbatch --parsable --hold "${SB[@]}" -q regular -t "$FTL" -J "${J}_first_$TAG" -o "$PW/logs/%x_%j.out" \
        "$JOB" "$PW" "$M" "$CLS" first "$TABLE" "$PLAN" "$RECEIPT") || stop "sbatch first"
first=${first%%;*}; [[ $first =~ ^[0-9]+$ ]] || stop "sbatch first printed [$first]"
JOBS+=("$first"); echo "$first" > "$PW/first.jobid" || stop "first.jobid"
echo "first $first (held)"
main=$(sbatch --parsable "${SB[@]}" -q regular -t "$TL" --array="$ARR" --dependency="afterok:$first" --kill-on-invalid-dep=yes \
       -J "${J}_main_$TAG" -o "$PW/logs/%x_%A_%a.out" "$JOB" "$PW" "$M" "$CLS" main "$TABLE" "$PLAN" "$RECEIPT") || stop "sbatch main"
main=${main%%;*}; [[ $main =~ ^[0-9]+$ ]] || stop "sbatch main printed [$main]"
JOBS+=("$main"); echo "$main" > "$PW/main.jobid" || stop "main.jobid"
echo "main $main array $ARR (afterok $first)"
rep=$(sbatch --parsable "${SB[@]}" -q regular -t "$RTL" --array="$ARR" --dependency="aftercorr:$main" --kill-on-invalid-dep=yes \
      -J "${J}_rep_$TAG" -o "$PW/logs/%x_%A_%a.out" "$JOB" "$PW" "$M" "$CLS" repeat "$TABLE" "$PLAN" "$RECEIPT") || stop "sbatch repeat"
rep=${rep%%;*}; [[ $rep =~ ^[0-9]+$ ]] || stop "sbatch repeat printed [$rep]"
JOBS+=("$rep"); echo "$rep" > "$PW/repeat.jobid" || stop "repeat.jobid"
echo "repeat $rep array $ARR (aftercorr $main)"
if [ "$NT" -eq 1 ]; then RANGE=0; else RANGE=0-$((NT - 1)); fi
jobcheck "$first" regular "$FTL" "${J}_first_$TAG"
jobcheck "$main" regular "$TL" "${J}_main_$TAG" "$RANGE" "$CONC"
jobcheck "$rep" regular "$RTL" "${J}_rep_$TAG" "$RANGE" "$CONC"
depcheck() {   # depcheck <job id> <type> <on job id>: the WHOLE Dependency field is that one dependency (reads 1, 2), the same in every record
  local kv dep one=
  records "$1"
  for kv in "${RECS[@]}"; do
    [ "$(grep -o ' Dependency=' <<< "$kv" | wc -l)" -eq 1 ] || stop "job $1 shows not exactly one Dependency field (read 3)"
    [[ $kv =~ \ Dependency=([^ ]*)\  ]] || stop "job $1 shows no Dependency field"
    dep=${BASH_REMATCH[1]}
    [[ $dep =~ ^$2:$3(_\*)?(\((unfulfilled|fulfilled)\))?$ ]] || stop "job $1's dependency is [$dep], not exactly $2:$3"
    [ -z "$one" ] || [ "$dep" = "$one" ] || stop "job $1's records show two dependencies: [$one] and [$dep]"
    one=$dep
  done
}
depcheck "$main" afterok "$first"
depcheck "$rep" aftercorr "$main"
fk=$(scontrol show job "$first") || stop "scontrol show $first"; fk=" ${fk//$'\n'/ } "
[[ $fk == *" JobState=PENDING "* && $fk =~ \ Reason=Job(Held|HeldUser)\  ]] || stop "the first job $first is not held"
scontrol release "$first" || stop "release $first"
sqs=$(squeue -j "$first,$main,$rep" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
# The read-backs below are records. SUBMITTED is published LAST, before DONE (publish): if it cannot reach the
# connection, the jobs are cancelled; once it is out, the submit is complete and nothing cancels (ll5d_login.sh, #1916
# delta read, BLOCKER 1; reads 2 and 3 of this package, r1 #5).
for j in "$first" "$main" "$rep"; do
  scontrol show job "$j" | grep -oE "(JobId|ArrayJobId|ArrayTaskId|ArrayTaskThrottle|JobName|JobState|Reason|Dependency|TimeLimit|Partition|QOS|NumNodes|Account|OverSubscribe|TresPerNode)=[^ ]*" | sort -u | tr '\n' ' '; echo
done
echo "end=$(date -u +%FT%TZ)"
publish "SUBMITTED first=$first main=$main repeat=$rep array=$ARR PW=$PW"
finish
