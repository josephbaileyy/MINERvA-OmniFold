#!/bin/bash
# DIR-RULING-PSCRATCH-INODES-1220 (2); rev 10 (the director, 2026-12-23): the READ-ONLY, count-only listing of SIX finished deploy
# dirs: the debugs of set A's batch 4 (job 63704021) and of periods139r (job 63709713), and eav139's four verify copies in the runs of
# periods139r and set A's batches 2, 3 and 4 (jobs 63717154, 63711736, 63713668, 63719515; a wrapper only). The production deploy of
# each of those runs is another folder, not listed. The periods139 verify copy lies inside a KEEP PW and is not listed either.
# Sent by connect_cleanup.sh as `bash --noprofile --norc -s list` under `env -i`. It writes nothing and prints no
# file's contents or names below DD's children: only counts, the wrapper's HEAD commit and, per git child, the number of
# status lines (computing them reads the tree; GIT_OPTIONAL_LOCKS=0 keeps it from writing the index). It
# touches no path outside the six literal "<PW>/deploy" dirs below.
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
for PW in /pscratch/sd/j/josephrb/ensemble-debug-arraysa-setA139b2-20261222T192624Z \
  /pscratch/sd/j/josephrb/ensemble-debug-arraysa-periods139r-20261222T210400Z \
  /pscratch/sd/j/josephrb/ensemble-arraysa-periods139r-20261222T215543Z/verify-20261222T225441Z \
  /pscratch/sd/j/josephrb/ensemble-arraysa-setA139b2-20261222T150600Z/verify-20261222T213659Z \
  /pscratch/sd/j/josephrb/ensemble-arraysa-setA139b3-20261222T165400Z/verify-20261222T220632Z \
  /pscratch/sd/j/josephrb/ensemble-arraysa-setA139b4-20261222T200502Z/verify-20261222T233958Z; do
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
