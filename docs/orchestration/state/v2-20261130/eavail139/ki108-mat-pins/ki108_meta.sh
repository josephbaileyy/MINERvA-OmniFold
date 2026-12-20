# KI-108 connect 1 of 2, METADATA ONLY (cov2d's two-connect class, 2026-12-20; owner eav139): sent as `bash -s` to a
# Perlmutter login node. It writes nothing remotely, submits nothing and reads no CFS path. It reads no library
# content: `readlink -f` resolves each opt/lib/*.so name without opening the file. The only files it opens are the two
# S0 event-loop binaries (`readelf -d -W`: their dynamic section), which cov2d's count-only look found unprotected.
# Its OUT (the resolved targets, NEEDED, RUNPATH/RPATH) is what cov2d count-checks and pins before connect 2
# (ki108_remote.sh: the content read) may run.
set -u
export LC_ALL=C
O=/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib
B=/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s0/build
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
echo "== RESOLVED $O/*.so (readlink -f; no content read)"
for f in "$O"/*.so; do
  t=$(readlink -f -- "$f") || t="RESOLVE-FAILED"
  echo "SO $f | $t"
done
for v in mod base; do
  b=$B/bld_$v/runEventLoopOmniFold
  t=$(readlink -f -- "$b") || t="RESOLVE-FAILED"
  echo "== BINARY $v $b | $t"
  echo "-- readelf -d -W (NEEDED, RUNPATH, RPATH)"
  readelf -d -W -- "$b" | grep -E '\((NEEDED|RUNPATH|RPATH)\)'; echo "readelf rc=${PIPESTATUS[0]}"
done
echo "end=$(date -u +%FT%TZ)"
