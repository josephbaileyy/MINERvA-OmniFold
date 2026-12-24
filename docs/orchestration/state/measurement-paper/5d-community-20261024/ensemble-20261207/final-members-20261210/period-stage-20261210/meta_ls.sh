# cov2d period stage, step 2 (only after STAGE PASS): the spec's ls and META lines, read-only, on a saul login node.
# Sent on stdin to: exec timeout -k 10 180 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /bin/bash -s
set -u
D=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-periods
PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python
echo "== ls"
ls -la --time-style=full-iso "$D"; echo "== ls rc $?"
echo "== meta"
"$PY" -I -c 'import json, numpy, sys; print(json.dumps(json.loads(str(numpy.load(sys.argv[1], allow_pickle=False)["meta"])), sort_keys=True))' "$D/5b_ALL_b-_j-.npz"; echo "== meta rc $?"
echo "== end"
