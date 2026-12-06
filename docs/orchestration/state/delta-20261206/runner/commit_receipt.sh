#!/bin/bash
# Commit one fetched receipt directory so that nothing it lists can be left untracked.
# usage: commit_receipt.sh <receipt-dir-in-repo> "<commit message>"
# 1. Every SHA256SUMS under the dir must verify against the files on disk (bytes unchanged since the fetch).
# 2. The whole dir is added with -f (the repository ignores *.out; a plain add silently drops runner.out).
# 3. Every entry of every SHA256SUMS must then be tracked (git ls-files --error-unmatch) and its STAGED blob must
#    hash to the listed sum. Any failure refuses the commit, and nothing is committed.
set -u
[ "$#" -eq 2 ] || { echo "REFUSED: usage: commit_receipt.sh <dir> <message>"; exit 2; }
DIR=${1%/}; MSG=$2
[ -d "$DIR" ] || { echo "REFUSED: no dir $DIR"; exit 2; }
sums=$(find "$DIR" -name SHA256SUMS -type f | sort)
[ -n "$sums" ] || { echo "REFUSED: no SHA256SUMS under $DIR"; exit 2; }
for S in $sums; do (cd "$(dirname "$S")" && shasum -a 256 -c SHA256SUMS >/dev/null 2>&1) || { echo "REFUSED: $S does not verify on disk"; exit 3; }; done
git add -f -- "$DIR" || exit 3
n=0; bad=0
for S in $sums; do
  d=$(dirname "$S")
  while read -r sum entry; do
    f="$d/${entry#./}"; n=$((n + 1))
    git ls-files --error-unmatch -- "$f" >/dev/null 2>&1 || { echo "UNTRACKED $f"; bad=$((bad + 1)); continue; }
    [ "$(git show ":$f" | shasum -a 256 | cut -d' ' -f1)" = "$sum" ] || { echo "MISMATCH $f"; bad=$((bad + 1)); }
  done < "$S"
done
[ "$bad" -eq 0 ] || { echo "REFUSED: $bad of $n listed files untracked or mismatched; nothing committed"; exit 4; }
git commit -q -m "$MSG" || exit 5
echo "committed $(git rev-parse HEAD): $n listed files tracked and matching"
