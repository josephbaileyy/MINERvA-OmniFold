#!/bin/bash
# Step P of the rerun on MINERvA's new event files (read-test-launch): the login step, sent on stdin as `bash -s submit`.
# In order: the queue, cov2d's jobs, the m5425 balance and the scratch room; one sparse clone at M with the job's package and October's column lists, checked;
# the empty folder that the job wants; ONE held job in the shared queue, read back, then released.
# Any failure from sbatch on cancels that job, by name if sbatch gave no number. Nothing is deleted. None of our event files is looked at or opened.
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
M=47ea6bc66eda1872367f3aa3a9db6f035663affa
J=newread; ACC=m5425
TL=02:00:00; CPUS=64; MEM=116G; NODE_H=0.5         # 64 of a node's 256 CPUs for 2 h; the signed limit
W=$P/newread-p2; STAGE=$W-stage; DM=$W-code        # the job script fixes the first name
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/read-test
OCT=docs/orchestration/state/data-survey-20261022/outputs/followup
SUMS_SHA=a1cf0460ef2b448b390f09b41a7899557c9a22bfbf51b774d691e66b9a3c9abd        # PACKAGE.sha256
OCT_MC_SHA=65b62c0d1b317f91d3857b237c579d89affb42d63aa3f669c1b58a16d5cab952     # branches_fhc_mc_1B.json
OCT_DATA_SHA=35040b0bc0dcec6e9354643aa2d40758a666814acf57ed3192331f02a87b06ba   # branches_fhc_data_1B.json
NEED_KIB=5242880; NEED_INODES=2000                 # 5 GiB: 0.75 GiB of clone; the job leaves only text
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
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State,ElapsedRaw) || stop "sacct failed"
old=$(awk -F'|' -v j="$J" '$2 == j && $4 != "0"' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$old" ] || stop "a $J job has already started: $old"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
for d in "$W" "$STAGE" "$DM"; do [ ! -e "$d" ] && [ ! -L "$d" ] || stop "$d exists"; done
ir=$(iris 2>&1) || stop "iris failed"
awk -v n="$NODE_H" -v a="$ACC" '$1 == a {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
room=$(awk 'NR==1 && NF>=8 {u=$2; f=$6; gsub(/\*/,"",u); gsub(/\*/,"",f)
  if ($3 > 0 && $7 > 0 && u ~ /^[0-9]+$/ && f ~ /^[0-9]+$/) print $3-u, $7-f}' <<< "$q")
echo "scratch room: [$room] KiB and files"
[[ $room =~ ^([0-9]+)\ ([0-9]+)$ ]] && [ "${BASH_REMATCH[1]}" -ge "$NEED_KIB" ] && [ "${BASH_REMATCH[2]}" -ge "$NEED_INODES" ] \
  || stop "the scratch room is under $NEED_KIB KiB or $NEED_INODES files"
# The code copy: one sparse clone, only the package and the list, no user or system git config, no hooks (movedpass-20261226's form).
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
gv=$(git --version) || stop "git --version"
[[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] && [ $(( BASH_REMATCH[1] * 1000 + BASH_REMATCH[2] )) -ge 2036 ] || stop "git [$gv] is not 2.36 or later"
git -c core.hooksPath=/dev/null clone --quiet --no-checkout "$URL" "$DM" || stop "clone"
printf '/%s/\n/%s/branches_fhc_mc_1B.json\n/%s/branches_fhc_data_1B.json\n' "$PKG" "$OCT" "$OCT" | git -C "$DM" -c core.hooksPath=/dev/null sparse-checkout set --no-cone --no-sparse-index --stdin \
  && git -C "$DM" -c core.hooksPath=/dev/null checkout --quiet --detach "$M" || stop "checkout"
h=$(git -C "$DM" rev-parse HEAD) && st=$(git -C "$DM" status --porcelain --untracked-files=all) || stop "could not read the clone"
echo "clone head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the clone is not clean at $M"
sum() { local s; s=$(sha256sum < "$1") && [ "${s%% *}" = "$2" ] || stop "$1 is not at its sum"; }
sum "$DM/$PKG/PACKAGE.sha256" "$SUMS_SHA"; sum "$DM/$OCT/branches_fhc_mc_1B.json" "$OCT_MC_SHA"; sum "$DM/$OCT/branches_fhc_data_1B.json" "$OCT_DATA_SHA"
( cd "$DM/$PKG" && sha256sum -c --quiet --strict PACKAGE.sha256 ) || stop "a file of the package has another sum"
ni=$(set -o pipefail; find "$DM" -xdev | wc -l) || stop "count the clone's files"
echo "clone files=$ni cap=$INODE_CAP"
[ "$ni" -le "$INODE_CAP" ] || stop "the clone holds $ni files, over $INODE_CAP"
mkdir "$W" "$STAGE" || stop "could not make $W and $STAGE"
SENT=1
JOB=$(sbatch --parsable --hold --licenses=scratch --chdir "$STAGE" "$DM/$PKG/job.sh" "$DM" "$M") || stop "sbatch"
JOB=${JOB%%;*}; [[ $JOB =~ ^[0-9]+$ ]] || { b=$JOB; JOB=; stop "sbatch printed [$b]"; }
echo "$JOB" > "$STAGE/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
echo "read back:$(grep -oE ' (JobName|Account|QOS|TimeLimit|JobState|Reason|NumNodes|NumCPUs|MinMemory[A-Za-z]*)=[^ ]*' <<< "$kv" | tr -d '\n')"
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING" "NumCPUs=$CPUS" "MinMemoryNode=$MEM"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=shared\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held job in the shared queue"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "job $JOB $J shared $TL array=- -"           # one job, no array: cov2d's guard looks for this line
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB W=$W"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
