#!/bin/bash
# Copies the results of small139 and purity139 home, read-only: sent on stdin by connect_results139.sh as
#   bash -s small139  <PW name> <sha256 of its products.sha256>                                        81 results
#   bash -s purity139 <PW name> <sha256 of its products.sha256> <sha256 of background_share.json, or none>   14 fits, and the share
# The job's own check wrote products.sha256, one row for each result that passed; the job's END fetch prints the two digests given here.
# The file names are fixed below. products.sha256 must have exactly those names, each once, so an incomplete job sends nothing.
# Every file must be a regular file, no link, at its digest, and all together at most 500 MB (500,000,000 bytes). Only if ALL pass does it
# write one tar to stdout: products.sha256 and the results. Otherwise stdout stays empty. The log goes to stderr and shows no content.
# It writes, submits, changes and deletes nothing on NERSC. Every read is O_NOATIME (dd, tar), so the access times stay as they were.
# Exit 0: the whole tar was written; 3: a file failed, or tar did; 2: usage.
set -o pipefail
P=/pscratch/sd/j/josephrb
say() { echo "$@" >&2; }
H='^[0-9a-f]{64}$'
case "${1:-}" in
  small139)  [ "$#" -eq 3 ] ;;
  purity139) [ "$#" -eq 4 ] && [[ $4 =~ $H || $4 = none ]] ;;
  *) false ;;
esac && [[ $2 =~ ^$1-[0-9]{8}T[0-9]{6}Z$ && $3 =~ $H ]] || { say "STOP usage"; exit 2; }
SET=$1; PW=$2; LISTSHA=$3; SHARE=${4:-none}
say "host=$(hostname) start=$(date -u +%FT%TZ) set=$SET PW=$PW"
names() {   # the results of a complete job, as its tasks-139.tsv names them
  if [ "$SET" = small139 ]; then
    printf 'out/num/data_b-_j%s.npz\n' {1..20}
    echo 'out/control/data_b-_j-.npz'
    printf 'out/closure/nominal/nominal_a0_s%s.npz\n' {816000..816039}
    printf 'out/closure/q3/q3_given_eavail_w_a0.3_s%s.npz\n' {817000..817019}
  else
    printf 'out/bkg/bkg_s%s.npz\n' {73001..73009}
    printf 'out/nobkg/nobkg_s%s.npz\n' {73001..73004}
    echo 'out/data/data.npz'
  fi
}
BAD=0; LIST=()
fail() { say "FETCH-ERROR $*"; BAD=1; }
plain() { [ -f "$P/$PW/$1" ] && [ ! -L "$P/$PW/$1" ] || { fail "$1: not a regular file"; return 1; }; }
check() {   # check <sha256> <path below the PW>
  local s
  s=$(dd if="$P/$PW/$2" iflag=noatime bs=4M status=none | sha256sum) || { fail "$2: cannot read"; return; }
  [ "${s%% *}" = "$1" ] || { fail "$2: sha256 ${s%% *}, not $1"; return; }
  say "OK $1 $2"; LIST+=("$PW/$2")
}
[ -d "$P/$PW" ] && [ ! -L "$P/$PW" ] || fail "$PW: not a folder"
declare -A WANT
[ "$BAD" -eq 0 ] && plain products.sha256 && check "$LISTSHA" products.sha256
if [ "$BAD" -eq 0 ]; then
  while IFS= read -r row; do
    [[ $row =~ ^([0-9a-f]{64})\ \ (out/[A-Za-z0-9._/-]+)$ ]] && [ -z "${WANT[${BASH_REMATCH[2]}]:-}" ] || { fail "a bad row in products.sha256, or a name twice"; break; }
    WANT[${BASH_REMATCH[2]}]=${BASH_REMATCH[1]}
  done < <(dd if="$P/$PW/products.sha256" iflag=noatime status=none)
  cmp -s <(names | LC_ALL=C sort) <(printf '%s\n' "${!WANT[@]}" | LC_ALL=C sort) || fail "products.sha256 has ${#WANT[@]} names, not exactly the $(names | wc -l) of a complete $SET"
fi
if [ "$BAD" -eq 0 ]; then
  ALL=$(names); [ "$SHARE" = none ] || { ALL+=$'\nout/background_share.json'; WANT[out/background_share.json]=$SHARE; }
  SUM=0
  while IFS= read -r f; do
    plain "$f" || continue
    n=$(stat -c %s -- "$P/$PW/$f") && say "SIZE $n $f" && SUM=$((SUM + n)) || fail "$f: cannot stat"
  done <<< "$ALL"
  say "SIZE-TOTAL $SUM"
  [ "$SUM" -le 500000000 ] || fail "the total is over 500000000 bytes"
fi
[ "$BAD" -ne 0 ] || while IFS= read -r f; do check "${WANT[$f]}" "$f"; done <<< "$ALL"
RC=3
if [ "$BAD" -eq 0 ]; then
  tar --create --file=- --format=ustar --atime-preserve=system --no-recursion -C "$P" --null --files-from=<(printf '%s\0' "${LIST[@]}") && RC=0 || say "FETCH-ERROR tar"
else say "STOP nothing sent"; fi
say "end=$(date -u +%FT%TZ) files=${#LIST[@]} rc=$RC"
exit "$RC"
