#!/bin/bash
# Steps 0 and A of the rerun on MINERvA's new event files (step-a-launch): the read-only fetch, sent on stdin as `bash -s fetch`.
# It prints text only: Slurm's record, the job's log, and the tables' names with their sums, after it has read every table once and compared. How many events a table, a count file or a log of the event program
# holds stays on scratch: of those files it prints names, no sizes. Of the job's log it prints only lines in the forms that job.sh writes, and in those that
# tell of a failure a # for every number that stands alone: so a raw message with a number of events stays on scratch, too. The tables aren't brought here. Nothing is changed or deleted.
# Exit 0: the job ended well, every table is there. 3: the job or a file is missing or not good; what exists is printed. 2: nothing printed, the job hasn't ended.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 1 ] && [ "$1" = fetch ] || { echo "STOP usage: fetch"; exit 2; }
W=$P/stepa-t1; STAGE=$W-stage; TABLES=1922; RC=0
for d in "$W" "$STAGE"; do [ -d "$d" ] && [ ! -L "$d" ] || { echo "STOP no $d"; exit 2; }; done
echo "host=$(hostname) start=$(date -u +%FT%TZ) W=$W"
id=$(cat "$STAGE/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job number"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sa=$(sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,TotalCPU,MaxRSS,AllocTRES,NodeList) || { echo "FETCH-ERROR sacct"; RC=3; }
echo "$sa"
st=$(awk -F'|' -v id="$id" '$1 == id {print $5 " " $6}' <<< "$sa")
[ "$st" = "COMPLETED 0:0" ] || { echo "JOB NOT GOOD: Slurm says [$st]"; RC=3; }      # the files are still printed: they say why
own() {
  sed -nE -e '/^(host=[^ ]+ job=[0-9]+ cpus=[0-9]+ start=|-- [1-5] |BUILD\| |COLUMNS (truth|mc|data): |protected flux file (before|after): |STEPA rc=[0-9] |RUN [A-Za-z0-9-]+ rc=[0-9]+$|slurmstepd: error: )/{p;b}' \
    -e '/^(STOP|CODE|FAILED:|SLIM|RUN|SAME AS VERSION 2:|TABLES|times of|WEIGHTS:|NOT REACHED:|no answer from|MEMORY FOLDER) ?/{s/\b[0-9]+\b/#/g;p;b}' -e 's/.*/(a line that is not in the job'"'"'s own forms: it stays on scratch)/p'
}
for f in "$STAGE/slurm-$id.out"; do
  if [ ! -f "$f" ] || [ -L "$f" ]; then echo "MISSING $f"; RC=3
  elif [ "$(stat -c %s "$f")" -gt 2000000 ]; then echo "TOO LONG $f: $(stat -c %s "$f") bytes, its last 200 lines:"; tail -n 200 "$f" | own; RC=3
  else echo "== FILE $f sha256=$(sha256sum < "$f" | cut -c1-64)"; own < "$f" || RC=3; echo "== END $f"; fi
done
# The tables against the pinned list: the same names, each once and nothing else, each a plain file with the size and the sum that the job wrote down. Sizes are compared, not shown.
LIST=$W-code/docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/step-a/files.tsv
LIST_SHA=49c4a06cae02688f34c28f9516ca94e29831a684f0a080f2f384da64a445d7b5
export LC_ALL=C
bad() { echo "NOT GOOD: $*"; RC=3; }
names=$(awk -F'\t' '{print $8 "/" $1 ".npz"}' "$LIST" 2>/dev/null | sort)
if [ "$(sha256sum < "$LIST" | cut -c1-64)" != "$LIST_SHA" ]; then bad "the pinned list of the tables isn't there"
elif [ ! -f "$W/tables.sha256" ] || [ -L "$W/tables.sha256" ]; then echo "MISSING $W/tables.sha256"; RC=3
else
  was=$RC; RC=0
  grep -qvE '^[0-9a-f]{64}  [1-9][0-9]*  [A-Za-z0-9_/]+\.npz$' "$W/tables.sha256" && bad "a line of the sums has another form"
  [ "$(awk '{print $3}' "$W/tables.sha256" | sort)" = "$names" ] || bad "the sums aren't for exactly the pinned tables"
  there=$(cd "$W/tables" && find . -mindepth 1 ! -type d -printf '%P\n' | sort); [ "$there" = "$names" ] || { bad "other files than the pinned tables"; diff <(echo "$names") <(echo "$there") | grep '^[<>]' | head -n 20 | sed 's/^</missing/; s/^>/too many/'; }
  if [ $RC = 0 ]; then
    for n in $(diff <(awk '{print $3, $2}' "$W/tables.sha256" | sort) <(cd "$W/tables" && find . -type f -printf '%P %s\n' | sort) | awk '/^[<>]/ {print $2}' | sort -u | head -n 20); do
      bad "$n has another size, or isn't a plain file"
    done
    (cd "$W/tables" && awk '{print $1 "  " $3}' "$W/tables.sha256" | nice -n 19 xargs -d '\n' -P 4 -n 100 sh -c 'printf "%s\n" "$@" | sha256sum -c --quiet --strict 2>/dev/null' x) || bad "a table has another sum than the job wrote down (named above)"
  fi
  if [ $RC = 0 ]; then echo "== TABLES: sum and name, all $TABLES checked; the whole list has sha256=$(sha256sum < "$W/tables.sha256" | cut -c1-64)"; awk '{print $1 "  " $3}' "$W/tables.sha256"; echo "== END"; RC=$was; fi
fi
find "$W" -type f ! -path "$W/tables/*" -printf '%P\n' | LC_ALL=C sort || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
