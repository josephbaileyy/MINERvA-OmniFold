#!/bin/bash
# The V3E card probe's fence check (fence-check-n2c.sh's method, the probe's own paths; G-V3E-3): every NERSC path the
# probe opens, lists or writes, tested against the union of
# cov2d_protected_paths in every production-config.ready.json at <ref> (equal, under, above), and every atime-named
# file at <ref> grepped for the probe's path fragments. covfix-pg is added to the protected list (cov2d's condition). Local and read-only (git show only). Exit 0 only with zero hits;
# any git show or JSON failure STOPs (exit 2), so a dropped config or atime file cannot read as clear.
# Usage: fence-check-card.sh <git ref>   (run inside the repository)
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
[ -s "$W/cfgs" ] && [ -s "$W/prot.raw" ] || { echo "STOP no production-config or no cov2d_protected_paths at $REF"; exit 2; }
echo /pscratch/sd/j/josephrb/covfix-pg >> "$W/prot.raw"
sort -u "$W/prot.raw" > "$W/prot"
git ls-tree -r --name-only "$REF" | grep -i atime > "$W/atime"
echo "configs $(wc -l < "$W/cfgs" | tr -d ' ') protected (union) $(wc -l < "$W/prot" | tr -d ' ') atime-named files $(wc -l < "$W/atime" | tr -d ' ')"
[ -s "$W/prot" ] && [ -s "$W/atime" ] || { echo "STOP empty protected or atime list"; exit 2; }
cat > "$W/paths" <<'P'
/pscratch/sd/j/josephrb/fdbias-v3e-g1802b-20261201
/pscratch/sd/j/josephrb/fdbias-v3e-g1802b-20261201/card-probe
/pscratch/sd/j/josephrb/fdbias-v3e-g1802b-20261201/card-probe-r2
/cvmfs/larsoft.opensciencegrid.org
/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_00_04a
/cvmfs/larsoft.opensciencegrid.org/products/genie_xsec/v3_00_04a/NULL/G1802b00000-k250-e1000
P
hits=0
while read -r p; do
  h=$(awk -v p="$p" '{q=$0; sub(/\/$/,"",q)} q==p {print "EQUAL " q} index(p, q "/")==1 {print "UNDER " q} index(q, p "/")==1 {print "ABOVE " q}' "$W/prot")
  if [ -n "$h" ]; then echo "HIT $p: $h"; hits=$((hits + 1)); else echo "clear $p"; fi
done < "$W/paths"
for pat in fdbias-v3e genie/v3_00_04a genie_xsec/v3_00_04a G1802b G18_02b; do
  n=0; while read -r f; do
    git show "$REF:$f" > "$W/blob" 2>/dev/null || { echo "STOP git show $f"; exit 2; }
    grep -qF -- "$pat" "$W/blob" && { n=$((n + 1)); echo "  atime HIT $pat in $f"; }
  done < "$W/atime"
  echo "atime $pat: $n file(s)"; hits=$((hits + n))
done
echo "FENCE $([ "$hits" = 0 ] && echo CLEAR || echo "HITS $hits")"
[ "$hits" = 0 ]
