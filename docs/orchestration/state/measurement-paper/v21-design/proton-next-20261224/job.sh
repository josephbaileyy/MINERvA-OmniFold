#!/bin/bash
# The small proton run (proton-next-20261224): job.sh <PW>. One GPU node of m3246_g for its CPUs, debug queue, 30 minutes; it uses no GPU.
# It writes only under <PW> and deletes nothing. Two programs, because no environment has both uproot and LightGBM:
#   1. pn_read.py in omnifold_py310, started as the second run started g0_produce.py: read.txt, and events.npz, which stays on scratch
#   2. pn_fit.py in root_6_28, activated as in the W run: fit.txt, from events.npz and the carried files alone
# Exit codes: 0 all; 3 the fit is done but the data part of the reading stopped; 4 the reading stopped (no fit); 5 the fit stopped; 2 a guard; 9 a sent file changed.
umask 077
T0=$(date +%s)
PW=$1
PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python
ENVF=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
SELSET=/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/g2_fullevent/merged/runEventLoopOmniFold_G2_FPS_MEFHC.root
TIME_BIN=/usr/bin/time
LIMIT=1800        # the job's time limit, 00:30:00
READ=1200         # the second run's program, which reads more files but no particle lists, took 400 s
RESERVE=60        # kept for the last checks
MINFIT=300        # less is not worth a start
export HOME=/global/homes/j/josephrb
end() { echo "$2"; echo "PNEXT rc=$1 end=$(date -u +%FT%TZ)"; exit "$1"; }
[[ $PW =~ ^/pscratch/sd/j/josephrb/pnext-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] || end 2 "STOP bad PW [$PW]"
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

"$TIME_BIN" -v -o out/read.time timeout -k 10 "$READ" "$PY" -I -B pn_read.py --manifests manifests --selset "$SELSET" --g0 . \
  --events events.npz --out out/read.txt 2> out/read.err < /dev/null
r=$?
echo "read rc=$r, $(( $(date +%s) - T0 )) s since the start"
[ "$r" -eq 0 ] || [ "$r" -eq 3 ] || end 4 "STOP the reading"
[ -s events.npz ] || end 4 "STOP no events.npz"
sha256sum events.npz > out/events.sha256 || end 4 "STOP events.sha256"
left=$(( T0 + LIMIT - RESERVE - $(date +%s) ))
[ "$left" -ge "$MINFIT" ] || end 5 "STOP $left s are too few for the fit"
( fitenv && "$TIME_BIN" -v -o out/fit.time timeout -k 10 "$left" python3 -I -B pn_fit.py --events events.npz --carried carried --out out/fit.txt 2> out/fit.err < /dev/null )
f=$?
echo "fit rc=$f, $(( $(date +%s) - T0 )) s since the start"
[ "$f" -eq 0 ] && [ -s out/fit.txt ] || end 5 "STOP the fit"
sha256sum -c --quiet --strict sent.sha256 out/events.sha256 || end 9 "STOP a file changed during the job"
[ "$r" -eq 0 ] || end 3 "the fit is done; the data part of the reading stopped"
end 0 "PNEXT OK"
