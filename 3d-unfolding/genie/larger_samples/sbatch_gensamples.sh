#!/bin/bash
# The larger GENIE and NuWro samples (job gensamples): one CPU node of m5425. Declaration of the larger generator samples, sections 2 to 4.
#   sbatch ... sbatch_gensamples.sh <clone> <its commit> <run folder>
# plan.tsv (made by plan_pieces.py from the measuring job's table) lists the samples: generator, slice, number of processes, events of each, first seed.
# Each process makes its events, converts them, adds them into the fine bins (fill_sums.py fill) and deletes them; all of it in the node's memory. At the
# end fill_sums.py merge makes one file for each generator and slice. A process that fails is left out and named, never started again; merge refuses a
# slice that lacks more than 2 % of its processes. Kept: the slices' files, table.tsv, the failed processes' last lines. No cross section is printed.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}
# The inputs, copied with O_NOATIME: the cross-section table from its permanent copy (NERSC may delete the one on scratch), the six direction files from scratch.
P=/pscratch/sd/j/josephrb
SPLINES=/global/cfs/cdirs/m3246/josephrb/genie-splines-copy-20261229T084428Z/gxspl_CH.xml.gz
POOLS=$P/measurement-paper/phase1/mp5/run/pool
SHM=/dev/shm
LANES=120                      # as many processes at once as in the measuring job
LIMIT=3:00:00; LAST=9000      # the job's limit; seconds from the start after which no process starts and every running one is stopped
DIRECTIONS=20270105            # seed of the drawn neutrino directions
GEN=$D/3d-unfolding/genie
LS=$GEN/larger_samples
L=$OUT/log
[ -d "$OUT" ] && [ ! -e "$L" ] || { echo "STOP no $OUT, or $L exists: a run is never continued"; exit 2; }
stop() { echo "STOP $*"; [ ! -d "$L" ] || echo "STOP $*" > "$L/STOP"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID node=$(hostname) commit=$C start=$(date -u +%FT%TZ)"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j %l') || stop "squeue"
[ "$me" = "gensamples $LIMIT" ] || stop "this job is [$me], not gensamples with a limit of $LIMIT"
mkdir "$L" "$L/failed" || stop "$L"
W=$(mktemp -d "$SHM/gensamples.XXXXXX") || stop "no folder in memory"
trap '[[ $W == "$SHM"/gensamples.* ]] && rm -rf -- "$W"' EXIT
mkdir "$W/g" "$W/pools" "$W/pieces" "$W/rows" "$W/events" || stop "the folders in memory"
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1

cp "$GEN/setup_genie.sh" "$GEN/setup_nuwro.sh" "$W/g/" || stop "the set-up files"
for f in "$SPLINES" "$POOLS"/pool_b{0..5}.npy; do
  case "$f" in *.npy) t=$W/pools ;; *) t=$W/g ;; esac
  dd if="$f" of="$t/${f##*/}" iflag=noatime bs=16M status=none || stop "the input $f"
done
[ "$(grep -c . "$LS/inputs.sha256")" -eq 7 ] || stop "inputs.sha256 doesn't list all seven inputs"
( cd "$W" && sha256sum -c "$LS/inputs.sha256" ) > "$L/inputs.txt" 2>&1 || stop "an input isn't the listed one; see inputs.txt"

# Two of the generators' libraries need six old system files that the node lacks (as in sbatch_gensize.sh).
OLD_LIBS=/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3
for g in genie nuwro; do
  mkdir "$W/compat-$g" || stop "the folders in memory"
  for f in usr/lib64/libpcreposix.so.0 usr/lib64/libpcreposix.so.0.0.0 lib64/libpcre.so.0 lib64/libpcre.so.0.0.1 usr/lib64/libssl.so.10 usr/lib64/libcrypto.so.10; do
    [ -e "$OLD_LIBS/$f" ] && ln -s "$OLD_LIBS/$f" "$W/compat-$g/" || stop "no $OLD_LIBS/$f"
  done
done
# Each set-up runs once, and its exported variables go into a file that the processes read: genie and nuwro for the events, fill for the analysis.
keep() { declare -px | grep -vE '^declare -x (PWD|OLDPWD|SHLVL)(=|$)' > "$W/env-$1"; }
( export GENIE_COMPAT=$W/compat-genie; source "$W/g/setup_genie.sh" && keep genie ) > "$L/genie-setup.log" 2>&1 || stop "GENIE's set-up"
( export GENIE_COMPAT=$W/compat-nuwro; source "$W/g/setup_nuwro.sh" && [ -e "$GENIE_COMPAT/libxxhash.so.0" ] && keep nuwro ) > "$L/nuwro-setup.log" 2>&1 || stop "NuWro's set-up"
( source "$D/setup_salloc_env.sh"; unset PYTHONPATH; keep fill ) > "$L/fill-setup.log" 2>&1 || stop "the analysis set-up"
FLUX=$D/docs/orchestration/state/v2-5d-20261222/flux-tail-20261223/flux_phi_t.json
( source "$W/env-fill"; python3 -B "$LS/slice_flux.py" --flux "$FLUX" --out "$W/flux" ) > "$L/slices.txt" 2>&1 || stop "the flux files; see slices.txt"
( source "$W/env-fill"; python3 -B "$LS/fill_sums.py" --help ) > "$L/fill-start.txt" 2>&1 || stop "the filling program doesn't start; see fill-start.txt"
source "$D/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp/receipts/d_card.sh" || stop "d_card.sh"

within() {   # within <time file> <command>: never longer than until LAST; time and memory go into the file
  local t=$1 left=$((LAST - SECONDS)); shift
  /usr/bin/time -a -o "$t" -f '%e %M' timeout -k 10 "$((left > 1 ? left : 1))" "$@"
}
events() {   # events <generator> <lo> <hi> <events> <seed>: flat.root in this folder
  local list= rc
  if [ "$1" = nuwro ]; then
    source "$W/env-nuwro"
    write_card "$5" "$4" "$W/flux/slice_$2_$3.root"
    within time "$NUWRO_HOME/bin/nuwro" -i params.txt -o nuwro.root > gen.log 2>&1 || return 3
    within time root -l -b -q "$GEN/nuwro_to_flat_5d.C(\"nuwro.root\",\"flat.root\")" 2>&1 | tail -n 200 > flat.log; rc=${PIPESTATUS[0]}
  else
    source "$W/env-genie"
    [ "$1" != genie_mec ] || list=Default+CCMEC
    within time gevgen -n "$4" -e "$2,$3" -p 14 -t '1000060120[0.9225],1000010010[0.0775]' -f "$W/flux/slice_$2_$3.root,flux_numu" --cross-sections "$GENIE_SPLINES" \
      ${list:+--event-generator-list "$list"} --seed "$5" -r "$5" --message-thresholds "$GENIE/config/Messenger_laconic.xml" 2>&1 | tail -n 200 > gen.log
    [ "${PIPESTATUS[0]}" -eq 0 ] || return 3
    within time gntpc -i "gntp.$5.ghep.root" -f gst -o flat.root 2>&1 | tail -n 200 > flat.log; rc=${PIPESTATUS[0]}
  fi
  [ "$rc" -eq 0 ] && [ -s flat.root ] || return 4
}
piece() {   # piece <generator> <lo> <hi> <number> <events> <seed>: one process from the events to its sums, and one line of the table
  local n=$1.$2-$3.$4 rc=0
  local d=$W/events/$n
  mkdir "$d" && cd "$d" && : > time || return
  if [ "$SECONDS" -ge "$LAST" ]; then rc=5; else
    ( events "$1" "$2" "$3" "$5" "$6" ); rc=$?      # 3: no events made, 4: not converted
    if [ "$rc" -eq 0 ]; then
      ( source "$W/env-fill"; within time python3 -B "$LS/fill_sums.py" fill --generator "$1" --slice "$2" "$3" --piece "$4" --flat flat.root --asked "$5" --pools "$W/pools" --seed "$DIRECTIONS" --out "$W/pieces/$n.npz" ) > fill.log 2>&1 || rc=6
    fi
  fi
  [ "$rc" -eq 0 ] || { rm -f -- "$W/pieces/$n.npz"; tail -n 20 -- *.log > "$L/failed/$n.txt" 2>&1; }
  awk -v OFS='\t' -v n="$n" -v s="$6" -v e="$5" -v rc="$rc" '/^[0-9.]+ [0-9]+$/ {t += $1; if ($2 > m) m = $2} END {print n, s, e, rc, t + 0, m + 0}' time > "$W/rows/$n"
  cd "$W" && [[ $d == "$SHM"/gensamples.*/events/?* ]] && rm -rf -- "$d"
}
mapfile -t PLAN < <(grep -v '^#' "$LS/plan.tsv")
[ "${#PLAN[@]}" -eq 9 ] || stop "plan.tsv has ${#PLAN[@]} lines, not 9"
# The total cross section of GENIE's own table, up to 100 GeV: the same command as for today's samples (run_gen5d_supplement.sh graphs 100).
( source "$W/env-genie"; cd "$W/g" && timeout -k 10 "$LAST" gspl2root -f "$GENIE_SPLINES" -p 14 -t 1000060120,1000010010 -e 100 -o "$W/graphs.root" 2>&1 | tail -n 50; exit "${PIPESTATUS[0]}" ) > "$L/graphs.log" & graphs=$!
all=0
for line in "${PLAN[@]}"; do
  read -r g lo hi pieces n seed <<< "$line"
  for ((k = 0; k < pieces; k++)); do
    while [ "$(jobs -rp | wc -l)" -ge "$LANES" ]; do wait -n; done
    piece "$g" "$lo" "$hi" "$k" "$n" $((seed + k)) &
    all=$((all + 1))
  done
done
wait "$graphs"; rg=$?
wait
{ printf 'process\tseed\tevents\trc\tseconds\tpeak_KiB\n'; cat "$W"/rows/* | LC_ALL=C sort; } > "$L/table.tsv"
echo "processes=$all listed=$(($(wc -l < "$L/table.tsv") - 1)) failed=$(awk -F'\t' 'NR > 1 && $4 != 0' "$L/table.tsv" | wc -l) graphs rc=$rg seconds=$SECONDS"
[ "$rg" -eq 0 ] && [ -s "$W/graphs.root" ] || stop "the cross-section graphs; see graphs.log"
bad=
for line in "${PLAN[@]}"; do
  read -r g lo hi pieces n seed <<< "$line"
  s=$g.$lo-$hi
  ( source "$W/env-fill"; python3 -B "$LS/fill_sums.py" merge --generator "$g" --slice "$lo" "$hi" --planned "$pieces" --flux "$FLUX" --graphs "$W/graphs.root" --out "$OUT/$s.npz" "$W/pieces/$s".*.npz ) > "$L/merge-$s.txt" 2>&1 || bad="$bad $s"
done
cp "$W/graphs.root" "$OUT/graphs.root" || bad="$bad graphs.root"
( cd "$OUT" && sha256sum -- *.npz graphs.root ) > "$L/slices.sha256" || bad="$bad checksums"
[ -z "$bad" ] || stop "not made:$bad"
echo "job=$SLURM_JOB_ID commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE"
