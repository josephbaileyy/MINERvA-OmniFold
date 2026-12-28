#!/bin/bash
# C4's development runs (c4-dev-20261224): the read-only fetch, sent on stdin as `bash -s fetch <root's name>`; STAGE is set above the rest.
# It prints sacct, the job's own log and STAGE/records.json, and for a row without a result the end of its error output. It says where a
# run's stdout is, and never opens one, nor a loss file. The products come home only in stage "products", once K1 is complete: as a tar on stdout, the text on
# stderr. Nothing on the cluster is changed.
STAGE=products
P=/pscratch/sd/j/josephrb
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^c4dev-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <root's name>"; exit 2; }
R=$P/$2; RC=0
[ -d "$R" ] && [ ! -L "$R" ] && cd "$R" || { echo "STOP no $R"; exit 2; }
if [ "$STAGE" = products ]; then
  echo "host=$(hostname) start=$(date -u +%FT%TZ) root=$R" >&2
  [ -f k1/SHA256SUMS ] || { echo "STOP K1 is not complete" >&2; exit 3; }
  n=$(grep -vc '\.loss\.json$' k1/SHA256SUMS); m=$(grep -c '\.loss\.json$' k1/SHA256SUMS); echo "files listed: $n and $m loss files; sha256 of the list: $(sha256sum < k1/SHA256SUMS)" >&2
  [ "$n" -eq 140 ] || { echo "STOP not 140 results" >&2; exit 3; }
  sha256sum -c --quiet --strict k1/SHA256SUMS >&2 || { echo "STOP a product changed" >&2; exit 3; }
  { echo k1/SHA256SUMS; cut -c67- k1/SHA256SUMS; } | tar -cf - --no-recursion --verbatim-files-from -T -; t=("${PIPESTATUS[@]}")
  echo "tar_rc=${t[1]} end=$(date -u +%FT%TZ)" >&2; exit "${t[1]}"
fi
echo "host=$(hostname) start=$(date -u +%FT%TZ) root=$R stage=$STAGE"
id=$(cat "$STAGE.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NNodes,NodeList,MaxRSS || { echo "FETCH-ERROR sacct"; RC=3; }
show() {
  local f=$1 s
  if [ -f "$f" ] && [ ! -L "$f" ] && s=$(sha256sum < "$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$f")"; cat "$f" || RC=3; echo; echo "== END $f"
  else echo "FETCH-ERROR $f: not a readable plain file"; RC=3; fi
}
for f in "logs/$STAGE-$id.out" "logs/$STAGE-$id.err" "$STAGE/records.json" "$STAGE/todo.tsv"; do show "$f"; done
[ ! -e "$STAGE/STOP" ] || show "$STAGE/STOP"
for r in "$STAGE"/rows/*/; do
  r=${r%/}; rc=$(cat "$r/rc" 2> /dev/null)
  [ "$rc" = 0 ] || { echo "-- ${r##*/} rc=[$rc], last lines of its error output"; tail -n 15 "$r/stderr" | cut -c1-400; }
done
echo "== COUNTS $(find dev -type f -name '*.npz' | wc -l) products, $(find dev -type f -name '*.loss.json' | wc -l) loss files, $(find dev -type f -name '*.refused.json' | wc -l) refusals, $(find . | wc -l) files and folders, $(du -sk . | cut -f1) KiB"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
