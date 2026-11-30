#!/bin/bash
# Read-only pscratch size survey, version 2: ONE ssh to saul running pscratch_survey.py (stdin) at low priority
# (env -i, nice 19, ionice idle), lstat only, no file opened, nothing written on NERSC.
# Usage: pscratch_survey.sh OUT_DIR DEPTH EXPAND_GIB ROOT [ROOT ...]   (OUT_DIR must not exist; each ROOT a path
#        under /pscratch/sd/j/josephrb; rows to DEPTH below each root, deeper under any directory over EXPAND_GIB)
# Exit codes: 2 usage; 3 a local gate; 4 the cert; 6 the connect; 7 the output check.
umask 077
set -C
OUT=${1:-}; DEPTH=${2:-}; GIB=${3:-}
[ -n "$OUT" ] && [ "$#" -ge 4 ] || { echo "REFUSED: usage: pscratch_survey.sh OUT_DIR DEPTH EXPAND_GIB ROOT [ROOT ...]"; exit 2; }
[[ "$DEPTH" =~ ^[0-9]+$ ]] && [ "$DEPTH" -le 12 ] && [[ "$GIB" =~ ^[0-9]+$ ]] && [ "$GIB" -ge 1 ] \
    || { echo "REFUSED: DEPTH '$DEPTH' (0-12) or EXPAND_GIB '$GIB' (>= 1)"; exit 2; }
shift 3
ROOTS=""
for r in "$@"; do
  [[ "$r" =~ ^/pscratch/sd/j/josephrb(/[A-Za-z0-9._-]+)*$ ]] || { echo "REFUSED: root '$r'"; exit 2; }
  case "/$r/" in */./*|*/../*) echo "REFUSED: root '$r' has a . or .. component"; exit 2 ;; esac
  ROOTS="$ROOTS $r"
done
D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: script directory"; exit 3; }
PY=$D/pscratch_survey.py
PY_SHA=3cb893c04beee15de2fb8132831cbe0b85fa9de716f0800c2855582f5b8733cd
s=$(shasum -a 256 "$PY") && [ "${s%% *}" = "$PY_SHA" ] || { echo "REFUSED: pscratch_survey.py is not $PY_SHA"; exit 3; }
left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    && [ "$left" -gt 7200 ] 2>/dev/null || { echo "REFUSED: the cert has under 2 h left, or could not be read ($left)"; exit 4; }
echo "cert: ${left} s left"
mkdir "$OUT" || { echo "REFUSED: OUT_DIR exists or cannot be created"; exit 3; }
date -u +%FT%TZ > "$OUT/start_utc.txt"
echo "survey $PY_SHA wrapper $(shasum -a 256 "$0" | cut -d' ' -f1) depth $DEPTH expand_gib $GIB roots$ROOTS" > "$OUT/code.txt"
ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR -o ServerAliveInterval=60 \
    saul.nersc.gov "env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 3 /usr/bin/python3 -I -B - --depth $DEPTH --expand-gib $GIB$ROOTS" < "$PY" > "$OUT/raw.tsv" 2> "$OUT/raw.err" \
    || { echo "REFUSED: the connect failed; see raw.err"; exit 6; }
date -u +%FT%TZ > "$OUT/end_utc.txt"
python3 -I -B -c '
import sys
rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1])]
end = [r for r in rows if r[0] == "END"]
if len(end) != 1 or rows[-1][0] != "END":
    sys.exit("REFUSED: no single END line: the survey did not finish")
data = [r for r in rows if r[0] == "ROW"]
if int(end[0][1]) != len(data):
    sys.exit("REFUSED: END counts %s rows, found %d" % (end[0][1], len(data)))
GiB = 1 << 30
for kind in ("EXCLUDE", "PROTECTED", "EXCL"):
    for r in (r for r in rows if r[0] == kind):
        print("\t".join(r))
if not any(r[0] == "EXCLUDE" for r in rows):
    sys.exit("REFUSED: the output carries no exclusion list")
for depth in sorted({r[1] for r in data}, key=int):
    print("# depth %s (apparent GiB, files, newest mtime, path, newest file)" % depth)
    for r in sorted((r for r in data if r[1] == depth), key=lambda r: -int(r[2])):
        print("%10.1f\t%d\t%s\t%s\t%s" % (int(r[2]) / GiB, int(r[3]), r[4], r[6], r[5]))
errs = [r for r in rows if r[0] == "ERR"]
print("# errors %d; elapsed %s s" % (len(errs), end[0][3]))
for r in errs:
    print("ERR\t" + "\t".join(r[1:]))
' "$OUT/raw.tsv" > "$OUT/sorted.txt" 2> "$OUT/sorted.err" || { echo "REFUSED: $(tail -1 "$OUT/sorted.err")"; exit 7; }
head -40 "$OUT/sorted.txt"
