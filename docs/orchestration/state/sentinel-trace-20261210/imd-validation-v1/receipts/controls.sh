#!/bin/bash
# Each control of imd_validation_v1.py must refuse (rc 3) when its condition is broken. Copies only; baseline first.
set -u
W=$(cd "$(dirname "$0")/../../.." && pwd) || exit 9
I=/Users/josephbailey/ibu-chi-ops/proj5d-r2-20261210/inputs
PY=${PY:-/Users/josephbailey/miniconda3/bin/python3}
CS=d2aac0664f8677b29414a0be9cfdf570af54f3df80a851297ccef21ebdf98e01
WS=0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6
fail=0
mk() {  # a fresh copy of the five files the script reads, in the same layout
  T=$(mktemp -d "${TMPDIR:-/tmp}/ivc.XXXXXX") || exit 9
  mkdir -p "$T/st/sentinel-trace-20261210/imd-readout/run-evw5d-central" "$T/st/sentinel-trace-20261210/imd-validation-v1" "$T/st/proj5d-published-r2-20261210"
  cp "$W/sentinel-trace-20261210/imd-readout/imd_readout.py" "$W/sentinel-trace-20261210/imd-readout/imd-rows.txt" "$T/st/sentinel-trace-20261210/imd-readout/"
  cp "$W/sentinel-trace-20261210/imd-readout/run-evw5d-central/imd-term.json" "$T/st/sentinel-trace-20261210/imd-readout/run-evw5d-central/"
  cp "$W/sentinel-trace-20261210/imd-validation-v1/imd_validation_v1.py" "$T/st/sentinel-trace-20261210/imd-validation-v1/"
  cp "$W/proj5d-published-r2-20261210/proj5d-out.json" "$T/st/proj5d-published-r2-20261210/"
}
case_() {  # name expected_rc python-edit-or-empty [ws]
  mk; local ws=${4:-$WS}
  if [ -n "$3" ]; then (cd "$T/st" && $PY -I -c "$3") || { echo "EDIT-FAILED $1"; fail=1; }; fi
  (cd "$T/st/sentinel-trace-20261210/imd-validation-v1" && OPENBLAS_NUM_THREADS=1 $PY -I -B imd_validation_v1.py --constants $I/constants.npz --constants-sha $CS --evw5d $I/weights.npz --weights-sha "$ws" --out "$T/out" >/dev/null 2>"$T/err")
  rc=$?; msg=$(tail -1 "$T/err")
  if [ "$rc" = "$2" ]; then echo "OK   $1 rc=$rc ${msg}"; else echo "FAIL $1 rc=$rc want $2 ${msg}"; fail=1; fi
  rm -rf "${T:?}"
}
J='import json;p="sentinel-trace-20261210/imd-readout/run-evw5d-central/imd-term.json";d=json.load(open(p))'
P='import json;p="proj5d-published-r2-20261210/proj5d-out.json";d=json.load(open(p))'
case_ baseline 0 ""
case_ wrong-weights-sha 3 "" 0000000000000000000000000000000000000000000000000000000000000000
case_ committed-density-differs 3 "$J;d['terms'][0]['density_cm2_per_GeV2_per_nucleon'][0][13]*=1.0000001;json.dump(d,open(p,'w'))"
case_ committed-term-other-weights 3 "$J;d['source']['weights_sha256']='f'*64;json.dump(d,open(p,'w'))"
case_ proj-other-weights 3 "$P;d['pins']['weights.npz']='f'*64;json.dump(d,open(p,'w'))"
case_ pull-pub-differs 3 "$P;[b.__setitem__('pull_pub',b['pull_pub']+1e-6) for b in d['bins'] if b['bin']=='pT [0,0.075) x p|| [20,40)'];json.dump(d,open(p,'w'))"
case_ bin-missing 3 "$P;d['bins']=[b for b in d['bins'] if b['bin']!='pT [0.075,0.15) x p|| [20,40)'];json.dump(d,open(p,'w'))"
case_ bin-duplicated 3 "$P;d['bins']+= [b for b in d['bins'] if b['bin']=='pT [0,0.075) x p|| [10,15)'];json.dump(d,open(p,'w'))"
mk; mkdir "$T/out"; (cd "$T/st/sentinel-trace-20261210/imd-validation-v1" && $PY -I -B imd_validation_v1.py --constants $I/constants.npz --constants-sha $CS --evw5d $I/weights.npz --weights-sha $WS --out "$T/out" >/dev/null 2>&1); rc=$?
[ "$rc" = 3 ] && echo "OK   out-exists rc=3" || { echo "FAIL out-exists rc=$rc"; fail=1; }; rm -rf "${T:?}"
echo "CONTROLS :: $([ $fail = 0 ] && echo PASS || echo FAIL)"
exit $fail
