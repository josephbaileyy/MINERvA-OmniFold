#!/bin/bash
# IBUCOV-F pilot diagnostic (director 12-02, read-only), from ~/ibucovf-M3 at M, under caffeinate (AC power). No arguments.
# Derived from launch-fetch-pilot.sh (b9d07b9a). Three remote commands on saul, nothing written remotely:
#   1. step-level sacct of job 62426583;
#   2. remote.py (697e3099, from M) `stat` of the four lane logs: lstat only, no open;
#   3. remote.py `fetch` of the lane logs that exist, by name from ibucov-f-run2/out (O_RDONLY|O_NOATIME|O_NOFOLLOW,
#      atime/inode/size/mtime checked unchanged), as a tar to local OUT.
# The names are the pilot sbatch's own redirections (receipts/connects-20261202/pilot-20261202T154515Z/ibucovf_pilot.sbatch).
[ "$#" -eq 0 ] || { echo "REFUSED: launch-diag-pilot.sh takes no arguments"; exit 2; }
[ "$(command -v ssh)" = /usr/bin/ssh ] || { echo "REFUSED: ssh is not /usr/bin/ssh"; exit 2; }
batt=$(pmset -g batt) || { echo "REFUSED: pmset failed"; exit 2; }
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) echo "REFUSED: not on AC power"; exit 2 ;; esac
JID=62426583
M=558d9543949906d7e0444f15b546be2e8dcef566
W=/Users/josephbailey/ibucovf-M3
REMOTE=$W/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/ibucov_f_remote.py
[ "$(git -C "$W" rev-parse HEAD)" = "$M" ] || { echo "REFUSED: $W is not at M"; exit 3; }
st=$(git -C "$W" status --porcelain) || { echo "REFUSED: git status failed"; exit 3; }
[ -z "$st" ] || { echo "REFUSED: $W is dirty"; exit 3; }
sha=$(shasum -a 256 "$REMOTE") || { echo "REFUSED: cannot hash remote.py"; exit 3; }
[ "${sha%% *}" = 697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892 ] || { echo "REFUSED: remote.py is not 697e3099"; exit 3; }
cert=$(ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub") || { echo "REFUSED: cannot read the cert"; exit 4; }
to=$(printf '%s\n' "$cert" | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
end=$(date -j -f %Y-%m-%dT%H:%M:%S "$to" +%s 2>/dev/null) || { echo "REFUSED: cannot parse the cert's end '$to'"; exit 4; }
[ $((end - $(date +%s))) -ge 900 ] || { echo "REFUSED: the cert has under 15 min left"; exit 4; }
NS=/pscratch/sd/j/josephrb/ibucov-f-run2
LOGS="lane1-$JID.log lane2-$JID.log lane3-$JID.log lane4-$JID.log"
TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=/Users/josephbailey/ibucov-data/connects/diag-pilot-$TS
mkdir "$OUT" || { echo "REFUSED: cannot claim $OUT"; exit 3; }
echo "OUT=$OUT"; date -u +%FT%TZ > "$OUT/start_utc.txt"
cd /tmp || exit 3
SSH=(caffeinate -i ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR saul.nersc.gov)
"${SSH[@]}" "sacct -n -P -j $JID -o JobID,JobName,State,ExitCode,ElapsedRaw,MaxRSS" < /dev/null \
  > "$OUT/sacct-steps.txt" 2> "$OUT/sacct-steps.err" || { echo "REFUSED: the step sacct failed (rc $?)"; exit 6; }
paths=""; for n in $LOGS; do paths="$paths $NS/out/$n"; done
"${SSH[@]}" "/usr/bin/python3 -I -B - stat$paths" < "$REMOTE" > "$OUT/stat-logs.tsv" 2> "$OUT/stat-logs.err" \
  || { echo "REFUSED: the stat failed (rc $?)"; exit 6; }
have=""
for n in $LOGS; do
  kind=$(awk -F'\t' -v p="$NS/out/$n" '$1 == p {print $2}' "$OUT/stat-logs.tsv")
  case "$kind" in file) have="$have $n" ;; MISSING) echo "MISSING $n" ;; *) echo "REFUSED: $n is '$kind'"; exit 7 ;; esac
done
if [ -n "$have" ]; then
  "${SSH[@]}" "/usr/bin/python3 -I -B - fetch '$NS' out$have" < "$REMOTE" > "$OUT/logs.tar" 2> "$OUT/fetch.err" \
    || { echo "REFUSED: the fetch failed (rc $?); see fetch.err"; exit 6; }
  set -- $have
  [ "$(tail -n 1 "$OUT/fetch.err")" = "FETCH-DONE $# files" ] || { echo "REFUSED: the fetch did not finish"; exit 7; }
fi
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "IBUCOV-F diag-pilot OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt"); fetched:${have:- none}"
