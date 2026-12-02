#!/bin/bash
# cov2d pscratch health probe (director 2026-12-02): read-only metadata only, each command under timeout 60, timed.
# No mkdir, no write, no file opened. Targets are non-protected: josephrb's pscratch root and covfix-pg (the dir itself).
echo "health host=$(hostname) utc=$(date -u +%FT%TZ)"
run() {
  local t0 t1 rc
  t0=$(date +%s.%N)
  timeout 60 "$@" 2>&1 | sed 's/^/  | /'
  rc=${PIPESTATUS[0]}
  t1=$(date +%s.%N)
  printf 'TIMING rc=%s secs=%s cmd=%s\n' "$rc" "$(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.3f", b-a}')" "$*"
}
run ls -ld /pscratch/sd/j/josephrb
run stat /pscratch/sd/j/josephrb
run ls -ld /pscratch/sd/j/josephrb/covfix-pg
run stat /pscratch/sd/j/josephrb/covfix-pg
run df -h /pscratch
echo "health end utc=$(date -u +%FT%TZ)"
