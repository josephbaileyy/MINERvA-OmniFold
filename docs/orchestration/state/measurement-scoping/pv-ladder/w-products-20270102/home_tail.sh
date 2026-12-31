say "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
BAD=0; LIST=()
while IFS=$'\t' read -r s n name; do
  f=$P/$PW/products/$name
  if [ ! -f "$f" ] || [ -L "$f" ]; then say "FETCH-ERROR $name: not a regular file"; BAD=1; continue; fi
  size=$(stat -c %s -- "$f") && got=$(dd if="$f" iflag=noatime bs=4M status=none | sha256sum) || { say "FETCH-ERROR $name: cannot read"; BAD=1; continue; }
  [ "$size" = "$n" ] && [ "${got%% *}" = "$s" ] || { say "FETCH-ERROR $name: $size bytes, sha256 ${got%% *}, not $n and $s"; BAD=1; continue; }
  say "OK $s $n $name"; LIST+=("$PW/products/$name")
done < <(rows)
RC=3
if [ "$BAD" -eq 0 ] && [ "${#LIST[@]}" -eq 33 ]; then
  tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" --null --files-from=<(printf '%s\0' "${LIST[@]}") && RC=0 || say "FETCH-ERROR tar"
else say "STOP nothing sent: ${#LIST[@]} of 33 products passed"; fi
say "== CLOSURES cell, bytes, last access, last change, path"
SEEN=0; GONE=0
while IFS=$'\t' read -r cell path; do
  if [ -f "$P/$path" ] && [ ! -L "$P/$path" ] && l=$(stat -c '%s %X %Y' -- "$P/$path"); then say "CLOSURE $cell $l $path"; SEEN=$((SEEN + 1))
  else say "CLOSURE-MISSING $cell $path"; GONE=$((GONE + 1)); fi
done < <(closures)
[ "$RC" -ne 0 ] || { [ "$GONE" -eq 0 ] && [ "$SEEN" -eq 72 ]; } || RC=4
say "end=$(date -u +%FT%TZ) files=${#LIST[@]} closures=$SEEN missing=$GONE rc=$RC"
exit "$RC"
