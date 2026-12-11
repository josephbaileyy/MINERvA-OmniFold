#!/bin/bash
# ENSEMBLE §7 item 3: the class copy's fetch (saul), sent on stdin by connect_ensemble_copy.sh as
# `bash -s fetch <class> <list|copy|hpss>`. Read-only, and on pscratch only (never CFS): it prints what one phase's job
# left under PW=$CR/<class>/<mode>, for the laptop to commit UNREAD:
#   - sacct of the job named in PW/<mode>.jobid;
#   - every file under PW/logs, and PW's own outputs: list.tsv, list.out/.err (list), copy.out/.err and the pscratch
#     copies of COPY.SHA256SUMS and COPY-RECORD.json (copy), hpss.out and the HPSS receipts under PW/lane/hpss (hpss),
#     each with its sha256 and size;
#   - a manifest of every file under PW except the deploy.
# Not under set -u.
CR=/pscratch/sd/j/josephrb/ensemble-copy-20261209
export LC_ALL=C                   # the manifest is sorted bytewise, whatever the login locale
[ "$1" = fetch ] && [ "$#" -eq 3 ] || { echo "STOP usage: fetch <class> <list|copy|hpss>"; exit 2; }
C=$2; MODE=$3
[[ $C =~ ^[a-z][a-z0-9_-]{0,40}$ ]] || { echo "STOP the class is not a class name"; exit 2; }
case "$MODE" in list|copy|hpss) ;; *) echo "STOP mode must be list, copy or hpss"; exit 2 ;; esac
PW=$CR/$C/$MODE
for d in "$CR" "$CR/$C" "$PW"; do            # top-down: no symlinked directory on the way to PW
  [ -L "$d" ] && { echo "STOP no $PW ($d is a symlink)"; exit 2; }
  [ -d "$d" ] || { echo "STOP no $PW ($d is not a directory)"; exit 2; }
done
echo "host=$(hostname) start=$(date -u +%FT%TZ) class=$C mode=$MODE"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
id=
[ ! -L "$PW/$MODE.jobid" ] && [ -f "$PW/$MODE.jobid" ] && id=$(cat "$PW/$MODE.jobid" 2>/dev/null)
if [[ $id =~ ^[0-9]+$ ]]; then
  echo "== sacct $id"
  sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
else
  echo "$MODE job: none recorded (partial submit)"
fi
show() {
  local d; d=$(sha256sum "$1") || d=FAILED; d=${d%% *}
  [[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1"; d=UNREAD; }
  echo "== FILE ${1#$PW/} sha256=$d bytes=$(stat -c %s "$1")"; cat "$1" || fail "cat $1"; echo
}
# plain() $1 (relative to PW): no component is a symlink (each lstat'd, -L first, nothing followed), and the last is a
# regular file. A glob is expanded only in a directory that is not a link.
plain() {
  local p=$PW part parts
  IFS=/ read -r -a parts <<< "$1"
  for part in "${parts[@]}"; do p=$p/$part; [ -L "$p" ] && return 1; done
  [ -f "$p" ]
}
files=()
if [ -L "$PW/logs" ]; then fail "logs is a symlink: not read"; else files+=("$PW"/logs/*); fi
files+=("$PW"/list.tsv "$PW"/list.out "$PW"/list.err "$PW"/copy.out "$PW"/copy.err "$PW"/COPY.SHA256SUMS \
        "$PW"/COPY-RECORD.json "$PW"/hpss.out)
if [ -L "$PW/lane" ] || [ -L "$PW/lane/hpss" ]; then fail "lane/hpss is a symlink: not read"; else files+=("$PW"/lane/hpss/*); fi
for f in "${files[@]}"; do
  plain "${f#$PW/}" && show "$f"
done
echo "== MANIFEST (every file under PW except the deploy)"
# a .tape directory is reported and pruned, never descended into
list=$(find "$PW" -path "$PW/deploy" -prune -o -name .tape -printf '/TAPE\t%P\n' -prune -o -type f -printf '%P\t%s\n') \
  || fail "find rc $?"
sorted=$(printf '%s\n' "$list" | sort) || { fail "sort rc $?"; sorted=; }
while IFS=$'\t' read -r rel size; do
  [ -n "$rel" ] || continue
  [ "$rel" = /TAPE ] && { fail ".tape directory $size: not walked"; continue; }
  plain "$rel" || { fail "$rel: a symlinked component, or not a regular file: not hashed"; continue; }
  d=$(sha256sum "$PW/$rel") || d=FAILED; d=${d%% *}
  [[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $rel"; continue; }
  printf '%s\t%s\t%s\n' "$d" "$size" "$rel"
done <<< "$sorted"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit $RC
