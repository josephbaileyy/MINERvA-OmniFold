#!/bin/bash
#SBATCH --job-name=ex_proton
#SBATCH --nodes=1
set -u
[ "$#" -eq 4 ] || { echo "usage: job.sh <deploy> <M> <work> <rows>" >&2; exit 2; }
D=$1; M=$2; W=$3; ROWS=$4
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "bad M: $M" >&2; exit 2; }
[[ $ROWS =~ ^[1-9][0-9]*$ ]] || { echo "bad rows: $ROWS" >&2; exit 2; }
[ -d "$D" ] && [ -d "$W" ] || { echo "missing deploy or work dir" >&2; exit 2; }
h=$(git -C "$D" rev-parse HEAD) || { echo "git rev-parse failed" >&2; exit 2; }
[ "$h" = "$M" ] || { echo "deploy HEAD $h != $M" >&2; exit 2; }
[ -z "$(git -C "$D" --no-optional-locks status --porcelain)" ] || { echo "deploy not clean" >&2; exit 2; }

mkdir -p "$W/logs" || exit 3
: > "$W/logs/work.log"

PKG_TXT="$D/docs/orchestration/launch-kit/example/package.txt"
unmeasured=()
[ -f "$PKG_TXT" ] || { echo "no $PKG_TXT" >&2; exit 2; }
while IFS= read -r line; do
  if [[ $line =~ ^row:[[:space:]]*([A-Za-z0-9_-]+)[[:space:]]+measure=this-job$ ]]; then
    unmeasured+=("${BASH_REMATCH[1]}")
  fi
done < "$PKG_TXT"

if [ "${#unmeasured[@]}" -gt 0 ]; then
  [ "$ROWS" -eq 1 ] || { echo "unmeasured row kind requires rows=1 (no node fill), got $ROWS" >&2; exit 2; }
  for kind in "${unmeasured[@]}"; do
    printf 'measured 1 row of kind %s\n' "$kind" >> "$W/logs/work.log"
  done
else
  for ((i = 1; i <= ROWS; i++)); do
    printf 'row %d processed\n' "$i" >> "$W/logs/work.log"
  done
fi

printf '{"commit": "%s", "rows": %s, "unmeasured_count": %d, "main_work": "done"}\n' \
  "$M" "$ROWS" "${#unmeasured[@]}" > "$W/status.json"

# Last step: write the final result.
printf 'RESULT commit=%s rows=%s status=OK\n' "$M" "$ROWS" > "$W/result.txt"
echo "[example] RESULT commit=$M rows=$ROWS"
exit 0
