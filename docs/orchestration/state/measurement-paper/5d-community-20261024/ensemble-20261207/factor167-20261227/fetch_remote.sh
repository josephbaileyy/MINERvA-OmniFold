#!/bin/bash
# The factor on the measured available energy, 1.67 against 1.17 (factor167-20261227): the read-only fetch, sent on stdin as
# `bash -s fetch <PW name>`. stderr, which is committed, gets sacct, the job's own log, each step's return code and time, the digests and every file's size.
# stdout is ONE TAR for the closed folder: products.sha256 and the 8 products. It stays EMPTY, with exit code 4, unless the job has ended, its own check passed all 8
# and every one is still at its sum. No product's content is printed. A step's own output holds two refinement numbers per product, so it is not printed: for a FAILED
# step the last 15 lines of its error output are.
P=/pscratch/sd/j/josephrb
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^factor167-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 products.sha256; do
  if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$PW/$f")"; cat "$PW/$f" || RC=3; echo; echo "== END $f"
  else echo "FETCH-ERROR $f: not a readable plain file"; RC=3; fi
done
echo "== STEPS"
while IFS=$'\t' read -r name _; do
  s=$(cat "$PW/status/$name" 2>/dev/null) || s="$name rc=none seconds=none"
  echo "$s"
  if [[ $s != *" rc=0 "* ]] && [ -f "$PW/logs/task-$name.err" ]; then echo "-- $name, last lines of its error output"; tail -n 15 "$PW/logs/task-$name.err"; fi
done < "$PW/tasks-139.tsv"
echo "== SIZES"; find "$PW" -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 || RC=3
echo "== PRODUCTS"
NAME='out/c117/data_b-_j-\.npz|out/m167/data_b-_j-\.npz|out/m167_r1/data_b-_j1\.npz|out/m167_r2/data_b-_j2\.npz|out/m167_r3/data_b-_j3\.npz|out/m167_r4/data_b-_j4\.npz|out/same_r1/data_b-_j1\.npz|out/data167/data_b-_j-\.npz'
all8() {   # the job has ended, its own check passed all 8, products.sha256 has exactly the 8 names, and every file is still at its sum
  local q n
  q=$(squeue --me -h -o '%i') || { echo "squeue failed"; return 1; }
  ! grep -qx "$id" <<< "$q" || { echo "job $id has not ended"; return 1; }
  grep -qx 'PRODUCTS 8 of 8 pass' "$PW/logs/job-$id.out" && grep -qE '^FACTOR167 rc=[01] ' "$PW/logs/job-$id.out" || { echo "the job's own check did not pass all 8"; return 1; }
  n=$(cut -c67- "$PW/products.sha256" | LC_ALL=C sort -u | grep -cxE "$NAME") && [ "$n" -eq 8 ] && [ "$(wc -l < "$PW/products.sha256")" -eq 8 ] || { echo "products.sha256 does not have exactly the 8 names"; return 1; }
  ( cd "$PW" && sha256sum -c --quiet --strict products.sha256 ) || { echo "a product is not at its sum"; return 1; }
}
if all8; then
  tar --create --file=- --format=ustar --no-recursion -C "$PW" products.sha256 $(cut -c67- "$PW/products.sha256") >&3 && echo "SENT 8 products" || { echo "FETCH-ERROR tar"; RC=3; }
else echo "NO PRODUCTS SENT"; [ "$RC" -ne 0 ] || RC=4; fi
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
