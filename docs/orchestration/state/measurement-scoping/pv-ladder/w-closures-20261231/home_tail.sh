say "host=$(hostname) start=$(date -u +%FT%TZ)"
GONE=0; BAD=0; LIST=()
while IFS=$'\t' read -r s n cell path; do
  f=$P/$path
  if [ ! -e "$f" ] && [ ! -L "$f" ]; then say "MISSING $cell $path"; GONE=$((GONE + 1)); continue; fi
  if [ ! -f "$f" ] || [ -L "$f" ]; then say "FETCH-ERROR $path: not a regular file"; BAD=$((BAD + 1)); continue; fi
  size=$(stat -c %s -- "$f") && got=$(dd if="$f" iflag=noatime bs=4M status=none | sha256sum) || { say "FETCH-ERROR $path: cannot read"; BAD=$((BAD + 1)); continue; }
  [ "$size" = "$n" ] && [ "${got%% *}" = "$s" ] || { say "FETCH-ERROR $path: $size bytes, sha256 ${got%% *}, not $n and $s"; BAD=$((BAD + 1)); continue; }
  say "OK $s $n $cell $path"; LIST+=("$path")
done < <(rows)
RC=3
if [ "${#LIST[@]}" -gt 0 ]; then
  tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" --null --files-from=<(printf '%s\0' "${LIST[@]}") && RC=0 || say "FETCH-ERROR tar"
else say "STOP nothing sent: no file passed"; fi
[ "$RC" -ne 0 ] || [ "$GONE" -eq 0 ] || RC=4
[ "$RC" -eq 3 ] || [ "$BAD" -eq 0 ] || RC=5
say "end=$(date -u +%FT%TZ) files=${#LIST[@]} missing=$GONE failed=$BAD rc=$RC"
exit "$RC"
