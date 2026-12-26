#!/bin/bash
# The director, 2026-12-25 (plan line 54): delete ONE finished code copy, T0's clone at c235a9d1. The folder itself is the clone, so
# all of it goes. Made from deploy-cleanup-20261220's rev 10 (vs-rev10.diff is the whole difference).
# NOT this one: the same name without "-deploy" holds T0's results. It is on KEEP below.
# Sent by connect_cleanup.sh as `bash --noprofile --norc -s delete` under `env -i`.
# Everything is pinned below as literals: the clone, its commit M, and its counts.
# PRECHECK before the removal (one failure: STOP, nothing removed):
#   the clone is a real dir (no link) with a .git DIR and HEAD == the pinned M;
#   LOCKED: every directory in it, itself too, is ours and u=rwx, because rm needs both in every directory it empties;
#   its files, dirs (find -xdev) and DIRTY (git status --porcelain --ignored --untracked-files=all | wc -l) are EXACTLY the COUNTS
#   pinned below from the committed listing; PENDING until that LIST has run and the director has read it;
#   OTHER: besides the commit's files, .git and Python cache files (__pycache__/*.pyc) it holds NOTHING, whatever the list said;
#   no commit or stash in it that its remote doesn't hold, and no other folder that is a worktree of it.
#   A count that cannot be made STOPs too.
# KEEP (rev 4; U139-WEIGHTS-KEEP-1221, CENSUS-KEEP-ROUTE; here also T0's results): the folders below are never a
#   deletion target. keep_guard STOPs, for the clone BEFORE the COUNTS check and the
#   precheck, and again just before its rm, if the path is not absolute and canonical, is or
#   lies inside a KEEP path, contains one, or resolves (realpath -e) to one or into one. Rev 5 (the outside review of
#   #2519): also if a KEEP path resolves to a place inside it (D2), and if any of these paths cannot be resolved for a
#   reason other than being absent (D4: a dangling link, a link loop, a permission or I/O error).
# Then: rm -rf --one-file-system -- "${DD:?}", and a STOP if the clone still exists. Nothing beside it is touched.
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = delete ] || { echo "STOP usage: delete"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
KEEP='/pscratch/sd/j/josephrb/ensemble-refree-leg-20261211
/pscratch/sd/j/josephrb/ensemble-arraysa-universes139-20261221T031354Z
/pscratch/sd/j/josephrb/ensemble-arraysa-seeds-20261219T135543Z
/pscratch/sd/j/josephrb/ensemble-arraysa-seeds139-20261219T223544Z
/pscratch/sd/j/josephrb/ensemble-arraysa-laterals139-20261218T142603Z
/pscratch/sd/j/josephrb/ensemble-arraysa-periods139-20261219T061733Z
/pscratch/sd/j/josephrb/fs4-20261210b'
resolve() {   # resolve <path>: its real path; nothing, rc 0, if it is absent; rc 1 if it cannot be resolved
  local r
  if r=$(realpath -e -- "$1" 2>&1); then printf '%s\n' "$r"; return 0; fi
  [[ $r == *": No such file or directory" ]] && [ ! -e "$1" ] && [ ! -L "$1" ]
}
keep_guard() {   # keep_guard <path>: STOP unless the path is clear of every KEEP path (see the header)
  local p=$1 k q rp rk
  case "$p" in /*) ;; *) stop "KEEP: $p is not an absolute path" ;; esac
  case "$p" in *//*|*/./*|*/../*|*/.|*/..|*/) stop "KEEP: $p is not a canonical path" ;; esac
  rp=$(resolve "$p") || stop "KEEP: $p cannot be resolved"
  rp=${rp:-$p}
  while IFS= read -r k; do
    for q in "$p" "$rp"; do
      case "$q" in "$k"|"$k"/*) stop "KEEP: $p is or lies inside KEEP $k" ;; esac
      case "$k" in "$q"/*) stop "KEEP: $p contains KEEP $k" ;; esac
    done
    rk=$(resolve "$k") || stop "KEEP: KEEP $k cannot be resolved"
    [ -n "$rk" ] || continue
    case "$rp" in "$rk"|"$rk"/*) stop "KEEP: $p resolves into KEEP $k" ;; esac
    case "$rk" in "$rp"/*) stop "KEEP: KEEP $k resolves inside $p" ;; esac
  done <<< "$KEEP"
}
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
# the clone | its commit M
ROWS='/pscratch/sd/j/josephrb/fs4-20261210b-deploy|c235a9d139955c2219603e7d44bb41c2f09b901a'
# the clone | files | dirs | dirty, from the committed listing's COUNT and DIRTY lines
COUNTS='/pscratch/sd/j/josephrb/fs4-20261210b-deploy|51565|5811|24'
measure() {   # measure <clone>: "<files> <dirs> <dirty>"
  local f d k
  f=$(find "$1" -xdev ! -type d | wc -l) && d=$(find "$1" -xdev -type d | wc -l) \
    && k=$(git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$1" status --porcelain --ignored --untracked-files=all | wc -l) || return 1
  echo "$f $d $k"
}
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
pinned() {    # pinned <clone>: its ONE COUNTS row as "<files> <dirs> <dirty>" (rc 1 if none or several)
  awk -F'|' -v p="$1" '$1 == p {n++; r = $2 " " $3 " " $4} END {if (n == 1) print r; else exit 1}' <<< "$COUNTS"
}
head_of() { git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$1" rev-parse HEAD 2>/dev/null; }
# --- KEEP, before anything else
while IFS='|' read -r DD M; do keep_guard "$DD"; done <<< "$ROWS"
# --- precheck (no removal yet)
[ "$COUNTS" != PENDING ] || stop "the listing's counts are not pinned yet (COUNTS is PENDING)"
while IFS='|' read -r DD M; do
  [ ! -L "$DD" ] && [ -d "$DD" ] || stop "$DD is missing or a link"
  [ ! -L "$DD/.git" ] && [ -d "$DD/.git" ] || stop "$DD is not a clone (a dir with a .git dir)"
  [ "$(head_of "$DD")" = "$M" ] || stop "$DD HEAD is not $M"
  l=$(locked "$DD") || stop "$DD cannot be checked for write permission"
  [ "$l" = 0 ] || stop "$DD is LOCKED: $l of its directories are not ours or not writable"
  want_c=$(pinned "$DD") || stop "$DD has no single COUNTS row"
  have_c=$(measure "$DD") || stop "cannot measure $DD"
  [ "$have_c" = "$want_c" ] || stop "$DD files/dirs/dirty are [$have_c], not the listed [$want_c]"
  o=$(others "$DD") || stop "$DD cannot be checked for other paths"
  [ -z "$o" ] || stop "$DD holds $(wc -l <<< "$o") paths that are neither the commit's nor Python cache files; the first: $(head -n 1 <<< "$o")"
  u=$(unpushed "$DD") || stop "$DD cannot be checked for commits of its own"
  [ "$u" = 0 ] || stop "$DD holds $u commits that its remote doesn't"
  [ ! -e "$DD/.git/worktrees" ] && [ ! -L "$DD/.git/worktrees" ] || stop "another folder is a worktree of $DD"
  echo "PRECHECK OK $DD"
done <<< "$ROWS"
# --- removal: the pinned literal, nothing else
while IFS='|' read -r DD M; do
  keep_guard "${DD:?}"
  rm -rf --one-file-system -- "${DD:?}" || stop "rm $DD failed"
  [ ! -e "$DD" ] && [ ! -L "$DD" ] || stop "$DD still exists"
  echo "REMOVED $DD"
done <<< "$ROWS"
echo "end=$(date -u +%FT%TZ) rc=0"
