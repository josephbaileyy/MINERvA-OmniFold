#!/bin/bash
# Mutant campaign on the FINAL bytes (director GO 2026-12-09, gated on load): wait until the 1-min load < 12, then one
# process at a time, nice 19, BLAS/OMP=1. Refuses if any input differs from shas-at-harness.txt or the unmutated
# baseline fails.
#   1. baseline: helpers, the fast rev 11 harness, the full harness, the guard-main tests, all unmutated;
#   2. guard-main: only the one r4 survivor ("uniqueness not shared across lists"). guard-main.sh is byte-identical to r4
#      and the r4 campaign killed the other 122 (rev11-stage/mutants-guard-r4.txt); the test file only gained a has_
#      line, and an added check can only add failures;
#   3. mutate_rev11_wrapper.py: every wrapper, release, gate and overlap mutant (fast harness, then the full one).
set -u
S=$(cd "$(dirname "$0")" && pwd); cd "$S" || exit 2
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 PYTHONUNBUFFERED=1 LC_ALL=C
PY=/Users/josephbailey/miniconda3/bin/python3
L=$S/mutants-final.log
log() { echo "$(date -u +%FT%TZ) $*" >> "$L"; }
log "start pid $$"
shasum -a 256 -c shas-at-harness.txt >> "$L" 2>&1 || { log "REFUSED: an input differs from shas-at-harness.txt"; exit 2; }
while :; do
  one=$(sysctl -n vm.loadavg | awk '{ print $2 }')
  if [[ $one =~ ^[0-9]+(\.[0-9]+)?$ ]] && awk -v l="$one" 'BEGIN { exit !(l < 12) }'; then log "load $one < 12: go"; break; fi
  log "load '$one': waiting"; sleep 60
done
mkdir -p "$S/mut-tmp-final" && export TMPDIR=$S/mut-tmp-final
log "baseline start"
B=$S/baseline-final.txt
BD=$(mktemp -d "$TMPDIR/baseline.XXXXXX") || { log "REFUSED: no baseline dir"; exit 2; }   # a copy, as the mutants run
cut -c67- shas-at-harness.txt | while IFS= read -r f; do cp -p "$f" "$BD/$f"; done
{ nice -n 19 "$PY" -I "$BD/test_rev11_helpers.py" "$BD" | tail -1
  nice -n 19 bash "$BD/wl-r11-run.sh" | tail -1
  nice -n 19 bash "$BD/wl-harness.sh" | tail -1
  GUARD=$BD/guard-main.sh nice -n 19 bash "$BD/test_cov2d_condb_guard.sh" | tail -1; } > "$B" 2>&1
rm -rf "${BD:?}"
printf '%s\n' "ALL PASS" "R11 pass [0-9]* fail 0" "HARNESS pass [0-9]* fail 0" "ALL PASS" > "$S/.want"
if ! paste "$B" "$S/.want" | awk -F'\t' '{ if ($1 !~ "^" $2 "$") bad = 1 } END { exit bad || NR != 4 }'; then
  rm -f "$S/.want"; log "REFUSED: baseline failed ($(tr '\n' '|' < "$B"))"; exit 2; fi
rm -f "$S/.want"; log "baseline ok ($(tr '\n' '|' < "$B"))"
log "guard-main survivor start"
nice -n 19 "$PY" -I -u - > mutants-guard-final.txt 2>&1 <<'PYEOF'
import os, sys
ns = {"__file__": os.path.abspath("mutate_cov2d_condb_guard.py"), "__name__": "notmain"}
exec(compile(open("mutate_cov2d_condb_guard.py").read(), "mutate_cov2d_condb_guard.py", "exec"), ns)
keep = [m for m in ns["MUTANTS"] if m[0] == "uniqueness not shared across lists"]
assert len(keep) == 1, len(keep)
ns["MUTANTS"][:] = keep
sys.argv = ["mutate_cov2d_condb_guard.py"]
sys.exit(ns["main"]())
PYEOF
log "guard-main survivor rc $?"
log "wrapper driver start"
nice -n 19 "$PY" -I -u mutate_rev11_wrapper.py > mutants-wrapper-final.txt 2>&1; log "wrapper driver rc $?"
shasum -a 256 -c shas-at-harness.txt >> "$L" 2>&1 && log "inputs unchanged at end" || log "WARNING: inputs changed during the run"
log "end"
