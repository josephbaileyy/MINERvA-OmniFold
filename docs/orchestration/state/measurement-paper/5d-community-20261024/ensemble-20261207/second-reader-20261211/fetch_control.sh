#!/bin/bash
# The second reader's positive control on real data (the director's D3 ruling, 2026-12-11): ONE attached connect to
# saul streams the 28 files of control-fetch.sha256 (pilot-c submit, main pass) by tar into a NEW scratch directory
# outside the repo; every file is checked against its committed sha256 (no extra file may arrive); the reader runs on
# control-manifest-A.tsv (--kind A, with the one table) and control-manifest-B.tsv (--kind B) with --verdicts-only, so
# no cross-section value enters a record; then the fetched copy is deleted.
#   fetch_control.sh <sha256 of this file named in the GO> <cov2d window token> [--check-only]
# --check-only runs the local gates and stops before any connect. Runs only on the director's GO for THIS file's
# sha, inside cov2d's held window, after cov2d's fence on the 28 read paths.
# OUT=$HERE/control-run-<UTC>/ gets: gates.txt, remote-command.txt, utc.txt, ssh-rc.txt, tar-rc.txt, ssh.err,
# verify.txt, extra.txt, reader-A.out, reader-B.out, record-A.json, record-B.json, cleanup.txt. Commit OUT before
# reading it.
set -u
set -o noclobber
HERE=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script dir"; exit 2; }
SELF=$HERE/$(basename "$0")
# --- environment-bound constants
SSH=/usr/bin/ssh
TAR=/usr/bin/tar
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
KEY=/Users/josephbailey/.ssh/nersc
NUSER=josephrb
HOST=saul.nersc.gov
REMOTE_ROOT=/pscratch/sd/j/josephrb/ensemble-pilot-c-20261209/main
SCRATCH=/Users/josephbailey/lr-data
PY=/Users/josephbailey/miniconda3/bin/python3
CAFF="/usr/bin/caffeinate -is"
PERL=/usr/bin/perl
MIN_FREE_GB=20
WALL=1800
# --- end of the block
REPO=$(cd "$HERE/../../../../../../.." && pwd -P) || { echo "REFUSED: repo root"; exit 2; }
LIST=$HERE/control-fetch.sha256
MAN_A=$HERE/control-manifest-A.tsv
MAN_B=$HERE/control-manifest-B.tsv
READER=$HERE/second_reader.py
DEFN=$REPO/nd-unfolding/pv-ladder/readouts/h2_definition.json
LIST_SHA=b7bb65e6284143013b7472066ad9a36942c2549ad20725d37f3a529964e4e77b
MAN_A_SHA=954a0e172f1c6b557c89b9981e40c4446a607bbd167501f7e265d40d922de78e
MAN_B_SHA=0f3153fe205d1504d90f045d5c16e9d582c771ff5033e43a6b2355e5bfdb4671
READER_SHA=234fff2064ba915e0b14c23385f9d41c0ddd55cb18cea55ed833583e67258df4
N_FILES=28
TABLE_REL=table/of_inputs_5d.table.npz

GOSHA=${1:-}; TOKEN=${2:-}; FLAG=${3:-}
{ [ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$FLAG" = --check-only ]; }; } || { echo "REFUSED: usage: <sha> <token> [--check-only]"; exit 2; }
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha is not 64 hex"; exit 2; }
sha() { /usr/bin/shasum -a 256 "$1" | /usr/bin/cut -c1-64; }
[ "$(sha "$SELF")" = "$GOSHA" ] || { echo "REFUSED: this file is not the GO's $GOSHA"; exit 2; }
for pair in "$LIST:$LIST_SHA" "$MAN_A:$MAN_A_SHA" "$MAN_B:$MAN_B_SHA" "$READER:$READER_SHA"; do
  f=${pair%:*}; want=${pair##*:}
  [ "$(sha "$f")" = "$want" ] || { echo "REFUSED: $f is not its pinned $want"; exit 2; }
done
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }
certleft() {
  local end
  end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
  [[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || { echo -1; return; }
  echo $(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
}
left=$(certleft)
{ [[ $left =~ ^[0-9]{1,9}$ ]] && [ "$left" -ge $(( WALL + 900 )) ]; } || { echo "REFUSED: the NERSC cert has $left s left, under $(( WALL + 900 ))"; exit 4; }
free_gb=$(/bin/df -g "$SCRATCH" | /usr/bin/awk 'NR==2 {print $4}')
{ [[ $free_gb =~ ^[0-9]+$ ]] && [ "$free_gb" -ge "$MIN_FREE_GB" ]; } || { echo "REFUSED: $free_gb GB free under $SCRATCH, under $MIN_FREE_GB"; exit 5; }
# the list: exactly N_FILES plain relative paths, each with 64-hex digest, the table among them
paths=$(/usr/bin/awk '{print $2}' "$LIST")
[ "$(/usr/bin/awk 'NF==2 && $1 ~ /^[0-9a-f]{64}$/ && $2 ~ /^[A-Za-z0-9][A-Za-z0-9._-]*(\/[A-Za-z0-9][A-Za-z0-9._-]*)*$/' "$LIST" | /usr/bin/wc -l | tr -d ' ')" = "$N_FILES" ] \
  && [ "$(/usr/bin/wc -l < "$LIST" | tr -d ' ')" = "$N_FILES" ] || { echo "REFUSED: the fetch list is not $N_FILES plain rows"; exit 2; }
printf '%s\n' "$paths" | /usr/bin/grep -qx "$TABLE_REL" || { echo "REFUSED: the table is not in the fetch list"; exit 2; }
printf '%s\n' "$paths" | /usr/bin/grep -q '\.\.' && { echo "REFUSED: a '..' in the fetch list"; exit 2; }
echo "gates: GO sha, pins (list, 2 manifests, reader), window $TOKEN, cert ${left}s, ${free_gb} GB free, $N_FILES paths"
[ "$FLAG" = --check-only ] && { echo "check-only: stop before the connect"; exit 0; }

UTC=$(date -u +%Y%m%dT%H%M%SZ)
OUT=$HERE/control-run-$UTC
RUN=$SCRATCH/s72-control-$UTC
mkdir "$OUT" "$RUN" || { echo "REFUSED: $OUT or $RUN exists"; exit 2; }
echo "gates: GO $GOSHA window $TOKEN cert ${left}s free ${free_gb}GB" > "$OUT/gates.txt"
RCMD="cd $REMOTE_ROOT && exec tar -cf - $(printf '%s ' $paths)"
printf '%s\n' "$RCMD" > "$OUT/remote-command.txt"
echo "start $(date -u +%FT%TZ)" > "$OUT/utc.txt"
$CAFF "$PERL" -e 'alarm shift; exec @ARGV or exit 127' "$WALL" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \
  -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR \
  -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o StdinNull=yes -o SessionType=default \
  -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$HOST" "$RCMD" \
  2> "$OUT/ssh.err" | "$TAR" -xf - -C "$RUN"
rcs=("${PIPESTATUS[@]}")
echo "${rcs[0]}" > "$OUT/ssh-rc.txt"; echo "${rcs[1]}" > "$OUT/tar-rc.txt"
echo "fetched $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
cleanup() {
  /bin/rm -rf "${RUN:?}"
  if [ -e "$RUN" ]; then echo "cleanup FAILED: $RUN remains" > "$OUT/cleanup.txt"; else echo "cleanup: $RUN removed" > "$OUT/cleanup.txt"; fi
}
if [ "${rcs[0]}" != 0 ] || [ "${rcs[1]}" != 0 ]; then
  cleanup; echo "STOP: ssh rc ${rcs[0]}, tar rc ${rcs[1]} (output not shown: commit OUT first)"; exit 6
fi
(cd "$RUN" && /usr/bin/shasum -a 256 -c "$LIST") > "$OUT/verify.txt" 2>&1; vrc=$?
(cd "$RUN" && /usr/bin/find . -type f | /usr/bin/sed 's|^\./||' | /usr/bin/sort) | /usr/bin/comm -13 <(printf '%s\n' "$paths" | /usr/bin/sort) - > "$OUT/extra.txt"
if [ "$vrc" != 0 ] || [ -s "$OUT/extra.txt" ]; then
  cleanup; echo "STOP: verify rc $vrc, extra files $(/usr/bin/wc -l < "$OUT/extra.txt" | tr -d ' ')"; exit 7
fi
"$PY" -I -B "$READER" --manifest "$MAN_A" --expect-manifest-sha256 "$MAN_A_SHA" --root "$RUN" --kind A \
  --definition "$DEFN" --tables "$RUN/$TABLE_REL" --verdicts-only --out "$OUT/record-A.json" > "$OUT/reader-A.out" 2>&1
echo "rc=$?" >> "$OUT/reader-A.out"
"$PY" -I -B "$READER" --manifest "$MAN_B" --expect-manifest-sha256 "$MAN_B_SHA" --root "$RUN" --kind B \
  --definition "$DEFN" --verdicts-only --out "$OUT/record-B.json" > "$OUT/reader-B.out" 2>&1
echo "rc=$?" >> "$OUT/reader-B.out"
echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"
cleanup
echo "done: OUT=$OUT (results not shown: commit OUT first)"
exit 0
