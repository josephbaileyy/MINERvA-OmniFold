#!/bin/bash
# geanttw P2–P3: before the P2–P3 deploy, move P0 CHECK2's deploy aside, inside B. geanttw_remote.sh's deploy step
# clones into B/deploy and refuses if it exists (geanttw_remote.sh:38, :249).
#   bash aside_p0_deploy.sh M COV2D_ACK
# It runs from the Mac. M is the binding's commit, and only cov2d's fence is read from it (`git show M:`). The fence
# runs on a login node first, and any nonzero rc STOPs. Then, in one fresh ssh, it renames one thing inside B:
#   B/deploy -> B/deploy-4e9708a8
# Before the rename, it refuses and moves nothing unless all of these hold:
#   - B/deploy is a git checkout whose HEAD is P0 CHECK2's M, 4e9708a820acfc151cbc4695244d9aa1de6fa8ad;
#   - B/deploy-4e9708a8 does not exist;
#   - none of the P2–P3 steps' outputs exist yet: B/run/p2p3, B/run/p2, B/run/p3 and B/p3.
# The rename runs as `mv -n` and is then checked (source gone, target there). Nothing is deleted, and nothing else is
# written. P0's state stays where the P2–P3 steps read it: B/run/p0, B/run/gates, B/src, B/build-* and B/prefix-*.
set -o pipefail
M="${1:-}"; ACK="${2:-}"
SSH="ssh -o ControlMaster=no -o ControlPath=none -o BatchMode=yes -o ProxyJump=none -o ProxyCommand=none perlmutter.nersc.gov"
B=/pscratch/sd/j/josephrb/geanttw-20261124
P0M=4e9708a820acfc151cbc4695244d9aa1de6fa8ad
HERE="$(cd "$(dirname "$0")" && pwd)"
LOCAL="$(git -C "${HERE}" rev-parse --show-toplevel)"
if [[ -n "${GEANTTW_TEST_B:-}" ]]; then   # the tests' only door
  B="${GEANTTW_TEST_B}"; SSH="${GEANTTW_SSH:-${SSH}}"; LOCAL="${GEANTTW_LOCAL_REPO:-${LOCAL}}"
  P0M="${GEANTTW_TEST_P0M:-${P0M}}"
fi
FENCE_REL=docs/orchestration/state/2d-closeout/cov2d-fence-20261122/cov2d_fence.sh

bail() { echo "REFUSED: $*"; exit 9; }
stop() { echo "STOP: $*"; echo "== geanttw aside-p0-deploy rc=8 $(date -u +%FT%TZ)"; exit 8; }

[[ -z "${GEANTTW_SSH:-}" || -n "${GEANTTW_TEST_B:-}" ]] || bail "GEANTTW_SSH is honoured only by the tests"
[[ "${M}" =~ ^[0-9a-f]{40}$ ]] || bail "M '${M}' is not a 40-hex commit"
[[ "${ACK}" =~ ^[A-Za-z0-9._:@/+=-]{8,200}$ ]] || bail "a fresh cov2d ack (a token) is required"
echo "ack: cov2d=${ACK} utc=$(date -u +%FT%TZ)"
git -C "${LOCAL}" cat-file -e "${M}^{commit}" 2>/dev/null || bail "${M} is not a commit of ${LOCAL}"
WORK=$(mktemp -d) || stop "mktemp"
trap 'rm -rf "${WORK}"' EXIT
git -C "${LOCAL}" show "${M}:${FENCE_REL}" > "${WORK}/fence.sh" || stop "no ${FENCE_REL} at ${M}"
echo "script: $(shasum -a 256 "${WORK}/fence.sh" | cut -d' ' -f1) ${M}:${FENCE_REL}"

${SSH} bash -s < "${WORK}/fence.sh"; frc=$?
[[ ${frc} -eq 0 ]] || stop "cov2d_fence.sh exited ${frc}"
echo "fence: clear"

${SSH} bash -s -- "${B}" "${P0M}" <<'EOF'; rc=$?
B="$1"; P0M="$2"
src="${B}/deploy"; dst="${B}/deploy-${P0M:0:8}"
echo "host=$(hostname -s) utc=$(date -u +%FT%TZ)"
[[ -d "${src}/.git" ]] || { echo "REFUSED: ${src} is not a git checkout"; exit 9; }
head=$(git -C "${src}" rev-parse HEAD)
[[ "${head}" == "${P0M}" ]] || { echo "REFUSED: ${src} is at '${head}', not P0 CHECK2's ${P0M}"; exit 9; }
[[ ! -e "${dst}" ]] || { echo "REFUSED: ${dst} exists"; exit 9; }
for p in run/p2p3 run/p2 run/p3 p3; do
  [[ ! -e "${B}/${p}" ]] || { echo "REFUSED: ${B}/${p} exists, before any P2–P3 step has run"; exit 9; }
done
mv -n "${src}" "${dst}" || { echo "STOP: mv ${src} failed"; exit 8; }
[[ ! -e "${src}" && -d "${dst}/.git" ]] || { echo "STOP: ${src} -> ${dst} did not take"; exit 8; }
echo "moved ${src} -> ${dst} (HEAD ${P0M})"
EOF
[[ ${rc} -eq 0 ]] || stop "the remote rename exited ${rc}"
echo "== geanttw aside-p0-deploy rc=0 $(date -u +%FT%TZ)"
