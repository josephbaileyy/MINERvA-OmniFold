#!/bin/bash
# The larger GENIE and NuWro samples: the login step, sent on stdin as `bash -s submit`. Written by mk_gensamples.py from ../measure/submit_remote.sh.
# In order: the queue against the fence, cov2d's jobs, the m5425 balance and the scratch room, all before the first write; one new folder; one sparse
# clone at a fixed commit, checked; the inputs' sizes (nothing opens it here); the tests of the job, with stand-ins; ONE held job (gensamples, one
# CPU node, 3:00), read back, then released. Any failure from sbatch on cancels that job, by name if sbatch gave no number. Only the tests' own folder in memory is deleted.
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
C=404e637096d63844aa21c306e6c6d85a058cf4ac         # the programs, their tests and the list of processes
SHM=/dev/shm
J=gensamples; ACC=m5425; TL=03:00:00; NODE_H=3.0
NEED_KIB=5242880; NEED_INODES=300                  # 5 GiB, 300 files, far more than it needs, because the events stay in the node's memory
MAX_KIB=19864223744; MAX_INODES=9200000            # the director's limits on scratch for the larger samples (18.5 TiB), this run included
FENCE="cov2d gensamples"
FILES="setup_salloc_env.sh
3d-unfolding/genie/nuwro_to_flat_5d.C
3d-unfolding/genie/setup_genie.sh
3d-unfolding/genie/setup_nuwro.sh
3d-unfolding/genie/larger_samples/inputs.sha256
3d-unfolding/genie/larger_samples/plan.tsv
3d-unfolding/genie/larger_samples/plan_pieces.py
3d-unfolding/genie/larger_samples/sbatch_gensamples.sh
3d-unfolding/genie/larger_samples/test_fill_sums.py
3d-unfolding/genie/larger_samples/test_gensamples.py
2d-unfolding/unfold_2d_omnifold_unbinned.py
3d-unfolding/genie/gen5d_flux_reweight.py
3d-unfolding/genie/gen5d_flux_supplement.py
3d-unfolding/genie/gen_to_xsec5d.py
3d-unfolding/genie/gen_to_xsec_eavailW.py
3d-unfolding/genie/genie_to_xsec3d.py
3d-unfolding/genie/gibuu_to_xsec3d.py
3d-unfolding/genie/gibuu_to_xsec_eavailW.py
3d-unfolding/genie/gst_reader.py
3d-unfolding/genie/larger_samples/compare_today.py
3d-unfolding/genie/larger_samples/fill_sums.py
3d-unfolding/genie/larger_samples/slice_flux.py
3d-unfolding/unfold_3d_omnifold_unbinned.py
3d-unfolding/xsec_3d.py
measurement-paper/phase1/mp3b/mp3b_build.py
measurement-paper/phase1/mp3c/mp3c_build.py
measurement-paper/phase1/mp3c/mp3c_card.py
measurement-paper/phase1/mp3c/mp3c_probe.py
measurement-paper/phase1/mp5/mp5_genie.py
nd-unfolding/fd_gencmp_kin.py
nd-unfolding/fd_gencmp_rebuild.py
nd-unfolding/s5p_stage1_inspect.py
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp/receipts/d_card.sh
docs/orchestration/state/v2-5d-20261222/flux-tail-20261223/flux_phi_t.json"
POOLS=$P/measurement-paper/phase1/mp5/run/pool
SPLINES=/global/cfs/cdirs/m3246/josephrb/genie-splines-copy-20261229T084428Z/gxspl_CH.xml.gz
INPUTS="$SPLINES $POOLS/pool_b0.npy $POOLS/pool_b1.npy $POOLS/pool_b2.npy $POOLS/pool_b3.npy $POOLS/pool_b4.npy $POOLS/pool_b5.npy"
umask 077
[ "$#" -eq 1 ] && [ "$1" = submit ] || { echo "STOP usage: submit"; exit 2; }
JOB=; SENT=; TT=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
  [[ $TT == "$SHM"/gensamples-test.* ]] && rm -rf -- "$TT"
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|GIT_*|PYTHON*|OMP_*|MKL_*|OPENBLAS_*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1   # the job inherits both, so the clone stays clean
PW=$P/gensamples-$(date -u +%Y%m%dT%H%M%SZ); W=$PW/code; OUT=$PW/run
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
old=$(compgen -G "$P/gensamples-*/run/log") && stop "this test's job has already started: $old"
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
mkdir "$PW" "$PW/logs" "$PW/tmp" "$OUT" || stop "could not make $PW"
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
TT=$(mktemp -d "$SHM/gensamples-test.XXXXXX") || { TT=; stop "mktemp"; }
( source "$W/setup_salloc_env.sh" > "$PW/logs/env.log" 2>&1; unset PYTHONPATH
  export TMPDIR=$TT OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
  for t in larger_samples/test_gensamples.py:13 larger_samples/test_fill_sums.py:10; do
    log=$PW/logs/$(basename "${t%:*}" .py).log
    timeout 300 python3 -I -B "$W/3d-unfolding/genie/${t%:*}" > "$log" 2>&1; rc=$?; echo "== ${t%:*} rc=$rc"; tail -n 200 "$log"
    [ "$rc" -eq 0 ] && grep -q "^Ran ${t#*:} tests " "$log" && [ "$(tail -n 1 "$log")" = OK ] || exit 1
  done ) || stop "the tests did not pass; nothing was submitted"
rm -rf -- "$TT"; TT=
clean "after the tests"
fenced
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch,cfs -q regular -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$W/3d-unfolding/genie/larger_samples/sbatch_gensamples.sh" "$W" "$C" "$OUT") \
  || stop "sbatch failed and printed [$b]"         # JOB is still empty here and on the next line, so stop cancels by name
b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b]"
JOB=$b
echo "$JOB" > "$PW/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held regular CPU node"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
