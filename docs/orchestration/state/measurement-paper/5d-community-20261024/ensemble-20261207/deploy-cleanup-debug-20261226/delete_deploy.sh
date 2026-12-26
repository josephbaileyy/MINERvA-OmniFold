#!/bin/bash
# The director, 2026-12-26: delete ONE finished test folder, the small test of 11 December before the 175 variations at 135 MeV.
# NOT the production folder ensemble-arraysa-universes-20261211T033148Z, which has nearly the same name. It is on KEEP below.
# Sent by connect_cleanup.sh as `bash --noprofile --norc -s delete` under `env -i`.
# PRECHECK before the removal (one failure: STOP, nothing removed):
#   KEEP: the folder isn't, doesn't contain, and doesn't resolve to or into, a folder that must stay (from deploy-cleanup-20261220);
#   MUST: every line below is among the facts, whatever the list said: all ours and writable, nothing outside the two checkouts that
#     isn't on the known list, in the checkouts nothing but the commits' files and Python cache files, no commit of its own, exactly
#     the one worktree inside the folder, no link into it, no checkout that borrows from it;
#   FACTS: all facts are, byte for byte, those of the committed list. PENDING until that list has run and been read.
# Then: rm -rf --one-file-system -- "${PW:?}", and a STOP if the folder still exists. Nothing beside it is touched.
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
/pscratch/sd/j/josephrb/fs4-20261210b
/pscratch/sd/j/josephrb/ensemble-arraysa-universes-20261211T033148Z'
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
# >>> facts: the same block in list_deploy.sh and delete_deploy.sh (a test compares them)
SCR=/pscratch/sd/j/josephrb
PW=$SCR/ensemble-debug-arraysa-universes-20261211T022921Z
W=$PW/deploy/wrapper                                              # the clone
P=$PW/deploy/producer-4231b14de5ea693e92cb31b1358a816b5c2f6625    # its one worktree
# what lies outside the two checkouts: type, size (files only), path. From the fetch of 11 December, which names every file there
EXPECT='d	-	debug
d	-	debug/S1_2p2h_0
d	-	debug/S1_2p2h_0/product
d	-	debug/S1_2p2h_0/product/ensemble-columns
d	-	debug/S1_2p2h_0/product/ensemble-union
d	-	debug/S1_Flux_0
d	-	debug/S1_Flux_0/product
d	-	debug/S1_Flux_0/product/ensemble-columns
d	-	debug/S1_Flux_0/product/ensemble-union
d	-	debug/S1_GEANT_Neutron_1
d	-	debug/S1_GEANT_Neutron_1/product
d	-	debug/S1_GEANT_Neutron_1/product/ensemble-columns
d	-	debug/S1_GEANT_Neutron_1/product/ensemble-union
d	-	debug/S1_MinosEfficiency_0
d	-	debug/S1_MinosEfficiency_0/product
d	-	debug/S1_MinosEfficiency_0/product/ensemble-columns
d	-	debug/S1_MinosEfficiency_0/product/ensemble-union
d	-	debug/logs
d	-	debug/logs-table
d	-	debug/table
d	-	deploy
d	-	deploy/producer-4231b14de5ea693e92cb31b1358a816b5c2f6625
d	-	deploy/wrapper
d	-	job
d	-	logs
d	-	tables
f	0	debug/logs-table/make-table.err
f	11752	debug/S1_2p2h_0/run.json
f	1197102	tables/arrays-a-universes.json
f	12043	debug/S1_GEANT_Neutron_1/run.json
f	12064	debug/S1_MinosEfficiency_0/run.json
f	12150	debug/S1_Flux_0/run.json
f	1215420643	debug/table/of_inputs_5d.table.npz
f	131399136	debug/S1_2p2h_0/product/ensemble-columns/S1_2p2h_0.w.npz
f	131399136	debug/S1_Flux_0/product/ensemble-columns/S1_Flux_0.w.npz
f	131399136	debug/S1_GEANT_Neutron_1/product/ensemble-columns/S1_GEANT_Neutron_1.w.npz
f	131399136	debug/S1_MinosEfficiency_0/product/ensemble-columns/S1_MinosEfficiency_0.w.npz
f	15700	debug/debug-run.json
f	167	ENS-DEBUG-PW.json
f	175	debug/logs-table/make-table.out
f	181	debug/logs/S1_GEANT_Neutron_1.out
f	183	debug/logs/S1_MinosEfficiency_0.out
f	186	debug/logs/S1_2p2h_0.out
f	2	logs/tee.rc
f	224	debug/logs/S1_Flux_0.out
f	2890	bound.sha256
f	3358	logs/login.log
f	3611	debug/logs/S1_2p2h_0.err
f	3611	debug/logs/S1_Flux_0.err
f	3611	debug/logs/S1_GEANT_Neutron_1.err
f	3611	debug/logs/S1_MinosEfficiency_0.err
f	379	debug/S1_2p2h_0/SHA256SUMS
f	379	debug/S1_Flux_0/SHA256SUMS
f	406	debug/S1_GEANT_Neutron_1/SHA256SUMS
f	412	debug/S1_MinosEfficiency_0/SHA256SUMS
f	532	logs/env-debug-62989600-x.log
f	568	debug/S1_2p2h_0/ensemble_data.done
f	568	debug/S1_Flux_0/ensemble_data.done
f	595	debug/S1_GEANT_Neutron_1/ensemble_data.done
f	601	debug/S1_MinosEfficiency_0/ensemble_data.done
f	646600	debug/S1_2p2h_0/product/ensemble-union/S1_2p2h_0.union.npz
f	646600	debug/S1_Flux_0/product/ensemble-union/S1_Flux_0.union.npz
f	646600	debug/S1_GEANT_Neutron_1/product/ensemble-union/S1_GEANT_Neutron_1.union.npz
f	646600	debug/S1_MinosEfficiency_0/product/ensemble-union/S1_MinosEfficiency_0.union.npz
f	7113	logs/ensarradbg_uni_62989600.out
f	9	debug.jobid
f	9293	job/sbatch_arrays_a.sh
f	96036	debug/S1_Flux_0/product/S1_Flux_0.npz
f	96038	debug/S1_2p2h_0/product/S1_2p2h_0.npz
f	96038	debug/S1_GEANT_Neutron_1/product/S1_GEANT_Neutron_1.npz
f	96046	debug/S1_MinosEfficiency_0/product/S1_MinosEfficiency_0.npz'
g() { git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$@" < /dev/null; }
count() { find "$@" -printf . | wc -c; }
locked() { count "$@" \( ! -user "$(id -u)" -o -type d ! -perm -u=rwx \); }   # entries that aren't ours, directories not open to us
others() {    # others <checkout>: a line for every path that is neither the commit's, git's own (.git) nor a Python cache file. What
              # git status names; and after "-- " what it doesn't: empty directories, and what is no file, directory or link
  local s h
  s=$(g "$1" status --porcelain --no-renames --ignored --untracked-files=all) \
    && h=$(find "$1" -xdev -path "$1/.git" -prune -o \( -type d -empty -o ! -type f ! -type d ! -type l \) -printf '%P\n') || return 1
  awk 'NF && !/^([?][?]|!!) ([^"]*\/)?__pycache__\/[^\/"]+[.]pyc$/' <<< "$s" && awk 'NF {print "-- " $0}' <<< "$h"
}
outside() {   # every difference between EXPECT and what is there, outside the two checkouts
  local h
  h=$(find "$PW" -xdev -mindepth 1 \( -type d -printf 'd\t-\t%P\n' -o -printf '%y\t%s\t%P\n' \) \( -path "$W" -o -path "$P" \) -prune) || return 1
  { diff <(sort <<< "$EXPECT") <(sort <<< "$h") || [ $? = 1 ]; } | sed -n 's/^</MISSING/p; s/^>/EXTRA/p'
}
links_in() {  # links that lead into the folder, among the entries of our scratch and of its ensemble-* folders
  local l
  while IFS= read -r l; do
    [ -n "$l" ] || continue
    case "$(readlink -m -- "$l")" in "$PW"|"$PW"/*) echo "$l" ;; esac
  done <<< "$(find "$SCR" "$SCR"/ensemble-* -ignore_readdir_race -maxdepth 1 -type l -print || echo "$PW/unreadable")"
}
borrowers() { # checkouts that take git objects from the folder; at the places where our launch scripts make checkouts
  local a t
  for a in "$SCR"/*/.git "$SCR"/ensemble-*/deploy/.git "$SCR"/ensemble-*/deploy/*/.git; do
    [ -s "$a/objects/info/alternates" ] || continue
    t=$(dd if="$a/objects/info/alternates" iflag=noatime status=none) || return 1
    case "$t" in *"${PW##*/}"*) echo "$a" ;; esac
  done
}
lines() { awk 'NF' <<< "$1" | wc -l; }
names() { awk -v k="$1" 'NF && ++n <= 200 {print k "-PATH " $0}' <<< "$2"; }
facts() {     # all that the delete compares; rc 1 if one thing cannot be made out
  local k n l c x
  [ ! -L "$PW" ] && [ -d "$PW" ] || { echo "MISSING-OR-LINK $PW"; return 1; }
  echo "FOLDER $PW"
  for k in deploy debug logs job tables; do
    n=$(count "$PW/$k" -xdev) && l=$(locked "$PW/$k" -xdev) || { echo "KIND $k unreadable"; return 1; }
    echo "KIND $k $n LOCKED $l"
  done
  n=$(count "$PW" -xdev -maxdepth 1 \( ! -type d -o -path "$PW" \)) && l=$(locked "$PW" -xdev -maxdepth 0) || { echo "KIND top unreadable"; return 1; }
  echo "KIND top $n LOCKED $l"
  n=$(count "$PW" -xdev) && l=$(locked "$PW" -xdev) || { echo "KIND all unreadable"; return 1; }
  echo "KIND all $n LOCKED $l"
  x=$(outside) || { echo "OUTSIDE unreadable"; return 1; }
  echo "OUTSIDE $(lines "$x")"; names OUTSIDE "$x"
  [ ! -L "$W/.git" ] && [ -d "$W/.git" ] && [ ! -L "$P/.git" ] && [ -f "$P/.git" ] || { echo "NOT-THE-CLONE-AND-ITS-WORKTREE"; return 1; }
  for c in "$W" "$P"; do
    k=${c##*/}; k=${k%%-*}
    n=$(g "$c" rev-parse HEAD) || { echo "HEAD $k unreadable"; return 1; }; echo "HEAD $k $n"
    x=$(g "$c" status --porcelain --ignored --untracked-files=all) || { echo "DIRTY $k unreadable"; return 1; }; echo "DIRTY $k $(lines "$x")"
    x=$(others "$c") || { echo "OTHER $k unreadable"; return 1; }; echo "OTHER $k $(lines "$x")"; names "OTHER-$k" "$x"
    n=$(g "$c" rev-list --count --branches --reflog HEAD --not --remotes --tags) || { echo "UNPUSHED $k unreadable"; return 1; }; echo "UNPUSHED $k $n"
  done
  for x in "$W"/.git/worktrees/*; do n=$(cat -- "$x/gitdir") || { echo "WORKTREE unreadable"; return 1; }; echo "WORKTREE $n"; done
  x=$(links_in) || { echo "LINKS-IN unreadable"; return 1; }; echo "LINKS-IN $(lines "$x")"; names LINKS-IN "$x"
  x=$(borrowers) || { echo "BORROWERS unreadable"; return 1; }; echo "BORROWERS $(lines "$x")"; names BORROWERS "$x"
}
# <<< facts
MUST="KIND all [0-9]+ LOCKED 0
OUTSIDE 0
HEAD wrapper 87277f098637c26f3431ec92467e1909e93faef1
OTHER wrapper 0
UNPUSHED wrapper 0
HEAD producer 4231b14de5ea693e92cb31b1358a816b5c2f6625
OTHER producer 0
UNPUSHED producer 0
WORKTREE $P/[.]git
LINKS-IN 0
BORROWERS 0"
# the committed list's facts
FACTS='FOLDER /pscratch/sd/j/josephrb/ensemble-debug-arraysa-universes-20261211T022921Z
KIND deploy 79108 LOCKED 0
KIND debug 56 LOCKED 0
KIND logs 5 LOCKED 0
KIND job 2 LOCKED 0
KIND tables 2 LOCKED 0
KIND top 4 LOCKED 0
KIND all 79177 LOCKED 0
OUTSIDE 0
HEAD wrapper 87277f098637c26f3431ec92467e1909e93faef1
DIRTY wrapper 0
OTHER wrapper 0
UNPUSHED wrapper 0
HEAD producer 4231b14de5ea693e92cb31b1358a816b5c2f6625
DIRTY producer 0
OTHER producer 0
UNPUSHED producer 0
WORKTREE /pscratch/sd/j/josephrb/ensemble-debug-arraysa-universes-20261211T022921Z/deploy/producer-4231b14de5ea693e92cb31b1358a816b5c2f6625/.git
LINKS-IN 0
BORROWERS 0'
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
keep_guard "$PW"
[ "$FACTS" != PENDING ] || stop "the list's facts are not pinned yet (FACTS is PENDING)"
have=$(facts) || stop "the folder cannot be checked: $(tail -n 1 <<< "$have")"
while IFS= read -r m; do grep -qxE -- "$m" <<< "$have" || stop "not among the facts: $m"; done <<< "$MUST"
[ "$(grep -c '^WORKTREE ' <<< "$have")" = 1 ] || stop "another folder is a worktree of $W"
[ "$have" = "$FACTS" ] || stop "the facts differ from the list's: $(diff <(echo "$FACTS") <(echo "$have") | sed -n 2p)"
echo "PRECHECK OK $PW"
keep_guard "${PW:?}"
rm -rf --one-file-system -- "${PW:?}" || stop "rm $PW failed"
[ ! -e "$PW" ] && [ ! -L "$PW" ] || stop "$PW still exists"
echo "REMOVED $PW"
echo "end=$(date -u +%FT%TZ) rc=0"
