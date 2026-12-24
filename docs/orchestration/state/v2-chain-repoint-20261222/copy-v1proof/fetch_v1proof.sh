#!/bin/bash
# Sends eight input files of the version 1 proof home, read-only: sent on stdin by connect_v1proof.sh as `bash -s v1proof`.
# Four are read from the CFS archive s5p-archive-20261006, each checked here against its pinned size and sha256. The other four are inside one
# HPSS archive of GENCMP's run E, which is sent whole. stdout is that archive (137,320,448 bytes) and then a tar of the four CFS files.
# Nothing is sent unless all four CFS files pass and the archive is listed once at its recorded size. Nothing is written on scratch, CFS or HPSS.
# The CFS files are read with O_NOATIME (dd, tar), so their access times stay as they were. hsi is /usr/bin/hsi on the login nodes, and reads
# /dev/null so that it cannot take this script from stdin. The log goes to stderr.
# Exit 0: both parts were sent; 3: a check or a transfer failed (what came home is then not used); 2: usage.
set -o pipefail
C=/global/cfs/cdirs/m3246/josephrb/s5p-archive-20261006/gen5d_fluxfix
H=/home/j/josephrb/mnv-gencmp-e-20261101
T=gencmp-e-20261101.tar
TN=137320448
say() { echo "$@" >&2; }
stop() { say "STOP $*"; exit 3; }
[ "$#" -eq 1 ] && [ "$1" = v1proof ] || { say "STOP usage"; exit 2; }
say "host=$(hostname) start=$(date -u +%FT%TZ) set=$1"
command -v hsi >&2 || stop "no hsi"
LIST=()
while read -r s n f; do
  p=$C/$f
  [ -f "$p" ] && [ ! -L "$p" ] || stop "$f is not a regular file; nothing sent"
  m=$(stat -c %s -- "$p") && h=$(dd if="$p" iflag=noatime bs=4M status=none | sha256sum) || stop "$f cannot be read; nothing sent"
  [ "$m" = "$n" ] && [ "${h%% *}" = "$s" ] || stop "$f is $m bytes, sha256 ${h%% *}, not its pin; nothing sent"
  say "OK $s $n $f"; LIST+=("$f")
done <<'@@END'
cfa42210dfe9cadc8e9460333316a639bd719c9ae52ab1144be900372a9adcc2 1627680 genie_cv_xsec5d_full.npz
c179855df6e42a5b8bab1f839aae675c53a5150f132649c855356ad75f26790f 1632624 genie_mec_xsec5d_full.npz
48917692ee1295902db3bec34d6c80e368f020ae7924dabbda7e996c461cca18 1720180 gibuu_cv_xsec5d_fluxfix.npz
475a2871304db23efedbd5ab42a32d91c7f1d295b6dd0c907c46aa6d81c48070 1637412 nuwro_cv_xsec5d_full.npz
@@END
[ "${#LIST[@]}" -eq 4 ] || stop "${#LIST[@]} files, not 4; nothing sent"
L=$(timeout 300 hsi -q "ls -l $H" 2>&1 < /dev/null) || { say "$L"; stop "hsi cannot list $H; nothing sent"; }
say "$L"
n=$(awk -v f="$T" -v s="$TN" '{ g = $NF; sub(/.*\//, "", g) } g == f { k++; for (i = 1; i < NF; i++) if ($i == s) m++ } END { print k + 0, m + 0 }' <<< "$L")
[ "$n" = "1 1" ] || stop "$T is not listed once at $TN bytes; nothing sent"
hsi -q "get - : $H/$T" < /dev/null; r=$?
say "get $T rc=$r $(date -u +%FT%TZ)"
[ "$r" -eq 0 ] || stop "the archive's transfer failed"
TAR_OPTIONS='' tar --create --file=- --format=ustar --blocking-factor=20 --atime-preserve=system --no-recursion -C "$C" -- "${LIST[@]}" || stop "tar failed"
say "end=$(date -u +%FT%TZ) rc=0"
exit 0
