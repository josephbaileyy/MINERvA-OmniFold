#!/bin/bash
# Reproduces capgate.json from the bound code at ce85acbe and the fetched 62963719 log at 18a5fbd8, locally and
# read-only. Usage, from the repo root:  bash <this dir>/run.sh <python3> <scratch dir>
set -euo pipefail
PY="${1:?python3}"; T="${2:?scratch dir}"
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-capgate-inputs
BOUND=ce85acbeb54ba9b50c19e9befcc021a39101cbaf
FETCH=18a5fbd822106022e9154dbed7d022f87e2e96a7
LOGREL=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-run/receipts/fetch-62963719
ROOT=/pscratch/sd/j/josephrb/fs4-20261210  # fs4_t0_queue.ROOT, the root 62963719 ran at
[ ! -e "$T" ] || { echo "refusing: $T exists" >&2; exit 2; }
mkdir -p "$T"
# The bound files must be byte-identical to ce85acbe's in this checkout.
for f in nd-unfolding/estimator_stability_probe.py nd-unfolding/sbatch_fs4_t0.sh nd-unfolding/fs4_t0_queue.py \
         nd-unfolding/fs4_t0_queue.sha256 nd-unfolding/fs4_t0_entry.py; do
    git diff --quiet "$BOUND" -- "$f" || { echo "refusing: $f differs from $BOUND" >&2; exit 3; }
done
[ "$(shasum -a 256 nd-unfolding/sbatch_fs4_t0.sh | cut -d' ' -f1)" = \
  71be2c4f20608b89aebff80d81fb2e9d4a437cbfa98362020e2d500f35bc854e ] || { echo "refusing: sbatch sha" >&2; exit 3; }
# The shards: the bound generator at ROOT, checked against the committed sums (the files the job checked).
"$PY" -B nd-unfolding/fs4_t0_queue.py --root "$ROOT" --out "$T/q" --sums "$T/q.sha256" > "$T/gen.out"
cmp "$T/q.sha256" nd-unfolding/fs4_t0_queue.sha256
( cd "$T/q" && shasum -a 256 -c "$OLDPWD/nd-unfolding/fs4_t0_queue.sha256" ) > "$T/queue-check.txt"
# The fetched log, from the receipts commit.
git cat-file -e "$FETCH^{commit}"
git archive "$FETCH" "$LOGREL/root" | tar -x -C "$T"
"$PY" -B "$HERE/capgate_inputs.py" --nd nd-unfolding --queue-dir "$T/q" --log "$T/$LOGREL/root/log-full" \
    --out "$T/capgate.json"
echo "run.sh: OK $T/capgate.json"
