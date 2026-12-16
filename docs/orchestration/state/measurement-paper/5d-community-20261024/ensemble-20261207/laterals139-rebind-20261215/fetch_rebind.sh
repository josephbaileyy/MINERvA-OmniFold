#!/bin/bash
# laterals139 stage 1: the fetch (laterals139-rebind-20261215), sent by connect_rebind.sh as `bash -s fetch <PW name>`.
# Read-only: it prints what one rebind PW holds, for the laptop to commit UNREAD. verify-arrays' fetch_verify.sh with
# the PW in place of a VDIR and this package's files (the plain-file rule, show and the manifest are carried VERBATIM).
# Printed: sacct of PW/rebind.jobid; then FILE sections (sha256, bytes, content) for the job log, login.log,
# cancel.txt, bound.sha256, rebind.jobid-cluster (a cluster-routed submit only) and out/{run.json, SHA256SUMS, records/<E>.json, <E>/rebind.out, <E>/rebind.err}; then a
# MANIFEST of every non-directory entry under PW except deploy/ (sha256 and size, so each rebound npz is listed by its
# digest, never printed; SKIPPED for a symlink, a hard link, a special file or a name with a newline, %q-quoted).
# Content is printed only from a PLAIN file: every component below PW a real directory or file, no symlink, one hard
# link, not under deploy/. Exit 0, or 3 if anything could not be read. Not under set -u.
PS=/pscratch/sd/j/josephrb
[ "$1" = fetch ] && [ "$#" -eq 2 ] || { echo "STOP usage: fetch <PW name>"; exit 2; }
[[ $2 =~ ^ensemble-rebind139-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP not a rebind139 PW name: $2"; exit 2; }
PW=$PS/$2
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) PW=$PW"
RC=0
fail() { echo "FETCH-ERROR $*"; RC=3; }
plain() {   # plain <path under PW>: 0 plain, 1 not plain (a policy skip), 2 a lookup error, 3 absent
  # Every component is looked at with stat (no follow), so a lookup error is never mistaken for a skip (read 3).
  local rel=${1#"$PW"/} cur=$PW part parts k n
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
  echo "== FILE ${1#$PW/} sha256=$h bytes=$s"; cat "$1" || fail "cat $1"; echo
}
id=
plain "$PW/rebind.jobid"; prc=$?
if [ "$prc" = 0 ]; then
  if id=$(cat "$PW/rebind.jobid") && [[ $id =~ ^[0-9]+$ ]]; then echo "rebind job $id"
  else fail "rebind.jobid unreadable or not a job id"; id=; fi
elif [ "$prc" = 2 ]; then fail "lookup rebind.jobid"
elif [ "$prc" = 3 ]; then echo "rebind job: none recorded"
else echo "rebind job: SKIPPED (rebind.jobid is not a plain file)"
fi
if [ -n "$id" ]; then
  echo "== sacct $id"
  sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS,AllocTRES || fail "sacct rc $?"
fi
for f in "$PW"/job-*.out "$PW"/login.log "$PW"/cancel.txt "$PW"/bound.sha256 "$PW"/rebind.jobid-cluster \
         "$PW"/out/run.json "$PW"/out/SHA256SUMS "$PW"/out/records/*.json "$PW"/out/*/rebind.out "$PW"/out/*/rebind.err; do
  plain "$f"; prc=$?
  if [ "$prc" = 0 ]; then show "$f"
  elif [ "$prc" = 2 ]; then fail "lookup $(printf %q "${f#$PW/}")"
  elif [ "$prc" = 1 ]; then printf '== SKIPPED %q (not a plain file)\n' "${f#$PW/}"
  fi                                                # 3: an unmatched glob or an absent optional file
done
echo "== MANIFEST (every file under PW except deploy/; sha256 and size; the npz outputs by digest only)"
( set -o pipefail; cd "$PW" && find . -path ./deploy -prune -o ! -type d -printf '%P\0' | sort -z |
  { e=0
  while IFS= read -r -d '' rel; do
    plain "$PW/$rel"; prc=$?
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
