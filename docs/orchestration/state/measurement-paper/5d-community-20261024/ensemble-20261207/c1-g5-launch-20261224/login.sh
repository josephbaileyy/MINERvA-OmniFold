#!/bin/bash
# C1's trial on real data (G5): the login step. connect_c1g5.sh sends it on stdin as `bash -s <mode> <M>`.
# Modes, each once and each with its own GO: deploy, then one job each: edges, count, base, rest, read (README.md).
# The settings below have the names of package.txt: launch_kit.py refuses if a value differs from the text file's.
# The node options, the budget and the quota check are w-launch-20261224's; the bound files and the readback the kit's.
{
set -u
umask 077
MODE=${1:-}; M=${2:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
DEPLOY_FOLDER=/pscratch/sd/j/josephrb/c1g5-20261224-deploy-1
STAGE_FOLDER=/pscratch/sd/j/josephrb/c1g5-20261224-stage-1
WORK_FOLDER=/pscratch/sd/j/josephrb/c1g5-20261224-work
URL=https://github.com/josephbaileyy/MINERvA-OmniFold.git
NHOME=/global/homes/j/josephrb
JPATH=/usr/bin:/bin
# --- end of the block
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/c1-g5-launch-20261224
QUEUE=regular
NODES=1
ROWS_PER_NODE=1
MEMORY=220G
SLURM_TIME_LIMIT=01:30:00
EDGES_JOB_NAME=c1g5_edges
COUNT_JOB_NAME=c1g5_count
BASE_JOB_NAME=c1g5_base
REST_JOB_NAME=c1g5_rest
READ_JOB_NAME=c1g5_read
NODE_H=1.5                # one node for the time limit: the most one job can cost
CAP_S=9000                # all of this package's jobs together: 2.5 node-hours (director, 24 December 2026)
NEED_KIB=5242880          # 5 GiB: the deploy, seven products and the logs
DEPLOY_CAP=4200           # files and folders in the sparse deploy
stop() { local rc=$1; shift; echo "STOP: $*"; exit "$rc"; }
echo "c1g5 login: mode=$MODE M=$M host=$(hostname) start=$(date -u +%FT%TZ)"
[ "$#" -eq 2 ] || stop 2 "usage: <mode> <M>"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop 2 "M is not 40 hex"
# what each job needs from the ones before it, and which bound file must be there
NEEDS=(); FILES=()
case "$MODE" in
  deploy) THIS_JOB=- ;;
  edges)  THIS_JOB=$EDGES_JOB_NAME ;;
  count)  THIS_JOB=$COUNT_JOB_NAME; NEEDS=(edges) ;;
  base)   THIS_JOB=$BASE_JOB_NAME; NEEDS=(edges); FILES=(c1-config-v2.json) ;;
  rest)   THIS_JOB=$REST_JOB_NAME; NEEDS=(edges base); FILES=(c1-config-v2.json) ;;
  read)   THIS_JOB=$READ_JOB_NAME; NEEDS=(edges count base rest); FILES=(c1-config-v2.json products.sha256) ;;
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
T=$(mktemp -d "${TMPDIR:-/tmp}/c1g5.XXXXXX") || stop 3 "mktemp -d"
trap 'rm -rf -- "${T:?}"' EXIT
cat > "$T/bound.sha256" <<'SUMS'
edaf738fe1f8cc000e5da1359ae18c0e15489840cffa38252d1d3fd069610293  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/c1-g5-launch-20261224/job.sh
f4aa7ebaa66f2e2cccb6033d816d22eff461034bbf7b351603d6f0861c3b732c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/c1-g5/c1-config-v1.json
def4c67cfb59f5ae917f86d2745416b172be6aca3764eba11f3d116db4621d9d  docs/orchestration/state/s5p/stage1/stage1_inspect.json
0daa7cd8a677a38a9a489d033f5052e5a78d05b52abc3e968228131d462c2846  docs/orchestration/state/s5p/stage2/stage2_receipt.json
d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93  docs/orchestration/state/s5c/contract.json
84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c  docs/orchestration/state/s5e/cand/assess_receipt.json
f6d3791c78154e315f33e42203dcdbedc342335a77a8bbb52ff2c5df42cbe115  docs/orchestration/state/s5e/contract-amendment-3-candidate-R-and-assessment.json
93f5f2e1c4dc8d52e30aca642e24fc1b714c1edf8a892f82a204708a2ed8f9dd  docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json
b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89  nd-unfolding/pv-ladder/readouts/h2_definition.json
74a4ed69c3fa9c4ae5b6866f36343212b8d3f903fddde6c7bd40c382c1167d56  2d-unfolding/unfold_2d_omnifold_unbinned.py
e1260e8dec2d39cb4653a8b4b02a198d04ea103d548a2d90b5f003f0b8044c35  nd-unfolding/adopt_unified_5d.py
7cce54018f2f2751599f4bddaf05979875f0ad6d1794c406ec03bad217664fb5  nd-unfolding/c1_g5_row.py
f151eb9dcf286e4ce0bd2d514f2e6b367591d6515445ab6f4930b20850af8c85  nd-unfolding/eavail_pion_mass.py
391fdc82d57357433c52c723599aec86a846564a83d09b70378d5c0fb7a3677b  nd-unfolding/estimator_stability_analyze.py
03b85a6fb5d9ee97cb4e489ee69186f208a4d7d8c261b40dd9d64e4e41b81415  nd-unfolding/estimator_stability_probe.py
439e92262c85a86b4aca6b7e368972d2cc0a12bca3c55eb02e5ec019b927965a  nd-unfolding/fb_pilot_edges.py
b55ea40d3691521248813b1702d7c3442aa7564e9956d1a8d211a1522371cd09  nd-unfolding/fb_pilot_gates.py
478316c13b2d902cebbb56e68c3e2762ecc49f57063a545ff87c0fdf9678e464  nd-unfolding/fb_pilot_probe.py
72fafe733e2e2f5a40497ebead904f19b671b1291efb0f4d0fc5fe0b4fa7b6b5  nd-unfolding/fb_pilot_s.py
0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2  nd-unfolding/fd_f0_regrade.py
75cb60531ea87f0738d26842183babbe16c3bdab9817548326492e7e675bd28c  nd-unfolding/flux_universe.py
f26dc758b4247577bcdc0c4ca340e3774b6e6cb3ec2048658abc57287a11dba2  nd-unfolding/fs4_c1_data.py
f797dff22648d2218390df09fff31c44a92689160c22a136ae483db3ac339e43  nd-unfolding/fs4_row_exit.py
0999ef93c4106879d94da16b60faecbfb762cbba951534fc87d3d5d43679f13f  nd-unfolding/fs4_t1_members.py
b316ba917f9cd9a334fab9028c7323376e389d2fb3632d7d6f8a0344cdaf35e3  nd-unfolding/g5_readout.py
24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582  nd-unfolding/omnifold_nn_core.py
11435361c800cbe08c823953403f731a4911cd19da86200841c30997d0121d29  nd-unfolding/p4_lib.py
c70319c06907d2e099cca908b012025b6343b5d52cf380444a2fcacb594ab976  nd-unfolding/project_cov_nd.py
b2e6785837470d8ea815061e39df071e007a48459eb6b178d84e86ec03bde471  nd-unfolding/rounding_mechanism_probe.py
b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7  nd-unfolding/s1_assemble.py
043f5234841a7f768523a2ca9f1a6f0aef0ee5f4c1cf99cac8b75b16cea12c27  nd-unfolding/s5c_assemble.py
e47f0d8f5677f53fe80f8d9d44b461788e0677992574877922b462d0e25ce37c  nd-unfolding/s5c_coverage.py
b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c  nd-unfolding/s5c_pseudo.py
3e0b3975c0893f1e7506359b1ea956d2beadc0025bc494afca4b4ba8d4c0b6df  nd-unfolding/s5c_samplesize.py
1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de  nd-unfolding/s5c_unfold.py
cc00829eb7baf2e64cbeb9165fd89a3ef232c54fdb7d354c3688542d6e73514a  nd-unfolding/s5e_analyze_candidate.py
bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7  nd-unfolding/s5e_candidate.py
6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f  nd-unfolding/s5e_deform.py
c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1  nd-unfolding/s5e_trace.py
029745a40c0b35edd313fd03c19ae1524d774f14ce4842e6e60728cbd69f9945  nd-unfolding/s5n_pseudo.py
789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab  nd-unfolding/s5p_nullexp.py
7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185  nd-unfolding/s5p_numerics.py
26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71  nd-unfolding/s5p_stage1_inspect.py
662d577a2a7e0b377c2a85cbb439ae06edc8bb5770699b03edb6fa42fde0a189  nd-unfolding/s5p_stage2_analyze.py
40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913  nd-unfolding/s5p_truths.py
805a00063a6136e25c6f8f57d228ec996c85a9bc997981632643baeee6c13d80  nd-unfolding/s5p_universe.py
2161e7ca3c5bbacdac69b6b59456c8a5d5fba2e4b9c3047a531d6467f01b6d22  nd-unfolding/seed_offset_policy.py
c5ab5ca49e9b766140f26891a33b5665099daee33816f3a0247a23869a884267  nd-unfolding/unfold_nd_omnifold_unbinned.py
dde84d0a36b9bb7b2b747b27f3d6b3aa86e9bc004003d20a9f3ac0c0d6bb4977  nd-unfolding/uq_math.py
6f08a1b0e358c48340295eadf877a0ab538a4d3afcbf78092417df39a9c5d9cc  nd-unfolding/writer_temp.py
454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5  nd-unfolding/xsec_nd.py
6090dca4d191066fdcd768dd9770dd269e78b94f0c47a24cde66d9fbd3b71d64  nd-unfolding/z_assembly.py
1fbc7cf625e848cf55337a63525ac6e50a727cecb5a7174ae5dee78d10268c0f  nd-unfolding/z_contract.py
SUMS
NB=$(awk 'END { print NR }' "$T/bound.sha256")
[ "$NB" -gt 0 ] || stop 9 "the bound list is empty"
for f in ${FILES[@]+"${FILES[@]}"}; do
  grep -q "  $PKG/$f\$" "$T/bound.sha256" || stop 9 "mode $MODE needs $f among the bound files"
done
# The deploy's folders: those of C1's tests (fs4-t1-fleet-20261220/login_t1.sh, checked there against every file that the
# same programs open), less the ones for T1's queue and readout, plus this package's.
cat > "$T/cone.txt" <<'CONE'
2d-unfolding
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/c1-g5-launch-20261224
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/c1-g5
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-fix
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-package/newpins-20261208
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rounding-stability-20261106/pilot-fb/code7
docs/orchestration/state/s5c
docs/orchestration/state/s5e
docs/orchestration/state/s5n
docs/orchestration/state/s5p/stage1
docs/orchestration/state/s5p/stage2
lib
nd-unfolding/pv-ladder/readouts
nd-unfolding/uq_4d
unbinned_unfolding/python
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

boots() {   # boots <folder>: how many of the 100 bootstrap files are there. Scratch may delete a file 56 days after its last read
  ls "${DEPLOY_FOLDER%/*}/s5e-20260925/runs/cand/$1" 2>/dev/null | grep -cE '^boot_b([1-9]|[1-9][0-9]|100)\.npz$'
}

none_queued() {
  local s
  s=$(squeue --me -h -o '%i %j') || stop 3 "squeue"
  s=$(awk '$2 ~ /^c1g5_/' <<< "$s") || stop 3 "could not read squeue's rows"
  [ -z "$s" ] || stop 3 "a c1g5_ job is already queued: $s"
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
  echo "SUBMITTED JobId=$id JobName=$THIS_JOB QOS=$QUEUE NumNodes=$NODES TimeLimit=$SLURM_TIME_LIMIT"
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
  echo "bootstrap files for the reading: sigma $(boots dev/sigma) of 100, data $(boots assess/data/boot) of 100"
  mkdir "$STAGE_FOLDER" || stop 3 "mkdir $STAGE_FOLDER"
  echo "DEPLOY-OK M=$M deploy=$DEPLOY_FOLDER stage=$STAGE_FOLDER bound=$NB inodes=$nd"
else
  bound_ok
  [ -d "$STAGE_FOLDER" ] && [ ! -L "$STAGE_FOLDER" ] || stop 3 "no stage $STAGE_FOLDER (deploy first)"
  if [ "$MODE" = edges ]; then
    [ ! -e "$WORK_FOLDER" ] && [ ! -L "$WORK_FOLDER" ] || stop 3 "$WORK_FOLDER exists: the edges are built once"
  else
    [ -d "$WORK_FOLDER" ] && [ ! -L "$WORK_FOLDER" ] || stop 3 "no $WORK_FOLDER (edges first)"
  fi
  [ ! -e "$WORK_FOLDER/out/$MODE" ] || stop 3 "$WORK_FOLDER/out/$MODE exists: each step runs once"
  for s in ${NEEDS[@]+"${NEEDS[@]}"}; do [ -s "$WORK_FOLDER/out/$s/DONE" ] || stop 4 "step $s left no DONE"; done
  if [ "$MODE" = read ]; then   # without the data's 100, only V1 of the 16 cells is missing; it isn't gated
    [ "$(boots dev/sigma)" = 100 ] || stop 4 "dev/sigma does not hold its 100 bootstrap files"
    echo "data bootstrap files: $(boots assess/data/boot) of 100"
  fi
  none_queued
  ir=$(iris 2>&1) || stop 6 "iris failed"
  awk -v n="$NODE_H" '$1 == "m3246_g" {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
    || stop 6 "iris: $NODE_H node-hours are more than half of what m3246_g has left, or iris is unreadable"
  # What the package's jobs have used, whatever their end, plus this job's whole time limit must stay within the cap.
  used=$(sacct -X -n -P -S 2026-12-24 -u "${NHOME##*/}" -o JobName,ElapsedRaw,NNodes) || stop 3 "sacct failed"
  used=$(awk -F'|' '$1 ~ /^c1g5_/ {if ($2 !~ /^[0-9]+$/ || $3 !~ /^[0-9]+$/) bad=1; s += $2*$3} END {if (bad) exit 1; print s+0}' <<< "$used") \
    || stop 6 "could not read the package's own jobs"
  limit=$(awk -F: '{print $1*3600 + $2*60 + $3}' <<< "$SLURM_TIME_LIMIT")
  echo "node-seconds: used $used, this job at most $((limit * NODES)), cap $CAP_S"
  [ $((used + limit * NODES)) -le "$CAP_S" ] || stop 6 "over the cap of $CAP_S node-seconds: tell the director"
  [ "$MODE" != edges ] || mkdir "$WORK_FOLDER" "$WORK_FOLDER/out" "$WORK_FOLDER/closed" || stop 3 "mkdir $WORK_FOLDER"
  submit -A m3246_g -C gpu --gpus-per-node=4 --exclusive --no-requeue -q "$QUEUE" --nodes="$NODES" --time="$SLURM_TIME_LIMIT" \
    --mem="$MEMORY" --job-name="$THIS_JOB" --output="$STAGE_FOLDER/slurm-%j.out" --error="$STAGE_FOLDER/slurm-%j.err" \
    "$DEPLOY_FOLDER/$PKG/job.sh" "$MODE" "$DEPLOY_FOLDER" "$M" "$WORK_FOLDER" "$ROWS_PER_NODE" "$MEMORY" "$SLURM_TIME_LIMIT"
  echo "SUBMIT-OK mode=$MODE M=$M"
fi
echo "end=$(date -u +%FT%TZ)"
exit
}
