#!/bin/bash
# Derived from launch-gpu-fetch-repro-m3.sh (a9713fb0) for amendment 3: only M, the checkout, the amendment and the names change.
# IBUCOV-F GPU fetch-repro connect (gpu-bulk/ibucovf_gpu_connect.sh fetch-repro) under BINDING-3 amendment 3, from
# ~/ibucovf-M4 at M‴ (523a7d18), under caffeinate (AC power).
# usage: launch-gpu-fetch-repro-m4.sh [--check-only]
# IBUCOVF_CPU_PILOT = the committed CPU extract receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot/ in the
# M‴ checkout; its central_G18.npz and .done must match that extract's committed SHA256SUMS before the driver runs.
# The driver itself takes the one logged ibucovf_gpurepro job, checks its sacct row first and compares bit for bit
# (rc 0 identical, rc 7 different). --check-only runs the driver's local gates only (no OUT, no connect).
# stdout and rc land beside OUT.
[ "$#" -eq 0 ] || { [ "$#" -eq 1 ] && [ "$1" = --check-only ]; } || { echo "REFUSED: usage: launch-gpu-fetch-repro-m4.sh [--check-only]"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
FLAG=${1:-}
PK=/Users/josephbailey/ibucovf-M4/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128
REF=$PK/receipts/connects-20261202/fetch-pilot-20261203T041251Z/pilot
LOG=/Users/josephbailey/ibucov-data/ibucovf-submissions.log
M=523a7d185e1aa8bfe8e121675a1766df25afd4cd
for f in central_G18.npz central_G18.done; do
  [ -f "$REF/$f" ] && [ ! -L "$REF/$f" ] || { echo "REFUSED: no regular $REF/$f"; exit 3; }
  want=$(awk -v f="$f" '$2 == f || $2 == "*" f {print $1}' "$REF/SHA256SUMS")
  [[ "$want" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: $f is not exactly once in the extract's SHA256SUMS"; exit 3; }
  got=$(shasum -a 256 "$REF/$f") || { echo "REFUSED: sha256 of $f"; exit 3; }
  [ "${got%% *}" = "$want" ] || { echo "REFUSED: $f is ${got%% *}, the extract's SHA256SUMS says $want"; exit 3; }
  echo "cpu extract $f $want"
done
[ -z "$(git -C "$PK" status --porcelain -- receipts/connects-20261202/fetch-pilot-20261203T041251Z)" ] || { echo "REFUSED: the CPU extract differs from M‴"; exit 3; }
cd /tmp || exit 3
if [ "$FLAG" = --check-only ]; then
  env IBUCOVF_LOG="$LOG" IBUCOVF_CPU_PILOT="$REF" /bin/bash "$PK/gpu-bulk/ibucovf_gpu_connect.sh" fetch-repro /Users/josephbailey/ibucov-data/connects/fetch-repro-check-only "$M" --check-only
  rc=$?; echo "driver_rc=$rc"; exit "$rc"
fi
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/fetch-repro-$TS
echo "OUT=$OUT"
env IBUCOVF_LOG="$LOG" IBUCOVF_CPU_PILOT="$REF" \
  caffeinate -i /bin/bash "$PK/gpu-bulk/ibucovf_gpu_connect.sh" fetch-repro "$OUT" "$M" > "$OUT.driver.txt" 2>&1
rc=$?; echo "$rc" > "$OUT.rc"; echo "driver_rc=$rc"; date -u +%FT%TZ; cat "$OUT.driver.txt"
