#!/bin/bash
# usage: commit_out.sh <OUT dir> <label>  -- copies OUT into the package's out folder unread, commits it.
set -u
OUT=${1:?}; LBL=${2:?}
WT=/Users/josephbailey/cov2d-cfsb-out-wt
D=docs/orchestration/state/2d-closeout/cov2d-purge-audit-20261206/cfs-fdct5b/$(basename "$OUT")
cd "$WT" || exit 2
[ -e "$D" ] && { echo "REFUSED: $D exists"; exit 2; }
mkdir -p "$D" || exit 2
for f in "$OUT"/*; do
  b=$(basename "$f")
  case "$b" in *.err) n="${b%.err}-err.txt";; *.out) n="${b%.out}-out.txt";; *.log) n="${b%.log}-log.txt";; *) n=$b;; esac
  cp -p -- "$f" "$D/$n" || exit 3
  cmp -s -- "$f" "$D/$n" || { echo "REFUSED: copy differs $b"; exit 3; }
done
[ "$(ls "$OUT" | wc -l)" -eq "$(ls "$D" | wc -l)" ] || { echo "REFUSED: count"; exit 3; }
for f in "$D"/*; do git check-ignore -q -- "$f" && { echo "REFUSED: ignored $f"; exit 3; }; done
for f in "$D"/*; do git add -- "$f" || exit 4; done
M=/private/tmp/claude-501/s/089719933888/scratchpad/copyb/msg-out-$(basename "$OUT").txt
printf '[receipt] CFS copy B %s OUT %s (committed before its content was read)\n\nUnder DIRECTOR-GO-20261208-CFSB-36af8aa3. Files copied byte-for-byte (cmp); *.err renamed *-err.txt.\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n' "$LBL" "$(basename "$OUT")" > "$M"
git -c user.name="cov2d" -c user.email="cov2d@minerva-omnifold.invalid" commit -q -F "$M" || exit 5
git log --format='%H %s' -1
for f in "$D"/*; do git ls-files --error-unmatch -- "$f" > /dev/null || { echo "NOT TRACKED $f"; exit 6; }; done
echo "COMMITTED $(ls "$D" | wc -l | tr -d ' ') files"
