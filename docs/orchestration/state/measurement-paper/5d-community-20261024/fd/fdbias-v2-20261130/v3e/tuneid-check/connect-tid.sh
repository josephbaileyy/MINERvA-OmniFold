#!/bin/bash
# FDBIAS V3E package (a), local connector: one read-only ssh to Perlmutter that runs tid-remote.sh.
# Usage: connect-tid.sh <sha256 of tid-remote.sh named in the director's GO> <new output dir>
# Connector boundary (the director, 2026-12-02): remote output is NEVER printed to the session. It goes to files in the
# output dir and is checked line by line against the closed list. The session sees only one fixed line:
#   TID-REFUSED <USAGE|GO-MISMATCH|BOUND-MISMATCH|OUT-EXISTS|NO-AC|SENT-MISMATCH>
#   TID-EXIT rc=<int> end=<yes|no> closed-list=<PASS|FAIL> verdict=<PASS|HEADER-ONLY|FAIL|NONE> err-bytes=<int>
# Timestamps and the remote host go only to connect.log. It reads no credential file and uses no ControlMaster.
# macOS /bin/bash 3.2 compatible.
set -eu
BOUND=87723101706ede42f09e3b528986ff3d58df47ea5fff95e6cd71a1ff78116721
HERE=$(cd "$(dirname "$0")" && pwd)
REMOTE="$HERE/tid-remote.sh"
refuse() { echo "TID-REFUSED $1"; exit 3; }

[ $# -eq 2 ] || refuse USAGE
GO=$1; OUT=$2
HAVE=$(shasum -a 256 "$REMOTE" | cut -d' ' -f1)
[ "$GO" = "$HAVE" ] || refuse GO-MISMATCH
[ "$BOUND" = "$HAVE" ] || refuse BOUND-MISMATCH
[ ! -e "$OUT" ] || refuse OUT-EXISTS
pmset -g batt 2>/dev/null | grep -q "AC Power" || refuse NO-AC
mkdir -p "$OUT"
cp -p "$REMOTE" "$OUT/remote-command.txt"
SENT=$(shasum -a 256 "$OUT/remote-command.txt" | cut -d' ' -f1)
[ "$SENT" = "$BOUND" ] || refuse SENT-MISMATCH

WALL=180   # TID_CONNECT_WALL may only SHORTEN it (harness)
if [ -n "${TID_CONNECT_WALL:-}" ]; then
  [[ $TID_CONNECT_WALL =~ ^[0-9]+$ ]] && [ "$TID_CONNECT_WALL" -ge 1 ] && [ "$TID_CONNECT_WALL" -lt "$WALL" ] && WALL=$TID_CONNECT_WALL
fi
{ echo "local-utc-start $(date -u +%FT%TZ) remote-sha256 $HAVE host saul.nersc.gov"; echo "local-wall ${WALL}s"; } > "$OUT/connect.log"
RCMD='timeout 120 env -u BASH_ENV -u TID_TEST_ROOT -u TID_TEST_T -u TID_TEST_HPIN -u TID_TEST_CPIN bash --norc --noprofile -s'
set +e
ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 -o ServerAliveInterval=10 -o ServerAliveCountMax=3 \
  saul.nersc.gov "$RCMD" < "$OUT/remote-command.txt" > "$OUT/listing.out" 2> "$OUT/listing.err" &
SPID=$!
( i=0
  while kill -0 "$SPID" 2>/dev/null; do
    if [ "$i" -ge "$WALL" ]; then
      kill -TERM "$SPID" 2>/dev/null && echo "wall-kill term $(date -u +%FT%TZ) after ${WALL}s" >> "$OUT/connect.log"
      j=0
      while kill -0 "$SPID" 2>/dev/null && [ "$j" -lt 10 ]; do sleep 1; j=$((j + 1)); done
      if kill -0 "$SPID" 2>/dev/null; then
        kill -KILL "$SPID" 2>/dev/null && echo "wall-kill kill $(date -u +%FT%TZ) after 10s more" >> "$OUT/connect.log"
      fi
      break
    fi
    sleep 1; i=$((i + 1))
  done ) &
WPID=$!
wait "$SPID" 2>/dev/null; RC=$?   # 2>/dev/null: bash's "Terminated"/"Killed" job notice names local paths
wait "$WPID" 2>/dev/null
set -e
echo "$RC" > "$OUT/ssh-rc.txt"
echo "local-utc-end $(date -u +%FT%TZ) ssh-rc $RC" >> "$OUT/connect.log"

F='(Linux64bit\+3\.10-2\.17-c2-prof|Linux64bit\+3\.10-2\.17-e17-prof)'
P='(GENIE-Generator/src/Framework/Utils/TuneId\.(h|cxx)|include/GENIE/Framework/Utils/TuneId\.h)'
CLOSED="^(TID HDR v1|TID FLAVOUR $F|TID FILE $F $P [0-9a-f]{64}|TID MATCH $F (h|cxx) (yes|no|absent)|TID VERDICT (PASS -|HEADER-ONLY -|FAIL (FLAVOURS|NO-CANDIDATE|MISMATCH|CXX-PARTIAL|TEST-ERROR|HASH-ERROR|LINK))|TID END)\$"
off=$(grep -c -v -E "$CLOSED" "$OUT/listing.out" || true)
if [ "$off" -eq 0 ]; then CL=PASS; else CL=FAIL; fi
if [ "$(tail -n 1 "$OUT/listing.out" 2>/dev/null)" = "TID END" ]; then END=yes; else END=no; fi
V=NONE
if [ "$CL" = PASS ] && [ "$END" = yes ]; then
  V=$(grep -E '^TID VERDICT ' "$OUT/listing.out" | tail -n 1 | cut -d' ' -f3)
  [ "$(grep -c -E '^TID VERDICT ' "$OUT/listing.out")" -eq 1 ] || V=NONE
fi
EB=$(wc -c < "$OUT/listing.err" | tr -d ' ')
echo "closed-list $CL off-list-lines $off end $END verdict $V err-bytes $EB" >> "$OUT/connect.log"
(cd "$OUT" && shasum -a 256 remote-command.txt listing.out listing.err ssh-rc.txt connect.log > SHA256SUMS)
echo "TID-EXIT rc=$RC end=$END closed-list=$CL verdict=$V err-bytes=$EB"
exit "$RC"
