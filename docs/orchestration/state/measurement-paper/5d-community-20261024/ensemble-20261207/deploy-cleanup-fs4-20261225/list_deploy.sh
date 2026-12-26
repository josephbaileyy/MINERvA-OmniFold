#!/bin/bash
# The director, 2026-12-25 (plan line 54): the READ-ONLY listing of ONE finished code copy, T0's clone at c235a9d1. The folder
# itself is the clone. Made from deploy-cleanup-20261220's rev 10 (vs-rev10.diff is the whole difference).
# NOT this one: the same name without "-deploy" holds T0's results and stays.
# Sent by connect_cleanup.sh as `bash --noprofile --norc -s list` under `env -i`. It writes nothing (GIT_OPTIONAL_LOCKS=0 keeps git
# status from writing the index) and prints no file's contents. It touches no path outside the one literal below.
#   DD <the clone>
#   CLONE <dir-with-.git|file-.git|none>
#   LOCKED <n>            its directories (itself too) that are not ours or not open to us (u=rwx)
#   COUNT <files> <dirs>  find -xdev counts of all of it (dirs include the clone itself)
#   GITDIR <files> <dirs> of these, in .git
#   HEAD <sha>
#   DIRTY <n>             lines of git status --porcelain --ignored --untracked-files=all: every path that differs from the commit
#   OTHER <n>             of these, all but Python cache files (__pycache__/*.pyc), plus what git status doesn't name (see others)
#   OTHER-PATH <line>     once per such path, the first 2,000
#   UNPUSHED <n>          commits made or stashed here that no branch or tag of its remote holds
#   WORKTREES <yes|no>    whether another folder is a worktree of this clone
#   end=<UTC> rc=<0|1>    rc 1: the clone missing or a link, or a count that cannot be made
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = list ] || { echo "STOP usage: list"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
locked() {    # locked <dir> [find options]: how many of its directories are not ours or not open to us (u=rwx)
  find "$1" -xdev "${@:2}" -type d ! \( -user "$(id -u)" -perm -u=rwx \) | wc -l
}
others() {    # others <clone>: a line for every path that is neither the commit's, git's own (.git) nor a Python cache file. What
              # git status names; and after "-- " what it doesn't: empty directories, and what is no file, directory or link
  local s h
  s=$(git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$1" status --porcelain --no-renames --ignored --untracked-files=all) \
    && h=$(find "$1" -xdev -path "$1/.git" -prune -o \( -type d -empty -o ! -type f ! -type d ! -type l \) -printf '%P\n') || return 1
  awk 'NF && !/^([?][?]|!!) ([^"]*\/)?__pycache__\/[^\/"]+[.]pyc$/' <<< "$s" && awk 'NF {print "-- " $0}' <<< "$h"
}
unpushed() {  # unpushed <clone>: commits made or stashed in it that no branch or tag of its remote holds
  git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$1" rev-list --count --branches --reflog HEAD --not --remotes --tags
}
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
rc=0
for DD in /pscratch/sd/j/josephrb/fs4-20261210b-deploy; do
  echo "DD $DD"
  if [ -L "$DD" ] || [ ! -d "$DD" ]; then echo "MISSING-OR-LINK $DD"; rc=1; continue; fi
  if [ -L "$DD/.git" ]; then g=none; elif [ -d "$DD/.git" ]; then g=dir-with-.git; elif [ -f "$DD/.git" ]; then g=file-.git; else g=none; fi
  echo "CLONE $g"
  if k=$(locked "$DD"); then echo "LOCKED $k"; else echo "LOCKED unreadable"; rc=1; fi
  if f=$(find "$DD" -xdev ! -type d | wc -l) && d=$(find "$DD" -xdev -type d | wc -l); then echo "COUNT $f $d"; else echo "COUNT unreadable"; rc=1; fi
  [ "$g" = dir-with-.git ] || { echo "NOT-A-CLONE $DD"; rc=1; continue; }
  if f=$(find "$DD/.git" -xdev ! -type d | wc -l) && d=$(find "$DD/.git" -xdev -type d | wc -l); then echo "GITDIR $f $d"; else echo "GITDIR unreadable"; rc=1; fi
  if k=$(git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$DD" rev-parse HEAD); then echo "HEAD $k"; else echo "HEAD unreadable"; rc=1; fi
  if k=$(git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$DD" status --porcelain --ignored --untracked-files=all | wc -l); then echo "DIRTY $k"; else echo "DIRTY unreadable"; rc=1; fi
  if o=$(others "$DD"); then
    echo "OTHER $(awk 'NF' <<< "$o" | wc -l)"
    awk 'NF && ++n <= 2000 {print "OTHER-PATH " $0}' <<< "$o"
  else echo "OTHER unreadable"; rc=1; fi
  if k=$(unpushed "$DD"); then echo "UNPUSHED $k"; else echo "UNPUSHED unreadable"; rc=1; fi
  if [ -e "$DD/.git/worktrees" ] || [ -L "$DD/.git/worktrees" ]; then echo "WORKTREES yes"; else echo "WORKTREES no"; fi
done
echo "end=$(date -u +%FT%TZ) rc=$rc"
exit "$rc"
