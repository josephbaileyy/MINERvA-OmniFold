"""Write connect_rebind.sh from connect_arrays_a.sh: each edit is an exact, once-only replacement (fails loudly)."""
import sys
from pathlib import Path
repo = Path(sys.argv[1])
E = repo / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
src = (E / "arrays-a-20261210/connect_arrays_a.sh").read_text()
lines = src.split("\n")
# header: lines up to "set -u" replaced
i = lines.index("set -u")
header = '''#!/bin/bash
# The laterals139 stage-1 launcher (laterals139-rebind-20261215): ONE attached connect to saul per call. A copy of
# arrays-a's connect_arrays_a.sh whose gates, snapshot and step are carried unchanged; only the modes, the scripts
# sent and their pins, the PW names, the OUT root and the blinding scan's rows differ (the committed
# connect-vs-arrays-a.diff is the whole difference).
#   connect_rebind.sh <sha256 of this file named in the GO> <cov2d window token> run   <M> [--check-only]
#   connect_rebind.sh <sha256 of this file named in the GO> <cov2d window token> fetch <PW name> [--check-only]
# run sends login_rebind.sh as `bash -s <M> run` (ONE gpu_debug job of m3246_g that re-pairs the ten binding-2 lateral
# backgrounds and the three run periods' (PA, PB, PC) to their 139.57 npz in a NEW PW $PS/ensemble-rebind139-<UTC>); fetch sends fetch_rebind.sh as
# `bash -s fetch <PW name>` (read-only: records, logs, sacct, SHA256SUMS; no npz). Each script goes on stdin as the
# private snapshot whose bytes were hashed against its pin; nothing else is sent. ssh runs with NO config file
# (-F /dev/null). Runs only on the director's GO for THIS file's sha and that mode (and its M), inside cov2d's held
# window.
# BLINDING (the director's binding rule, 2026-12-08): no job may read anything under a staged root's .tape. Before
# a run connects, every file the login snapshot binds under this package (bound.sha256 rows under
# laterals139-rebind-20261215/) is hashed against its bound digest in this checkout and scanned, with the snapshot
# itself, for a ".tape" path component; a hit, a digest mismatch, no bound package rows, or a scan that cannot run
# refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (stdout), s.err, s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. The OUT is committed before it is read.'''
text = header + "\n" + "\n".join(lines[i:])

def once(old, new):
    global text
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"edit not unique ({n}): {old[:80]!r}")
    text = text.replace(old, new)

once("OUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-arrays-a", "OUTROOT=/Users/josephbailey/ibu-chi-data/laterals139-rebind")
once("SL=$HERE/login_arrays_a.sh\nSF=$HERE/fetch_arrays_a.sh", "SL=$HERE/login_rebind.sh\nSF=$HERE/fetch_rebind.sh")
# pins (filled by fill_rebind_pins.py)
import re
sl = re.search(r"^SL_SHA=[0-9a-f]{64}$", text, re.M).group(0)
sf = re.search(r"^SF_SHA=[0-9a-f]{64}$", text, re.M).group(0)
once(sl, "SL_SHA=" + "0" * 64)
once(sf, "SF_SHA=" + "0" * 64)
# the modes block: from 'case "$MODE" in' (first, after GOSHA line) to the first 'esac' after it
a = text.index('GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}\nPS=/pscratch/sd/j/josephrb\ncase "$MODE" in\n')
a += len('GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}\nPS=/pscratch/sd/j/josephrb\ncase "$MODE" in\n')
b = text.index("\nesac\n", a)
modes = '''  run)    [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> run <M> [--check-only]"; exit 2; }
          M=$4; FLAG=${5:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1800
          [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: M is not 40 hex"; exit 2; }
          RCMD="exec timeout -k 150 1500 nice -n 19 bash -s $M run" ;;
  fetch)  [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> fetch <PW name> [--check-only]"; exit 2; }
          PWN=$4; FLAG=${5:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200
          [[ "$PWN" =~ ^ensemble-rebind139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "REFUSED: not a rebind139 PW name"; exit 2; }
          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch $PWN" ;;
  *) echo "REFUSED: usage: <sha> <token> run <M> | fetch <PW name> [--check-only]"; exit 2 ;;'''
text = text[:a] + modes + text[b:]
once('index($2, "/ensemble-20261207/arrays-a-20261210/")', 'index($2, "/ensemble-20261207/laterals139-rebind-20261215/")')
out = E / "laterals139-rebind-20261215/connect_rebind.sh"
out.parent.mkdir(exist_ok=True)
out.write_text(text)
out.chmod(0o755)
print("wrote", out)
