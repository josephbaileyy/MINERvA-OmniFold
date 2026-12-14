#!/bin/bash
# run_plants_4.sh -- the FULL stage0fetch2 plant suite as 4 index shards (plants_stage0fetch2.py --run --shard i/4),
# every shard running the baseline + fail-closed controls against ONE frozen jobs snapshot (the director 2026-12-12 (a)-(c)).
# Usage: SNAPSHOT=/path/status.txt ./run_plants_4.sh
#        (test only: RUNNER_TEST=1 PLANTS_ONLY=$'name1\nname2' -- the summary then says TEST, never a full-run result)
# NEEDS THE OPS SLOT. Fails closed: missing shard / rc!=0 / baseline not "SNAPSHOT <sha> captured <utc> CLEAR" in EACH
# shard / a plant id run twice, never, or in the wrong shard (diffed against a separate `plants --list`) -> RESULT: STOP, exit 1.
set -u -o pipefail
HERE=/Users/josephbailey/cov2d-ops/scratchpad-20261212/fence-stage0fetch2
PY=/opt/homebrew/bin/python3
M=2b54c033e69656e5c6a390aee5c372b110dce0f8
REPO=/Users/josephbailey/local-research/MINERvA-OmniFold
N=4
EXPECT_FULL=537
die() { echo "RESULT: STOP ($*)"; exit 1; }

[ -n "${SNAPSHOT:-}" ] && [ -f "$SNAPSHOT" ] || die "SNAPSHOT=<status.txt> is not a regular file"
SNAPSHOT=$(cd "$(dirname "$SNAPSHOT")" && pwd)/$(basename "$SNAPSHOT")
[ "$("$PY" -c 'import sys; print("%d.%d" % sys.version_info[:2])')" = "3.14" ] || die "$PY is not python 3.14"
[ "$(git -C "$REPO" rev-parse "$M^{commit}" 2>/dev/null)" = "$M" ] || die "M $M is not a commit in $REPO"
if [ -n "${PLANTS_ONLY:-}" ] && [ "${RUNNER_TEST:-}" != 1 ]; then die "PLANTS_ONLY set without RUNNER_TEST=1"; fi
if [ "${RUNNER_TEST:-}" = 1 ] && [ -z "${PLANTS_ONLY:-}" ]; then die "RUNNER_TEST=1 without PLANTS_ONLY"; fi
START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
OUT=$HERE/plants-run-$(date -u +%Y%m%dT%H%M%SZ)$([ "${RUNNER_TEST:-}" = 1 ] && echo -TEST)
mkdir "$OUT" || die "out dir $OUT exists or cannot be made (never reuse an out dir)"
SNAP_SHA=$(shasum -a 256 "$SNAPSHOT" | awk '{print $1}')
FENCE_SHA=$(shasum -a 256 "$HERE/fence_stage0fetch2.py" | awk '{print $1}')
PLANTS_SHA=$(shasum -a 256 "$HERE/plants_stage0fetch2.py" | awk '{print $1}')
SELF_SHA=$(shasum -a 256 "$0" | awk '{print $1}')
TRACKED=no
git -C "$(dirname "$SNAPSHOT")" ls-files --error-unmatch "$SNAPSHOT" >/dev/null 2>&1 && TRACKED=yes
{ echo "start $START M $M"; echo "snapshot $SNAPSHOT sha256 $SNAP_SHA tracked-in-git $TRACKED"
  echo "fence $FENCE_SHA plants $PLANTS_SHA runner $SELF_SHA"; } > "$OUT/run-header.txt"
cat "$OUT/run-header.txt"
# the FULL plant id list, from a separate static run (no fence run): the union of the shards is diffed against it
( cd "$HERE" && "$PY" "$HERE/plants_stage0fetch2.py" "$M" --list ) > "$OUT/plant-ids.txt" || die "plants --list failed"
[ "$(grep -c '^PLANTID' "$OUT/plant-ids.txt")" = "$EXPECT_FULL" ] || die "plants --list does not give $EXPECT_FULL ids"

PIDS=""
i=0
while [ $i -lt $N ]; do
  ( cd "$HERE" && exec env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 19 \
      "$PY" "$HERE/plants_stage0fetch2.py" "$M" --run --shard "$i/$N" --jobs-snapshot "$SNAPSHOT" ) \
      > "$OUT/shard-$i.out" 2>&1 &
  PIDS="$PIDS $!"
  echo "shard $i/$N pid $! -> $OUT/shard-$i.out"
  i=$((i + 1))
done
i=0
for p in $PIDS; do
  wait "$p"; echo $? > "$OUT/shard-$i.rc"; i=$((i + 1))
done
END=$(date -u +%Y-%m-%dT%H:%M:%SZ)

"$PY" - "$OUT" "$N" "$SNAPSHOT" "$SNAP_SHA" "$EXPECT_FULL" "${RUNNER_TEST:-0}" "$START" "$END" "$FENCE_SHA" "$PLANTS_SHA" <<'PYEOF' | tee "$OUT/SUMMARY.txt"
import hashlib, os, re, sys
out, n, snap, snap_sha, expect_full, test, start, end, fsha, psha = sys.argv[1:]
n, test, expect_full = int(n), test == "1", int(expect_full)
stop = []
caps = re.findall(r"^status host=\S+ utc=(\S+) ", open(snap).read(), re.M)
cap = caps[0] if len(caps) == 1 else None
if cap is None:
    stop.append("snapshot has %d capture lines" % len(caps))
want_base = "baseline rc=0 ['RESULT: SNAPSHOT %s captured %s CLEAR']" % (snap_sha, cap)
full = {}
for l in open(os.path.join(out, "plant-ids.txt")).read().splitlines():
    _, k, name = l.split("\t", 2)
    full[int(k)] = name
if sorted(full) != list(range(expect_full)) or len(set(full.values())) != expect_full:
    stop.append("plants --list is not ids 0..%d with distinct names" % (expect_full - 1))
only = [x for x in os.environ.get("PLANTS_ONLY", "").split("\n") if x]
sel = {k for k, v in full.items() if v in only} if test else set(full)
if test and len(sel) != len(only):
    stop.append("PLANTS_ONLY names %d plants, %d found in --list" % (len(only), len(sel)))
sel_hash = hashlib.sha256("\n".join(full[k] for k in sorted(sel)).encode()).hexdigest()
print("start %s end %s | fence %s plants %s" % (start, end, fsha, psha))
print("snapshot %s sha256 %s captured %s" % (snap, snap_sha, cap))
seen, own, counts = {}, 0, []
for i in range(n):
    f, rf = os.path.join(out, "shard-%d.out" % i), os.path.join(out, "shard-%d.rc" % i)
    if not (os.path.isfile(f) and os.path.isfile(rf)):
        stop.append("shard %d: out or rc file missing" % i)
        counts.append(0)
        continue
    rc = open(rf).read().strip()
    L = open(f).read().splitlines()
    base = [l for l in L if l.startswith("baseline rc=")]
    fc = [l for l in L if "fail-closed: prot with 35 lines" in l]
    js = [l for l in L if l.startswith("JOBS-SNAPSHOT ")]
    hd = [l for l in L if l.startswith("SHARD %d/%d | controls:" % (i, n))]
    ss = [l for l in L if l.startswith("SHARDSET ")]
    res = [l for l in L if l.startswith("RESULT:")]
    b_ok = base == [want_base]
    f_ok = len(fc) == 1 and fc[0].startswith("OK ")
    if rc != "0": stop.append("shard %d rc=%s" % (i, rc))
    if not b_ok: stop.append("shard %d baseline %r is not %r" % (i, base, want_base))
    if not f_ok: stop.append("shard %d fail-closed control %r" % (i, fc))
    if not (len(js) == 1 and (" sha256 %s " % snap_sha) in js[0]): stop.append("shard %d JOBS-SNAPSHOT line %r" % (i, js))
    if hd != ["SHARD %d/%d | controls: baseline OK fail-closed OK" % (i, n)]: stop.append("shard %d header %r" % (i, hd))
    if res != ["RESULT: ALL PLANTS TRIPPED"]: stop.append("shard %d RESULT %r" % (i, res))
    if ss != ["SHARDSET %d sha256 %s" % (len(sel), sel_hash)]: stop.append("shard %d plant list %r differs from --list" % (i, ss))
    ids = []
    for l in L:
        if l.startswith("SHARDROW\t"):
            _, k, st, name = l.split("\t", 3)
            k = int(k)
            ids.append(k)
            if full.get(k) != name: stop.append("shard %d id %d name %r != --list %r" % (i, k, name, full.get(k)))
            if k in seen: stop.append("plant id %d run twice (shards %d and %d)" % (k, seen[k][0], i))
            seen[k] = (i, st)
            if st != "OK": stop.append("plant id %d %s" % (k, st))
            own += st == "OK"
    want_ids = sorted(k for k in sel if k % n == i)
    counts.append(len(ids))
    if sorted(ids) != want_ids:
        stop.append("shard %d ids differ from its index set: missing %s extra %s"
                    % (i, sorted(set(want_ids) - set(ids)), sorted(set(ids) - set(want_ids))))
    print("shard %d: rc=%s plants %d (want %d) baseline %s fail-closed %s out sha256 %s" % (i, rc, len(ids), len(want_ids),
          "CLEAR" if b_ok else "BAD", "OK" if f_ok else "BAD", hashlib.sha256(open(f, "rb").read()).hexdigest()))
    print("  ids: %s" % " ".join(map(str, sorted(ids))))
missing, extra = sorted(sel - set(seen)), sorted(set(seen) - sel)
print("per-shard counts %s sum %d | total %d plants (%d checks with the 2 controls; control runs %d)"
      % (counts, sum(counts), len(sel), len(sel) + 2, 2 * n))
print("union vs --list: missing %s extra %s | own-gate %d/%d" % (missing, extra, own, len(sel)))
if sum(counts) != len(sel): stop.append("per-shard counts sum %d != %d" % (sum(counts), len(sel)))
if missing or extra: stop.append("union differs from --list: missing %s extra %s" % (missing, extra))
if own != len(sel): stop.append("own-gate %d/%d" % (own, len(sel)))
if not test and len(sel) != expect_full: stop.append("total %d != %d" % (len(sel), expect_full))
for x in stop:
    print("STOP: " + x)
if stop:
    print("RESULT: STOP")
elif test:
    print("RESULT: TEST PASS (subset of %d only; NOT a full plant run)" % len(sel))
else:
    print("RESULT: ALL %d PLANTS TRIPPED (own gate) + BASELINE SNAPSHOT %s captured %s CLEAR + FAIL-CLOSED OK IN EACH OF %d SHARDS"
          % (expect_full, snap_sha, cap, n))
sys.exit(1 if stop else 0)
PYEOF
RC=$?
echo "summary $OUT/SUMMARY.txt sha256 $(shasum -a 256 "$OUT/SUMMARY.txt" | awk '{print $1}')"
exit $RC
