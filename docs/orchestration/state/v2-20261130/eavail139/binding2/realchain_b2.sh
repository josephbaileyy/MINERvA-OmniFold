#!/bin/bash
# EAVAIL139 binding 2 PRE-GO item 3: realchain_b2.py on a noatime APFS image (macOS), then clean up.
# Usage: realchain_b2.sh VENV REPO RECEIPT_DIR
#   VENV         a venv with PyROOT + uproot + numpy (its bin/python runs the driver and every tool)
#   REPO         a clean checkout at M;  RECEIPT_DIR must not exist
# It installs ONE .pth in VENV (os.O_NOATIME = 0, macOS has none) for the run only, and removes it on exit.
# REALCHAIN_RUNNER (optional) runs another copy of realchain_b2.py: the mutant checks use it; the receipt run does not.
set -euo pipefail
[ $# -eq 3 ] || { echo "usage: $0 VENV REPO RECEIPT_DIR" >&2; exit 2; }
VENV=$1 REPO=$2 RCPT=$3
PY="$VENV/bin/python3"
RUNNER=${REALCHAIN_RUNNER:-$REPO/docs/orchestration/state/v2-20261130/eavail139/binding2/realchain_b2.py}
echo "runner $RUNNER sha256 $(shasum -a 256 "$RUNNER" | cut -d' ' -f1)"
[ -x "$PY" ] || { echo "REFUSED: $PY is not executable" >&2; exit 2; }
[ ! -e "$RCPT" ] || { echo "REFUSED: $RCPT exists" >&2; exit 2; }
W="$HOME/eav139-realchain-run"
[ ! -e "$W" ] || { echo "REFUSED: $W exists (a previous run's leftovers?)" >&2; exit 2; }
SITE=$("$PY" -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
PTH="$SITE/eav139_realchain_noatime.pth"
[ ! -e "$PTH" ] || { echo "REFUSED: $PTH exists" >&2; exit 2; }
mkdir -m 700 "$W"
mkdir -m 700 "$W/t" "$W/mnt"
DEV=""
cleanup() {
  rm -f "$PTH"
  if [ -n "$DEV" ]; then diskutil eject "$DEV" >/dev/null 2>&1 || hdiutil detach -force "$DEV" >/dev/null 2>&1 || true; fi
  if mount | grep -qF " on $W/mnt "; then echo "WARNING: $W/mnt is still mounted; $W kept" >&2; return; fi
  rm -rf "${W:?}"
}
trap cleanup EXIT
IMG="$W/rc.sparseimage"
hdiutil create -quiet -size 2g -fs APFS -volname e139rc -type SPARSE "$IMG" 2>/dev/null
[ -f "$IMG" ] || { echo "REFUSED: no image was created" >&2; exit 2; }
ATT=$(diskutil image attach --nobrowse --mountPoint "$W/mnt" --mountOptions noatime "$IMG")
DEV=$(printf '%s\n' "$ATT" | awk 'NR==1 {print $1}')
mount | grep -F " on $W/mnt " | grep -q noatime || { echo "REFUSED: $W/mnt is not mounted noatime" >&2; exit 2; }
mkdir "$W/mnt/root"
printf '%s\n' 'import os; os.O_NOATIME = getattr(os, "O_NOATIME", 0)' > "$PTH"
echo "pth $PTH sha256 $(shasum -a 256 "$PTH" | cut -d' ' -f1)"
set +e
env TMPDIR="$W/t" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
  nice -n 19 "$PY" -B "$RUNNER" \
  "$REPO" "$W/mnt/root" "$RCPT" </dev/null
rc=$?
set -e
echo "realchain_b2.py rc=$rc"
exit $rc
