# (gencmpN139) the 138 event files at their listed sizes, their 138 flat files and the 135 rebuild's 8 arrays must all exist
h=0; bad=0
while read -r a p; do
  h=$((h + 1)); s=$(stat -c %s -- "$p" 2>/dev/null) || { echo "MISSING $p"; bad=$((bad + 1)); continue; }
  [ "${#a}" -eq 64 ] || [ "$s" = "$a" ] || { echo "SIZE $s not $a $p"; bad=$((bad + 1)); }
done < <(cat "$PW/NATIVE.sha256" "$PW/NATIVE-RAW.sizes")
echo "native files: $h listed, $bad missing or changed"
[ "$h" -eq 284 ] && [ "$bad" -eq 0 ] || stop "native files are missing or changed"
