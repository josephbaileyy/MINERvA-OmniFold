#!/bin/bash
# REGCOV v1.2 launcher (shape/DESIGN.md section 7). Local only: no network, no NERSC, 0 node-h.
# Usage: /bin/bash run-regshape.sh <GO head, 40 hex> <expected regshape.py sha256>
# Run from the repository root of a clean worktree at the GO head. Writes shape/run-1/, uncommitted, and prints only
# the gates and rc; the record is committed before it is read. regshape.py itself checks regcov.py, crep-2 and
# regions-2 by sha256 and runs check_crep. Any gate or packaging failure exits 9 before or after the run.
set -u
GO_HEAD=${1:?GO head}
WANT_SHA=${2:?regshape.py sha256}
D=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/regcov-20261205
SH=$D/shape
FETCHED=$D/fetch/run-1/out-rcf.ugPCte/files
OUT=$SH/run-1
REGCOV_SHA=aee4c9cdb684bdaf0069e8eb98418e7dedec3e10b1f16a2a8c37fd8df257dab6
[[ $GO_HEAD =~ ^[0-9a-f]{40}$ ]] || { echo "GATE head: not 40 hex"; exit 9; }
[[ $WANT_SHA =~ ^[0-9a-f]{64}$ ]] || { echo "GATE script sha: not 64 hex"; exit 9; }
H=$(git rev-parse HEAD) || { echo "GATE head: rev-parse failed"; exit 9; }
[ "$H" = "$GO_HEAD" ] || { echo "GATE head: HEAD is not the GO head"; exit 9; }
st=$(git status --porcelain --untracked-files=all) || { echo "GATE tree: git status failed"; exit 9; }
[ -z "$st" ] || { echo "GATE tree: not clean"; exit 9; }
GOT=$(shasum -a 256 "$SH/regshape.py" | cut -c1-64)
[ "$GOT" = "$WANT_SHA" ] || { echo "GATE script: regshape.py sha $GOT"; exit 9; }
RGOT=$(shasum -a 256 "$D/regcov.py" | cut -c1-64)
[ "$RGOT" = "$REGCOV_SHA" ] || { echo "GATE script: regcov.py sha $RGOT"; exit 9; }
[ ! -e "$OUT" ] && [ ! -e "$OUT.console" ] || { echo "GATE out: $OUT exists"; exit 9; }
[ -d "$FETCHED" ] || { echo "GATE fetched: missing"; exit 9; }
# Token-level self-grep: no network or batch word as a code token (names, attributes, string literals) in the code the
# run executes; comments and docstrings are skipped (the A0-L v2.3 pattern).
SG=$(python3 -I - "$SH/regshape.py" "$D/regcov.py" <<'PYEOF'
import ast, io, re, sys, tokenize
BAD = re.compile(r"\b(ssh|scp|sbatch|srun|rsync|nersc|curl|wget|urllib|requests|socket|http)\b", re.I)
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
) || { echo "GATE self-grep: could not run"; exit 9; }
[ "$SG" = "CLEAR" ] || { echo "GATE self-grep: $SG"; exit 9; }
LOAD=$(sysctl -n vm.loadavg | awk '{print $2}')
[[ $LOAD =~ ^[0-9]+(\.[0-9]+)?$ ]] || { echo "GATE load: unreadable"; exit 9; }
awk -v l="$LOAD" 'BEGIN{exit !(l < 12)}' || { echo "GATE load: $LOAD >= 12"; exit 9; }
START=$(date -u +%FT%TZ) || { echo "GATE date: failed"; exit 9; }
echo "GATES PASS head=$GO_HEAD regshape=$GOT regcov=$RGOT self-grep=$SG load=$LOAD start=$START"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nice -n 10 python3 -I -B "$SH/regshape.py" --repo "$PWD" --fetched "$FETCHED" --crep "$D/crep-2/crep.json" \
  --prev "$D/regions-2/regions.json" --out "$OUT" > "$OUT.console" 2>&1
RC=$?
[ -d "$OUT" ] || { echo "PACKAGING: $OUT missing (script rc $RC)"; exit 9; }
[ "$(git rev-parse HEAD)" = "$GO_HEAD" ] || { echo "PACKAGING: HEAD moved during the run (script rc $RC)"; exit 9; }
mv "$OUT.console" "$OUT/console.txt" || { echo "PACKAGING: console move failed (script rc $RC)"; exit 9; }
END=$(date -u +%FT%TZ) || { echo "PACKAGING: date failed (script rc $RC)"; exit 9; }
printf 'rc=%s\nhead=%s\nload=%s\nstart=%s\nend=%s\n' "$RC" "$GO_HEAD" "$LOAD" "$START" "$END" > "$OUT/rc.txt" \
  || { echo "PACKAGING: rc.txt failed"; exit 9; }
cp "$0" "$OUT/run-regshape.sh" || { echo "PACKAGING: launcher copy failed"; exit 9; }
( cd "$OUT" && shasum -a 256 shape.json stdout.txt console.txt rc.txt run-regshape.sh > SHA256SUMS ) \
  || { echo "PACKAGING: SHA256SUMS failed"; exit 9; }
echo "REGSHAPE rc=$RC (record uncommitted, unread)"
exit $RC
