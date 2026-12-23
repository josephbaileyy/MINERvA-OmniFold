# (gencmpH139) the hydrogen files, by size where the listing of 2026-12-22T04:49Z gives one; then names only, never fatal:
# the native NuWro-on-CH event files, the 135 rebuild's arrays and the frozen 135 GENIE products.
h=0; bad=0
while read -r a p; do
  h=$((h + 1)); s=$(stat -c %s -- "$p" 2>/dev/null) || { echo "MISSING $p"; bad=$((bad + 1)); continue; }
  [ "${#a}" -eq 64 ] || [ "$s" = "$a" ] || { echo "SIZE $s not $a $p"; bad=$((bad + 1)); }
done < <(cat "$PW/HYDROGEN.sha256" "$PW/NUWRO-RAW.sizes")
echo "hydrogen files: $h listed, $bad missing or changed"
[ "$h" -eq 140 ] && [ "$bad" -eq 0 ] || stop "hydrogen files are missing or changed"
for d in gencmp-20261101/d/gen gencmp-20261101/b/out gencmp-20261101/d/rebuild; do
  echo "== NAMES $d"
  find "$P/$d" -type f \( -name nuwro.root -o -name flat5d.root -o -name '*.npz' \) -printf '%s %P\n' 2>&1 | LC_ALL=C sort -k2
done
for f in genie_cv_xsec5d.npz genie_cv_xsec5d_full.npz; do stat -c '%s %n' -- "$P/s5p-20260926/gen5d_fluxfix/$f" 2>&1; done
echo "== END NAMES"
