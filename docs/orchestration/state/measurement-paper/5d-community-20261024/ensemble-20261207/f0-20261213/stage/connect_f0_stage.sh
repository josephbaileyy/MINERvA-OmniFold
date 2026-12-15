#!/bin/bash
# F0 stage (eav139, 2026-12-13): four attached connects, in order, each stopping the sequence on a nonzero exit:
#   a   dtn01.nersc.gov  stage_bank_dtn.py        the 701 bank files, CFS set 3 -> $ROOT/bank      (local wall 5700 s)
#   b1  saul.nersc.gov   put_table_login.py       stage_tape_f0.py's table -> $ROOT/<table>        (local wall 600 s)
#   c   saul.nersc.gov   lstat_inplace_login.py   lstat-only purge ages of the 33 in-place inputs  (local wall 600 s)
#   b2  saul.nersc.gov   stage_tape_f0.py         shared_inputs (2) + f0b (222) + B' (24), streamed by hsi -> $ROOT
#                                                 (local wall 5700 s)
# Order a, b1, c, b2 (cov2d's term 5 as amended 12-13); b2, which does not resume, is last. A rerun under the same GO
# and window recovers a failed a or c, and a completed b1; an interrupted b1 or anything after b2 starts is manual
# (README: removing anything under ROOT needs its own director GO).
# Cloned from staging-20261208/connect_ensemble_stage.sh (carryover-launcher.diff). Each script goes on stdin to the
# remote python, as the private snapshot whose bytes were hashed against the pin (cov2d); nothing else is sent. ssh
# runs with NO config file (-F /dev/null): the user, key and gated cert are given explicitly, IdentitiesOnly, no
# proxy, no agent forwarding, stdin not nulled. Runs only on the director's GO for THIS file's sha, inside cov2d's
# held window (FAMILIES '-': nothing is submitted). Step a resumes on a rerun (finals that re-hash are skipped);
# b1 accepts its own table already in place; b2 does not resume (its logs-stage is exclusive: a human looks).
# usage: connect_f0_stage.sh <sha256 of this file named in the GO> <cov2d window token> [--check-only]
# OUT=/Users/josephbailey/eavail139-draft/f0/stage/run-<UTC>/ gets, per step X: X.out (stdout), X.err, X-rc.txt;
# and script-sha256.txt, launcher-sha256.txt, remote-commands.txt, window.txt, utc.txt.
# The OUT is committed before it is read.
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
OUTROOT=/Users/josephbailey/eavail139-draft/f0/stage
CAFF="/usr/bin/caffeinate -is"
PERL=/usr/bin/perl
STAT=/usr/bin/stat
SNAPROOT=/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/f0-snap
HOST_A=dtn01.nersc.gov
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
ROOT=/pscratch/sd/j/josephrb/eav139-f0-stage-20261213
SA=$HERE/stage_bank_dtn.py
SB1=$HERE/put_table_login.py
SB2=$HERE/stage_tape_f0.py
SC=$HERE/lstat_inplace_login.py
SA_SHA=d5e1bd71ea67a40c33b8088f210c3c79175ae7d17e23aacabfb8943f20327900
SB1_SHA=f320956f2e13716881c8284d0c37b1429bbe572760242f40c4589243fc36bbc3
SB2_SHA=f99b0dc15e45a6e6b0ad5f7cca2707cd3b292da06b7527620f4af7bf042496aa
SC_SHA=e8c88b4e2b69f90f3c26307f513019be91ccae3265a57cf130ca2c65fba53e79
TABLE_SHA=fca211005f73493748e809b14d51b0b5514d9db1a40fc0b3ce58376c9dd55703
PY_L=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
RCMD_A='exec timeout -k 10 5400 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -'
RCMD_B1="exec timeout -k 10 300 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 $PY_L -I -B -S -"
# RCMD_B2 has no `env -i`, as the 12-08 connect B: hsi needs the login environment (HOME and its token). python -I
# ignores PYTHONPATH (the login's /opt/nersc/pymon) and every other PYTHON* variable.
RCMD_B2="exec timeout -k 10 5400 nice -n 19 $PY_L -I -B -S - --table $ROOT/f0-stage-table.json:$TABLE_SHA --groups inputs,f0b,bank_detector --dest-top $ROOT"
RCMD_C="exec timeout -k 10 300 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 $PY_L -I -B -S -"
[ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> [--check-only]"; exit 2; }
GOSHA=$1; TOKEN=$2; FLAG=${3:-}
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo "REFUSED: the token is not a cov2d ack token"; exit 2; }
l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }
[ "${l%% *}" = "$GOSHA" ] || { echo "REFUSED: the launcher is ${l%% *}, not the GO's $GOSHA"; exit 3; }
# Send the hashed bytes (cov2d): each script is copied once into a PRIVATE directory (mktemp -d, mode 0700) inside
# SNAPROOT, the COPY is hashed against its pin, and step() sends that copy, so no later change to the checkout reaches a
# remote python. SNAPROOT is FIXED (never $TMPDIR; codex re-read 2026-12-08, B3): every component from / down must be a
# plain directory, not a symlink, owned by root or by us, with no group/other write and no sticky exception, so only
# root or we can rename anything on the path between the hash, ssh's open of the copy and the EXIT trap's unlinks.
# It is this user's own temp dir (getconf DARWIN_USER_TEMP_DIR, resolved), not $HOME: /Users/josephbailey is mode
# 0777 here (measured 2026-12-08), so no path under it can pass. The EXIT trap is set before the directory exists,
# names fixed files inside it only when it is set, and also runs on INT, TERM and HUP. Not covered (codex MAJOR 1):
# SIGKILL, or a signal inside mktemp before its name is returned, can leave one directory inside SNAPROOT (empty in
# the second case); only root or we can write there.
SNAPDIR=
trap '[ -n "$SNAPDIR" ] && { rm -f -- "$SNAPDIR/a.py" "$SNAPDIR/b1.py" "$SNAPDIR/b2.py" "$SNAPDIR/c.py"; rmdir -- "$SNAPDIR"; }' EXIT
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
SNAPDIR=$(/usr/bin/mktemp -d "$SNAPROOT/f0.XXXXXX") || { SNAPDIR=; echo "REFUSED: mktemp -d"; exit 3; }
SNAP_A=$SNAPDIR/a.py; SNAP_B1=$SNAPDIR/b1.py; SNAP_B2=$SNAPDIR/b2.py; SNAP_C=$SNAPDIR/c.py
snapcheck() {   # snapcheck <script> <snapshot> <pinned sha256>: noclobber makes the copy an exclusive create
  local s
  cat -- "$1" > "$2" || { echo "REFUSED: cannot copy $1"; return 3; }
  s=$(shasum -a 256 "$2") || { echo "REFUSED: cannot hash the snapshot of $1"; return 3; }
  [ "${s%% *}" = "$3" ] || { echo "REFUSED: $1 is ${s%% *}, not the pinned $3"; return 3; }
}
snapcheck "$SA" "$SNAP_A" "$SA_SHA" || exit 3
snapcheck "$SB1" "$SNAP_B1" "$SB1_SHA" || exit 3
snapcheck "$SB2" "$SNAP_B2" "$SB2_SHA" || exit 3
snapcheck "$SC" "$SNAP_C" "$SC_SHA" || exit 3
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
certleft() {   # director 12-13 (Option A): unpiped, so ssh-keygen's rc gates; only the seconds left leave this function
  # (read 3; director 12-13 on C10) the expiry is taken only from a WHOLE line of the exact shape
  # "<spaces>Valid: from <date> to <date>", and "Valid:" must occur exactly once. A
  # failure prints -1, or nothing (an arithmetic error, silenced); the callers accept only an integer, so either
  # STOPs. No cert field reaches stdout or stderr.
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
[[ "$left" =~ ^-?[0-9]+$ ]] && [ "$left" -ge 13200 ] || { echo "REFUSED: the NERSC cert has $left s left, under 13200 (the four walls plus margin)"; exit 4; }
echo "gates passed: launcher $GOSHA, scripts $SA_SHA $SB1_SHA $SB2_SHA $SC_SHA, table $TABLE_SHA, token $TOKEN, AC, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/run-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf 'a %s %s\nb1 %s %s\nc %s %s\nb2 %s %s\n' "$HOST_A" "$RCMD_A" "$HOST_L" "$RCMD_B1" "$HOST_L" "$RCMD_C" "$HOST_L" "$RCMD_B2" > "$OUT/remote-commands.txt"
printf '%s  %s (sent as its verified snapshot)\n' "$SA_SHA" "$SA" "$SB1_SHA" "$SB1" "$SB2_SHA" "$SB2" "$SC_SHA" "$SC" > "$OUT/script-sha256.txt"
printf '%s\n' "$l" > "$OUT/launcher-sha256.txt"
echo "token $TOKEN" > "$OUT/window.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
step() {   # step <x> <host> <remote command> <script> <local wall s>
  local x=$1 host=$2 rcmd=$3 script=$4 wall=$5 rc lft
  if ! { [ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK"; }; then
    echo 3 > "$OUT/$x-rc.txt"; echo "window $TOKEN no longer held" > "$OUT/$x-stop.txt"; echo "STOP before step $x: window not held"; return 3
  fi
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
step a "$HOST_A" "$RCMD_A" "$SNAP_A" 5700 || exit $?
step b1 "$HOST_L" "$RCMD_B1" "$SNAP_B1" 600 || exit $?
step c "$HOST_L" "$RCMD_C" "$SNAP_C" 600 || exit $?
step b2 "$HOST_L" "$RCMD_B2" "$SNAP_B2" 5700 || exit $?
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
exit 0
