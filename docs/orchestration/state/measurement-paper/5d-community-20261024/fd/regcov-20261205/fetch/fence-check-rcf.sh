#!/bin/bash
# REGCOV fetch: the full read set (32 files + every ancestor directory), tested like fence-check-crd.sh: union of
# cov2d_protected_paths in every production-config.ready.json at <ref>, plus covfix-pg; equal/under/above; every
# atime-named file grepped for the read set's fragments. git show only; any failure STOPs (exit 2).
# Usage: fence-check-rcf.sh <ref> <fetch-list.sha256> [code files to closure-grep...]
set -u
REF=${1:?ref}; L=${2:?fetch list}; shift 2
W=$(mktemp -d); trap 'rm -r "$W"' EXIT
git rev-parse --verify -q "$REF^{commit}" > /dev/null || { echo "STOP bad ref $REF"; exit 2; }
echo "ref $REF = $(git rev-parse "$REF"); list $(shasum -a 256 "$L" | cut -c1-64)"
git ls-tree -r --name-only "$REF" | grep -E 'production-config\.ready\.json$' > "$W/cfgs"
while read -r c; do
  git show "$REF:$c" > "$W/cfg.json" || { echo "STOP git show $c"; exit 2; }
  python3 -I -c 'import json,re,sys; p=json.load(open(sys.argv[1]))["cov2d_protected_paths"]; assert isinstance(p,list) and all(isinstance(x,str) and x.startswith("/") for x in p), p; print("\n".join(re.sub("/+","/",x) for x in p))' "$W/cfg.json" >> "$W/prot.raw" \
    || { echo "STOP cov2d_protected_paths unreadable in $c"; exit 2; }
done < "$W/cfgs"
[ -s "$W/cfgs" ] && [ -s "$W/prot.raw" ] || { echo "STOP no configs or no protected paths"; exit 2; }
echo /pscratch/sd/j/josephrb/covfix-pg >> "$W/prot.raw"
sed 's:/$::' "$W/prot.raw" | sort -u > "$W/prot"
git ls-tree -r --name-only "$REF" | grep -i atime > "$W/atime"
echo "configs $(wc -l < "$W/cfgs" | tr -d ' ') protected (union) $(wc -l < "$W/prot" | tr -d ' ') atime-named files $(wc -l < "$W/atime" | tr -d ' ')"
[ -s "$W/prot" ] && [ -s "$W/atime" ] || { echo "STOP empty list"; exit 2; }
awk 'NF==2 && $1 ~ /^[0-9a-f]{64}$/ && $2 ~ /^\// {print $2}' "$L" > "$W/files"
[ "$(wc -l < "$W/files" | tr -d ' ')" = "$(wc -l < "$L" | tr -d ' ')" ] || { echo "STOP malformed list"; exit 2; }
awk -F/ '{s=""; for (i=2;i<NF;i++) {s=s "/" $i; print s}}' "$W/files" | sort -u > "$W/dirs"
cat "$W/dirs" "$W/files" > "$W/paths"
echo "read set: $(wc -l < "$W/files" | tr -d ' ') files + $(wc -l < "$W/dirs" | tr -d ' ') ancestor directories"
hits=0
while read -r p; do
  h=$(awk -v p="$p" '{q=$0} q==p {print "EQUAL " q} index(p, q "/")==1 {print "UNDER " q} index(q, p "/")==1 {print "ABOVE " q}' "$W/prot")
  if [ -n "$h" ]; then
    # an ancestor directory that is ABOVE a protected path is traversed, not read; report it separately
    if grep -qxF "$p" "$W/dirs" && ! echo "$h" | grep -qv "^ABOVE "; then echo "traverse $p (above: $(echo "$h" | wc -l | tr -d ' ') protected)"; else echo "HIT $p: $h"; hits=$((hits + 1)); fi
  else echo "clear $p"; fi
done < "$W/paths"
for pat in s5p-20260926 runs/s2/num/data s2/num/data data_b-_j- mnvtune_v1_xsec5d s5p-20260926/gen5d $(for b in $(seq 21 50); do echo "data_b${b}_j$((100+b))"; done); do
  n=0; while read -r f; do
    git show "$REF:$f" > "$W/blob" 2>/dev/null || { echo "STOP git show $f"; exit 2; }
    grep -qF -- "$pat" "$W/blob" && { n=$((n + 1)); echo "  atime HIT $pat in $f"; }
  done < "$W/atime"
  echo "atime $pat: $n file(s)"; hits=$((hits + n))
done
awk -F/ '{s=""; for (i=2;i<=NF;i++) {s=s "/" $i; if (i>=4) print s}}' "$W/prot" | sort -u > "$W/needles"
for f in "$@"; do
  echo "code $f sha256 $(shasum -a 256 "$f" | cut -c1-64)"
  n=$(grep -cF -f "$W/needles" "$f"); echo "code $f: $n line(s) naming a protected path or ancestor ($(wc -l < "$W/needles" | tr -d ' ') needles)"
  [ "$n" = 0 ] || { grep -nF -f "$W/needles" "$f"; hits=$((hits + n)); }
done
echo "FENCE $([ "$hits" = 0 ] && echo CLEAR || echo "HITS $hits")"
[ "$hits" = 0 ]
