#!/bin/bash
# Verify the RC11 replay tarball in a fresh venv per interpreter: an empty directory, the tarball unpacked there,
# pip install -r requirements.txt, then code/verify_rc.py under env -i with an empty HOME and the README's thread caps.
# usage: verify_rc11_replay.sh TARBALL SCRATCH PYTHON...
set -u
TB=$1; S=$2; shift 2
NM=$(basename "$TB" .tar.gz)
echo "tarball: $NM.tar.gz sha256 $(shasum -a 256 "$TB" | cut -c1-64)"
for PY in "$@"; do
  V=$("$PY" -c 'import platform; print(platform.python_version())'); D="$S/py$V"
  rm -rf "$D"; mkdir -p "$D/run" "$D/home"
  echo "== $PY (Python $V)"
  tar -xzf "$TB" -C "$D/run"; echo "unpack rc=$?"
  "$PY" -m venv "$D/venv" > "$D/venv.log" 2>&1; echo "venv rc=$?"
  "$D/venv/bin/python3" -m pip install -q -r "$D/run/$NM/requirements.txt" > "$D/pip.log" 2>&1; echo "pip rc=$?"
  "$D/venv/bin/python3" -m pip freeze > "$D/freeze.txt"
  echo "resolved: $(grep -E '^(numpy|scipy|matplotlib)==' "$D/freeze.txt" | tr '\n' ' ')"
  cd "$D/run/$NM" || exit 9
  shasum -a 256 -c SHA256SUMS > "$D/sums-pre.txt"; echo "SHA256SUMS before rc=$?"
  t0=$(date +%s)
  env -i PATH="$D/venv/bin:/usr/bin:/bin" HOME="$D/home" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
      VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1 "$D/venv/bin/python3" code/verify_rc.py > "$D/verify.out" 2> "$D/verify.err"
  rc=$?; t1=$(date +%s)
  echo "verify rc=$rc wall=$((t1 - t0))s"
  shasum -a 256 -c SHA256SUMS > "$D/sums-post.txt"; echo "SHA256SUMS after rc=$?"
  echo "last line: $(tail -1 "$D/verify.out")"; echo "stderr lines: $(wc -l < "$D/verify.err")"
  cd "$S"
done
