#!/bin/bash
# Steps 0 and A of the rerun on MINERvA's new event files (step-a-launch): the login step, sent on stdin as `bash -s submit`.
# In order: the queue, cov2d's jobs, the m5425 balance and the scratch room; one sparse clone at M with the job's package and step P's tools, checked;
# the empty folder that the job wants; ONE held job on a whole CPU node in the regular queue, read back, then released.
# Any failure from sbatch on cancels that job, by name if sbatch gave no number. Nothing is deleted. None of our event files is looked at or opened.
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
M=d982b33e8633f4e5b6714e5a9780d36c8861b028
J=stepa_tables2; ACC=m5425
TL=03:30:00; NODE_H=3.5                            # one whole node for 3.5 h; the signed limit
W=$P/stepa-t2; STAGE=$W-stage; DM=$W-code          # the job script fixes the first name
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101
SUMS_SHA=cc1e911f8387e4901399920c0c683f0e17a380fe0e54aa305a0d89294c63a387        # step-a/PACKAGE.sha256
NEED_KIB=20971520; NEED_INODES=3000                # 20 GiB: 0.75 GiB of clone, and the tables, estimated at 12 GiB; 1,921 tables
INODE_CAP=150                                      # the clone (README); more is a STOP
umask 077
[ "$#" -eq 1 ] && [ "$1" = submit ] || { echo "STOP usage: submit"; exit 2; }
JOB=; SENT=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$JOB" ]; then timeout 20 scancel "$JOB" && echo "cancelled $JOB" || echo "CANCEL FAILED $JOB: tell cov2d and the director"
  elif [ -n "$SENT" ]; then   # sbatch was called and gave no job number, but the job may exist
    timeout 20 scancel -u josephrb -n "$J" && echo "cancelled any job named $J; look for one before anything else" \
      || echo "CANCEL FAILED by name $J: tell cov2d and the director"; fi
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
for v in $(compgen -e); do case "$v" in
  SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;;
  SQUEUE_*|SACCT_*|SCANCEL_*|SCONTROL_*|SLURM_CLUSTERS|SLURM_TIME_FORMAT|GIT_*) echo "login env: $v unset here"; unset "$v" ;;
esac; done
echo "host=$(hostname) start=$(date -u +%FT%TZ) W=$W"
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
echo "squeue: [$(tr '\n' ';' <<< "$sq")]"
awk -v j="$J" '$2 == j {f=1} END {exit f}' <<< "$sq" || stop "a $J job is queued or running"
awk '$2 ~ /^cov2d/ {f=1} END {exit f}' <<< "$sq" || stop "a cov2d job is queued or running"       # also the accounting below: each can lack what the other has
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State,ElapsedRaw) || stop "sacct failed"
old=$(awk -F'|' -v j="$J" '$2 == j && $4 != "0"' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$old" ] || stop "a $J job has already started: $old"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
for d in "$W" "$STAGE" "$DM"; do [ ! -e "$d" ] && [ ! -L "$d" ] || stop "$d exists"; done
ir=$(iris 2>&1) || stop "iris failed"
awk -v n="$NODE_H" -v a="$ACC" '$1 == a {k++; ok = ($4 ~ /^[0-9]+([.][0-9]+)?$/ && $5 ~ /^[0-9]+([.][0-9]+)?$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
room=$(awk 'NR==1 && NF>=8 {u=$2; f=$6; gsub(/\*/,"",u); gsub(/\*/,"",f)
  if ($3 ~ /^[1-9][0-9]*$/ && $7 ~ /^[1-9][0-9]*$/ && u ~ /^[0-9]+$/ && f ~ /^[0-9]+$/) print $3-u, $7-f}' <<< "$q")
echo "scratch room: [$room] KiB and files"
[[ $room =~ ^([0-9]+)\ ([0-9]+)$ ]] && [ "${BASH_REMATCH[1]}" -ge "$NEED_KIB" ] && [ "${BASH_REMATCH[2]}" -ge "$NEED_INODES" ] \
  || stop "the scratch room is under $NEED_KIB KiB or $NEED_INODES files"
# The code copy: one sparse clone, only the two folders, no user or system git config, no hooks (movedpass-20261226's form).
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
gv=$(git --version) || stop "git --version"
[[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] && [ $(( BASH_REMATCH[1] * 1000 + BASH_REMATCH[2] )) -ge 2036 ] || stop "git [$gv] is not 2.36 or later"
git -c core.hooksPath=/dev/null clone --quiet --no-checkout "$URL" "$DM" || stop "clone"
printf '/%s/step-a/\n/%s/read-test/\n' "$PKG" "$PKG" | git -C "$DM" -c core.hooksPath=/dev/null sparse-checkout set --no-cone --no-sparse-index --stdin \
  && git -C "$DM" -c core.hooksPath=/dev/null checkout --quiet --detach "$M" || stop "checkout"
h=$(git -C "$DM" rev-parse HEAD) && st=$(git -C "$DM" status --porcelain --untracked-files=all) || stop "could not read the clone"
echo "clone head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the clone is not clean at $M"
sum() { local s; s=$(sha256sum < "$1") && [ "${s%% *}" = "$2" ] || stop "$1 is not at its sum"; }
sum "$DM/$PKG/step-a/PACKAGE.sha256" "$SUMS_SHA"
( cd "$DM/$PKG/step-a" && sha256sum -c --quiet --strict PACKAGE.sha256 ) || stop "a file of the package has another sum"
ni=$(set -o pipefail; find "$DM" -xdev | wc -l) || stop "count the clone's files"
echo "clone files=$ni cap=$INODE_CAP"
[ "$ni" -le "$INODE_CAP" ] || stop "the clone holds $ni files, over $INODE_CAP"
mkdir "$W" "$STAGE" || stop "could not make $W and $STAGE"
SENT=1
JOB=$(sbatch --parsable --hold --licenses=scratch --chdir "$STAGE" "$DM/$PKG/step-a/job.sh" "$DM" "$M") || stop "sbatch"
JOB=${JOB%%;*}; [[ $JOB =~ ^[0-9]+$ ]] || { b=$JOB; JOB=; stop "sbatch printed [$b]"; }
echo "$JOB" > "$STAGE/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
echo "read back:$(grep -oE ' (JobName|Account|QOS|TimeLimit|JobState|Reason|NumNodes|NumCPUs)=[^ ]*' <<< "$kv" | tr -d '\n')"
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held job on one node in the regular queue"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "job $JOB $J regular $TL array=- -"           # one job, no array: cov2d's guard looks for this line
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB W=$W"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
