#!/bin/bash
# Puts the files of the weights upload into their folder at NERSC, sent on stdin as `bash -s place <sha256 of the tar>`; the tar follows this script on stdin. The
# braces make bash read the whole script first. It runs nothing of what it places, starts no transfer and knows no token.
# A file that is there with the same content stays. One with other content moves to old-<UTC>/ first. Nothing is deleted, and STATE*.json and the logs, which belong to
# upload.py, aren't touched. It refuses while an upload is at work.
{
D=/global/homes/j/josephrb/weights-upload
MAX=104857600                                                  # 100 MiB; the files are about 1 MB
PROGRAM="start.sh upload.py records.json records-test.json"
SMALL="README.md SHA256SUMS LICENSE-MIT.txt constants.json newbins.py compare.py comparison.zip"
umask 077
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
[ "$#" -eq 2 ] && [ "$1" = place ] && [[ $2 =~ ^[0-9a-f]{64}$ ]] || stop "usage: place <sha256 of the tar>"
U=$(date -u +%Y%m%dT%H%M%SZ)
echo "host=$(hostname) start=$(date -u +%FT%TZ) folder=$D"
[ ! -L "$D" ] || stop "$D is a link"
mkdir -p "$D" && [ -O "$D" ] && chmod 700 "$D" || stop "no folder of our own at $D"
at_work() {
  local s
  s=$(find "$D" -maxdepth 1 -name 'STATE*.json.running' -mmin -5) || stop "can't look into $D"
  [ -z "$s" ] || stop "an upload is at work: $(cat $s)"
}
at_work
T=$D/new-$U
mkdir "$T" "$T/files" || stop "can't make $T"
trap 'rm -rf -- "${T:?}"' EXIT
head -c "$(( MAX + 1 ))" > "$T/tar" || stop "can't write $T/tar"
[ "$(stat -c %s "$T/tar")" -le "$MAX" ] || stop "the tar is too large"
x=$(sha256sum < "$T/tar") && [ "${x%% *}" = "$2" ] || stop "the tar didn't arrive as sent"
names=$(tar -tf "$T/tar" | LC_ALL=C sort) && [ -n "$names" ] || stop "can't read the tar"
[ -z "$(uniq -d <<< "$names")" ] || stop "a name twice in the tar"
kinds=$(tar -tvf "$T/tar" | cut -c1 | sort -u) && [ "$kinds" = - ] || stop "the tar holds something other than files"
known=" FILES.sha256 $PROGRAM $(printf 'small/%s ' $SMALL)"
while read -r n; do case "$known" in *" $n "*) ;; *) stop "not a file of the upload: $n" ;; esac; done <<< "$names"
tar -xf "$T/tar" -C "$T/files" --no-same-owner --no-same-permissions || stop "can't unpack the tar"
[ "$(cut -c67- "$T/files/FILES.sha256" | LC_ALL=C sort)" = "$(grep -vx FILES.sha256 <<< "$names")" ] || stop "FILES.sha256 doesn't name exactly the files of the tar"
( cd "$T/files" && sha256sum -c --quiet --strict FILES.sha256 ) || stop "a file isn't at its sum"
at_work
mkdir -p "$D/small" || stop "can't make $D/small"
while read -r n; do
  if [ -e "$D/$n" ] || [ -L "$D/$n" ]; then
    if [ -f "$D/$n" ] && [ ! -L "$D/$n" ] && cmp -s "$T/files/$n" "$D/$n"; then echo "same     $n"; continue; fi
    mkdir -p "$D/old-$U/small" && mv -n -- "$D/$n" "$D/old-$U/$n" && [ ! -e "$D/$n" ] || stop "can't set aside $n"
    echo "replaced $n (the old one is in old-$U)"
  else echo "new      $n"; fi
  chmod 600 "$T/files/$n" && mv -n -- "$T/files/$n" "$D/$n" || stop "can't place $n"
done < <(cut -c67- "$T/files/FILES.sha256")
( cd "$D" && sha256sum -c --strict "$T/files/FILES.sha256" ) || stop "a placed file isn't at its sum"
echo "PLACED $(wc -l < "$T/files/FILES.sha256") files"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
}
