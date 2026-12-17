#!/bin/bash
# order3 cleanup 2 (DIR-RULING-ORDER3-R11-20261217 item 3): remove what the r7 JOB submit and job 63352965 left at the
# job root, so the rev-11 submit can pass the job connect's job-root check. ONE ssh. Literal paths only:
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/deploy                 the submit's clone (HEAD = M 57fc46c0c5b530572b453ddfb9e14fd30b67b788)
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/eav139_order3.sbatch   the submit's put (sha256 e031b0123663b3299ddbed1689eec7efae420b10aa995df71e8be9d4b1346d89)
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/inputs.json            the submit's put (sha256 da9485ec66c01dce6dea4a28f9692174f9bb568761de445a0f6b63629370fc00)
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/binding-files.sha256   the submit's put (sha256 c7bed781e6509fdd7d3f86bd814fc2401e90db26335373a990c57b68eee96f20)
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/verify-before.json     the job's record (sha256 0ecb609d515da5329d0d87b358e3953a3b5b6842deb2f1764b43e940bcdc6422; fetched)
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/code, env, tmp, cnull, gen5d, gen5d_fluxfix   the job's own dirs
#     (cnull/cnull_p1.root is the STOP line's file, sha256 8d1c9f78d2f3d49f455d0c47cf9a58fc18b8a3d0828a0c9fa1fbceb377a56454)
# The receipts: receipts/job-r7-20261217T092440Z/ (the puts) and receipts/fetch-r7-20261217T093524Z/ (the job's files).
# It never touches staged/, STAGE-PASS.txt, stage/ or any job-<id>.out/.err; it proves staged/ and the marker unchanged
# (the stage-time fingerprint: type, size, mtime, path; stat only, so no atime moves; STAGE-PASS.txt byte-compared).
#   plan       print the ssh argv and the remote script; no gates, no connect
#   dry OUT    the local gates, then the one ssh: every check, the listing and the bytes each target holds; removes nothing
#   run OUT    the same, then the removals and the after-checks
# Local gates (dry and run): CLEANUP_GO=DIR-GO-ORDER3CLEAN-2-YYYYMMDD; EAV139_COV2D_ACK OPEN in cov2d's ledger with
# lane=limitation-resolver and no OTHER OPEN window for ens-build or naming ensll5d* (no RS5 window); a Linux fleet host
# (uname Linux and /etc/machine-id listed once in the committed fleet-hosts.txt at this checkout's HEAD).
# Remote, before anything else: squeue shows no eav139_ job and no ensll5d* job (ensll5d_ and ensll5ddbg_ alike; a live
# order3 job writes into this root). The RS5 match is the prefix ensll5d: the r7 cleanup's ensll5d_ missed ensll5ddbg_.
# Exit: 0 DRY OK / RUN OK; 2 usage; 3 a local gate; 6 the ssh failed before the remote script ran; 9 a remote check refused.
umask 077
set -u
refuse() { echo "REFUSED: $2"; exit "$1"; }
MODE=${1-}
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB='/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -s --'
PY=/Users/josephbailey/miniconda3/bin/python3
LEDGER=/Users/josephbailey/.cov2d/window-ledger.tsv

remote_script() { cat <<'REMOTE'
set -u -o pipefail
MODE=$1
R=/pscratch/sd/j/josephrb/eav139-order3-20261215
die() { echo "REMOTE-REFUSED: $1"; exit 9; }
fp() { find "$R/staged" -printf '%y %s %T@ %p\n' | LC_ALL=C sort | sha256sum | cut -c1-64; }
case "$MODE" in dry|run) ;; *) die "mode $MODE" ;; esac
q=$(squeue -h -u josephrb -o '%j|%T') || die "squeue failed"
printf '%s\n' "$q" | awk -F'|' '$1 ~ /^(eav139_|ensll5d)/ { f = 1 } END { exit f }' || die "an order3 or RS5 job is in squeue"
test -d "$R" && test ! -L "$R" || die "job root missing or a symlink"
test -d "$R/staged" && test ! -L "$R/staged" || die "staged/ missing or a symlink"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt is not the stage's marker"
B=$(fp) || die "staged/ fingerprint (before)"
echo "staged-fingerprint-before $B"
for d in deploy code env tmp cnull gen5d gen5d_fluxfix; do
  test -d "$R/$d" && test ! -L "$R/$d" || die "$d missing, not a directory, or a symlink"
done
h=$(git -C "$R/deploy" rev-parse HEAD) || die "deploy is not a git clone"
test "$h" = 57fc46c0c5b530572b453ddfb9e14fd30b67b788 || die "deploy HEAD is $h, not M"
chk() { test -f "$R/$1" && test ! -L "$R/$1" || die "$1 missing, not a regular file, or a symlink"
        s=$(sha256sum "$R/$1" | cut -c1-64) || die "sha256sum $1"; test "$s" = "$2" || die "$1 sha256 is $s, not $2"; }
chk eav139_order3.sbatch e031b0123663b3299ddbed1689eec7efae420b10aa995df71e8be9d4b1346d89
chk inputs.json da9485ec66c01dce6dea4a28f9692174f9bb568761de445a0f6b63629370fc00
chk binding-files.sha256 c7bed781e6509fdd7d3f86bd814fc2401e90db26335373a990c57b68eee96f20
chk verify-before.json 0ecb609d515da5329d0d87b358e3953a3b5b6842deb2f1764b43e940bcdc6422
chk cnull/cnull_p1.root 8d1c9f78d2f3d49f455d0c47cf9a58fc18b8a3d0828a0c9fa1fbceb377a56454
echo "listing-before:"; ls -la "$R"
echo "deploy: $(find "$R/deploy" | wc -l) entries"
echo "targets except deploy (type size path):"
find "$R/code" "$R/env" "$R/tmp" "$R/cnull" "$R/gen5d" "$R/gen5d_fluxfix" "$R/eav139_order3.sbatch" \
    "$R/inputs.json" "$R/binding-files.sha256" "$R/verify-before.json" -printf '%y %s %p\n' | LC_ALL=C sort -k3 \
    || die "the target listing"
n=$(du -sb --apparent-size "$R/deploy" "$R/code" "$R/env" "$R/tmp" "$R/cnull" "$R/gen5d" "$R/gen5d_fluxfix" \
    "$R/eav139_order3.sbatch" "$R/inputs.json" "$R/binding-files.sha256" "$R/verify-before.json" | awk '{ s += $1 } END { print s }') \
    || die "du"
echo "target-bytes $n"
if [ "$MODE" = dry ]; then
  for x in deploy code env tmp cnull gen5d gen5d_fluxfix eav139_order3.sbatch inputs.json binding-files.sha256 verify-before.json; do
    echo "WOULD REMOVE $R/$x"; done
  echo "DRY OK"; exit 0
fi
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/deploy || die "rm deploy"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/code || die "rm code"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/env || die "rm env"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/tmp || die "rm tmp"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/cnull || die "rm cnull"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/gen5d || die "rm gen5d"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/gen5d_fluxfix || die "rm gen5d_fluxfix"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/eav139_order3.sbatch || die "rm the sbatch"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/inputs.json || die "rm inputs.json"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/binding-files.sha256 || die "rm binding-files.sha256"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/verify-before.json || die "rm verify-before.json"
for x in deploy code env tmp cnull gen5d gen5d_fluxfix eav139_order3.sbatch inputs.json binding-files.sha256 verify-before.json; do
  test ! -e "$R/$x" && test ! -L "$R/$x" || die "$x still exists"
done
A=$(fp) || die "staged/ fingerprint (after)"
echo "staged-fingerprint-after $A"
test "$A" = "$B" || die "staged/ changed: $B -> $A"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt changed"
echo "freed-bytes $n"
echo "listing-after:"; ls -la "$R"
echo "RUN OK"
REMOTE
}

case "$MODE" in
  plan) echo "ssh argv: ${SSH[*]} $HOST $RB <dry|run>"; echo "remote script:"; remote_script; exit 0 ;;
  dry|run) ;;
  *) refuse 2 "usage: $0 plan | dry OUT | run OUT" ;;
esac
OUT=${2-}; [ -n "$OUT" ] && [[ "$OUT" == /* ]] || refuse 2 "usage: $0 $MODE OUT (absolute)"

# --- local gates
[[ "${CLEANUP_GO-}" =~ ^DIR-GO-ORDER3CLEAN-2-[0-9]{8}$ ]] || refuse 3 "CLEANUP_GO is not DIR-GO-ORDER3CLEAN-2-YYYYMMDD"
[[ "${EAV139_COV2D_ACK-}" =~ ^ACK-COV2D-[A-Z0-9-]+T[0-9]{6}Z$ ]] || refuse 3 "EAV139_COV2D_ACK is not an ACK-COV2D token"
[ -x "$PY" ] || refuse 3 "no $PY"
"$PY" -I -B -c '
import re, sys
ack, rows = sys.argv[1], [l.split("\t") for l in open(sys.argv[2]).read().splitlines()]
opened, closed = {}, set()
for f in rows:
    if len(f) < 3: continue
    if f[1] == "OPEN": opened[f[2]] = f[3] if len(f) > 3 else ""
    elif f[1] in ("RELEASE", "DROPPED"): closed.add(f[2])
live = {t: v for t, v in opened.items() if t not in closed}
if ack not in live: sys.exit("the ack %s is not OPEN in the ledger" % ack)
if not re.search(r"\blane=limitation-resolver\b", live[ack]): sys.exit("the ack is not the limitation-resolver lane")
rs5 = [t for t, v in live.items() if t != ack and (re.search(r"\blane=ens-build\b", v) or "ensll5d" in v)]
if rs5: sys.exit("an RS5 window is OPEN: %s" % rs5)
print("ledger: ack OPEN, lane=limitation-resolver; no RS5 window open")' "$EAV139_COV2D_ACK" "$LEDGER" \
    || refuse 3 "the cov2d ledger gate"
[ "$(/usr/bin/uname -s)" = Linux ] || refuse 3 "not a Linux fleet host"
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || refuse 3 "the script directory"
MID=$(cat /etc/machine-id 2>/dev/null) && [[ "$MID" =~ ^[0-9a-f]{32}$ ]] || refuse 3 "no machine-id"
HOSTS=$(/usr/bin/env -i PATH=/usr/bin:/bin git --no-replace-objects -C "$HERE" show HEAD:docs/orchestration/fleet-hosts.txt 2>/dev/null) \
    || refuse 3 "no committed fleet-hosts.txt at HEAD"
[ "$(printf '%s\n' "$HOSTS" | grep -c "^$MID"$'\t')" = 1 ] || refuse 3 "this machine-id is not listed once in fleet-hosts.txt"
mkdir "$OUT" || refuse 3 "OUT $OUT exists or cannot be created"
remote_script > "$OUT/remote.sh" || refuse 3 "remote.sh"
{ date -u +%FT%TZ; echo "mode $MODE"; echo "go $CLEANUP_GO"; echo "ack $EAV139_COV2D_ACK"; shasum -a 256 "$0"
  echo "ssh argv: ${SSH[*]} $HOST $RB $MODE < remote.sh"; } > "$OUT/start.txt" 2>&1 || refuse 3 "start.txt"

# --- the one ssh
"${SSH[@]}" "$HOST" "$RB $MODE" < "$OUT/remote.sh" > "$OUT/remote.txt" 2> "$OUT/remote.err"
rc=$?
cat "$OUT/remote.txt"
echo "remote rc=$rc end=$(date -u +%FT%TZ)" | tee "$OUT/rc.txt"
want=$([ "$MODE" = dry ] && echo 'DRY OK' || echo 'RUN OK')
[ "$rc" -eq 0 ] && grep -qx "$want" "$OUT/remote.txt" || { [ "$rc" -eq 9 ] && exit 9; refuse 6 "the ssh returned $rc; see remote.txt and remote.err"; }
exit 0
