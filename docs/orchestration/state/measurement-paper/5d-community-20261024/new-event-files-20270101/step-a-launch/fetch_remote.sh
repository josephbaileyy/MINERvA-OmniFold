#!/bin/bash
# Steps 0 and A of the rerun on MINERvA's new event files (step-a-launch): the read-only fetch, sent on stdin as `bash -s fetch`.
# It prints text only: Slurm's record, the job's log, and the tables' names with their sums, after it has read every table once and compared. How many events a table, a count file or a log of the event program
# holds stays on scratch: of those files it prints names, no sizes. Of the job's log it prints only lines in the forms that job.sh writes, and in those that
# tell of a failure in other words a # for every run of digits: so a raw message with a number of events stays on scratch, too. The tables aren't brought here. Nothing is changed or deleted.
# Exit 0: the job ended well, every table is there. 3: the job or a file is missing or not good; what exists is printed. 2: nothing printed, the job hasn't ended.
P=/pscratch/sd/j/josephrb
[ "$#" -eq 1 ] && [ "$1" = fetch ] || { echo "STOP usage: fetch"; exit 2; }
W=$P/stepa-t2; STAGE=$W-stage; TABLES=1921; RC=0
for d in "$W" "$STAGE"; do [ -d "$d" ] && [ ! -L "$d" ] || { echo "STOP no $d"; exit 2; }; done
echo "host=$(hostname) start=$(date -u +%FT%TZ) W=$W"
id=$(cat "$STAGE/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job number"; exit 2; }
sq=$(squeue --me -h -o '%i') || { echo "STOP squeue failed"; exit 2; }
! grep -qx "$id" <<< "$sq" || { echo "STOP job $id has not ended"; exit 2; }
sa=$(sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,TotalCPU,MaxRSS,AllocTRES,NodeList) || { echo "FETCH-ERROR sacct"; RC=3; }
echo "$sa"
st=$(awk -F'|' -v id="$id" '$1 == id {print $5 " " $6}' <<< "$sa")
[ "$st" = "COMPLETED 0:0" ] || { echo "JOB NOT GOOD: Slurm says [$st]"; RC=3; }      # the files are still printed: they say why
N='(old|new)-1[A-P]'; U='[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:]{8}Z'; C='[0-9:]{8}Z'      # a period's run, a date, a clock time
FORMS="host=[A-Za-z0-9.-]+ job=[0-9]+ cpus=[0-9]+ start=$U M=[0-9a-f]{40}
-- 1 checks done $C
-- 2 store reached through root://[A-Za-z0-9.:/-]+ $C
-- 3 program [0-9a-f]{64} and slim copies there $C
-- 4 period 1L done, and the same as version 2 $C
-- 5 all periods done $C
protected flux file (before|after): .*
times of 1835 of our event files (written down|unchanged)
SLIM: 86 new files there
SLIM (old|new)_(data|mc)_1[A-P]_[0-9]{1,3}, try [12], failed: [a-z-]+
SLIM (old|new)_(data|mc)_1[A-P]_[0-9]{1,3}: the store says \[[0-9]*\] bytes, the list of 1 January [0-9]+
BUILD\| .*
RUN ($N(-ordinary)?|weights) rc=[0-9]{1,3}
CODE [a-z-]+( in $N-(same|make))?
CODE its log says: [A-Za-z' ]+, in ($N(-ordinary)?|weights)
SAME AS VERSION 2: (old|new) 1L
TABLES (old|new) 1[A-P]: all written
TABLES COMPLETE: [0-9]{1,4} of $TABLES
NO TABLE old_data_1[A-P]_[0-9]{1,3}: no exposure, (no|with) rows
FAILED:( $N)+
COLUMNS (truth|mc|data): [0-9]+ used in a whole file, not in the slim copies' list: .*
STOP only \[[0-9]*\] KiB free in /dev/shm
STOP period 1L; the others weren't started
STOP period 1L moved a time of our event files; the others weren't started
slurmstepd: error: .*
STEPA rc=[0-9] (DONE|STOP|NOT REACHED) end=$U"
own() {   # the job's own lines whole; lines that tell of a failure in other words with a # for every run of digits, wherever it stands; of all others only that there is one
  sed -nE -e "\\~^($(paste -sd '|' <<< "$FORMS"))\$~{p;b}" \
    -e '/^(STOP|CODE|FAILED|SLIM|RUN|SAME AS VERSION|TABLES|NO TABLE|WEIGHTS|NOT REACHED|no answer from|MEMORY FOLDER)/{s/[0-9]+/#/g;p;b}' -e 's/.*/(a line that is not in the job'"'"'s own forms: it stays on scratch)/p'
}
for f in "$STAGE/slurm-$id.out"; do
  if [ ! -f "$f" ] || [ -L "$f" ]; then echo "MISSING $f"; RC=3
  elif [ "$(stat -c %s "$f")" -gt 2000000 ]; then echo "TOO LONG $f: $(stat -c %s "$f") bytes, its last 200 lines:"; tail -n 200 "$f" | own; RC=3
  else echo "== FILE $f sha256=$(sha256sum < "$f" | cut -c1-64)"; own < "$f" || RC=3; echo "== END $f"; fi
done
# The tables against the pinned list: the same names, each once and nothing else, each a plain file with the size and the sum that the job wrote down. Sizes are compared, not shown.
LIST=$W-code/docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/step-a/files.tsv
LIST_SHA=8e21653e2f4a274263010e5aaba838419ed9d7521de28b8d58dca5439237366f
export LC_ALL=C
bad() { echo "NOT GOOD: $*"; RC=3; }
if [ "$(sha256sum < "$LIST" | cut -c1-64)" != "$LIST_SHA" ]; then bad "the pinned list of the tables isn't there"
elif [ ! -f "$W/tables.sha256" ] || [ -L "$W/tables.sha256" ]; then echo "MISSING $W/tables.sha256"; RC=3
else
  was=$RC; RC=0
  # An old data file of step 0 without exposure has no table, only a file in no-exposure: those names are taken off the list, and any other name there is a fault.
  none=$([ -d "$W/no-exposure" ] && [ ! -L "$W/no-exposure" ] && cd "$W/no-exposure" && find . -mindepth 1 -printf '%P\n' | sort) || bad "no folder no-exposure"
  may=$(awk -F'\t' '$2 == "old" && $3 == "data" && $8 == "step0" {print $1 ".json"}' "$LIST" 2>/dev/null | sort)
  odd=$(comm -23 <(echo "$none") <(echo "$may") | grep .) && bad "named without exposure, but not an old data file of step 0 alone: $(head -n 5 <<< "$odd" | tr '\n' ' ')"
  names=$(awk -F'\t' '{print $8 "/" $1 ".npz"}' "$LIST" 2>/dev/null | sort | comm -23 - <(sed -n 's/^\(.*\)\.json$/step0\/\1.npz/p' <<< "$none"))
  grep -qvE '^[0-9a-f]{64}  [1-9][0-9]*  [A-Za-z0-9_/]+\.npz$' "$W/tables.sha256" && bad "a line of the sums has another form"
  [ "$(awk '{print $3}' "$W/tables.sha256" | sort)" = "$names" ] || bad "the sums aren't for exactly the pinned tables"
  for d in "$W/tables" "$W/tables/A" "$W/tables/step0"; do
    if [ -L "$d" ] || [ ! -d "$d" ]; then bad "$d isn't a plain folder"; break; fi
  done
  if [ "$RC" = 0 ]; then
    there=$(cd "$W/tables" && find . -mindepth 1 ! -type d -printf '%P\n' | sort); [ "$there" = "$names" ] || { bad "other files than the pinned tables"; diff <(echo "$names") <(echo "$there") | grep '^[<>]' | head -n 20 | sed 's/^</missing/; s/^>/too many/'; }
  fi
  if [ $RC = 0 ]; then
    for n in $(diff <(awk '{print $3, $2}' "$W/tables.sha256" | sort) <(cd "$W/tables" && find . -type f -printf '%P %s\n' | sort) | awk '/^[<>]/ {print $2}' | sort -u | head -n 20); do
      bad "$n has another size, or isn't a plain file"
    done
    [ $RC != 0 ] || (cd "$W/tables" && awk '{print $1 "  " $3}' "$W/tables.sha256" | nice -n 19 xargs -d '\n' -P 4 -n 100 sh -c 'printf "%s\n" "$@" | sha256sum -c --quiet --strict 2>/dev/null' x) || bad "a table has another sum than the job wrote down (named above)"
  fi
  if [ $RC = 0 ]; then echo "== TABLES: sum and name, all $(wc -l <<< "$names") checked, $(grep -c . <<< "$none") of $TABLES named without exposure; the whole list has sha256=$(sha256sum < "$W/tables.sha256" | cut -c1-64)"; awk '{print $1 "  " $3}' "$W/tables.sha256"; echo "== END"; RC=$was; fi
fi
find "$W" -type f ! -path "$W/tables/*" -printf '%P\n' | LC_ALL=C sort || RC=3
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
