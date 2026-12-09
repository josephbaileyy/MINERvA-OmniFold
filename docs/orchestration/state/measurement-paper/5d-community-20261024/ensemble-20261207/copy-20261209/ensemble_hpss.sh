#!/bin/bash
# ENSEMBLE §7 item 3, step 2: the HPSS archive of one class's CFS copy, run INSIDE an xfer-QOS job, on an xfer node
# (login06 class: RECEIPT-20260820-oi50-hashverify.md). It reads only the CFS copy this package wrote; no protected path
# is read (cov2d's 2026-12-09 fence review: xfer x CFS allowed for that copy). The model is cov2d's b2 stream
# (cov2d_protected_stream_hpss_b2.sh): htar is user-blocked on login nodes (0b88b68c), so the archive is a GNU tar
# STREAM into `hsi put -`.
#
# The launcher fills the block below (every value pinned; the two Python files are deployed beside this script and
# sha-checked here). Then:
#   - tools present; the code at its pins; LANE (the receipts dir on pscratch) new;
#   - `ensemble_hpss.py check`: the fence and pass 1 (lstat only), against the pinned list and COPY.SHA256SUMS;
#   - hpssquota fresh (used + the tar estimate must fit); H holds none of the names;
#   - a put/get pilot round trip on a tiny object, removed after;
#   - `ensemble_hpss.py stream | hsi put - : PART`: one open per member, each member's sha256 equal to COPY.SHA256SUMS;
#   - hashcreate + hashverify;
#   - the READ-BACK: one `hsi get - : PART`, teed through a FIFO into GNU `tar -tvf -` while `ensemble_hpss.py verify`
#     re-hashes every member and the whole stream; `ensemble_hpss.py tvf` compares tar's listing; `after` re-lstats;
#   - only then `hsi mv PART FINAL`, which must then list.
# Nothing is written on CFS. Exit 0 = archived and verified; 9 = stopped before writing to HPSS; 1 = stopped after.
# ---- filled by the launcher
DEST=__DEST__
LIST=__LIST__
LIST_SHA=__LIST_SHA__
SUMS_SHA=__SUMS_SHA__
H=__HPSS_DIR__
R=__ARCHIVE_NAME__
LANE=__LANE__
PY=__PY__
CODE=__CODE_DIR__
HPSS_PY_SHA=__HPSS_PY_SHA__
COPY_PY_SHA=__COPY_PY_SHA__
# ---- end of the block
O=$LANE/hpss
TAR=$H/$R.tar
TARP=$H/$R.tar.part
set -o noclobber
export LC_ALL=C
bail() { echo "STOP (nothing archived): $*"; exit 9; }
for v in "$DEST" "$LIST" "$LIST_SHA" "$SUMS_SHA" "$H" "$R" "$LANE" "$PY" "$CODE" "$HPSS_PY_SHA" "$COPY_PY_SHA"; do
  case "$v" in ""|__*__) bail "an unfilled launcher value";; esac   # each value alone: a path may hold "__"
done
for t in hsi hpssquota sha256sum awk cmp tar tee mkfifo grep; do command -v "$t" > /dev/null || bail "no $t on $(hostname)"; done
[ -x "$PY" ] || bail "no $PY"
[[ $R =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$ ]] || bail "the archive name $R is not [A-Za-z0-9._-]"
[[ $H =~ ^(/[A-Za-z0-9._-]+)+$ ]] || bail "the HPSS directory $H is not a plain absolute path"
case "/$H/" in */./*|*/../*|*/.tape/*) bail "the HPSS directory $H has a '.', '..' or .tape component";; esac
[ -n "$SLURM_JOB_ID" ] || bail "not inside a Slurm job (the CFS copy is read from a job, never a login node)"
for f in "ensemble_hpss.py:$HPSS_PY_SHA" "ensemble_copy.py:$COPY_PY_SHA"; do
  s=$(sha256sum < "$CODE/${f%%:*}" | cut -d' ' -f1)
  [ "$s" = "${f#*:}" ] || bail "$CODE/${f%%:*} is $s, not its pin ${f#*:}"
done
for x in "$LANE" "$LANE.partial"; do [ ! -e "$x" ] && [ ! -L "$x" ] || bail "$x exists"; done
mkdir "$LANE" || bail "mkdir $LANE"
mkdir "$O" || bail "mkdir $O"
umask 077
exec >| >(tee -a "$O/hpss.log") 2>&1
echo "node $(hostname) job $SLURM_JOB_ID $(date -u +%FT%TZ) dest $DEST target $TAR"
step() { "$PY" -I -B -S "$CODE/ensemble_hpss.py" "$1" --dest "$DEST" --list "$LIST" --expect-list-sha256 "$LIST_SHA" \
  --expect-sums-sha256 "$SUMS_SHA" --out "$O"; }
step check || bail "pass 1 refused (see hpss.log)"
need=$(cat "$O/need.txt")
hpssquota > "$O/quota-before.txt" 2>&1 || bail "hpssquota failed"
tob() { awk -v v="$1" 'BEGIN { n = v + 0; u = v; sub(/^[0-9.]+/, "", u)
  m = (u == "B") ? 1 : (u == "KiB") ? 1024 : (u == "MiB") ? 1048576 : (u == "GiB") ? 1073741824 : (u == "TiB") ? 1099511627776 : (u == "PiB") ? 1125899906842624 : -1
  if (m < 0 || v !~ /^[0-9.]+[KMGTP]?i?B$/) { print "BAD"; exit } printf "%.0f\n", n * m }'; }
qline=$(grep 'usage on HPSS' "$O/quota-before.txt" | head -1)
used=$(printf '%s\n' "$qline" | awk -F'|' '{ gsub(/ /, "", $3); print $3 }'); used=$(tob "$used")
quota=$(printf '%s\n' "$qline" | awk -F'|' '{ gsub(/ /, "", $4); print $4 }'); quota=$(tob "$quota")
case "$used$quota" in *BAD*|"") bail "cannot read the HPSS line of hpssquota: '$qline'";; esac
echo "HPSS used $used of $quota bytes; the archive needs about $need"
[ $(( used + need )) -le "$quota" ] || bail "the archive does not fit the HPSS quota"
hsi -q "mkdir -p $H" 2>&1 || bail "hsi mkdir $H"
hsi -q "ls -l $H" > "$O/hsi-ls-before.txt" 2>&1 || bail "hsi could not list $H"
Re=$(printf '%s' "$R" | sed 's/[.]/[.]/g')     # R is [A-Za-z0-9._-] (checked above): only "." is special to grep -E
grep -Eq "(^|[[:space:]/])\.?$Re\.(tar|tar\.part|put-pilot)\$" "$O/hsi-ls-before.txt"; g=$?
case "$g" in 0) bail "$H already holds an archive or pilot name";; 1) echo "no archive name in $H";; *) bail "grep rc $g";; esac
PILOT="$H/.$R.put-pilot"
printf 'ensemble copy hsi pilot %s\n' "$(date -u +%FT%TZ)" > "$O/pilot.txt"
{ hsi -q "put - : $PILOT" < "$O/pilot.txt"; echo "pilot put rc=$?"
  hsi -q "get - : $PILOT" > "$O/pilot-back.txt"; echo "pilot get rc=$?"; } > "$O/pilot.log" 2>&1
grep -q '^pilot put rc=0$' "$O/pilot.log" && grep -q '^pilot get rc=0$' "$O/pilot.log" && cmp -s "$O/pilot.txt" "$O/pilot-back.txt"; pr=$?
hsi -q "rm $PILOT" >> "$O/pilot.log" 2>&1; echo "pilot rm rc=$?" >> "$O/pilot.log"
[ "$pr" -eq 0 ] || bail "the hsi put/get pilot failed (pilot.log)"
echo "pilot: hsi put - / get - round trip OK"
fin() { echo "hpss rc=$1 $(date -u +%FT%TZ)"
  for k in quota-before.txt hsi-ls-before.txt pilot.log stream.sha256 hashverify.log readback.txt tvf-check.txt after.txt hsi-ls-after.txt; do
    [ -f "$O/$k" ] && { echo "===== $k"; cat "$O/$k"; }; done
  echo "ENS-HPSS $([ "$1" -eq 0 ] && echo DONE || echo FAIL) archive=$([ "$1" -eq 0 ] && echo "$TAR" || echo "$TARP") stream_sha256=$(cat "$O/stream.sha256" 2> /dev/null)"
  exit "$1"; }
step stream 2> "$O/stream.err" | hsi -q "put - : $TARP" > "$O/put.log" 2>&1
ps=("${PIPESTATUS[@]}"); echo "stream rc=${ps[0]} hsi put rc=${ps[1]}"; tail -2 "$O/stream.err"
[ "${ps[0]}" -eq 0 ] && [ "${ps[1]}" -eq 0 ] && [ -s "$O/stream.sha256" ] || { echo "STOP: the stream or the put failed; the part name $TARP is left"; fin 1; }
bad=0
hsi -q "hashcreate $TARP" > "$O/hashcreate.log" 2>&1; hc=$?; echo "hashcreate rc=$hc"
hsi -q "hashverify $TARP" > "$O/hashverify.log" 2>&1; hv=$?; echo "hashverify rc=$hv"
[ "$hc" -eq 0 ] && [ "$hv" -eq 0 ] || bad=1
mkfifo "$O/tvf.fifo" || { echo "STOP: mkfifo"; fin 1; }
tar -tvf - < "$O/tvf.fifo" > "$O/tvf.txt" 2> "$O/tvf.err" & tpid=$!
hsi -q "get - : $TARP" 2> "$O/get.log" | tee "$O/tvf.fifo" | step verify > "$O/readback.txt" 2>&1
ps=("${PIPESTATUS[@]}"); wait "$tpid"; trc=$?; rm -f -- "$O/tvf.fifo"
echo "read-back: hsi get rc=${ps[0]} tee rc=${ps[1]} verify rc=${ps[2]} tar -tvf rc=$trc"; cat "$O/readback.txt"
[ "${ps[0]}" -eq 0 ] && [ "${ps[1]}" -eq 0 ] && [ "${ps[2]}" -eq 0 ] && [ "$trc" -eq 0 ] || bad=1
step tvf > "$O/tvf-check.txt" 2>&1 || bad=1
cat "$O/tvf-check.txt"
step after > "$O/after.txt" 2>&1 || bad=1
cat "$O/after.txt"
if [ "$bad" -eq 0 ]; then
  if hsi -q "mv $TARP $TAR" > "$O/hsi-mv.log" 2>&1 && hsi -q "ls -l $TAR" > "$O/hsi-ls-after.txt" 2>&1; then
    echo "renamed to $TAR and listed"
  else
    echo "FAILED: the rename or its listing; see hsi-mv.log"; bad=1
  fi
else
  echo "a check failed: the archive stays at the part name $TARP"
fi
hpssquota > "$O/quota-after.txt" 2>&1
fin "$bad"
