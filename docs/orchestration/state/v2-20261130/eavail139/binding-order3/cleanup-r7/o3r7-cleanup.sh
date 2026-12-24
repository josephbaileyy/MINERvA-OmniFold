#!/bin/bash
echo "REFUSED: retired 2026-12-23, its work is done and nobody starts it again (the director, STOP-FILE-1223)"; exit 2
# order3 r7: remove the three files the REFUSED job submit (rc 5, 2026-12-13T19:43:30Z) left at the job root, so the
# next submit can pass the connect's line-271 check. This script touches only these three literal paths:
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/deploy                 (the clone at M 57db9a52)
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/eav139_order3.sbatch   (sha256 f69496db...)
#   /pscratch/sd/j/josephrb/eav139-order3-20261215/inputs.json            (sha256 da9485ec...)
# It never touches staged/ or STAGE-PASS.txt. It proves that with a fingerprint of staged/ (type, size, mtime, path;
# stat only, so no atime moves), taken before and after, plus a byte comparison of STAGE-PASS.txt.
#   plan          print the remote script and the paths; no gates, no connect
#   dry  OUT      every gate, then a connect that checks only (identity, no symlinks, fingerprint); removes nothing
#   run  OUT      every gate, the same checks, then the three removals, then the after-checks
# Gates (dry and run): CLEANUP_GO=DIR-GO-ORDER3CLEAN-YYYYMMDD (the director's GO); EAV139_COV2D_ACK is OPEN in cov2d's
# ledger with lane=limitation-resolver and not released; no OTHER OPEN window there whose lane is ens-build or whose
# families name ensll5d_ (no RS5 window); AC power; squeue shows no eav139_ or ensll5d_ job pending or running.
# Exit: 0 OK; 2 usage; 3 a local gate; 5 the squeue fence; 6 a connect; 7 a remote check refused.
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
die() { echo "REMOTE-REFUSED: $1"; exit 7; }
fp() { find "$R/staged" -printf '%y %s %T@ %p\n' | LC_ALL=C sort | sha256sum | cut -c1-64; }
test -d "$R" && test ! -L "$R" || die "job root missing or a symlink"
test -d "$R/staged" && test ! -L "$R/staged" || die "staged/ missing or a symlink"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt is not the stage's marker"
test -d "$R/deploy" && test ! -L "$R/deploy" || die "deploy missing or a symlink"
test -f "$R/eav139_order3.sbatch" && test ! -L "$R/eav139_order3.sbatch" || die "the sbatch missing or a symlink"
test -f "$R/inputs.json" && test ! -L "$R/inputs.json" || die "inputs.json missing or a symlink"
h=$(git -C "$R/deploy" rev-parse HEAD) || die "deploy is not a git clone"
test "$h" = 57db9a527cae80495beb18e5c91008f92960500f || die "deploy HEAD is $h, not M"
s=$(sha256sum "$R/eav139_order3.sbatch" | cut -c1-64)
test "$s" = f69496db00f6074cb172a86be5559b249c81ffec8416fb9ae3bf036c6ee345a5 || die "the sbatch sha256 is $s"
s=$(sha256sum "$R/inputs.json" | cut -c1-64)
test "$s" = da9485ec66c01dce6dea4a28f9692174f9bb568761de445a0f6b63629370fc00 || die "inputs.json sha256 is $s"
B=$(fp) || die "staged/ fingerprint (before)"
echo "staged-fingerprint-before $B"
echo "listing-before:"; ls -la "$R"
if [ "$MODE" = dry ]; then
  echo "WOULD REMOVE $R/deploy"; echo "WOULD REMOVE $R/eav139_order3.sbatch"; echo "WOULD REMOVE $R/inputs.json"
  echo "DRY OK"; exit 0
fi
test "$MODE" = run || die "mode $MODE"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/deploy || die "rm deploy"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/eav139_order3.sbatch || die "rm the sbatch"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/inputs.json || die "rm inputs.json"
for x in deploy eav139_order3.sbatch inputs.json; do test ! -e "$R/$x" && test ! -L "$R/$x" || die "$x still exists"; done
A=$(fp) || die "staged/ fingerprint (after)"
echo "staged-fingerprint-after $A"
test "$A" = "$B" || die "staged/ changed: $B -> $A"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt changed"
echo "listing-after:"; ls -la "$R"
echo "RUN OK"
REMOTE
}

case "$MODE" in
  plan) echo "remote command: ssh $HOST $RB <dry|run>"; echo "remote script:"; remote_script; exit 0 ;;
  dry|run) ;;
  *) refuse 2 "usage: $0 plan | dry OUT | run OUT" ;;
esac
OUT=${2-}; [ -n "$OUT" ] || refuse 2 "usage: $0 $MODE OUT"

# --- local gates
[[ "${CLEANUP_GO-}" =~ ^DIR-GO-ORDER3CLEAN-[0-9]{8}$ ]] || refuse 3 "CLEANUP_GO is not DIR-GO-ORDER3CLEAN-YYYYMMDD"
[[ "${EAV139_COV2D_ACK-}" =~ ^ACK-COV2D-[A-Z0-9-]+T[0-9]{6}Z$ ]] || refuse 3 "EAV139_COV2D_ACK is not an ACK-COV2D token"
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
# >>> fleet power predicate: rendered from docs/orchestration/fleet-power/power_linux.sh sha256 80966cfabac077300511384c3e11ea66407fcdbf87aab46c83560d7337c3c1e4; do not hand-edit
pp_os=$(/usr/bin/uname -s) || pp_os=
case "$pp_os" in
Darwin)
PM=$(pmset -g batt) || refuse 3 "pmset -g batt failed"
case "$PM" in *"Now drawing from 'AC Power'"*) ;; *) refuse 3 "not on AC power (the director: no battery run)" ;; esac
;;
Linux)
PP_REPO=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P) || PP_REPO=
# power_linux.sh: the Linux arm of the fleet power predicate (the director's ruling, 2026-12-13).
# PASS only if /etc/machine-id holds one machine-id that is listed exactly once in the COMMITTED allowlist
# docs/orchestration/fleet-hosts.txt (read from HEAD's blob, never the working file) AND /sys/class/power_supply
# is a readable directory with no BAT* entry. Anything else, including an unreadable, missing or empty file: REFUSED, exit 3.
# Sourced or rendered at the top level of a launcher that has `set -u`; the caller sets PP_REPO (a directory inside
# the checkout whose HEAD holds the allowlist; git runs with an empty environment, so an inherited GIT_DIR cannot
# redirect it). Shell options (noglob, nullglob, failglob) cannot hide a battery: find lists it. On PASS it sets power="fleet <host>". Edit only here; render_power.py
# pins this file's sha256 and renders it into every launcher, and each package's generator --check catches drift.
PP_MID=/etc/machine-id
PP_PSU=/sys/class/power_supply
PP_GIT=/usr/bin/git
PP_FIND=/usr/bin/find
PP_HOSTS=docs/orchestration/fleet-hosts.txt
[ -n "${PP_REPO:-}" ] && [ -d "$PP_REPO" ] || { echo "REFUSED: power: no checkout to read $PP_HOSTS from"; exit 3; }
[ -f "$PP_MID" ] && [ -r "$PP_MID" ] && [ -s "$PP_MID" ] || { echo "REFUSED: power: $PP_MID is missing, unreadable or empty"; exit 3; }
pp_mid=$(< "$PP_MID") || { echo "REFUSED: power: cannot read $PP_MID"; exit 3; }
[[ $pp_mid =~ ^[0-9a-f]{32}$ ]] || { echo "REFUSED: power: $PP_MID is not one 32-hex machine-id"; exit 3; }
pp_list=$(/usr/bin/env -i PATH=/usr/bin:/bin "$PP_GIT" --no-replace-objects -C "$PP_REPO" show "HEAD:$PP_HOSTS" 2>/dev/null) || { echo "REFUSED: power: no committed $PP_HOSTS at HEAD"; exit 3; }
[ -n "$pp_list" ] || { echo "REFUSED: power: $PP_HOSTS is empty"; exit 3; }
pp_re=$'^[0-9a-f]{32}\t([^\t]+)\t([^\t]+)\t([^\t]+)$'
pp_n=0; pp_host=
while IFS= read -r pp_row; do
  case "$pp_row" in ''|'#'*) continue ;; esac
  [ "${pp_row%%$'\t'*}" = "$pp_mid" ] || continue
  [[ $pp_row =~ $pp_re ]] || { echo "REFUSED: power: $PP_HOSTS row for this machine is not 4 tab-separated columns"; exit 3; }
  pp_n=$((pp_n + 1)); pp_host=${BASH_REMATCH[1]}
done <<< "$pp_list"
[ "$pp_n" -eq 1 ] || { echo "REFUSED: power: machine-id $pp_mid is listed $pp_n times in $PP_HOSTS, not once"; exit 3; }
[ -d "$PP_PSU" ] && [ -r "$PP_PSU" ] && [ -x "$PP_PSU" ] || { echo "REFUSED: power: $PP_PSU is missing or unreadable"; exit 3; }
pp_b=$("$PP_FIND" "$PP_PSU" -mindepth 1 -maxdepth 1 -name 'BAT*' -print -quit 2>/dev/null) || { echo "REFUSED: power: cannot list $PP_PSU"; exit 3; }
[ -z "$pp_b" ] || { echo "REFUSED: power: battery $pp_b present"; exit 3; }
power="fleet $pp_host"
;;
*) echo "REFUSED: power: unsupported OS"; exit 3 ;;
esac
# <<< fleet power predicate

mkdir "$OUT" || refuse 3 "OUT $OUT exists or cannot be created"
{ date -u +%FT%TZ; echo "mode $MODE"; echo "go $CLEANUP_GO"; echo "ack $EAV139_COV2D_ACK"; shasum -a 256 "$0"; "$PY" --version; } \
    > "$OUT/start.txt" 2>&1 || refuse 3 "start.txt"

# --- the squeue fence: no job of the order3 or RS5 families pending or running
"${SSH[@]}" "$HOST" "/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c \"squeue --all -h -u josephrb -o '%i|%j|%T'\"" < /dev/null > "$OUT/squeue.txt" 2> "$OUT/squeue.err" \
    || refuse 6 "squeue failed; see squeue.err"
"$PY" -I -B -c '
import sys
bad = [l for l in open(sys.argv[1]).read().splitlines() if l.split("|")[1:2] and l.split("|")[1].startswith(("eav139_", "ensll5d_"))]
sys.exit("an order3 or RS5 job is in squeue: %s" % bad[:3] if bad else 0)' "$OUT/squeue.txt" > "$OUT/squeue-fence.txt" 2>&1 \
    || refuse 5 "the fence: $(tail -1 "$OUT/squeue-fence.txt")"

# --- the remote checks (and, in run mode, the removals)
remote_script > "$OUT/remote.sh" || refuse 3 "remote.sh"
"${SSH[@]}" "$HOST" "$RB $MODE" < "$OUT/remote.sh" > "$OUT/remote.txt" 2> "$OUT/remote.err"
rc=$?
cat "$OUT/remote.txt"
echo "remote rc=$rc end=$(date -u +%FT%TZ)" | tee "$OUT/rc.txt"
[ "$rc" -eq 0 ] || refuse 7 "the remote step returned $rc; see remote.txt and remote.err"
