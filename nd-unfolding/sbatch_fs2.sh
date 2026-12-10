#!/bin/bash
#SBATCH --account=m3246
#SBATCH --constraint=cpu
#SBATCH --qos=regular
#SBATCH --nodes=1
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# Fix study step (ii), the divergence test (fix-study-20261209/FIX-STUDY-DECLARATION.md §2, §8 row (ii)). One node,
# one wave: the five traced unfolds of fs_divergence_probe.TASKS on five lanes of 32 threads (RS1's thread count per
# process), then G0 and G1 read on the node by fs_divergence_analyze.py. Submit with the --time the director's GO names.
#   sbatch_fs2.sh <deploy> <pin> <out> <rs1-source> <rs1-sha256>
# <out>/queue.tsv must exist (fs_divergence_probe.py tasks). <rs1-source> is RS1's pinned A0 float32 base; the analysis
# copies it O_NOATIME into <out>/read/ and refuses unless the copy hashes to <rs1-sha256>.
# Writes only under <out>; refuses if <out>/log exists. Runs only from a clean deploy at <pin>. A failed task exits 255,
# so xargs starts nothing further. The products' SHA256SUMS are written whatever the outcome, before the analysis; the
# DONE receipt only when all five tasks ended with rc 0 AND the analysis wrote its record.
set -o pipefail   # NOT set -u
D="${1:?deploy}"; PIN="${2:?pin}"; OUT="${3:?out}"; RS1_SRC="${4:?rs1 source}"; RS1_SHA="${5:?rs1 sha256}"
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null)
dirty=$(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l)
if [ "$head_sha" != "$PIN" ] || [ "$dirty" -ne 0 ]; then
    echo "[fs2] refusing: deploy HEAD=$head_sha (pinned $PIN), $dirty modified tracked files" >&2; exit 2
fi
case "$RS1_SHA" in
    [0-9a-f]*) [ "${#RS1_SHA}" -eq 64 ] || { echo "[fs2] refusing: rs1 sha256 is not 64 hex" >&2; exit 2; } ;;
    *) echo "[fs2] refusing: rs1 sha256 is not hex" >&2; exit 2 ;;
esac
Q="$OUT/queue.tsv"
[ -s "$Q" ] || { echo "[fs2] refusing: no queue $Q" >&2; exit 2; }
n_q=$(grep -vc '^#' "$Q")
[ "$n_q" -eq 5 ] || { echo "[fs2] refusing: the queue has $n_q tasks, not 5" >&2; exit 2; }
L="$OUT/log"
[ ! -e "$L" ] || { echo "[fs2] refusing: $L exists" >&2; exit 2; }
[ ! -e "$OUT/runs" ] || { echo "[fs2] refusing: $OUT/runs exists" >&2; exit 2; }
[ ! -e "$OUT/read" ] || { echo "[fs2] refusing: $OUT/read exists" >&2; exit 2; }
mkdir -p "$L/tasks"
source "$D/setup_salloc_env.sh" > "$L/env.log" 2>&1
python3 -c "import lightgbm, scipy, numpy, sys; print('lightgbm', lightgbm.__version__, 'numpy', numpy.__version__, 'python', sys.version.split()[0])" >> "$L/env.log" 2>&1 \
    || { echo "[fs2] refusing: the environment lacks lightgbm/scipy" >&2; exit 7; }
P=5
echo "[fs2] job=$SLURM_JOB_ID host=$(hostname) pin=$PIN lanes=$P start=$(date -u +%FT%TZ)"
TIME_BIN="${FS2_TIME_BIN:-/usr/bin/time}"  # GNU time on the cluster; the local test substitutes a stand-in
export D Q L TIME_BIN
grep -v '^#' "$Q" | cut -f1 | xargs -P "$P" -I{} bash -c '
    id="$1"
    cols=(); while IFS= read -r x; do cols+=("$x"); done < <(awk -F "\t" -v id="$id" \
        '"'"'$1 == id { for (i = 1; i <= NF; i++) print $i }'"'"' "$Q")
    [ "${#cols[@]}" -gt 3 ] || exit 255
    [ "${cols[2]}" = "fs_divergence_probe.py" ] || exit 255
    python3 -c "import time; print(time.time())" > "$L/$id.start"
    ( cd "$D" && "$TIME_BIN" -v -o "$L/tasks/$id.time" python3 "nd-unfolding/${cols[2]}" "${cols[@]:3}" ) \
        > "$L/tasks/$id.log" 2>&1 || exit 255
    python3 -c "import time; print(time.time())" > "$L/$id.end.tmp" && mv "$L/$id.end.tmp" "$L/$id.end"' _ {}
rc=$?
echo "[fs2] queue rc=$rc end=$(date -u +%FT%TZ)"
# Pinned whatever the outcome: products and their trace directories
( cd "$OUT" && find runs -type f ! -name '*.partial*' ! -path 'runs/tmp/*' -print0 | sort -z | xargs -0 sha256sum ) > "$L/SHA256SUMS"
[ "$rc" -eq 0 ] || { echo "rc=$rc" > "$L/FAILED"; echo "[fs2] STOP: a task failed (rc=$rc)" >&2; exit 1; }
n_end=0
for id in $(grep -v '^#' "$Q" | cut -f1); do [ -e "$L/$id.end" ] && n_end=$((n_end + 1)); done
[ "$n_end" -eq "$n_q" ] || { echo "ended=$n_end of $n_q" > "$L/FAILED"; echo "[fs2] STOP: $n_end of $n_q tasks ended" >&2; exit 1; }
rm -rf "${OUT:?}/runs/tmp"
mkdir -p "$OUT/read"
( cd "$D" && python3 nd-unfolding/fs_divergence_analyze.py --runs "$OUT/runs" --rs1-source "$RS1_SRC" \
    --rs1-base "$OUT/read/rs1_A0_b-_j-.npz" --rs1-base-sha256 "$RS1_SHA" --threads 32 --out "$OUT/read/fs2-read.json" ) \
    > "$L/analyze.log" 2>&1
arc=$?
[ "$arc" -eq 0 ] && [ -s "$OUT/read/fs2-read.json" ] || { echo "analyze rc=$arc" > "$L/FAILED"; echo "[fs2] STOP: the analysis failed (rc=$arc)" >&2; exit 1; }
( cd "$OUT" && sha256sum read/fs2-read.json read/rs1_A0_b-_j-.npz ) > "$L/READ-SHA256SUMS"
echo "{\"tasks\": $n_q, \"ended\": $n_end, \"rc\": 0, \"analyze_rc\": 0, \"job\": \"$SLURM_JOB_ID\", \"pin\": \"$PIN\"}" > "$L/DONE"
echo "[fs2] DONE end=$(date -u +%FT%TZ) $(tail -1 "$L/analyze.log")"
