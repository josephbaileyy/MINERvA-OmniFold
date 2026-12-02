#!/bin/bash
# B3 run 10: the pre-run checks, then the one launch. It runs only on the director's GO naming the deploy sha.
# Every check fails closed (exit 9) before anything connects.
set -u
DEPLOY=9e5268ad1e57716458f16eebdb58f3e0fd5cda05
LAUNCHER_SHA=645c7e6605c55ef48e83bd76798d0ad779eacd670e9cfe9e210cfca439413d77
RUNNER_SHA=71c9134ac10563eb58c73885a8b3206b0d27be17efebdf929aca2d721906658a
EMBED=7fd355f4affc0638449a3bf2dfd312a65817eb88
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

# The local runner and launcher are the deploy commit's bytes, and the runner embeds X9.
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
