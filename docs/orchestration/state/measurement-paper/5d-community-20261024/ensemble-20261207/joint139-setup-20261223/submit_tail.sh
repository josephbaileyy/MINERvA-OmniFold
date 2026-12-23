# From here on a stop also cancels every job of this list: by number, and by name where sbatch gave none. The first job is on hold until all are read back.
NAMES=
stop() { trap '' PIPE TERM INT HUP
  if [ -n "$NAMES" ]; then
    timeout 60 scancel -u josephrb -n "$NAMES" && echo "cancelled every job named $NAMES; look for one before anything else" \
      || echo "CANCEL FAILED for $NAMES: tell cov2d and the director"; fi
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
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
# The setup file, with this PW's paths. The first job hashes every input that it names, so here each one only has to be there.
( set -C; sed "s#@PW@#$PW#g" "$PW/setup.in.json" > "$PW/setup.json" ) || stop "setup.json"
unset PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE
export PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4
"$PY" -I -c 'import json, os, sys
d = json.load(open(sys.argv[1])); gone = [p for p in d["pinned"] if not os.path.isfile(p)]
print("pinned inputs:", len(d["pinned"]), "listed,", len(gone), "missing", *gone[:5]); sys.exit(bool(gone))' "$PW/setup.json" || stop "an input is missing"
PROG=$W/nd-unfolding/joint139/setupjobs139.py
plan=$("$PY" -B "$PROG" plan --run "$PW/setup.json") || stop "plan"
echo "$plan"
[ "$(wc -l <<< "$plan")" -eq "$NJOBS" ] || stop "the plan has another number of jobs than $NJOBS"
# The clone takes minutes, so the two checks for another run are repeated here.
sq=$(squeue --me -h -o '%i %j %T') || stop "squeue failed"
awk -v j="$JP" 'index($2, j) == 1 {f=1} END {exit f}' <<< "$sq" || stop "a $JP job was submitted meanwhile"
old=$(compgen -G "$P/$J-*/run/logs/*") && stop "a $J run has started meanwhile: $old"
NAMES=$(cut -f1 <<< "$plan" | sed "s/^/$JP/" | paste -sd,)
"$PY" -B "$PROG" submit --run "$PW/setup.json" --script "$W/nd-unfolding/joint139/job139.sh" || stop "submit"
trap '' PIPE TERM INT HUP
awk -F'\t' -v j="$JP" '{print $2 "|" j $1 "|PENDING"}' "$PW/run/jobs.tsv"      # sacct's form, for cov2d's register step
echo "SUBMITTED jobs=$(wc -l < "$PW/run/jobs.tsv") PW=$PW"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
