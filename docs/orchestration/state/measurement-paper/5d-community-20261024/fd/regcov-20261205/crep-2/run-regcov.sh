#!/bin/bash
# REGCOV launcher (DESIGN.md section 7). Local only: no network, no NERSC.
# Usage: /bin/bash run-regcov.sh <GO head, 40 hex> <expected regcov.py sha256> <crep|regions> [<approved crep.json sha256>]
# Run from the repository root of a clean worktree at the GO head. Writes <stage>/ in this directory, uncommitted,
# and prints only the gates and rc; the record is committed before it is read. The regions stage reads the committed
# crep-2/crep.json and regcov.py refuses unless it is the approved record (its sha256, the 4th argument). v1.1 (12-05):
# writes crep-2/ and regions-2/ (v1's records stay in crep/ and regions/); any packaging failure exits 9.
set -u
GO_HEAD=${1:?GO head}
WANT_SHA=${2:?regcov.py sha256}
STAGE=${3:?stage}
CREP_SHA=${4:-}
D=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/regcov-20261205
FETCHED=$D/fetch/run-1/out-rcf.ugPCte/files
[[ $STAGE == crep || $STAGE == regions ]] || { echo "GATE stage: $STAGE"; exit 9; }
OUT=$D/$STAGE-2
if [ "$STAGE" = regions ]; then [[ $CREP_SHA =~ ^[0-9a-f]{64}$ ]] || { echo "GATE crep sha: not 64 hex"; exit 9; }; fi
[[ $GO_HEAD =~ ^[0-9a-f]{40}$ ]] || { echo "GATE head: not 40 hex"; exit 9; }
[ "$(git rev-parse HEAD)" = "$GO_HEAD" ] || { echo "GATE head: HEAD is not the GO head"; exit 9; }
st=$(git status --porcelain) || { echo "GATE tree: git status failed"; exit 9; }
[ -z "$st" ] || { echo "GATE tree: not clean"; exit 9; }
GOT=$(shasum -a 256 "$D/regcov.py" | cut -c1-64)
[ "$GOT" = "$WANT_SHA" ] || { echo "GATE script: sha $GOT"; exit 9; }
[ ! -e "$OUT" ] || { echo "GATE out: $OUT exists"; exit 9; }
[ -d "$FETCHED" ] || { echo "GATE fetched: missing"; exit 9; }
for w in ssh scp sbatch srun rsync nersc curl wget; do
  grep -qiw "$w" "$D/regcov.py" && { echo "GATE self-grep: $w in regcov.py"; exit 9; }
done
LOAD=$(sysctl -n vm.loadavg | awk '{print $2}')
[[ $LOAD =~ ^[0-9]+(\.[0-9]+)?$ ]] || { echo "GATE load: unreadable"; exit 9; }
awk -v l="$LOAD" 'BEGIN{exit !(l < 12)}' || { echo "GATE load: $LOAD >= 12"; exit 9; }
echo "GATES PASS stage=$STAGE head=$GO_HEAD script=$GOT load=$LOAD start=$(date -u +%FT%TZ)"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
EXTRA=()
[ "$STAGE" = regions ] && EXTRA=(--crep "$D/crep-2/crep.json" --crep-sha "$CREP_SHA")
nice -n 10 python3 -I -B "$D/regcov.py" --repo "$PWD" --fetched "$FETCHED" --stage "$STAGE" --out "$OUT" ${EXTRA[@]+"${EXTRA[@]}"} > "$OUT.console" 2>&1
RC=$?
[ -d "$OUT" ] || { echo "PACKAGING: $OUT missing (script rc $RC)"; exit 9; }
mv "$OUT.console" "$OUT/console.txt" || { echo "PACKAGING: console move failed (script rc $RC)"; exit 9; }
{ echo "rc=$RC"; echo "head=$GO_HEAD"; echo "end=$(date -u +%FT%TZ)"; } > "$OUT/rc.txt" || { echo "PACKAGING: rc.txt failed"; exit 9; }
cp "$0" "$OUT/run-regcov.sh" || { echo "PACKAGING: launcher copy failed"; exit 9; }
( cd "$OUT" && shasum -a 256 "$STAGE.json" stdout.txt console.txt rc.txt run-regcov.sh > SHA256SUMS ) || { echo "PACKAGING: SHA256SUMS failed"; exit 9; }
echo "REGCOV $STAGE rc=$RC (record uncommitted, unread)"
exit $RC
