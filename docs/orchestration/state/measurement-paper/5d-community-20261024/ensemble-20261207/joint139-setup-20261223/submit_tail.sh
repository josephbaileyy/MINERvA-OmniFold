# From here on a stop also cancels every job of this list. The first job is on hold until all are read back.
NAMES=
# scancel takes one name per call, so: the numbers that the submission wrote down, then each name (a job whose number got lost), then what squeue still
# lists. Every signal is ignored by now, also by these commands, so their time limits use KILL. The caller prints this; nothing here waits for the output.
cancel() {
  local n ids rows
  echo "submitted: $(tr '\t\n' '= ' < "$PW/run/jobs.tsv")"
  ids=$(cut -f2 "$PW/run/jobs.tsv" | grep -xE '[0-9]+')
  [ -z "$ids" ] || timeout -s KILL 20 scancel -u josephrb $ids
  for n in $NAMES; do timeout -s KILL 10 scancel -u josephrb -n "$n"; done
  for n in 0 3 6; do
    sleep "$n"
    rows=$(set -o pipefail; timeout -s KILL 15 squeue --me -h -o '%i %j %T' | awk -v j="$JP" 'index($2, j) == 1 && $3 != "COMPLETING"') || { rows="squeue failed"; continue; }
    [ -n "$rows" ] || { echo "cancelled: squeue lists no $JP job; look once more before anything else"; return; }
    timeout -s KILL 10 scancel -u josephrb $(cut -d' ' -f1 <<< "$rows")
  done
  echo "NOT ALL CANCELLED, tell cov2d and the director: $rows"
}
stop() { trap '' PIPE TERM INT HUP
  local said=
  [ -z "$NAMES" ] || said=$(cancel 2>&1)
  [ -z "$said" ] || printf '%s\n' "STOP $*" "$said" > "$PW/stopped.txt"          # fetch prints it, for a connection that broke
  echo "STOP $*"; [ -z "$said" ] || echo "$said"
  echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
# The code copy: one sparse clone, only cone.txt's directories, no user or system git config, no hooks (small139's form).
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
gv=$(git --version) || stop "git --version"
[[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] && [ $(( BASH_REMATCH[1] * 1000 + BASH_REMATCH[2] )) -ge 2036 ] || stop "git [$gv] is not 2.36 or later"
git -c core.hooksPath=/dev/null clone --quiet --no-checkout "$URL" "$W" || stop "clone"
git -C "$W" -c core.hooksPath=/dev/null sparse-checkout set --cone --no-sparse-index --stdin < "$PW/cone.txt" \
  && git -C "$W" -c core.hooksPath=/dev/null checkout --quiet --detach "$C" || stop "checkout"
h=$(git -C "$W" rev-parse HEAD) && st=$(git -C "$W" status --porcelain) && sl=$(git -C "$W" sparse-checkout list) || stop "could not read the clone"
echo "clone head=$h porcelain=[$st] cone=[$(tr '\n' ' ' <<< "$sl")]"
[ "$h" = "$C" ] && [ -z "$st" ] && [ "$sl" = "$(cat "$PW/cone.txt")" ] || stop "the clone is not clean at $C with the bound cone"
ni=$(set -o pipefail; find "$W" -xdev | wc -l) || stop "count the clone's files"
echo "clone files=$ni cap=$INODE_CAP"
[ "$ni" -le "$INODE_CAP" ] || stop "the clone holds $ni files, over $INODE_CAP"
# The setup file, with this PW's paths. The first job hashes every input that it names, so here each one only has to be there and be
# ours: the jobs open them with O_NOATIME, which Linux allows for one's own files only. Looking at the owner moves no access time.
( set -C; sed "s#@PW@#$PW#g" "$PW/setup.in.json" > "$PW/setup.json" ) || stop "setup.json"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4
"$PY" -I -c 'import json, os, sys
d = json.load(open(sys.argv[1])); gone = [p for p in d["pinned"] if not os.path.isfile(p)]
foreign = [p for p in d["pinned"] if p not in gone and os.stat(p).st_uid != os.getuid()]
print("pinned inputs:", len(d["pinned"]), "listed,", len(gone), "missing", *gone[:5], len(foreign), "of another owner", *foreign[:5])
sys.exit(bool(gone or foreign))' "$PW/setup.json" || stop "an input is missing or not ours"
PROG=$W/nd-unfolding/joint139/setupjobs139.py
plan=$("$PY" -B "$PROG" plan --run "$PW/setup.json") || stop "plan"
echo "$plan"
[ "$(wc -l <<< "$plan")" -eq "$NJOBS" ] || stop "the plan has another number of jobs than $NJOBS"
# The clone takes minutes, so the two checks for another run are repeated here.
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
awk -v j="$JP" 'index($2, j) == 1 {f=1} END {exit f}' <<< "$sq" || stop "a $JP job was submitted meanwhile"
old=$(compgen -G "$P/$J-*/run/logs/*" | grep -vF "$P/$KNOWN/") && stop "another $J run has started meanwhile: $old"
NAMES=$(cut -f1 <<< "$plan" | sed "s/^/$JP/; s/-/_/g")         # as slurm_name in rounds139.py
"$PY" -B "$PROG" submit --run "$PW/setup.json" --script "$W/nd-unfolding/joint139/job139.sh" || stop "submit"
trap '' PIPE TERM INT HUP
awk -F'\t' -v j="$JP" '{gsub("-", "_", $1); print $2 "|" j $1 "|PENDING"}' "$PW/run/jobs.tsv"      # sacct's form, for cov2d's register step
echo "SUBMITTED jobs=$(wc -l < "$PW/run/jobs.tsv") PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
