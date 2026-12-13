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
# --- end of the block
SL=$HERE/login_tapestage.sh
SF=$HERE/fetch_tapestage.sh
SS=$HERE/send_stage0.sh
SR=$HERE/recv_stage0.py
# --- PINS (written by make_tapestage.py; its --check fails on any drift)
SL_SHA=1eb0c8c9fdd922b4a3152a487125cde3a3cc933e0ed7308b511e747f47953565
SF_SHA=e0d66e29ada9997b5d82c412e2f73ab9ffdd5c077849bc9204a6e6a8fef213da
SS_SHA=1ecf4b68b63c84864b008fbc2c5f39bbcd2b332d661a40f38d141a4247752160
SR_SHA=4f9473793e8a96489b3e41766143a885c4364366175589a24a5e5d35cade21bc
TABLE_SPEC="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212/tables/stage.json:70764a1cf085004dab9fbf352bfcfa939e50075ba413ae91158ffdb0bd9efd5f"
TABLE_SPEC2="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212/tables/stage2.json:a415b7cc89afc3fb9e745230c429f81030939051b7f8fa53a5b7d7e1d361b304"
TABLE_SPEC3="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212/tables/stage3.json:f407243323124fa2d100e13007e03fc36e03339de4e996f0116164063e2f1a7f"
TABLE_SPEC3H="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/stage0fetch-20261212/tables/stage3h.json:be3251750f72accc46ccd15f938f3bcc4d389d6f3d3141d072f6bafd135c08a7"
# --- end PINS
GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}
case "$MODE" in
  submit|submit2|submit3|submit3h)
          [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> $MODE <M> [--check-only]"; exit 2; }
          M=$4; FLAG=${5:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800; KIND=submit
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }
          RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M $MODE" ;;
  fetch|fetch2|fetch3|fetch3h)
          [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> $MODE [--check-only]"; exit 2; }
          FLAG=${4:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200; KIND=fetch
          RCMD="exec timeout -k 10 900 nice -n 19 bash -s $MODE" ;;
  unlock)  # read 5: remove a STALE submit lock (login_tapestage.sh's unlock mode), only under its own director GO
          [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> unlock <M> <owner epoch> [--check-only]"; exit 2; }
          M=$4; EP=$5; FLAG=${6:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=600; KIND=submit
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }
          [[ "$EP" =~ ^[0-9]{9,11}$ ]] || { echo "REFUSED: the owner epoch is not 9-11 digits"; exit 2; }
          RCMD="exec timeout -k 10 300 nice -n 19 bash -s $M unlock $EP" ;;
  *) echo "REFUSED: usage: <sha> <token> submit <M> | fetch | submit2 <M> | fetch2 | submit3 <M> | fetch3 | submit3h <M> | fetch3h | unlock <M> <owner epoch> [--check-only]"; exit 2 ;;
esac
BLOCK=write_bound   # the login's ONE bound block, every run (check_login_pins: no path pinned twice)
case "$MODE" in   # the run's table, its destinations and its send command
  submit|fetch) TSPEC=$TABLE_SPEC; DESTS=("$DEST_S0" "$DEST_A3"); RARGS=(--dest-s0 "$DEST_S0" --dest-a3 "$DEST_A3"); SEND=send ;;
  submit2|fetch2) TSPEC=$TABLE_SPEC2; DESTS=("$DEST_RPD" "$DEST_RB"); RARGS=(--dest-rpd "$DEST_RPD" --dest-rb "$DEST_RB"); SEND=send2 ;;
  submit3|fetch3) TSPEC=$TABLE_SPEC3; DESTS=("$DEST_G5"); RARGS=(--dest-g5 "$DEST_G5"); SEND=send3 ;;
  submit3h|fetch3h) TSPEC=$TABLE_SPEC3H; DESTS=("$DEST_G5H"); RARGS=(--dest-g5h "$DEST_G5H"); SEND=send3h ;;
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
    st=$("$STAT" -f '%u %Mp%Lp' "$cur") || { echo "$cur"; return 1; }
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
batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }
case "$batt" in
  "Now drawing from 'AC Power'"*) power=AC ;;
  "Now drawing from 'Battery Power'"*)
    pct=$(printf '%s\n' "$batt" | /usr/bin/sed -n 's/.*[[:space:]]\([0-9]\{1,3\}\)%;.*/\1/p' | /usr/bin/head -n 1)
    { [[ $pct =~ ^[0-9]{1,3}$ ]] && [ "$pct" -ge 25 ] && [ "$pct" -le 100 ]; } || { echo "REFUSED: on battery at [$pct]%, not 25-100%"; exit 3; }
    power="battery $pct%" ;;
  *) echo "REFUSED: the power source is unreadable"; exit 3 ;;
esac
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
      st=$("$STAT" -f '%u %Lp' "$c") || { echo "REFUSED: stat $c"; exit 3; }
      [[ "$st" =~ ^([0-9]+)\ ([0-7]{3,4})$ ]] && [ "${BASH_REMATCH[1]}" = "$ME" ] \
        && [ $(( 8#${BASH_REMATCH[2]} & 8#022 )) -eq 0 ] || { echo "REFUSED: $c is not ours without group/other write"; exit 3; }
    done
    [ $(( 8#${BASH_REMATCH[2]} & 8#077 )) -eq 0 ] || { echo "REFUSED: ${d%/*} has group/other access (not owner-only)"; exit 3; }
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
