#!/bin/bash
# B3 run 11: the pre-run checks, then the one launch. It runs only on the director's GO naming the deploy sha.
# Every check fails closed (exit 9) before anything connects.
set -u
DEPLOY=85e5eb9ac5f5223c9c7ede6f6622bb853484a808
LAUNCHER_SHA=1f216aaea763ea27c3f6a45781232236e976894a99c96e9b215ee63b3dbd3faf
RUNNER_SHA=4adc00d1d9f5fd721cba08b689c9414ff72010411659bc128fce904953770d45
EMBED=785f52b4aa9c53e3f50a836e2dc346e258d06b26
WT=/Users/josephbailey/tunegen-wt
I=docs/orchestration/state/2d-closeout/covfix-20261122/pg/install
# The session's worst case: WALL_CAP_S 7200 (pg-replay-g2111a.py:39), plus 600 s for staging, the receipt and the
# quiesce, plus the 20-minute margin before the cert's end.
NEED_S=$((7200 + 600 + 1200))
die() { echo "NOT LAUNCHING: $*"; exit 9; }

cd "$WT/$I" || die "no $WT/$I"
date -u '+now %FT%TZ'
valid=$(TZ=UTC /usr/bin/ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | grep 'Valid:') || die "cannot read the cert"
echo "cert $valid"
end=$(echo "$valid" | sed -nE 's/^ *Valid: from [0-9T:-]+ to ([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})$/\1/p')
[ -n "$end" ] || die "cannot parse the cert's end"
end_s=$(TZ=UTC date -j -f "%Y-%m-%dT%H:%M:%S" "$end" +%s) || die "cannot convert the cert's end"
now_s=$(date -u +%s)
left=$((end_s - now_s))
echo "cert ends ${end}Z; ${left} s left; need ${NEED_S} s"
[ "$left" -ge "$NEED_S" ] || die "only ${left} s left on the cert"

# The local runner and launcher are the deploy commit's bytes, and the runner embeds round 16's 785f52b4.
[ "$(shasum -a 256 pg-node-launch.py | cut -c1-64)" = "$LAUNCHER_SHA" ] || die "launcher sha differs"
[ "$(shasum -a 256 pg-replay-g2111a.py | cut -c1-64)" = "$RUNNER_SHA" ] || die "runner sha differs"
git -C "$WT" cat-file -e "$DEPLOY^{commit}" || die "no deploy commit"
for f in pg-node-launch.py pg-replay-g2111a.py; do
  cmp -s "$f" <(git -C "$WT" show "$DEPLOY:$I/$f") || die "$f differs from $DEPLOY"
done
grep -qx "COMMIT = '$EMBED'" pg-replay-g2111a.py || die "the runner does not embed $EMBED"
[ ! -e pg-replay-g2111a.py.out ] || die "receipt pg-replay-g2111a.py.out exists"
pgrep -fl 'pg-node-launch\.py pg-replay-g2111a\.py' && die "a PG launch is already running"
shasum -a 256 pg-node-launch.py pg-replay-g2111a.py

date -u '+launch %FT%TZ'
python3 -I -S -B pg-node-launch.py pg-replay-g2111a.py "$RUNNER_SHA"
rc=$?
echo "launcher rc=$rc"
[ -e pg-replay-g2111a.py.out ] && shasum -a 256 pg-replay-g2111a.py.out
date -u '+end %FT%TZ'
exit $rc
