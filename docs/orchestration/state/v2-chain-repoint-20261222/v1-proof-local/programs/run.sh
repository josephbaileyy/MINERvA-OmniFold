#!/bin/bash
# The local version 1 proof, once (RULE.md). Reads the 17 inputs of inputs.py, writes only under $W and $H/result.
# Exit: 0 all equal; 6 only numbers differ; 1 something else differs; 9 a gate or the chain stopped.
W=/home/agent/v1proof-local-20261222; H=/home/agent/director-tools/hub/infra247-v1proof-local-20261222
stop() { echo "STOP: $*"; exit 9; }
cd "$H" && sha256sum --quiet -c SHA256SUMS || stop "a script isn't the approved one"
for d in "$W/run" "$W/scratch" "$W/compare" "$H/result"; do [ ! -e "$d" ] || stop "$d exists: this runs once"; done
[ "$(git -C "$W/layout" rev-parse HEAD)" = c0fa0d01aa05d5b6bb9793919768491d8d8a0c23 ] || stop "the layout's commit"
[ "$(git -C "$W/layout" status --porcelain --untracked-files=all)" = "?? nd-unfolding/fd_chain_omit.py
?? nd-unfolding/fd_chain_profile.py
?? nd-unfolding/profiles/v1.json" ] || stop "the layout holds something else than the driver's three files"
( cd "$W/layout/nd-unfolding" && sha256sum --quiet -c - <<'S'
8a79d6fbd774d8b74e1ee41dfe311dc4e602cbc1191739cb93e6c2bffaff2bf1  fd_chain_profile.py
e3a2eeaeb4dd9c6aa7e25d668402bb58d324f459e5a1d8457bcdc6214fd3f825  fd_chain_omit.py
72c31f8cc223fe958994eb9d4ab2b0dfb47f18a56f9689e15c5a3e2c1be15595  profiles/v1.json
S
) || stop "the driver's files"
[ "$(df -B1 --output=avail "$W" | tail -1)" -ge 30000000000 ] || stop "less than 30e9 bytes free"
export OPENBLAS_CORETYPE=Zen OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TMPDIR="$W/tmp" PYTHONDONTWRITEBYTECODE=1
unset PYTHONPATH NPY_DISABLE_CPU_FEATURES
PY="nice -n 19 $W/py/bin/python3 -I -B"; mkdir -p "$W/tmp" || stop mkdir
$PY inputs.py copy "$W/layout" "$W/tmp/inputs.tsv" "$W/scratch" || stop "the inputs"
mkdir "$H/result" && cp "$W/tmp/inputs.tsv" "$H/result/" || stop "result"
cp profile.json "$W/profile-run.json" || stop "profile"
P=$(sha256sum < profile.json); mkdir "$W/run" || stop "run"
date -u +"start %FT%TZ" > "$H/result/times.txt"
timeout 1800 $PY run_local.py "$W/layout" "$W/profile-run.json" "${P%% *}" "$W/scratch" "$W/run" > "$H/result/chain.out" 2> "$H/result/chain.err"
rc=$?; date -u +"end %FT%TZ rc=$rc" >> "$H/result/times.txt"; echo "chain rc=$rc"; tail -n 3 "$H/result/chain.out"; tail -n 5 "$H/result/chain.err"
$PY compare_local.py "$W/layout" "$W/v1/p1run/run" "$W/v1/p1run/receipts/run.sha256" "$W/run" "$W/scratch" "$W/compare"
crc=$?; cp "$W/compare/compare.json" "$W/compare/numbers.tsv" "$W/run/chain.json" "$H/result/" || crc=9
[ "$rc" = 0 ] || exit 9
exit "$crc"
