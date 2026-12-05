#!/bin/bash
# QUAD4-PUB launcher (DESIGN.md section 7, step 1). Local only: no network, no NERSC.
# Usage: /bin/bash run-quad4.sh <GO head, 40 hex> <expected quad4_pub.py sha256>
# Run from the repository root of a clean worktree at the GO head. Writes run-2/ in this directory, uncommitted, and
# prints only the gates and rc; the record is committed before it is read. v1.1 (12-05): writes run-2/, and any
# packaging failure (moving the console, copying the launcher, writing SHA256SUMS) exits 9 instead of the script's rc.
set -u
GO_HEAD=${1:?GO head}
WANT_SHA=${2:?quad4_pub.py sha256}
D=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/quad4-pub-20261205
OUT=$D/run-2   # v1.1's run (v1's record is run/)
[[ $GO_HEAD =~ ^[0-9a-f]{40}$ ]] || { echo "GATE head: not 40 hex"; exit 9; }
[ "$(git rev-parse HEAD)" = "$GO_HEAD" ] || { echo "GATE head: HEAD is not the GO head"; exit 9; }
st=$(git status --porcelain) || { echo "GATE tree: git status failed"; exit 9; }
[ -z "$st" ] || { echo "GATE tree: not clean"; exit 9; }
GOT=$(shasum -a 256 "$D/quad4_pub.py" | cut -c1-64)
[ "$GOT" = "$WANT_SHA" ] || { echo "GATE script: sha $GOT"; exit 9; }
[ ! -e "$OUT" ] || { echo "GATE out: $OUT exists"; exit 9; }
for w in ssh scp sbatch srun rsync nersc curl wget; do
  grep -qiw "$w" "$D/quad4_pub.py" && { echo "GATE self-grep: $w in quad4_pub.py"; exit 9; }
done
LOAD=$(sysctl -n vm.loadavg | awk '{print $2}')
[[ $LOAD =~ ^[0-9]+(\.[0-9]+)?$ ]] || { echo "GATE load: unreadable"; exit 9; }
awk -v l="$LOAD" 'BEGIN{exit !(l < 12)}' || { echo "GATE load: $LOAD >= 12"; exit 9; }
echo "GATES PASS head=$GO_HEAD script=$GOT load=$LOAD start=$(date -u +%FT%TZ)"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
nice -n 10 python3 -I "$D/quad4_pub.py" --repo "$PWD" --out "$OUT" > "$OUT.console" 2>&1
RC=$?
[ -d "$OUT" ] || { echo "PACKAGING: $OUT missing (script rc $RC)"; exit 9; }
mv "$OUT.console" "$OUT/console.txt" || { echo "PACKAGING: console move failed (script rc $RC)"; exit 9; }
{ echo "rc=$RC"; echo "head=$GO_HEAD"; echo "end=$(date -u +%FT%TZ)"; } > "$OUT/rc.txt" || { echo "PACKAGING: rc.txt failed"; exit 9; }
cp "$0" "$OUT/run-quad4.sh" || { echo "PACKAGING: launcher copy failed"; exit 9; }
( cd "$OUT" && shasum -a 256 quad4.json stdout.txt console.txt rc.txt run-quad4.sh > SHA256SUMS ) || { echo "PACKAGING: SHA256SUMS failed"; exit 9; }
echo "QUAD4 rc=$RC (record uncommitted, unread)"
exit $RC
