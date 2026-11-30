#!/bin/bash
# FDBIAS step 0's one run (FDBIAS-DECLARATION.md rev 1 sec. 1; the director's GO). Usage: launch_step0.sh [--check-only]
# Refuses, running nothing, unless fdbias_step0.py is the bound sha256 and the interpreter, named by absolute path
# under env -i, is Python 3.12.2 with numpy 1.26.4. --check-only stops after those checks and writes nothing.
# Otherwise: run/ must not exist; it writes env.txt (launch line, code sha, python -V, numpy, platform), start/end UTC,
# stdout, stderr, rc and SHA256SUMS, and prints only the rc. The command array is never word-split by a shell.
set -u
cd "$(dirname "$0")" || exit 3
PY=/Users/josephbailey/miniconda3/bin/python3
CODE_SHA=39e0ea93edb3f84e10984be9767eeb4ae42a7ffce2ad749dca9f0f073ba3d341
RUN=(env -i "HOME=$HOME" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 "$PY")

have=$(shasum -a 256 fdbias_step0.py | cut -d' ' -f1)
[ "$have" = "$CODE_SHA" ] || { echo "REFUSED: fdbias_step0.py is $have, bound $CODE_SHA" >&2; exit 3; }
v=$("${RUN[@]}" -V 2>&1)
n=$("${RUN[@]}" -I -c 'import numpy; print(numpy.__version__)' 2>&1)
if [ "$v" != "Python 3.12.2" ] || [ "$n" != "1.26.4" ]; then
  echo "REFUSED: interpreter '$v', numpy '$n'" >&2; exit 3
fi
if [ "${1:-}" = "--check-only" ]; then echo "CHECK-OK $v numpy $n code $have"; exit 0; fi
[ $# -eq 0 ] || { echo "usage: $0 [--check-only]" >&2; exit 2; }
[ ! -e run ] || { echo "REFUSED: run/ exists" >&2; exit 3; }
mkdir run || exit 3

{
  echo "launch: ${RUN[*]} -I -B fdbias_step0.py --out run/fdbias_step0.json"
  echo "code sha256 $have"
  echo "$v"
  echo "numpy $n"
  "${RUN[@]}" -I -c 'import platform; print(platform.platform())' 2>&1
} > run/env.txt
date -u +%FT%TZ > run/start_utc.txt
"${RUN[@]}" -I -B fdbias_step0.py --out run/fdbias_step0.json > run/stdout.txt 2> run/stderr.txt
rc=$?
echo "$rc" > run/rc.txt
date -u +%FT%TZ > run/end_utc.txt
files="env.txt start_utc.txt stdout.txt stderr.txt rc.txt end_utc.txt"
[ -e run/fdbias_step0.json ] && files="fdbias_step0.json $files"
(cd run && shasum -a 256 $files > SHA256SUMS)
echo "STEP0-LAUNCH rc=$rc"
exit "$rc"
