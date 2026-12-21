#!/bin/bash
# The stage0fetch fetch step s (saul; cloned from tapestage-20261212), sent on stdin by connect_tapestage.sh as
# `bash -s fetch`. Read-only: it prints what the
# job left under TOP, for the laptop to commit UNREAD. No npz is printed: each staged file appears as a mode, size and
# sha256 line only (re-hashed here, independently of the stager). Printed: sacct of the job in work/job.jobid, the job
# log, login.log, RECEIPT.json, SHA256SUMS, the stager's hsi stderr, then the MANIFEST of every file under TOP except
# the deploy. `bash -s fetch2` does the same for RUN 2's TOP; `fetch3` and `fetch3h` for RUN 3's and its fallback's;
# `fetch4` for RUN 4's (the director, 2026-12-21: the 5B period products).
# Not under set -u.
[ "$#" -eq 1 ] || { echo "STOP usage: fetch | fetch2 | fetch3 | fetch3h | fetch4"; exit 2; }
clear_slurm_env() {   # read 6 (D01): the package's ONE clearing of the Slurm client environment, the same text in each script
  cleared=
  for v in $(compgen -e SBATCH_) $(compgen -e SLURM_) $(compgen -e SQUEUE_) $(compgen -e SACCT_) $(compgen -e SCANCEL_) $(compgen -e SCONTROL_); do
    cleared="$cleared $v"; unset "$v"
  done
}
clear_slurm_env
TOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212
# D01 (2026-12-13): run 2's TOP renamed; the 05:17Z TOP ensemble-stage0fetch2-20261212 stays as evidence
TOP2=/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213
TOP3=/pscratch/sd/j/josephrb/ensemble-stage0fetch3-20261213
TOP3H=/pscratch/sd/j/josephrb/ensemble-stage0fetch3h-20261213
TOP4=/pscratch/sd/j/josephrb/ensemble-stage0fetch4-20261221
case "$1" in
  fetch) ;;
  fetch2) TOP=$TOP2 ;;
  fetch3) TOP=$TOP3 ;;
  fetch3h) TOP=$TOP3H ;;
  fetch4) TOP=$TOP4 ;;
  *) echo "STOP usage: fetch | fetch2 | fetch3 | fetch3h | fetch4"; exit 2 ;;
esac
WK=$TOP/work
[ -d "$TOP" ] && [ ! -L "$TOP" ] || { echo "STOP no $TOP"; exit 2; }
# read 7 (MAJOR 1): no link inside TOP on a path read below. work/, work/logs/ and logs-stage/ must each be absent or a
# real directory at its own physical path under TOP, and work/job.jobid absent or a regular file: a TOP whose work/ links
# to another run's work/ would otherwise print that run's job, sacct and logs.
PTOP=$(cd "$TOP" && pwd -P) || { echo "STOP cannot resolve $TOP"; exit 2; }
for c in "$WK" "$WK/logs" "$TOP/logs-stage"; do
  [ -e "$c" ] || [ -L "$c" ] || continue
  [ -d "$c" ] && [ ! -L "$c" ] && [ "$(cd "$c" && pwd -P)" = "$PTOP/${c#"$TOP"/}" ] \
    || { echo "STOP $c is a link, or not a directory at its own path under TOP"; exit 2; }
done
if [ -e "$WK/job.jobid" ] || [ -L "$WK/job.jobid" ]; then
  [ -f "$WK/job.jobid" ] && [ ! -L "$WK/job.jobid" ] || { echo "STOP $WK/job.jobid is a link or not a regular file"; exit 2; }
fi
# read 8 (MAJOR 1): no name under TOP may hold a newline or a tab (the MANIFEST below is tab- and newline-delimited, so
# such a name could forge a row naming a file outside TOP); the name itself is not printed. And no file whose bytes
# are printed may have a second hard link (it could be another run's job id or log).
bad=$(find "$TOP" \( -name $'*\n*' -o -name $'*\t*' \) -print -quit) || { echo "STOP find rc $? under $TOP"; exit 2; }
[ -z "$bad" ] || { echo "STOP a name under $TOP holds a newline or a tab"; exit 2; }
for f in "$WK/job.jobid" "$WK"/logs/*.out "$WK"/logs/*.err "$WK"/logs/*.log "$TOP"/RECEIPT.json "$TOP"/SHA256SUMS "$TOP"/logs-stage/*.err; do
  [ -f "$f" ] && [ ! -L "$f" ] || continue
  nl=$(stat -c %h -- "$f") || { echo "STOP stat ${f#"$TOP"/}"; exit 2; }
  [ "$nl" = 1 ] || { echo "STOP ${f#"$TOP"/} has $nl hard links (another file's bytes?)"; exit 2; }
done
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
echo "cleared:${cleared:- none}"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
id=$(cat "$WK/job.jobid" 2>/dev/null)
if [[ $id =~ ^[0-9]+$ ]]; then
  echo "job $id"; echo "== sacct $id"
  sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,QOS,AllocTRES || fail "sacct rc $?"
else
  echo "job: no local job id; job.jobid holds [$(printf '%s' "$id" | tr '\n' ';')]"
fi
show() {
  local d b
  d=$(sha256sum "$1") || { fail "sha256sum $1"; return; }
  b=$(stat -c %s "$1") || { fail "stat $1"; return; }
  echo "== FILE ${1#$TOP/} sha256=${d%% *} bytes=$b"; cat "$1" || fail "cat $1"; echo
}
for f in "$WK"/logs/*.out "$WK"/logs/*.err "$WK"/logs/*.log "$TOP"/RECEIPT.json "$TOP"/SHA256SUMS "$TOP"/logs-stage/*.err; do
  [ -f "$f" ] && [ ! -L "$f" ] && show "$f"
done
echo "== MANIFEST (every entry under TOP except the deploy: mode, bytes, sha256, path)"
list=$(find "$TOP" -path "$WK/deploy" -prune -o ! -type d -printf '%M\t%s\t%P\n') || fail "find rc $?"
while IFS=$'\t' read -r mode size rel; do
  [ -n "$rel" ] || continue
  if [ -f "$TOP/$rel" ] && [ ! -L "$TOP/$rel" ]; then
    if d=$(sha256sum "$TOP/$rel"); then d=${d%% *}; else fail "sha256sum $rel"; d=unreadable; fi
  else d=not-a-regular-file; fi
  printf '%s\t%s\t%s\t%s\n' "$mode" "$size" "$d" "$rel"
done <<< "$(printf '%s\n' "$list" | sort -t$'\t' -k3)"
echo "== DIRS"
find "$TOP" -path "$WK/deploy" -prune -o -type d -printf '%M\t%P\n' | sort -t$'\t' -k2 || fail "find dirs"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit $RC
