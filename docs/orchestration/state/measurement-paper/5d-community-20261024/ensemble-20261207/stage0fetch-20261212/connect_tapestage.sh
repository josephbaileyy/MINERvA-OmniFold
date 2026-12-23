#!/bin/bash
# The stage0fetch package's laptop launcher: ONE attached connect to saul per call. Cloned from
# tapestage-20261212/connect_tapestage.sh (its gates, snapshot and step unchanged): names, the OUT root and the
# blinding scan's table directory differ; there is one submit mode; and fetch adds the send step.
#   connect_tapestage.sh <sha256 of this file named in the GO> <cov2d window token> submit <M> [--check-only]
#   connect_tapestage.sh <sha256 of this file named in the GO> <cov2d window token> fetch [--check-only]
# submit sends login_tapestage.sh as `bash -s <M> submit` (the deploy at M, the quota gate, ONE held xfer job,
# released after its record is read back). fetch makes two steps in one call: s sends fetch_tapestage.sh as
# `bash -s fetch` (read-only: logs, RECEIPT.json, SHA256SUMS, sacct, a manifest; no npz); t sends send_stage0.sh as
# `bash -s send`, whose stdout (one tar stream) goes straight into the pinned snapshot of recv_stage0.py, which writes
# the files into DEST_S0 and DEST_A3 (both must be empty, checked before the connect) and checks each against the
# pinned table (TABLE_SPEC, hashed here before the connect). Before a submit connects, M must be a commit and every
# bound row of the login snapshot must be M's blob in this checkout (exit 7). The cert gate passes only a whole number
# of at most 9 digits that is enough (exit 4). Power: AC, or battery at 25% or more (exit 3). Each script goes on
# stdin as the private snapshot whose bytes were hashed against its pin; nothing else is sent. ssh runs with NO config
# file (-F /dev/null). Runs only on the director's GO for THIS file's sha and that mode and M, inside cov2d's held
# window (FAMILIES enss0_fetch).
# BLINDING (the director's binding rule, 2026-12-08): nothing here may read under the staged root's .tape. Before a
# submit connects, the bound table (bound rows under stage0fetch-20261212/tables/) is hashed against its bound digest in
# this checkout and scanned, with the login snapshot, for a ".tape" path component; a hit, a mismatch, no bound table
# row, or a scan that cannot run refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (stdout), s.err, s-rc.txt, script-sha256.txt, launcher-sha256.txt (fetch also:
# t.err, t-rc.txt, r.out, r.err, r-rc.txt, recv.json, remote-RECEIPT.json, remote-SHA256SUMS),
# remote-commands.txt, window.txt, utc.txt. The OUT is committed before it is read.
# RUN 2 (the director, 2026-12-12): modes submit2 and fetch2 do the same for groups rpd and rb. submit2 sends the
# login as `bash -s <M> submit2` and checks the login's ONE bound block (both tables); fetch2 sends `bash -s fetch2`, then
# `... bash -s send2` into the receiver with TABLE_SPEC2 and DEST_RPD, DEST_RB. Each mode reads only its own run's
# bound block. The OUT is $OUTROOT/<mode>-<UTC>/ as above.
#   connect_tapestage.sh <sha256 of this file named in the GO> <cov2d window token> submit2 <M> [--check-only]
#   connect_tapestage.sh <sha256 of this file named in the GO> <cov2d window token> fetch2 [--check-only]
# RUN 3 (the director, 2026-12-13): modes submit3 and fetch3 do the same for ONE group, g5 (the five gen5d npz on
# pscratch; TABLE_SPEC3, DEST_G5, send3); modes submit3h and fetch3h for its fallback, ONE group g5h (the same files
# from the A9 HPSS tar; only after the 12-18 purge; TABLE_SPEC3H, DEST_G5H, send3h).
#   connect_tapestage.sh <sha256 of this file named in the GO> <cov2d window token> submit3|submit3h <M> [--check-only]
#   connect_tapestage.sh <sha256 of this file named in the GO> <cov2d window token> fetch3|fetch3h [--check-only]
# RUN 4 (the director, 2026-12-21, KI-113 item 5): modes submit4 and fetch4 for groups e5b (36 members of the 5B Stage 0
# HPSS tar) and elat (the six 5B lat dumps on pscratch); TABLE_SPEC4, send4, and ONE destination for both groups,
# DEST_E (the receiver's --dest-e; its parent must be mode exactly 0700 and it must be empty, as for the others).
#   connect_tapestage.sh <sha256 of this file named in the GO> <cov2d window token> submit4 <M> [--check-only]
#   connect_tapestage.sh <sha256 of this file named in the GO> <cov2d window token> fetch4 [--check-only]
# READ 5: mode unlock removes a STALE package submit lock (a submit or its job that died); the login checks the owner's
# epoch and that no enss0_* job is unended. Only under a director GO naming this file's sha, M and the epoch:
#   connect_tapestage.sh <sha256 of this file named in the GO> <cov2d window token> unlock <M> <owner epoch> [--check-only]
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
OUTROOT=/Users/josephbailey/fs4-readout-data/ensemble-stage0fetch
GIT=/usr/bin/git
CAFF="/usr/bin/caffeinate -is"
PERL=/usr/bin/perl
STAT=/usr/bin/stat
SNAPROOT=/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/ens-snap
HOST_L=saul.nersc.gov
REPOROOT=$HERE/../../../../../../..
PY=/Users/josephbailey/miniconda3/bin/python3
DEST_S0=/Users/josephbailey/ibu-chi-data/ki113-rebuild/stage0
DEST_A3=/Users/josephbailey/ibu-chi-data/ki113-rebuild/a3
DEST_RPD=/Users/josephbailey/ibu-chi-data/ki113-rebuild/rpd
DEST_RB=/Users/josephbailey/ibu-chi-data/ki113-rebuild/rb
DEST_G5=/Users/josephbailey/fs4-readout-data/gen5d-run3/g5
DEST_G5H=/Users/josephbailey/fs4-readout-data/gen5d-run3/g5h
DEST_E=/Users/josephbailey/ibu-chi-data/ki113-rebuild/e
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
SL=$HERE/login_tapestage.sh
SF=$HERE/fetch_tapestage.sh
SS=$HERE/send_stage0.sh
SR=$HERE/recv_stage0.py
# --- PINS (written by make_tapestage.py; its --check fails on any drift)
SL_SHA=4c48f04621031be82f703c3487e61d332f0935250ffbb2b5d5ea7c0f1a5ea093
SF_SHA=bc7d9e2f7a6286a1c9470e63164d5425a41d8bc7dcf5acef5355399f443e43cb
SS_SHA=f59895b7127f3d820d985dc48d4a5b8c4381545daabeb2229d03f8bd5d84c9c5
SR_SHA=0a4bcc12c97d79f255ce6c47d17b00eefe280118f5a7f3f15be095d446381efc
TABLE_SPEC="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212/tables/stage.json:70764a1cf085004dab9fbf352bfcfa939e50075ba413ae91158ffdb0bd9efd5f"
TABLE_SPEC2="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212/tables/stage2.json:d43b165c3b639e2345d5f719f4414a94f2594e1fcb044aaa8be9e4e03e1510df"
TABLE_SPEC3="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212/tables/stage3.json:f407243323124fa2d100e13007e03fc36e03339de4e996f0116164063e2f1a7f"
TABLE_SPEC3H="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212/tables/stage3h.json:be3251750f72accc46ccd15f938f3bcc4d389d6f3d3141d072f6bafd135c08a7"
TABLE_SPEC4="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212/tables/stage4.json:c9c0cd96c451c568b4d62c3250691e2dd9dd21a6ce338f424b308f425efdf027"
# --- end PINS
GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}
case "$MODE" in
  submit|submit2|submit3|submit3h|submit4)
          [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> $MODE <M> [--check-only]"; exit 2; }
          M=$4; FLAG=${5:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800; KIND=submit
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }
          RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M $MODE" ;;
  fetch|fetch2|fetch3|fetch3h|fetch4)
          [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> $MODE [--check-only]"; exit 2; }
          FLAG=${4:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200; KIND=fetch
          RCMD="exec timeout -k 10 900 nice -n 19 bash -s $MODE" ;;
  unlock)  # read 5: remove a STALE submit lock (login_tapestage.sh's unlock mode), only under its own director GO
          [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> unlock <M> <owner epoch> [--check-only]"; exit 2; }
          M=$4; EP=$5; FLAG=${6:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=600; KIND=submit
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }
          [[ "$EP" =~ ^[0-9]{9,11}$ ]] || { echo "REFUSED: the owner epoch is not 9-11 digits"; exit 2; }
          RCMD="exec timeout -k 10 300 nice -n 19 bash -s $M unlock $EP" ;;
  *) echo "REFUSED: usage: <sha> <token> submit <M> | fetch | submit2 <M> | fetch2 | submit3 <M> | fetch3 | submit3h <M> | fetch3h | submit4 <M> | fetch4 | unlock <M> <owner epoch> [--check-only]"; exit 2 ;;
esac
BLOCK=write_bound   # the login's ONE bound block, every run (check_login_pins: no path pinned twice)
case "$MODE" in   # the run's table, its destinations and its send command
  submit|fetch) TSPEC=$TABLE_SPEC; DESTS=("$DEST_S0" "$DEST_A3"); RARGS=(--dest-s0 "$DEST_S0" --dest-a3 "$DEST_A3"); SEND=send ;;
  submit3|fetch3) TSPEC=$TABLE_SPEC3; DESTS=("$DEST_G5"); RARGS=(--dest-g5 "$DEST_G5"); SEND=send3 ;;
  submit3h|fetch3h) TSPEC=$TABLE_SPEC3H; DESTS=("$DEST_G5H"); RARGS=(--dest-g5h "$DEST_G5H"); SEND=send3h ;;
  submit4|fetch4) TSPEC=$TABLE_SPEC4; DESTS=("$DEST_E"); RARGS=(--dest-e "$DEST_E"); SEND=send4 ;;   # run 4: ONE dest
  *) TSPEC=$TABLE_SPEC2; DESTS=("$DEST_RPD" "$DEST_RB"); RARGS=(--dest-rpd "$DEST_RPD" --dest-rb "$DEST_RB"); SEND=send2 ;;
esac
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }
[ "${l%% *}" = "$GOSHA" ] || { echo "REFUSED: the launcher is ${l%% *}, not the GO's $GOSHA"; exit 3; }
SNAPDIR=
trap '[ -n "$SNAPDIR" ] && { rm -f -- "$SNAPDIR/s.sh" "$SNAPDIR/blob" "$SNAPDIR/send.sh" "$SNAPDIR/recv.py"; rmdir -- "$SNAPDIR"; }' EXIT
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
SNAPDIR=$(/usr/bin/mktemp -d "$SNAPROOT/tape.XXXXXX") || { SNAPDIR=; echo "REFUSED: mktemp -d"; exit 3; }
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
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
# The cert gate reads CERT by path; ssh opens it later (codex MAJOR 2). A renewal in between can only put Joseph's
# own newer sshproxy cert there: accepted and documented; the lane never handles his credentials.
certleft() {
  local end
  end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
  [[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo -1; return; }
  echo $(( $(pf_epoch "$end") - $(date -u +%s) ))
}
left=$(certleft)
NEED=$(( WALL + 900 ))
[ "$KIND" = fetch ] && NEED=$(( WALL + 1800 + 900 ))     # fetch: step s, then step t's 1800 s wall (codex MINOR 12)
[[ $left =~ ^[0-9]{1,9}$ ]] && [ "$left" -ge "$NEED" ] || { echo "REFUSED: the NERSC cert has $left s left, under $NEED"; exit 4; }
TAPE_RE='(^|[/"[:space:]=])[.]tape([/"[:space:]]|$)'
# the run's bound rows: the heredoc right after "<BLOCK>() {" in the login snapshot
bound_rows() { /usr/bin/awk -v want="$BLOCK() {" '$0 == want {f=1; next} f && /^cat > "[$]1" <<.SUMS.$/ {on=1; next}
                                                 on && /^SUMS$/ {on=0; f=0} on' "$SNAP"; }
if [ "$KIND" != fetch ]; then
  ROOT=$(cd "$REPOROOT" && pwd -P) || { echo "REFUSED: blinding: no repo root $REPOROOT"; exit 6; }
  all=$(bound_rows) || { echo "REFUSED: blinding: awk failed"; exit 6; }
  rows=$(printf '%s\n' "$all" | /usr/bin/awk 'index($2, "/stage0fetch-20261212/tables/")') || { echo "REFUSED: blinding: awk failed"; exit 6; }
  [ -n "$rows" ] || { echo "REFUSED: blinding: the login snapshot binds no table files"; exit 6; }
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
  echo "blinding: $nt bound table files and the login snapshot name no .tape path"
fi
if [ "$KIND" != fetch ]; then
  # REPORT-12: every bound row of the login snapshot must be M's blob, in this checkout, BEFORE any connect
  ty=$("$GIT" -C "$ROOT" cat-file -t "$M" 2>/dev/null) || { echo "REFUSED: pins: $M is not an object in $ROOT (fetch it first)"; exit 7; }
  [ "$ty" = commit ] || { echo "REFUSED: pins: $M is a $ty, not a commit"; exit 7; }
  sums=$(bound_rows) || { echo "REFUSED: pins: awk failed"; exit 7; }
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
if [ "$KIND" = fetch ]; then
  # the send step's receiver, its sender and its table: pinned snapshots and digests, and empty destinations, BEFORE
  # any connect
  snapcheck "$SS" "$SNAPDIR/send.sh" "$SS_SHA" || exit 3
  snapcheck "$SR" "$SNAPDIR/recv.py" "$SR_SHA" || exit 3
  RROOT=$(cd "$REPOROOT" && pwd -P) || { echo "REFUSED: no repo root $REPOROOT"; exit 3; }
  [[ ${TSPEC##*:} =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: TABLE_SPEC is not filled"; exit 3; }
  t=$(shasum -a 256 "$RROOT/${TSPEC%:*}") || { echo "REFUSED: cannot hash the table"; exit 3; }
  [ "${t%% *}" = "${TSPEC##*:}" ] || { echo "REFUSED: the table is ${t%% *}, not the pinned ${TSPEC##*:}"; exit 3; }
  [ -x "$PY" ] || { echo "REFUSED: no $PY"; exit 3; }
  # The home directory is 0777 (Joseph's call, 2026-12-08), so the whole-path safe_dir walk cannot pass; instead
  # each destination and its parent must be plain directories of ours, the parent with no group/other access (no
  # other account can enter), and each must be its own physical path (no link anywhere on it). The receiver gets
  # these same paths and re-checks all of it (codex BLOCKER 1).
  for d in "${DESTS[@]}"; do
    for c in "$d" "${d%/*}"; do
      [ -d "$c" ] && [ ! -L "$c" ] || { echo "REFUSED: $c is not a directory, or is a link"; exit 3; }
      [ "$(cd "$c" && pwd -P)" = "$c" ] || { echo "REFUSED: $c is not its own physical path (a link on it)"; exit 3; }
      st=$(pf_stat_lp "$c") || { echo "REFUSED: stat $c"; exit 3; }
      [[ "$st" =~ ^([0-9]+)\ ([0-7]{3,4})$ ]] && [ "${BASH_REMATCH[1]}" = "$ME" ] \
        && [ $(( 8#${BASH_REMATCH[2]} & 8#022 )) -eq 0 ] || { echo "REFUSED: $c is not ours without group/other write"; exit 3; }
    done
    [ $(( 8#${BASH_REMATCH[2]} & 8#077 )) -eq 0 ] || { echo "REFUSED: ${d%/*} has group/other access (not owner-only)"; exit 3; }
    pst=$(pf_stat_mp "${d%/*}") || { echo "REFUSED: stat ${d%/*}"; exit 3; }   # read 8: with the special bits (01700 is not 0700)
    [[ "$pst" =~ ^([0-9]+)\ 0?700$ ]] && [ "${BASH_REMATCH[1]}" = "$ME" ] \
      || { echo "REFUSED: ${d%/*} is not mode exactly 0700 (read 7)"; exit 3; }
    lst=$(/bin/ls -A "$d") || { echo "REFUSED: cannot list $d"; exit 3; }
    [ -z "$lst" ] || { echo "REFUSED: $d is not empty"; exit 3; }
  done
  echo "send gates: sender $SS_SHA, receiver $SR_SHA, table ${TSPEC##*:}, destinations empty"
fi
echo "gates passed: launcher $GOSHA, mode $MODE, script $PIN, token $TOKEN, $power, cert ${left}s"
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
  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( wall + 300 )) ]; }; then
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
TCMD="exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/timeout -k 10 1500 /usr/bin/nice -n 19 /bin/bash --noprofile --norc -s $SEND"
if [ "$KIND" = fetch ]; then
  # re-checked just before step s (read 2: a laptop suspended since the preflight): step s must not connect when
  # step t could no longer pass its own gate afterwards
  lft=$(certleft)
  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( WALL + 300 + 1800 + 300 )) ]; }; then
    echo 4 > "$OUT/s-rc.txt"; echo "cert $lft s < $(( WALL + 300 + 1800 + 300 ))" > "$OUT/s-stop.txt"; echo "STOP before step s: cert ${lft}s, too little for step t"; exit 4
  fi
fi
step s "$HOST_L" "$RCMD" "$SNAP" "$WALL" || exit $?
if [ "$KIND" = fetch ]; then
  # step t: the send step's stdout goes only into the receiver; nothing of it reaches this terminal
  wall=1800; lft=$(certleft)
  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( wall + 300 )) ]; }; then
    echo 4 > "$OUT/t-rc.txt"; echo "cert $lft s < $(( wall + 300 ))" > "$OUT/t-stop.txt"; echo "STOP before step t: cert ${lft}s"; exit 4
  fi
  # env -i: no BASH_ENV, TAR_OPTIONS or exported function of the remote account reaches the sender (read 2, B2)
  printf 't %s %s\n' "$HOST_L" "$TCMD" >> "$OUT/remote-commands.txt"
  echo "t start $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
  $CAFF "$PERL" -e 'alarm shift; exec @ARGV or exit 127' "$wall" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \
    -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR \
    -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o StdinNull=no -o SessionType=default \
    -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$HOST_L" \
    "$TCMD" < "$SNAPDIR/send.sh" 2> "$OUT/t.err" \
    | "$PY" -I -B "$SNAPDIR/recv.py" --table "$RROOT/$TSPEC" "${RARGS[@]}" --out "$OUT" > "$OUT/r.out" 2> "$OUT/r.err"
  st=("${PIPESTATUS[@]}")
  echo "${st[0]}" > "$OUT/t-rc.txt"; echo "${st[1]}" > "$OUT/r-rc.txt"
  echo "t end $(date -u +%FT%TZ) ssh_rc=${st[0]} recv_rc=${st[1]}" >> "$OUT/utc.txt"
  echo "step t ssh_rc=${st[0]} recv_rc=${st[1]} (output not shown: commit OUT first)"
  [ "${st[0]}" = 0 ] && [ "${st[1]}" = 0 ] || { echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"; exit 5; }
fi
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
exit 0
