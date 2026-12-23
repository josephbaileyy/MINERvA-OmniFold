#!/bin/bash
# The ll5d_b launch package's login step (saul), sent on stdin by connect_ll5d.sh as one of
#   bash -s <M> debug  <rerun|new|validation>                        the debug-QOS smoke (declaration rev 4.6 §6), in a fresh debug PW
#   bash -s <M> submit <rerun|new|validation>   <receipt PATH:SHA> the production arrays; the receipt is the smoke's, at the SAME M
#   bash -s <M> submit <rerun|new|validation>   <receipt PATH:SHA> tasks=K[,K...]   the same, for ONLY those tasks
# tasks= (the director's ruling (A), 2026-12-16: rerun a set's failed tasks in a fresh PW, verified as the class
# verdict's --supplement): 1 to 8 task numbers, strictly increasing, each below the plan's n_tasks; anything else is
# a STOP. Both arrays get exactly that index list at the plan's throttle and the read-back expects exactly it; the
# first job still runs; the reservation gate still charges the WHOLE set's plan (the director, 2026-12-16).
# M is the commit that merges this package (named in the director's GO); the smoke and the submit of a set run at the
# same M, and the submit GO names the smoke's receipt only after its OUT is committed on main (the director,
# 2026-12-09). In order, each refusing with STOP, and every command whose output a gate reads must itself succeed:
#   1. the arguments; ENS_DRY_RUN is not in this shell's environment (sbatch would export it to the job), nor any
#      Slurm input variable (SBATCH_*, SALLOC_*, SRUN_*: sbatch reads them as options, e.g. SBATCH_ARRAY_INX), nor
#      SLURM_JOB_ID (the login never runs inside a job);
#   2. no ensll5d job is queued (either set, either mode); no cov2d job is unended (squeue, sacct);
#   3. the PW, new and named by the UTC second: ensemble-debug-ll5d-<set>-<UTC> (debug; it gets ENS-DEBUG-PW.json)
#      or ensemble-ll5d-<set>-<UTC> (submit), reserved by an exclusive mkdir;
#   4. the deploy: a fresh clone at M, clean, the bound blobs; one detached worktree at the class's producer commit,
#      clean at it;
#   5. the class table, REGENERATED from the clone (make_launch_tables.py at the two pinned commits) and checked
#      against the committed tables/SHA256SUMS: no other bytes are ever used (the table is not committed: README);
#   6. submit only: the PREFLIGHT (run_ll5d_launch.py --pass preflight: the plan bound, every gate, the smoke's
#      receipt); it prints the plan's tasks, limits, concurrency, reservation and scratch need, which steps 7-8 use;
#   7. iris: this submit's reservation (debug: 1 node x TL) is at most half the m3246_g balance;
#      lfs quota: the pscratch headroom holds the need (debug: DEBUG_NEED_KIB; submit: the plan's scratch_need_kib);
#      and the files used plus the inode need stay at or under 90% of the file quota (debug: DEBUG_NEED_INODES;
#      submit: the plan's scratch_need_inodes; 2026-12-12 showquota: inodes 76.8% used, space 88.5%);
#   8. the set's tape references (ll5d_refs.py: hsi get + Python tarfile, never htar), each by size and sha256;
#   9. sbatch of a PRIVATE copy of the job script whose sha256 is the bound one. debug: ONE job, QOS debug, TL at
#      most 30 min, pass debug. submit: the first job HELD, the main array after it (afterok), the repeat array after
#      the main array element by element (aftercorr), every id written at once, every job read back (ONE record each:
#      its name, account, QOS, TimeLimit; the arrays' ArrayTaskId is exactly 0-(tasks-1), or the tasks= list, at the plan's throttle; the
#      smoke and the first job are no array), then the first job released. Then squeue --start into the OUT (a failure
#      is reported, not a STOP: the jobs exist), then the read-backs for the record.
# CANCEL (#1916 read 1, BLOCKER 1): from the first sbatch on, ANY way out but the final exit 0 cancels this run's jobs:
# a STOP, a TERM/INT/HUP (the remote `timeout` TERMs the process group), a SIGPIPE (the log tee or the connection is
# gone), or an exit by any other path (EXIT trap). It cancels by id (JOBS) AND by this mode's job names (an sbatch
# Slurm accepted whose id was lost), each name checked to be this package's (ensll5d*, never another lane's), then
# reads the queue back; the result goes to PW/logs/cancel.txt directly (the tee may be dead) and is "CANCEL FAILED"
# if a scancel failed or a job is still queued.
# Writes only under PW. Reads, besides the deploy: the staged inputs (6: lstat, through the driver's gates) and the
# reference tars on HPSS (8). Not under set -u.
M=$1; MODE=$2; SET=$3; RECEIPT=${4:-}; TASKS=${5:-}
J=ensll5d
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
COMMIT=e77865b43cd7e83240116ea1078e79eaa4c8567a      # the commit whose files the class table is generated from: the LL5D re-pin's member-sets.tsv (README)
PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69    # the class's deploy: M', the KNOWN_ISSUES 113 fix's merge (#2116)
DEBUG_TL=00:30:00; DEBUG_NODE_H=0.5         # rev 4.6 §6: the smoke's time limit is at most 30 min
DEBUG_NEED_KIB=20971520                     # 20 GiB: the deploy, the regenerated table, the set's references
DEBUG_NEED_INODES=10000                     # the sparse deploy (2,253 files+dirs, both checkouts, measured 12-12), the set's references (rerun: 1,657), table, logs: ~4,000, doubled
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=
NAME_RE='^ensll5d(dbg_(rerun|new|validation)|_(rerun|new|validation)_(first|main|repeat))$'   # this package's job names, and only those
cancel_all() {   # idempotent; never stops on its own output (PIPE ignored); nothing once the run is DONE
  [ -n "$CANCELLED" ] || [ -n "$DONE" ] && return 0
  CANCELLED=1
  trap '' PIPE TERM INT HUP
  [ "${#JOBS[@]}" -gt 0 ] || [ "${#NAMES[@]}" -gt 0 ] || return 0
  local rc=0 n left msg
  local q=
  # each command is bounded (20 s), so the whole cleanup ends inside the launcher's kill grace (connect_ll5d.sh -k)
  if [ "${#JOBS[@]}" -gt 0 ]; then timeout 20 scancel "${JOBS[@]}" || rc=1; fi
  for n in "${NAMES[@]}"; do
    [[ $n =~ $NAME_RE ]] || { rc=1; continue; }          # never a name that could reach another lane's job
    timeout 20 scancel -u josephrb -n "$n" || rc=1
  done
  if [ "${#NAMES[@]}" -gt 0 ]; then
    q=$(timeout 20 squeue --all -u josephrb -h -o '%i %j %T' -n "$(IFS=,; echo "${NAMES[*]}")") || { rc=1; q="(squeue failed)"; }
    # CANCELLED and COMPLETING are ending; anything else (or a failed filter) is still queued. The whole readback
    # is reported either way (#1916 delta read, BLOCKER 2)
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
  if [ -n "$DONE" ]; then   # the console may be gone (a dead tee): the cleanup's log keeps it
    msg="AFTER SUBMITTED: ids=[${JOBS[*]}] stay queued (the submit completed); STOP $*"
    [ -n "$CLOG" ] && echo "$(date -u +%FT%TZ) $msg" >> "$CLOG"; echo "$msg"
  fi
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
trap 'stop "signal TERM"' TERM
trap 'stop "signal INT"' INT
trap 'stop "signal HUP"' HUP
# On SIGPIPE the console is gone: output moves to the cleanup's log FIRST, and a plain echo (no $(...)) flushes the
# failed write's buffer there. bash keeps that buffer, and any later $(...) would flush it into its own output, the
# queue readback included (#1916 delta read, BLOCKER 1).
trap 'trap "" PIPE; exec >> "${CLOG:-/dev/null}" 2>&1; echo "SIGPIPE: the console is gone; the rest is here"
      stop "SIGPIPE (the log tee or the connection is gone)"' PIPE
trap '[ -n "$DONE" ] || cancel_all' EXIT
case "$MODE" in
  debug)  [ "$#" -eq 3 ] || { echo "STOP usage: <M> debug <set>"; exit 2; } ;;
  submit) [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [[ $TASKS == tasks=* ]]; } \
            || { echo "STOP usage: <M> submit <set> <receipt PATH:SHA> [tasks=K,...]"; exit 2; }
          if [ "$#" -eq 5 ]; then
            [[ $TASKS =~ ^tasks=(0|[1-9][0-9]{0,3})(,(0|[1-9][0-9]{0,3})){0,7}$ ]] \
              || { echo "STOP $TASKS is not tasks= with 1 to 8 comma-separated task numbers"; exit 2; }
            TASKS=${TASKS#tasks=}; prev=-1
            for k in ${TASKS//,/ }; do
              [ "$k" -gt "$prev" ] || { echo "STOP tasks=$TASKS is not strictly increasing"; exit 2; }
              prev=$k
            done
          fi
          [[ $RECEIPT =~ ^$P/ensemble-debug-ll5d-$SET-[0-9]{8}T[0-9]{6}Z/debug/debug-run\.json:[0-9a-f]{64}$ ]] \
            || { echo "STOP the receipt is not <a debug PW of set $SET>/debug/debug-run.json:<sha256>"; exit 2; } ;;
  *) echo "STOP mode must be debug or submit"; exit 2 ;;
esac
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
case "$SET" in rerun|new|validation) ;; *) echo "STOP set must be rerun, new or validation"; exit 2 ;; esac
[[ $COMMIT =~ ^[0-9a-f]{40}$ && $PRODUCER =~ ^[0-9a-f]{40}$ ]] || { echo "STOP the table commits are not filled"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login environment (sbatch would export it)"; exit 2; }
bad=; for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) bad="$bad $v" ;; esac; done
[ -z "$bad" ] || { echo "STOP Slurm input variables in the login environment:$bad"; exit 2; }
awk -v t="$DEBUG_TL" 'BEGIN{split(t, a, ":"); exit !(a[1]*3600 + a[2]*60 + a[3] <= 1800)}' \
  || { echo "STOP the debug time limit $DEBUG_TL is above 30 min"; exit 2; }
TS=$(date -u +%Y%m%dT%H%M%SZ)
if [ "$MODE" = debug ]; then PW=$P/ensemble-debug-ll5d-$SET-$TS; else PW=$P/ensemble-ll5d-$SET-$TS; fi
DD=$PW/deploy; W=$DD/wrapper
[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE set=$SET PW=$PW"
# --all: without it squeue hides jobs in hidden partitions (the cron xfer partition; fs4 read 4, director D01 12-12)
sq=$(squeue --all --me -h -o '%i %j %T %l %D') || stop "squeue failed"
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
nq=$(awk -v j="$J" 'index($2, j) == 1 {n++} END {print n + 0}' <<< "$sq") || stop "could not count the queued jobs"
[ "$nq" = 0 ] || stop "an $J job is queued or running"
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
mkdir "$PW" || stop "could not reserve $PW (exists?)"
mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"
CLOG=$PW/logs/cancel.txt
# KI 127: the tee ignores TERM. The remote `timeout` TERMs the whole process group; a tee that died with it made the
# login's next write raise SIGPIPE, and on Linux the PIPE trap ran before the deferred TERM trap, so the STOP said
# SIGPIPE. The tee still ends at EOF when the login exits, and still dies on a write to a gone connection (SIGPIPE).
exec > >(trap '' TERM; exec tee -a "$PW/logs/login.log") 2>&1
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE set=$SET pid=$$"
if [ "$MODE" = debug ]; then
  printf '{"schema": "ensemble-debug-pw/1", "package": "ll5d_b", "set": "%s", "M": "%s", "created_utc": "%s"}\n' \
    "$SET" "$M" "$(date -u +%FT%TZ)" > "$PW/ENS-DEBUG-PW.json" || stop "the debug PW marker"
fi
# the SPARSE deploy (the director, 2026-12-12, (d)): a blob-less clone with no checkout, then the committed sparse set
# at M (sparse-paths.txt's patterns, plus every file of sparse-required.txt (the producer's) and of sparse-wrapper.txt
# (the driver's wrapper reads) as an exact path), then the checkout; the producer worktree takes the same set. All three
# lists are BOUND below and compared with the copies used here.
git clone --quiet --filter=blob:none --no-checkout "$URL" "$W" || stop clone
SPARSE=$PW/sparse-set.txt
{ git -C "$W" show "$M:$HERE/sparse-paths.txt" | grep -v '^#' && \
  git -C "$W" show "$M:$HERE/sparse-required.txt" | grep -v '^#' | sed 's#^#/#' && \
  git -C "$W" show "$M:$HERE/sparse-wrapper.txt" | grep -v '^#' | sed 's#^#/#'; } > "$SPARSE" || stop "the sparse set at M"
[ -s "$SPARSE" ] || stop "the sparse set at M is empty"
git -C "$W" sparse-checkout set --no-cone --stdin < "$SPARSE" || stop "sparse-checkout (wrapper)"
git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
# --- BOUND (written by fill_ll5d_pins.py from the files at this commit; its --check fails on any drift)
cat > "$PW/bound.sha256" <<'SUMS'
3652858e4a8a93671631b75a9ed2703adc5604a354fd2583b3ef43ed33fc0a9b  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/ll5d_refs.py
7cd175054f162b405ce1d2dd64bdeef5b96801e556f12bd5467a1b827b4950a4  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/ll5d_step.py
88755da7efdef232e5e4c42208b9abb22cb08b1daad3f955aea3638da7c6355a  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/make_launch_tables.py
9a920854e9f42589cc1baa435eaf9d5789f5b63e7c85f44f35d6b2f7190bb908  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/plan.json
3f48d25789852a5d8b5ed275ef1008ed7401c4396d4e1b80cedd62586e530615  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/run_ll5d_launch.py
f368c7bbb10d90ce82d79767658513610a6351dd6c0649f2fd4bfd87aa40e722  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/sbatch_ll5d.sh
d39005223fa52f19365f0f4b64ce4dc9138cba7bf8f6fca0a46484697cfac0d0  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/sparse-paths.txt
fcaf686cdf82544d1bcaa913e6fb54638da0d6e42c4b8864ff0da5bd2437b414  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/sparse-required.txt
45ab5fb6ef9e6fbd2a31975328265f5339a45c2eeb6924cae7320944390941aa  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/sparse-wrapper.txt
9a49bb540036faa333a983ce12c2b2e0bf9c32206eb259f96db93f7aaa1c6a8e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/tables/SHA256SUMS
47e312ba96c823f95c4269f7f9d2031686496b73c9964d4b2422301b06044e98  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/tables/fix-files.json
7ff3de518ae3db9e736fa81434a8655ae5d2411c07b9c9b78d961de7f310a4c3  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/tables/new-inputs.json
892f754d2825b09608444e99063a5492ea6a3263ec7b6c885e5a5b034d49ca3c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/tables/new-roster.tsv
04cd289e66c4a465b923f37e6ecee140546f818b31618df9158af19a09972392  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/tables/rerun-manifest.tsv
c3a9d969ac3e24e048409f64be5af031873dca636689807d69420bf5b277c5f3  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/pilot_refs.py
108246335f7cbba7cd16bba16d99b41011710e7760daa52b37c208cd5222812c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/run_pilot.py
5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f  nd-unfolding/ensemble/ens_capture.py
5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f  nd-unfolding/ensemble/ens_ll5d_b.py
a9b41ee6d98fccc962c0f0c52a885046fa9a18c2556ea80af87ab0463217eb60  nd-unfolding/ensemble/ens_ll5d_lat.py
4acaf5d7b410a4df1271b1e63ac6b11e212bd2a76f64d9da65b0e727d296ff0b  nd-unfolding/ensemble/ens_pvl_unfold.py
313e8dcdfc43cbfc8f0cd8a3f7ffec37fd4620319d4f73ade4856cb4e392d255  nd-unfolding/ensemble/ens_s5n_pseudo.py
c18af2dea0e80d89bc0d597fa7c3038f6584364f5231b83652374fd96ebac2ee  nd-unfolding/ensemble/ens_s5p_nullexp.py
6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70  nd-unfolding/ensemble/ensemble_common.py
cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6  nd-unfolding/ensemble/ensemble_data.py
29a3abb120d9f38e91b01740f649ab1c4b6b198d1ea617bd377d0d30b1a251f7  nd-unfolding/ensemble/fixval/ens_identity.py
4b5dc7a6f9ab96169ad44c00f3c9c078e1889107fe9a22d73837ebcc99bdf613  nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py
f2613c3f069dccfc36353a69a2bf7f3de4c41468d6265445215a92f3f5766074  nd-unfolding/ensemble/fixval/ens_ll5d_fix.py
0d787a85a56aced284f0dcbf96ee2e5e598ec04f605b7068ddea42063c73f5a8  nd-unfolding/ensemble/fixval/fixval_core.py
5152658a3a9e478affc64e751b37935f9bd4a2dd0b631794ebb110bcc0c3a22c  nd-unfolding/ensemble/overlay_check.py
4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da  nd-unfolding/ess_e/ess_capture.py
f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990  nd-unfolding/evw5d/evw5d.py
ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48  setup_salloc_env.sh
SUMS
# --- end BOUND
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
PROD=$DD/producer-$PRODUCER
{ grep -v '^#' "$W/$HERE/sparse-paths.txt" && grep -v '^#' "$W/$HERE/sparse-required.txt" | sed 's#^#/#' && \
  grep -v '^#' "$W/$HERE/sparse-wrapper.txt" | sed 's#^#/#'; } \
  | cmp -s - "$SPARSE" || stop "the sparse set used is not the bound sparse-paths.txt + sparse-required.txt + sparse-wrapper.txt"
git -C "$W" worktree add --quiet --no-checkout --detach "$PROD" "$PRODUCER" || stop "worktree $PRODUCER"
git -C "$PROD" sparse-checkout set --no-cone --stdin < "$SPARSE" || stop "sparse-checkout (producer)"
git -C "$PROD" reset --quiet --hard "$PRODUCER" || stop "checkout $PRODUCER"
st=$(git -C "$PROD" status --porcelain) || stop "git status $PRODUCER"; h=$(git -C "$PROD" rev-parse HEAD) || stop "git rev-parse $PRODUCER"
echo "producer $PRODUCER porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$PRODUCER" ] || stop "producer $PRODUCER is not clean at its commit"
"$PYL" -I -B "$W/$HERE/make_launch_tables.py" --repo "$W" --commit "$COMMIT" --producer "$PRODUCER" --out "$PW/tables" \
  || stop "the class table's regeneration"
(cd "$PW/tables" && sha256sum -c "$W/$HERE/tables/SHA256SUMS") || stop "the regenerated tables are not tables/SHA256SUMS"
cmp -s "$PW/tables/rerun-manifest.tsv" "$W/$HERE/tables/rerun-manifest.tsv" || stop "the regenerated manifest is not the committed one"
tsha=$(awk '$2 == "ll5d-launch.json" {print $1}' "$W/$HERE/tables/SHA256SUMS")
[[ $tsha =~ ^[0-9a-f]{64}$ ]] || stop "tables/SHA256SUMS names no ll5d-launch.json"
TABLE=$PW/tables/ll5d-launch.json:$tsha
echo "table $TABLE"
if [ "$MODE" = submit ]; then
  psha=$(sha256sum "$W/$HERE/plan.json" | cut -d' ' -f1) || stop "hash the plan"
  PLAN=$W/$HERE/plan.json:$psha
  echo "plan $PLAN"
  pf=$(cd "$PW" && "$PYL" -I -B "$W/$HERE/run_ll5d_launch.py" --pass preflight --set "$SET" --pw "$PW" --wrapper "$W" \
       --producer "$PROD" --refs "$PW/refs" --table "$TABLE" --plan "$PLAN" --debug-receipt "$RECEIPT") || { echo "$pf"; stop "the preflight"; }
  echo "$pf"
  vals=$(printf '%s\n' "$pf" | "$PYL" -I -B -c 'import json, re, sys
d = [json.loads(l) for l in sys.stdin if l.startswith("{\"preflight\"")]
assert len(d) == 1 and d[0]["preflight"] == "PASS", d
d = d[0]
tl = re.compile(r"\d{1,2}:[0-5]\d:[0-5]\d")
assert all(isinstance(d[k], int) and not isinstance(d[k], bool) and d[k] >= 1 for k in ("n_tasks", "array_max_concurrent", "scratch_need_kib", "scratch_need_inodes"))
assert tl.fullmatch(d["time_limit"]) and tl.fullmatch(d["first_time_limit"]) and tl.fullmatch(d["repeat_time_limit"])
assert isinstance(d["reserved_node_h"], (int, float)) and d["reserved_node_h"] > 0
print(d["n_tasks"], d["time_limit"], d["first_time_limit"], d["repeat_time_limit"], d["array_max_concurrent"], d["reserved_node_h"], d["scratch_need_kib"], d["scratch_need_inodes"])') \
    || stop "could not read the preflight's plan values"
  read -r NT TL FTL RTL CONC THIS NEED_KIB NEED_INODES <<< "$vals"
  echo "plan: tasks=$NT tl=$TL first_tl=$FTL repeat_tl=$RTL concurrent=$CONC reserved_node_h=$THIS scratch_need_kib=$NEED_KIB scratch_need_inodes=$NEED_INODES"
  if [ -n "$TASKS" ]; then
    for k in ${TASKS//,/ }; do [ "$k" -lt "$NT" ] || stop "tasks=$TASKS: task $k is not below the plan's $NT tasks"; done
    echo "subset: tasks=$TASKS of the plan's $NT (the reservation gate charges the whole plan, $THIS node-h)"
  fi
else
  TL=$DEBUG_TL; THIS=$DEBUG_NODE_H; NEED_KIB=$DEBUG_NEED_KIB; NEED_INODES=$DEBUG_NEED_INODES
fi
ir=$(iris 2>&1) || stop "iris failed"
row=$(awk '$1 == "m3246_g" {print; exit}' <<< "$ir") || stop "could not read iris's rows"; echo "== iris"; echo "$row"
bal=$(awk 'NF>=5 {printf "%.1f", $5-$4}' <<< "$row") || stop "could not read the m3246_g balance"
[ -n "$bal" ] || stop "could not read the m3246_g balance"
echo "balance_node_h=$bal this=$THIS"
awk -v b="$bal" -v t="$THIS" 'BEGIN{exit !(t <= b/2)}' || stop "this submit's $THIS node-h is above half the balance $bal"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
echo "== lfs quota"; echo "$q"
head=$(awk 'NR==1 && NF>=4 {u=$2; gsub(/\*/,"",u); if ($3 > 0 && u ~ /^[0-9]+$/) print $3-u}' <<< "$q") \
  || stop "could not read the pscratch quota"
[[ $head =~ ^-?[0-9]+$ ]] || stop "could not read the pscratch quota"
[ "$head" -ge "$NEED_KIB" ] || stop "pscratch headroom $head KiB is under $NEED_KIB"
# inodes: files used ($6) and the file quota ($7); fail closed on no quota or an unreadable line
ino=$(awk 'NR==1 && NF>=8 {f=$6; gsub(/\*/,"",f); if ($7 > 0 && f ~ /^[0-9]+$/ && $7 ~ /^[0-9]+$/) print f, $7}' <<< "$q") \
  || stop "could not read the pscratch inode quota"
read -r FILES FQUOTA <<< "$ino"
[[ $FILES =~ ^[0-9]+$ && $FQUOTA =~ ^[0-9]+$ && $NEED_INODES =~ ^[0-9]+$ ]] || stop "could not read the pscratch inode quota"
[ $(( 10 * (FILES + NEED_INODES) )) -le $(( 9 * FQUOTA )) ] \
  || stop "pscratch inodes: $FILES used + $NEED_INODES needed is above 90% of the file quota $FQUOTA"
echo "inodes: used=$FILES need=$NEED_INODES quota=$FQUOTA"
(cd "$PW" && "$PYL" -I -B "$W/$HERE/ll5d_refs.py" --table "$TABLE" --set "$SET" --dest "$PW/refs" --work "$PW/refs-tar") \
  || stop "the tape references"
JOB=$PW/job/sbatch_ll5d.sh
cp "$W/$HERE/sbatch_ll5d.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HERE/sbatch_ll5d.sh" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d' ' -f1)" = "$want" ] || stop "the job script copy is not the bound one"
SB=(-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue)
ids_of() {   # ids_of <index list>: its ids, one per line, from n and a-b tokens only (anything else fails)
  local tok IFS=,
  [ -n "$1" ] || return 1
  for tok in $1; do
    if [[ $tok =~ ^[0-9]+$ ]]; then echo "$((10#$tok))"
    elif [[ $tok =~ ^([0-9]+)-([0-9]+)$ ]] && [ "$((10#${BASH_REMATCH[1]}))" -le "$((10#${BASH_REMATCH[2]}))" ]; then
      seq "$((10#${BASH_REMATCH[1]}))" "$((10#${BASH_REMATCH[2]}))" || return 1
    else return 1; fi
  done
}
jobparts() {   # jobparts <records> <job id> <qos> <time limit> <job name> <index list> <throttle>: Slurm may show a
  # pending SPARSE array as several records at any time (KNOWN_ISSUES 162: 63469035 read back as 320, 364, 751). They
  # pass only as a PARTITION (the director, 2026-12-19): every record a PENDING element of THIS array, with its name,
  # account, QOS, time limit and throttle, and their ArrayTaskIds pairwise disjoint with the requested ids as union
  local recs=$1 rec rv tk tp y ids all="" want got dup k=0 n; shift
  n=$(awk '/^JobId=/ {n++} END {print n + 0}' <<< "$recs") || stop "could not count job $1's records"
  want=$(ids_of "$5") || stop "could not expand the requested index list $5"
  want=$(sort -n <<< "$want")
  while IFS= read -r rec; do
    k=$((k + 1)); rv=" $rec "
    [[ $rv == *" ArrayJobId=$1 "* ]] || stop "a record of job $1 is not an element of array $1"
    [[ $rv == *" JobState=PENDING "* ]] || stop "a record of array $1 is not PENDING"
    [[ $rv == *" TimeLimit=$3 "* ]] || stop "a record of job $1 has another time limit than $3"
    [[ $rv == *" QOS=$2 "* || $rv == *" QOS=gpu_$2 "* ]] || stop "a record of job $1 has another QOS than $2"
    [[ $rv == *" JobName=$4 "* && $rv == *" Account=m3246_g "* ]] || stop "a record of job $1 is not $4 on m3246_g"
    [[ $rv =~ \ ArrayTaskId=([^ ]+)\  ]] || stop "a record of array $1 shows no ArrayTaskId"
    tk=${BASH_REMATCH[1]}; tp=()
    if [[ $tk == *%* ]]; then tp+=("${tk##*%}"); tk=${tk%\%*}; fi
    [[ $rv =~ \ ArrayTaskThrottle=([^ ]+)\  ]] && tp+=("${BASH_REMATCH[1]}")
    [ "${#tp[@]}" -gt 0 ] || stop "a record of array $1 shows no throttle"
    for y in "${tp[@]}"; do [ "$y" = "$6" ] || stop "a record of array $1 has throttle [${tp[*]}], not $6"; done
    ids=$(ids_of "$tk") || stop "array $1's ArrayTaskId [$tk] is not an index list"
    all+="$ids"$'\n'
  done < <(awk '/^JobId=/ {if (r != "") print r; r = $0; next} NF {r = r " " $0} END {if (r != "") print r}' <<< "$recs")
  [ "$k" -ge 1 ] && [ "$k" = "$n" ] || stop "read $k of job $1's $n records"
  dup=$(sort -n <<< "$all" | uniq -d | tr '\n' ' ')
  [ -z "${dup// /}" ] || stop "array $1's records overlap: ids [${dup% }] are shown more than once"
  got=$(sort -nu <<< "$all" | sed '/^$/d')   # unique: disjointness is checked above
  [ "$got" = "$want" ] || stop "array $1's records show ids [$(paste -sd, <<< "$got")], not the requested $5"
  echo "$1: $k records partition $5 (KNOWN_ISSUES 162)"
}
jobcheck() {   # jobcheck <job id> <qos> <time limit> <job name> [<array range> <throttle>]: read back, ONE record
  local sj n kv t
  sj=$(scontrol show job "$1") || stop "scontrol show $1"
  n=$(awk '/^JobId=/ {n++} END {print n + 0}' <<< "$sj") || stop "could not count job $1's records"
  kv=" $(tr '\n' ' ' <<< "$sj") "
  echo "$1 records=$n$(grep -oE ' (JobName|Account|QOS|TimeLimit|ArrayJobId|ArrayTaskId|ArrayTaskThrottle)=[^ ]*' <<< "$kv" | tr -d '\n')"
  # a SPARSE array (its index list has a comma) may show as several records: those go to the partition rule;
  # first, debug and a contiguous array keep ONE record
  if [ "$n" != 1 ] && [ "$#" -eq 6 ] && [[ $5 == *,* ]]; then jobparts "$sj" "$@"; return 0; fi
  [ "$n" = 1 ] || stop "job $1 has $n records, not one (every element must still be pending)"
  [[ $kv == *" TimeLimit=$3 "* ]] || stop "job $1's time limit is not $3"
  [[ $kv == *" QOS=$2 "* || $kv == *" QOS=gpu_$2 "* ]] || stop "job $1's QOS is not $2"
  [[ $kv == *" JobName=$4 "* && $kv == *" Account=m3246_g "* ]] || stop "job $1 is not $4 on m3246_g"
  if [ "$#" -eq 4 ]; then
    [[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop "job $1 is an array"
    return 0
  fi
  [[ $kv =~ \ ArrayTaskId=([^ ]+)\  ]] || stop "array $1 shows no ArrayTaskId"
  t=${BASH_REMATCH[1]}; local th=()
  if [[ $t == *%* ]]; then th+=("${t##*%}"); t=${t%\%*}; fi
  [[ $kv =~ \ ArrayTaskThrottle=([^ ]+)\  ]] && th+=("${BASH_REMATCH[1]}")
  [ "$t" = "$5" ] || stop "array $1's ArrayTaskId is [$t], not $5"
  # a pending array shows its throttle as ArrayTaskId's %N, as ArrayTaskThrottle, or both (#1916 delta read, BLOCKER 4)
  [ "${#th[@]}" -gt 0 ] || stop "array $1 shows no throttle"
  for x in "${th[@]}"; do [ "$x" = "$6" ] || stop "array $1's throttle is [${th[*]}], not $6"; done
}
if [ "$MODE" = debug ]; then NAMES=("${J}dbg_$SET"); else NAMES=("${J}_${SET}_first" "${J}_${SET}_main" "${J}_${SET}_repeat"); fi
for n in "${NAMES[@]}"; do [[ $n =~ $NAME_RE ]] || stop "job name $n is not this package's"; done
if [ "$MODE" = debug ]; then
  dbg=$(sbatch --parsable "${SB[@]}" -q debug -t "$TL" -J "${J}dbg_$SET" -o "$PW/logs/%x_%j.out" \
        "$JOB" "$PW" "$M" "$SET" debug "$TABLE") || stop "sbatch debug"
  dbg=${dbg%%;*}; [[ $dbg =~ ^[0-9]+$ ]] || stop "sbatch debug printed [$dbg]"
  JOBS+=("$dbg"); echo "$dbg" > "$PW/debug.jobid" || stop "debug.jobid"
  jobcheck "$dbg" debug "$TL" "${J}dbg_$SET"
  sqs=$(squeue -j "$dbg" --start -o '%i %T %r %S' 2>&1); sqrc=$?
  echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
  scontrol show job "$dbg" | grep -oE "(JobId|JobName|JobState|Reason|TimeLimit|Partition|QOS|NumNodes|Account|OverSubscribe|TresPerNode)=[^ ]*" | tr '\n' ' '; echo
  echo "SUBMITTED debug=$dbg PW=$PW receipt=$PW/debug/debug-run.json"
  echo "end=$(date -u +%FT%TZ)"
  DONE=1
  exit 0
fi
if [ -n "$TASKS" ]; then IDX=$TASKS; else IDX=0-$((NT - 1)); fi
ARR=$IDX%$CONC
first=$(sbatch --parsable --hold "${SB[@]}" -q regular -t "$FTL" -J "${J}_${SET}_first" -o "$PW/logs/%x_%j.out" \
        "$JOB" "$PW" "$M" "$SET" first "$TABLE" "$PLAN" "$RECEIPT") || stop "sbatch first"
first=${first%%;*}; [[ $first =~ ^[0-9]+$ ]] || stop "sbatch first printed [$first]"
JOBS+=("$first"); echo "$first" > "$PW/first.jobid" || stop "first.jobid"
echo "first $first (held)"
main=$(sbatch --parsable "${SB[@]}" -q regular -t "$TL" --array="$ARR" --dependency="afterok:$first" --kill-on-invalid-dep=yes \
       -J "${J}_${SET}_main" -o "$PW/logs/%x_%A_%a.out" "$JOB" "$PW" "$M" "$SET" main "$TABLE" "$PLAN" "$RECEIPT") || stop "sbatch main"
main=${main%%;*}; [[ $main =~ ^[0-9]+$ ]] || stop "sbatch main printed [$main]"
JOBS+=("$main"); echo "$main" > "$PW/main.jobid" || stop "main.jobid"
echo "main $main array $ARR (afterok $first)"
rep=$(sbatch --parsable "${SB[@]}" -q regular -t "$RTL" --array="$ARR" --dependency="aftercorr:$main" --kill-on-invalid-dep=yes \
      -J "${J}_${SET}_repeat" -o "$PW/logs/%x_%A_%a.out" "$JOB" "$PW" "$M" "$SET" repeat "$TABLE" "$PLAN" "$RECEIPT") || stop "sbatch repeat"
rep=${rep%%;*}; [[ $rep =~ ^[0-9]+$ ]] || stop "sbatch repeat printed [$rep]"
JOBS+=("$rep"); echo "$rep" > "$PW/repeat.jobid" || stop "repeat.jobid"
echo "repeat $rep array $ARR (aftercorr $main)"
if [ -n "$TASKS" ]; then   # scontrol prints a pending array's index list with each consecutive run as a-b
  RANGE=$(awk -v l="$TASKS" 'BEGIN{n=split(l, a, ","); o=""; i=1
    while (i <= n) { j=i; while (j < n && a[j+1] == a[j] + 1) j++
      o=o (o == "" ? "" : ",") (j > i ? a[i] "-" a[j] : a[i]); i=j+1 }
    print o}') || stop "could not form the expected index list of tasks=$TASKS"
elif [ "$NT" -eq 1 ]; then RANGE=0; else RANGE=0-$((NT - 1)); fi
jobcheck "$first" regular "$FTL" "${J}_${SET}_first"
jobcheck "$main" regular "$TL" "${J}_${SET}_main" "$RANGE" "$CONC"
jobcheck "$rep" regular "$RTL" "${J}_${SET}_repeat" "$RANGE" "$CONC"
scontrol release "$first" || stop "release $first"
# the start estimate, into the OUT (the director, 2026-12-09); the jobs exist now, so a failure is reported, not a STOP
sqs=$(squeue -j "$first,$main,$rep" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
# SUBMITTED is printed BEFORE DONE: if it cannot reach the log (SIGPIPE), the jobs are cancelled; once it is out, the
# submit is complete and nothing cancels (#1916 delta read, BLOCKER 1). The read-backs below are records.
echo "SUBMITTED first=$first main=$main repeat=$rep array=$ARR PW=$PW"
DONE=1
for j in "$first" "$main" "$rep"; do
  scontrol show job "$j" | grep -oE "(JobId|ArrayJobId|ArrayTaskId|ArrayTaskThrottle|JobName|JobState|Reason|Dependency|TimeLimit|Partition|QOS|NumNodes|Account|OverSubscribe|TresPerNode)=[^ ]*" | sort -u | tr '\n' ' '; echo
done
echo "end=$(date -u +%FT%TZ)"
