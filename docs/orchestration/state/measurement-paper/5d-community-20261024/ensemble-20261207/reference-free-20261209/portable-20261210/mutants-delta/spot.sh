#!/bin/bash
# Portable copy (rewrite-helper, 2026-12-10). Interpreter and paths come from the environment, nothing else changed:
#   PY       python to run (default: the first python3 on PATH)
#   MUT_DIR  the scratch directory holding mutants.py and spot.sh (required)
#   MUT_WT   the worktree the copies are taken from (required)
# Laptop example (today's values):
#   PY=/Users/josephbailey/miniconda3/bin/python3
#   MUT_DIR=/private/tmp/claude-501/s/598715867534/scratchpad/mut-refree3
#   MUT_WT=/Users/josephbailey/local-research/wt-ens-refree
# usage: spot.sh NAME TESTFILE FILE OLD NEW — mutate a COPY (a fresh git repo of the worktree's nd-unfolding and
# 2d-unfolding *.py, plus the three docs inputs the (A) suite reads) and run one test file. OLD=__BASELINE__: no mutation.
M=${MUT_DIR:?set MUT_DIR (see header)}; W=${MUT_WT:?set MUT_WT (see header)}; PY=${PY:-python3}
P=docs/orchestration/state/measurement-paper/5d-community-20261024
D=$M/w/$1; rm -rf "${D:?}"; mkdir -p "$D"
(cd $W && { git ls-files -z 'nd-unfolding/*.py' '2d-unfolding/*.py'; printf '%s\0' nd-unfolding/pv-ladder/readouts/h2_definition.json $P/release-finegrid-20261207/RELEASE-MANIFEST.tsv $P/fd/rpd-reco/p0e1-20261126/production-config.ready.json; } | xargs -0 tar cf -) | (cd "$D" && tar xf -)
export LR_REPO=$W
if [ "$4" != "__BASELINE__" ]; then
"$PY" - "$D/$3" "$4" "$5" <<'PY'
import sys; p, old, new = sys.argv[1:]; s = open(p).read(); assert s.count(old) == 1, ("count", s.count(old)); open(p, "w").write(s.replace(old, new))
PY
[ $? -eq 0 ] || { echo "UNAPPLIED $1"; rm -rf "${D:?}"; exit; }
fi
(cd "$D" && git init -q && git add -A && git -c user.name=m -c user.email=m@m commit -qm copy)
cd "$D/$(dirname $2)" && r=$("$PY" -B "$(basename $2)" 2>&1 | grep -E '^(FAIL|ERROR):|^(OK|FAILED)' | tr '\n' ' ')
case "$r" in OK*) v=SURVIVED;; *) v=KILLED;; esac
[ "$4" = "__BASELINE__" ] && { case "$r" in OK*) v=BASELINE-PASS;; *) v=BASELINE-FAIL;; esac; }
echo "$v $1: $r"
rm -rf "${D:?}"
