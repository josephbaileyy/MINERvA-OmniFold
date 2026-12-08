#!/bin/bash
# ENSEMBLE staging TAPE REMOVAL (2026-12-08): ONE attached connect, derived from the flux addendum's
# connect_ensemble_flux_addendum.sh f6efe2cc (the committed diff is launcher-diff-f6efe2cc.txt; every gate is that
# launcher's, which are connect_ensemble_stage.sh f491032b's):
#   E  saul.nersc.gov   remove_tape_login.py  unlink exactly the 10 names in $S/.tape (5 tars, each with hsi's part
#                       name), each inode hashed against its record first; .tape itself is kept   (local wall 1800 s)
# The script goes on stdin to the remote python, as the private snapshot whose bytes were hashed against the pin
# (cov2d); nothing else is sent. ssh runs with NO config file (-F /dev/null): the user, key and gated cert are
# given explicitly, IdentitiesOnly, no proxy, no agent forwarding, stdin not nulled (codex delta read 2026-12-08). A rerun
# after a partial removal refuses (the listing is no longer the 10 names): a human looks. Runs only on the director's
# GO for THIS file's sha, inside cov2d's held window.
# usage: connect_ensemble_tape_removal.sh <sha256 of this file named in the GO> <cov2d window token> [--check-only]
# OUT=/Users/josephbailey/lr-data/ensemble-stage/tape-removal-run-<UTC>/ gets e.out (stdout), e.err,
# e-rc.txt; and script-sha256.txt, launcher-sha256.txt, remote-commands.txt, window.txt, utc.txt.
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
OUTROOT=/Users/josephbailey/lr-data/ensemble-stage
CAFF="/usr/bin/caffeinate -is"
PERL=/usr/bin/perl
STAT=/usr/bin/stat
SNAPROOT=/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/ens-snap
HOST_L=saul.nersc.gov
# --- end of the block
SE=$HERE/remove_tape_login.py
SE_SHA=1d2d8008b52d85a71ae6314d935fe42234b80d12797ebb5f60b7cff4ed5a7427
PY_L=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
# RCMD_E is the merged RCMD_C's form (env -i: no hsi, no login environment), with a 1500 s remote timeout; the fence
# pins the RCMD string exactly.
RCMD_E="exec timeout -k 10 1500 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 $PY_L -I -B -S -"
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
trap '[ -n "$SNAPDIR" ] && { rm -f -- "$SNAPDIR/e.py"; rmdir -- "$SNAPDIR"; }' EXIT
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
SNAP_E=$SNAPDIR/e.py
snapcheck() {   # snapcheck <script> <snapshot> <pinned sha256>: noclobber makes the copy an exclusive create
  local s
  cat -- "$1" > "$2" || { echo "REFUSED: cannot copy $1"; return 3; }
  s=$(shasum -a 256 "$2") || { echo "REFUSED: cannot hash the snapshot of $1"; return 3; }
  [ "${s%% *}" = "$3" ] || { echo "REFUSED: $1 is ${s%% *}, not the pinned $3"; return 3; }
}
snapcheck "$SE" "$SNAP_E" "$SE_SHA" || exit 3
[ -x "$SSH" ] || { echo "REFUSED: no $SSH"; exit 3; }
batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac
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
[ "$left" -ge 2400 ] || { echo "REFUSED: the NERSC cert has $left s left, under 2400 (the wall plus margin)"; exit 4; }
echo "gates passed: launcher $GOSHA, script $SE_SHA, token $TOKEN, AC, cert ${left}s"
[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/tape-removal-run-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || { echo "REFUSED: could not create $OUT"; exit 3; }
echo "OUT=$OUT"
printf 'E %s %s\n' "$HOST_L" "$RCMD_E" > "$OUT/remote-commands.txt"
printf '%s  %s (sent as its verified snapshot)\n' "$SE_SHA" "$SE" > "$OUT/script-sha256.txt"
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
step e "$HOST_L" "$RCMD_E" "$SNAP_E" 1800 || exit $?
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
exit 0
