#!/bin/bash
# The rounding test for networks: the login step. connect_nr.sh sends it on stdin as `bash -s <mode> <M>`.
# Modes, each once and each with its own GO: deploy, then the job first (README.md).
# The settings below have the names of package.txt: launch_kit.py refuses if a value differs from the text file's.
# The node options, the budget and the quota check are w-launch-20261224's; the bound files and the readback the kit's.
{
set -u
umask 077
MODE=${1:-}; M=${2:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
DEPLOY_FOLDER=/pscratch/sd/j/josephrb/netround-20261227-deploy-1
STAGE_FOLDER=/pscratch/sd/j/josephrb/netround-20261227-stage-1
WORK_FOLDER=/pscratch/sd/j/josephrb/netround-20261227-work
URL=https://github.com/josephbaileyy/MINERvA-OmniFold.git
NHOME=/global/homes/j/josephrb
JPATH=/usr/bin:/bin
# --- end of the block
NPZ=/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz
BKG=/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz
QUEUE=regular
NODES=1
ROWS_PER_NODE=1
MEMORY=220G
SLURM_TIME_LIMIT=01:00:00
FIRST_JOB_NAME=netround_first
LIMIT_S=$(awk -F: '{print $1*3600 + $2*60 + $3}' <<< "$SLURM_TIME_LIMIT")
NODE_H=$(awk -v s="$LIMIT_S" -v n="$NODES" 'BEGIN {printf "%.4f", s*n/3600}')   # the most one job can cost
CAP_S=23400               # all jobs of this test together: 6.5 node-hours (director, 2026-12-28; the plan said 6)
NEED_KIB=5242880          # 5 GiB: the deploy, 134 small products and the logs
DEPLOY_CAP=4200           # files and folders in the sparse deploy
stop() { local rc=$1; shift; echo "STOP: $*"; exit "$rc"; }
echo "netround login: mode=$MODE M=$M host=$(hostname) start=$(date -u +%FT%TZ)"
[ "$#" -eq 2 ] || stop 2 "usage: <mode> <M>"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop 2 "M is not 40 hex"
case "$MODE" in
  deploy) THIS_JOB=- ;;
  first)  THIS_JOB=$FIRST_JOB_NAME ;;
  *) stop 2 "unknown mode [$MODE]" ;;
esac
for v in $(compgen -e); do
  case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop 3 "Slurm variable $v in the login environment" ;; esac
done
sa=$(sacct -X -n -P -S now-14days -u "${NHOME##*/}" -o JobID,JobName,State) || stop 3 "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || stop 3 "could not read sacct's rows"
[ -z "$cv" ] || stop 3 "a cov2d job is unended: $cv"
q=$(lfs quota -q -u "${NHOME##*/}" /pscratch 2>&1) || stop 6 "lfs quota failed"
room=$(awk 'NR==1 && NF>=4 {u=$2; gsub(/\*/,"",u); if ($3 > 0 && u ~ /^[0-9]+$/) print $3-u}' <<< "$q")
[[ $room =~ ^[0-9]+$ ]] && [ "$room" -ge "$NEED_KIB" ] || stop 6 "pscratch has [$room] KiB left, under $NEED_KIB"
T=$(mktemp -d "${TMPDIR:-/tmp}/netround.XXXXXX") || stop 3 "mktemp -d"
trap 'rm -rf -- "${T:?}"' EXIT
cat > "$T/bound.sha256" <<'SUMS'
9cf377c76a47c17d76b9e26cfcedb1131d404b019030e2dd0b68f02c18d20244  nd-unfolding/net_rounding/sbatch_nr.sh
9b53e5b2d8137a56221ca832f1a589ba7b127a87b6524b40f24e9d68d4ec6c33  nd-unfolding/net_rounding/nr_design.py
5044f6035259d14faee0e04720629ea74900f74b5f683757016119afb37db517  nd-unfolding/net_rounding/nr_net.py
b2c6d80f835c58cd882cf26065655dfcbf94dfc338a7e960fb1698e9558eb17c  nd-unfolding/net_rounding/nr_run.py
45cc3e0abfe0dfae985113137e54b1d3f3961e86f4d29c454e08a0aa9f1f08a2  docs/orchestration/state/s5n/eavail-ratio-gibuu-over-genie.json
74a4ed69c3fa9c4ae5b6866f36343212b8d3f903fddde6c7bd40c382c1167d56  2d-unfolding/unfold_2d_omnifold_unbinned.py
f797dff22648d2218390df09fff31c44a92689160c22a136ae483db3ac339e43  nd-unfolding/fs4_row_exit.py
e1f686fc85473c8ed962e64ee7020f411cf4786f08460686575347d81f7dd9d4  nd-unfolding/loop_tests/lp_design.py
62de26ad5d291ad211b825557235a572ec70f5fa6685123fbdfd94a24ba90888  nd-unfolding/loop_tests/net_estimator.py
24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582  nd-unfolding/omnifold_nn_core.py
c70319c06907d2e099cca908b012025b6343b5d52cf380444a2fcacb594ab976  nd-unfolding/project_cov_nd.py
e47f0d8f5677f53fe80f8d9d44b461788e0677992574877922b462d0e25ce37c  nd-unfolding/s5c_coverage.py
b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c  nd-unfolding/s5c_pseudo.py
3e0b3975c0893f1e7506359b1ea956d2beadc0025bc494afca4b4ba8d4c0b6df  nd-unfolding/s5c_samplesize.py
1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de  nd-unfolding/s5c_unfold.py
bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7  nd-unfolding/s5e_candidate.py
6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f  nd-unfolding/s5e_deform.py
c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1  nd-unfolding/s5e_trace.py
029745a40c0b35edd313fd03c19ae1524d774f14ce4842e6e60728cbd69f9945  nd-unfolding/s5n_pseudo.py
7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185  nd-unfolding/s5p_numerics.py
40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913  nd-unfolding/s5p_truths.py
dde84d0a36b9bb7b2b747b27f3d6b3aa86e9bc004003d20a9f3ac0c0d6bb4977  nd-unfolding/uq_math.py
6f08a1b0e358c48340295eadf877a0ab538a4d3afcbf78092417df39a9c5d9cc  nd-unfolding/writer_temp.py
454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5  nd-unfolding/xsec_nd.py
SUMS
NB=$(awk 'END { print NR }' "$T/bound.sha256")
[ "$NB" -gt 0 ] || stop 9 "the bound list is empty"
# the deploy's folders: the ones of the bound files
cat > "$T/cone.txt" <<'CONE'
2d-unfolding
docs/orchestration/state/s5n
lib
nd-unfolding/loop_tests
nd-unfolding/net_rounding
CONE

bound_ok() {   # the deploy is at M, clean, and holds the bound files' bytes
  local h st ok n
  [ -d "$DEPLOY_FOLDER" ] && [ ! -L "$DEPLOY_FOLDER" ] || stop 9 "no deploy $DEPLOY_FOLDER"
  h=$(git -C "$DEPLOY_FOLDER" rev-parse HEAD) || stop 9 "git rev-parse in the deploy"
  [ "$h" = "$M" ] || stop 9 "the deploy is at $h, not M"
  st=$(git -C "$DEPLOY_FOLDER" --no-optional-locks status --porcelain) || stop 9 "git status in the deploy"
  [ -z "$st" ] || stop 9 "the deploy is not clean: ${st:0:300}"
  ok=$(cd "$DEPLOY_FOLDER" && sha256sum --strict -c "$T/bound.sha256" 2>&1) || stop 9 "the bound files differ: ${ok:0:600}"
  n=$(printf '%s\n' "$ok" | grep -c ': OK$')
  [ "$n" = "$NB" ] || stop 9 "$n of $NB bound files OK"
  echo "bound: the $NB bound files in the deploy are their bytes at M"
}

none_queued() {
  local s
  s=$(squeue --me -h -o '%i %j') || stop 3 "squeue"
  s=$(awk '$2 ~ /^netround_/' <<< "$s") || stop 3 "could not read squeue's rows"
  [ -z "$s" ] || stop 3 "a job of this test is already queued: $s"
}

submit() {   # one sbatch and Slurm's readback; on any mismatch the job is cancelled
  local out rc id x lost rb bad=
  trap '' INT TERM HUP PIPE
  out=$(/usr/bin/env -i HOME="$NHOME" PATH="$JPATH" sbatch "$@" 2>&1); rc=$?
  echo "$out"; echo "sbatch_rc=$rc"
  id=$(printf '%s\n' "$out" | sed -n 's/^Submitted batch job \([0-9][0-9]*\)$/\1/p')
  if ! [[ $id =~ ^[0-9]+$ ]]; then   # sbatch may have made a job and printed no number: look for it by its name
    lost=$(squeue --me -h -o '%i %j' | awk -v j="$THIS_JOB" '$2 == j {print $1}')
    for x in $lost; do scancel "$x"; echo "scancel $x rc=$?"; done
    stop 5 "no single job number from sbatch (rc $rc); cancelled by name: [${lost//$'\n'/ }]"
  fi
  rb=" $(scontrol show job "$id" | tr '\n' ' ') "
  for x in "JobId=$id" "JobName=$THIS_JOB" "Account=m3246_g" "TimeLimit=$SLURM_TIME_LIMIT"; do [[ $rb == *" $x "* ]] || bad="$bad $x"; done
  [[ $rb == *" QOS=$QUEUE "* || $rb == *" QOS=gpu_$QUEUE "* ]] || bad="$bad QOS"
  [[ $rb =~ \ NumNodes=$NODES(-$NODES)?\  ]] || bad="$bad NumNodes"
  if [ "$rc" != 0 ] || [ -n "$bad" ]; then
    scancel "$id"; echo "scancel $id rc=$?"
    stop 5 "job $id does not show:$bad (sbatch rc $rc)"
  fi
  squeue -h -j "$id" -o '%i|%j|%T|%r|%S|%q|%l|%D'
  echo "job $id $THIS_JOB $QUEUE $SLURM_TIME_LIMIT array=-"
  echo "SUBMITTED JobId=$id JobName=$THIS_JOB QOS=$QUEUE NumNodes=$NODES TimeLimit=$SLURM_TIME_LIMIT folder=$WORK_FOLDER"
}

if [ "$MODE" = deploy ]; then
  for p in "$DEPLOY_FOLDER" "$STAGE_FOLDER"; do [ ! -e "$p" ] && [ ! -L "$p" ] || stop 3 "$p exists"; done
  git -c core.hooksPath=/dev/null clone -q --no-checkout "$URL" "$DEPLOY_FOLDER" || stop 3 "git clone"
  git -C "$DEPLOY_FOLDER" merge-base --is-ancestor "$M" origin/main || stop 9 "M is not on origin/main"
  git -C "$DEPLOY_FOLDER" sparse-checkout set --cone --no-sparse-index --stdin < "$T/cone.txt" || stop 3 "git sparse-checkout"
  git -C "$DEPLOY_FOLDER" -c core.hooksPath=/dev/null -c advice.detachedHead=false checkout -q --detach "$M" || stop 3 "git checkout M"
  nd=$(set -o pipefail; find "$DEPLOY_FOLDER" -xdev | wc -l) || stop 9 "count the deploy's files"
  [ "$nd" -le "$DEPLOY_CAP" ] || stop 9 "the deploy holds $nd files and folders, more than $DEPLOY_CAP"
  bound_ok
  mkdir "$STAGE_FOLDER" || stop 3 "mkdir $STAGE_FOLDER"
  echo "DEPLOY-OK M=$M deploy=$DEPLOY_FOLDER stage=$STAGE_FOLDER bound=$NB inodes=$nd"
else
  bound_ok
  [ -d "$STAGE_FOLDER" ] && [ ! -L "$STAGE_FOLDER" ] || stop 3 "no stage $STAGE_FOLDER (deploy first)"
  [ ! -e "$WORK_FOLDER" ] && [ ! -L "$WORK_FOLDER" ] || stop 3 "$WORK_FOLDER exists: the first job runs once"
  for f in "$NPZ" "$BKG"; do [ -s "$f" ] || stop 4 "no input $f"; done   # looks only; the job copies them without moving their access times
  none_queued
  ir=$(iris 2>&1) || stop 6 "iris failed"
  awk -v n="$NODE_H" '$1 == "m3246_g" {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
    || stop 6 "iris: $NODE_H node-hours are more than half of what m3246_g has left, or iris is unreadable"
  # What the package's jobs have used, whatever their end, plus this job's whole time limit must stay within the cap.
  used=$(sacct -X -n -P -S 2026-12-27 -u "${NHOME##*/}" -o JobName,ElapsedRaw,NNodes) || stop 3 "sacct failed"
  used=$(awk -F'|' '$1 ~ /^netround_/ {if ($2 !~ /^[0-9]+$/ || $3 !~ /^[0-9]+$/) bad=1; s += $2*$3} END {if (bad) exit 1; print s+0}' <<< "$used") \
    || stop 6 "could not read the package's own jobs"
  echo "node-seconds: used $used, this job at most $((LIMIT_S * NODES)), cap $CAP_S"
  [ $((used + LIMIT_S * NODES)) -le "$CAP_S" ] || stop 6 "over the cap of $CAP_S node-seconds: tell the director"
  mkdir "$WORK_FOLDER" && echo cov2d > "$WORK_FOLDER/fence.txt" || stop 3 "mkdir $WORK_FOLDER"
  submit -A m3246_g -C 'gpu&hbm40g' --gpus-per-node=4 --exclusive --no-requeue -q "$QUEUE" --nodes="$NODES" --time="$SLURM_TIME_LIMIT" \
    --mem="$MEMORY" --job-name="$THIS_JOB" --output="$STAGE_FOLDER/slurm-%j.out" --error="$STAGE_FOLDER/slurm-%j.err" \
    "$DEPLOY_FOLDER/nd-unfolding/net_rounding/sbatch_nr.sh" "$MODE" "$DEPLOY_FOLDER" "$M" "$WORK_FOLDER" "$NPZ" "$BKG"
  echo "SUBMIT-OK mode=$MODE M=$M"
fi
echo "end=$(date -u +%FT%TZ)"
exit
}
