#!/bin/bash
# GiBUU's column of the packed weights, made again: the read-only fetch, sent on stdin as `bash -s fetch <PW name>`. stderr gets sacct, the job's logs, which hold no
# value of the measurement, the new files' checksums and sizes, and the size of every file on scratch. The new files stay where they are. stdout is ONE TAR: products.sha256 and the 20 results. It stays EMPTY, with exit code 4, unless the job
# has ended, everything before the checksums is done, and every result is still at its sum. Exit code 0 needs run/DONE. If only the checksums of the packed files
# are missing or failed, the results come with the line CHECKSUMS OPEN and exit code 5: they haven't passed.
P=/pscratch/sd/j/josephrb
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^wgibuu-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
NB="eavail pt_pz pt pz total q3 W eavail_q3 eavail_W sixteen"
for f in code/SHA256SUMS logs/job-"$id".out logs/job-"$id".err $(printf "run/newbins-%s.log " $NB) $(printf 'run/%s.log ' used control counts list pack verify make-factors others factors ownbins sums new-sums) run/new.sha256 run/new.sizes run/RESULTS run/STOP run/DONE run/products.sha256; do
  if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$PW/$f")"; cat "$PW/$f" || RC=3; echo; echo "== END $f"
  else echo "== ABSENT $f"; fi
done
echo "== SIZES"; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "== PRODUCTS"
OPEN=
all20() {   # the job has ended with everything before the checksums done, products.sha256 has exactly the 20 names, and every file is still at its sum
  local q
  q=$(squeue --me -h -o '%i') || { echo "squeue failed"; return 1; }
  ! grep -qx "$id" <<< "$q" || { echo "job $id has not ended"; return 1; }
  [ -f "$PW/run/RESULTS" ] || { echo "the job didn't finish the steps before the checksums"; return 1; }
  if [ -e "$PW/run/STOP" ]; then
    OPEN=$(cat "$PW/run/STOP"); [ -n "$OPEN" ] && ! grep -qv '^checksums: ' <<< "$OPEN" || { echo "the job left a STOP that isn't from the checksums"; return 1; }
  elif [ ! -f "$PW/run/DONE" ]; then OPEN="checksums: the job was cut off"; fi
  [ "$(cut -c67- "$PW/run/products.sha256" | LC_ALL=C sort)" = "$(printf '%s.npz\n' $(printf 'own/%s ' $NB) $(printf 'theirs/%s ' $NB) | LC_ALL=C sort)" ] || { echo "products.sha256 does not have exactly the 20 names"; return 1; }
  ( cd "$PW/run" && sha256sum -c --quiet --strict products.sha256 ) || { echo "a result is not at its sum"; return 1; }
}
if all20; then
  tar --create --file=- --format=ustar --no-recursion -C "$PW/run" products.sha256 $(cut -c67- "$PW/run/products.sha256") >&3 && echo "SENT 20 results" || { echo "FETCH-ERROR tar"; RC=3; }
  [ -z "$OPEN" ] || { echo "CHECKSUMS OPEN: ${OPEN#checksums: }"; [ "$RC" -ne 0 ] || RC=5; }
else echo "NO RESULTS SENT"; [ "$RC" -ne 0 ] || RC=4; fi
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
