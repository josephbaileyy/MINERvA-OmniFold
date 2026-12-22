@@END-OF-CLASS-MANIFEST-HOOK@@
s=$(sha256sum < "$T/class_manifest_arrays_a.py") && [ "${s%% *}" = "$HOOK_SHA" ] || stop "the hook is ${s%% *}, not $HOOK_SHA"
echo "hook class_manifest_arrays_a.py sha256=$HOOK_SHA"
listing > "$T/before" || stop "cannot list the PW"
echo "== HOOK STDOUT"
"$PYL" -I -B "$T/class_manifest_arrays_a.py" --pw "$PW" --class "$CLS" --out "$T/out" < /dev/null 2> "$T/err"
RC=$?
echo "== HOOK STDERR"; cat "$T/err"
echo "== HOOK RC $RC"
if [ "$RC" -eq 0 ]; then
  for f in class-manifest.tsv class-repeats.tsv; do
    s=$(sha256sum < "$T/out/$f") && n=$(stat -c %s "$T/out/$f") || { echo "HOOK-ERROR cannot read $f"; RC=3; continue; }
    echo "== FILE $f sha256=${s%% *} bytes=$n"; cat "$T/out/$f" || RC=3
    echo "== END $f"
  done
fi
if listing > "$T/after" && cmp -s "$T/before" "$T/after"; then
  echo "PW unchanged: $(wc -l < "$T/before") entries, listing sha256 $(sha256sum < "$T/before" | cut -d' ' -f1)"
else
  echo "HOOK-ERROR the PW listing changed during the hook"; diff "$T/before" "$T/after" | head -20; RC=3
fi
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
