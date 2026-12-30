#!/bin/bash
# Resamplings of parts of two nominal pseudo-experiments at 139.57 MeV (parts139-20261229): the read-only fetch, sent on stdin as
# `bash -s fetch <PW name>`. stderr, which is committed, gets sacct, the job's own log, each step's return code and time, the digests and every file's size.
# stdout is ONE TAR for the closed folder: the job's own archive of products.sha256 and the 321 products. It stays EMPTY, with exit code 4, unless the job has ended, its own check passed all 321
# and every one and the archive are still at their sums. No product's content is printed. A step's own output holds two refinement numbers per product, so it is not printed: for a FAILED
# step the last 15 lines of its error output are.
P=/pscratch/sd/j/josephrb
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^parts139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 products.sha256 products.tar.sha256; do
  if [ -f "$PW/$f" ] && [ ! -L "$PW/$f" ] && s=$(sha256sum < "$PW/$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$PW/$f")"; cat "$PW/$f" || RC=3; echo; echo "== END $f"
  elif [ "$f" = products.tar.sha256 ]; then echo "no readable $f: the job packs only products that passed"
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
NAME='out/(control/boot_b819001|819000/(data|simulation)/boot_b819(0(0[1-9]|[1-9][0-9])|100)|819200/(data|simulation)/boot_b819(20[1-9]|2[1-4][0-9]|250)|819000/rounding/round_b-_j819(90[1-9]|91[0-9]|920))\.npz'
all321() {   # the job has ended, its own check passed all 321, products.sha256 has exactly the 321 names, and every file is still at its sum
  local q n
  q=$(squeue --me -h -o '%i') || { echo "squeue failed"; return 1; }
  ! grep -qx "$id" <<< "$q" || { echo "job $id has not ended"; return 1; }
  grep -qx 'PRODUCTS 321 of 321 pass' "$PW/logs/job-$id.out" && grep -qx 'CONTROL passes' "$PW/logs/job-$id.out" && grep -qE '^PARTS139 rc=[01] ' "$PW/logs/job-$id.out" || { echo "the job's own check did not pass all 321 and the control"; return 1; }
  n=$(cut -c67- "$PW/products.sha256" | LC_ALL=C sort -u | grep -cxE "$NAME") && [ "$n" -eq 321 ] && [ "$(wc -l < "$PW/products.sha256")" -eq 321 ] || { echo "products.sha256 does not have exactly the 321 names"; return 1; }
  ( cd "$PW" && sha256sum -c --quiet --strict products.sha256 && sha256sum -c --quiet --strict products.tar.sha256 ) || { echo "a product or the archive is not at its sum"; return 1; }
}
if all321; then
  cat "$PW/products.tar" >&3 && echo "SENT 321 products" || { echo "FETCH-ERROR tar"; RC=3; }
else echo "NO PRODUCTS SENT"; [ "$RC" -ne 0 ] || RC=4; fi
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
