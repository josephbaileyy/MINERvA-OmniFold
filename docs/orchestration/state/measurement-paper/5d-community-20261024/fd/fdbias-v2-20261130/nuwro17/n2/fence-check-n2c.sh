#!/bin/bash
# N2c's fence check (T11; fence-check-n2cdiag.sh with N2c's paths added): every NERSC path the job or its connects open, list or write, tested against the union of
# cov2d_protected_paths in every production-config.ready.json at <ref> (equal, under, above), and every atime-named
# file at <ref> grepped for the N2 path fragments. Local and read-only (git show only). Exit 0 only with zero hits;
# any git show or JSON failure STOPs (exit 2), so a dropped config or atime file cannot read as clear.
# Usage: fence-check-n2c.sh <git ref>   (run inside the repository)
set -u
REF=${1:?git ref}
W=$(mktemp -d); trap 'rm -r "$W"' EXIT
git rev-parse --verify -q "$REF^{commit}" > /dev/null || { echo "STOP bad ref $REF"; exit 2; }
echo "ref $REF = $(git rev-parse "$REF")"
git ls-tree -r --name-only "$REF" | grep -E 'production-config\.ready\.json$' > "$W/cfgs"
while read -r c; do
  git show "$REF:$c" > "$W/cfg.json" || { echo "STOP git show $c"; exit 2; }
  python3 -I -c 'import json,re,sys; p=json.load(open(sys.argv[1]))["cov2d_protected_paths"]; assert isinstance(p,list) and all(isinstance(x,str) and x.startswith("/") for x in p), p; print("\n".join(re.sub("/+","/",x) for x in p))' "$W/cfg.json" >> "$W/prot.raw" \
    || { echo "STOP cov2d_protected_paths unreadable in $c"; exit 2; }
done < "$W/cfgs"
sort -u "$W/prot.raw" > "$W/prot"
git ls-tree -r --name-only "$REF" | grep -i atime > "$W/atime"
echo "configs $(wc -l < "$W/cfgs" | tr -d ' ') protected (union) $(wc -l < "$W/prot" | tr -d ' ') atime-named files $(wc -l < "$W/atime" | tr -d ' ')"
[ -s "$W/prot" ] && [ -s "$W/atime" ] || { echo "STOP empty protected or atime list"; exit 2; }
cat > "$W/paths" <<'P'
/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130/run
/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130/run-n2b
/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130/run-n2c
/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130/run-n2c/compat
/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130/products
/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130/products/.upsfiles
/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130/products/.upsfiles/dbconfig
/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130/dl/nuwro17.tar.bz2
/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/flux_mefhc_numu_nuwro.root
/global/homes/j/josephrb/.genie_compatlibs
/global/u1/j/josephrb/.genie_compatlibs
/global/u2/j/josephrb/.genie_compatlibs
/cvmfs/larsoft.opensciencegrid.org/products
/cvmfs/larsoft.opensciencegrid.org/products/.upsfiles/dbconfig
/cvmfs/larsoft.opensciencegrid.org/products/ups/v6_0_8/Linux64bit+2.6-2.12/bin/ups
/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3/usr/lib64
/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3/lib64
/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3/usr/lib64/liblzma.so.0.0.0
/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3/lib64/libpcre.so.0.0.1
/cvmfs/larsoft.opensciencegrid.org/products/root/v6_06_08/Linux64bit+2.6-2.12-e10-nu-prof/lib/libCore.so
/cvmfs/larsoft.opensciencegrid.org/products/root/v6_06_08/Linux64bit+3.10-2.17-e10-nu-prof/lib/libCore.so
/lib64
/usr/lib64
P
hits=0
while read -r p; do
  h=$(awk -v p="$p" '{q=$0; sub(/\/$/,"",q)} q==p {print "EQUAL " q} index(p, q "/")==1 {print "UNDER " q} index(q, p "/")==1 {print "ABOVE " q}' "$W/prot")
  if [ -n "$h" ]; then echo "HIT $p: $h"; hits=$((hits + 1)); else echo "clear $p"; fi
done < "$W/paths"
for pat in fdbias-nuwro17 flux_mefhc_numu_nuwro 3d-unfolding/genie genie_compatlibs sl6_fnal_python3 larsoft.opensciencegrid; do
  n=0; while read -r f; do
    git show "$REF:$f" > "$W/blob" 2>/dev/null || { echo "STOP git show $f"; exit 2; }
    grep -qF -- "$pat" "$W/blob" && { n=$((n + 1)); echo "  atime HIT $pat in $f"; }
  done < "$W/atime"
  echo "atime $pat: $n file(s)"; hits=$((hits + n))
done
echo "FENCE $([ "$hits" = 0 ] && echo CLEAR || echo "HITS $hits")"
[ "$hits" = 0 ]
