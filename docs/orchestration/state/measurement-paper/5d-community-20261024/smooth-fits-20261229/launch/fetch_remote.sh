#!/bin/bash
# The smooth fits' first test: the read-only fetch, sent on stdin by connect_sf_fetch.sh as `bash -s fetch <PW name>`. Derived from the loop tests'
# launch-w/fetch_remote.sh.
# To stderr, however the job ended: sacct, the job's logs, its status lines, why a run failed, the gradient control's log, digests and every file's
# size. No cross section, factor or gain; which product failed a control stays in controls.json.
# To stdout: one tar, and only if the job ended by itself (DONE or STOP, with its list of sums), and every file is a regular file, no link, and
# carries the sha256 that the job listed; all together at most 800 MB. It holds what sf_read.py opens. The audit files, about 20 GB, stay: the job's
# list names them, and the reading needs only that. Every file for the tar is read with O_NOATIME. It writes, submits, changes and deletes nothing.
# Exit 0: the whole tar was written; 5: the logs only, because the job has neither DONE nor STOP; 3: a check failed, or tar did, and nothing whole was
# sent; 2: usage.
set -o pipefail
P=/pscratch/sd/j/josephrb
LIMIT=800000000
exec 3>&1 1>&2
[ "$#" -eq 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^smooth-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP usage: fetch <PW name>"; exit 2; }
PW=$P/$2; R=$PW/run; L=$R/log-smooth_first; RC=0
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW job=smooth_first"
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
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256; do show "$f" 1; done
for f in job.log queue-stop.json log-smooth_first/DONE log-smooth_first/STOP log-smooth_first/SHA256SUMS log-smooth_first/gradients.log; do show "run/$f" 0; done
for f in "$R"/status/*.failed.json; do [ ! -e "$f" ] || show "run/status/${f##*/}" 1; done
echo "== SIZES"
( find "$PW" -ignore_readdir_race -path "$PW/code" -prune -o -type f -printf '%s %P\n' | LC_ALL=C sort -k2 ) || fail "the list of sizes"
nc=$(find "$PW/code" -printf x | wc -c) && np=$(find "$PW" -printf x | wc -c) && kib=$(du -sk "$PW" | cut -f1) || fail "the counts"
echo "== USED files and folders $np, of them in the clone $nc; KiB $kib"
finish() { echo "end=$(date -u +%FT%TZ) files=${1:-0} rc=$RC"; exit "$RC"; }
if [ ! -e "$L/DONE" ] && [ ! -e "$L/STOP" ]; then
  [ "$RC" -ne 0 ] || RC=5
  echo "LOGS ONLY: the job has neither DONE nor STOP"; finish
fi
echo "== TAR"
[ ! -e "$L/STOP" ] || [ ! -e "$L/DONE" ] || fail "DONE beside STOP"
for x in "$R" "$L"; do [ -d "$x" ] && [ ! -L "$x" ] || fail "$x: not a folder"; done
for x in "$R/products" "$R/status"; do [ ! -L "$x" ] || fail "$x: a link"; done
bytes() { dd if="$R/$1" iflag=noatime bs=4M status=none; }
declare -A WANT   # path under run/: the digest that the job listed
[ -f "$L/SHA256SUMS" ] && [ ! -L "$L/SHA256SUMS" ] || fail "no SHA256SUMS"
while IFS= read -r row; do
  [[ ${row:0:64} =~ ^[0-9a-f]{64}$ && ${row:64:2} == "  " && -z ${WANT[${row:66}]:-} \
     && ${row:66} =~ ^(products/sf_[a-z0-9_]+(\.audit)?\.npz|status/sf_[a-z0-9_]+(\.failed)?\.json|(made-up|manifest|knots|controls|queue-stop)\.json)$ ]] \
    || { fail "SHA256SUMS: a bad row, or a name twice"; break; }
  WANT[${row:66}]=${row:0:64}
done < <(bytes log-smooth_first/SHA256SUMS)
[ ! -e "$L/DONE" ] || [ "${#WANT[@]}" -eq 41 ] || fail "the job's list names ${#WANT[@]} files, not 41"
cmp -s <(cd "$R" && for f in products/*.npz status/*.json; do [ ! -e "$f" ] || echo "$f"; done | LC_ALL=C sort) \
  <(for f in "${!WANT[@]}"; do [[ $f != */* ]] || echo "$f"; done | LC_ALL=C sort) || fail "products/ and status/ do not hold exactly the listed files"
LIST=(); SUM=0
[ "$RC" -ne 0 ] || while IFS= read -r f; do
  [ -f "$R/$f" ] && [ ! -L "$R/$f" ] || { fail "$f: not a regular file"; continue; }
  if [[ $f == *.audit.npz ]]; then echo "STAYS $(stat -c %s -- "$R/$f") $f"; continue; fi
  s=$(bytes "$f" | sha256sum) && n=$(stat -c %s -- "$R/$f") || { fail "$f: cannot read"; continue; }
  s=${s%% *}; [ "$s" = "${WANT[$f]:-$s}" ] || { fail "$f: sha256 $s, not the listed ${WANT[$f]}"; continue; }
  echo "OK $s $n $f"; LIST+=("$2/run/$f"); SUM=$((SUM + n))
done < <({ [ "${#WANT[@]}" -eq 0 ] || printf '%s\n' "${!WANT[@]}"; echo job.log; echo log-smooth_first/SHA256SUMS
           for f in log-smooth_first/DONE log-smooth_first/STOP log-smooth_first/gradients.log gradients.json; do [ ! -e "$R/$f" ] || echo "$f"; done; } | LC_ALL=C sort)
echo "SIZE-TOTAL $SUM"
[ "$SUM" -le "$LIMIT" ] || fail "the total is over $LIMIT bytes"
[ "$RC" -eq 0 ] || { echo "STOP nothing sent"; finish; }
tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" --null --files-from=<(printf '%s\0' "${LIST[@]}") >&3 || fail "tar"
finish "${#LIST[@]}"
