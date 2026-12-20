# KI-108 closing read (ruling (b), owner eav139): READ-ONLY, sent as `bash -s` to a Perlmutter login node.
# It writes nothing remotely, submits nothing and reads no CFS path. Every path read is named here:
#   - the installed MAT/UnfoldUtils libraries, $O/*.so (S0 hashed them with `sha256sum "${OPT}"/lib/*.so`,
#     measurement-paper/phase1/mp1/build_mp1_s0.sh:47; pins docs/orchestration/state/measurement-paper/phase1/mp1/
#     receipts/s0_cluster_hashes.txt:23-30);
#   - the two S0 event-loop binaries the MP-1 S1 jobs ran ($B/bld_{mod,base}/runEventLoopOmniFold; the receipts in
#     docs/orchestration/state/measurement-paper/phase1/mp1/receipts/checks/ record md5 15b4789f... (mod) and
#     a6b85ec3... (base)).
# The comparison with the pins is done locally, after the OUT is committed; nothing here decides a verdict.
set -u
export LC_ALL=C
O=/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib
B=/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s0/build
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
echo "== LISTING $O/*.so (type, size, mtime epoch, link target)"
for f in "$O"/*.so; do
  if [ -L "$f" ]; then echo "LINK $f -> $(readlink -- "$f")"; fi
  stat -c '%F %s %Y %n' -- "$f" || echo "STAT-FAILED $f"
done
echo "== SHA256 $O/*.so (sha256sum follows links, as S0's build_mp1_s0.sh:47 did)"
sha256sum -- "$O"/*.so; echo "sha256sum rc=$?"
for v in mod base; do
  b=$B/bld_$v/runEventLoopOmniFold
  echo "== BINARY $v $b"
  stat -c '%F %s %Y %n' -- "$b" || { echo "STAT-FAILED $b"; continue; }
  md5sum -- "$b"; sha256sum -- "$b"
  echo "-- readelf -d -W (NEEDED, RUNPATH, RPATH)"
  readelf -d -W -- "$b" | grep -E '\((NEEDED|RUNPATH|RPATH)\)'; echo "readelf rc=${PIPESTATUS[0]}"
  echo "-- ldd under env -i (an EMPTY environment: no LD_LIBRARY_PATH; the job's setup_salloc_env.sh may add one)"
  env -i /usr/bin/ldd -- "$b"; echo "ldd rc=$?"
done
echo "end=$(date -u +%FT%TZ)"
