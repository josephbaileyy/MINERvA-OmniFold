#!/bin/bash
# run_missproof.sh -- the director's bar for the 19 MISSes of plants-run-20261212T225154Z (plants 72c96be8; SUMMARY 610fd89b,
# own-gate 518/537). Run in an ops slot, laptop otherwise quiet. Three runs in parallel (nice 19, BLAS=1, py 3.14, M 2b54c033):
#  R1  (MISS b, the plant UNCHANGED): proof-miss-20261213/ = fence a2e2969f + prot.txt + plants 72c96be8 (the full run's),
#      plant 78 only, against status-SYNTHETIC-63052658-live.txt (329f42b5 = the real 6f8cf35b + one RUNNING
#      63052658|eav139_b3p row in sacct and in squeue --me). PASS = that plant's row is OK (its own target gate fired).
#  R1b (MISS b, the plant FIXED): the fixed plants, plant 78 only, against the same SYNTHETIC 329f42b5. PASS = row OK.
#  R2  (all 19 fixes, REAL snapshot 6f8cf35b): the fixed plants, PLANTS_ONLY = ids 78 231 370 + the 16 R4/R5 behaviour
#      plants 452..497 (names taken from the fixed plants' own --list). Fixes: 78 FORCE_LIVE_ADD; 231 want = the fence row
#      for its line; 370 want = send_stage0.sh:19 (run 2's TOP line); the 16: a mute never silences the plant's own want
#      (R2MUTE "R4"/"R5" matched "R4/R5 login probe ..."). PASS = rc 0, all 19 rows OK, baseline SNAPSHOT 6f8cf35b... CLEAR,
#      fail-closed OK, RESULT: ALL PLANTS TRIPPED.
# Any pin mismatch, missing output or failed criterion -> RESULT: STOP, exit 1.
set -u -o pipefail
FD=/Users/josephbailey/cov2d-ops/scratchpad-20261212/fence-stage0fetch2
P=$FD/proof-miss-20261213
PY=/opt/homebrew/bin/python3
M=2b54c033e69656e5c6a390aee5c372b110dce0f8
REAL=/Users/josephbailey/cov2d-ops/scratchpad-20261212/status-passes/status-20261212T224804Z/status.txt
SYN=$P/status-SYNTHETIC-63052658-live.txt
IDS="78 231 370 452 454 456 457 466 467 478 482 483 484 486 489 490 494 496 497"
die() { echo "RESULT: STOP ($*)"; exit 1; }
pin() { [ "$(shasum -a 256 "$1" | awk '{print $1}')" = "$2" ] || die "$1 is not $2"; }
pin "$FD/fence_stage0fetch2.py" a2e2969f387fa05a369d234c3bf3541cd958fcd6ac7703e458c4c0791174058c
pin "$P/fence_stage0fetch2.py"  a2e2969f387fa05a369d234c3bf3541cd958fcd6ac7703e458c4c0791174058c
pin "$P/prot.txt" "$(shasum -a 256 "$FD/prot.txt" | awk '{print $1}')"
pin "$P/plants_stage0fetch2.py" 72c96be80232ac05ed29fa9d44d7d5be52bc78a7823e4eb7817d6a7cb857b35d
pin "$FD/plants_stage0fetch2.py" 3527d53c1ade4b7dccc0cad102f8d32e2064366d3b159754917c66ff8d62a94b
pin "$REAL" 6f8cf35b3cbe91df0a81827870971625a912270612bf31418192c2dcfbeb544c
pin "$SYN" 329f42b598afb61f959b984bad76dec1ffc150a99f50a5be89a01515af850fc3
[ "$("$PY" -c 'import sys; print("%d.%d" % sys.version_info[:2])')" = "3.14" ] || die "$PY is not 3.14"
TS=$(date -u +%Y%m%dT%H%M%SZ)
O1=$P/R1-unchanged-b-on-synthetic-$TS.out
O1B=$P/R1b-fixed-b-on-synthetic-$TS.out
O2=$FD/plants-rerun19-fixed-on-real-$TS.out
NAMES=$FD/plants-rerun19-names-$TS.txt
if [ -e "$O1" ] || [ -e "$O1B" ] || [ -e "$O2" ] || [ -e "$NAMES" ]; then die "an out file exists"; fi
# names by id from the FIXED plants' own static list (no fence run); the unchanged copy's list must give the same names
( cd "$FD" && "$PY" plants_stage0fetch2.py "$M" --list ) > "$NAMES.list" || die "--list (fixed) failed"
"$PY" - "$NAMES.list" "$NAMES" $IDS <<'PYEOF' || die "id -> name map"
import sys
lst, out, ids = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3:]]
m = {int(l.split("\t")[1]): l.split("\t", 2)[2] for l in open(lst).read().splitlines()}
assert len(m) == 537 and all(i in m for i in ids) and len(set(ids)) == 19
open(out, "w").write("\n".join(m[i] for i in ids) + "\n")
PYEOF
NB=$(sed -n 1p "$NAMES")
[ "$NB" = "live job reads bkg_dump while the BKG ITEM is broken" ] || die "id 78 is not the b plant: $NB"
echo "start $(date -u +%FT%TZ) load: $(uptime)"
( cd "$P" && exec env PLANTS_ONLY="$NB" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 19 \
    "$PY" "$P/plants_stage0fetch2.py" "$M" --run --jobs-snapshot "$SYN" ) > "$O1" 2>&1 &
P1=$!
( cd "$FD" && exec env PLANTS_ONLY="$NB" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 19 \
    "$PY" "$FD/plants_stage0fetch2.py" "$M" --run --jobs-snapshot "$SYN" ) > "$O1B" 2>&1 &
P1B=$!
( cd "$FD" && exec env PLANTS_ONLY="$(cat "$NAMES")" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 19 \
    "$PY" "$FD/plants_stage0fetch2.py" "$M" --run --jobs-snapshot "$REAL" ) > "$O2" 2>&1 &
P2=$!
wait $P1; R1=$?
wait $P1B; R1B=$?
wait $P2; R2=$?
echo "end $(date -u +%FT%TZ) load: $(uptime)"
"$PY" - "$O1" "$R1" "$O1B" "$R1B" "$O2" "$R2" "$NAMES" <<'PYEOF'
import hashlib, sys
o1, r1, o1b, r1b, o2, r2, names = sys.argv[1:]
names = [x for x in open(names).read().split("\n") if x]
stop = []
def rows(t, name):
    return [l for l in t.splitlines() if l[:5] in ("OK   ", "MISS ") and l[5:].startswith(name + " ")]
def show(tag, o, r):
    t = open(o).read()
    print("%s rc=%s out %s sha256 %s" % (tag, r, o, hashlib.sha256(t.encode()).hexdigest()))
    for l in t.splitlines():
        if l.startswith(("JOBS-SNAPSHOT", "baseline", "OK   fail", "MISS fail", "RESULT", "plants:")): print("  " + l[:300])
    return t
for tag, o, r in (("R1 (unchanged b, synthetic)", o1, r1), ("R1b (fixed b, synthetic)", o1b, r1b)):
    t = show(tag, o, r)
    b = rows(t, names[0])
    print("  b row: %r" % b)
    if len(b) != 1 or not b[0].startswith("OK "): stop.append("%s: the b plant did not hit its target gate with 63052658 live" % tag)
t2 = show("R2 (19 fixed, real)", o2, r2)
L2 = t2.splitlines()
want = "baseline rc=0 ['RESULT: SNAPSHOT 6f8cf35b3cbe91df0a81827870971625a912270612bf31418192c2dcfbeb544c captured 2026-12-12T22:48:16Z CLEAR']"
if r2 != "0": stop.append("R2 rc=%s" % r2)
if [l for l in L2 if l.startswith("baseline rc=")] != [want]: stop.append("R2 baseline")
if not any(l.startswith("OK   fail-closed: prot with 35 lines") for l in L2): stop.append("R2 fail-closed control")
ok = 0
for nm in names:
    r = rows(t2, nm)
    print("  %r" % (r[0][:150] if len(r) == 1 else r))
    if len(r) != 1 or not r[0].startswith("OK "): stop.append("R2: %s not OK" % nm)
    else: ok += 1
print("R2 rows OK %d/%d" % (ok, len(names)))
if [l for l in L2 if l.startswith("RESULT:")] != ["RESULT: ALL PLANTS TRIPPED"]: stop.append("R2 RESULT")
for x in stop: print("STOP: " + x)
print("RESULT: STOP" if stop else "RESULT: PROOF PASS (R1: unchanged b hits its gate with 63052658 live; R1b: fixed b too; R2: all 19 fixed OK on the real snapshot)")
sys.exit(1 if stop else 0)
PYEOF
