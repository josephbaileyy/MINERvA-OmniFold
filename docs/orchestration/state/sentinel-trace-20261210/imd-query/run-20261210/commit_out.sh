#!/bin/bash
# Commit the IMD OUT unread: a fresh receipts branch from main, the OUT files with .txt added where missing
# (*.out is gitignored), and OUT-SHA256SUMS.txt of the files as written. Reads no file's content.
# usage: commit_out.sh <OUT dir>
set -u
OUT=${1:?usage: commit_out.sh <OUT dir>}
[ -d "$OUT" ] || { echo "no OUT $OUT"; exit 2; }
REPO=/Users/josephbailey/local-research/MINERvA-OmniFold
WT=/Users/josephbailey/imd-receipts-wt
BR=receipts/imd-query-run-20261210
DEST=docs/orchestration/state/sentinel-trace-20261210/imd-query/run-20261210
export GIT_AUTHOR_NAME=ibu-chi GIT_AUTHOR_EMAIL=ibu-chi@minerva-omnifold.invalid GIT_COMMITTER_NAME=ibu-chi GIT_COMMITTER_EMAIL=ibu-chi@minerva-omnifold.invalid
~/journal-editor-tools/new_wt.sh "$BR" "$WT" origin/main | tail -1 | grep -q '^NEW-WT :: PASS' || { echo "new_wt failed"; exit 3; }
cd "$WT" || exit 3
[ "$(git rev-parse --abbrev-ref HEAD)" = "$BR" ] || { echo "wrong branch"; exit 3; }
mkdir -p "$DEST" || exit 3
( cd "$OUT" && shasum -a 256 * ) > "$DEST/OUT-SHA256SUMS.txt" || exit 3
for f in "$OUT"/*; do
  b=$(basename "$f")
  case "$b" in *.txt) d=$b ;; *) d=$b.txt ;; esac
  cp -p "$f" "$DEST/$d" || exit 3
done
printf 'OUT %s\ncopied %s files; a name without .txt got .txt added; OUT-SHA256SUMS.txt is the sha256 of each file as written\n' \
  "$OUT" "$(ls -1 "$OUT" | wc -l | tr -d ' ')" > "$DEST/COPY.txt"
case "$(ls "$DEST" | tr '[:upper:]' '[:lower:]')" in *atime*) echo "an atime-named file: stop"; exit 4 ;; esac
git add "$DEST" || exit 3
printf '[receipt] IMD query run (DIR-GO-IMD-20261210): the OUT, committed before it is read\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n' > "$OUT/../commit-msg.txt"
git commit -q -F "$OUT/../commit-msg.txt" || { echo "commit failed"; exit 3; }
for f in "$DEST"/*; do git ls-files --error-unmatch "$f" > /dev/null || { echo "UNTRACKED $f"; exit 3; }; done
git push -q -u origin "$BR" || { echo "push failed"; exit 5; }
echo "COMMITTED $(git rev-parse HEAD) on $BR (pushed)"
