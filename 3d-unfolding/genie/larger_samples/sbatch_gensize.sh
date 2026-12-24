#!/bin/bash
# Time and memory of small GENIE and NuWro samples (job gensize): one CPU node of m5425, at most 30 minutes.
#   sbatch ... sbatch_gensize.sh <clone> <its commit> <run folder>
# Three samples (GENIE, GENIE with 2p2h, NuWro on hydrocarbon) x two energy slices x LANES processes at once, each with the generator set-up of today's
# samples (3d-unfolding/genie/run_gen5d_supplement.sh, fd/gencmp/receipts/d_card.sh). All events stay in the node's memory and are deleted at the end.
# Kept: table.tsv (one row per process), slices.txt, the logs' last lines. No cross section is calculated or printed.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}
SPLINES=/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/gxspl_CH.xml.gz     # the only input from scratch; copied with O_NOATIME
SHM=/dev/shm
LANES=20
N_GENIE=10000; N_NUWRO=5000      # odd lanes make twice as many: that separates the start-up from the time per event
SEED0=7100000      # not used by any earlier sample; the main run gets others
GEN=$D/3d-unfolding/genie
L=$OUT/log
[ -d "$OUT" ] && [ ! -e "$L" ] || { echo "STOP no $OUT, or $L exists: a run is never continued"; exit 2; }
stop() { echo "STOP $*"; [ ! -d "$L" ] || echo "STOP $*" > "$L/STOP"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID node=$(hostname) commit=$C start=$(date -u +%FT%TZ)"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j %l') || stop "squeue"
[ "$me" = "gensize 30:00" ] || stop "this job is [$me], not gensize with a limit of 30:00"
mkdir "$L" || stop "$L"      # from here on the run has started, and submit_remote.sh refuses a second one
W=$(mktemp -d "$SHM/gensize.XXXXXX") || stop "no folder in memory"
trap '[[ $W == "$SHM"/gensize.* ]] && rm -rf -- "$W"' EXIT
export PYTHONDONTWRITEBYTECODE=1
( source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1; unset PYTHONPATH; python3 -B "$GEN/larger_samples/slice_flux.py" --flux "$D/docs/orchestration/state/v2-5d-20261222/flux-tail-20261223/flux_phi_t.json" --out "$W/flux" ) > "$L/slices.txt" 2>&1 \
  || stop "the flux files; see slices.txt"
mkdir "$W/rows" "$W/g" && cp "$GEN/setup_genie.sh" "$GEN/setup_nuwro.sh" "$W/g/" || stop "the folders in memory"
dd if="$SPLINES" of="$W/g/gxspl_CH.xml.gz" iflag=noatime bs=16M status=none || stop "the cross-section table on scratch"
( cd "$W/g" && sha256sum setup_genie.sh setup_nuwro.sh gxspl_CH.xml.gz ) > "$L/used.sha256" || stop "checksums"

row() {   # row <sample> <slice> <lane> <step> <rc> <time file> <output file> <events asked>: one line of the table
  local t m
  t=$(sed -n 's/^wall //p' "$6"); m=$(sed -n 's/^kib //p' "$6")
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" "${t:-none}" "${m:-none}" "$(stat -c %s "$7" 2>/dev/null || echo none)" "$8" > "$W/rows/$1.$2.$3.$4"
}
timed() { /usr/bin/time -o "$1" -f 'wall %e\nkib %M' "${@:2}"; }

genie() {   # genie <cv|mec> <lo> <hi> <lane> <seed>
  local d=$W/genie_$1.$2.$4 s=$2-$3 list= n=$((N_GENIE * (1 + $4 % 2)))
  [ "$1" = mec ] && list=Default+CCMEC
  mkdir "$d" && cd "$d" || return
  timed gen.time gevgen -n "$n" -e "$2,$3" -p 14 -t '1000060120[0.9225],1000010010[0.0775]' -f "$W/flux/slice_$2_$3.root,flux_numu" \
    --cross-sections "$GENIE_SPLINES" ${list:+--event-generator-list "$list"} --seed "$5" -r "$5" --message-thresholds "$GENIE/config/Messenger_laconic.xml" > gen.log 2>&1
  row "genie_$1" "$s" "$4" generate $? gen.time "gntp.$5.ghep.root" "$n"
  timed flat.time gntpc -i "gntp.$5.ghep.root" -f gst -o flat.root > flat.log 2>&1
  row "genie_$1" "$s" "$4" convert $? flat.time flat.root "$n"
}
nuwro() {   # nuwro <lo> <hi> <lane> <seed>
  local d=$W/nuwro.$1.$3 s=$1-$2 n=$((N_NUWRO * (1 + $3 % 2)))
  mkdir "$d" && cd "$d" || return
  write_card "$4" "$n" "$W/flux/slice_$1_$2.root"
  timed gen.time "$NUWRO_HOME/bin/nuwro" -i params.txt -o nuwro.root > gen.log 2>&1
  row nuwro "$s" "$3" generate $? gen.time nuwro.root "$n"
  timed flat.time root -l -b -q "$GEN/nuwro_to_flat_5d.C(\"nuwro.root\",\"flat.root\")" > flat.log 2>&1
  row nuwro "$s" "$3" convert $? flat.time flat.root "$n"
}
source "$D/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp/receipts/d_card.sh" || stop "d_card.sh"
# Each set-up runs once, before its processes start: 40 of them at once would write the same links.
( export GENIE_COMPAT=$W/compat-genie; source "$W/g/setup_genie.sh" > "$L/genie-setup.log" 2>&1 || exit 1
  for ((i = 0; i < LANES; i++)); do
    genie cv 0 10 $i $((SEED0 + i)) & genie cv 10 50 $i $((SEED0 + 100 + i)) & genie mec 0 10 $i $((SEED0 + 200 + i)) & genie mec 10 50 $i $((SEED0 + 300 + i)) &
  done; wait ) & g=$!
( export GENIE_COMPAT=$W/compat-nuwro; source "$W/g/setup_nuwro.sh" > "$L/nuwro-setup.log" 2>&1 || exit 1
  for ((i = 0; i < LANES; i++)); do nuwro 0.5 10 $i $((SEED0 + 400 + i)) & nuwro 10 50 $i $((SEED0 + 500 + i)) & done; wait ) & n=$!
wait $g; rg=$?; wait $n; rn=$?
{ printf 'sample\tslice_GeV\tlane\tstep\trc\tseconds\tpeak_KiB\tbytes\tevents_asked\n'; cat "$W"/rows/* | LC_ALL=C sort; } > "$L/table.tsv"
for x in genie_cv.0 genie_cv.10 genie_mec.0 genie_mec.10 nuwro.0.5 nuwro.10; do for l in gen flat; do echo "== $x.0 $l.log"; tail -n 15 "$W/$x.0/$l.log"; done; done > "$L/logs-lane0.txt" 2>&1
rows=$(($(wc -l < "$L/table.tsv") - 1)); bad=$(awk -F'\t' 'NR > 1 && $5 != 0' "$L/table.tsv" | wc -l)
echo "set-up rc: genie=$rg nuwro=$rn; rows=$rows of $((LANES * 12)); failed=$bad; memory folder $(du -sm "$W" | cut -f1) MB; end=$(date -u +%FT%TZ)"
[ "$rg$rn" = 00 ] && [ "$rows" -eq $((LANES * 12)) ] && [ "$bad" -eq 0 ] || stop "not every process finished; see table.tsv and logs-lane0.txt"
echo "job=$SLURM_JOB_ID commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE"
