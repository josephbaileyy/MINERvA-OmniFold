#!/bin/bash
# The director, 2026-12-26: the READ-ONLY list of ONE finished test folder, the small test of 11 December before the 175 variations
# at 135 MeV. NOT the production folder ensemble-arraysa-universes-20261211T033148Z, which has nearly the same name.
# Sent by connect_cleanup.sh as `bash --noprofile --norc -s list` under `env -i`. It writes nothing (GIT_OPTIONAL_LOCKS=0 keeps git
# status from writing the index) and prints no file's contents. Outside the folder it reads only names of links and, without
# moving their access times, the lists from which a checkout borrows git objects.
#   KIND <part> <entries> LOCKED <n>   entries of that part, itself too; of these, not ours, or directories not open to us (u=rwx)
#   OUTSIDE <n>                        differences to the known list of everything outside the two checkouts, by name and size
#   HEAD, DIRTY, OTHER, UNPUSHED       of the clone (wrapper) and its worktree (producer): commit; lines of git status with ignored files;
#                                      of these, all but Python cache files, plus empty folders and pipes; commits that the remote lacks
#   WORKTREE <path>                    once per worktree that the clone knows
#   LINKS-IN <n>, BORROWERS <n>        links into the folder; checkouts that borrow its git objects
#   *-PATH <name>                      the first 200 of each
#   end=<UTC> rc=<0|1>                 rc 1: the folder is missing or a link, or something cannot be made out
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = list ] || { echo "STOP usage: list"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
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
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
facts; rc=$?
echo "end=$(date -u +%FT%TZ) rc=$rc"
exit "$rc"
