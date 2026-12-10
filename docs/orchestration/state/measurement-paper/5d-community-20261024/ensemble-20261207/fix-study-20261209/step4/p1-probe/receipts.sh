#!/bin/bash
# Fix study step (iv) P1 probe receipts at a committed head, in a clean clone: the probe's tests under the laptop
# python and under /usr/bin/python3 (the bootstrap's interpreter family), the mutation check, and the syntax checks
# (bash -n on the launcher; the probe parsed as Python 3.6, the login node's /usr/bin/python3; no bytecode kept).
#   receipts.sh <head sha> <source repo or worktree> <out dir>
HEADSHA=${1:?head}; SRC=${2:?source}; O=${3:?out dir}
[ ! -e "$O" ] || { echo "refusing: $O exists" >&2; exit 2; }
TT=$(getconf DARWIN_USER_TEMP_DIR); TT=${TT%/}
[ -d "$TT" ] && [ "${#TT}" -le 54 ] || { echo "refusing: TMPDIR $TT is missing or longer than 54 characters" >&2; exit 2; }
W=$(mktemp -d "$TT/p1-rcpt.XXXXXX") || exit 2
trap 'rm -rf "$W"' EXIT
C=$W/clone
mkdir -p "$O" || exit 2
git clone -q --no-hardlinks "$SRC" "$C" || exit 2
git -C "$C" -c advice.detachedHead=false checkout -q "$HEADSHA" || exit 2
cd "$C" || exit 2
export PYTHONDONTWRITEBYTECODE=1 TMPDIR=$TT
FILES="fs4_p1_probe.py fs4_p1_launch.sh tests/test_fs4_p1_probe.py tests/fs4_p1_mutation.py pfb_copy_launch.sh tests/fb_pilot_s_derived.py"
hdr() { echo "# HEAD $(git -C "$C" rev-parse HEAD)"; echo "# clean clone, $1, $(date -u +%FT%TZ)"
  (cd "$C/nd-unfolding" && shasum -a 256 $FILES | sed 's/^/# /'); }
PY=/Users/josephbailey/miniconda3/bin/python3
for pair in "laptop:$PY" "usr_bin_python3:/usr/bin/python3"; do
  n=${pair%%:*}; p=${pair#*:}
  v="Python $($p -c 'import sys; print(sys.version.split()[0])') ($p)"
  { hdr "$v"; echo "# command: $p -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_p1_probe.py"
    "$p" -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4_p1_probe.py 2>&1; echo "# exit $?"; } > "$O/tests_$n.txt"
done
echo "# __pycache__ dirs in the clone after the direct test runs: $(find "$C" -name __pycache__ -not -path '*/.git/*' | wc -l | tr -d ' ')" > "$O/pycache.txt"
{ hdr "Python $($PY -c 'import sys; print(sys.version.split()[0])'), nice 19"; echo "# command: nice -n 19 python3 -B nd-unfolding/tests/fs4_p1_mutation.py --jobs 1"
  nice -n 19 "$PY" -B nd-unfolding/tests/fs4_p1_mutation.py --jobs 1 2>&1; echo "# exit $?"; } > "$O/mutation.txt"
{ hdr "bash $(bash --version | head -1)"
  echo "# command: bash -n on the launcher && the probe parsed as Python 3.6 && compiled by /usr/bin/python3 (no bytecode kept)"
  bash -n nd-unfolding/fs4_p1_launch.sh \
    && "$PY" -c 'import ast, sys; ast.parse(open(sys.argv[1]).read(), feature_version=(3, 6))' nd-unfolding/fs4_p1_probe.py \
    && /usr/bin/python3 -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec")' nd-unfolding/fs4_p1_probe.py 2>&1; echo "# exit $?"
  echo "# clone status: $(git status --porcelain --untracked-files=all | wc -l | tr -d ' ') lines"; } > "$O/syntax.txt"
echo done
