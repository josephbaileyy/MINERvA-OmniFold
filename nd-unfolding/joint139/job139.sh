#!/bin/bash
# One job of JOINT-139: job139.sh <name in the list> <run.json or setup.json>
# Submitted by rounds139.py or setupjobs139.py only. It works from the frozen checkout that the run file names, and refuses a changed one.
NAME=${1:?name} RUN=${2:?run file}
field() { python3 -c 'import json,sys; d = json.load(open(sys.argv[1])); print({"joint139-run/1": "rounds139.py", "joint139-setup/1": "setupjobs139.py"}[d["schema"]] if sys.argv[2] == "program" else d[sys.argv[2]])' "$RUN" "$1"; }
REPO=$(field repo) && PIN=$(field commit) && PROGRAM=$(field program) || exit 2
cd "$REPO" || exit 2
head=$(git rev-parse HEAD) && changed=$(git status --porcelain --untracked-files=no) || exit 2
if [ "$head" != "$PIN" ] || [ -n "$changed" ]; then
    echo "refusing: the checkout is not the frozen commit"
    exit 2
fi
source ./setup_salloc_env.sh > /dev/null 2>&1      # never piped: a piped source runs in a subshell
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=32
exec python3 -B "nd-unfolding/joint139/$PROGRAM" slot "$NAME" --run "$RUN"
