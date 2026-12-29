#!/bin/bash
# Deletes ONE folder at NERSC, sent on stdin as `bash -s delete`: the first try of packing version 2's weights (job 64039976, 28 December 2026). The braces make bash
# read the whole script first. NOT the finished packing, unbinned-weights-20261228, which has nearly the same name: that one must be there, complete, or nothing goes.
# Before the first removal, one failure means STOP and nothing removed:
#   the folder holds exactly the files of LIST, each with its size, in three subfolders, and nothing else; all are ours, none has a second name (hard link), none was
#   changed after the fetch that made the list; no link in our scratch, nor in its ensemble-*, wpack-* and wcheck-* folders, leads into it (their own entries, not deeper).
# Then each file of LIST is removed by its name, and the empty folders with rmdir, which can't remove a file. Nothing is removed recursively.
{
D=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261227
NEW=/global/cfs/cdirs/m3246/josephrb/unbinned-weights-20261228
NEW_SUMS=6177ef1cad8a834f4bf86bb5fd971b7a246f60993f6316679e07ba22dd4de546
NEW_ALL="122 204144908789"
SCR=/pscratch/sd/j/josephrb
MADE=2026-12-28T05:31:12Z                                      # the fetch that made LIST
export LC_ALL=C
gone=0
stop() { echo "STOP $* (removed: $gone files)"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
[ "$#" -eq 1 ] && [ "$1" = delete ] || stop "usage: delete"
# size and path of every file, from the first packing's fetch (receipts/fetch-20261228T053109Z of weights-pack-20261227; s.out 77bc09bf...)
LIST='
1692 edges.npz
807698630 events.h5
57198 factor-parts/central.h5.npz
2833962 factor-parts/flux-1.h5.npz
2834182 factor-parts/flux-2.h5.npz
1424242 factor-parts/interaction-detector-2.h5.npz
1237372 factor-parts/own-tables.h5.npz
227706 factor-parts/starting-shapes.h5.npz
2824911 factor-parts/statistics-01.h5.npz
2824972 factor-parts/statistics-02.h5.npz
2825174 factor-parts/statistics-03.h5.npz
2825653 factor-parts/statistics-04.h5.npz
2825779 factor-parts/statistics-05.h5.npz
2824735 factor-parts/statistics-06.h5.npz
2825137 factor-parts/statistics-07.h5.npz
2824532 factor-parts/statistics-08.h5.npz
2825122 factor-parts/statistics-09.h5.npz
2825430 factor-parts/statistics-10.h5.npz
2824362 factor-parts/statistics-11.h5.npz
2824205 factor-parts/statistics-12.h5.npz
2824299 factor-parts/statistics-13.h5.npz
2824995 factor-parts/statistics-14.h5.npz
2825552 factor-parts/statistics-15.h5.npz
2825451 factor-parts/statistics-16.h5.npz
2826199 factor-parts/statistics-17.h5.npz
2825165 factor-parts/statistics-18.h5.npz
2824912 factor-parts/statistics-19.h5.npz
2824390 factor-parts/statistics-20.h5.npz
2825179 factor-parts/statistics-21.h5.npz
2825623 factor-parts/statistics-22.h5.npz
2825093 factor-parts/statistics-23.h5.npz
2825455 factor-parts/statistics-24.h5.npz
2824516 factor-parts/statistics-25.h5.npz
2825597 factor-parts/statistics-26.h5.npz
2825512 factor-parts/statistics-27.h5.npz
2824460 factor-parts/statistics-28.h5.npz
2825430 factor-parts/statistics-29.h5.npz
2825163 factor-parts/statistics-30.h5.npz
2825267 factor-parts/statistics-31.h5.npz
2824580 factor-parts/statistics-32.h5.npz
2825011 factor-parts/statistics-33.h5.npz
2825320 factor-parts/statistics-34.h5.npz
2824826 factor-parts/statistics-35.h5.npz
2823914 factor-parts/statistics-36.h5.npz
2825771 factor-parts/statistics-37.h5.npz
2824801 factor-parts/statistics-38.h5.npz
2824995 factor-parts/statistics-39.h5.npz
2825888 factor-parts/statistics-40.h5.npz
240 minos-0.npy
240 minos-1.npy
67170592 rows/b5_PA_v2.table.npz.20fcc100b2f6.npy
40892672 rows/b5_PB_v2.table.npz.bc4e5fd5bc21.npy
23322328 rows/b5_PC_v2.table.npz.bb0d78b51582.npy
131385336 rows/lat_BeamAngleX_0_v2.table.npz.8745ddcf45b2.npy
131385336 rows/lat_BeamAngleX_1_v2.table.npz.a2813ca9a9e2.npy
131385336 rows/lat_BeamAngleY_0_v2.table.npz.ee857f8b8234.npy
131385336 rows/lat_BeamAngleY_1_v2.table.npz.8bdf1afc3410.npy
131385336 rows/lat_MuonResolution_0_v2.table.npz.2b24c2a8bf7c.npy
131385336 rows/lat_MuonResolution_1_v2.table.npz.0cfd0358cbd1.npy
131385336 rows/lat_Muon_Energy_MINERvA_0_v2.table.npz.d2786645f027.npy
131385336 rows/lat_Muon_Energy_MINERvA_1_v2.table.npz.52ec62da50b4.npy
131385336 rows/lat_Muon_Energy_MINOS_0_v2.table.npz.4290ab2f889c.npy
131385336 rows/lat_Muon_Energy_MINOS_1_v2.table.npz.9f6ba010220f.npy
131385336 rows/mp1_em_m1_v2.table.npz.5215060d15dd.npy
131385336 rows/mp1_em_p1_v2.table.npz.eaca12bf4379.npy
131385336 rows/mp1_meson_m1_v2.table.npz.4434823fd3fc.npy
131385336 rows/mp1_meson_p1_v2.table.npz.6b71bea96b55.npy
131385336 rows/mp1_other_m1_v2.table.npz.d2e41d51ea14.npy
131385336 rows/mp1_other_p1_v2.table.npz.558eb84e241a.npy
131385336 rows/mp1_proton_m1_v2.table.npz.aba7db59ea27.npy
131385336 rows/mp1_proton_p1_v2.table.npz.0a96ac08489e.npy
101544006 weights/central.h5
5074595378 weights/flux-1.h5
5072352491 weights/flux-2.h5
3664993193 weights/interaction-detector-1.h5.part
2541325713 weights/interaction-detector-2.h5
2144943167 weights/own-tables.h5
408342927 weights/starting-shapes.h5
4504924482 weights/statistics-01.h5
4504833566 weights/statistics-02.h5
4504959288 weights/statistics-03.h5
4504718239 weights/statistics-04.h5
4504682453 weights/statistics-05.h5
4505028087 weights/statistics-06.h5
4504807425 weights/statistics-07.h5
4504974045 weights/statistics-08.h5
4504925555 weights/statistics-09.h5
4504632065 weights/statistics-10.h5
4504892375 weights/statistics-11.h5
4504798380 weights/statistics-12.h5
4504838817 weights/statistics-13.h5
4504922198 weights/statistics-14.h5
4504930984 weights/statistics-15.h5
4504943566 weights/statistics-16.h5
4504828176 weights/statistics-17.h5
4504830770 weights/statistics-18.h5
4505007303 weights/statistics-19.h5
4504879246 weights/statistics-20.h5
4504656237 weights/statistics-21.h5
4504774287 weights/statistics-22.h5
4504909674 weights/statistics-23.h5
4504826678 weights/statistics-24.h5
4504858581 weights/statistics-25.h5
4504754878 weights/statistics-26.h5
4504946999 weights/statistics-27.h5
4504818569 weights/statistics-28.h5
4504792151 weights/statistics-29.h5
4504924363 weights/statistics-30.h5
4504803542 weights/statistics-31.h5
4504881196 weights/statistics-32.h5
4504785302 weights/statistics-33.h5
4504808250 weights/statistics-34.h5
4504858899 weights/statistics-35.h5
4504833390 weights/statistics-36.h5
4504864088 weights/statistics-37.h5
4504929443 weights/statistics-38.h5
4504849449 weights/statistics-39.h5
4504798343 weights/statistics-40.h5
'
LIST=${LIST#$'\n'}; LIST=${LIST%$'\n'}
echo "host=$(hostname) start=$(date -u +%FT%TZ) folder=$D"
[ -d "$NEW" ] && [ ! -L "$NEW" ] || stop "the finished packing isn't at $NEW"
x=$(sha256sum < "$NEW/SHA256SUMS") && [ "${x%% *}" = "$NEW_SUMS" ] || stop "SHA256SUMS of the finished packing isn't at its sum"
x=$(find "$NEW" -type f -printf '%s\n' | awk '{n++; s += $1} END {printf "%d %.0f", n, s}') && [ "$x" = "$NEW_ALL" ] || stop "the finished packing has $x files and bytes, not $NEW_ALL"
[ -d "$D" ] && [ ! -L "$D" ] || stop "no folder $D, or it is a link"
r=$(realpath -e -- "$D") && n=$(realpath -e -- "$NEW") || stop "a path can't be resolved"
[ ! "$D" -ef "$NEW" ] && [[ $n/ != "$r"/* ]] && [[ $r/ != "$n"/* ]] || stop "the two folders are the same, or one lies in the other"
have=$(set -o pipefail; find "$D" -xdev -type f -printf '%s %P\n' | sort -k2) || stop "can't list the files"
[ "$have" = "$LIST" ] || stop "the files aren't the list's: $(diff <(echo "$LIST") <(echo "$have") | sed -n 2p)"
x=$(set -o pipefail; find "$D" -xdev ! -type f -printf '%y %P\n' | sort | tr '\n' ,) && [ "$x" = "d ,d factor-parts,d rows,d weights," ] || stop "not only the three folders: $x"
x=$(find "$D" -xdev \( ! -user "$(id -u)" -o -type f -links +1 -o -type f -newermt "$MADE" -o -type d ! -perm -u=rwx \) -print) && [ -z "$x" ] || stop "not ours, with a second name, or changed since the list: $(head -n 1 <<< "$x")"
links=$(set -o pipefail; find "$SCR" "$SCR"/ensemble-* "$SCR"/wpack-* "$SCR"/wcheck-* -ignore_readdir_race -maxdepth 1 -type l -print | sort -u) || stop "can't look for links in $SCR"
while read -r l; do
  [ -n "$l" ] || continue
  t=$(readlink -m -- "$l") || stop "can't read the link $l"
  case "$t" in "$D"|"$D"/*|"$r"|"$r"/*) stop "a link leads into the folder: $l" ;; esac
done <<< "$links"
echo "PRECHECK OK $D"
while read -r _ n; do
  [ -n "$n" ] && rm -f -- "${D:?}/${n:?}" < /dev/null && [ ! -e "$D/$n" ] || stop "can't remove $n"
  gone=$(( gone + 1 ))
done <<< "$LIST"
rmdir -- "${D:?}/factor-parts" "${D:?}/rows" "${D:?}/weights" "${D:?}" || stop "a folder isn't empty"
[ ! -e "$D" ] && [ ! -L "$D" ] || stop "$D is still there"
[ -f "$NEW/SHA256SUMS" ] || stop "the finished packing is damaged"
echo "REMOVED $D ($gone files)"
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
}
