#!/bin/bash
# Science's second job on the event files' energy fields (energy-constants-2-launch): the login step, sent on stdin as `bash -s submit`.
# In order: the queue, cov2d's jobs, the m5425 balance and the scratch room; one sparse clone at M with science's package and the list of event
# files, checked; the first job's result compared by its sum; every event file looked at, none opened; the two empty folders that the job wants; ONE held job, read back, then released.
# The job script is science's, unchanged. Any failure from sbatch on cancels that job, by name if sbatch gave no number. Nothing is deleted.
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
M=8ae3724597fb7c820a585039442aea70f893fd56
J=energy_compare; ACC=m5425
TL=00:30:00; NODE_H=0.5                            # one node; the signed limit
W=$P/energy-constants-r2; STAGE=$W-stage; DM=$W-code   # the job script fixes the first two names
PKG=docs/orchestration/state/iterations-20261224/energy-constants-2
LIST=publication/release/preservation/anatuple-checksums/ANATUPLE-SHA256.tsv
SUMS_SHA=200021412cc73196a487c8e067be90d5710c7a0a3ed5c230e4ef39af2eefce39        # PACKAGE.sha256
SB_SHA=5898d18f1e54aa2705a9ab9915e63a0df2dab6d220e24f6b52ce62afd1d93e8f          # sbatch_compare.sh
LIST_SHA=913e004d538c6d47932ba5a343d382d2a599be1c6f143ab64f49ccbd40bdf7b1        # as in the job script
NFILES=2307
REF=$P/energy-constants-r1/out/result.json           # the first job's result: only its sum is taken, as in the job script
REF_SHA=804a7950d334a904bd700c0dff7b5ed1e115c32fa6354891d8a20aef4373b6cd
NEED_KIB=5242880; NEED_INODES=2000                 # 5 GiB: 0.75 GiB of clone, the rest is small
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
# This job stops if another job moves an access time of the event files. These read them: the first job, C6a (c6a), the simulated planes (planes), movedpass (#3003), the RDX event loop
# (rdx_s*). Jobs with cov in the name (coverage) are kept away too, as the director asked.
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
echo "squeue: [$(tr '\n' ';' <<< "$sq")]"
awk 'tolower($2) ~ /^(energy_|c6a|planes|movedpass|rdx_s)|cov/ {f=1} END {exit f}' <<< "$sq" || stop "this job, or another one that reads the event files, or a coverage job, is queued or running"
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
printf '/%s/\n/%s\n' "$PKG" "$LIST" | git -C "$DM" -c core.hooksPath=/dev/null sparse-checkout set --no-cone --no-sparse-index --stdin \
  && git -C "$DM" -c core.hooksPath=/dev/null checkout --quiet --detach "$M" || stop "checkout"
h=$(git -C "$DM" rev-parse HEAD) && st=$(git -C "$DM" status --porcelain --untracked-files=all) || stop "could not read the clone"
echo "clone head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the clone is not clean at $M"
sum() { local s; s=$(sha256sum < "$1") && [ "${s%% *}" = "$2" ] || stop "$1 is not at its sum"; }
sum "$DM/$PKG/PACKAGE.sha256" "$SUMS_SHA"; sum "$DM/$PKG/sbatch_compare.sh" "$SB_SHA"; sum "$DM/$LIST" "$LIST_SHA"
( cd "$DM/$PKG" && sha256sum -c --quiet --strict PACKAGE.sha256 ) || stop "a file of the package has another sum"
ni=$(set -o pipefail; find "$DM" -xdev | wc -l) || stop "count the clone's files"
echo "clone files=$ni cap=$INODE_CAP"
[ "$ni" -le "$INODE_CAP" ] || stop "the clone holds $ni files, over $INODE_CAP"
[ -f "$REF" ] && [ ! -L "$REF" ] || stop "the first job's result is not there as a plain file"
sum "$REF" "$REF_SHA"; echo "first job's result at its sum"
# Every event file: there, plain, ours (only the owner can read without moving the access time) and at its listed size. None is opened.
want=$(awk -F'\t' -v r="$P/minerva/minerva_large_files/" -v u="$(id -u)" 'NR == FNR {w[$0]; next} (r $4) in w {print u " regular file " $2 " " r $4}' "$DM/$PKG/event-paths.txt" "$DM/$LIST" | LC_ALL=C sort)
have=$(xargs -d '\n' stat -c '%u %F %s %n' < "$DM/$PKG/event-paths.txt" 2>/dev/null | LC_ALL=C sort)
n=$(LC_ALL=C comm -12 <(echo "$want") <(echo "$have") | wc -l)
echo "event files as listed: $n of $NFILES"
[ "$n" -eq "$NFILES" ] && [ "$want" = "$have" ] || stop "an event file is missing, not ours, or has another size than in the list"
mkdir "$W" "$STAGE" || stop "could not make $W and $STAGE"
SENT=1
JOB=$(sbatch --parsable --hold --licenses=scratch --chdir "$STAGE" "$DM/$PKG/sbatch_compare.sh" "$DM" "$M") || stop "sbatch"
JOB=${JOB%%;*}; [[ $JOB =~ ^[0-9]+$ ]] || { b=$JOB; JOB=; stop "sbatch printed [$b]"; }
echo "$JOB" > "$STAGE/job.jobid" || stop "job.jobid"
kv=$(scontrol show job "$JOB") || stop "scontrol"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobId=$JOB" "JobName=$J" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $JOB does not show $w"; done
[[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=JobHeld(User)?\  ]] && [[ $kv != *" ArrayJobId="* ]] \
  || stop "job $JOB is not one held regular CPU node"
scontrol release "$JOB" || stop "release $JOB"
trap '' PIPE TERM INT HUP
echo "job $JOB $J regular $TL array=- -"           # one job, no array: cov2d's guard looks for this line
echo "$JOB|$J|PENDING"                             # sacct's form, for cov2d's register step
echo "SUBMITTED job=$JOB W=$W"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
