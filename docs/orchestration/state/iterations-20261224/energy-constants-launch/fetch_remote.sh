#!/bin/bash
# Science's energy-constants job (energy-constants-launch): the read-only fetch, sent on stdin as `bash -s fetch`.
# stdout is ONE TAR for the closed folder: everything in W and Slurm's two files. stderr, which is committed, gets only sacct's rows and each file's
# name, size and sum: no line of a log and nothing from the result. The tar stays EMPTY, with exit code 4, while the job has not ended or
# if anything is there that the job does not write. After a job that stopped early (exit 2, 3 or 4) fewer files exist; they are sent, with exit code 5.
P=/pscratch/sd/j/josephrb
exec 3>&1 1>&2
[ "$#" -eq 1 ] && [ "$1" = fetch ] || { echo "STOP usage: fetch"; exit 2; }
W=$P/energy-constants-r1; STAGE=$W-stage
none() { echo "NOTHING SENT: $*"; echo "end=$(date -u +%FT%TZ) rc=4"; exit 4; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) W=$W"
for d in "$W" "$STAGE"; do [ -d "$d" ] && [ ! -L "$d" ] || none "no $d"; done
id=$(cat "$STAGE/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || none "no job number"
q=$(squeue --me -h -o '%i') || none "squeue failed"
! grep -qx "$id" <<< "$q" || none "job $id has not ended"
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || none "sacct failed"
RESULT=(SHA256SUMS config.json logs/python.txt logs/rc logs/run.log logs/time.txt out/q0-table.json out/result.json)
have=(); slurm=()
for f in "${RESULT[@]}"; do [ ! -e "$W/$f" ] && [ ! -L "$W/$f" ] || have+=("$f"); done
for f in "slurm-$id.out" "slurm-$id.err"; do [ ! -e "$STAGE/$f" ] && [ ! -L "$STAGE/$f" ] || slurm+=("$f"); done
other=$(cd "$W" && find . -mindepth 1 ! -type d ! -path "./SHA256SUMS" ! -path ./config.json ! -path ./logs/python.txt ! -path ./logs/rc ! -path ./logs/run.log ! -path ./logs/time.txt \
  ! -path ./out/q0-table.json ! -path ./out/result.json) && [ -z "$other" ] || none "a file that the job does not write, or an unreadable folder"
[ "${#slurm[@]}" -gt 0 ] || none "none of Slurm's two files"
row() { local s n; [ -f "$1/$2" ] && [ ! -L "$1/$2" ] && s=$(sha256sum < "$1/$2") && n=$(stat -c %s "$1/$2") || none "$2 is not a readable plain file"; echo "== FILE $2 sha256=${s%% *} bytes=$n"; }
for f in "${have[@]}"; do row "$W" "$f"; done
for f in "${slurm[@]}"; do row "$STAGE" "$f"; done
RC=0
[ "${#have[@]}" -eq 8 ] && [ "${#slurm[@]}" -eq 2 ] || RC=5
if [ -f "$W/SHA256SUMS" ]; then            # the job's own sums: every file of W but this one, once, unchanged
  ( cd "$W" && sha256sum -c --quiet --strict SHA256SUMS ) > /dev/null 2>&1 && [ "$(cut -c69- "$W/SHA256SUMS" | LC_ALL=C sort)" = "$(printf '%s\n' "${have[@]}" | grep -vx SHA256SUMS | LC_ALL=C sort)" ] \
    || none "a file is not at the sum that the job wrote, or SHA256SUMS lists other files"
fi
tar --create --file=- --format=ustar --no-recursion -C "$W" ${have[@]+"${have[@]}"} -C "$STAGE" "${slurm[@]}" >&3 || { echo "FETCH-ERROR tar"; echo "end=$(date -u +%FT%TZ) rc=3"; exit 3; }
echo "SENT $(( ${#have[@]} + ${#slurm[@]} )) of 10 files"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
