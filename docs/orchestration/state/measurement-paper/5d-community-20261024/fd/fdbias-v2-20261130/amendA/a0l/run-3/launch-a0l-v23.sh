#!/bin/bash
# FDBIAS A0-L v2.3, run 3 (local only: no network, no NERSC; 0 node-h). Runs `python3 -I a0l.py --out run-3/a0l.json`
# once, on a clean committed tree at the head named in the director's GO (main after the v2.3 binding), and leaves the
# record UNCOMMITTED and UNREAD for the lane to commit first. Built from v2.2's run-2 launcher; v2.3 adds the v2.3 pins,
# a self-grep refusal for ssh/scp/sbatch/srun/rsync/nersc in the code it runs (tokens outside comments and docstrings),
# a load gate (1-minute load < 12) and nice 10 with one BLAS/OMP thread. Usage: bash launch-a0l-v23.sh <40-hex GO head>
# Every gate fails closed: any refusal prints one LAUNCH :: FAIL line and exits nonzero before a0l.py runs.
set -Eeuo pipefail
fail() { echo "LAUNCH :: FAIL $1"; exit 3; }
trap 'echo "LAUNCH :: FAIL unexpected error at line $LINENO"; exit 4' ERR
SELF=$(cd "$(/usr/bin/dirname "$0")" && pwd -P)/$(/usr/bin/basename "$0")

WT=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/7e3f49f7-e8e4-452d-b380-399d4f6c529e/scratchpad/wtA0L
A0L=$WT/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0l
RS=$WT/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/manifest/readset.py
PY=/Users/josephbailey/miniconda3/bin/python3
GIT=/usr/bin/git
SCR=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/7e3f49f7-e8e4-452d-b380-399d4f6c529e/scratchpad/a0l-v23/out
A0L_SHA=937c5e23cbd9c77dea5a3039dd990eceb1bf4108a0196e26c2a4d71fe59c65a4
RS_SHA=0f80af67c14f222d253058ac0688609a05fe783a420e1a0b15333291cd50dedd

[ $# -eq 1 ] || fail "usage: one argument, the head named in the GO"
EXPECT=$1
[[ $EXPECT =~ ^[0-9a-f]{40}$ ]] || fail "the GO head is not 40 hex"
H=$($GIT -C "$WT" rev-parse --verify HEAD^{commit}) || fail "rev-parse"
[ "$H" = "$EXPECT" ] || fail "HEAD $H is not the GO head"
ST=$(GIT_OPTIONAL_LOCKS=0 $GIT -C "$WT" status --porcelain --untracked-files=all) || fail "git status"
[ -z "$ST" ] || fail "the run worktree is not clean (tracked or untracked)"
[ "$(/usr/bin/shasum -a 256 "$A0L/a0l.py" | /usr/bin/cut -c1-64)" = "$A0L_SHA" ] || fail "a0l.py is not $A0L_SHA"
[ "$(/usr/bin/shasum -a 256 "$RS" | /usr/bin/cut -c1-64)" = "$RS_SHA" ] || fail "readset.py is not $RS_SHA"
[ ! -e "$A0L/run-3" ] || fail "run-3 already exists (the run is once only)"
# Self-grep: no network or batch word as a code token (names, attributes, string literals) in the code the run executes.
# Comments and docstrings are excluded: a0l.py:20's docstring says "no NERSC path", which a plain grep would refuse.
SG=$(/usr/bin/env -i PATH=/usr/bin:/bin LC_ALL=C "$PY" -I - "$A0L/a0l.py" "$RS" <<'PYEOF'
import ast, io, re, sys, tokenize
BAD = re.compile(r"\b(ssh|scp|sbatch|srun|rsync|nersc)\b", re.I)
hits = []
for path in sys.argv[1:]:
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    doc = set()
    for node in [tree] + [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]:
        if node.body and isinstance(node.body[0], ast.Expr) and isinstance(getattr(node.body[0], "value", None), ast.Constant) \
                and isinstance(node.body[0].value.value, str):
            doc.add(node.body[0].lineno)
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT or (tok.type == tokenize.STRING and tok.start[0] in doc):
            continue
        if tok.type in (tokenize.NAME, tokenize.STRING) and BAD.search(tok.string):
            hits.append(f"{path.rsplit('/', 1)[-1]}:{tok.start[0]}")
print(" ".join(hits) if hits else "CLEAR")
PYEOF
) || fail "self-grep could not run"
[ "$SG" = "CLEAR" ] || fail "self-grep: network or batch token in the code ($SG)"
LOAD=$(/usr/sbin/sysctl -n vm.loadavg | /usr/bin/awk '{print $2}')
[[ $LOAD =~ ^[0-9]+(\.[0-9]+)?$ ]] || fail "load unreadable"
/usr/bin/awk -v l="$LOAD" 'BEGIN{exit !(l < 12)}' || fail "1-minute load $LOAD >= 12"
[ ! -e "$SCR" ] || fail "the scratch output dir already exists"
/bin/mkdir -m 0700 "$SCR"

{ echo "head $H"; echo "python $PY $("$PY" -c 'import sys; print(sys.version.split()[0])')"; echo "git $($GIT --version)";
  echo "self-grep $SG"; echo "load $LOAD"; echo "start-utc $(/bin/date -u +%FT%TZ)"; } > "$SCR/env.txt"
cd "$A0L"
RC=0
/usr/bin/env -i PATH=/usr/bin:/bin HOME="$HOME" LC_ALL=C OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  VECLIB_MAXIMUM_THREADS=1 /usr/bin/nice -n 10 "$PY" -I a0l.py --out run-3/a0l.json \
  > "$SCR/stdout.txt" 2> "$SCR/stderr.txt" || RC=$?
echo "end-utc $(/bin/date -u +%FT%TZ)" >> "$SCR/env.txt"
echo "$RC" > "$SCR/rc.txt"
[ "$($GIT -C "$WT" rev-parse HEAD)" = "$H" ] || fail "HEAD moved during the run"
/bin/mkdir -p "$A0L/run-3"
for f in stdout.txt stderr.txt rc.txt env.txt; do /bin/cp "$SCR/$f" "$A0L/run-3/$f"; done
/bin/cp "$SELF" "$A0L/run-3/launch-a0l-v23.sh"
(cd "$A0L/run-3" && /usr/bin/shasum -a 256 $(/bin/ls | /usr/bin/grep -v '^SHA256SUMS$') > SHA256SUMS)
trap - ERR
echo "LAUNCH :: DONE rc=$RC head=$H (record uncommitted and unread)"
