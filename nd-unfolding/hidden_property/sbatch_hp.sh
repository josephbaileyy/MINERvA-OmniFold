#!/bin/bash
#SBATCH --account=m5425
#SBATCH --job-name=hidden_count
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --mem=0
#SBATCH --time=01:30:00
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
#SBATCH --output=hp-%j.log
#SBATCH --error=hp-%j.log
# sbatch sbatch_hp.sh /absolute/deploy <full commit> /absolute/output
# The hidden-property test's one job: the inputs into the node's memory, NuWro's particles with NuWro's own ROOT, then the five
# counts side by side. The output directory holds the director's fence.txt before submission. Runs only on the director's go.
# On screen and in the logs: names, seconds, memory, pass or refusal. The counts are only in <output>/tables.
# The NuWro environment, its shim and the rule "the log and the output decide, not root's exit code" are order 3's.
set -eo pipefail
umask 077
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
MC=/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3
SSL_SHA=09014658ec1cf8732017a140682980df6c1b864000d03785d0190b9c159e36b8
CRYPTO_SHA=e2d490bd55499035af622d53386ea8a45601f4d62747a495a2e657df6ca73c1b
SHM=/dev/shm

refuse() { echo "[hp] refusing: $*" >&2; exit 2; }
[[ $# -eq 3 ]] || refuse "expected deploy, pin and output"
deploy=$1; pin=$2; out=$3
[[ $deploy = /* && $out = /* ]] || refuse "deploy and output must be absolute"
[[ ${SLURM_JOB_ID:-} =~ ^[0-9]+$ ]] || refuse "not inside a Slurm job"
[[ ${SLURM_JOB_NAME:-} = hidden_count ]] || refuse "job name must be hidden_count"
head_sha=$(git -C "$deploy" rev-parse HEAD) || refuse "cannot read deploy HEAD"
dirty=$(git -C "$deploy" status --porcelain --untracked-files=normal) || refuse "cannot check deploy status"
[[ $head_sha = "$pin" && -z $dirty ]] || refuse "deploy must be clean at the pinned commit"
hp=$deploy/nd-unfolding/hidden_property

grep -q '[^[:space:]]' "$out/fence.txt" 2>/dev/null || refuse "no $out/fence.txt naming the fenced job-name prefixes"
jobs=$(squeue -h -u "${USER:-josephrb}" -o '%j|%T|%i') || refuse "cannot check the Slurm queue"
while IFS= read -r prefix || [[ -n $prefix ]]; do
    [[ $prefix =~ [^[:space:]] ]] || continue
    hit=$(awk -F'|' -v p="$prefix" 'index($1, p) == 1' <<< "$jobs")
    [[ -z $hit ]] || refuse "fenced jobs ($prefix*) are queued or running: $hit"
done < "$out/fence.txt"
hit=$(awk -F'|' -v me="$SLURM_JOB_ID" '$1 == "hidden_count" && $3 != me' <<< "$jobs")
[[ -z $hit ]] || refuse "another hidden_count job is queued or running: $hit"

log=$out/log-hidden_count
[[ ! -e $out/tables ]] && mkdir -- "$log" || refuse "the job has already started in $out"
mem=$SHM/hidden-$SLURM_JOB_ID
watch=
finish() {
    local rc=$?
    trap - EXIT
    trap '' INT TERM
    [[ -z $watch ]] || kill "$watch" 2>/dev/null || true
    if ! (cd "$out" && shopt -s nullglob && t=(tables/*.npz) && { ((${#t[@]} == 0)) || sha256sum -- "${t[@]}"; }) > "$log/SHA256SUMS"; then
        echo "[hp] could not checksum the tables" >&2
        rc=1
    fi
    if ((rc == 0)); then echo "job=$SLURM_JOB_ID pin=$pin controls passed" > "$log/DONE"; else echo "job=$SLURM_JOB_ID pin=$pin rc=$rc" > "$log/STOP"; fi
    rm -rf -- "$SHM/hidden-$SLURM_JOB_ID"
    echo "[hp] end rc=$rc $(date -u +%FT%TZ)"
    exit "$rc"
}
mkdir -- "$mem" || { echo "rc=2: $mem" > "$log/STOP"; refuse "$mem"; }
trap finish EXIT
# The first signal ends the job; every later one is ignored, here and in what finish starts, so that nothing cuts the clean-up off.
trap 'trap "" INT TERM; exit 130' INT
trap 'trap "" INT TERM; exit 143' TERM
mkdir -- "$out/tables" "$mem/tmp" "$mem/compat" "$mem/nuwro" "$mem/particles"
export TMPDIR=$mem/tmp
echo "[hp] host=$(hostname) start $(date -u +%FT%TZ)"
while :; do echo "$(date -u +%T) $(awk '/^(MemAvailable|Shmem):/ {printf "%s %.1f GB  ", $1, $2 / 1e6}' /proc/meminfo)"; sleep 15; done > "$log/memory.log" 2>&1 &
watch=$!

py() {   # py NAME PROGRAM ARGUMENTS: one program in the environment that made the closure truths, with its own log
    local name=$1 t0=$SECONDS rc=0
    shift
    (
        hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "no conda environment"; exit 3; }
        unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
        export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8
        [[ $(python3 -I -c 'import sys; print(sys.prefix)') = "$ENVP" ]] || { echo "python3 isn't $ENVP's"; exit 3; }
        cd "$hp" && exec python3 -B "$@"
    ) > "$log/$name.log" 2>&1 || rc=$?
    echo "[hp] $name rc=$rc seconds=$((SECONDS - t0)): $(tail -n 1 "$log/$name.log" | cut -c1-300)"
    return "$rc"
}
shim() {   # shim NAME TARGET [SHA256]
    [[ -z ${3:-} || $(sha256sum < "$2" | cut -c1-64) = "$3" ]] || { echo "[hp] shim $2 is another file"; return 1; }
    ln -s -- "$2" "$mem/compat/$1"
}
particles() {   # particles N: NuWro's file N in the form of GENIE's tree
    local o=$mem/particles/nuwro_particles_p$1.root l=$log/particles_p$1.log g=0
    root -n -l -b -q "$hp/nuwro_particles.C(\"$mem/in/nuwro_raw/nuwro_p$1.root\",\"$o\")" > "$l" 2>&1 || { echo "[hp] root failed on file $1"; return 1; }
    grep -q -E 'Failed to call|cannot open shared object|Failed to load library|unresolved while linking|^refusing' "$l" || g=$?
    [[ $g = 1 && -s $o ]] && grep -q '^nuwro_particles: wrote ' "$l" || { echo "[hp] root did not write file $1 (see its log)"; return 1; }
}
nuwro() {   # in a subshell: setup_nuwro.sh changes the whole environment
    local i p pids=() bad=0
    export GENIE_COMPAT=$mem/compat
    set +e
    source "$mem/nuwro/setup_nuwro.sh" > "$log/setup_nuwro.log" 2>&1 || { echo "[hp] setup_nuwro.sh failed"; return 1; }
    command -v root > /dev/null || { echo "[hp] no root after setup_nuwro.sh"; return 1; }
    for i in 1 2 3 4 5 6 7 8; do particles "$i" & pids+=($!); done
    for p in "${pids[@]}"; do wait "$p" || bad=1; done
    return "$bad"
}

py inputs hp_inputs.py --to "$mem/in"

shim libssl.so.10 "$MC/usr/lib64/libssl.so.1.0.1e" "$SSL_SHA"
shim libcrypto.so.10 "$MC/usr/lib64/libcrypto.so.1.0.1e" "$CRYPTO_SHA"
for l in usr/lib64/libpcreposix.so.0 usr/lib64/libpcreposix.so.0.0.0 lib64/libpcre.so.0 lib64/libpcre.so.0.0.1; do
    [[ ! -e $MC/$l ]] || shim "${l##*/}" "$MC/$l"
done
cp -- "$deploy/3d-unfolding/genie/setup_nuwro.sh" "$mem/nuwro/setup_nuwro.sh"

# A failure in NuWro's step or in one count doesn't stop the others: their tables stay, and the job ends with STOP.
bad=0
t0=$SECONDS
if (nuwro); then
    sha256sum -- "$mem"/particles/nuwro_particles_p[1-8].root > "$mem/in/nuwro.list"
    echo "[hp] particles rc=0 seconds=$((SECONDS - t0))"
else
    echo "[hp] particles: failed"
    bad=1
fi
pids=()
py sim hp_sim.py --event "$mem/in/sim/event.npz" --particles "$mem/in/sim/particles.npz" \
    --definition "$deploy/nd-unfolding/pv-ladder/readouts/h2_definition.json" --out "$out/tables/sim.npz" & pids+=($!)
for g in genie_cv genie_mec gibuu; do
    py "$g" hp_gen.py --generator "$g" --files "$mem/in/$g.list" --out "$out/tables/$g.npz" & pids+=($!)
done
if ((bad == 0)); then
    py nuwro hp_gen.py --generator nuwro --files "$mem/in/nuwro.list" --flat "$mem/in/nuwro_flat.list" --out "$out/tables/nuwro.npz" & pids+=($!)
fi
for p in "${pids[@]}"; do wait "$p" || bad=1; done
exit "$bad"
