#!/bin/bash
# The two pion variations of GENIE at 139.57 MeV (job pionfsi): one CPU node of m5425, at most 30 minutes.
#   sbatch ... sbatch_pionfsi.sh <clone> <its commit> <run folder>
# LANES processes side by side. Each makes N events with version 2's flux and today's generator set-up, reweights them with GENIE's grwght1p for FrInel_pi and
# FrAbs_pi at -1, 0 and +1 sigma, and leaves its sums per E_avail bin (pion_sums.py). All events stay in the node's memory and are deleted at the end.
# Kept: sums.jsonl (one line per process), table.tsv (time and memory of each step), and the last lines of one process's logs.
D=${1:?clone}; C=${2:?commit}; OUT=${3:?run folder}
SPLINES=/global/cfs/cdirs/m3246/josephrb/genie-splines-copy-20261229T084428Z/gxspl_CH.xml.gz     # the only input besides the clone: the permanent copy of the table on scratch; copied with O_NOATIME
SPLINES_SHA=5a55cc0dc12d1ca5cb933a1843284b79a661c282e3d9c26e5e6292f22a0b6214
SHM=/dev/shm
LANES=120; N=40000
SEED0=7300000      # to 7300119: not used by any other sample
GEN=$D/3d-unfolding/genie; ME=$GEN/pion_fsi139
L=$OUT/log
[ -d "$OUT" ] && [ ! -e "$L" ] || { echo "STOP no $OUT, or $L exists: a run is never continued"; exit 2; }
stop() { echo "STOP $*"; [ ! -d "$L" ] || echo "STOP $*" > "$L/STOP"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "job=$SLURM_JOB_ID node=$(hostname) commit=$C start=$(date -u +%FT%TZ)"
h=$(git -C "$D" rev-parse HEAD) && st=$(git -C "$D" status --porcelain --ignored --untracked-files=all) || stop "git"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is at $h, not clean at $C: $st"
me=$(squeue -h -j "$SLURM_JOB_ID" -o '%j %l') || stop "squeue"
[ "$me" = "pionfsi 30:00" ] || stop "this job is [$me], not pionfsi with a limit of 30:00"
mkdir "$L" || stop "$L"      # from here on the run has started, and submit_remote.sh refuses a second one
W=$(mktemp -d "$SHM/pionfsi.XXXXXX") || stop "no folder in memory"
trap '[[ $W == "$SHM"/pionfsi.* ]] && rm -rf -- "$W"' EXIT
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
( source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1; unset PYTHONPATH; python3 -B "$ME/pion_sums.py" flux --flux "$D/docs/orchestration/state/v2-5d-20261222/flux-tail-20261223/flux_phi_t.json" --out "$W/flux.root" ) > "$L/flux.txt" 2>&1 \
  || stop "the flux file; see flux.txt"
mkdir "$W/rows" "$W/g" "$W/sums" "$W/compat" && cp "$GEN/setup_genie.sh" "$W/g/" || stop "the folders in memory"
dd if="$SPLINES" of="$W/g/gxspl_CH.xml.gz" iflag=noatime bs=16M status=none || stop "the cross-section table"
s=$(sha256sum < "$W/g/gxspl_CH.xml.gz") && [ "${s%% *}" = "$SPLINES_SHA" ] || stop "the cross-section table has another sum: ${s%% *}"
( cd "$W/g" && sha256sum setup_genie.sh gxspl_CH.xml.gz ) > "$L/used.sha256" || stop "checksums"
OLD_LIBS=/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3      # six old system files that GENIE needs and the node lacks
for f in usr/lib64/libpcreposix.so.0 usr/lib64/libpcreposix.so.0.0.0 lib64/libpcre.so.0 lib64/libpcre.so.0.0.1 usr/lib64/libssl.so.10 usr/lib64/libcrypto.so.10; do
  [ -e "$OLD_LIBS/$f" ] && ln -s "$OLD_LIBS/$f" "$W/compat/" || stop "no $OLD_LIBS/$f"
done

LAST=1440; END=1620      # seconds from the job's start: GENIE is stopped at LAST, the sums at END
timed() {   # timed <until> <time file> <command>
  local left=$(($1 - SECONDS)) t=$2; shift 2
  /usr/bin/time -o "$t" -f 'wall %e\nkib %M' timeout -k 10 "$((left > 1 ? left : 1))" "$@"
}
row() {   # row <process> <step> <rc> <output file>: one line of the table; the step's time file is <step>.time
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$(sed -n 's/^wall //p' "$2.time")" "$(sed -n 's/^kib //p' "$2.time")" "$(stat -c %s "$4" 2>/dev/null || echo none)" > "$W/rows/$1.$2"
}
events() {   # events <process>
  local s=$((SEED0 + $1)) d
  mkdir "$W/$1" && cd "$W/$1" || return
  timed "$LAST" generate.time gevgen -n "$N" -e 0,50 -p 14 -t '1000060120[0.9225],1000010010[0.0775]' -f "$W/flux.root,flux_numu" \
    --cross-sections "$GENIE_SPLINES" --seed "$s" -r "$s" --message-thresholds "$GENIE/config/Messenger_laconic.xml" > generate.log 2>&1
  row "$1" generate $? "gntp.$s.ghep.root"
  timed "$LAST" convert.time gntpc -i "gntp.$s.ghep.root" -f gst -o flat.root 2>&1 | tail -n 200 > convert.log      # it prints about 8 kB per event
  row "$1" convert "${PIPESTATUS[0]}" flat.root
  for d in FrInel_pi FrAbs_pi; do
    timed "$LAST" "$d.time" grwght1p -f "gntp.$s.ghep.root" -s "$d" -t 3 --min-tweak -1 --max-tweak 1 -p 14 -o "$d.root" --message-thresholds "$GENIE/config/Messenger_laconic.xml" 2>&1 | tail -n 200 > "$d.log"
    row "$1" "$d" "${PIPESTATUS[0]}" "$d.root"
  done
}
sums() {   # sums <process>
  cd "$W/$1" || return
  timed "$END" sums.time python3 -B "$ME/pion_sums.py" sums --gst flat.root --weights FrInel_pi=FrInel_pi.root FrAbs_pi=FrAbs_pi.root --events "$N" --process "$1" --out "$W/sums/$1.json" > sums.log 2>&1
  row "$1" sums $? "$W/sums/$1.json"
}
( export GENIE_COMPAT=$W/compat; source "$W/g/setup_genie.sh" > "$L/genie-setup.log" 2>&1 || exit 1
  for ((i = 0; i < LANES; i++)); do events $i & done; wait ) || stop "GENIE's set-up; see genie-setup.log"
echo "events and weights done after $SECONDS s"
( source "$D/setup_salloc_env.sh" >> "$L/env.log" 2>&1; unset PYTHONPATH
  for ((i = 0; i < LANES; i++)); do sums $i & done; wait )
{ printf 'process\tstep\trc\tseconds\tpeak_KiB\tbytes\n'; cat "$W"/rows/* 2>/dev/null | LC_ALL=C sort -k1,1n -k2,2; } > "$L/table.tsv"
for ((i = 0; i < LANES; i++)); do cat "$W/sums/$i.json" 2>/dev/null; done > "$L/sums.jsonl"
show=$(awk -F'\t' 'NR > 1 && $3 != 0 {print $1; exit}' "$L/table.tsv"); show=${show:-0}      # the first process that failed, or process 0
for l in generate convert FrInel_pi FrAbs_pi sums; do echo "== process $show, $l.log"; tail -n 20 "$W/$show/$l.log"; done > "$L/logs-one-process.txt" 2>&1
rows=$(($(wc -l < "$L/table.tsv") - 1)); bad=$(awk -F'\t' 'NR > 1 && ($3 != 0 || $6 !~ /^[1-9][0-9]*$/)' "$L/table.tsv" | wc -l); n=$(wc -l < "$L/sums.jsonl")
echo "rows=$rows of $((LANES * 5)); failed=$bad; sums=$n of $LANES; memory folder $(du -sm "$W" | cut -f1) MB; end=$(date -u +%FT%TZ)"
[ "$rows" -eq $((LANES * 5)) ] && [ "$bad" -eq 0 ] && [ "$n" -eq "$LANES" ] || stop "not every process finished; see table.tsv and logs-one-process.txt"
echo "job=$SLURM_JOB_ID commit=$C end=$(date -u +%FT%TZ)" | tee "$L/DONE"
