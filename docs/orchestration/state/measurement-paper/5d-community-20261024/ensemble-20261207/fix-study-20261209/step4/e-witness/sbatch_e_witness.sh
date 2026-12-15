#!/usr/bin/env -S -u BASH_ENV -u ENV /bin/bash --noprofile --norc
#SBATCH --account=m3246_g
#SBATCH --constraint=gpu
#SBATCH --qos=gpu_debug
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --time=0:30:00
#SBATCH --job-name=ew_witness
#SBATCH --export=NIL
#SBATCH --output=/pscratch/sd/j/josephrb/e-witness-20261215-stage/slurm-%j.out
#SBATCH --error=/pscratch/sd/j/josephrb/e-witness-20261215-stage/slurm-%j.err
# E, the node-class witness (STEP4-T1-INTERFACE-SPEC-ERRATUM-3.md, "The node-class witness"; LR's rulings of 2026-12-15).
# One gpu_debug node, three rows as 3 of 4 lanes at 32 threads, in ONE srun step with --gres=none and --cpu-bind=none
# (erratum 3's classes 1-4 on the parent sbatch_fs4_t0.sh's lane step). Each row runs from ITS reference's deploy, as
# its reference runner ran it: the deploy's setup_salloc_env.sh sourced, then ( cd <deploy> && python3 <script> <argv> ).
#
#   sbatch sbatch_e_witness.sh <M deploy> <M>
#
# <M deploy> is a clean checkout at M (the commit carrying this package and the bound compare); it is the only tree on
# the compare's sys.path. The witness root W and the stage are fixed below; W must not exist (the job creates it).
# Order (LR): guards -> W created -> pre (deploys, references, code identity, root leaves, edges) -> node record ->
# the three rows -> compare (fs4t1_manifest.compare_witness, unchanged) -> SHA256SUMS -> status.
# Exit codes: 0 EQUAL (3 of 3), 2 usage/guard, 3 a pre-step STOP, 4 a row failed, 5 DIFFERENT, 6 a compare STOP.
# Local tests run outside Slurm with EW_LOCAL_TEST=1; they may name other paths, never under /pscratch or /global.
set -o pipefail
W_DECLARED=/pscratch/sd/j/josephrb/e-witness-20261215
STAGE_DECLARED=/pscratch/sd/j/josephrb/e-witness-20261215-stage
PY_DECLARED=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3   # setup_salloc_env.sh's ROOT628 python
PKG_REL=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/e-witness
LANES_N=4                 # erratum 3 class 3: P=4 per GPU node; the witness uses 3 of them
THREADS=32

stop() { local rc=$1; shift; echo "[ew] STOP: $*" >&2; [ -n "${W:-}" ] && [ -d "$W" ] && printf '{"stop": %s, "rc": %s}\n' \
    "$(printf '%s' "$*" | "$PY" -c 'import json,sys; print(json.dumps(sys.stdin.read()))' 2>/dev/null || echo '"?"')" "$rc" \
    > "$W/status.json"; exit "$rc"; }

# --- the environment: re-execute once under env -i with only named variables (the parent's code 4-6) ---
if [ "${EW_REEXEC:-}" != 1 ]; then
    keep=(EW_REEXEC=1 HOME=/global/homes/j/josephrb PATH=/usr/bin:/bin LC_ALL=C PYTHONDONTWRITEBYTECODE=1
          PYTHONNOUSERSITE=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null)
    for v in $(compgen -e); do case "$v" in SLURM_*) keep+=("$v=${!v}") ;; esac; done
    if [ -z "${SLURM_JOB_ID:-}" ] && [ "${EW_LOCAL_TEST:-}" = 1 ]; then
        keep=(EW_REEXEC=1 "HOME=$HOME" "PATH=$PATH" LC_ALL=C PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1
              GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null EW_LOCAL_TEST=1)
        for v in $(compgen -e); do case "$v" in EW_T_*) keep+=("$v=${!v}") ;; esac; done
    fi
    exec /usr/bin/env -i "${keep[@]}" /bin/bash --noprofile --norc "$0" "$@"
fi

DM="${1:-}"; M="${2:-}"
[ $# -eq 2 ] && [ -n "$DM" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "usage: sbatch_e_witness.sh <M deploy> <M>" >&2; exit 2; }
if [ -n "${SLURM_JOB_ID:-}" ]; then
    [ -z "${EW_LOCAL_TEST:-}" ] || { echo "[ew] STOP: EW_LOCAL_TEST inside Slurm" >&2; exit 2; }
    JOB=$SLURM_JOB_ID; W=$W_DECLARED; STAGE=$STAGE_DECLARED; PY=$PY_DECLARED
    [ "${SLURM_JOB_NUM_NODES:-}" = 1 ] || { echo "[ew] STOP: not one node" >&2; exit 2; }
    [ "${SLURM_JOB_NAME:-}" = ew_witness ] || { echo "[ew] STOP: job name ${SLURM_JOB_NAME:-}" >&2; exit 2; }
    info=$(scontrol show job "$JOB" 2>/dev/null) || { echo "[ew] STOP: scontrol" >&2; exit 2; }
    q=$(printf '%s\n' "$info" | grep -o 'QOS=[^ ]*' | head -1); t=$(printf '%s\n' "$info" | grep -o 'TimeLimit=[^ ]*' | head -1)
    [[ "$q" = QOS=gpu_debug || "$q" =~ ^QOS=gpu_debug_ ]] || { echo "[ew] STOP: $q is not gpu_debug" >&2; exit 2; }
    [ "$t" = TimeLimit=00:30:00 ] || { echo "[ew] STOP: $t is not 00:30:00" >&2; exit 2; }
    SRUN=(srun --nodes=1 --ntasks=1 --cpus-per-task="$((LANES_N * THREADS))" --cpu-bind=none --exclusive --gres=none)
else
    [ "${EW_LOCAL_TEST:-}" = 1 ] || { echo "[ew] STOP: outside Slurm without EW_LOCAL_TEST" >&2; exit 2; }
    JOB=local$$; W=${EW_T_W:?}; STAGE=${EW_T_STAGE:?}; PY=${EW_T_PY:?}
    case "$W$STAGE" in */pscratch/*|*/global/*) echo "[ew] STOP: a local test names a cluster path" >&2; exit 2 ;; esac
    SRUN=(env)
    # a srun step exports SLURM_CPUS_PER_TASK; a local test sets it here so the lane's unset is tested
    [ -n "${EW_T_CPT:-}" ] && export SLURM_CPUS_PER_TASK=$EW_T_CPT
fi
[ -d "$STAGE" ] && [ ! -L "$STAGE" ] || { echo "[ew] STOP: no stage $STAGE" >&2; exit 2; }
[ ! -e "$W" ] || { echo "[ew] STOP: $W exists (a fresh root only)" >&2; exit 2; }
[ -x "$PY" ] || { echo "[ew] STOP: no python $PY" >&2; exit 2; }
# the M deploy: at M, clean, holding this package (read without refreshing its index)
[ -d "$DM" ] && [ ! -L "$DM" ] || { echo "[ew] STOP: no M deploy $DM" >&2; exit 2; }
h=$(git -C "$DM" -c core.fsmonitor=false rev-parse HEAD 2>/dev/null) && [ "$h" = "$M" ] || { echo "[ew] STOP: $DM is at ${h:-?}, not M" >&2; exit 2; }
st=$(git -C "$DM" -c core.fsmonitor=false --no-optional-locks status --porcelain 2>/dev/null) && [ -z "$st" ] || { echo "[ew] STOP: $DM is not clean" >&2; exit 2; }
PINS="$DM/$PKG_REL/pins.json"; EW="$DM/$PKG_REL/e_witness.py"
[ -f "$PINS" ] && [ -f "$EW" ] || { echo "[ew] STOP: the package is not in $DM" >&2; exit 2; }
D0=$(env -u PYTHONPATH "$PY" -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["t0"]["deploy"])' "$PINS") || { echo "[ew] STOP: pins" >&2; exit 2; }
D1=$(env -u PYTHONPATH "$PY" -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["e1"]["deploy"])' "$PINS") || { echo "[ew] STOP: pins" >&2; exit 2; }
[ -n "${EW_T_D0:-}" ] && [ "${EW_LOCAL_TEST:-}" = 1 ] && D0=$EW_T_D0
[ -n "${EW_T_D1:-}" ] && [ "${EW_LOCAL_TEST:-}" = 1 ] && D1=$EW_T_D1

umask 022
mkdir "$W" || { echo "[ew] STOP: mkdir $W" >&2; exit 2; }
mkdir "$W/logs" "$W/argv" || stop 2 "mkdir logs"
echo "[ew] job=$JOB host=$(hostname) M=$M W=$W D0=$D0 D1=$D1 start=$(date -u +%FT%TZ)"
printf '{"stop": "the job did not finish (time limit or interruption)", "rc": null}\n' > "$W/status.json"
PYC=(env -u PYTHONPATH -u PYTHONHOME -u PYTHONSTARTUP -u PYTHONUSERBASE "$PY" -I -B)

# --- pre: LR's order, one process, only the M checkout's nd-unfolding on sys.path ---
"${PYC[@]}" "$EW" pre --nd "$DM/nd-unfolding" --pins "$PINS" --deploy-t0 "$D0" --deploy-e1 "$D1" \
    --record "$W/pre.json" > "$W/logs/pre.log" 2>&1 || stop 3 "pre-step: $(tail -1 "$W/logs/pre.log")"

# --- the node record (erratum 3: lscpu, nproc, lightgbm/numpy/BLAS), in the lane step's allocation ---
"${SRUN[@]}" bash -c 'lscpu | grep -E "^Model name"; echo "nproc=$(nproc)"' > "$W/node.txt" 2>&1 || stop 2 "node record"
NCPU=$(sed -n 's/^nproc=//p' "$W/node.txt")
[ "$NCPU" -ge "$((LANES_N * THREADS))" ] 2>/dev/null || [ "${EW_LOCAL_TEST:-}" = 1 ] || stop 2 "nproc $NCPU < $((LANES_N * THREADS))"
for d in "$D0" "$D1"; do
    ( source "$d/setup_salloc_env.sh" >/dev/null 2>&1; echo "== $d"; python3 -VV
      python3 -c 'import lightgbm, numpy; print("lightgbm", lightgbm.__version__); print("numpy", numpy.__version__); numpy.show_config()' ) \
      >> "$W/node.txt" 2>&1 || stop 2 "the environment record for $d"
done

# --- the rows: argv from the pins (only the output moved under W), each from its own deploy ---
rows=(E1_- fs4_T0B0_C3_s800008 fs4_T0B0_B_closure_nuwro)
for r in "${rows[@]}"; do
    "${PYC[@]}" "$EW" argv --pins "$PINS" --row "$r" --witness "$W" --shm "/dev/shm/ew-$JOB" > "$W/argv/$r.argv0" \
        || stop 2 "argv for $r"
done
# The parent's lanes unset SLURM_CPUS_PER_TASK (sbatch_fs4_t0.sh at ce85acbe, :106): s5n_pseudo's --threads defaults to
# it, else 32, and the C3 row gives no --threads. Without the unset this step's 128 would reach the row and its meta.
LANE='r=$1; d=$2; W=$3; unset SLURM_CPUS_PER_TASK
mapfile -d "" -t argv < "$W/argv/$r.argv0"
( source "$d/setup_salloc_env.sh" > "$W/logs/$r.env.log" 2>&1; mkdir -p "/dev/shm/ew-$4"
  cd "$d" && /usr/bin/time -v -o "$W/logs/$r.time" python3 "${argv[@]}" ) > "$W/logs/$r.log" 2>&1
echo $? > "$W/logs/$r.rc"'
ALL='W=$1; JOB=$2; D0=$3; D1=$4; L=$5
bash -c "$L" _ E1_- "$D1" "$W" "$JOB" &
bash -c "$L" _ fs4_T0B0_C3_s800008 "$D0" "$W" "$JOB" &
bash -c "$L" _ fs4_T0B0_B_closure_nuwro "$D0" "$W" "$JOB" &
wait; rm -rf "/dev/shm/ew-$JOB"'
"${SRUN[@]}" bash -c "$ALL" _ "$W" "$JOB" "$D0" "$D1" "$LANE" || stop 4 "the lane step exited non-zero"
for r in "${rows[@]}"; do
    [ "$(cat "$W/logs/$r.rc" 2>/dev/null)" = 0 ] || stop 4 "row $r exited $(cat "$W/logs/$r.rc" 2>/dev/null || echo '?')"
done

# --- compare: the bound one, unchanged, from the M checkout only ---
"${PYC[@]}" "$EW" compare --nd "$DM/nd-unfolding" --pins "$PINS" --witness "$W" --record "$W/compare.json" \
    > "$W/logs/compare.log" 2>&1
crc=$?
( cd "$W" && find . -type f ! -name SHA256SUMS ! -name status.json -print0 | sort -z | xargs -0 sha256sum ) > "$W/SHA256SUMS"
case "$crc" in
    0) printf '{"result": "EQUAL", "rows": 3, "job": "%s", "M": "%s", "rc": 0}\n' "$JOB" "$M" > "$W/status.json"
       echo "[ew] EQUAL: 3 of 3 bit-equal end=$(date -u +%FT%TZ)"; exit 0 ;;
    4) printf '{"result": "DIFFERENT", "job": "%s", "M": "%s", "rc": 5}\n' "$JOB" "$M" > "$W/status.json"
       echo "[ew] DIFFERENT: see compare.json"; exit 5 ;;
    *) stop 6 "compare: $(tail -1 "$W/logs/compare.log")" ;;
esac
