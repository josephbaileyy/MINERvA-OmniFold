"""Write connect_cleanup.sh from arrays-a's connect_arrays_a.sh: each edit an exact, once-only replacement (fails loudly).
The gates, cert reads, power and portability blocks and snapshot are carried unchanged; step has one change (rev 5,
D10: a step whose rc file cannot be written never returns 0). Besides that only the header, the
OUT root, the two scripts sent and their pins, the modes and the blinding scan differ (connect-vs-arrays-a.diff is the
whole difference). Run: python3 -B mk_connect.py <repo root>; then fill_cleanup_pins.py."""
import re
import sys
from pathlib import Path

repo = Path(sys.argv[1])
E = repo / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
src = (E / "arrays-a-20261210/connect_arrays_a.sh").read_text()
lines = src.split("\n")
i = lines.index("set -u")
header = '''#!/bin/bash
# The deploy cleanup launcher (deploy-cleanup-20261220; DIR-RULING-PSCRATCH-INODES-1220 (2)): ONE attached connect to
# saul per call. A copy of arrays-a's connect_arrays_a.sh whose gates and snapshot are carried unchanged; step has one
# change (rev 5, D10: if s-rc.txt cannot be written it returns ssh's rc, or 8 if that was 0). Besides that only
# the modes, the scripts sent and their pins, the OUT root and the blinding scan differ (the committed
# connect-vs-arrays-a.diff is the whole difference).
#   connect_cleanup.sh <sha256 of this file named in the GO> <cov2d window token> list   [--check-only]
#   connect_cleanup.sh <sha256 of this file named in the GO> <cov2d window token> delete [--check-only]
# list sends list_deploy.sh (read-only, count-only) and delete sends delete_deploy.sh, each as
# `env -i PATH=/usr/bin:/bin HOME=/tmp timeout ... bash --noprofile --norc -s <mode>` on a login node: no sbatch, no
# hsi, no CFS; every NERSC path either script names is one of three PW literals plus "/deploy". Each script goes on
# stdin as the private snapshot whose bytes were hashed against its pin; nothing else is sent. ssh runs with NO config
# file (-F /dev/null). Runs only on the director's GO for THIS file's sha and that mode, inside cov2d's held window.
# BLINDING: the snapshot sent is scanned for a ".tape" path component; a hit or a scan that cannot run refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (stdout), s.err, s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. The OUT is committed before it is read.'''
text = header + "\n" + "\n".join(lines[i:])


def once(old, new):
    global text
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"edit not unique ({n}): {old[:80]!r}")
    text = text.replace(old, new)


once("OUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-arrays-a", "OUTROOT=/Users/josephbailey/ibu-chi-data/deploy-cleanup")
once("SL=$HERE/login_arrays_a.sh\nSF=$HERE/fetch_arrays_a.sh", "SL=$HERE/list_deploy.sh\nSF=$HERE/delete_deploy.sh")
once(re.search(r"^SL_SHA=[0-9a-f]{64}$", text, re.M).group(0), "SL_SHA=" + "0" * 64)
once(re.search(r"^SF_SHA=[0-9a-f]{64}$", text, re.M).group(0), "SF_SHA=" + "0" * 64)
start = 'GOSHA=${1:-}; TOKEN=${2:-}; MODE=${3:-}\nPS=/pscratch/sd/j/josephrb\ncase "$MODE" in\n'
a = text.index(start) + len(start)
b = text.index("\nesac\n", a)
modes = '''  list)   [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> list [--check-only]"; exit 2; }
          FLAG=${4:-}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1200
          RCMD="exec env -i PATH=/usr/bin:/bin HOME=/tmp timeout -k 10 900 nice -n 19 bash --noprofile --norc -s list" ;;
  delete) [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> delete [--check-only]"; exit 2; }
          FLAG=${4:-}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200
          RCMD="exec env -i PATH=/usr/bin:/bin HOME=/tmp timeout -k 10 900 nice -n 19 bash --noprofile --norc -s delete" ;;
  *) echo "REFUSED: usage: <sha> <token> list | delete [--check-only]"; exit 2 ;;'''
text = text[:a] + modes + text[b:]
bs = 'if [ "$MODE" != fetch ]; then\n  ROOT=$(cd "$REPOROOT" && pwd -P)'
be = '  echo "blinding: $nt bound package files and the login snapshot name no .tape path"\nfi\n'
a = text.index(bs)
b = text.index(be, a) + len(be)
assert text.count(bs) == 1 and text.count(be) == 1
blind = '''hit=$(/usr/bin/grep -nE "$TAPE_RE" "$SNAP"); rc=$?
[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: the snapshot names a .tape path or cannot be scanned (grep rc $rc): ${hit:0:300}"; exit 6; }
echo "blinding: the snapshot names no .tape path"
'''
text = text[:a] + blind + text[b:]
once('  echo "$rc" > "$OUT/$x-rc.txt"\n',
     '  echo "$rc" > "$OUT/$x-rc.txt" || { echo "STOP step $x: ssh_rc=$rc, and $OUT/$x-rc.txt could not be written"; '
     '[ "$rc" -ne 0 ] && return "$rc"; return 8; }\n')
out = E / "deploy-cleanup-20261220/connect_cleanup.sh"
out.write_text(text)
out.chmod(0o755)
print("wrote", out)
