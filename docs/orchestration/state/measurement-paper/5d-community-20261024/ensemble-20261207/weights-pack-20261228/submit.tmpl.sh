#!/bin/bash
# The per-event weights of version 2 for the release, packed: the login step, sent on stdin as `bash -s submit`. submit_remote.sh is written by
# mk_launch.py from submit.tmpl.sh and carries the package's files; the list and three small number files are in base64. There is no clone and no
# download. The h5py wheel (4.5 MB) follows this script on stdin: the braces make bash read the whole script first, and then the script reads the
# wheel. Nothing is installed.
# In order: the queue against the fence, cov2d's jobs, the m5425 balance, the room in the project space and on scratch, that the target folder isn't there,
# all before the first write; one new run folder with the files, each checked against its sum; every listed input is there; the programs' tests on
# made-up files; ONE held job (weights_pack, two CPU nodes), read back, then released. It opens no input and writes nothing in the project space.
# Any failure from sbatch on cancels that job, by name if sbatch gave no number.
{
P=/pscratch/sd/j/josephrb
SHM=/dev/shm
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
STORE=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228
WHEEL_BYTES=4509058
ENDED=wpack-20261228T000824Z                      # the first try, job 64039976: it stopped while packing. sacct below shows that it has ended
J=weights_pack; ACC=m5425; TL=01:00:00; NODE_H=2
NEED_KIB=20480; NEED_INODES=40                     # 20 MiB, 40 files on scratch; it writes 8 MB in about 25
MAX_KIB=19756849561; MAX_INODES=9200000            # the director's limits on scratch, this run included
CFS_GB=5370; CFS_FILES=750120                      # free in the project space before: 250 GB for this job, and 5,120 GB and 750,000 files stay free
FENCE="cov2d weights_pack"
NTESTS=@@NTESTS@@
umask 077
[ "$#" -eq 1 ] && [ "$1" = submit ] || { echo "STOP usage: submit"; exit 2; }
JOB=; SENT=; TT=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
  [[ $TT == "$SHM"/wpack-test.* ]] && rm -rf -- "$TT"
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|PYTHON*|OMP_*|MKL_*|OPENBLAS_*|HDF5_*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
PW=$P/wpack-$(date -u +%Y%m%dT%H%M%SZ)
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW STORE=$STORE"
old=$(compgen -G "$P/wpack-*/job.jobid" | grep -vxF "$P/$ENDED/job.jobid")
[ -z "$old" ] || stop "this job was already submitted: $old"
[ ! -e "$STORE" ] && [ ! -L "$STORE" ] || stop "$STORE is there already"
[ -d "${STORE%/*}" ] || stop "no ${STORE%/*}"
fenced() {   # stops if a queued or running job's name starts with one of FENCE's names
  local sq n
  sq=$(squeue --me -h -o '%j') || stop "squeue failed"
  echo "squeue: [$(tr '\n' ' ' <<< "$sq")]"
  for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
}
fenced
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^(cov2d|weights_pack)/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job or an earlier one of this step is unended: $cv"
ir=$(iris 2>&1) || stop "iris failed"
awk -v n="$NODE_H" -v a="$ACC" '$1 == a {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
cq=$(timeout 120 cfsquota m3246 2>&1) && awk -v g="$CFS_GB" -v f="$CFS_FILES" '$1 == "m3246" {k++; ok = ($2 ~ /^[0-9]+$/ && $3 ~ /^[0-9]+$/ && $5 ~ /^[0-9]+$/ && $6 ~ /^[0-9]+$/ && $3 - $2 >= g && $6 - $5 >= f); print} END {exit !(k == 1 && ok)}' <<< "$cq" \
  || stop "the project space has less than $CFS_GB GB or $CFS_FILES files free, or cfsquota is unreadable: $cq"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
room=$(awk 'NR==1 && NF>=8 {u=$2; f=$6; gsub(/\*/,"",u); gsub(/\*/,"",f)
  if ($3 > 0 && $7 > 0 && u ~ /^[0-9]+$/ && f ~ /^[0-9]+$/) printf "%d %d %d %d", u, f, $3-u, $7-f}' <<< "$q")
echo "scratch: [$room] KiB used, files used, KiB free, files free"
[[ $room =~ ^([0-9]+)\ ([0-9]+)\ ([0-9]+)\ ([0-9]+)$ ]] || stop "the scratch quota is unreadable or already exceeded"
[ "${BASH_REMATCH[3]}" -ge "$NEED_KIB" ] && [ "${BASH_REMATCH[4]}" -ge "$NEED_INODES" ] || stop "the scratch room is under $NEED_KIB KiB or $NEED_INODES files"
[ $(( BASH_REMATCH[1] + NEED_KIB )) -le "$MAX_KIB" ] && [ $(( BASH_REMATCH[2] + NEED_INODES )) -le "$MAX_INODES" ] \
  || stop "with this run, scratch would be above $MAX_KIB KiB or $MAX_INODES files"   # what other lanes have reserved is in cov2d's sum, not here
mkdir "$PW" "$PW/code" "$PW/logs" "$PW/run" && cd "$PW/code" || stop "could not make $PW"
@@FILES@@
timeout 300 head -c "$WHEEL_BYTES" > h5py.whl && [ "$(stat -c %s h5py.whl)" = "$WHEEL_BYTES" ] || stop "the h5py wheel did not follow the script whole"
sha256sum -c --strict SHA256SUMS || stop "a file of the package did not arrive as sent"
s=$(sha256sum < SHA256SUMS) && SUMS=${s%% *} && [[ $SUMS =~ ^[0-9a-f]{64}$ ]] || stop "SHA256SUMS"
chmod 0400 ./* && chmod 0500 job.sh . || stop "chmod"
cd / || stop "cd"
n=0
while IFS= read -r f; do case $f in "$STORE"/*) ;; *) [ -f "$f" ] && [ -r "$f" ] || stop "no input $f"; n=$((n + 1)) ;; esac
done < <(cut -d' ' -f 3 "$PW/code/central-table.txt"; tail -n +2 "$PW/code/list.tsv" | awk -F'\t' '{print $4; sub(/!.*/, "", $8); print $8; if ($6 != "central") print $6; if ($10 != "-") print $10}' | LC_ALL=C sort -u)
echo "inputs: $n files are there"; [ "$n" -gt 2 ] || stop "the list of the inputs"
TT=$(mktemp -d "$SHM/wpack-test.XXXXXX") || { TT=; stop "mktemp"; }
mkdir "$TT/lib" "$TT/tmp" && "$PY" -I -m zipfile -e "$PW/code/h5py.whl" "$TT/lib" || stop "the h5py wheel can't be unpacked"
( export PYTHONPATH=$TT/lib TMPDIR=$TT/tmp OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
  timeout 300 "$PY" -s -B "$PW/code/test_pack.py" ) > "$PW/logs/tests.log" 2>&1; rc=$?
echo "== tests rc=$rc"; tail -n 60 "$PW/logs/tests.log"
[ "$rc" -eq 0 ] && grep -q "^Ran $NTESTS tests " "$PW/logs/tests.log" && [ "$(tail -n 1 "$PW/logs/tests.log")" = OK ] || stop "the tests did not pass; nothing was submitted"
rm -rf -- "$TT"; TT=
fenced
SENT=1
b=$(sbatch --parsable --hold -A "$ACC" -q regular -C cpu -N 2 --exclusive --licenses=scratch,cfs --no-requeue -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$PW/code/job.sh" "$PW" "$SUMS") \
  || stop "sbatch failed and printed [$b]"         # JOB is still empty here and on the next line, so stop cancels by name
b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch printed [$b]"
JOB=$b
echo "$JOB" > "$PW/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=2(-2)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held regular job on two nodes"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB PW=$PW STORE=$STORE"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
}
