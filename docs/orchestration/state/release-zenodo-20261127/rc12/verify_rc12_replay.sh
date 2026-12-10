#!/bin/bash
# Verify the RC12 replay tarball in a fresh venv per interpreter, as rc11/verify_rc11_replay.sh did: an empty directory,
# the tarball unpacked there, pip install -r requirements.txt, then code/verify_rc.py under env -i with an empty HOME and
# the README's thread caps.
# RC12 adds (cov2d's conditions for running verify_rc.py, 2026-12-09, via the compute-director): before verify_rc.py
# runs, the unpacked data/figs/fig_arrays.npz must have sha256 FIGS_SHA (else this interpreter is skipped, rc=1); and
# TMPDIR is a fresh directory under the private per-user DARWIN_USER_TEMP_DIR, removed after the run. Any failed step
# (the version probe, unpack, venv, pip install and freeze, either SHA256SUMS check, verify_rc.py) counts toward the
# exit status.
# usage: verify_rc12_replay.sh TARBALL SCRATCH PYTHON...
set -u
FIGS_SHA=72394a2b4eff9f14b01903ff97525bcb690c2adee58ccaf573a8d95139b415b8
TB=$1; S=$2; shift 2
NM=$(basename "$TB" .tar.gz)
BASE=$(getconf DARWIN_USER_TEMP_DIR) || { echo "no DARWIN_USER_TEMP_DIR"; exit 9; }
[ -n "$BASE" ] && [ -d "$BASE" ] && [ "$(stat -f %Lp "$BASE")" = 700 ] || { echo "DARWIN_USER_TEMP_DIR $BASE is not a 0700 dir"; exit 9; }
echo "tarball: $NM.tar.gz sha256 $(shasum -a 256 "$TB" | cut -c1-64)"
fails=0
for PY in "$@"; do
  V=$("$PY" -c 'import platform; print(platform.python_version())') && [ -n "$V" ] || { echo "== $PY: no version"; fails=$((fails + 1)); continue; }
  D="$S/py$V"
  rm -rf "$D"; mkdir -p "$D/run" "$D/home"
  echo "== $PY (Python $V)"
  tar -xzf "$TB" -C "$D/run"; r=$?; echo "unpack rc=$r"; [ "$r" = 0 ] || { fails=$((fails + 1)); continue; }
  got=$(shasum -a 256 "$D/run/$NM/data/figs/fig_arrays.npz" | cut -c1-64)
  if [ "$got" != "$FIGS_SHA" ]; then echo "fig_arrays.npz sha256 $got is not $FIGS_SHA: not run"; fails=$((fails + 1)); continue; fi
  echo "fig_arrays.npz sha256 $got (cov2d's condition 3)"
  "$PY" -m venv "$D/venv" > "$D/venv.log" 2>&1; r=$?; echo "venv rc=$r"; [ "$r" = 0 ] || { fails=$((fails + 1)); continue; }
  "$D/venv/bin/python3" -m pip install -q -r "$D/run/$NM/requirements.txt" > "$D/pip.log" 2>&1; r=$?; echo "pip rc=$r"
  [ "$r" = 0 ] || { fails=$((fails + 1)); continue; }
  "$D/venv/bin/python3" -m pip freeze > "$D/freeze.txt" || { echo "pip freeze failed"; fails=$((fails + 1)); }
  echo "resolved: $(/usr/bin/grep -E '^(numpy|scipy|matplotlib)==' "$D/freeze.txt" | tr '\n' ' ')"
  cd "$D/run/$NM" || exit 9
  shasum -a 256 -c SHA256SUMS > "$D/sums-pre.txt"; r=$?; echo "SHA256SUMS before rc=$r"; [ "$r" = 0 ] || fails=$((fails + 1))
  T=$(mktemp -d "${BASE%/}/rc12v.XXXXXX") || exit 9
  t0=$(date +%s)
  env -i PATH="$D/venv/bin:/usr/bin:/bin" HOME="$D/home" TMPDIR="$T" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
      VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 "$D/venv/bin/python3" code/verify_rc.py > "$D/verify.out" 2> "$D/verify.err"
  rc=$?; t1=$(date +%s)
  rm -rf "${T:?}"
  echo "verify rc=$rc wall=$((t1 - t0))s"
  [ "$rc" = 0 ] || fails=$((fails + 1))
  shasum -a 256 -c SHA256SUMS > "$D/sums-post.txt"; r=$?; echo "SHA256SUMS after rc=$r"; [ "$r" = 0 ] || fails=$((fails + 1))
  echo "last line: $(tail -1 "$D/verify.out")"; echo "stderr lines: $(wc -l < "$D/verify.err")"
  cd "$S" || exit 9
done
[ "$fails" = 0 ]
