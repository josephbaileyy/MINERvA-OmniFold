#!/bin/bash
# The muon-bins plan: ONE run of the approved program. Usage: run_once.sh COMMIT check | COMMIT run
# `check` starts nothing. `run` repeats the checks, then runs once: a second `run` is refused. Neither prints a value.
set -uo pipefail
R=/tmp/claude-1000/s/213295055587/scratchpad/sjrun; B=/home/agent/ibu-chi-data; W=/home/agent/ibu-chi-data/muonbins-closed/single-20261228
PY=/Users/josephbailey/miniconda3/bin/python3
D=docs/orchestration/state/v2-20261130/muon-joint-20261226
A=$B/copyhome/run5a-20261222T095516Z/unpacked/s1-20261024/s1_assembly.npz
I=/home/agent/lr-data/newcov-work/trial2/inputs.json.txt
C=$B/copyhome/central-20261222T053427Z/unpacked/ensemble-refree-leg-20261211/main/r1/product/ensemble-union/data_b-_j-.union.npz
no() { echo "NOT RUN: $*"; exit 2; }
[ "$#" -eq 2 ] && [[ $1 =~ ^[0-9a-f]{40}$ ]] && [[ $2 == check || $2 == run ]] || no "usage: COMMIT check | COMMIT run"
[ "$(git -C $R rev-parse HEAD)" = "$1" ] || no "the clone is at another commit"
[ -z "$(git -C $R status --porcelain)" ] || no "the clone is not clean"
echo "c584a263db4d4664f4e173241c25755fd48777f67c078b89f39325589ba0eb8a  $R/nd-unfolding/v2_muon_single.py" | sha256sum -c --quiet || no "the program differs"
echo "e76a753ac3f39d89ff619693858e35f3410fdb86346f9dd8c6540eb578e55894  $R/nd-unfolding/v2_muon_joint.py" | sha256sum -c --quiet || no "the arithmetic differs"
[ -d $B/covcmp-closed/covcmp ] || no "the reruns are not unpacked"
[ -f $A ] && [ -f $I ] && [ -f $C ] || no "an input is missing"                                      # by name; their sums come next
[ -d $W ] && [ "$(stat -c %a $W)" = 700 ] || no "the closed folder for the output is not there"
[ ! -e $W/out ] && [ ! -e $W/started.txt ] || no "it has run before"
unset OPENBLAS_CORETYPE                                                                              # as V2-COVCMP's run, whose numbers must come back
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 PYTHONDONTWRITEBYTECODE=1 PATH=/Users/josephbailey/miniconda3/bin:/usr/bin:/bin
echo "a729fcaf4249907417b53df862d003bf8308099e32ad30746f6e696ab7cad62e  $R/$D/preflight.py" | sha256sum -c --quiet || no "the preflight differs"
(cd $R && $PY -B $D/preflight.py nd-unfolding $A $I $C) || no "a file that the run needs is missing or has another sum"
echo "97d79f8aaf91f1f80906d2915834d6f773f0aaf3f90d8bd85273367ddadc9a64  $R/$D/try_terms.py" | sha256sum -c --quiet || no "the trial of the terms differs"
(cd $R && $PY -B $D/try_terms.py nd-unfolding $I $C) || no "the 139.57 MeV part does not pass"
echo "checks passed; numpy $($PY -c 'import numpy; print(numpy.__version__)'); $(df -B1 --output=avail $B | tail -1) bytes free"
[ "$2" = run ] || exit 0
date -u +"start %FT%TZ" > $W/started.txt
cd $R && nice -n 10 $PY -B nd-unfolding/v2_muon_single.py --reruns $B/covcmp-closed/covcmp --s1-assembly $A --inputs139 $I --central139 $C --out $W/out --jobs 4 > $W/stdout.txt 2> $W/stderr.txt
rc=$?
echo $rc > $W/rc.txt; date -u +"end %FT%TZ rc=$rc" >> $W/started.txt
exit $rc
