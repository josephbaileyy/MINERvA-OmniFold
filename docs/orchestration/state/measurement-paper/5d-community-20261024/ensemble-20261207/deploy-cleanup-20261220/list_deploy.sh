#!/bin/bash
# DIR-RULING-PSCRATCH-INODES-1220 (2); rev 9 (CLEANUP9-REV-1222): the READ-ONLY, count-only listing of THREE finished deploy dirs:
# set A batch 3's STOPPED submit (jobs 63695598, 63695600, 63695602, all cancelled before they started), the first seeds debug
# (job 63049284) and ll5d-pilot-part's refused re-smoke (no job; a wrapper only). Batch 3's live run,
# ensemble-arraysa-setA139b3-20261222T165400Z, and the seeds debug on ops' keep-list,
# ensemble-debug-arraysa-seeds-20261219T130718Z, are other PWs, not listed.
# Sent by connect_cleanup.sh as `bash --noprofile --norc -s list` under `env -i`. It writes nothing and prints no
# file's contents or names below DD's children: only counts, the wrapper's HEAD commit and, per git child, the number of
# status lines (computing them reads the tree; GIT_OPTIONAL_LOCKS=0 keeps it from writing the index). It
# touches no path outside the three literal "<PW>/deploy" dirs below.
#   DD <PW>/deploy
#   LOCKED . <n>                         DD itself: 1 if it is not ours or not open to us (u=rwx), else 0
#   CHILD <name> <dir|file|link|other> <dir-with-.git|file-.git|none>     every direct child of DD, sorted
#   COUNT <name> <files> <dirs>                                           find -xdev counts (dirs include the child)
#   LOCKED <name> <n>                    once per dir child, after its COUNT: its directories (itself too) that are not ours or not u=rwx
#   DIRTY <name> <n|nogit>               once per CHILD, after its COUNT and LOCKED: for a git dir, git status --porcelain
#                                        --ignored --untracked-files=all | wc -l; else nogit
#                                        (GIT_OPTIONAL_LOCKS=0: status takes no lock and never rewrites the index)
#   HEAD <sha>                                                            git -C <DD>/wrapper rev-parse HEAD
#   end=<UTC> rc=<0|1>                                                    rc 1: a DD missing or a link, an odd name, or an unreadable count
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = list ] || { echo "STOP usage: list"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
locked() {    # locked <dir> [find options]: how many of its directories are not ours or not open to us (u=rwx)
  find "$1" -xdev "${@:2}" -type d ! \( -user "$(id -u)" -perm -u=rwx \) | wc -l
}
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
rc=0
for PW in /pscratch/sd/j/josephrb/ensemble-arraysa-setA139b3-20261222T164136Z \
  /pscratch/sd/j/josephrb/ensemble-debug-arraysa-seeds-20261212T021001Z \
  /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke-20261211; do
  DD=$PW/deploy
  echo "DD $DD"
  if [ -L "$PW" ] || [ ! -d "$PW" ] || [ -L "$DD" ] || [ ! -d "$DD" ]; then echo "MISSING-OR-LINK $DD"; rc=1; continue; fi
  if k=$(locked "$DD" -maxdepth 0); then echo "LOCKED . $k"; else echo "LOCKED . unreadable"; rc=1; fi
  while IFS= read -r -d '' p; do
    n=${p##*/}
    if ! [[ $n =~ ^[A-Za-z0-9._-]+$ ]]; then echo "CHILD-ODDNAME (not printed)"; rc=1; continue; fi
    if [ -L "$p" ]; then t=link; elif [ -d "$p" ]; then t=dir; elif [ -f "$p" ]; then t=file; else t=other; fi
    if [ -L "$p/.git" ]; then g=none; elif [ -d "$p/.git" ]; then g=dir-with-.git; elif [ -f "$p/.git" ]; then g=file-.git; else g=none; fi
    echo "CHILD $n $t $g"
    if [ "$t" = dir ]; then
      f=$(find "$p" -xdev ! -type d | wc -l) && d=$(find "$p" -xdev -type d | wc -l) || { echo "COUNT $n unreadable"; echo "LOCKED $n unreadable"; rc=1; continue; }
      echo "COUNT $n $f $d"
      if k=$(locked "$p"); then echo "LOCKED $n $k"; else echo "LOCKED $n unreadable"; rc=1; fi
    fi
    if [ "$t" = dir ] && [ "$g" != none ]; then
      k=$(git -c core.hooksPath=/dev/null -C "$p" status --porcelain --ignored --untracked-files=all | wc -l) \
        || { echo "DIRTY $n unreadable"; rc=1; continue; }
      echo "DIRTY $n $k"
    else
      echo "DIRTY $n nogit"
    fi
  done < <(find "$DD" -mindepth 1 -maxdepth 1 -print0 | sort -z)
  if [ -d "$DD/wrapper/.git" ] && [ ! -L "$DD/wrapper" ]; then
    echo "HEAD $(git -c core.hooksPath=/dev/null -C "$DD/wrapper" rev-parse HEAD 2>/dev/null || echo unreadable)"
  fi
done
echo "end=$(date -u +%FT%TZ) rc=$rc"
exit "$rc"
