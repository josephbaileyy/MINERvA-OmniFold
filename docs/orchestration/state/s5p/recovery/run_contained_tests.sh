#!/usr/bin/env bash
# ISSUE-86
# 1. Create a disposable directory inside the caller's TMPDIR (default /tmp).
# 2. Run both frozen pytest files with that directory as TMPDIR.
# 3. After pytest exits, remove the directory and return pytest's status.
set -u

script_dir=$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd) || exit

# Protect directory creation until the cleanup trap is installed.
trap '' HUP INT TERM
test_tmp=$(mktemp -d -- "${TMPDIR:-/tmp}/s5p-recovery.XXXXXXXX") || exit
trap 'rm -rf -- "${test_tmp:?}"' EXIT
# Bash defers these traps until the foreground command has exited.
trap ':' HUP INT TERM

TMPDIR="$test_tmp" PYTHONDONTWRITEBYTECODE=1 \
    "${PYTHON:-python3}" -m pytest -q -p no:cacheprovider \
    "$script_dir/test_s5p_recovery.py" "$script_dir/test_s5p_recovery_world.py"
exit "$?"
