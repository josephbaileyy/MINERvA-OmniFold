#!/bin/bash
echo "REFUSED: retired 2026-12-23, its work is done and nobody starts it again (the director, STOP-FILE-1223)"; exit 2
# 2k root cleanup (DIR-RULING-2K-ROOT-CLEANUP-1218): remove the ONE literal path that failed job 63390091 (FAILED 3:0,
# 2026-12-18, C-DEF refused) left, so that the 2k submit's deploy step (eav139_2k_prep_connect.sh:390, `test ! -e $ROOT`)
# can pass. The job root is fixed at connect :40:
#   /pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215
# It holds the deploy clone at e32cf894 (#2250's M), out/ (7 entries, the committed fetch receipt's out-listing.txt) and
# the job's slurm logs. Nothing in it is a product anyone needs: C-DEF refused before any prep step ran.
#   plan          print the remote script; no gates, no connect
#   dry  OUT      every gate, then ONE connect that checks only; removes nothing
#   run  OUT      every gate, the same checks, then `rm -rf --` of the literal root, then the absence check
# Gates (dry and run): CLEANUP_GO=DIR-GO-2KROOTCLEAN-YYYYMMDD (the director's GO); EAV139_COV2D_ACK an ACK-COV2D token
# (cov2d's window for this connect); fleet power predicate. Remote, before any removal: squeue shows no eav139_ job
# pending or running; sacct shows 63390091 as exactly `63390091|eav139_pvl139|FAILED`; the root is a directory and not a
# symlink; its top-level entries are only deploy/, out/ (both present, neither a symlink), job-63390091.out/.err and
# binding-files.sha256; deploy's HEAD is e32cf894; out/'s listing, sorted (LC_ALL=C), has the sha256 of the fetch
# receipt's out-listing.txt sorted the same way: receipts/fetch-20261218T004918Z/out-listing.txt at
# 7c144022e60031dbe9c45de4856e99060999f83e (receipts/2k-prep-job-20261218, PR #2286), 7 entries.
# Exit: 0 OK; 2 usage; 3 a local gate; 6 the connect failed; 7 a remote check refused.
umask 077
set -u
refuse() { echo "REFUSED: $2"; exit "$1"; }
MODE=${1-}
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
RB='/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -s --'

remote_script() { cat <<'REMOTE'
set -u -o pipefail
MODE=$1
R=/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215
die() { echo "REMOTE-REFUSED: $1"; exit 7; }
q=$(squeue --all -h -u josephrb -o '%i|%j|%T') || die "squeue failed"
echo "squeue:"; printf '%s\n' "$q"
printf '%s\n' "$q" | awk -F'|' '$2 ~ /^eav139_/ { f = 1 } END { exit f }' || die "an eav139_ job is in squeue"
a=$(sacct -X -n -P -j 63390091 -o JobID,JobName,State) || die "sacct failed"
test "$a" = "63390091|eav139_pvl139|FAILED" || die "sacct for 63390091 is '$a', not FAILED"
echo "sacct: $a"
test -d "$R" && test ! -L "$R" || die "the root is missing or a symlink"
for d in deploy out; do test -d "$R/$d" && test ! -L "$R/$d" || die "$d missing or a symlink"; done
top=$(cd "$R" && find . -mindepth 1 -maxdepth 1 -printf '%P\n' | LC_ALL=C sort) || die "cannot list the root"
echo "top-level:"; printf '%s\n' "$top"
bad=$(printf '%s\n' "$top" | awk '!/^(deploy|out|job-63390091\.out|job-63390091\.err|binding-files\.sha256)$/') \
    || die "cannot check the top-level entries"
test -z "$bad" || die "the root holds an entry this cleanup does not name: $(printf '%s' "$bad" | head -c 200)"
h=$(git -C "$R/deploy" rev-parse HEAD) || die "deploy is not a git clone"
test "$h" = e32cf89482d329f2fa68a6f8e29467e007615cc5 || die "deploy HEAD is $h, not e32cf894"
L=$(cd "$R/out" && find . -mindepth 1 -printf '%y|%s|%P\n' | LC_ALL=C sort) || die "cannot list out/"
echo "out/ listing:"; printf '%s\n' "$L"
ls=$(printf '%s\n' "$L" | sha256sum | cut -c1-64) || die "cannot hash the out/ listing"
test "$ls" = 9ba4926ae8e3cee38fef3d6bccb982bd34b7887a9fb60e24b544e4b7675ab084 || die "out/ is not the fetch receipt's 7 entries (sorted listing sha256 $ls)"
echo "checks passed: root, deploy at e32cf894, out/ = receipt, sacct FAILED, no eav139_ in squeue"
if [ "$MODE" = dry ]; then echo "WOULD REMOVE $R"; echo "DRY OK"; exit 0; fi
test "$MODE" = run || die "mode $MODE"
rm -rf -- /pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215 || die "rm -rf failed"
test ! -e "$R" && test ! -L "$R" || die "the root still exists"
echo "ABSENT $R"
echo "RUN OK"
REMOTE
}

case "$MODE" in
  plan) echo "remote command: ssh $HOST $RB <dry|run>"; echo "remote script:"; remote_script; exit 0 ;;
  dry|run) ;;
  *) refuse 2 "usage: $0 plan | dry OUT | run OUT" ;;
esac
OUT=${2-}; [ -n "$OUT" ] || refuse 2 "usage: $0 $MODE OUT"
[ "$#" -eq 2 ] || refuse 2 "usage: $0 $MODE OUT"

# --- local gates
[[ "${CLEANUP_GO-}" =~ ^DIR-GO-2KROOTCLEAN-[0-9]{8}$ ]] || refuse 3 "CLEANUP_GO is not DIR-GO-2KROOTCLEAN-YYYYMMDD"
[[ "${EAV139_COV2D_ACK-}" =~ ^ACK-COV2D-[A-Z0-9-]+T[0-9]{6}Z$ ]] || refuse 3 "EAV139_COV2D_ACK is not an ACK-COV2D token"
# >>> fleet power predicate: rendered from docs/orchestration/fleet-power/power_linux.sh sha256 80966cfabac077300511384c3e11ea66407fcdbf87aab46c83560d7337c3c1e4; do not hand-edit
pp_os=$(/usr/bin/uname -s) || pp_os=
case "$pp_os" in
Darwin)
PM=$(pmset -g batt) || refuse 3 "pmset -g batt failed"
IO=$(ioreg -r -k AppleClamshellState -d 1) || refuse 3 "ioreg failed"
POWER=$(python3 -I -B -c '
import re, sys
pm, io = sys.argv[1], sys.argv[2]
src = re.findall(r"^Now drawing from \x27([^\x27]+)\x27$", pm, re.M)
if len(src) != 1:
    sys.exit("pmset -g batt names no single power source")
if src[0] == "AC Power":
    print("power: AC"); sys.exit(0)
if src[0] != "Battery Power":
    sys.exit("unknown power source %r" % src[0])
pct = re.findall(r"^ -InternalBattery-0 \(id=\d+\)\t(\d+)%;", pm, re.M)
lid = re.findall(r"^\s*\"AppleClamshellState\" = (Yes|No)$", io, re.M)
if len(pct) != 1 or len(lid) != 1:
    sys.exit("cannot read one battery percentage (%d) and one AppleClamshellState (%d)" % (len(pct), len(lid)))
if int(pct[0]) > 100:
    sys.exit("pmset -g batt reports %s%%, not a percentage" % pct[0])
if int(pct[0]) < 40 or lid[0] != "No":
    sys.exit("on battery at %s%% with AppleClamshellState = %s: needs AC, or >= 40%% with the lid open" % (pct[0], lid[0]))
print("power: battery %s%%, lid open" % pct[0])' "$PM" "$IO" 2>&1) || refuse 3 "power: $POWER"
echo "$POWER"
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
POWER="power: $power"
echo "$POWER"
;;
*) echo "REFUSED: power: unsupported OS"; exit 3 ;;
esac
# <<< fleet power predicate

mkdir "$OUT" || refuse 3 "OUT $OUT exists or cannot be created"
{ date -u +%FT%TZ; echo "mode $MODE"; echo "go $CLEANUP_GO"; echo "ack $EAV139_COV2D_ACK"; sha256sum "$0"; } \
    > "$OUT/start.txt" 2>&1 || refuse 3 "start.txt"
remote_script > "$OUT/remote.sh" || refuse 3 "remote.sh"
"${SSH[@]}" "$HOST" "$RB $MODE" < "$OUT/remote.sh" > "$OUT/remote.txt" 2> "$OUT/remote.err"
rc=$?
cat "$OUT/remote.txt"
echo "remote rc=$rc end=$(date -u +%FT%TZ)" | tee "$OUT/rc.txt"
[ "$rc" -eq 0 ] || { [ "$rc" -eq 7 ] && refuse 7 "a remote check refused; see remote.txt"; refuse 6 "the connect returned $rc; see remote.err"; }
