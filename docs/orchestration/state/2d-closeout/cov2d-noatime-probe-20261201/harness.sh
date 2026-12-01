#!/bin/bash
# Local harness for the O_NOATIME probe. It needs docker (colima) and the repo's git objects. It installs the six
# files at their pins in a fixed stand-in directory under $HOME (colima shares only $HOME), then runs harness-inner.sh
# in two throwaway containers with tmpfs at /pscratch and /global:
#   python:3.11-slim (+ numpy): the probe, remote.py and read_noatime; mutants; an EPERM reader; cleanup cases
#   python:3.6-slim: the probe and remote.py under 3.6 (the login/DTN /usr/bin/python3), read_noatime NOT-RUN
# big.bin is 8 MiB here (COV2D_PROBE_BIG_MIB=8); on NERSC ssh passes no environment, so it is 2 GiB.
# No NERSC contact. Exit 0 only if both runs pass every check.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
T=/Users/josephbailey/cov2d-probe-harness-tmp
[ ! -e "$T" ] || { echo "REFUSED: $T exists"; exit 3; }
mkdir -p "$T/code/ibuchi/nd-unfolding" "$T/out"
cp "$HERE/noatime_probe.py" "$HERE/probe-node.sh" "$HERE/cov2dprobe.sbatch" "$T/code/"
git -C "${COV2D_REPO:-$HERE}" show ac6d62579211e6ca5141c52ff281b1f13d1e8650:docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_remote.py > "$T/code/ibucov_f_remote.py"
for f in eavail139_patch.py eavail_pion_mass.py; do
  git -C "${COV2D_REPO:-$HERE}" show eadd05eb7d3cc08714ca1bb8cd63d1fdbbb0ccc8:nd-unfolding/$f > "$T/code/ibuchi/nd-unfolding/$f"
done
(cd "$T/code" && shasum -a 256 noatime_probe.py probe-node.sh cov2dprobe.sbatch ibucov_f_remote.py ibuchi/nd-unfolding/*.py)
cp "$HERE/harness-inner.sh" "$T/harness-inner.sh"
echo "== full (python:3.11-slim + numpy)"
docker run --rm -e COV2D_PROBE_BIG_MIB=8 --tmpfs /pscratch:rw,relatime --tmpfs /global:rw,relatime -v "$T/code:/code:ro" -v "$T/harness-inner.sh:/h.sh:ro" \
  python:3.11-slim bash -c 'pip install -q --disable-pip-version-check --root-user-action=ignore numpy >/dev/null 2>&1 || { echo "numpy install failed"; exit 7; }; python3 -c "import numpy; print(\"numpy\", numpy.__version__)"; bash /h.sh full'
r1=$?
echo "== py36 (python:3.6-slim)"
docker run --rm -e COV2D_PROBE_BIG_MIB=8 --tmpfs /pscratch:rw,relatime --tmpfs /global:rw,relatime -v "$T/code:/code:ro" -v "$T/harness-inner.sh:/h.sh:ro" \
  python:3.6-slim bash -c 'python3 -V; bash /h.sh py36'
r2=$?
rm -rf /Users/josephbailey/cov2d-probe-harness-tmp
echo "harness: full rc $r1, py36 rc $r2"
[ $r1 = 0 ] && [ $r2 = 0 ]
