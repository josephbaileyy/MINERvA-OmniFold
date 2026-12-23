#!/bin/bash
# The fs4 T0 rerun's gated driver (fs4-t0-fleet-20261214; the director's T0 driver assignment, 2026-12-14; ruling C in
# fix-study-20261209/step4/t0-fix/README.md; tier3-design's STEP-A-PLAN.md). ONE attached connect to saul per call.
# GENERATED pins: make_t0_fleet.py fills SL_SHA/SF_SHA here and login_t0.sh's SUMS block, then renders the fleet power
# predicate and the portability block (fleet-power/render_power.py); hub/gen_check.sh runs its --check.
#   connect_fs4_t0.sh <sha256 of this file named in the GO> <cov2d token> deploy|queue|smoke|full <M> [--check-only]
#   connect_fs4_t0.sh <sha256 of this file named in the GO> <cov2d token> fetch smoke|full <job id> [--check-only]
# Six modes, each its own GO naming this file's sha and the mode, in its own cov2d window; nothing chains (the smoke ->
# full repricing gate is a commit between two GOs: full-go.txt). deploy|queue|smoke|full send login_t0.sh as
# `bash -s <mode> <M>` (deploy: clone at M and check the bound files; queue: the queue at the root, its 15 sums and the
# input pins; smoke/full: the pre-checks, one sbatch, Slurm's readback, scancel on a mismatch). fetch sends fetch_t0.sh as
# `bash -s <kind> <job id>` (read-only: sacct, a listing, a tar of a fixed list on stdout).
# Gates, all before any connect, in order: usage (exit 2); the cov2d token of THIS mode's family (exit 2); this file's
# sha256 is the GO's (exit 3); the script goes on stdin as a private snapshot hashed against its pin (exit 3); power (the
# fleet power predicate on Linux; AC or battery >= 25% on Darwin, exit 3); the held cov2d window: exactly one 7-line
# block (guard rev 13) whose first line is token=<TOKEN>, launch_by_utc still ahead, and families= naming this mode's
# job (smoke, full) or exactly "-" (the rest) (exit 3); the NERSC cert, by the ENS launchers' one automated form
# (ssh-keygen -L inside certleft; DIR-RULING-CERT-GATE-ONE-FORM-20261214) (exit 4); the snapshots name no .tape path
# (exit 6); M is a commit and every bound row of the login snapshot is M's blob in this checkout (exit 7; not fetch);
# full only: the committed full-go.txt names M, the smoke's committed fetch receipt (readout 0, its DONE, no STOP) and a
# repricing within the gate of DIR-RULING-T0-FULL-SHAPE-1218: 300 + 1.15 x the worst-lane wall + 600 <= 4200 s (TL
# 01:10:00) and 1.15 x the worst lane <= the job's per-node cap 0.9 node-h, its sixth line naming that gate (exit 8).
# OUT=$OUTROOT/<mode>-<UTC>/ gets preflight.txt (the gates line), s.out.txt (stdout), s.err.txt, s-rc.txt,
# script-sha256.txt, launcher-sha256.txt, remote-commands.txt, window.txt, utc.txt; a fetch's stdout is fetch.out (the
# tar: .gitignore's *.out keeps it out of every commit), its stderr fetch.err.txt, then pass-check.txt, tar-list.txt,
# FETCH-SHA256.txt and root/ (the members, unpacked only after the pass check; exit 9 if it fails), where a member named
# *.out, *.err or *.log gets .txt appended (root-renames.txt lists each) so that git carries it. Every other OUT file
# is a name .gitignore does not match. The OUT is committed before it is read. The cert path is never printed or written.
set -u
set -o noclobber
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SELF=$HERE/$(basename "$0")
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
PMSET=pmset
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
KEY=/Users/josephbailey/.ssh/nersc
NUSER=josephrb
OUTROOT=/Users/josephbailey/fs4-t0-fleet
GIT=/usr/bin/git
CAFF="/usr/bin/caffeinate -is"
PERL=/usr/bin/perl
STAT=/usr/bin/stat
SNAPROOT=/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/fs4t0-snap
HOST_L=saul.nersc.gov
REPOROOT=$HERE/../../../../../../..
# --- end of the block
# >>> fleet portability: rendered from docs/orchestration/fleet-power/portable.sh sha256 acc58daa4a6b8a8bdd72200d3b33f0e9664e3573433e020921a0639c621977cb; do not hand-edit
# portable.sh: the fleet portability block (the director's ruling, 2026-12-14, the "fleet portability" family).
# render_portable.py renders it into a launcher right after its "# --- end of the block" line: after the
# environment-bound constants, before their first use. The launcher's `date -j` and `stat -f` call sites become
# pf_epoch and pf_stat_mp / pf_stat_lp.
# Darwin: the constants stay as written, and each pf_ function runs the exact BSD command it replaced.
# Linux (the fleet VM): the laptop's literal LOCK, CAFF and SNAPROOT become the fleet's, and the pf_ functions use
# GNU date and stat with the same output. A constant that is not the laptop's literal (a test or receipt fixture
# rewrote it) is left as it is. Any other OS: REFUSED, exit 3.
# Edit only here: render_portable.py pins this file's sha256, and each package's generator --check catches drift.
# umask 077 on every OS (the director, 2026-12-14, after fs4's measurement): an inherited umask such as the fleet's
# 0002 must not make OUT dirs and files 0775/0664. This block runs before the launcher's first mkdir or file write.
umask 077
pf_os=$(/usr/bin/uname -s) || pf_os=
case "$pf_os" in
Darwin)
pf_epoch() { TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$1" +%s; }
pf_stat_mp() { "$STAT" -f '%u %Mp%Lp' "$1"; }
pf_stat_lp() { "$STAT" -f '%u %Lp' "$1"; }
;;
Linux)
# d. LOCK: where cov2d's guard keeps window.lock on the fleet (its D=$HOME/.cov2d). PROVISIONAL (the director,
# 2026-12-14): cov2d confirms this path before any GO. A missing lock refuses at the launcher's own lock gate.
[ "$LOCK" = /Users/josephbailey/.cov2d/window.lock ] && LOCK=/home/agent/.cov2d/window.lock
# b. CAFF: Linux has no caffeinate, and the fleet VM does not sleep. /usr/bin/env runs the command it is given,
# unchanged: a literal no-op wrapper. It is never ':' (that would skip the ssh and report success). The launcher
# reaches CAFF only inside step(), which runs after the power predicate has PASSED.
[ "$CAFF" = "/usr/bin/caffeinate -is" ] && CAFF=/usr/bin/env
# c. SNAPROOT: a directory in the private 0700 directory /home/agent/.fleet-snap. Each is created 0700 if absent.
# REFUSED unless each is a plain directory (not a link) owned by this user with mode exactly 700. The launcher's
# own safe_dir walk then checks the path again.
case "$SNAPROOT" in
/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/*)
  SNAPROOT=/home/agent/.fleet-snap/${SNAPROOT##*/}
  pf_me=$(/usr/bin/id -u) || { echo "REFUSED: portability: id -u"; exit 3; }
  for pf_d in /home/agent/.fleet-snap "$SNAPROOT"; do
    [ -e "$pf_d" ] || [ -L "$pf_d" ] || /bin/mkdir -m 0700 "$pf_d" || { echo "REFUSED: portability: cannot create $pf_d"; exit 3; }
    [ -d "$pf_d" ] && [ ! -L "$pf_d" ] || { echo "REFUSED: portability: $pf_d is not a plain directory"; exit 3; }
    pf_st=$(/usr/bin/stat -c '%u %a' -- "$pf_d") || { echo "REFUSED: portability: cannot stat $pf_d"; exit 3; }
    [ "$pf_st" = "$pf_me 700" ] || { echo "REFUSED: portability: $pf_d is owner and mode $pf_st, not $pf_me 700"; exit 3; }
  done ;;
esac
# a. pf_epoch <YYYY-MM-DDTHH:MM:SS>, a UTC time: its epoch seconds by GNU date (looked up on PATH, like the Darwin arm
# and certleft's own `date -u +%s`). On any other input, or if date fails or prints anything but an integer, it prints
# nothing and returns 1. certleft's arithmetic then goes negative, or its integer test fails, so the launcher still exits 4.
pf_epoch() {
  local e
  [[ $1 =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || return 1
  e=$(TZ=UTC date -u -d "${1%T*} ${1#*T} UTC" +%s) || return 1
  [[ $e =~ ^[0-9]+$ ]] || return 1
  echo "$e"
}
# e. stat: BSD `-f '%u %Mp%Lp'` is the owner and the octal mode, special bits included: GNU `-c '%u %a'`. BSD
# `-f '%u %Lp'` is the owner and the permission bits only: the same, masked to 0777.
pf_stat_mp() { "$STAT" -c '%u %a' -- "$1"; }
pf_stat_lp() {
  local s
  s=$("$STAT" -c '%u %a' -- "$1") || return 1
  [[ $s =~ ^([0-9]+)\ ([0-7]{3,4})$ ]] || return 1
  printf '%s %o\n' "${BASH_REMATCH[1]}" $(( 8#${BASH_REMATCH[2]} & 8#777 ))
}
;;
*) echo "REFUSED: portability: unsupported OS"; exit 3 ;;
esac
# <<< fleet portability
SL=$HERE/login_t0.sh
SF=$HERE/fetch_t0.sh
SL_SHA=52ec8d7444c6b7d208a333c016dc722e1f038f1bf46be0c235e458b22ad2ee78
SF_SHA=07aeba64ff5201ee69bf0cc6237c892a76d562e99b62b344fbe0fe7335e47635
GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}
case "$MODE" in
  deploy|queue|smoke|full)
    [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> <mode> <M> [--check-only]"; exit 2; }
    M=$4; FLAG=${5:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800; X=s
    [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }
    RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $MODE $M"
    case "$MODE" in
      deploy) FAM=DEPLOY; JOBN=- ;;
      queue) FAM=QUEUE; JOBN=- ;;
      smoke) FAM=SMOKE; JOBN=fs4_t0_smoke ;;
      full) FAM=FULL; JOBN=fs4_t0_full ;;
    esac ;;
  fetch)
    [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> fetch <kind> <job id> [--check-only]"; exit 2; }
    KIND=$4; JOB=$5; FLAG=${6:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200; X=fetch; JOBN=-
    case "$KIND" in smoke) FAM=FETCHSMOKE ;; full) FAM=FETCHFULL ;; *) echo "REFUSED: the fetch kind must be smoke or full"; exit 2 ;; esac
    [[ "$JOB" =~ ^[1-9][0-9]{0,11}$ ]] || { echo "REFUSED: the job id is not a number"; exit 2; }
    RCMD="exec timeout -k 10 900 nice -n 19 bash -s $KIND $JOB" ;;
  *) echo "REFUSED: usage: <sha> <token> deploy|queue|smoke|full <M> | fetch smoke|full <job id> [--check-only]"; exit 2 ;;
esac
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
# cov2d (2026-12-14): one token family per mode; a token of another mode's family is refused here
[[ "$TOKEN" =~ ^ACK-COV2D-FS4T0${FAM}-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: the token is not a cov2d ACK-COV2D-FS4T0${FAM}- token"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }
[ "${l%% *}" = "$GOSHA" ] || { echo "REFUSED: the launcher is ${l%% *}, not the GO's $GOSHA"; exit 3; }
SNAPDIR=
trap '[ -n "$SNAPDIR" ] && { rm -f -- "$SNAPDIR/s.sh" "$SNAPDIR/blob"; rmdir -- "$SNAPDIR"; }' EXIT
trap 'exit 130' INT TERM HUP
ME=$(/usr/bin/id -u) || { echo "REFUSED: id -u"; exit 3; }
safe_dir() {   # safe_dir <absolute path>: prints the first component that fails; rc 1 then
  local p=$1 cur=/ part st parts=()
  [[ "$p" == /* ]] || { echo "$p"; return 1; }
  IFS=/ read -r -a parts <<< "${p#/}"
  for part in "" ${parts[@]+"${parts[@]}"}; do
    case "$part" in .|..) echo "$p"; return 1 ;; esac
    [ -n "$part" ] && cur=${cur%/}/$part
    [ -d "$cur" ] && [ ! -L "$cur" ] || { echo "$cur"; return 1; }
    st=$(pf_stat_mp "$cur") || { echo "$cur"; return 1; }
    [[ "$st" =~ ^([0-9]+)\ ([0-7]{3,4})$ ]] || { echo "$cur"; return 1; }
    { [ "${BASH_REMATCH[1]}" = 0 ] || [ "${BASH_REMATCH[1]}" = "$ME" ]; } || { echo "$cur"; return 1; }
    [ $(( 8#${BASH_REMATCH[2]} & 8#022 )) -eq 0 ] || { echo "$cur"; return 1; }
  done
}
bad=$(safe_dir "${SNAPROOT%/*}") || { echo "REFUSED: $bad is not a plain directory of root or ours without group/other write"; exit 3; }
[ -e "$SNAPROOT" ] || [ -L "$SNAPROOT" ] || /bin/mkdir -m 0700 "$SNAPROOT" || { echo "REFUSED: cannot create $SNAPROOT"; exit 3; }
bad=$(safe_dir "$SNAPROOT") || { echo "REFUSED: $bad is not a plain directory of root or ours without group/other write"; exit 3; }
SNAPDIR=$(/usr/bin/mktemp -d "$SNAPROOT/fs4t0.XXXXXX") || { SNAPDIR=; echo "REFUSED: mktemp -d"; exit 3; }
SNAP=$SNAPDIR/s.sh
snapcheck() {   # snapcheck <script> <snapshot> <pinned sha256>: noclobber makes the copy an exclusive create
  local s
  cat -- "$1" > "$2" || { echo "REFUSED: cannot copy $1"; return 3; }
  s=$(shasum -a 256 "$2") || { echo "REFUSED: cannot hash the snapshot of $1"; return 3; }
  [ "${s%% *}" = "$3" ] || { echo "REFUSED: $1 is ${s%% *}, not the pinned $3"; return 3; }
}
snapcheck "$SCRIPT" "$SNAP" "$PIN" || exit 3
[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }
# >>> fleet power predicate: rendered from docs/orchestration/fleet-power/power_linux.sh sha256 80966cfabac077300511384c3e11ea66407fcdbf87aab46c83560d7337c3c1e4; do not hand-edit
pp_os=$(/usr/bin/uname -s) || pp_os=
case "$pp_os" in
Darwin)
batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in
  "Now drawing from 'AC Power'"*) power=AC ;;
  "Now drawing from 'Battery Power'"*)
    pct=$(printf '%s\n' "$batt" | /usr/bin/sed -n 's/.*[[:space:]]\([0-9]\{1,3\}\)%;.*/\1/p' | /usr/bin/head -n 1)
    { [[ $pct =~ ^[0-9]{1,3}$ ]] && [ "$pct" -ge 25 ] && [ "$pct" -le 100 ]; } || { echo "REFUSED: on battery at [$pct]%, not 25-100%"; exit 3; }
    power="battery $pct%" ;;
  *) echo "REFUSED: the power source is unreadable"; exit 3 ;;
esac
;;
Linux)
PP_REPO=$HERE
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
# The cov2d window (guard rev 13, cov2d 2026-12-14): blocks are separated by a blank line; the held one is the single
# block whose FIRST line is exactly token=<TOKEN> (a pending block reads token=PENDING-...: never a match), with the 7
# lines token= lane= issued_utc= launch_by_utc= reserve= fence= families= in that order (a 6-line block is a rev-11/12
# window: refused), launch_by_utc still ahead of the clock, and families= naming this mode's job, or exactly "-" for a
# mode that submits nothing. Single use is the guard's ledger's rule; this file cannot read the ledger.
[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || { echo "REFUSED: no held cov2d window with token $TOKEN (no window.lock)"; exit 3; }
blk=$(/usr/bin/awk -v t="token=$TOKEN" 'BEGIN { RS = ""; FS = "\n" } $1 == t { n++; b = $0 } END { if (n != 1) exit 1; print b }' "$LOCK") \
  || { echo "REFUSED: no held cov2d window with token $TOKEN (not exactly one block)"; exit 3; }
LRE=$'^token=[^\n]+\nlane=[^\n]*\nissued_utc=[^\n]*\nlaunch_by_utc=([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)\nreserve=[^\n]*\nfence=[^\n]*\nfamilies=(-|[a-z0-9_]+(,[a-z0-9_]+)*)$'
[[ "$blk" =~ $LRE ]] || { echo "REFUSED: the window block for $TOKEN is not the 7-line rev-13 form"; exit 3; }
lb=${BASH_REMATCH[1]}; fams=${BASH_REMATCH[2]}
now=$(date -u +%Y-%m-%dT%H:%M:%SZ) || { echo "REFUSED: date"; exit 3; }
[[ "$now" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] && [ "${lb//[!0-9]/}" -gt "${now//[!0-9]/}" ] || { echo "REFUSED: the window's launch_by_utc $lb is not ahead of $now"; exit 3; }
if [ "$JOBN" = - ]; then
  [ "$fams" = - ] || { echo "REFUSED: this mode submits nothing, so the window's families must be '-', not $fams"; exit 3; }
else
  case ",$fams," in *",$JOBN,"*) ;; *) echo "REFUSED: the window's families ($fams) do not name $JOBN"; exit 3 ;; esac
fi
certleft() {   # director 12-13 (Option A): unpiped, so ssh-keygen's rc gates; only the seconds left leave this function
  # (director 12-13 on C10) the expiry is taken only from a WHOLE line of the exact shape "<spaces>Valid: from <date>
  # to <date>", and "Valid:" must occur exactly once. A failure prints -1, or nothing (an arithmetic error,
  # silenced); the callers accept only an integer, so either STOPs. No cert field reaches stdout or stderr.
  local out
  local end
  local e
  local n
  local re
  re=$'\n''[ ]*Valid: from [0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2} to ([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2})'$'\n'
  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }
  [[ "${out#*Valid:}" != "$out" && "${out#*Valid:*Valid:}" == "$out" ]] || { echo -1; return; }
  [[ $'\n'"$out"$'\n' =~ $re ]] || { echo -1; return; }
  end=${BASH_REMATCH[1]}
  e=$(pf_epoch "$end" 2>/dev/null) || { echo -1; return; }
  n=$(date -u +%s 2>/dev/null) || { echo -1; return; }
  { echo $(( e - n )); } 2>/dev/null
}
left=$(certleft)
[[ $left =~ ^[0-9]{1,9}$ ]] && [ "$left" -ge $(( WALL + 900 )) ] || { echo "REFUSED: the NERSC cert has $left s left, under $(( WALL + 900 ))"; exit 4; }
TAPE_RE='(^|[/"[:space:]=])[.]tape([/"[:space:]]|$)'
hit=$(/usr/bin/grep -nE "$TAPE_RE" "$SNAP"); rc=$?
[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: the script snapshot names a .tape path or cannot be scanned (grep rc $rc): ${hit:0:300}"; exit 6; }
ROOT=$(cd "$REPOROOT" && pwd -P) || { echo "REFUSED: no repo root $REPOROOT"; exit 7; }
if [ "$MODE" != fetch ]; then
  # every bound row of the login snapshot must be M's blob, in this checkout, BEFORE any connect
  ty=$("$GIT" -C "$ROOT" cat-file -t "$M" 2>/dev/null) || { echo "REFUSED: pins: $M is not an object in $ROOT (fetch it first)"; exit 7; }
  [ "$ty" = commit ] || { echo "REFUSED: pins: $M is a $ty, not a commit"; exit 7; }
  sums=$(/usr/bin/awk '/^cat > .*bound[.]sha256.* <<.SUMS.$/ {on=1; next} /^SUMS$/ {on=0} on' "$SNAP") || { echo "REFUSED: pins: awk failed"; exit 7; }
  np=0
  while read -r want rel; do
    [[ $want =~ ^[0-9a-f]{64}$ ]] && [ -n "$rel" ] || { echo "REFUSED: pins: a malformed bound row [$want $rel]"; exit 7; }
    "$GIT" -C "$ROOT" cat-file blob "$M:$rel" >| "$SNAPDIR/blob" || { echo "REFUSED: pins: $rel is not a file at M"; exit 7; }
    b=$(shasum -a 256 "$SNAPDIR/blob") || { echo "REFUSED: pins: cannot hash $rel at M"; exit 7; }
    [ "${b%% *}" = "$want" ] || { echo "REFUSED: pins: $rel at M is ${b%% *}, not the bound $want"; exit 7; }
    np=$((np + 1))
  done <<< "$sums"
  [ "$np" -gt 0 ] || { echo "REFUSED: pins: the login snapshot binds no file"; exit 7; }
  echo "pins: the $np bound files are their blobs at M"
fi
if [ "$MODE" = full ]; then
  # The repricing gate: a commit between the smoke's GO and this one. full-go.txt, committed and clean here, is exactly
  # six lines (reprice_t0_full.py writes it); its receipt= is the smoke fetch's committed OUT (this driver's fetch
  # smoke, root/ unpacked). The fifth line is the worst-lane wall in node-h; the sixth names the gate of
  # DIR-RULING-T0-FULL-SHAPE-1218 (the time to T0 300 s, 1.15 x the worst lane and the readout 600 s within TL 4200 s,
  # and 1.15 x the worst lane within the job's per-node cap 0.9 node-h, CAP_LEFT 7.2 over 8 nodes).
  top=$("$GIT" -C "$HERE" rev-parse --show-toplevel) || { echo "REFUSED: full-go: git toplevel"; exit 8; }
  "$GIT" -C "$HERE" ls-files --error-unmatch full-go.txt > /dev/null 2>&1 || { echo "REFUSED: full-go: no committed full-go.txt"; exit 8; }
  dirty=$("$GIT" -C "$HERE" status --porcelain -- full-go.txt) || { echo "REFUSED: full-go: git status"; exit 8; }
  [ -z "$dirty" ] || { echo "REFUSED: full-go: full-go.txt has an uncommitted change"; exit 8; }
  gorel=$("$GIT" -C "$HERE" ls-files --full-name -- full-go.txt) || { echo "REFUSED: full-go: path"; exit 8; }
  go=$("$GIT" -C "$top" show "HEAD:$gorel") || { echo "REFUSED: full-go: git show"; exit 8; }
  GRE=$'^M=([0-9a-f]{40})\nsmoke_job=([1-9][0-9]{0,11})\nreceipt=(docs/orchestration/[A-Za-z0-9._/-]+)\ntotal_nodeh=([0-9]{1,2}(\\.[0-9]{1,4})?)\nworst_node_nodeh=([0-9](\\.[0-9]{1,4})?)\ngate=pre_t0_300s_plus_1[.]15x_worst_plus_readout_600s_within_tl_4200s_and_cap_node_0[.]9h$'
  [[ "$go" =~ $GRE ]] || { echo "REFUSED: full-go: full-go.txt is not the six-line form"; exit 8; }
  gm=${BASH_REMATCH[1]}; gj=${BASH_REMATCH[2]}; gr=${BASH_REMATCH[3]}; gt=${BASH_REMATCH[4]}; gx=${BASH_REMATCH[6]}
  [ "$gm" = "$M" ] || { echo "REFUSED: full-go: it names M=$gm, not $M"; exit 8; }
  case "/$gr/" in */../*|*/./*|*//*) echo "REFUSED: full-go: receipt= is not a plain repo path"; exit 8 ;; esac
  /usr/bin/awk -v t="$gt" -v x="$gx" 'BEGIN { exit !(300 + 1.15 * x * 3600 + 600 <= 4200 && 1.15 * x <= 0.9) }' || { echo "REFUSED: full-go: the repricing fails the gate (300 + 1.15 x $gx node-h + 600 <= 4200 s, 1.15 x $gx <= 0.9)"; exit 8; }
  pc=$("$GIT" -C "$top" show "HEAD:$gr/pass-check.txt" 2>/dev/null) || { echo "REFUSED: full-go: the receipt has no committed pass-check.txt"; exit 8; }
  [[ "$pc" =~ ^pass-check:\ ssh_rc=0\ tar_rc_lines=1\ tar_rc0=1\ fetch_said=([0-9]+)\ tar_members=([0-9]+)$ ]] && [ "${BASH_REMATCH[1]}" = "${BASH_REMATCH[2]}" ] \
    || { echo "REFUSED: full-go: the smoke fetch's pass-check did not pass"; exit 8; }
  ro=$("$GIT" -C "$top" show "HEAD:$gr/root/log-smoke/READOUT" 2>/dev/null) || { echo "REFUSED: full-go: the receipt has no log-smoke/READOUT"; exit 8; }
  [ "$ro" = 0 ] || { echo "REFUSED: full-go: the smoke's READOUT is [$ro], not 0"; exit 8; }
  dn=$("$GIT" -C "$top" show "HEAD:$gr/root/log-smoke/DONE" 2>/dev/null) || { echo "REFUSED: full-go: the receipt has no log-smoke/DONE"; exit 8; }
  [ "$dn" = "{\"mode\": \"smoke\", \"tasks\": 16, \"ended\": 16, \"rc\": 0, \"job\": \"$gj\"}" ] || { echo "REFUSED: full-go: the smoke's DONE is not job $gj's 16 of 16 tasks ended, rc 0"; exit 8; }
  for s in STOP FAILED; do
    ! "$GIT" -C "$top" cat-file -e "HEAD:$gr/root/log-smoke/$s" 2> /dev/null || { echo "REFUSED: full-go: the smoke left log-smoke/$s"; exit 8; }
  done
  ls=$("$GIT" -C "$top" ls-tree -r --name-only HEAD -- "$gr/root/log-smoke/") || { echo "REFUSED: full-go: git ls-tree of the receipt"; exit 8; }
  # The same rules as reprice_t0_full.py: no STOP or FAILED anywhere under log-smoke/, no node directory but node-0 and
  # node-1, and the smoke's 16 rows each have a .start and an .end directly in them.
  p="$gr/root/log-smoke/"
  ns=$(printf '%s\n' "$ls" | /usr/bin/awk -v p="$p" 'index($0, p) == 1 { r = substr($0, length(p) + 1); if (r ~ /(^|\/)(STOP|FAILED)$/ || (r ~ /^node-/ && r !~ /^node-[01]\//)) print }') \
    || { echo "REFUSED: full-go: awk"; exit 8; }
  [ -z "$ns" ] || { echo "REFUSED: full-go: the smoke left a STOP, a FAILED or a node directory other than node-0/node-1: ${ns:0:200}"; exit 8; }
  nst=$(printf '%s\n' "$ls" | /usr/bin/awk -v p="$p" 'index($0, p) == 1 { r = substr($0, length(p) + 1); if (r ~ /^node-[01]\/[^\/]+\.start$/) s++; if (r ~ /^node-[01]\/[^\/]+\.end$/) e++ } END { print s + 0 " " e + 0 }') \
    || { echo "REFUSED: full-go: awk"; exit 8; }
  [ "$nst" = "16 16" ] || { echo "REFUSED: full-go: the receipt has [$nst] .start/.end stamps under node-0/node-1, not 16 16"; exit 8; }
  # The prices come from reprice_t0_full.py: its committed record reprice-<job>.txt (beside full-go.txt) passed the
  # gate and names full-go.txt's blob, so a full-go.txt the tool did not write for this job is refused.
  rrel="${gorel%full-go.txt}reprice-$gj.txt"
  rec=$("$GIT" -C "$top" show "HEAD:$rrel" 2> /dev/null) || { echo "REFUSED: full-go: no committed reprice-$gj.txt beside full-go.txt"; exit 8; }
  gb=$("$GIT" -C "$top" rev-parse "HEAD:$gorel") || { echo "REFUSED: full-go: git rev-parse of full-go.txt"; exit 8; }
  [[ "$rec" == *$'\n "full_go_blob": "'"$gb"$'",\n'* && "$rec" == *$'\n  "pass": true,\n  "rule": "DIR-RULING-T0-FULL-SHAPE-1218",\n'* && "$rec" == *$'\n "schema": "fs4-t0-reprice/2",\n'* \
     && "$rec" == *$'\n "receipt": "'"$gr"$'",\n'* && "$rec" == *$'\n "smoke_job": "'"$gj"$'",\n'* ]] \
    || { echo "REFUSED: full-go: reprice-$gj.txt is not the passing record of this full-go.txt (blob $gb)"; exit 8; }
  "$GIT" -C "$top" cat-file -e "HEAD:$gr/root/fs4_t0_smoke_$gj.out.txt" 2> /dev/null || { echo "REFUSED: full-go: the receipt has no fs4_t0_smoke_$gj.out.txt"; exit 8; }
  echo "full-go: M, smoke job $gj (readout 0, 16 of 16 ended), worst lane $gx node-h: 300 + 1.15 x worst + 600 <= 4200 s and 1.15 x worst <= 0.9 (expected lanes $gt node-h)"
fi
GATES="gates passed: launcher $GOSHA, mode $MODE, script $PIN, token $TOKEN, window to $lb, $power, cert ${left}s"
echo "$GATES"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/$MODE${KIND:+-$KIND}-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf '%s\n' "$GATES" > "$OUT/preflight.txt"
printf '%s %s %s\n' "$X" "$HOST_L" "$RCMD" > "$OUT/remote-commands.txt"
printf '%s  %s (sent as its verified snapshot)\n' "$PIN" "$SCRIPT" > "$OUT/script-sha256.txt"
printf '%s\n' "$l" > "$OUT/launcher-sha256.txt"
echo "token $TOKEN launch_by_utc $lb families $fams" > "$OUT/window.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
step() {   # step <x> <host> <remote command> <script> <local wall s>
  local x=$1 host=$2 rcmd=$3 script=$4 wall=$5 rc lft so=$1.out.txt
  [ "$x" = fetch ] && so=fetch.out   # the tar: .gitignore's *.out keeps it out of a commit
  lft=$(certleft)
  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( wall + 300 )) ]; }; then
    echo 4 > "$OUT/$x-rc.txt"; echo "cert $lft s < $(( wall + 300 ))" > "$OUT/$x-stop.txt"; echo "STOP before step $x: cert ${lft}s"; return 4
  fi
  echo "$x start $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
  $CAFF "$PERL" -e 'alarm shift; exec @ARGV or exit 127' "$wall" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \
    -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR \
    -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o StdinNull=no -o SessionType=default \
    -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$host" "$rcmd" \
    < "$script" > "$OUT/$so" 2> "$OUT/$x.err.txt"
  rc=$?
  echo "$rc" > "$OUT/$x-rc.txt"
  echo "$x end $(date -u +%FT%TZ) rc=$rc" >> "$OUT/utc.txt"
  echo "step $x ssh_rc=$rc (output not shown: commit OUT first)"
  return "$rc"
}
step "$X" "$HOST_L" "$RCMD" "$SNAP" "$WALL"; rc=$?
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
[ "$MODE" = fetch ] || exit "$rc"
# The fetch's pass check (FETCH-PLAN-full.txt): ssh rc 0; fetch.err.txt holds exactly one tar_rc= line and it is tar_rc=0;
# its single "== fetch N files" count equals the tar's member count. Then every member must be a regular file on the
# fixed list's names (no link, no absolute or .. path) before root/ is unpacked. Counts and names only: nothing is read.
nl=$(/usr/bin/grep -c '^tar_rc=' "$OUT/fetch.err.txt"); t0=$(/usr/bin/grep -cx 'tar_rc=0' "$OUT/fetch.err.txt")
said=$(/usr/bin/sed -n 's/^== fetch \([0-9][0-9]*\) files$/\1/p' "$OUT/fetch.err.txt")
tar -tf "$OUT/fetch.out" > "$OUT/tar-list.txt" 2> /dev/null; trc=$?
nm=$(/usr/bin/awk 'END { print NR }' "$OUT/tar-list.txt")
echo "pass-check: ssh_rc=$rc tar_rc_lines=$nl tar_rc0=$t0 fetch_said=$said tar_members=$nm" > "$OUT/pass-check.txt"
{ [ "$rc" = 0 ] && [ "$trc" = 0 ] && [ "$nl" = 1 ] && [ "$t0" = 1 ] && [[ "$said" =~ ^[0-9]+$ ]] && [ "$said" = "$nm" ] && [ "$nm" -gt 0 ]; } \
  || { echo "FETCH-FAIL: $(cat "$OUT/pass-check.txt") (tar -t rc $trc)"; exit 9; }
MRE="^(log-$KIND/[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)?|read/fs4-(manifest|readout)-$KIND[.]json|fs4_t0_${KIND}_$JOB[.]out)$"
while IFS= read -r mb; do
  [[ "$mb" =~ $MRE ]] && case "/$mb/" in */../*|*/./*) false ;; *) true ;; esac || { echo "FETCH-FAIL: tar member [$mb] is not on the fixed list"; exit 9; }
done < "$OUT/tar-list.txt"
ty=$(tar -tvf "$OUT/fetch.out" 2> /dev/null | /usr/bin/cut -c1 | /usr/bin/sort -u) || { echo "FETCH-FAIL: tar -tv"; exit 9; }
[ "$ty" = - ] || { echo "FETCH-FAIL: a tar member is not a regular file (types [$ty])"; exit 9; }
s=$(shasum -a 256 "$OUT/fetch.out") || { echo "FETCH-FAIL: cannot hash the tar"; exit 9; }
echo "${s%% *}  fetch.out (the tar; not committed)" > "$OUT/FETCH-SHA256.txt"
mkdir "$OUT/root" && tar -xf "$OUT/fetch.out" -C "$OUT/root" || { echo "FETCH-FAIL: unpack"; exit 9; }
: > "$OUT/root-renames.txt"
while IFS= read -r mb; do   # .gitignore drops *.out, *.err and *.log: give each such member a name git carries
  case "$mb" in
    *.out|*.err|*.log)
      [ ! -e "$OUT/root/$mb.txt" ] && [ ! -L "$OUT/root/$mb.txt" ] || { echo "FETCH-FAIL: root/$mb.txt exists"; exit 9; }
      mv -- "$OUT/root/$mb" "$OUT/root/$mb.txt" || { echo "FETCH-FAIL: rename root/$mb"; exit 9; }
      printf '%s -> %s.txt\n' "$mb" "$mb" >> "$OUT/root-renames.txt" ;;
  esac
done < "$OUT/tar-list.txt"
echo "FETCH-PASS: $nm files; the tar's sha256 ${s%% *}; root/ unpacked (commit OUT, without fetch.out, before reading it)"
exit 0
