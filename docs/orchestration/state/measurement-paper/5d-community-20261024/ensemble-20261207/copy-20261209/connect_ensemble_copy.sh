#!/bin/bash
# ENSEMBLE §7 item 3, the class copy's laptop launcher: ONE attached connect to saul per call.
#   connect_ensemble_copy.sh <sha256 of this file named in the GO> <cov2d window token> submit <M> <class> list [--check-only]
#   connect_ensemble_copy.sh <sha> <token> submit <M> <class> copy <list sha256> [--check-only]
#   connect_ensemble_copy.sh <sha> <token> submit <M> <class> hpss <list sha256> <sums sha256> [--check-only]
#   connect_ensemble_copy.sh <sha> <token> fetch <class> <list|copy|hpss> [--check-only]
# submit sends copy_login.sh as `bash -s <M> <class> <mode> [shas]` (the gates, the deploy at M, ONE xfer-QOS job);
# fetch sends copy_fetch.sh as `bash -s fetch <class> <mode>` (read-only, pscratch only: logs, sacct, the phase's
# records, a manifest). Each script goes on stdin as the private snapshot whose bytes were hashed against its pin;
# nothing else is sent. ssh runs with NO config file (-F /dev/null) and ControlPath=none, ProxyJump=none,
# ProxyCommand=none (cov2d_ssh_gate.py CLEAR). The gates, the snapshot and the step are connect_latredump.sh's
# (#1898, after cov2d's two fence reviews), unchanged; its blinding scan of bound tables is not carried (this package
# binds no table; the copy tools refuse a .tape component in every path they are given or list). Runs only on the
# director's GO for THIS file's sha, that mode, M and the shas, inside cov2d's held window.
# OUT=$OUTROOT/<class>-<mode>-<submit|fetch>-<UTC>/ gets s.out (stdout), s.err, s-rc.txt, script-sha256.txt,
# launcher-sha256.txt, remote-commands.txt, window.txt, utc.txt. The OUT is committed before it is read.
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
OUTROOT=/Users/josephbailey/ens-build-data/ensemble-copy
CAFF="/usr/bin/caffeinate -is"
PERL=/usr/bin/perl
STAT=/usr/bin/stat
SNAPROOT=/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/ens-snap
HOST_L=saul.nersc.gov
# --- end of the block
SL=$HERE/copy_login.sh
SF=$HERE/copy_fetch.sh
SL_SHA=e4e586f1fdbfedd83cc9b2d3c1360708aaacd6208d18f0a476960c49303268b0
SF_SHA=9faf8f9d6b061761645d92a6d2ef97f09070e1b36330ed4941ca7bc813bda467
GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}
FLAG=
[ "$#" -ge 4 ] && [ "${!#}" = --check-only ] && { FLAG=--check-only; set -- "${@:1:$(($# - 1))}"; }
CRE='^[a-z][a-z0-9_-]{0,40}$'; HEX64='^[0-9a-f]{64}$'
case "$MODE" in
  submit) M=${4:-}; C=${5:-}; PH=${6:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }
          [[ "$C" =~ $CRE ]] || { echo "REFUSED: the class is not a class name"; exit 2; }
          case "$PH" in
            list) [ "$#" -eq 6 ] || { echo "REFUSED: usage: <sha> <token> submit <M> <class> list [--check-only]"; exit 2; }
                  REST= ;;
            copy) [ "$#" -eq 7 ] && [[ "$7" =~ $HEX64 ]] || { echo "REFUSED: usage: <sha> <token> submit <M> <class> copy <list sha256> [--check-only]"; exit 2; }
                  REST=" $7" ;;
            hpss) [ "$#" -eq 8 ] && [[ "$7" =~ $HEX64 ]] && [[ "$8" =~ $HEX64 ]] || { echo "REFUSED: usage: <sha> <token> submit <M> <class> hpss <list sha256> <sums sha256> [--check-only]"; exit 2; }
                  REST=" $7 $8" ;;
            *) echo "REFUSED: the phase must be list, copy or hpss"; exit 2 ;;
          esac
          RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M $C $PH$REST" ;;
  fetch)  C=${4:-}; PH=${5:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200
          [ "$#" -eq 5 ] || { echo "REFUSED: usage: <sha> <token> fetch <class> <list|copy|hpss> [--check-only]"; exit 2; }
          [[ "$C" =~ $CRE ]] || { echo "REFUSED: the class is not a class name"; exit 2; }
          case "$PH" in list|copy|hpss) ;; *) echo "REFUSED: the phase must be list, copy or hpss"; exit 2 ;; esac
          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch $C $PH" ;;
  *) echo "REFUSED: usage: <sha> <token> submit <M> <class> <list|copy|hpss> [shas] | fetch <class> <phase> [--check-only]"; exit 2 ;;
esac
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
    st=$("$STAT" -f '%u %Mp%Lp' "$cur") || { echo "$cur"; return 1; }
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
certleft() {
  local end
  end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
  [[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo -1; return; }
  echo $(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
}
left=$(certleft)
[ "$left" -ge $(( WALL + 900 )) ] || { echo "REFUSED: the NERSC cert has $left s left, under $(( WALL + 900 ))"; exit 4; }
echo "gates passed: launcher $GOSHA, $MODE $C $PH, script $PIN, token $TOKEN, AC, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/$C-$PH-$MODE-$TS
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
  if [ "$lft" -lt $(( wall + 300 )) ]; then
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
