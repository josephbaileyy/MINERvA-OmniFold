#!/bin/bash
#SBATCH --account=m3246
#SBATCH --constraint=cpu
#SBATCH --qos=debug
#SBATCH --nodes=1
#SBATCH --time=00:30:00
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# Fix study step (iv), the T0 cells (STEP4-T0-INTERFACE-SPEC.md §3 W3, §9 Q6; AMENDMENT-1 §A): FD-STAB's job,
# sbatch_fd_stab.sh, with only the lines in tests/fs4_t0_derived.py changed. One unfold per queue row.
#   smoke: the header's debug, 1 node, 0:30. The truth control (ADDENDUM-A1 §2) on truth-control.tsv, then the
#          8 rows of smoke.tsv on 8 lanes. A sixth argument names the pinned F0b closure product the control reads.
#   full:  n = 8 nodes (the GO's --qos=regular --nodes=8 --time=0:45) or the one-node fallback n = 1. Each node
#          runs its own shard-<n>-<k>.tsv (the rows outside the smoke) on 8 lanes, in one srun step, under the
#          bound gate at a per-node cap of CAP_LEFT/n. Refuses without the smoke's DONE and its readout's rc 0.
#          Its sixth and seventh arguments are the GO's QOS and TimeLimit, read back from Slurm before anything runs.
# Both modes refuse unless Slurm's readback shows the mode's QOS and TimeLimit, the per-node cap fits that limit less
# the time already spent and a readout reserve (at start and at T0), and the queue files are fs4_t0_queue.sha256's.
# A readout rc other than 0 fails the job.
# Every task starts only through `estimator_stability_probe.py gate`: the node's node-hours charged so far plus the projected
# remainder of its shard must stay within CAP_LEFT/nodes, and B2 within 2x the control's per-unfold time. A refused gate
# or a failed task exits 255, so xargs starts nothing further; Slurm's --time bounds the charge whatever happens.
# Only a run whose every task (on every node) ended, with no STOP and rc 0, writes its DONE receipt; the full run refuses without the smoke's
# (a failed task, a STOP and a Slurm time-limit kill all leave none).
# Writes only under <OUT>; refuses if this mode's log exists, so a stopped run is not resumed by re-running it: after a
# STOP for a reprice, only an addendum the director binds may continue it (declaration §7). Runs only from a clean deploy at <pin>.
set -o pipefail   # NOT set -u
MODE="${1:?smoke|full}"; D="${2:?deploy}"; PIN="${3:?pin}"; OUT="${4:?out}"; CAP_LEFT="${5:?node-hours left under the cap}"
F0B="$6"   # smoke: the pinned F0b closure product; full: $6 and $7 are the GO's QOS and TimeLimit
[[ $CAP_LEFT =~ ^[0-9]+(\.[0-9]+)?$ ]] && awk -v c="$CAP_LEFT" 'BEGIN { exit !(c > 0) }' || { echo "[stab] refusing: CAP_LEFT $CAP_LEFT is not a positive decimal" >&2; exit 2; }
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
st=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null) || st="(git status failed)"
dirty=$(printf '%s' "$st" | grep -c .)
if [ "$head_sha" != "$PIN" ] || [ "$dirty" -ne 0 ]; then
    echo "[stab] refusing: deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files" >&2; exit 2
fi
case "$MODE" in
    smoke) Q="$OUT/smoke.tsv"; P=8; NODES=1; QOS_WANT=debug; TL_WANT=00:30:00; RESERVE_S=300
          [ -s "$F0B" ] || { echo "[stab] refusing: the smoke needs the F0b closure product as its sixth argument" >&2; exit 2; } ;;
    full)  Q="$OUT/queue.tsv"; P=8; NODES="$SLURM_JOB_NUM_NODES"; QOS_WANT="$6"; TL_WANT="$7"; RESERVE_S=600
           [ "$NODES" = 8 ] || [ "$NODES" = 1 ] || { echo "[stab] refusing: the full run is 8 nodes or the 1-node fallback, not ${NODES:-none}" >&2; exit 2; } ;;
    *)    echo "[stab] refusing: mode $MODE" >&2; exit 2 ;;
esac
[ -s "$Q" ] || { echo "[stab] refusing: no queue $Q" >&2; exit 2; }
[ "$SLURM_JOB_NUM_NODES" = "$NODES" ] || { echo "[stab] refusing: $MODE runs on $NODES nodes, the job has ${SLURM_JOB_NUM_NODES:-none}" >&2; exit 2; }
if [ "$MODE" = full ]; then
    for k in $(seq 0 $((NODES - 1))); do
        [ -s "$OUT/shard-$NODES-$k.tsv" ] || { echo "[stab] refusing: no shard $OUT/shard-$NODES-$k.tsv" >&2; exit 2; }
    done
else
    [ -s "$OUT/truth-control.tsv" ] || { echo "[stab] refusing: no $OUT/truth-control.tsv" >&2; exit 2; }
fi
CAP_NODE=$(awk -v c="$CAP_LEFT" -v n="$NODES" 'BEGIN { print c / n }')
SUMS="$D/nd-unfolding/fs4_t0_queue.sha256"
[ -s "$SUMS" ] && ( cd "$OUT" && sha256sum -c "$SUMS" ) > /dev/null 2>&1 || { echo "[stab] refusing: the queue files in $OUT are not fs4_t0_queue.sha256's" >&2; exit 2; }
JOBINFO=$(scontrol show job "$SLURM_JOB_ID" 2>/dev/null) || { echo "[stab] refusing: no scontrol readback of job ${SLURM_JOB_ID:-none}" >&2; exit 2; }
QOS=$(printf '%s\n' "$JOBINFO" | tr ' ' '\n' | sed -n 's/^QOS=//p')
TL=$(printf '%s\n' "$JOBINFO" | tr ' ' '\n' | sed -n 's/^TimeLimit=//p')
case "$QOS" in "$QOS_WANT"|"$QOS_WANT"_*) ;; *) echo "[stab] refusing: QOS ${QOS:-none}, not $QOS_WANT" >&2; exit 2 ;; esac
[ "$TL" = "$TL_WANT" ] || { echo "[stab] refusing: TimeLimit ${TL:-none}, not $TL_WANT" >&2; exit 2; }
TL_S=$(awk -v t="$TL" 'BEGIN { d = 0; i = index(t, "-"); if (i) { d = substr(t, 1, i - 1); t = substr(t, i + 1) }; if (split(t, a, ":") != 3) exit 1; print d * 86400 + a[1] * 3600 + a[2] * 60 + a[3] }') || { echo "[stab] refusing: TimeLimit $TL is not [D-]HH:MM:SS" >&2; exit 2; }
fits() { awk -v c="$CAP_NODE" -v tl="$TL_S" -v e="$SECONDS" -v r="$RESERVE_S" 'BEGIN { exit !(c * 3600 <= tl - e - r) }'; }
fits || { echo "[stab] refusing: the per-node cap $CAP_NODE node-h does not fit TimeLimit $TL less ${SECONDS} s spent and the ${RESERVE_S} s readout reserve" >&2; exit 2; }
L="$OUT/log-$MODE"
[ ! -e "$L" ] || { echo "[stab] refusing: $L exists" >&2; exit 2; }
if [ "$MODE" = full ]; then  # checked before anything is written, so a refusal leaves no trace
    [ -s "$OUT/log-smoke/DONE" ] && [ ! -e "$OUT/log-smoke/STOP" ] || { echo "[stab] refusing: no DONE receipt from the smoke" >&2; exit 2; }
    n_s=$(grep -vc '^#' "$OUT/smoke.tsv")
    grep -q "\"tasks\": $n_s," "$OUT/log-smoke/DONE" || { echo "[stab] refusing: the smoke's DONE does not count smoke.tsv's $n_s tasks" >&2; exit 2; }
    [ "$(cat "$OUT/log-smoke/READOUT" 2>/dev/null)" = 0 ] || { echo "[stab] refusing: the smoke's readout did not pass (log-smoke/READOUT)" >&2; exit 2; }
    for id in $(grep -v '^#' "$OUT/smoke.tsv" | cut -f1); do
        [ -e "$OUT/log-smoke/node-0/$id.end" ] || { echo "[stab] refusing: smoke task $id never ended" >&2; exit 2; }
    done
fi
mkdir -p "$L/tasks"
source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1
# The environment is the smoke's to establish (FD-STAB §11): it must import what the production unfold imports.
python3 -c "import lightgbm, scipy, numpy" >> "$L/env.log" 2>&1 || { echo "[stab] refusing: the environment lacks lightgbm/scipy" >&2; exit 7; }
python3 -VV >> "$L/env.log" 2>&1
( cd "$D/nd-unfolding" && python3 -c "import s5c_coverage, s1_assemble" ) >> "$L/env.log" 2>&1 || { echo "[stab] refusing: the environment cannot import the bound analyzer's modules" >&2; exit 7; }
NCPU=$(nproc)
for k in $(seq 0 $((NODES - 1))); do
    n=$(srun --nodes=1 --ntasks=1 --cpus-per-task="$NCPU" --cpu-bind=none --exclusive --relative="$k" nproc 2>> "$L/env.log")
    echo "node $k: nproc=$n of $NCPU" >> "$L/env.log"
    [ "$n" = "$NCPU" ] || { echo "[stab] refusing: node $k's step sees $n CPUs, not $NCPU" >&2; exit 7; }
done
if [ "$MODE" = smoke ]; then
    # ADDENDUM-A1 §2: the closure at the NuWro pv-ladder ratio must have F0b row 3's truth definition (C1, C2) before
    # any task runs. Before T0, so its time is charged to the smoke (sacct) and not projected by the gate.
    ( cd "$D" && python3 nd-unfolding/fs4_t0_entry.py --audit-only "$L/truth-control.fs4.json" -- estimator_stability_probe.py truth-control --queue "$OUT/truth-control.tsv" --f0b-product "$F0B" \
        --scratch "$L/truth-control-scratch" --out "$L/truth-control.json" ) > "$L/truth-control.log" 2>&1
    tc=$?
    if [ "$tc" -ne 0 ]; then
        echo "truth control rc=$tc" > "$L/STOP"
        echo "[stab] STOP: the truth control did not pass (rc=$tc); see $L/truth-control.json and .log" >&2; exit 1
    fi
fi
T0=$(python3 -c "import time; print(time.time())")  # the same clock and resolution as the gate's starts and ends
fits || { echo "the per-node cap $CAP_NODE node-h no longer fits TimeLimit $TL at T0 (${SECONDS} s spent, ${RESERVE_S} s reserve)" > "$L/STOP"; echo "[stab] STOP: $(cat "$L/STOP")" >&2; exit 1; }
echo "[stab] mode=$MODE job=$SLURM_JOB_ID host=$(hostname) pin=$PIN nodes=$NODES lanes=$P cap_left=$CAP_LEFT cap_node=$CAP_NODE start=$(date -u +%FT%TZ)"
TIME_BIN="${STAB_TIME_BIN:-/usr/bin/time}"  # GNU time on the cluster; the local smoke test substitutes a stand-in
export D T0 TIME_BIN P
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
    ( cd "$D" && "$TIME_BIN" -v -o "$L/tasks/$id.time" python3 "nd-unfolding/${cols[2]}" "${cols[@]:3}" ) \
        > "$L/tasks/$id.log" 2>&1 || exit 255
    python3 -c "import time; print(time.time())" > "$L/$id.end.tmp" && mv "$L/$id.end.tmp" "$L/$id.end"' _ {}  
EOF
pids=()
for k in $(seq 0 $((NODES - 1))); do
    if [ "$MODE" = smoke ]; then S="$Q"; else S="$OUT/shard-$NODES-$k.tsv"; fi
    mkdir -p "$L/node-$k/tasks"
    srun --nodes=1 --ntasks=1 --cpus-per-task="$NCPU" --cpu-bind=none --exclusive --relative="$k" bash -c "$LANES" _ "$S" "$L/node-$k" "$CAP_NODE" &
    pids+=($!)
done
rc=0; for p in "${pids[@]}"; do wait "$p"; r=$?; [ "$r" -eq 0 ] || rc=$r; done
echo "[stab] queue rc=$rc end=$(date -u +%FT%TZ)"
# Pinned whatever the outcome: a stopped run's products are kept and pinned, though not graded until the probe completes
sums_rc=0; ( cd "$OUT" && find runs -type f -name '*.npz' -print0 | sort -z | xargs -0 sha256sum ) > "$L/SHA256SUMS" || sums_rc=$?
for s in "$L/STOP" "$L"/node-*/STOP; do [ -e "$s" ] && { echo "[stab] STOP: $(cat "$s")" >&2; exit 1; }; done
[ "$rc" -eq 0 ] || { echo "rc=$rc" > "$L/FAILED"; echo "[stab] STOP: a task failed (rc=$rc)" >&2; exit 1; }
[ "$sums_rc" -eq 0 ] || { echo "SHA256SUMS rc=$sums_rc" > "$L/FAILED"; echo "[stab] STOP: the products' SHA256SUMS failed (rc=$sums_rc)" >&2; exit 1; }
# Defensive: with rc 0 and no STOP every task has ended (the gate skips only a task whose end exists). It fires only if
# an end vanished during the run, which is how its test reaches it.
n_q=$(grep -vc '^#' "$Q"); n_end=0
for id in $(grep -v '^#' "$Q" | cut -f1); do
    for f in "$L"/node-*/"$id.end" "$OUT"/log-smoke/node-*/"$id.end"; do [ -e "$f" ] && { n_end=$((n_end + 1)); break; }; done
done
[ "$n_end" -eq "$n_q" ] || { echo "ended=$n_end of $n_q" > "$L/FAILED"; echo "[stab] STOP: $n_end of $n_q tasks ended" >&2; exit 1; }
echo "{\"mode\": \"$MODE\", \"tasks\": $n_q, \"ended\": $n_end, \"rc\": 0, \"job\": \"$SLURM_JOB_ID\"}" > "$L/DONE"
# AMENDMENT-1 §A(3): fs4-readout's manifest and readout (W4, W5) on this mode's products; their rc is READOUT.
R="$OUT/read"; mkdir -p "$R"
if [ "$MODE" = smoke ]; then RMODE=smoke; QARG=(--queue "$OUT/smoke.tsv"); else RMODE=t0; QARG=(); fi
( cd "$D" && python3 nd-unfolding/fs4_manifest.py build --root "$OUT" --products "$OUT/products.tsv" --mode "$MODE" \
    "${QARG[@]}" \
    --repo . --out "$R/fs4-manifest-$MODE.json" && python3 nd-unfolding/fs4_readout.py "$RMODE" \
    --manifest "$R/fs4-manifest-$MODE.json" --repo . --out "$R/fs4-readout-$MODE.json" ) > "$L/readout.log" 2>&1
echo "$?" > "$L/READOUT"
echo "[stab] done; readout rc=$(cat "$L/READOUT")"
[ "$(cat "$L/READOUT")" = 0 ] || exit 1
