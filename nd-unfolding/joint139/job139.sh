#!/bin/bash
# One job of JOINT-139: job139.sh <name in the list> <run.json or setup.json> <that file's sha256 at the submission>
# Submitted by rounds139.py or setupjobs139.py only. It works from the frozen checkout that the run file names, and refuses a changed one or
# another environment. The checkout is a sparse clone without the built libraries, so the environment is activated here, as in small139-20261222/job.sh.
umask 077
NAME=${1:?name} RUN=${2:?run file} RUN_SHA=${3:?its sha256}
if [ "$(sha256sum < "$RUN")" != "$RUN_SHA  -" ]; then
    echo "refusing: not the run file that was submitted"
    exit 2
fi
ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28
CONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda
field() { python3 -c 'import json,sys; d = json.load(open(sys.argv[1])); print({"joint139-run/1": "rounds139.py", "joint139-setup/1": "setupjobs139.py"}[d["schema"]] if sys.argv[2] == "program" else d[sys.argv[2]])' "$RUN" "$1"; }
REPO=$(field repo) && PIN=$(field commit) && PROGRAM=$(field program) && ROOT=$(field root) && WANT=$(field environment) || exit 2
cd "$REPO" || exit 2
head=$(git rev-parse HEAD) && changed=$(git status --porcelain --untracked-files=no) || exit 2
if [ "$head" != "$PIN" ] || [ -n "$changed" ]; then
    echo "refusing: the checkout is not the frozen commit"
    exit 2
fi
export HOME=/global/homes/j/josephrb
hook=$("$CONDA" shell.bash hook) && eval "$hook" && conda activate "$ENVP" || { echo "refusing: conda"; exit 2; }
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
mkdir -p "$ROOT/tmp" || exit 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=32 OPENBLAS_NUM_THREADS=4 TMPDIR=$ROOT/tmp
have=$(python3 -I -c 'import sys, numpy, lightgbm; print(sys.prefix, "python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)')
if [ "$have" != "$ENVP $WANT" ]; then
    echo "refusing: the environment is [$have], not [$ENVP $WANT]"
    exit 2
fi
exec python3 -B "nd-unfolding/joint139/$PROGRAM" slot "$NAME" --run "$RUN"
