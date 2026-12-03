#!/bin/bash
# IBUCOV-F one-off: rename run2/jobs/ibucovf_pilot.sbatch (the first pilot's job script, job 62426583) aside, so the
# bound pilot connect (ibucov_f_connect.sh :171, `test ! -e`) can write a fresh one. No arguments; AC power; one ssh on saul.
# Refuses unless the file is a regular file, not a link, byte-identical to the committed copy (edacce1c...); never
# overwrites (mv -n, then the old name must be gone and the new name must hash the same). Writes only in run2/jobs.
[ "$#" -eq 0 ] || { echo "REFUSED: launch-rename-pilot-sbatch.sh takes no arguments"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
cert=$(ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub") || { echo "REFUSED: cannot read the cert"; exit 4; }
to=$(printf '%s\n' "$cert" | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
end=$(date -j -f %Y-%m-%dT%H:%M:%S "$to" +%s 2>/dev/null) || { echo "REFUSED: cannot parse the cert's end '$to'"; exit 4; }
[ $((end - $(date +%s))) -ge 900 ] || { echo "REFUSED: the cert has under 15 min left"; exit 4; }
SHA=edacce1c4e654c59c6c055dc5a7c28437342dc65fd013e570a8f204144bb6f57
F=/pscratch/sd/j/josephrb/ibucov-f-run2/jobs/ibucovf_pilot.sbatch
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/rename-pilot-sbatch-$TS
mkdir "$OUT" || { echo "REFUSED: cannot claim $OUT"; exit 3; }
echo "OUT=$OUT"; date -u +%FT%TZ > "$OUT/start_utc.txt"
cd /tmp || exit 3
caffeinate -i ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR saul.nersc.gov \
  "set -eC; f='$F'; test -f \"\$f\"; test ! -L \"\$f\"; test ! -e \"\$f.62426583\"; echo '$SHA  '\"\$f\" | sha256sum -c --strict --quiet; mv -n -- \"\$f\" \"\$f.62426583\"; test ! -e \"\$f\"; sha256sum \"\$f.62426583\"" \
  < /dev/null > "$OUT/rename.txt" 2> "$OUT/rename.err" || { echo "REFUSED: the rename connect failed (rc $?); see rename.err"; exit 6; }
[ "$(cat "$OUT/rename.txt")" = "$SHA  $F.62426583" ] || { echo "REFUSED: the renamed file does not hash as expected"; exit 7; }
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "IBUCOV-F rename-pilot-sbatch OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt"); $F -> $F.62426583"
