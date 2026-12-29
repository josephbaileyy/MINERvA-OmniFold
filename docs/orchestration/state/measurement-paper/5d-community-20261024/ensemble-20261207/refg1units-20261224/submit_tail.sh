# The code copy: one sparse clone, only what cone.txt's patterns name, no user or system git config, no hooks (small139's form).
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
gv=$(git --version) || stop "git --version"
[[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] && [ $(( BASH_REMATCH[1] * 1000 + BASH_REMATCH[2] )) -ge 2036 ] || stop "git [$gv] is not 2.36 or later"
git -c core.hooksPath=/dev/null clone --quiet --no-checkout "$URL" "$W" || stop "clone"
git -C "$W" -c core.hooksPath=/dev/null sparse-checkout set --no-cone --no-sparse-index --stdin < "$PW/cone.txt" \
  && git -C "$W" -c core.hooksPath=/dev/null checkout --quiet --detach "$C" || stop "checkout"
h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain) && sl=$(git -C "$W" sparse-checkout list) || stop "could not read the clone"
echo "clone head=$h porcelain=[$st] cone=[$(tr '\n' ' ' <<< "$sl")]"
[ "$h" = "$C" ] && [ -z "$st" ] && [ "$sl" = "$(cat "$PW/cone.txt")" ] || stop "the clone is not clean at $C with the bound cone"
ni=$(set -o pipefail; find "$W" -xdev | wc -l) || stop "count the clone's files"
echo "clone files=$ni cap=$INODE_CAP"
[ "$ni" -le "$INODE_CAP" ] || stop "the clone holds $ni files, over $INODE_CAP"
# The pinned input files, there and with their full sums; the weight files, there and ours with the pinned size. Python opens them with O_NOATIME, because other jobs watch their access times; sha256sum would move them.
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
"$PY" -B -I -c 'import hashlib, os, stat, sys
sys.path.insert(0, sys.argv[1])
import noatime139
noatime139.install()
bad = 0
rows = [ln.split("  ", 1) for ln in open(sys.argv[2]).read().splitlines()]
for want, path in rows:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            while b := f.read(1 << 24):
                h.update(b)
        said = "OK" if h.hexdigest() == want else "ANOTHER FILE " + h.hexdigest()
    except OSError as e:
        said = f"UNREADABLE {e.strerror}"
    print(f"{path}: {said}"); bad |= said != "OK"
rows_w = [ln.split("\t") for ln in open(sys.argv[3]).read().splitlines()]
wrong = 0
for path, size, _ in rows_w:
    try:
        s = os.lstat(path)
        ok = stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and s.st_size == int(size)
    except OSError:
        ok = False
    if not ok:
        wrong += 1; print(f"{path}: NOT THERE, NOT OURS OR ANOTHER SIZE")
print(f"weight files with the pinned size: {len(rows_w) - wrong} of {len(rows_w)}")
sys.exit(bad or wrong or len(rows) != 8 or len(rows_w) != 700)' "$W/nd-unfolding/joint139" "$PW/inputs.sha256" "$PW/weights.tsv" \
  || stop "an input file is missing, not ours, or not the pinned one"
SENT=1
JOB=$(sbatch --parsable --hold -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch,cfs -q regular -t "$TL" -J "$J" --chdir "$PW" \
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
