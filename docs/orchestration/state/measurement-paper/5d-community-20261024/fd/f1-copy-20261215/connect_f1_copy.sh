#!/bin/bash
# CFS copy of the 9 F1 GENIE v3 inputs (f1-copy-20261215; DIR-ACCEPT-F1-SURVIVAL-20261215 and the F1 copy design accepted
# 2026-12-15). LR's connect_gen5d_refs.sh (../../../v2-20261130/gen5d-refs-cfs-20261215/, PR #2211) with new names, the
# F1CFS token families and a 3000 s remote timeout (1.21 GB, not 119 kB). ONE attached connect to saul per call that
# pipes f1_copy.py to root_6_28's python3 (`nice -n 19`, under `env -i`, `-I -B -S`).
# GENERATED pins: make_f1_copy.py fills SCRIPT_SHA here, then renders the fleet power predicate and the portability
# block (fleet-power/render_power.py); its --check catches drift.
#   connect_f1_copy.sh <sha256 of this file named in the GO> <cov2d token> copy|verify [--check-only]
# Two modes, each its own GO naming this file's sha and the mode, in its own cov2d window; nothing chains. copy makes the
# NEW directory DEST and copies the 9 (DEST must not exist); verify, after copy is DONE and its OUT committed, re-reads
# every final from CFS against its record and the pin and writes nothing.
# Gates, all before any connect, in order: usage (exit 2); the cov2d token of THIS mode's family (exit 2); this file's
# sha256 is the GO's (exit 3); the script goes on stdin as a private snapshot hashed against its pin (exit 3); power (the
# fleet power predicate on Linux; AC or battery >= 25% on Darwin, exit 3); the held cov2d window: exactly one 7-line
# block (guard rev 13) whose first line names TOKEN, launch_by_utc still ahead, and families= exactly "-" (this
# submits nothing) (exit 3); the NERSC cert, by the launchers' one automated form (ssh-keygen -L inside certleft;
# DIR-RULING-CERT-GATE-ONE-FORM-20261214) (exit 4); the snapshot names no .tape path (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets preflight.txt (the gates line), copy.jsonl (stdout), s.err.txt, s-rc.txt,
# script-sha256.txt, launcher-sha256.txt, remote-commands.txt, window.txt, utc.txt. The OUT is committed before it is
# read. The cert path is never printed or written. No CFS path is named here: the script holds DEST.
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
OUTROOT=/Users/josephbailey/f1-copy-cfs
CAFF="/usr/bin/caffeinate -is"
PERL=/usr/bin/perl
STAT=/usr/bin/stat
SNAPROOT=/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/f1copy-snap
HOST_L=saul.nersc.gov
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
SCRIPT=$HERE/f1_copy.py
SCRIPT_SHA=e1066e283a8e760b0da357472b5662a46730fc2beefccd700bae5725220918c8
GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}
[ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> copy|verify [--check-only]"; exit 2; }
FLAG=${4:-}
case "$MODE" in
  copy) FAM=COPY ;;
  verify) FAM=VERIFY ;;
  *) echo "REFUSED: usage: <sha> <token> copy|verify [--check-only]"; exit 2 ;;
esac
WALL=3300; X=s
RCMD="exec timeout -k 10 3000 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 -I -B -S - $MODE"
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
# one token family per mode; a token of the other mode's family is refused here
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
t=${TOKEN:10}   # after the 10-character ack prefix the line above checked: this mode's family and one UTC stamp
[[ $t =~ ^F1CFS${FAM}-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: the token is not of this mode's family F1CFS${FAM}"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }
[ "${l%% *}" = "$GOSHA" ] || { echo "REFUSED: the launcher is ${l%% *}, not the GO's $GOSHA"; exit 3; }
SNAPDIR=
trap '[ -n "$SNAPDIR" ] && { rm -f -- "$SNAPDIR/s.py"; rmdir -- "$SNAPDIR"; }' EXIT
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
SNAPDIR=$(/usr/bin/mktemp -d "$SNAPROOT/f1copy.XXXXXX") || { SNAPDIR=; echo "REFUSED: mktemp -d"; exit 3; }
SNAP=$SNAPDIR/s.py
cat -- "$SCRIPT" > "$SNAP" || { echo "REFUSED: cannot copy $SCRIPT"; exit 3; }
s=$(shasum -a 256 "$SNAP") || { echo "REFUSED: cannot hash the snapshot of $SCRIPT"; exit 3; }
[ "${s%% *}" = "$SCRIPT_SHA" ] || { echo "REFUSED: $SCRIPT is ${s%% *}, not the pinned $SCRIPT_SHA"; exit 3; }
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
# block whose FIRST line is exactly the token line for TOKEN (a pending block names a PENDING- token: never a match), with the 7
# lines token= lane= issued_utc= launch_by_utc= reserve= fence= families= in that order (a 6-line block is a rev-11/12
# window: refused), launch_by_utc still ahead of the clock, and families= exactly "-": this copy submits nothing.
# Single use is the guard's ledger's rule; this file cannot read the ledger.
[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || { echo "REFUSED: no held cov2d window with token $TOKEN (no lock file)"; exit 3; }
blk=$(/usr/bin/awk -v t="token=$TOKEN" 'BEGIN { RS = ""; FS = "\n" } $1 == t { n++; b = $0 } END { if (n != 1) exit 1; print b }' "$LOCK") \
  || { echo "REFUSED: no held cov2d window with token $TOKEN (not exactly one block)"; exit 3; }
LRE=$'^[^\n]+\nlane=[^\n]*\nissued_utc=[^\n]*\nlaunch_by_utc=([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)\nreserve=[^\n]*\nfence=[^\n]*\nfamilies=(-|[a-z0-9_]+(,[a-z0-9_]+)*)$'
[[ "$blk" =~ $LRE ]] || { echo "REFUSED: the window block for $TOKEN is not the 7-line rev-13 form"; exit 3; }
lb=${BASH_REMATCH[1]}; fams=${BASH_REMATCH[2]}
# a real UTC time: parsed, then formatted back to the same string (an impossible date such as 2099-99-99 refuses)
LBE=$(pf_epoch "${lb%Z}" 2>/dev/null) && [[ $LBE =~ ^[0-9]+$ ]] || { echo "REFUSED: the window's launch_by_utc $lb is not a real UTC time"; exit 3; }
back=$(date -u -d "@$LBE" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date -u -r "$LBE" +%Y-%m-%dT%H:%M:%SZ 2>/dev/null) || back=
[ "$back" = "$lb" ] || { echo "REFUSED: the window's launch_by_utc $lb is not a real UTC time"; exit 3; }
now=$(date -u +%s) && [[ $now =~ ^[0-9]+$ ]] || { echo "REFUSED: date"; exit 3; }
[ "$LBE" -gt "$now" ] || { echo "REFUSED: the window's launch_by_utc $lb is not ahead of now"; exit 3; }
[ "$fams" = - ] || { echo "REFUSED: this copy submits nothing, so the window's families must be '-', not $fams"; exit 3; }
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
TAPE_RE='(^|[^A-Za-z0-9_.-])[.]tape([^A-Za-z0-9_.-]|$)'   # any non-name character bounds the component
hit=$(/usr/bin/grep -nE "$TAPE_RE" "$SNAP"); rc=$?
[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: the script snapshot names a .tape path or cannot be scanned (grep rc $rc): ${hit:0:300}"; exit 6; }
GATES="gates passed: launcher $GOSHA, mode $MODE, script $SCRIPT_SHA, token $TOKEN, window to $lb, $power, cert ${left}s"
echo "$GATES"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ) && [[ $TS =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: date"; exit 3; }
OUT=$OUTROOT/$MODE-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
# every receipt is written before the connect, or the launch refuses (a blank timestamp too)
st=$(date -u +%FT%TZ) && [ -n "$st" ] || { echo "REFUSED: date"; exit 3; }
{ printf '%s\n' "$GATES" > "$OUT/preflight.txt" \
  && printf '%s %s %s\n' "$X" "$HOST_L" "$RCMD" > "$OUT/remote-commands.txt" \
  && printf '%s  %s (sent as its verified snapshot)\n' "$SCRIPT_SHA" "$SCRIPT" > "$OUT/script-sha256.txt" \
  && printf '%s\n' "$l" > "$OUT/launcher-sha256.txt" \
  && echo "token $TOKEN launch_by_utc $lb families $fams" > "$OUT/window.txt" \
  && echo "start $st" > "$OUT/utc.txt"; } || { echo "REFUSED: could not write the receipts in $OUT"; exit 3; }
step() {   # step <x> <host> <remote command> <script> <local wall s>
  local x=$1 host=$2 rcmd=$3 script=$4 wall=$5 rc lft t te
  t=$(date -u +%FT%TZ) && [ -n "$t" ] && echo "$x gates $t" >> "$OUT/utc.txt" || { echo "STOP before step $x: cannot write $OUT/utc.txt"; return 3; }
  lft=$(certleft)
  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( wall + 300 )) ]; }; then
    echo 4 > "$OUT/$x-rc.txt"; echo "cert $lft s < $(( wall + 300 ))" > "$OUT/$x-stop.txt"; echo "STOP before step $x: cert ${lft}s"; return 4
  fi
  nw=$(date -u +%s) || nw=
  if ! { [[ $nw =~ ^[0-9]+$ ]] && [ "$nw" -lt "$LBE" ]; }; then   # the window, again: the last command before the connect
    echo 3 > "$OUT/$x-rc.txt"; echo "launch_by_utc $lb passed" > "$OUT/$x-stop.txt"; echo "STOP before step $x: the window's launch_by_utc $lb passed"; return 3
  fi
  $CAFF "$PERL" -e 'alarm shift; exec @ARGV or exit 127' "$wall" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \
    -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR \
    -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o StdinNull=no -o SessionType=default \
    -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$host" "$rcmd" \
    < "$script" > "$OUT/copy.jsonl" 2> "$OUT/$x.err.txt"
  rc=$?
  { te=$(date -u +%FT%TZ) && [ -n "$te" ] && echo "$rc" > "$OUT/$x-rc.txt" && echo "$x end $te rc=$rc" >> "$OUT/utc.txt"; } \
    || { echo "step $x ssh_rc=$rc, but its receipt could not be written"; [ "$rc" -ne 0 ] || rc=3; }
  echo "step $x ssh_rc=$rc (output not shown: commit OUT first)"
  return "$rc"
}
step "$X" "$HOST_L" "$RCMD" "$SNAP" "$WALL"; rc=$?
{ te=$(date -u +%FT%TZ) && [ -n "$te" ] && echo "end $te" >> "$OUT/utc.txt"; } || { echo "the end receipt could not be written"; [ "$rc" -ne 0 ] || rc=3; }
exit "$rc"
