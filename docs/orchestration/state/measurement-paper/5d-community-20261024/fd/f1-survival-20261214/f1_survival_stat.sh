#!/bin/bash
# F1 GENIE v3 sample survival, STAT ONLY (tier3-design, 2026-12-14; DIR-RULING-S3-TUNES-VS-DATA-20261214 item 2).
# Each path below is stat()ed once (size, atime, mtime). stat reads no contents, moves no atime and lists no directory.
# Nothing is written on the cluster; the report goes to stdout. The 9 paths come from committed records only:
#   fd/receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS (gen5d/*, gst/*) and gen5d/*.meta.json (inputs, normalisation).
# cov2d (2026-12-14): $F1/f1b3/prep is PROTECTED, and $F1 and $F1/f1b3 are its ANCESTORS. So: no path at or under prep,
# no listing of any directory, exact named files only. A path that breaks this refuses the whole run (exit 2) before
# any stat. Exit 0 = all 9 found as regular files; 1 = at least one missing or not a regular file; 2 = refused.
# Launched from a /dev/shm copy of itself ($1), which it deletes at exit.
set -u
SELF=${1:?usage: f1_survival_stat.sh <path of this copy>}
trap 'rm -f -- "$SELF"' EXIT
F1=/pscratch/sd/j/josephrb/fd-f1-20261027
PATHS=(
  "$F1/f1b3/gen5d/genie_v3_ar23_xsec5d.npz"
  "$F1/f1b3/gen5d/genie_v3_ar23_xsec5d.meta.json"
  "$F1/f1b3/gen5d/genie_v3_g18_xsec5d.npz"
  "$F1/f1b3/gen5d/genie_v3_g18_xsec5d.meta.json"
  "$F1/f1b3/gst/genie_v3_ar23_ALL.gst.root"
  "$F1/f1b3/gst/genie_v3_g18_ALL.gst.root"
  "$F1/f1a/graphs_AR23_20i_00_000.root"
  "$F1/f1a/graphs_G18_10a_02_11b.root"
  "$F1/f1a/flux_phi_t_0_100.root"
)
[ "${#PATHS[@]}" -eq 9 ] || { echo "REFUSED: ${#PATHS[@]} paths, not 9"; exit 2; }
for p in "${PATHS[@]}"; do
  case "$p" in
    "$F1"/f1b3/prep|"$F1"/f1b3/prep/*) echo "REFUSED: $p is at or under the protected $F1/f1b3/prep"; exit 2 ;;
    *..*|*//*|*/) echo "REFUSED: $p is not a plain absolute file path"; exit 2 ;;
    "$F1"/*) ;;
    *) echo "REFUSED: $p is outside $F1"; exit 2 ;;
  esac
done
echo "node $(hostname) $(date -u +%FT%TZ)"
echo "script sha256 $(sha256sum -- "$SELF" | cut -d' ' -f1)"
now=$(date +%s)
missing=0
printf '%-8s %14s %9s %9s  %s\n' state bytes atime_d mtime_d path
for p in "${PATHS[@]}"; do
  line=$(stat -c '%F|%s|%X|%Y' -- "$p" 2>/dev/null)
  if [ -z "$line" ]; then
    printf '%-8s %14s %9s %9s  %s\n' MISSING - - - "$p"; missing=$((missing + 1)); continue
  fi
  IFS='|' read -r kind size at mt <<<"$line"
  if [ "$kind" != "regular file" ]; then
    printf '%-8s %14s %9s %9s  %s\n' NOTFILE "$size" - - "$p"; missing=$((missing + 1)); continue
  fi
  printf '%-8s %14d %9.1f %9.1f  %s\n' FOUND "$size" "$(( (now - at) * 10 / 86400 ))e-1" "$(( (now - mt) * 10 / 86400 ))e-1" "$p"
done
echo "F1-SURVIVAL :: $([ "$missing" -eq 0 ] && echo ALL-FOUND || echo "MISSING=$missing") :: listed=9"
[ "$missing" -eq 0 ]
