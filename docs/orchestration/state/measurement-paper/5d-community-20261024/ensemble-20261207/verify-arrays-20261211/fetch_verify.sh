#!/bin/bash
# The class verification's fetch (verify-arrays-20261211), sent by connect_verify.sh as `bash -s fetch <PW name> <VDIR
# name>`. Read-only: it prints what one verification directory holds, for the laptop to commit UNREAD.
# Printed: sacct of VDIR/verify.jobid; then FILE sections (sha256, bytes, content) for the job log, login.log,
# cancel.txt, bound.sha256 and out/{guard.json, class-verify.json, class-manifest.tsv, class-repeats.tsv,
# second-reader.json (a second-reader VDIR; --verdicts-only)} and, for an LL5D rerun VDIR, out/ll5d/ll5d-class.json and
# out/ll5d/<toys|null-roles|extras>/{class-verify.json, class-manifest.tsv, class-repeats.tsv}; for an F0 VDIR,
# out/f0/{f0-class.json, class-verify.json, class-manifest.tsv, class-inputs.tsv}; then a
# MANIFEST of every non-directory entry under VDIR except deploy/ (sha256 and size; SKIPPED for a symlink, a hard
# link, a special file or a name with a newline, printed %q-quoted). Content is printed only from a PLAIN file
# (arrays-a's fetch rule): every component below VDIR a real directory or file, no symlink, one hard link, not under
# deploy/. Anything else is listed as SKIPPED and never read. Exit 0, or 3 if anything could not be read.
# Not under set -u.
PS=/pscratch/sd/j/josephrb
[ "$1" = fetch ] && [ "$#" -eq 3 ] || { echo "STOP usage: fetch <PW name> <VDIR name>"; exit 2; }
[[ $2 =~ ^ensemble-(arraysa-[A-Za-z][A-Za-z0-9_]*|ll5d-rerun)-[0-9]{8}T[0-9]{6}Z$ || $2 = ensemble-latredump-20261210b || $2 =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not a production arrays-a, LL5D rerun, run-3 latredump or F0 submit PW name: $2"; exit 2; }
[[ $3 =~ ^verify-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not a verify-<UTC> name: $3"; exit 2; }
PW=$PS/$2; VDIR=$PW/$3
[ -d "$PW" ] && [ ! -L "$PW" ] && [ -d "$VDIR" ] && [ ! -L "$VDIR" ] || { echo "STOP no $VDIR"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) VDIR=$VDIR"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
plain() {   # plain <path under VDIR>: 0 plain, 1 not plain (a policy skip), 2 a lookup error, 3 absent
  # Every component is looked at with stat (no follow), so a lookup error is never mistaken for a skip (read 3).
  local rel=${1#"$VDIR"/} cur=$VDIR part parts k n
  [ "$rel" != "$1" ] || return 1
  [[ $rel == *$'\n'* ]] && return 1                 # one read below splits at the first newline (verify read 1)
  case "/$rel/" in /deploy/*|*/../*|*/./*|*//*) return 1 ;; esac
  IFS=/ read -r -a parts <<< "$rel"
  for part in "${parts[@]}"; do
    cur=$cur/$part
    if ! k=$(LC_ALL=C stat -c %F -- "$cur" 2>&1); then
      [[ $k == *": No such file or directory" ]] && return 3     # the message's END (read 4: a name may hold it)
      return 2
    fi
    [ "$k" = "symbolic link" ] && return 1
  done
  [ "$k" = "regular file" ] || [ "$k" = "regular empty file" ] || return 1
  n=$(stat -c %h -- "$cur") || return 2
  [ "$n" = 1 ]
}
show() {   # each command's status checked before the header is printed
  local h s
  h=$(sha256sum < "$1") && h=${h%% *} && [[ $h =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1"; return; }
  s=$(stat -c %s "$1") && [[ $s =~ ^[0-9]+$ ]] || { fail "stat $1"; return; }
  echo "== FILE ${1#$VDIR/} sha256=$h bytes=$s"; cat "$1" || fail "cat $1"; echo
}
id=
plain "$VDIR/verify.jobid"; prc=$?
if [ "$prc" = 0 ]; then
  if id=$(cat "$VDIR/verify.jobid") && [[ $id =~ ^[0-9]+$ ]]; then echo "verify job $id"
  else fail "verify.jobid unreadable or not a job id"; id=; fi
elif [ "$prc" = 2 ]; then fail "lookup verify.jobid"
elif [ "$prc" = 3 ]; then echo "verify job: none recorded"
else echo "verify job: SKIPPED (verify.jobid is not a plain file)"
fi
if [ -n "$id" ]; then
  echo "== sacct $id"
  sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
for f in "$VDIR"/job-*.out "$VDIR"/login.log "$VDIR"/cancel.txt "$VDIR"/bound.sha256 \
         "$VDIR"/out/guard.json "$VDIR"/out/class-verify.json "$VDIR"/out/class-manifest.tsv "$VDIR"/out/class-repeats.tsv \
         "$VDIR"/out/second-reader.json "$VDIR"/out/ll5d/ll5d-class.json \
         "$VDIR"/out/ll5d/{toys,null-roles,extras}/{class-verify.json,class-manifest.tsv,class-repeats.tsv} \
         "$VDIR"/out/f0/{f0-class.json,class-verify.json,class-manifest.tsv,class-inputs.tsv}; do
  plain "$f"; prc=$?
  if [ "$prc" = 0 ]; then show "$f"
  elif [ "$prc" = 2 ]; then fail "lookup $(printf %q "${f#$VDIR/}")"
  elif [ "$prc" = 1 ]; then printf '== SKIPPED %q (not a plain file)\n' "${f#$VDIR/}"
  fi                                                # 3: an unmatched glob or an absent optional file
done
echo "== MANIFEST (every file under VDIR except deploy/; sha256 and size)"
( set -o pipefail; cd "$VDIR" && find . -path ./deploy -prune -o ! -type d -printf '%P\0' | sort -z |
  { e=0
  while IFS= read -r -d '' rel; do
    plain "$VDIR/$rel"; prc=$?
    if [ "$prc" = 0 ]; then
      h=$(sha256sum < "$rel") && h=${h%% *} && s=$(stat -c %s "$rel") || { printf 'FETCH-ERROR manifest %q\n' "$rel"; e=3; continue; }
      printf '%s\t%s\t%q\n' "$h" "$s" "$rel" || e=3
    elif [ "$prc" = 2 ] || [ "$prc" = 3 ]; then     # find listed it: absent now is an error too
      printf 'FETCH-ERROR manifest lookup %q\n' "$rel"; e=3
    else
      printf 'SKIPPED\t-\t%q\n' "$rel" || e=3
    fi
  done; exit "$e"; } ) || fail "manifest (find, sort or a row failed)"
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit "$RC"
