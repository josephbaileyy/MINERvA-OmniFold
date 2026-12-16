#!/bin/bash
# fs4 T1 mutation receipts at a pinned head, from the clean dev worktree (ops slot 2 GO, 2026-12-14).
#   mut-driver.sh <40-hex head> <worktree> <out dir>
# Refuses unless HEAD is exactly <head>, the tree is clean (tracked and untracked), and <out dir> does not exist.
# MUT_TMPDIR (required, E5): an existing private mode-0700 temp base, exported as TMPDIR. The runners and their child
# suites make their temp dirs under it (the runner harness passes TMPDIR to its child, read 2).
set -u
WANT=${1:?head}; WT=${2:?worktree}; O=${3:?out dir}
[[ "$WANT" =~ ^[0-9a-f]{40}$ ]] || { echo "refusing: head '$WANT' is not 40-hex" >&2; exit 2; }
[ ! -e "$O" ] || { echo "refusing: $O exists" >&2; exit 2; }
# MUT_TMPDIR is checked before anything is created (read 2): it must already exist, be a real directory (not a
# symlink) at mode 0700, be absolute, and lie outside <out dir>.
MT="${MUT_TMPDIR:-}"
[[ "$MT" == /* ]] && [ -d "$MT" ] && [ ! -L "$MT" ] && [ "$(stat -c %a "$MT")" = 700 ] \
  || { echo "refusing: MUT_TMPDIR '${MT}' is not an existing absolute 0700 directory" >&2; exit 2; }
case "$MT/" in "${O%/}/"*) echo "refusing: MUT_TMPDIR is inside <out dir>" >&2; exit 2 ;; esac
cd "$WT" || exit 2
HEADNOW=$(git rev-parse HEAD) || exit 2
[ "$HEADNOW" = "$WANT" ] || { echo "refusing: HEAD $HEADNOW != $WANT" >&2; exit 2; }
[ -z "$(git status --porcelain --untracked-files=all)" ] || { echo "refusing: the tree is not clean" >&2; exit 2; }
PY=/home/agent/miniconda3/bin/python3
[ -x "$PY" ] || { echo "refusing: $PY missing" >&2; exit 2; }
mkdir -p "$O" || exit 2
export PATH=/home/agent/miniconda3/bin:$PATH PYTHONPATH= OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  PYTHONDONTWRITEBYTECODE=1 TMPDIR="$MT"
FILES="fs4_t1_entry.py fs4_t1_members.py fs4_t1_queue.py fs4_t1_queue.sha256 fs4_t1_prep_probe.py sbatch_fs4_t1.sh sbatch_fs4_t0.sh tests/fs4_t1_derived.py tests/test_fs4_t1_entry.py tests/fs4_t1_entry_mutation.py tests/test_fs4_t1_members.py tests/fs4_t1_members_mutation.py tests/test_fs4_t1_runner.py tests/fs4_t1_runner_mutation.py tests/test_fs4_t1_prep_probe.py tests/fs4_t1_prep_probe_mutation.py"
ver=$("$PY" -c 'import sys, numpy
try:
    import lightgbm; l = "lightgbm " + lightgbm.__version__
except ImportError:
    l = "no lightgbm"
print("Python %s, numpy %s, %s" % (sys.version.split()[0], numpy.__version__, l))')
hdr() { echo "# HEAD $(git rev-parse HEAD)"; echo "# dev worktree on omni-fleet ($(uname -sr)), clean, $ver ($PY), nice 19, BLAS threads 1, $(date -u +%FT%TZ)"
  (cd nd-unfolding && sha256sum $FILES | sed 's/^/# /'); }
rc_all=0
for m in entry members prep_probe runner; do
  extra=""; [ "$m" = runner ] && extra="--jobs 1"
  ( hdr; echo "# command: nice -n 19 python3 -B nd-unfolding/tests/fs4_t1_${m}_mutation.py $extra"
    nice -n 19 "$PY" -B "nd-unfolding/tests/fs4_t1_${m}_mutation.py" $extra 2>&1; r=$?; echo "# exit $r"
    echo "# end $(date -u +%FT%TZ)"; exit $r ) > "$O/mutation_$m.txt"  # a subshell: exit leaves it, not the driver
  r=$?; echo "$m rc=$r $(grep -E '^MUTATION CHECK' "$O/mutation_$m.txt" | tail -1)"
  [ "$r" -eq 0 ] || rc_all=1
  # the tree must still be clean and at the head after each runner
  [ "$(git rev-parse HEAD)" = "$WANT" ] && [ -z "$(git status --porcelain --untracked-files=all)" ] || { echo "STOP: the tree changed during $m" >&2; exit 3; }
done
# fail closed: every runner left a receipt whose last MUTATION CHECK line and exit line are present
for m in entry members prep_probe runner; do
  grep -q '^MUTATION CHECK :: ' "$O/mutation_$m.txt" 2>/dev/null && grep -q '^# exit ' "$O/mutation_$m.txt" \
    || { echo "STOP: no complete receipt for $m" >&2; exit 4; }
done
echo "DRIVER :: all 4 receipts present :: rc_all=$rc_all"
exit $rc_all
