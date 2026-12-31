#!/bin/bash
# Pions and protons, step 1: job.sh <PW>. One GPU node of m3246_g for its CPUs, debug queue, 30 minutes; it uses no GPU.
# It writes only under <PW> and deletes nothing. Three programs, in this order, because each needs what the one before decided or read:
#   1. pp_lists.py in omnifold_py310: lists.txt, with the definition of "a pion", before any detector branch is opened
#   2. pp_read.py in omnifold_py310: read.txt, and events.npz with a row per event, which stays on scratch
#   3. pp_fit.py in root_6_28: fit.txt, from events.npz and the carried files alone
# Exit codes: 0 all; 3 the lists stopped; 4 the reading stopped; 5 the fit stopped, a control failed or the time ran short; 2 a guard; 9 a file changed.
umask 077
T0=$(date +%s)
PW=$1
PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python
ENVF=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
SELSET=/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/g2_fullevent/merged/runEventLoopOmniFold_G2_FPS_MEFHC.root
S1=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/permanent-mp2-s1-20261228/measurement-paper/phase1/mp2/s1
TIME_BIN=/usr/bin/time
LIMIT=1800        # the job's time limit, 00:30:00
LISTS=400         # about 60 s expected
READ=900          # December's program read more branches of the same files in 400 s
RESERVE=60        # kept for the last checks
MINFIT=400        # about 220 unfoldings, ten at a time
export HOME=/global/homes/j/josephrb
end() { echo "$2"; echo "PIONS rc=$1 end=$(date -u +%FT%TZ)"; exit "$1"; }
since() { echo $(( $(date +%s) - T0 )); }
[[ $PW =~ ^/pscratch/sd/j/josephrb/pions-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || end 2 "STOP bad PW [$PW]"
cd "$PW" && mkdir tmp out || end 2 "STOP the folders under $PW"
echo "host=$(hostname) job=${SLURM_JOB_ID:-none} start=$(date -u +%FT%TZ)"
sha256sum -c --quiet --strict sent.sha256 || end 2 "STOP a sent file changed"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 TMPDIR=$PW/tmp
"$PY" -I -B -c 'import sys, numpy, uproot, awkward; print("read:", sys.version.split()[0], "numpy", numpy.__version__, "uproot", uproot.__version__, "awkward", awkward.__version__)' \
  || end 2 "STOP $PY lacks numpy, uproot or awkward"
# the second environment is checked before the reading, so that a fault there costs seconds; it is set up in a subshell each time
fitenv() { local hook; hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVF" && unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE \
  && [ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENVF" ]; }
( fitenv && python3 -I -B -c 'import sys, numpy, sklearn, lightgbm; print("fit:", sys.version.split()[0], "numpy", numpy.__version__, "sklearn", sklearn.__version__, "lightgbm", lightgbm.__version__)' ) \
  || end 2 "STOP $ENVF lacks numpy, scikit-learn or LightGBM"

"$TIME_BIN" -v -o out/lists.time timeout -k 10 "$LISTS" "$PY" -I -B pp_lists.py --folder "$S1" --sums s1_npz_sha256.txt --out out/lists.txt 2> out/lists.err < /dev/null
r=$?
echo "lists rc=$r, $(since) s since the start"
[ "$r" -eq 0 ] || end 3 "STOP the lists"

"$TIME_BIN" -v -o out/read.time timeout -k 10 "$READ" "$PY" -I -B pp_read.py --lists out/lists.txt --manifests manifests --selset "$SELSET" --g0 . \
  --events events.npz --out out/read.txt 2> out/read.err < /dev/null
r=$?
echo "read rc=$r, $(since) s since the start"
[ "$r" -eq 0 ] && [ -s events.npz ] || end 4 "STOP the reading"
sha256sum out/lists.txt events.npz > out/between.sha256 || end 4 "STOP between.sha256"

left=$(( LIMIT - RESERVE - $(since) ))
[ "$left" -ge "$MINFIT" ] || end 5 "STOP $left s are too few for the fit"
( fitenv && "$TIME_BIN" -v -o out/fit.time timeout -k 10 "$left" python3 -I -B pp_fit.py --events events.npz --carried carried --out out/fit.txt 2> out/fit.err < /dev/null )
r=$?
echo "fit rc=$r, $(since) s since the start"
[ "$r" -eq 0 ] && [ -s out/fit.txt ] || end 5 "STOP the fit"
sha256sum -c --quiet --strict sent.sha256 out/between.sha256 || end 9 "STOP a file changed during the job"
end 0 "PIONS OK"
