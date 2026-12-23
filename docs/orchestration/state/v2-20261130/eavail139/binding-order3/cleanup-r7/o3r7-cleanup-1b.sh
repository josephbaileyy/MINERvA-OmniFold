#!/bin/bash
echo "REFUSED: retired 2026-12-23, its work is done and nobody starts it again (the director, STOP-FILE-1223)"; exit 2
# order3 r7 cleanup 1b (DIR-GO-ORDER3CLEAN-1B-20261216): remove the ONE literal path the three-path cleanup
# (o3r7-cleanup.sh, RUN OK 2026-12-16T07:34:05Z) did not list, because it was drafted from the refusal's three-file
# list and not the r7 put list:
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/binding-files.sha256   (the r7 put, sha256 ae2656ef..., 1925 bytes;
#   receipts/job-r7-20261213T193931Z/SHA256SUMS.txt)
# The JOB connect's absent-list (:335) omits it, and its put (:342, `set -eC; cat >`) would refuse 6 AFTER the deploy
# clone and the sbatch put. The director's terms: exactly ONE ssh; inside it, the staged/ fingerprint before, the -f,
# ! -L and sha checks, the one rm, the fingerprint after (equal or exit 9), STAGE-PASS unchanged, then ls -la; under
# env -i PATH=/usr/bin:/bin HOME=/tmp bash --noprofile --norc.
#   plan       print the ssh argv and the remote script; no gates, no connect
#   run OUT    the local gates, then the one ssh
# Local gates: CLEANUP_GO=DIR-GO-ORDER3CLEAN-1B-YYYYMMDD; EAV139_COV2D_ACK OPEN in cov2d's ledger with
# lane=limitation-resolver and no OTHER OPEN window for ens-build or naming ensll5d_ (no RS5 window); a Linux fleet host
# (uname Linux and /etc/machine-id listed once in the committed fleet-hosts.txt at this checkout's HEAD).
# Exit: 0 RUN OK; 2 usage; 3 a local gate; 6 the ssh failed before the remote script ran; 9 a remote check refused.
umask 077
set -u
refuse() { echo "REFUSED: $2"; exit "$1"; }
MODE=${1-}
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB='/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -s'
PY=/Users/josephbailey/miniconda3/bin/python3
LEDGER=/Users/josephbailey/.cov2d/window-ledger.tsv

remote_script() { cat <<'REMOTE'
set -u -o pipefail
R=/pscratch/sd/j/josephrb/eav139-order3-20261215
F=/pscratch/sd/j/josephrb/eav139-order3-20261215/binding-files.sha256
die() { echo "REMOTE-REFUSED: $1"; exit 9; }
fp() { find "$R/staged" -printf '%y %s %T@ %p\n' | LC_ALL=C sort | sha256sum | cut -c1-64; }
test -d "$R" && test ! -L "$R" || die "job root missing or a symlink"
test -d "$R/staged" && test ! -L "$R/staged" || die "staged/ missing or a symlink"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt is not the stage's marker"
B=$(fp) || die "staged/ fingerprint (before)"
echo "staged-fingerprint-before $B"
test -f "$F" && test ! -L "$F" || die "binding-files.sha256 missing, not a regular file, or a symlink"
s=$(sha256sum "$F" | cut -c1-64) || die "sha256sum"
test "$s" = ae2656efafdae70e959fdfb559b46bcce5d24981daf6084346a27eb5bdcc2bc9 || die "binding-files.sha256 sha256 is $s"
echo "listing-before:"; ls -la "$R"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/binding-files.sha256 || die "rm binding-files.sha256"
test ! -e "$F" && test ! -L "$F" || die "binding-files.sha256 still exists"
A=$(fp) || die "staged/ fingerprint (after)"
echo "staged-fingerprint-after $A"
test "$A" = "$B" || die "staged/ changed: $B -> $A"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt changed"
echo "listing-after:"; ls -la "$R"
echo "RUN OK"
REMOTE
}

case "$MODE" in
  plan) echo "ssh argv: ${SSH[*]} $HOST $RB"; echo "remote script:"; remote_script; exit 0 ;;
  run) ;;
  *) refuse 2 "usage: $0 plan | run OUT" ;;
esac
OUT=${2-}; [ -n "$OUT" ] && [[ "$OUT" == /* ]] || refuse 2 "usage: $0 run OUT (absolute)"

# --- local gates
[[ "${CLEANUP_GO-}" =~ ^DIR-GO-ORDER3CLEAN-1B-[0-9]{8}$ ]] || refuse 3 "CLEANUP_GO is not DIR-GO-ORDER3CLEAN-1B-YYYYMMDD"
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
rs5 = [t for t, v in live.items() if t != ack and (re.search(r"\blane=ens-build\b", v) or "ensll5d_" in v)]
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
{ date -u +%FT%TZ; echo "go $CLEANUP_GO"; echo "ack $EAV139_COV2D_ACK"; shasum -a 256 "$0"; echo "ssh argv: ${SSH[*]} $HOST $RB < remote.sh"; } \
    > "$OUT/start.txt" 2>&1 || refuse 3 "start.txt"

# --- the one ssh
"${SSH[@]}" "$HOST" "$RB" < "$OUT/remote.sh" > "$OUT/remote.txt" 2> "$OUT/remote.err"
rc=$?
cat "$OUT/remote.txt"
echo "remote rc=$rc end=$(date -u +%FT%TZ)" | tee "$OUT/rc.txt"
[ "$rc" -eq 0 ] && grep -qx 'RUN OK' "$OUT/remote.txt" || { [ "$rc" -eq 9 ] && exit 9; refuse 6 "the ssh returned $rc; see remote.txt and remote.err"; }
exit 0
