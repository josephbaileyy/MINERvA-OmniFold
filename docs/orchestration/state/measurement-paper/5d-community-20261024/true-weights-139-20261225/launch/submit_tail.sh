# The code copy: one sparse clone of exactly the files in code.sha256, no user or system git config, no hooks (missed-event-20261222's form).
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
gv=$(git --version) || stop "git --version"
[[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] && [ $(( BASH_REMATCH[1] * 1000 + BASH_REMATCH[2] )) -ge 2036 ] || stop "git [$gv] is not 2.36 or later"
git -c core.hooksPath=/dev/null clone --quiet --no-checkout "$URL" "$W" || stop "clone"
sed 's,^[0-9a-f]\{64\}  ,/,' "$PW/code.sha256" | git -C "$W" -c core.hooksPath=/dev/null sparse-checkout set --no-cone --no-sparse-index --stdin \
  && git -C "$W" -c core.hooksPath=/dev/null checkout --quiet --detach "$C" || stop "checkout"
h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain) || stop "could not read the clone"
echo "clone head=$h porcelain=[$st]"
[ "$h" = "$C" ] && [ -z "$st" ] || stop "the clone is not clean at $C"
( cd "$W" && sha256sum -c --quiet --strict "$PW/code.sha256" ) || stop "a code file is not the pinned one"
n=$(cd "$W" && find . -path ./.git -prune -o -type f -print | wc -l) && [ "$n" -eq "$(wc -l < "$PW/code.sha256")" ] || stop "the clone holds [$n] files beside git's own"
ni=$(set -o pipefail; find "$W" -xdev | wc -l) || stop "count the clone's files"
echo "clone files=$ni cap=$INODE_CAP"
[ "$ni" -le "$INODE_CAP" ] || stop "the clone holds $ni files, over $INODE_CAP"
# The eight input files, hashed in full here with the clone's noatime139.py, so that no access time moves (cov2d watches three of them). The runner hashes the
# events and the background again in every step, the program cv.npz, and `compare` the five closed files.
n=$(grep -cE '^[0-9a-f]{64}  /' "$PW/INPUTS-T139.sha256"); [ "$n" -eq 8 ] || stop "INPUTS-T139.sha256 lists [$n] files, not 8"
"$ENVP/bin/python3" -I -B "$PW/sums139.py" "$W/nd-unfolding/joint139" "$PW/INPUTS-T139.sha256" || stop "an input is missing, not the pinned file, or its access time moved"
ln -s "$(sed -n 's,^[0-9a-f]\{64\}  \(/.*/bank_v2/cv\.npz\)$,\1,p' "$PW/INPUTS-T139.sha256")" "$PW/run/bank/cv.npz" && [ -f "$PW/run/bank/cv.npz" ] || stop "the link to cv.npz"
SENT=1
declare -A ID
for p in $PARTS; do
  w=(); [ "$p" = first ] || w=(--dependency="afterok:${ID[first]}" --kill-on-invalid-dep=yes)
  b=$(sbatch --parsable --hold "${w[@]}" -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t "${TL[$p]}" -J "${J}_$p" --chdir "$PW" \
        -o "$PW/logs/job-$p-%j.out" -e "$PW/logs/job-$p-%j.err" "$PW/job.sh" "$PW" "$p") || stop "sbatch $p"
  b=${b%%;*}; [[ $b =~ ^[0-9]+$ ]] || stop "sbatch $p printed [$b]"
  ID[$p]=$b; printf '%s\t%s\n' "$p" "$b" >> "$PW/jobs.tsv" || stop "jobs.tsv"
done
for p in $PARTS; do
  kv=$(scontrol show job "${ID[$p]}") || stop "scontrol $p"; kv=" $(tr '\n' ' ' <<< "$kv") "
  for w in "JobId=${ID[$p]}" "JobName=${J}_$p" "Account=$ACC" "TimeLimit=${TL[$p]}" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $p does not show $w"; done
  [[ $kv =~ \ QOS=regular(_[01])?\  ]] && [[ $kv =~ \ NumNodes=1(-1)?\  ]] && [[ $kv =~ \ Reason=(JobHeld(User)?|Dependency)\  ]] && [[ $kv == *" Priority=0 "* ]] && [[ $kv != *" ArrayJobId="* ]] \
    || stop "job $p is not one held regular CPU node"
  dep=$(squeue --me -h -j "${ID[$p]}" -o %E) || stop "squeue $p"
  if [ "$p" = first ]; then [[ $dep == "" || $dep == "(null)" ]]; else [[ $dep =~ ^afterok:${ID[first]}(\(unfulfilled\))?$ ]]; fi || stop "job $p waits for [$dep]"
done
for p in tilt splits first; do scontrol release "${ID[$p]}" || stop "release $p"; done   # the first one last: until then nothing can start
trap '' PIPE TERM INT HUP
for p in $PARTS; do echo "${ID[$p]}|${J}_$p|PENDING"; done      # sacct's form, for cov2d's register step
echo "SUBMITTED jobs=${ID[first]},${ID[tilt]},${ID[splits]} PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
