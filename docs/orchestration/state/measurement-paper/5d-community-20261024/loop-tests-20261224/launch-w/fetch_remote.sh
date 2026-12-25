#!/bin/bash
# The test without W in the first fit: the read-only fetch, sent on stdin by connect_loopw_fetch.sh as `bash -s fetch <PW name>`. Derived from the
# loop tests' launch/fetch_remote.sh (the logs) and copy-home/copy_remote.sh (the files).
# To stderr, however the job ended: sacct, the job's logs, times, peak memory, digests and every file's size. No bias, shift or spread: controls.log
# holds pass or fail, counts and the largest control deviation; which run failed stays in controls.json. For a run that did not end, the last 15
# lines of its log.
# To stdout: one tar, and only if the job ended with DONE (all runs ended and the controls ran), and every file is a regular file, no link, and carries
# the sha256 that the job listed; all together at most 400 MB. It holds what wf_read.py opens: the products, the copies of today's six runs, and the
# small files beside them. Every file for the tar is read with O_NOATIME. It writes, submits, changes and deletes nothing at NERSC.
# Exit 0: the whole tar was written; 5: the logs only, because the job has no DONE; 3: a check failed, or tar did, and nothing whole was sent; 2: usage.
set -o pipefail
P=/pscratch/sd/j/josephrb
LIMIT=400000000
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^loopw-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; R=$PW/run; L=$R/log-w; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW job=loop_w"
id=$(cat "$PW/job.jobid") && [[ $id =~ ^[0-9]+$ ]] || { echo "STOP no job id"; exit 2; }
fail() { echo "FETCH-ERROR $*"; RC=3; }
sacct -j "$id" -P -o JobID,JobName,Account,QOS,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || fail "sacct"
show() {   # show <path under PW> <1 if it must exist>
  local s
  if [ -f "$PW/$1" ] && [ ! -L "$PW/$1" ] && s=$(sha256sum < "$PW/$1"); then
    echo "== FILE $1 sha256=${s%% *} bytes=$(stat -c %s "$PW/$1")"; cat "$PW/$1" || RC=3; echo; echo "== END $1"
  elif [ "$2" = 1 ]; then fail "$1: not a readable plain file"
  else echo "== ABSENT $1"; fi
}
usage() { sed -n -e '/^Command terminated by signal/p' -e 's/^[[:space:]]*\(Maximum resident set size[^:]*\|Exit status\): /\1=/p' "$1" 2>/dev/null | tr '\n' ';'; }
for f in logs/job-"$id".out logs/job-"$id".err; do show "$f" 1; done
for f in DONE STOP FAILED SHA256SUMS todo.txt references.log verify-stage.log controls.log; do show "run/log-w/$f" 0; done
for f in sent.sha256 run/manifest.json; do show "$f" 1; done
echo "== TASKS"
[ -s "$R/queues/w.tsv" ] || fail "no queue"
while IFS=$'\t' read -r t _; do
  case "$t" in ''|'#'*) continue ;; esac
  a=$(cat "$L/$t.start" 2>/dev/null); b=$(cat "$L/$t.end" 2>/dev/null)
  echo "$t start=${a:-none} end=${b:-none} $(usage "$L/tasks/$t.time")"
  if [ -z "$b" ] && [ -f "$L/tasks/$t.log" ]; then echo "-- $t, last lines of its log"; tail -n 15 "$L/tasks/$t.log"; fi
done < "$R/queues/w.tsv"
echo "== SIZES"
( find "$PW" -ignore_readdir_race -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || fail "the list of sizes"
nc=$(find "$PW/code" -printf x | wc -c) && np=$(find "$PW" -printf x | wc -c) && kib=$(du -sk "$PW" | cut -f1) || fail "the counts"
echo "== USED files and folders $np, of them in the clone $nc; KiB $kib"
finish() { echo "end=$(date -u +%FT%TZ) files=${1:-0} rc=$RC"; exit "$RC"; }
if [ ! -e "$L/DONE" ]; then
  [ "$RC" -ne 0 ] || RC=5
  echo "LOGS ONLY: the job has no DONE"; finish
fi
echo "== TAR"
[ ! -e "$L/STOP" ] && [ ! -e "$L/FAILED" ] || fail "DONE beside STOP or FAILED"
for x in "$R" "$R/runs" "$R/ref" "$L"; do [ -d "$x" ] && [ ! -L "$x" ] || fail "$x: not a folder"; done
bytes() { dd if="$R/$1" iflag=noatime bs=4M status=none; }
declare -A WANT   # path under run/: the digest that the job listed
while IFS= read -r row; do
  [[ ${row:0:64} =~ ^[0-9a-f]{64}$ && ${row:64:2} == "  " && ${row:66} =~ ^(runs/[a-z0-9]+/[a-z0-9]+|ref)/lp_[A-Za-z0-9_]+\.npz$ && -z ${WANT[${row:66}]:-} ]] \
    || { fail "SHA256SUMS: a bad row, or a name twice"; break; }
  WANT[${row:66}]=${row:0:64}
done < <(bytes log-w/SHA256SUMS)
[ "${#WANT[@]}" -eq 22 ] || fail "the job's list names ${#WANT[@]} files, not 22"
cmp -s <(cd "$R" && find runs ref ! -type d -print | LC_ALL=C sort) <(printf '%s\n' "${!WANT[@]}" | LC_ALL=C sort) || fail "runs/ and ref/ do not hold exactly the listed files"
LIST=(); SUM=0
[ "$RC" -ne 0 ] || while IFS= read -r f; do
  [ -f "$R/$f" ] && [ ! -L "$R/$f" ] || { fail "$f: not a regular file"; continue; }
  s=$(bytes "$f" | sha256sum) && n=$(stat -c %s -- "$R/$f") || { fail "$f: cannot read"; continue; }
  s=${s%% *}; [ "$s" = "${WANT[$f]:-$s}" ] || { fail "$f: sha256 $s, not the listed ${WANT[$f]}"; continue; }
  echo "OK $s $n $f"; LIST+=("$2/run/$f"); SUM=$((SUM + n))
done < <(printf '%s\n' "${!WANT[@]}" manifest.json refs.json log-w/DONE log-w/SHA256SUMS log-w/controls.json | LC_ALL=C sort)
echo "SIZE-TOTAL $SUM"
[ "$SUM" -le "$LIMIT" ] || fail "the total is over $LIMIT bytes"
[ "$RC" -eq 0 ] || { echo "STOP nothing sent"; finish; }
tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" --null --files-from=<(printf '%s\0' "${LIST[@]}") >&3 || fail "tar"
finish "${#LIST[@]}"
