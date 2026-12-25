#!/bin/bash
#SBATCH --account=m3246
#SBATCH --constraint=cpu
#SBATCH --qos=debug
#SBATCH --nodes=8
#SBATCH --time=00:30:00
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# Fix study step (iv), the T1 cells (STEP4-T1-INTERFACE-SPEC.md §6 W-T1d; T1 errata E1, E2): T0's job,
# sbatch_fs4_t0.sh, with only the lines in tests/fs4_t1_derived.py changed. One unfold, or one member prep, per row.
# prep and readout are debug, 0:30; run jobs regular, 0:45 or 1:00 (T1 errata 6, 7). Nodes: the shard files' (up to 8 rows).
#   prep:    the member preps of prep.tsv (S's set reused in place), prep-node-<k>.tsv on node k's 8 lanes, then the
#            serial members compose (fs4_t1_entry.py members) writes members.json; DONE records its sha256.
#   run:     the run job its seventh argument names (0, 1, ... or fallback): job-<K>-node-<k>.tsv on node k's 8 lanes,
#            at most 64 rows; its limit is the eighth argument, 00:45:00 (the default) or 01:00:00. Refuses without
#            prep's DONE and members.json at the sha256 that DONE records.
#            A run job's SHA256SUMS lists its own rows' products (products.tsv); no run job writes READOUT.
#   readout: one node, submitted with --dependency=afterok on every run job of its set (seventh argument: main = run
#            jobs 0, 1, ...; fallback = those and the fallback job). Refuses unless prep's DONE, members.json at its
#            sha256 and every run job's DONE are present and sha-matched (DONE's SHA256SUMS sha256, then every
#            product), with no STOP or FAILED, and T0's manifest and readout (eighth argument: T0's root) at the
#            sha256 the ninth and tenth give. Then the set's list, fs4-readout's T1 manifest and readout run;
#            READOUT holds their rc.
# Every mode refuses unless the job is in the fs4t1_ family, Slurm's readback shows its mode's QOS and limit, the per-node cap
# fits that limit less the time already spent and the mode's reserve (at start and at T0), and the queue files are
# fs4_t1_queue.sha256's. A readout rc other than 0 fails the readout job.
# Serial (the compute-director's ruling): each job is afterok on the one before. Every job first records its id in
# <OUT>/charge/, before any refusal; it then refuses unless the charge sacct measured for every other job recorded
# there plus its own nodes x TimeLimit fits the node-hours step (iv) had left before the root's first job (sixth
# argument, the same for every job under the root). A refusal there is a STOP to the compute-director, not a row trim.
# Each node step is placed by host name and checks its host; no gate opens until every node's step has started
# (a barrier, at most BARRIER_S s); a node whose lanes fail or stop STOPs all (T0 fix, #2011; T1 erratum E4).
# Every task starts only through `estimator_stability_probe.py gate`: the node's node-hours charged so far plus the projected
# remainder of its shard must stay within CAP_LEFT/nodes, and B2 within 2x the control's per-unfold time. A refused gate
# or a failed task exits 255, so xargs starts nothing further; Slurm's --time bounds the charge whatever happens.
# Only a run whose every task (on every node) ended, with no STOP and rc 0, writes its DONE receipt; the run jobs and the readout refuse without prep's
# (a failed task, a STOP and a Slurm time-limit kill all leave none).
# Writes only under <OUT>; refuses if this mode's log exists, so a stopped run is not resumed by re-running it: after a
# STOP for a reprice, only an addendum the director binds may continue it (declaration §7). Runs only from a clean deploy at <pin>.
set -o pipefail   # NOT set -u
MODE="${1:?prep|run|readout}"; D="${2:?deploy}"; PIN="${3:?pin}"; OUT="${4:?out}"; CAP_LEFT="${5:?node-hours left under the cap}"
STEP_LEFT="$6"   # the node-hours step (iv) had left before this root's first job: one value for every job under it
ARG="$7"   # run: the run job (0, 1, ... or fallback), then its TimeLimit (TL_WANT below); readout: its set (main or fallback), then T0's root and
T0OUT="$8"; T0M_SHA="$9"; T0R_SHA="${10}"   # the sha256 of its read/fs4-manifest-full.json and read/fs4-readout-full.json
[[ $STEP_LEFT =~ ^[0-9]+(\.[0-9]+)?$ ]] && awk -v s="$STEP_LEFT" 'BEGIN { exit !(s > 0) }' || { echo "[stab] refusing: STEP_LEFT ${STEP_LEFT:-none} is not a positive decimal" >&2; exit 2; }
[[ $SLURM_JOB_ID =~ ^[0-9]+$ ]] || { echo "[stab] refusing: the job id ${SLURM_JOB_ID:-none} is not a number" >&2; exit 2; }
# The charge ledger: this job is recorded before any refusal, so a job refused at start is charged to the next.
[ -d "$OUT" ] && mkdir -p "$OUT/charge" && : > "$OUT/charge/$SLURM_JOB_ID" || { echo "[stab] refusing: cannot record job $SLURM_JOB_ID in ${OUT:-none}/charge" >&2; exit 2; }
[[ $CAP_LEFT =~ ^[0-9]+(\.[0-9]+)?$ ]] && awk -v c="$CAP_LEFT" 'BEGIN { exit !(c > 0) }' || { echo "[stab] refusing: CAP_LEFT $CAP_LEFT is not a positive decimal" >&2; exit 2; }
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
st=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null) || st="(git status failed)"
dirty=$(printf '%s' "$st" | grep -c .)
if [ "$head_sha" != "$PIN" ] || [ "$dirty" -ne 0 ]; then
    echo "[stab] refusing: deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files" >&2; exit 2
fi
case "$MODE" in
    prep)    SH="prep"; L="$OUT/log-prep"; RESERVE_S=300 ;;
    run)     [[ $ARG =~ ^([0-9]+|fallback)$ ]] || { echo "[stab] refusing: the run job is 0, 1, ... or fallback, not ${ARG:-none}" >&2; exit 2; }
             SH="job-$ARG"; L="$OUT/log-run-$ARG"; RESERVE_S=300 ;;
    readout) [ "$ARG" = main ] || [ "$ARG" = fallback ] || { echo "[stab] refusing: the readout's set is main or fallback, not ${ARG:-none}" >&2; exit 2; }
             SH=""; L="$OUT/log-readout-$ARG"; RESERVE_S=600 ;;
    *)    echo "[stab] refusing: mode $MODE" >&2; exit 2 ;;
esac
P=${T0_LANES-8}; if [ "$MODE" = run ]; then QOS_WANT=regular; TL_WANT="${8:-00:45:00}"; QOS_GPU=gpu_regular; else QOS_WANT=debug; TL_WANT=00:30:00; QOS_GPU=gpu_debug; fi
[ "$MODE" != run ] || [ "$TL_WANT" = 00:45:00 ] || [ "$TL_WANT" = 01:00:00 ] || { echo "[stab] refusing: a run job's TimeLimit is 00:45:00 or 01:00:00, not $TL_WANT" >&2; exit 2; }
[[ $P =~ ^[1-8]$ ]] || { echo "[stab] refusing: T0_LANES [$P] is not an integer from 1 to 8" >&2; exit 2; }
case "$SLURM_JOB_NAME" in fs4t1_*) ;; *) echo "[stab] refusing: the job name ${SLURM_JOB_NAME:-none} is not in the fs4t1_ family" >&2; exit 2 ;; esac
if [ "$MODE" = readout ]; then
    Q="$OUT/run.tsv"; NODES=1
else
    Q="$OUT/$SH.tsv"; NODES=0
    while [ -s "$OUT/$SH-node-$NODES.tsv" ]; do NODES=$((NODES + 1)); done
fi
[ -s "$Q" ] || { echo "[stab] refusing: no queue $Q" >&2; exit 2; }
[ "$SLURM_JOB_NUM_NODES" = "$NODES" ] || { echo "[stab] refusing: $MODE $ARG runs on $NODES nodes, the job has ${SLURM_JOB_NUM_NODES:-none}" >&2; exit 2; }
[ "$MODE" != run ] || [ "$(grep -vc '^#' "$Q")" -le 64 ] || { echo "[stab] refusing: a run job holds at most 64 rows" >&2; exit 2; }
CAP_NODE=$(awk -v c="$CAP_LEFT" -v n="$NODES" 'BEGIN { print c / n }')
SUMS="$D/nd-unfolding/fs4_t1_queue.sha256"
[ -s "$SUMS" ] && ( cd "$OUT" && sha256sum -c "$SUMS" ) > /dev/null 2>&1 || { echo "[stab] refusing: the queue files in $OUT are not fs4_t1_queue.sha256's" >&2; exit 2; }
JOBINFO=$(scontrol show job "$SLURM_JOB_ID" 2>/dev/null) || { echo "[stab] refusing: no scontrol readback of job ${SLURM_JOB_ID:-none}" >&2; exit 2; }
QOS=$(printf '%s\n' "$JOBINFO" | tr ' ' '\n' | sed -n 's/^QOS=//p')
TL=$(printf '%s\n' "$JOBINFO" | tr ' ' '\n' | sed -n 's/^TimeLimit=//p')
case "$QOS" in "$QOS_WANT"|"$QOS_WANT"_*|${QOS_GPU:-"$QOS_WANT"}) ;; *) echo "[stab] refusing: QOS ${QOS:-none}, not $QOS_WANT" >&2; exit 2 ;; esac
[ "$TL" = "$TL_WANT" ] || { echo "[stab] refusing: TimeLimit ${TL:-none}, not $TL_WANT" >&2; exit 2; }
TL_S=$(awk -v t="$TL" 'BEGIN { d = 0; i = index(t, "-"); if (i) { d = substr(t, 1, i - 1); t = substr(t, i + 1) }; if (split(t, a, ":") != 3) exit 1; print d * 86400 + a[1] * 3600 + a[2] * 60 + a[3] }') || { echo "[stab] refusing: TimeLimit $TL is not [D-]HH:MM:SS" >&2; exit 2; }
fits() { awk -v c="$CAP_NODE" -v tl="$TL_S" -v e="$SECONDS" -v r="$RESERVE_S" 'BEGIN { exit !(c * 3600 <= tl - e - r) }'; }
fits || { echo "[stab] refusing: the per-node cap $CAP_NODE node-h does not fit TimeLimit $TL less ${SECONDS} s spent and the ${RESERVE_S} s readout reserve" >&2; exit 2; }
[ ! -e "$L" ] || { echo "[stab] refusing: $L exists" >&2; exit 2; }
if [ "$MODE" != prep ]; then  # checked before anything is written, so a refusal leaves no trace
    [ -s "$OUT/log-prep/DONE" ] && [ ! -e "$OUT/log-prep/STOP" ] && [ ! -e "$OUT/log-prep/FAILED" ] || { echo "[stab] refusing: no DONE receipt from prep" >&2; exit 2; }
    n_s=$(grep -vc '^#' "$OUT/prep.tsv")
    grep -q "\"tasks\": $n_s," "$OUT/log-prep/DONE" || { echo "[stab] refusing: prep's DONE does not count prep.tsv's $n_s tasks" >&2; exit 2; }
    MEMBERS_SHA=$(sed -n 's/.*"members_sha256": "\([0-9a-f]\{64\}\)".*/\1/p' "$OUT/log-prep/DONE")
    [ -n "$MEMBERS_SHA" ] && [ "$(sha256sum "$OUT/members.json" 2>/dev/null | cut -d ' ' -f1)" = "$MEMBERS_SHA" ] || { echo "[stab] refusing: members.json is not at the sha256 prep's DONE records" >&2; exit 2; }
    for id in $(grep -v '^#' "$OUT/prep.tsv" | cut -f1); do
        compgen -G "$OUT/log-prep/node-*/$id.end" > /dev/null || { echo "[stab] refusing: prep task $id never ended" >&2; exit 2; }
    done
fi
if [ "$MODE" = readout ]; then  # E2: every run job of the set ended with its DONE, and its products are unchanged
    grep -q "\"sums_sha256\": \"$(sha256sum "$OUT/log-prep/SHA256SUMS" 2>/dev/null | cut -d ' ' -f1)\"" "$OUT/log-prep/DONE" && ( cd "$OUT" && sha256sum -c log-prep/SHA256SUMS ) > /dev/null 2>&1 || { echo "[stab] refusing: prep's files are not the SHA256SUMS its DONE records" >&2; exit 2; }
    JOBS=""; k=0; while [ -s "$OUT/job-$k.tsv" ]; do JOBS="$JOBS $k"; k=$((k + 1)); done
    [ "$ARG" = fallback ] && JOBS="$JOBS fallback"
    [ -n "$JOBS" ] || { echo "[stab] refusing: no run job" >&2; exit 2; }
    for f in "fs4-manifest-full.json $T0M_SHA" "fs4-readout-full.json $T0R_SHA"; do
        set -- $f; [ -n "$2" ] && [ "$(sha256sum "$T0OUT/read/$1" 2>/dev/null | cut -d ' ' -f1)" = "$2" ] || { echo "[stab] refusing: T0's read/$1 under ${T0OUT:-none} is not at the sha256 ${2:-none}" >&2; exit 2; }
    done
    for K in $JOBS; do
        J="$OUT/log-run-$K"; n_k=$(grep -vc '^#' "$OUT/job-$K.tsv")
        [ -s "$J/DONE" ] || { echo "[stab] refusing: no DONE receipt from run job $K" >&2; exit 2; }
        for s in "$J/STOP" "$J/FAILED" "$J"/node-*/STOP; do [ ! -e "$s" ] || { echo "[stab] refusing: run job $K left $s" >&2; exit 2; }; done
        grep -q "\"tasks\": $n_k," "$J/DONE" && grep -q "\"members_sha256\": \"$MEMBERS_SHA\"" "$J/DONE" || { echo "[stab] refusing: run job $K's DONE does not count its $n_k tasks at members.json's sha256" >&2; exit 2; }
        grep -q "\"sums_sha256\": \"$(sha256sum "$J/SHA256SUMS" 2>/dev/null | cut -d ' ' -f1)\"" "$J/DONE" && ( cd "$OUT" && sha256sum -c "$J/SHA256SUMS" ) > /dev/null 2>&1 || { echo "[stab] refusing: run job $K's products are not the SHA256SUMS its DONE records" >&2; exit 2; }
    done
fi
# Serial charge: sacct's measured ElapsedRaw x NNodes for every other job in the ledger, ended jobs only, read until
# accounting shows it ended (12 reads, 10 s apart). Fails closed: a sacct failure, or no single ended row, refuses.
ENDED='^(COMPLETED|FAILED|TIMEOUT|CANCELLED[^|]*|NODE_FAIL|OUT_OF_MEMORY|PREEMPTED|BOOT_FAIL|DEADLINE)[|][0-9]+[|][0-9]+$'
CHARGED_S=0
for f in "$OUT"/charge/*; do
    id=${f##*/}
    [ "$id" != "$SLURM_JOB_ID" ] || continue
    [[ $id =~ ^[0-9]+$ ]] || { echo "[stab] refusing: $f is not a job id" >&2; exit 2; }
    tries=0
    while :; do
        row=$(sacct -j "$id" -X -n -P -o State,ElapsedRaw,NNodes 2>/dev/null); src=$?
        [ "$src" -eq 0 ] && [[ $row =~ $ENDED ]] && break
        tries=$((tries + 1))
        [ "$tries" -lt 12 ] || { echo "[stab] refusing: sacct gives job $id no single ended row (rc=$src: ${row:-none})" >&2; exit 2; }
        sleep 10
    done
    IFS='|' read -r _ e n <<< "$row"
    CHARGED_S=$((CHARGED_S + 10#$e * 10#$n))
done
awk -v c="$CHARGED_S" -v n="$NODES" -v t="$TL_S" -v s="$STEP_LEFT" 'BEGIN { exit !(c + n * t <= s * 3600) }' || { echo "[stab] refusing: STOP to the compute-director: $CHARGED_S node-s charged + $NODES x $TL is more than the $STEP_LEFT node-h step (iv) had left" >&2; exit 2; }
mkdir -p "$L/tasks"
source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1
echo "lanes: P=$P (T0_LANES ${T0_LANES-unset})" >> "$L/env.log"
grep MemTotal /proc/meminfo >> "$L/env.log" 2>&1 || echo "MemTotal: unreadable" >> "$L/env.log"
# The environment is prep's to establish, as the T0 smoke's (FD-STAB §11): it must import what the production unfold imports.
python3 -c "import lightgbm, scipy, numpy" >> "$L/env.log" 2>&1 || { echo "[stab] refusing: the environment lacks lightgbm/scipy" >&2; exit 7; }
python3 -VV >> "$L/env.log" 2>&1
( cd "$D/nd-unfolding" && python3 -c "import s5c_coverage, s1_assemble" ) >> "$L/env.log" 2>&1 || { echo "[stab] refusing: the environment cannot import the bound analyzer's modules" >&2; exit 7; }
NCPU=$(nproc)
# Node k is the k-th host of the job's own list, and every step names its host (the T0 fix).
HOSTS=($(scontrol show hostnames "$SLURM_JOB_NODELIST" 2>> "$L/env.log"))
[ "${#HOSTS[@]}" = "$NODES" ] || { echo "[stab] refusing: the job's host list has ${#HOSTS[@]} hosts, not $NODES" >&2; exit 7; }
for k in $(seq 0 $((NODES - 1))); do
    hn=$(srun --nodes=1 --ntasks=1 --cpus-per-task="$NCPU" --cpu-bind=none --exclusive --gres=none --nodelist="${HOSTS[$k]}" bash -c 'echo "$(hostname) $(nproc)"' 2>> "$L/env.log")
    echo "node $k: host=${HOSTS[$k]} step='$hn' of $NCPU CPUs" >> "$L/env.log"
    [ "$hn" = "${HOSTS[$k]} $NCPU" ] || { echo "[stab] refusing: node $k's step is '$hn', not '${HOSTS[$k]} $NCPU'" >&2; exit 7; }
done
T0=$(python3 -c "import time; print(time.time())")  # the same clock and resolution as the gate's starts and ends
fits || { echo "the per-node cap $CAP_NODE node-h no longer fits TimeLimit $TL at T0 (${SECONDS} s spent, ${RESERVE_S} s reserve)" > "$L/STOP"; echo "[stab] STOP: $(cat "$L/STOP")" >&2; exit 1; }
echo "[stab] mode=$MODE job=$SLURM_JOB_ID host=$(hostname) pin=$PIN nodes=$NODES lanes=$P cap_left=$CAP_LEFT cap_node=$CAP_NODE start=$(date -u +%FT%TZ)"
if [ "$MODE" = readout ]; then
    # E2 (the compute-director's ruling): fs4-readout's T1 manifest and readout (W-T1e) on the set's products, in this
    # separate job after every run job (afterok); their rc is READOUT. No lanes, no gate: TimeLimit bounds the charge.
    R="$OUT/read"; mkdir -p "$R"
    ( cd "$D" && python3 nd-unfolding/fs4_t1_queue.py list --root "$OUT" --set "$ARG" --out "$R/products-$ARG.tsv" && \
        python3 nd-unfolding/fs4t1_manifest.py build --root "$OUT" --products "$R/products-$ARG.tsv" \
        --members "$OUT/members.json" --t0-manifest "$T0OUT/read/fs4-manifest-full.json" --repo . \
        --out "$R/fs4t1-manifest-$ARG.json" && python3 nd-unfolding/fs4t1_readout.py t1 \
        --manifest "$R/fs4t1-manifest-$ARG.json" --t0-readout "$T0OUT/read/fs4-readout-full.json" --repo . \
        --out "$R/fs4t1-readout-$ARG.json" ) > "$L/readout.log" 2>&1
    echo "$?" > "$L/READOUT"
    echo "[stab] done; readout rc=$(cat "$L/READOUT")"
    [ "$(cat "$L/READOUT")" = 0 ] || exit 1
    exit 0
fi
TIME_BIN="${STAB_TIME_BIN:-/usr/bin/time}"  # GNU time on the cluster; the local smoke test substitutes a stand-in
BARRIER_S="${STAB_BARRIER_S:-120}"  # how long a node step waits for the others; the local test shortens it
export D T0 TIME_BIN P NODES BARRIER_S
# Before its lanes, a node step checks it runs on host k, records its start and host in node-k/STEP, and waits up
# to BARRIER_S s for every node's STEP: a wrong host, a missing step or another node's STOP is its STOP. After its
# lanes, a node whose lanes failed or stopped writes a STOP into every node's log (one already there is kept).
IFS= read -r -d '' STEP_PRE <<'EOF'
k="$4"; host="$5"; me=$(hostname)
[ "$me" = "$host" ] || { echo "{\"reason\": \"node $k's step runs on $me, not $host\"}" > "$2/STOP"; exit 9; }
printf '%s %s\n' "$(python3 -c 'import time; print(time.time())')" "$me" > "$2/STEP.tmp" && mv "$2/STEP.tmp" "$2/STEP"
w=0
while :; do
    up=0
    for d in "$2"/../node-*; do
        [ -e "$d/STOP" ] && { echo "{\"reason\": \"node $k: another node stopped before every step started\"}" > "$2/STOP"; exit 9; }
        [ -s "$d/STEP" ] && up=$((up + 1))
    done
    [ "$up" -ge "$NODES" ] && break
    [ "$w" -ge "$BARRIER_S" ] && { echo "{\"reason\": \"node $k: $up of $NODES node steps started within $BARRIER_S s: a step was not created\"}" > "$2/STOP"; exit 9; }
    sleep 1; w=$((w + 1))
done
EOF
IFS= read -r -d '' STEP_POST <<'EOF'
rc=$?
if [ "$rc" -ne 0 ]; then
    if [ -e "$L/STOP" ]; then why="node $k stopped"; else why="a task failed on node $k"; fi
    for d in "$L"/../node-*; do
        ( set -C; echo "{\"reason\": \"$why (lanes rc=$rc): every node stops\", \"node\": $k}" > "$d/STOP" ) 2> /dev/null
    done
fi
exit "$rc"
EOF
# One node's lanes: the bound pipeline, byte for byte, on the node's shard (Q), log (L) and cap (CAP_LEFT).
IFS= read -r -d '' LANES <<'EOF'
Q="$1"; L="$2"; CAP_LEFT="$3"; export Q L CAP_LEFT; unset SLURM_CPUS_PER_TASK
grep -v '^#' "$Q" | cut -f1 | xargs -P "$P" -I{} bash -c '
    id="$1"
    python3 "$D/nd-unfolding/estimator_stability_probe.py" gate --task "$id" --queue "$Q" --log "$L" --t0 "$T0" \
        --cap "$CAP_LEFT"
    g=$?
    [ "$g" -eq 4 ] && exit 0      # finished in the dry run: its product and timing stand
    [ "$g" -eq 0 ] || exit 255
    cols=(); while IFS= read -r x; do cols+=("$x"); done < <(awk -F "\t" -v id="$id" \
        '"'"'$1 == id { for (i = 1; i <= NF; i++) print $i }'"'"' "$Q")
    [ "${#cols[@]}" -gt 3 ] || exit 255
    ( cd "$D" && "$TIME_BIN" -v -o "$L/tasks/$id.time" python3 nd-unfolding/fs4_row_exit.py "nd-unfolding/${cols[2]}" "${cols[@]:3}" ) \
        > "$L/tasks/$id.log" 2>&1 || exit 255
    python3 -c "import time; print(time.time())" > "$L/$id.end.tmp" && mv "$L/$id.end.tmp" "$L/$id.end"' _ {}  
EOF
pids=()
for k in $(seq 0 $((NODES - 1))); do
    S="$OUT/$SH-node-$k.tsv"
    mkdir -p "$L/node-$k/tasks"
    srun --nodes=1 --ntasks=1 --cpus-per-task="$NCPU" --cpu-bind=none --exclusive --gres=none --nodelist="${HOSTS[$k]}" bash -c "$STEP_PRE$LANES$STEP_POST" _ "$S" "$L/node-$k" "$CAP_NODE" "$k" "${HOSTS[$k]}" &
    pids+=($!)
done
rc=0; for p in "${pids[@]}"; do wait "$p"; r=$?; [ "$r" -eq 0 ] || rc=$r; done
echo "[stab] queue rc=$rc end=$(date -u +%FT%TZ)"
# Pinned whatever the outcome: a stopped run's products are kept and pinned, though not graded until the probe completes
sums_rc=0
if [ "$MODE" = prep ]; then
    ( cd "$OUT" && find sets prep -type f -print0 | sort -z | xargs -0 sha256sum ) > "$L/SHA256SUMS" || sums_rc=$?
else  # this job's own rows' products (products.tsv): every run job writes under the one root
    ( cd "$OUT" && awk -F '\t' 'NR == FNR { if ($1 !~ /^#/) ids[$1]; next } ($5 in ids) { print $6 }' "$Q" products.tsv | sort | xargs sha256sum ) > "$L/SHA256SUMS" || sums_rc=$?
    [ "$(grep -c . "$L/SHA256SUMS")" -eq "$(grep -vc '^#' "$Q")" ] || [ "$sums_rc" -ne 0 ] || sums_rc=1
fi
for s in "$L/STOP" "$L"/node-*/STOP; do [ -e "$s" ] && { echo "[stab] STOP: $(cat "$s")" >&2; exit 1; }; done
[ "$rc" -eq 0 ] || { echo "rc=$rc" > "$L/FAILED"; echo "[stab] STOP: a task failed (rc=$rc)" >&2; exit 1; }
[ "$sums_rc" -eq 0 ] || { echo "SHA256SUMS rc=$sums_rc" > "$L/FAILED"; echo "[stab] STOP: the products' SHA256SUMS failed (rc=$sums_rc)" >&2; exit 1; }
# Defensive: with rc 0 and no STOP every task has ended (the gate skips only a task whose end exists). It fires only if
# an end vanished during the run, which is how its test reaches it.
n_q=$(grep -vc '^#' "$Q"); n_end=0
for id in $(grep -v '^#' "$Q" | cut -f1); do
    for f in "$L"/node-*/"$id.end"; do [ -e "$f" ] && { n_end=$((n_end + 1)); break; }; done
done
[ "$n_end" -eq "$n_q" ] || { echo "ended=$n_end of $n_q" > "$L/FAILED"; echo "[stab] STOP: $n_end of $n_q tasks ended" >&2; exit 1; }
if [ "$MODE" = prep ]; then  # E2 term 1: the serial members compose, from every prep receipt and rows.json
    ( cd "$D" && python3 nd-unfolding/fs4_t1_entry.py members --root "$OUT" --rows "$OUT/rows.json" ) > "$L/members.log" 2>&1
    m=$?
    [ "$m" -eq 0 ] && [ -s "$OUT/members.json" ] || { echo "members rc=$m" > "$L/FAILED"; echo "[stab] STOP: the members compose failed (rc=$m)" >&2; exit 1; }
    MEMBERS_SHA=$(sha256sum "$OUT/members.json" | cut -d ' ' -f1)
fi
SUMS_SHA=$(sha256sum "$L/SHA256SUMS" | cut -d ' ' -f1)
echo "{\"mode\": \"$MODE\", \"tasks\": $n_q, \"ended\": $n_end, \"rc\": 0, \"job\": \"$SLURM_JOB_ID\", \"run\": \"$ARG\", \"members_sha256\": \"$MEMBERS_SHA\", \"sums_sha256\": \"$SUMS_SHA\"}" > "$L/DONE"
echo "[stab] done; $(cat "$L/DONE")"
