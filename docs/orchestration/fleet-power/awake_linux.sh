# awake_linux.sh: the Linux arm of the eavail139 keep-awake step (the director's ruling, 2026-12-14, fleet portability).
# Linux has no caffeinate, and the fleet VM does not sleep, so this arm is a literal no-op. CAF is this script's own
# pid, so every later `kill -0 "$CAF"` re-check holds while the script runs. The arm is reached only after the
# power predicate has PASSED: it sits below the predicate and below the check-only exit. render_portable.py pins this
# file's sha256 and renders it in place of the caffeinate start; make_connect_order3.py --check catches drift.
CAF=$$
c="none: the fleet VM does not sleep ($POWER)"
