#!/bin/bash
# The match of the missed events with their true weights: the login step, sent on stdin as `bash -s submit`. Derived from unfold2d-20261226's.
# In order: the queue against the fence, cov2d's jobs, the m5425 balance and the scratch room, all before the first write; one new folder on scratch
# and one in the project space, for the map; one sparse clone at the pinned commit, checked; the inputs' sizes (nothing opens them here); the job's
# Python and the tests of its programs; ONE held job (missmap, one CPU node, 0:30), read back, then released. Any failure from sbatch on cancels that
# job, by name if sbatch gave no number. Only the tests' own folder in memory is deleted.
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
C=a4ee6c992d1b2f51e67bf9ee72661d3e7fac19c1 # the commit with these programs
SHM=/dev/shm
J=missmap; ACC=m5425; TL=00:30:00; NODE_H=0.5
NEED_KIB=1258291; NEED_INODES=150                  # 1.2 GiB, 150 files and folders: the clone with the repository's history (0.8 GB), report, logs
CFS=/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226   # the map: 0.17 GB
MAX_KIB=19756849561; MAX_INODES=9200000            # the director's limits on scratch, this run included
FENCE="cov2d small139 purity139 met_ missmap"
FILES="setup_salloc_env.sh
nd-unfolding/s1_assemble.py
nd-unfolding/s5p_stage1_inspect.py
nd-unfolding/pv-ladder/readouts/h2_definition.json
nd-unfolding/missed_event/miss_map.py
nd-unfolding/missed_event/miss_job.py
nd-unfolding/missed_event/test_miss_map.py
nd-unfolding/missed_event/test_miss_job.py
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211/inputs-139.json
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/match/job.sh
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/match/inputs.txt"
INPUTS_SHA=f75abee6ee9472ddb55df36897ac2e1df97899c0765394ab62e4bfa1d185c174   # inputs.txt: the full paths of all files the job opens on scratch, for cov2d's fence
BANK=$P/eav139-b1-run2/out/bank_v2
umask 077
[ "$#" -eq 1 ] && [ "$1" = submit ] || { echo "STOP usage: submit"; exit 2; }
JOB=; SENT=; TT=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
  [[ $TT == "$SHM"/missmap-test.* ]] && rm -rf -- "$TT"
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|GIT_*|PYTHON*|OMP_*|MKL_*|OPENBLAS_*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1   # the job inherits both, so the clone stays clean
PW=$P/missmap-$(date -u +%Y%m%dT%H%M%SZ); W=$PW/code; OUT=$PW/run; STORE=$CFS/${PW##*/}
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
old=$(compgen -G "$P/missmap-*/run/log") && stop "this job has already started: $old"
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
[ -d "$CFS" ] || mkdir "$CFS" || stop "could not make $CFS"
mkdir "$STORE" || stop "could not make $STORE"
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
# cv.npz and the two weight files of each variation, by their names in the manifest; the job compares every sum
in=$(python3 -I -c 'import json, sys
n = [x["name"][8:] for x in json.load(open(sys.argv[1]))["inputs"] if x["name"].startswith("bank_v2/")]
print("\n".join(x for x in n if x == "cv.npz" or x.endswith(("_wt.npy", "_tdw.npy"))))' "$W/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211/inputs-139.json") || stop "the manifest"
[ "$(wc -l <<< "$in")" -eq 335 ] || stop "the manifest names $(wc -l <<< "$in") files, not 335"
list=$W/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/match/inputs.txt
[ "$(sha256sum < "$list")" = "$INPUTS_SHA  -" ] || stop "inputs.txt has another checksum"
[ "$(sed 's,^,/pscratch/sd/j/josephrb/eav139-b1-run2/out/bank_v2/,' <<< "$in")" = "$(cat "$list")" ] || stop "inputs.txt doesn't name the manifest's files"
sum=0; for f in $in; do s=$(stat -L -c %s "$BANK/$f") && [ -f "$BANK/$f" ] || stop "no input $BANK/$f"; sum=$((sum + s)); done
echo "inputs: 335 files, $sum bytes, in $BANK"
# The tests of the programs, with the job's Python and their folder in memory. All of it is made-up data.
TT=$(mktemp -d "$SHM/missmap-test.XXXXXX") || { TT=; stop "mktemp"; }
( source "$W/setup_salloc_env.sh" > "$PW/logs/env.log" 2>&1; unset PYTHONPATH
  export TMPDIR=$TT OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
  for t in missed_event/test_miss_map.py:15 missed_event/test_miss_job.py:5; do
    log=$PW/logs/$(basename "${t%:*}" .py).log
    timeout 300 python3 -I -B "$W/nd-unfolding/${t%:*}" > "$log" 2>&1; rc=$?; echo "== ${t%:*} rc=$rc"; tail -n 200 "$log"
    [ "$rc" -eq 0 ] && grep -q "^Ran ${t#*:} tests " "$log" && [ "$(tail -n 1 "$log")" = OK ] || exit 1
  done ) || stop "the tests did not pass; nothing was submitted"
rm -rf -- "$TT"; TT=
clean "after the tests"
fenced
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$W/docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/missed-weights-20261226/match/job.sh" "$W" "$C" "$OUT" "$STORE") \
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
echo "SUBMITTED job=$JOB PW=$PW STORE=$STORE"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
