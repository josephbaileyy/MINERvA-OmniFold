#!/bin/bash
# The comparison with and without W (w-launch-20261224): job.sh <PW>. One GPU node of m3246_g for its CPUs, as tunes139's job; it
# uses no GPU. It writes only under <PW> and deletes nothing. The 33 rows of w_study_runs.json run four at a time with 32 threads
# each, the packing measured on a GPU node (gpu-timing-20261023). The first four are one row of each kind: with W, without W,
# rounding, closure. Their times must show that the rest fits, or nothing more starts. The analysis runs only if all 33 products are there.
umask 077
T0=$(date +%s)
PW=$1
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
STAGE=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs
LADDER=/pscratch/sd/j/josephrb/pv-ladder-20261024
TIME_BIN=/usr/bin/time
LIMIT=7200        # the job's time limit, 02:00:00
RESERVE=300       # kept for the checks and the analysis at the end
LANES=4
V=repo/nd-unfolding/pv-ladder
EXITW=repo/nd-unfolding/fs4_row_exit.py    # KNOWN_ISSUES 176: ROOT can crash in an exit routine after a row is done
export HOME=/global/homes/j/josephrb
end() { echo "$2"; echo "WSTUDY rc=$1 end=$(date -u +%FT%TZ)"; exit "$1"; }
[[ $PW =~ ^/pscratch/sd/j/josephrb/wstudy-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || end 2 "STOP bad PW [$PW]"
cd "$PW" && mkdir tmp rows products in in/products in/ratios in/ratios/L-5D-PV || end 2 "STOP the folders under $PW"
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
sha256sum -c --quiet --strict sent.sha256 || end 2 "STOP a sent file changed"
ln -s "$STAGE/of_inputs_5d.npz" "$STAGE/bkg_dump.npz" in/ && ln -s "$LADDER/products/L-5D-PV_e_tune_v1.npz" in/products/ \
  && ln -s "$LADDER"/prep/ratios/L-5D-PV/{tune_v1,genie_mec,nuwro,gibuu}.json in/ratios/L-5D-PV/ || end 2 "STOP the input links"
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || end 2 "STOP conda"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 TMPDIR=$PW/tmp
[ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVP" ] || end 2 "STOP python3 is not $ENVP's"
python3 -B "$EXITW" preflight.py "$PW/repo" order.txt || end 2 "STOP the preflight"
mapfile -t ROWS < order.txt

row() {   # row <name>: one row as one srun step, the measured form; its exit code and seconds go to rows/<name>.rc
  local s rc
  s=$(date +%s)
  srun --exact -n1 -c 32 --mem=56G --gres=none --job-name="$1" "$TIME_BIN" -v -o "rows/$1.time" \
    python3 -B "$EXITW" "$V/w_study_unfold.py" "$1" in products > "rows/$1.log" 2>&1 < /dev/null
  rc=$?
  [ "$rc" -ne 0 ] || [ -s "products/$1.npz" ] || rc=97
  echo "$rc $(( $(date +%s) - s ))" > "rows/$1.rc"
}
secs() { local a b; read -r a b < "rows/$1.rc"; echo "$b"; }
failed() { local r a b; for r in "${ROWS[@]}"; do [ -f "rows/$r.rc" ] && read -r a b < "rows/$r.rc" && [ "$a" -ne 0 ] && echo "$r:$a"; done; }
longest() { cat rows/*.rc | awk '$2 > m {m = $2} END {print m + 0}'; }
left() { echo $(( T0 + LIMIT - $(date +%s) )); }

for r in "${ROWS[@]:0:LANES}"; do row "$r" & done
wait
f=$(failed); [ -z "$f" ] || end 3 "STOP a first row failed: $f"
sum=0
for r in "${ROWS[@]:LANES}"; do
  case $r in *-round-*) like=${ROWS[2]} ;; *-closure|*-bump) like=${ROWS[3]} ;; 4D-*) like=${ROWS[1]} ;; *) like=${ROWS[0]} ;; esac
  sum=$(( sum + $(secs "$like") ))
done
need=$(( sum / LANES + $(longest) + RESERVE ))
for r in "${ROWS[@]:0:LANES}"; do echo "first row $r: $(secs "$r") s, $(awk '/Maximum resident/ {print $NF}' "rows/$r.time") kB"; done
echo "the rest needs at most $need s, $(left) s are left"
[ "$need" -le "$(left)" ] || end 5 "STOP the rest does not fit"

for r in "${ROWS[@]:LANES}"; do
  while [ "$(jobs -rp | wc -l)" -ge "$LANES" ]; do wait -n; done
  [ -z "$(failed)" ] || break
  m=$(longest); [ "$(left)" -ge $(( m + m / 4 + RESERVE )) ] || { echo "no time for $r and what follows"; break; }
  row "$r" &
done
wait
n=0; for r in "${ROWS[@]}"; do [ -f "rows/$r.rc" ] && [ "$(cut -d' ' -f1 "rows/$r.rc")" = 0 ] && n=$((n + 1)); done
echo "rows done: $n of ${#ROWS[@]}; failed: [$(failed | tr '\n' ' ')]; $(left) s left"
( cd products && sha256sum -- *.npz ) > products.sha256 || end 4 "STOP products.sha256"
[ "$n" -eq "${#ROWS[@]}" ] || end 4 "STOP rows are missing: no analysis"
python3 -B "$EXITW" "$V/w_study_analyze.py" in products > report.json 2> analyze.err
rc=$?
# 1 is the analysis's own code for one of its verdicts, so the report itself is checked; the log does not name the verdict
[ "$rc" -le 1 ] && python3 -I -c 'import json; json.load(open("report.json"))["verdict"]' || end 6 "STOP the analysis gave no report (rc $rc)"
sha256sum -c --quiet --strict sent.sha256 || end 9 "STOP a sent file changed during the job"
end 0 "WSTUDY OK ${#ROWS[@]} products and the report"
