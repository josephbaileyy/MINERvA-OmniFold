# The code copy: one sparse clone, only cone.txt's directories, no user or system git config, no hooks (login_verify.sh's form).
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
gv=$(git --version) || stop "git --version"
[[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] && [ $(( BASH_REMATCH[1] * 1000 + BASH_REMATCH[2] )) -ge 2036 ] || stop "git [$gv] is not 2.36 or later"
git -c core.hooksPath=/dev/null clone --quiet --no-checkout "$URL" "$W" || stop "clone"
tc=$(git -C "$W" rev-parse --verify --quiet "refs/tags/$TAG^{commit}") || stop "the clone has no tag $TAG"
[ "$tc" = "$C" ] || stop "tag $TAG is $tc, not $C"
git -C "$W" -c core.hooksPath=/dev/null sparse-checkout set --cone --no-sparse-index --stdin < "$PW/cone.txt" \
  && git -C "$W" -c core.hooksPath=/dev/null checkout --quiet --detach "$C" || stop "checkout"
h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain) && sl=$(git -C "$W" sparse-checkout list) || stop "could not read the clone"
echo "clone head=$h porcelain=[$st] cone=[$(tr '\n' ' ' <<< "$sl")]"
[ "$h" = "$C" ] && [ -z "$st" ] && [ "$sl" = "$(cat "$PW/cone.txt")" ] || stop "the clone is not clean at $C with the bound cone"
( cd "$W" && sha256sum -c --quiet --strict "$PW/code.sha256" ) || stop "a code file is not the pinned one"
ni=$(set -o pipefail; find "$W" -xdev | wc -l) || stop "count the clone's files"
echo "clone files=$ni cap=$INODE_CAP"
[ "$ni" -le "$INODE_CAP" ] || stop "the clone holds $ni files, over $INODE_CAP"
# Both inputs, hashed in full here; the drivers hash them again before each step reads them.
n=$(grep -cE '^[0-9a-f]{64}  /' "$PW/INPUTS-P139.sha256"); [ "$n" -eq 2 ] || stop "INPUTS-P139.sha256 lists [$n] files, not 2"
sha256sum -c --strict "$PW/INPUTS-P139.sha256" || stop "an input is missing or not the pinned file"
# The clone and the hashing take minutes, so the two checks for another job are repeated here.
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
awk -v j="$J" '$2 == j {f=1} END {exit f}' <<< "$sq" || stop "a $J job was submitted meanwhile"
old=$(compgen -G "$P/$J-*/status") && stop "a $J job has started meanwhile: $old"
SENT=1
JOB=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t "$TL" -J "$J" --chdir "$PW" \
      -o "$PW/logs/job-%j.out" -e "$PW/logs/job-%j.err" "$PW/job.sh" "$PW") || stop "sbatch"
JOB=${JOB%%;*}; [[ $JOB =~ ^[0-9]+$ ]] || { b=$JOB; JOB=; stop "sbatch printed [$b]"; }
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
