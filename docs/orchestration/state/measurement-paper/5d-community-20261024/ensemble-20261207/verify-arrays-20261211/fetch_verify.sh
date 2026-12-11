#!/bin/bash
# The class verification's fetch (verify-arrays-20261211), sent by connect_verify.sh as `bash -s fetch <PW name> <VDIR
# name>`. Read-only: it prints what one verification directory holds, for the laptop to commit UNREAD.
# Printed: sacct of VDIR/verify.jobid; then FILE sections (sha256, bytes, content) for the job log, login.log,
# cancel.txt, bound.sha256 and out/{guard.json, class-verify.json, class-manifest.tsv, class-repeats.tsv}; then a
# MANIFEST of every file under VDIR except deploy/ (sha256 and size). Content is printed only from a PLAIN file
# (arrays-a's fetch rule): every component below VDIR a real directory or file, no symlink, one hard link, not under
# deploy/. Anything else is listed as SKIPPED and never read. Exit 0, or 3 if anything could not be read.
# Not under set -u.
PS=/pscratch/sd/j/josephrb
[ "$1" = fetch ] && [ "$#" -eq 3 ] || { echo "STOP usage: fetch <PW name> <VDIR name>"; exit 2; }
[[ $2 =~ ^ensemble-arraysa-[a-z][a-z0-9_]*-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not a production arrays-a PW name: $2"; exit 2; }
[[ $3 =~ ^verify-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not a verify-<UTC> name: $3"; exit 2; }
PW=$PS/$2; VDIR=$PW/$3
[ -d "$PW" ] && [ ! -L "$PW" ] && [ -d "$VDIR" ] && [ ! -L "$VDIR" ] || { echo "STOP no $VDIR"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) VDIR=$VDIR"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
plain() {   # plain <path under VDIR>
  local rel=${1#"$VDIR"/} cur=$VDIR part parts
  [ "$rel" != "$1" ] || return 1
  case "/$rel/" in /deploy/*|*/../*|*/./*|*//*) return 1 ;; esac
  IFS=/ read -r -a parts <<< "$rel"
  for part in "${parts[@]}"; do cur=$cur/$part; [ ! -L "$cur" ] || return 1; done
  [ -f "$cur" ] && [ "$(stat -c %h "$cur")" = 1 ]
}
show() {   # each command's status checked before the header is printed
  local h s
  h=$(sha256sum < "$1") && h=${h%% *} && [[ $h =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1"; return; }
  s=$(stat -c %s "$1") && [[ $s =~ ^[0-9]+$ ]] || { fail "stat $1"; return; }
  echo "== FILE ${1#$VDIR/} sha256=$h bytes=$s"; cat "$1" || fail "cat $1"; echo
}
id=
if plain "$VDIR/verify.jobid"; then
  id=$(cat "$VDIR/verify.jobid" 2>/dev/null)
  [[ $id =~ ^[0-9]+$ ]] && echo "verify job $id" || { echo "verify job: unreadable id file"; id=; }
else
  echo "verify job: none recorded"
fi
if [ -n "$id" ]; then
  echo "== sacct $id"
  sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
for f in "$VDIR"/job-*.out "$VDIR"/login.log "$VDIR"/cancel.txt "$VDIR"/bound.sha256 \
         "$VDIR"/out/guard.json "$VDIR"/out/class-verify.json "$VDIR"/out/class-manifest.tsv "$VDIR"/out/class-repeats.tsv; do
  [ -e "$f" ] || [ -L "$f" ] || continue
  if plain "$f"; then show "$f"; else echo "== SKIPPED ${f#$VDIR/} (not a plain file)"; fi
done
echo "== MANIFEST (every file under VDIR except deploy/; sha256 and size)"
( set -o pipefail; cd "$VDIR" && find . -path ./deploy -prune -o -type f -printf '%P\0' | sort -z |
  { e=0
  while IFS= read -r -d '' rel; do
    if plain "$VDIR/$rel"; then
      h=$(sha256sum < "$rel") && h=${h%% *} && s=$(stat -c %s "$rel") || { echo "FETCH-ERROR manifest $rel"; e=3; continue; }
      printf '%s\t%s\t%s\n' "$h" "$s" "$rel"
    else
      printf 'SKIPPED\t-\t%s\n' "$rel"
    fi
  done; exit "$e"; } ) || fail "manifest (find, sort or a row failed)"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
