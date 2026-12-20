#!/bin/bash
# The class verification's laptop launcher (verify-arrays-20261211): ONE attached connect to saul per call. A copy of
# arrays-a's connect_arrays_a.sh whose gates, snapshot and step are carried unchanged; only the modes, the scripts sent
# and their pins, the OUT root and the blinding scan's rows differ (the committed connect-vs-arrays-a.diff is the whole
# difference). CLASS-GENERIC (the director, 2026-12-11): the class is an argument, never a copy of this file.
#   connect_verify.sh <sha256 of this file named in the GO> <cov2d window token> verify <M'> <class> <PW name> [--check-only]
#   connect_verify.sh <sha256 of this file named in the GO> <cov2d window token> fetch  <PW name> <VDIR name> [--check-only]
#   connect_verify.sh <sha256 of this file named in the GO> <cov2d window token> second-reader <M'> <class> <PW name>
#     <earlier VDIR name> <manifest sha256> <table file name> <table sha256> [--check-only]   (login_verify.sh's
#     second-reader mode: one GPU debug job running the §7 second reader on a verified class into a NEW verify-<UTC>/)
#   connect_verify.sh <sha256 of this file named in the GO> <cov2d window token> ll5d-rerun <M'> <PW name> <plan sha256>
#     [--check-only]   (login_verify.sh's ll5d-rerun mode: one GPU debug job giving the LL5D rerun set's class verdict
#     into a NEW verify-<UTC>/ of an ensemble-ll5d-rerun-<UTC> PW)
#   connect_verify.sh <sha256 of this file named in the GO> <cov2d window token> latredump <M'> [--check-only]
#     (login_verify.sh's latredump mode: one GPU debug job verifying the laterals class from §8 run 3's PW
#     ensemble-latredump-20261210b into a NEW verify-<UTC>/ of it)
#   connect_verify.sh <sha256 of this file named in the GO> <cov2d window token> f0 <M'> <PW name> <gate dir>
#     <gate sha256> [--check-only]   (login_verify.sh's f0 mode: one GPU debug job giving the scoped F0 rows 1-4 verdict
#     into a NEW verify-<UTC>/ of an eav139-f0-submit-<UTC> PW; DIR-RULING-F0-VERDICT-SCOPE-1219)
# verify sends login_verify.sh as `bash -s <M'> verify <class> <PW name>` (one GPU debug job verifying that production
# PW into a NEW <PW>/verify-<UTC>/); fetch sends fetch_verify.sh as `bash -s fetch <PW name> <VDIR name>` (read-only).
# Each script goes on stdin as the private snapshot whose bytes were hashed against its pin; nothing else is sent. ssh
# runs with NO config file (-F /dev/null). Runs only on the director's GO for THIS file's sha and that mode (and its
# M', class and PW), inside cov2d's held window.
# BLINDING (the director's binding rule, 2026-12-08): before a verify connects, every file the login snapshot binds
# (all its bound.sha256 rows) is hashed against its bound digest in this checkout and scanned,
# with the snapshot itself, for a ".tape" path component (quoted with " or ', or bare); a hit, a digest mismatch, no bound rows, or a scan that
# cannot run refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (stdout), s.err, s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. The OUT is committed before it is read.
set -u
set -o noclobber
export LC_ALL=C   # D02: the gate regexes' ranges ([0-9], [a-z], [A-Za-z]) must be byte ranges; under a UTF-8
                  # locale bash's [0-9] admits Arabic-Indic digits and [a-z] admits e-acute (fleet, glibc en_US)
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SELF=$HERE/$(basename "$0")
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
PMSET=pmset
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
KEY=/Users/josephbailey/.ssh/nersc
NUSER=josephrb
OUTROOT=/Users/josephbailey/ibu-chi-data/verify-arrays
CAFF="/usr/bin/caffeinate -is"
PERL=/usr/bin/perl
STAT=/usr/bin/stat
SNAPROOT=/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/ens-snap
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
SL=$HERE/login_verify.sh
SF=$HERE/fetch_verify.sh
SL_SHA=ccc01575726c50327378ca45c302f6472284e6ac29f5f5fbd1a67fba9b654293
SF_SHA=e37ffa867ee66b2ef9e8d176547d6da16f6a72126351f9613c86450bd36c01e3
GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}
PS=/pscratch/sd/j/josephrb
case "$MODE" in
  verify) [ "$#" -eq 6 ] || { [ "$#" -eq 7 ] && [ "$7" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> verify <M'> <class> <PW name> [--check-only]"; exit 2; }
          M=$4; CLS=$5; PWN=$6; FLAG=${7:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M' is not 40 hex"; exit 2; }
          [[ "$CLS" =~ ^[A-Za-z][A-Za-z0-9_]*$ ]] || { echo "REFUSED: the class is not a plain name"; exit 2; }
          [[ "$PWN" =~ ^ensemble-arraysa-$CLS-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production arrays-a PW of class $CLS"; exit 2; }
          RCMD="exec timeout -k 150 1500 nice -n 19 bash -s $M verify $CLS $PWN" ;;
  second-reader)
          [ "$#" -eq 10 ] || { [ "$#" -eq 11 ] && [ "${11}" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> second-reader <M'> <class> <PW name> <earlier VDIR> <manifest sha256> <table> <table sha256> [--check-only]"; exit 2; }
          M=$4; CLS=$5; PWN=$6; MV=$7; MSHA=$8; TN=$9; TSHA=${10}; FLAG=${11:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M' is not 40 hex"; exit 2; }
          [[ "$CLS" =~ ^[A-Za-z][A-Za-z0-9_]*$ ]] || { echo "REFUSED: the class is not a plain name"; exit 2; }
          [[ "$PWN" =~ ^ensemble-arraysa-$CLS-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production arrays-a PW of class $CLS"; exit 2; }
          [[ "$MV" =~ ^verify-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: the earlier VDIR is not a verify-<UTC> name"; exit 2; }
          [[ "$MSHA" =~ ^[0-9a-f]{64}$ && "$TSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: a pinned sha256 is not 64 hex"; exit 2; }
          [[ "$TN" =~ ^[A-Za-z0-9_.-]+\.table\.npz$ ]] || { echo "REFUSED: the table is not a <name>.table.npz file name"; exit 2; }
          RCMD="exec timeout -k 150 1500 nice -n 19 bash -s $M second-reader $CLS $PWN $MV $MSHA $TN $TSHA" ;;
  ll5d-rerun)
          [ "$#" -eq 6 ] || { [ "$#" -eq 7 ] && [ "$7" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> ll5d-rerun <M'> <PW name> <plan sha256> [--check-only]"; exit 2; }
          M=$4; PWN=$5; PSHA=$6; FLAG=${7:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M' is not 40 hex"; exit 2; }
          [[ "$PWN" =~ ^ensemble-ll5d-rerun-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production LL5D rerun PW"; exit 2; }
          [[ "$PSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the plan sha256 is not 64 hex"; exit 2; }
          RCMD="exec timeout -k 150 1500 nice -n 19 bash -s $M ll5d-rerun rerun $PWN $PSHA" ;;
  latredump)
          [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> latredump <M'> [--check-only]"; exit 2; }
          M=$4; CLS=laterals; PWN=ensemble-latredump-20261210b; FLAG=${5:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M' is not 40 hex"; exit 2; }
          RCMD="exec timeout -k 150 1500 nice -n 19 bash -s $M latredump $CLS $PWN" ;;
  f0)     [ "$#" -eq 7 ] || { [ "$#" -eq 8 ] && [ "$8" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> f0 <M'> <PW name> <gate dir> <gate sha256> [--check-only]"; exit 2; }
          M=$4; PWN=$5; GD=$6; GSHA=$7; FLAG=${8:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M' is not 40 hex"; exit 2; }
          [[ "$PWN" =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production F0 submit PW"; exit 2; }
          [[ "$GD" =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]] || { echo "REFUSED: the gate dir is not a preverdict-run-<YYYYMMDD>[-<a-z>] name"; exit 2; }
          [[ "$GSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the gate sha256 is not 64 hex"; exit 2; }
          RCMD="exec timeout -k 150 1500 nice -n 19 bash -s $M f0 f0 $PWN $GD $GSHA" ;;
  fetch)  [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> fetch <PW name> <VDIR name> [--check-only]"; exit 2; }
          PWN=$4; VDN=$5; FLAG=${6:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200
          [[ "$PWN" =~ ^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*|ll5d-rerun)-[0-9]{8}T[0-9]{6}Z$ || "$PWN" = ensemble-latredump-20261210b || "$PWN" =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a production arrays-a, LL5D rerun, run-3 latredump or F0 submit PW name"; exit 2; }
          [[ "$VDN" =~ ^verify-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a verify-<UTC> name"; exit 2; }
          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch $PWN $VDN" ;;
  *) echo "REFUSED: usage: <sha> <token> verify <M'> <class> <PW name> | second-reader <M'> <class> <PW name> <earlier VDIR> <manifest sha256> <table> <table sha256> | ll5d-rerun <M'> <PW name> <plan sha256> | latredump <M'> | f0 <M'> <PW name> <gate dir> <gate sha256> | fetch <PW name> <VDIR name> [--check-only]"; exit 2 ;;
esac
[ -z "${ENS_DRY_RUN+x}" ] || { echo "REFUSED: ENS_DRY_RUN is set in the launcher's environment (this class has no dry run)"; exit 2; }
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }
[ "${l%% *}" = "$GOSHA" ] || { echo "REFUSED: the launcher is ${l%% *}, not the GO's $GOSHA"; exit 3; }
SNAPDIR=
trap '[ -n "$SNAPDIR" ] && { rm -f -- "$SNAPDIR/s.sh"; rmdir -- "$SNAPDIR"; }' EXIT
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
SNAPDIR=$(/usr/bin/mktemp -d "$SNAPROOT/ens.XXXXXX") || { SNAPDIR=; echo "REFUSED: mktemp -d"; exit 3; }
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
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac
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
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
# The cert gate reads CERT by path; ssh opens it later (codex MAJOR 2). A renewal in between can only put Joseph's
# own newer sshproxy cert there: accepted and documented; the lane never handles his credentials.
certleft() {   # seconds left on CERT, or -1: every command it reads must succeed (#1916 read 1, MAJOR 4)
  local out end e now
  out=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null) || { echo -1; return; }
  end=$(sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p' <<< "$out") || { echo -1; return; }
  [[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo -1; return; }
  e=$(pf_epoch "$end") && now=$(date -u +%s) || { echo -1; return; }
  [[ "$e" =~ ^[0-9]+$ && "$now" =~ ^[0-9]+$ ]] || { echo -1; return; }
  echo $(( e - now ))
}
left=$(certleft)
[[ "$left" =~ ^-?[0-9]+$ ]] && [ "$left" -ge $(( WALL + 900 )) ] || { echo "REFUSED: the NERSC cert has $left s left, under $(( WALL + 900 ))"; exit 4; }
TAPE_RE="(^|[/\"'[:space:]=])[.]tape([/\"'[:space:]]|\$)"   # arrays-a's, plus single quotes (verify read 1)
if [ "$MODE" != fetch ]; then
  ROOT=$(cd "$REPOROOT" && pwd -P) || { echo "REFUSED: blinding: no repo root $REPOROOT"; exit 6; }
  rows=$(/usr/bin/awk '/^cat > .*bound[.]sha256.* <<.SUMS.$/ {on=1; next} /^SUMS$/ {on=0}
                       on && NF == 2' "$SNAP") || { echo "REFUSED: blinding: awk failed"; exit 6; }
  [ -n "$rows" ] || { echo "REFUSED: blinding: the login snapshot binds no files"; exit 6; }
  nt=0
  while read -r want rel; do
    s=$(shasum -a 256 "$ROOT/$rel") || { echo "REFUSED: blinding: cannot hash $rel"; exit 6; }
    [ "${s%% *}" = "$want" ] || { echo "REFUSED: blinding: $rel is ${s%% *}, not the bound $want"; exit 6; }
    hit=$(/usr/bin/grep -nE "$TAPE_RE" "$ROOT/$rel"); rc=$?
    [ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel names a .tape path or cannot be scanned (grep rc $rc): ${hit:0:300}"; exit 6; }
    nt=$((nt + 1))
  done <<< "$rows"
  hit=$(/usr/bin/grep -nE "$TAPE_RE" "$SNAP"); rc=$?
  [ "$rc" -eq 1 ] || { echo "REFUSED: blinding: the login snapshot names a .tape path or cannot be scanned (grep rc $rc): ${hit:0:300}"; exit 6; }
  echo "blinding: $nt bound files and the login snapshot name no .tape path"
fi
echo "gates passed: launcher $GOSHA, mode $MODE, script $PIN, token $TOKEN, AC, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/$MODE-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf 's %s %s\n' "$HOST_L" "$RCMD" > "$OUT/remote-commands.txt"
printf '%s  %s (sent as its verified snapshot)\n' "$PIN" "$SCRIPT" > "$OUT/script-sha256.txt"
printf '%s\n' "$l" > "$OUT/launcher-sha256.txt"
echo "token $TOKEN" > "$OUT/window.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
step() {   # step <x> <host> <remote command> <script> <local wall s>
  local x=$1 host=$2 rcmd=$3 script=$4 wall=$5 rc lft
  lft=$(certleft)
  if ! [[ "$lft" =~ ^-?[0-9]+$ ]] || [ "$lft" -lt $(( wall + 300 )) ]; then
    echo 4 > "$OUT/$x-rc.txt"; echo "cert $lft s < $(( wall + 300 ))" > "$OUT/$x-stop.txt"; echo "STOP before step $x: cert ${lft}s"; return 4
  fi
  echo "$x start $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
  $CAFF "$PERL" -e 'alarm shift; exec @ARGV or exit 127' "$wall" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \
    -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR \
    -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o StdinNull=no -o SessionType=default \
    -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$host" "$rcmd" \
    < "$script" > "$OUT/$x.out" 2> "$OUT/$x.err"
  rc=$?
  echo "$rc" > "$OUT/$x-rc.txt"
  echo "$x end $(date -u +%FT%TZ) rc=$rc" >> "$OUT/utc.txt"
  echo "step $x ssh_rc=$rc (output not shown: commit OUT first)"
  return "$rc"
}
step s "$HOST_L" "$RCMD" "$SNAP" "$WALL" || exit $?
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
exit 0
