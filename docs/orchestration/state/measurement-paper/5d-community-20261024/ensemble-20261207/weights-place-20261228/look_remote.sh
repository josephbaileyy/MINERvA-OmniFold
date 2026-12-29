#!/bin/bash
# What the weights upload has done so far, sent on stdin as `bash -s look`. It only reads. STATE*.json holds the drafts' numbers and DOIs and what has arrived; the
# logs are what upload.py printed. Neither holds a token. Of any other file only the size and the name are shown.
D=/global/homes/j/josephrb/weights-upload
[ "$#" -eq 1 ] && [ "$1" = look ] || { echo "STOP usage: look"; exit 2; }
[ -d "$D" ] && [ ! -L "$D" ] || { echo "STOP no $D"; exit 2; }
RC=0
echo "host=$(hostname) start=$(date -u +%FT%TZ) folder=$D"
for f in STATE.json STATE-test.json STATE.json.running STATE-test.json.running upload.log upload-test.log; do
  if [ -f "$D/$f" ] && [ ! -L "$D/$f" ]; then
    echo "== FILE $f changed=$(date -u -r "$D/$f" +%FT%TZ) bytes=$(stat -c %s "$D/$f")"; cat "$D/$f" || RC=3; echo; echo "== END $f"
  else echo "== ABSENT $f"; fi
done
echo "== SIZES"; find "$D" -type f -printf '%s %m %P\n' | LC_ALL=C sort -k3 || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
