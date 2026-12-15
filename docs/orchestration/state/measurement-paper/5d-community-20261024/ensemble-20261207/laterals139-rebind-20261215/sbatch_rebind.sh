#!/bin/bash
# laterals139 stage 1: the job script (ONE GPU node of m3246_g, QOS debug; login_rebind.sh submits it held):
#   sbatch ... sbatch_rebind.sh <PW> <M> <table PATH:SHA>
# In order, each refusing with STOP (exit 2) before the driver runs:
#   1. the arguments: exactly three, M 40 hex, the table spec PATH:<64 hex>; the PW is $P/ensemble-rebind139-<UTC>;
#   2. this job's own record (scontrol show job $SLURM_JOB_ID, read once, its status checked): Account m3246_g, QOS
#      EXACTLY debug or gpu_debug (Perlmutter reports a GPU job's debug QOS as gpu_debug; T0's guard refused it, so
#      both spellings are accepted and nothing else), one node, a GPU TRES;
#   3. the deploy: the wrapper clone clean at M and the bound blobs (PW/bound.sha256);
#   4. the interpreter is the login's (PY, Python 3.11), run with -I -B and an empty environment but PATH.
# Then rebind_139.py --pass run; it re-checks the table, the tool blob and the fence. Writes only under PW.
# No thread variables, no setup script: the tool imports numpy only (as U-B ran it).
PW=$1; M=$2; TSPEC=$3
P=/pscratch/sd/j/josephrb
DD=$PW/deploy; W=$DD/wrapper
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3     # the login's interpreter (login_rebind.sh PYL)
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID start=$(date -u +%FT%TZ)"
[ "$#" -eq 3 ] || stop "usage: <PW> <M> <table PATH:SHA>"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
[[ $TSPEC =~ ^/[^:]+:[0-9a-f]{64}$ ]] || stop "the table spec is not <absolute path>:<sha256>"
[[ $PW =~ ^$P/ensemble-rebind139-[0-9]{8}T[0-9]{6}Z$ ]] && [ -d "$PW" ] && [ ! -L "$PW" ] || stop "$PW is not a rebind139 PW directory"
[[ $SLURM_JOB_ID =~ ^[0-9]+$ ]] || stop "no Slurm job id"
js=$(scontrol show job "$SLURM_JOB_ID") || stop "scontrol show job $SLURM_JOB_ID failed"
kv=" $(tr '\n' ' ' <<< "$js") "
echo "self:$(grep -oE ' (JobName|Account|QOS|NumNodes|TresPerNode|TRES)=[^ ]*' <<< "$kv" | tr -d '\n')"
[[ $kv == *" Account=m3246_g "* ]] || stop "this job is not on m3246_g"
[[ $kv == *" QOS=debug "* || $kv == *" QOS=gpu_debug "* ]] || stop "this job's QOS is not debug or gpu_debug"
[[ $kv == *" NumNodes=1 "* ]] || stop "this job is not one node"
[[ $kv =~ \ TRES=[^\ ]*gres/gpu= ]] || stop "this job holds no GPU TRES"
h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(git -C "$W" status --porcelain) || stop "git status"
echo "wrapper head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"
(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") || stop "bound blobs differ"
v=$(/usr/bin/env -i PATH=/usr/bin:/bin "$PY" -I -B -c 'import sys; print("%d.%d" % sys.version_info[:2])') || stop "the interpreter $PY does not run"
[ "$v" = 3.11 ] || stop "the interpreter $PY is Python $v, not 3.11"
/usr/bin/env -i PATH=/usr/bin:/bin "$PY" -I -B -c 'import numpy' || stop "numpy does not import under $PY -I with an empty environment"
cd "$PW" || stop "cd $PW"
/usr/bin/env -i PATH=/usr/bin:/bin SLURM_JOB_ID="$SLURM_JOB_ID" "$PY" -I -B "$W/$PKG/rebind_139.py" --pass run \
  --wrapper "$W" --table "$TSPEC" --root "$PW/out" --head "$M"
rc=$?
echo "rebind_139 rc=$rc"
if [ -d "$PW/out" ]; then
  find "$PW/out" -type f -print0 | sort -z | xargs -0 -r sha256sum
fi
echo "end=$(date -u +%FT%TZ)"
exit $rc
