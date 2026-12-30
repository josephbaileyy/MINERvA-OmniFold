#!/bin/bash
# The run in pT and p-parallel, the coverage test, the draws for the clipping: the login step, sent on stdin as `bash -s submit`. Written by cover/mk_cover.py.
# In order: the queue against the fence, cov2d's jobs, the m5425 balance and the scratch room, all before the first write; one new folder on scratch; one sparse
# clone at the merge commit, checked; the inputs' sizes (nothing opens them here); the job's Python and the tests of its programs; ONE held array job (fv2d_coverclip,
# 1 CPU node(s), 01:00:00), read back, then released. Any failure from sbatch on cancels that job, by name if sbatch gave no number. Only the tests' own folder in memory is deleted.
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
C=639f9e984ed64dd8c58e7b0d063dbe0c82e710ef # the commit with these programs
SHM=/dev/shm
J=fv2d_coverclip; ACC=m5425; TL=01:00:00; NODE_H=1
NEED_KIB=2097152; NEED_INODES=250                  # 2 GiB, 250 files and folders: the clone with the repository's history (0.8 GB), small products, logs
MAX_KIB=19756849561; MAX_INODES=9200000            # the director's limits on scratch, this run included
FENCE="cov2d small139 purity139 met_ fv2d_coverclip"
FILES="setup_salloc_env.sh
2d-unfolding/unfold_2d_omnifold_unbinned.py
2d-unfolding/cov2d/cov2d.py
2d-unfolding/cov2d/cov2d_receipt.py
2d-unfolding/uq/coverage_fixed_truth/score_coverage.py
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/clip/clip_probe.py
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/clip/clip_probe2.py
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-own-20261227/own139.json
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs2d-20261226/products.tsv
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/inputs/weights139.json
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/inputs/manifest139.txt
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223/inputs/inputs139.json
nd-unfolding/ensemble/ens_capture.py
nd-unfolding/ensemble/ens_ll5d_b.py
nd-unfolding/ensemble/ensemble_common.py
nd-unfolding/ensemble/ensemble_data.py
nd-unfolding/ensemble/fixval/ens_identity.py
nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py
nd-unfolding/ensemble/fixval/ens_ll5d_fix.py
nd-unfolding/ensemble/fixval/fixval_core.py
nd-unfolding/ensemble/ll5d139/bind139.py
nd-unfolding/ensemble/ll5d139/ens_ll5d_139.py
nd-unfolding/ensemble/ll5d139/own139.py
nd-unfolding/ensemble/ll5d139/table139.py
nd-unfolding/ensemble/ll5d139/pins139.json
nd-unfolding/ensemble/ll5d139/world139.json
nd-unfolding/ess_e/ess_capture.py
nd-unfolding/evw5d/evw5d.py
nd-unfolding/fd_1b_c2.py
nd-unfolding/fd_1b_diag.py
nd-unfolding/fd_1b_inv.py
nd-unfolding/fd_1b_mc.py
nd-unfolding/fd_1b_null.py
nd-unfolding/fd_1b_score.py
nd-unfolding/fd_1b_tasks.py
nd-unfolding/fd_1b_toys.py
nd-unfolding/fd_f1_tasks.py
nd-unfolding/flux_universe.py
nd-unfolding/ll5d.py
nd-unfolding/ll5d_b.py
nd-unfolding/ll5d_ctl.py
nd-unfolding/omnifold_nn_core.py
nd-unfolding/s1_assemble.py
nd-unfolding/s5c_pseudo.py
nd-unfolding/s5c_unfold.py
nd-unfolding/s5e_candidate.py
nd-unfolding/s5e_deform.py
nd-unfolding/s5e_trace.py
nd-unfolding/s5n_pseudo.py
nd-unfolding/s5p_nullexp.py
nd-unfolding/s5p_numerics.py
nd-unfolding/s5p_stage1_inspect.py
nd-unfolding/s5p_truths.py
nd-unfolding/s5p_universe.py
nd-unfolding/writer_temp.py
nd-unfolding/xsec_nd.py
nd-unfolding/pv-ladder/pvl_lib.py
nd-unfolding/pv-ladder/pvl_unfold.py
nd-unfolding/pv-ladder/readouts/h2_definition.json
nd-unfolding/one_program/chosen_variables.py
nd-unfolding/one_program/generator_ratio.py
nd-unfolding/one_program/paired_replica.py
nd-unfolding/one_program/part_replica.py
nd-unfolding/few_vars/fv_member.py
nd-unfolding/few_vars/pseudo_2d.py
nd-unfolding/few_vars/pseudo_batch.py
nd-unfolding/few_vars/pseudo_clip.py
nd-unfolding/few_vars/pseudo_read.py
nd-unfolding/few_vars/pseudo_readout.py
nd-unfolding/few_vars/test_pseudo_clip.py
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/covariance/cov_2d.py
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/runs.tsv
nd-unfolding/build_cresp.py
nd-unfolding/fd_ct_5b_audit.py
nd-unfolding/fd_ct_period_inputs.py
nd-unfolding/fd_ct_periods.py
nd-unfolding/fd_ct_readers.py
nd-unfolding/fd_f0_regrade.py
nd-unfolding/v2_cresp.py
nd-unfolding/v2_own_weights.py
nd-unfolding/v2_run_periods.py
nd-unfolding/v2_s1_assemble.py
nd-unfolding/v2_union_cells.py
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/cover/sbatch_clip.sh"
INPUTS="/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz /pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz /pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/sorted_NuEConstraint_FHC_RHC_IMD.txt /pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/flux_universes.npz /global/cfs/cdirs/m3246/josephrb/missed-weights-20261226/missmap-20261227T011354Z/miss_map.npz"
umask 077
[ "$#" -eq 1 ] && [ "$1" = submit ] || { echo "STOP usage: submit"; exit 2; }
JOB=; SENT=; TT=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
  [[ $TT == "$SHM"/fv2d-test.* ]] && rm -rf -- "$TT"
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|GIT_*|PYTHON*|OMP_*|MKL_*|OPENBLAS_*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1   # the job inherits both, so the clone stays clean
PW=$P/fv2d-coverclip-$(date -u +%Y%m%dT%H%M%SZ); W=$PW/code; OUT=$PW/run
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
old=$(compgen -G "$P/fv2d-coverclip-*/run/log/part-*") && stop "this test's job has already started: $old"
fenced() {   # stops if a queued or running job's name starts with one of FENCE's names
  local sq n
  sq=$(squeue --me -h -o '%j') || stop "squeue failed"
  echo "squeue: [$(tr '\n' ' ' <<< "$sq")]"
  for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
}
fenced
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
ir=$(iris 2>&1) || stop "iris failed"
awk -v n="$NODE_H" -v a="$ACC" '$1 == a {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
room=$(awk 'NR==1 && NF>=8 {u=$2; f=$6; gsub(/\*/,"",u); gsub(/\*/,"",f)
  if ($3 > 0 && $7 > 0 && u ~ /^[0-9]+$/ && f ~ /^[0-9]+$/) printf "%d %d %d %d", u, f, $3-u, $7-f}' <<< "$q")
echo "scratch: [$room] KiB used, files used, KiB free, files free"
[[ $room =~ ^([0-9]+)\ ([0-9]+)\ ([0-9]+)\ ([0-9]+)$ ]] || stop "the scratch quota is unreadable or already exceeded"
[ "${BASH_REMATCH[3]}" -ge "$NEED_KIB" ] && [ "${BASH_REMATCH[4]}" -ge "$NEED_INODES" ] || stop "the scratch room is under $NEED_KIB KiB or $NEED_INODES files"
[ $(( BASH_REMATCH[1] + NEED_KIB )) -le "$MAX_KIB" ] && [ $(( BASH_REMATCH[2] + NEED_INODES )) -le "$MAX_INODES" ] \
  || stop "with this run, scratch would be above $MAX_KIB KiB or $MAX_INODES files"   # what other lanes have reserved is in cov2d's sum, not here
mkdir "$PW" "$PW/logs" "$PW/tmp" "$OUT" "$OUT/log" || stop "could not make $PW"
export SCRATCH=$PW   # setup_salloc_env.sh sets TMPDIR to $SCRATCH/tmp, here and in the job: no temporary file outside PW
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
git -c core.hooksPath=/dev/null clone --quiet --no-checkout "$URL" "$W" || stop "clone"
sed 's,^,/,' <<< "$FILES" | git -C "$W" -c core.hooksPath=/dev/null sparse-checkout set --no-cone --no-sparse-index --stdin \
  && git -C "$W" -c core.hooksPath=/dev/null checkout --quiet --detach "$C" || stop "checkout"
clean() {   # clean <when>: the clone is at C, holds exactly FILES, and nothing was written into it
  local h st have
  h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain --ignored --untracked-files=all) || stop "could not read the clone"
  [ "$h" = "$C" ] && [ -z "$st" ] || stop "$1: the clone is not clean at $C: $st"
  have=$(cd "$W" && find . -path ./.git -prune -o -type f -printf '%P\n' | LC_ALL=C sort) && [ "$have" = "$(LC_ALL=C sort <<< "$FILES")" ] || stop "$1: the clone's files are not the listed ones"
}
clean "after the checkout"
echo "clone head=$C clean, files and folders=$(find "$W" -xdev | wc -l)"
for f in $INPUTS; do [ -f "$f" ] && stat -L -c 'input bytes=%s %n' "$f" || stop "no input $f"; done
# The tests of the programs, with the job's Python and their folder in memory. All of it is made-up data.
TT=$(mktemp -d "$SHM/fv2d-test.XXXXXX") || { TT=; stop "mktemp"; }
( source "$W/setup_salloc_env.sh" > "$PW/logs/env.log" 2>&1; unset PYTHONPATH
  export TMPDIR=$TT OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
  python3 -I -B -c 'import sys; sys.path.insert(0, sys.argv[1]); import flux_universe; print("== flux_universe.py is there")' "$W/nd-unfolding" || exit 1
  for t in few_vars/test_pseudo_clip.py:9; do
    log=$PW/logs/$(basename "${t%:*}" .py).log
    timeout 300 python3 -I -B "$W/nd-unfolding/${t%:*}" > "$log" 2>&1; rc=$?; echo "== ${t%:*} rc=$rc"; tail -n 200 "$log"
    [ "$rc" -eq 0 ] && grep -q "^Ran ${t#*:} tests " "$log" && [ "$(tail -n 1 "$log")" = OK ] || exit 1
  done ) || stop "the tests did not pass; nothing was submitted"
rm -rf -- "$TT"; TT=
clean "after the tests"
fenced
SENT=1
b=$(sbatch --parsable --hold --array=0 -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch,cfs -q regular -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%a.out" -e "$PW/logs/job-%a.err" "$W/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/unfold2d-20261226/cover/sbatch_clip.sh" "$W" "$C" "$OUT" 9000 120) \
  || stop "sbatch failed and printed [$b]"         # JOB is still empty here and on the next line, so stop cancels by name
b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b]"
JOB=$b
echo "$JOB" > "$PW/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv == *" ArrayTaskId=0 "* ]] \
  || stop "job $JOB is not a held array 0-0 of single regular CPU nodes"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "job $JOB $J regular $TL array=0 -"           # the task list, for cov2d's guard
echo "SUBMITTED job=$JOB PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
