"""Assemble login_rebind.sh: glue written here + VERBATIM line ranges of login_verify.sh (VDIR renamed PW)."""
import hashlib
import subprocess
import sys
from pathlib import Path
repo = Path(sys.argv[1])
E = repo / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
#: the login_verify.sh blob whose line ranges login_rebind.sh carries (the last one before the sparse deploy rev moved
#: its lines, DIR-OK-SPARSE-DEPLOY-DESIGN-1220); read by object id, so later edits to login_verify.sh cannot shift them
LV_BLOB = "cc6fbe881490d02369ae16098c568db858876720"
LV_SHA256 = "8b39cbb03f40260f071dc6578cbd58b7eb87432dce5217f8927c536b11aaac5b"
_b = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", LV_BLOB], capture_output=True, check=True).stdout
assert hashlib.sha256(_b).hexdigest() == LV_SHA256, "login_verify.sh blob is not the pinned one"
V = _b.decode().split("\n")
def rng(a, b, rename=False):          # 1-based inclusive
    t = "\n".join(V[a - 1:b])
    return t.replace("VDIR", "PW") if rename else t
CANCEL = rng(65, 109)                 # cancel_all, wbits, relock_pending, stop, traps (RELOCK stays empty here)
PUBLISH = rng(306, 324, rename=True)  # exec 3>&1, tee, publish, finish
IRIS = rng(353, 371)                  # iris (half the m3246_g balance) and the pscratch quota
JOBCHECK = rng(377, 428)              # jobcheck: one held one-node 4-GPU record, parsed
assert CANCEL.startswith("cancel_all() {") and CANCEL.endswith("cancel_all' EXIT")
assert PUBLISH.startswith("exec 3>&1") and PUBLISH.endswith("}")
assert IRIS.startswith("ir=$(iris") and IRIS.endswith('under $NEED_KIB"')
assert JOBCHECK.startswith("jobcheck() {") and JOBCHECK.endswith("}")
head = r'''#!/bin/bash
# laterals139 stage 1: the login script (laterals139-rebind-20261215), sent by connect_rebind.sh as its verified
# snapshot:   bash -s <M> run      ONE job: rebind_139.py on the ten binding-2 lateral and three run-period backgrounds, in a NEW PW
# Built from verify-arrays' login_verify.sh: its cancel, stop, traps, publish, finish, iris, quota and jobcheck code
# is carried over VERBATIM (generator mk_login.py; a test compares the ranges), with a NEW PW in place of a VDIR
# inside an existing one. In order, each refusing with STOP before any sbatch:
#   1. the arguments; ENS_DRY_RUN and Slurm input variables are not in the environment;
#   2. no ensrbd job is queued (all partitions, hidden ones too) and no job of the protected lane is unended;
#   3. iris: this job's node-h within half the m3246_g balance (exact); pscratch headroom for the clone AND the
#      outputs, checked BEFORE anything is written (read 1);
#   4. PW = $P/ensemble-rebind139-<UTC>, made NEW (exclusive mkdir, 0700): the only place anything is written;
#   5. a fresh clone at M into PW/deploy/wrapper, clean, and the bound blobs (the BOUND block), the table's digest;
#   6. the PREFLIGHT (rebind_139.py --pass preflight): the table, the tool blob, the fence, every input lstat'd (no
#      input is opened on the login; no CFS path is named);
#   7. sbatch --hold of a PRIVATE copy of the bound job script with arrays-a's flags VERBATIM
#      (login_arrays_a.sh:279 `SB=(-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue)`), QOS debug,
#      TL 00:30:00, read back (ONE record, name, account, QOS debug or gpu_debug, time limit, one node, not an array,
#      gres/gpu:4, held); just before the release, no OTHER ensrbd job may be queued (read 1: two concurrent logins
#      both stop, and both jobs are cancelled); then released. A cluster-routed sbatch answer (<id>;<cluster>) is
#      cancelled at once with scancel -M and the queue read back (read 1).
# SUBMITTED is published LAST (arrays-a's publish). Any way out before DONE cancels the job. Not under set -u.
M=$1; MODE=$2
J=ensrbd
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
# --- TABLE (written by fill_rebind_pins.py from the committed table; its --check fails on any drift)
TSPEC="$HERE/tables/rebind139.json:0000000000000000000000000000000000000000000000000000000000000000"
# --- end TABLE
TL=00:30:00; THIS=0.5                       # one GPU node, 30 min (README, "Account"); estimate 13 x 10.7 s (U-B rerun-bkg_ALL) = 139 s
NEED_KIB=5242880                            # 5 GiB: the clone (4 GiB, verify-arrays' bound) and thirteen outputs, ~29 MB each (estimate: sources' bkg sizes)
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=; RELOCK=
NAME_RE='^ensrbd_[a-z0-9_]{1,3}$'           # this package's job names, and only those
'''
mid1 = r'''
{ [ "$MODE" = run ] && [ "$#" -eq 2 ]; } || { echo "STOP usage: <M> run"; exit 2; }
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[[ ${TSPEC##*:} =~ ^[0-9a-f]{64}$ ]] && [ "${TSPEC##*:}" != "$(printf '0%.0s' {1..64})" ] || { echo "STOP the table digest is not filled"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login environment"; exit 2; }
bad=; for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID|SLURM_CLUSTERS|SLURM_CONF|SLURM_CONF_SERVER) bad="$bad $v" ;; esac; done
[ -z "$bad" ] || { echo "STOP Slurm input variables in the login environment:$bad"; exit 2; }
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || { echo "login env: $v=[${!v}] (unset)"; unset "$v"; }; done
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE pid=$$"
sq=$(squeue --me -a -h -o '%i %j %T %l %D') || { echo "STOP squeue failed"; exit 2; }
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
nq=$(awk -v j="$J" 'index($2, j) == 1 {n++} END {print n + 0}' <<< "$sq") || { echo "STOP could not count the queued jobs"; exit 2; }
[ "$nq" = 0 ] || { echo "STOP an $J job is queued or running"; exit 2; }
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || { echo "STOP sacct failed"; exit 2; }
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || { echo "STOP could not read sacct's rows"; exit 2; }
[ -z "$cv" ] || { echo "STOP a cov2d job is unended: $cv"; exit 2; }
'''
mid1b = r'''
JN=${J}_lat
TS=$(date -u +%Y%m%dT%H%M%SZ)
PW=$P/ensemble-rebind139-$TS
[[ $PW =~ ^/[A-Za-z0-9_./-]+$ ]] || stop "PW [$PW] is not a plain absolute path"
mkdir -m 0700 "$PW" || stop "could not make $PW (exists?)"
mkdir "$PW/deploy" "$PW/job" || stop "mkdir under $PW"
CLOG=$PW/cancel.txt
'''
mid2 = r'''
echo "PW=$PW"
W=$PW/deploy/wrapper
for v in $(compgen -e); do case "$v" in GIT_*) echo "login env: $v unset before the clone"; unset "$v" ;; esac; done
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null    # no system or user config reaches the clone
git -c core.hooksPath=/dev/null clone --quiet "$URL" "$W" && git -C "$W" -c core.hooksPath=/dev/null checkout --quiet --detach "$M" \
  || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "clone porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the clone is not clean at M"
# --- BOUND (written by fill_rebind_pins.py from the files at this commit; its --check fails on any drift)
cat > "$PW/bound.sha256" <<'SUMS'
SUMS
# --- end BOUND
[ "$?" = 0 ] && [ -s "$PW/bound.sha256" ] || stop "the BOUND block is empty (fill_rebind_pins.py was not run)"
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
[ "$(cd "$W" && sha256sum "${TSPEC%:*}" | cut -d' ' -f1)" = "${TSPEC##*:}" ] || stop "${TSPEC%:*} is not ${TSPEC##*:}"
(cd "$PW" && /usr/bin/env -i PATH=/usr/bin:/bin "$PYL" -I -B "$W/$HERE/rebind_139.py" --pass preflight --wrapper "$W" \
  --table "$W/$TSPEC" --root "$PW/out") || stop "the preflight"
'''
mid3 = r'''
JOB=$PW/job/sbatch_rebind.sh
cp "$W/$HERE/sbatch_rebind.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HERE/sbatch_rebind.sh" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d' ' -f1)" = "$want" ] || stop "the job script copy is not the bound one"
SB=(-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue)
'''
tail = r'''
NAMES=("$JN")
[[ ${NAMES[0]} =~ $NAME_RE ]] || stop "job name ${NAMES[0]} is not this package's"
vj=$(sbatch --parsable --hold "${SB[@]}" -q debug -t "$TL" -J "$JN" --chdir "$PW" -o "$PW/job-%j.out" \
     "$JOB" "$PW" "$M" "$W/$TSPEC") || stop "sbatch rebind"
if [[ ! $vj =~ ^[0-9]+$ ]]; then
  if [[ $vj =~ ^([0-9]+)\;([A-Za-z0-9_-]+)$ ]]; then
    cid=${BASH_REMATCH[1]}; cl=${BASH_REMATCH[2]}; NAMES=()
    echo "$vj" > "$PW/rebind.jobid-cluster"
    timeout 20 scancel -M "$cl" "$cid"; crc=$?
    cq=$(timeout 20 squeue -M "$cl" -h -j "$cid" -o '%T' 2>&1); cqrc=$?
    left=$(awk '!/^CLUSTER:/ && NF && $1 != "CANCELLED" && $1 != "COMPLETING"' <<< "$cq")
    if [ "$crc" = 0 ] && [ "$cqrc" = 0 ] && [ -z "$left" ]; then
      stop "sbatch rebind printed [$vj]: a cluster-routed job, cancelled (scancel -M $cl $cid; queue after [${cq//$'\n'/;}])"
    fi
    stop "sbatch rebind printed [$vj]: a cluster-routed job stays HELD; the cancel was not confirmed (scancel rc $crc, squeue rc $cqrc [${cq//$'\n'/;}]): cancel it by hand with scancel -M $cl $cid"
  fi
  stop "sbatch rebind printed [$vj], not a job id (the name-based cancel runs)"
fi
JOBS+=("$vj"); echo "$vj" > "$PW/rebind.jobid" || stop "rebind.jobid"
jobcheck "$vj" debug "$TL" "$JN"
sq2=$(squeue --me -a -h -o '%i %j') || stop "squeue (the re-check before release) failed"
others=$(awk -v j="$J" -v me="$vj" 'index($2, j) == 1 && $1 != me' <<< "$sq2") || stop "could not read the re-check"
[ -z "$others" ] || stop "another $J job is queued beside $vj: [${others//$'\n'/;}]"
scontrol release "$vj" || stop "release $vj"
sqs=$(squeue -j "$vj" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
echo "end=$(date -u +%FT%TZ)"
publish "SUBMITTED rebind=$vj PW=$PW"
finish
'''
text = head + CANCEL + mid1 + IRIS + mid1b + PUBLISH + mid2 + mid3 + JOBCHECK + tail
out = E / "laterals139-rebind-20261215/login_rebind.sh"
out.write_text(text)
out.chmod(0o755)
print("wrote", out, len(text.splitlines()), "lines")
