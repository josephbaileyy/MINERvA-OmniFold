#!/bin/bash
# EAVAIL139 order 3: the HPSS copy of the A9 raw inputs (the director, 2026-12-06), before the pscratch purge reaches
# them. The atime listing (receipts/atime-20261206, a066b08f) put every A9 raw at 42.6-45.0 days by atime, 11-13 days
# from 56. The NuWro sidecars (.par, params, random_seed, the flat logs) are already past 56. No committed HPSS record
# holds any raw input (ORDER3-SCOPING.md, the Search line).
#
# Run on dtn01 by `ssh … dtn01.nersc.gov 'bash -s' < this`. One connect. EVW2D's bound evw2d_hpss.sh, adapted.
# Before it writes anything:
#   - hsi, hpssquota, GNU tar, tee, mkfifo, sha256sum, readlink and find are present;
#   - every root (ROOTS below, relative to P) relates to no cov2d protected path (EQUAL, UNDER or ABOVE; the 36
#     embedded, binding3/protected-list.txt, sha-checked), both as written and as its realpath, and every root's
#     realpath is the root itself (no symlinked component);
#   - the roots hold no special file (FIFO, socket, device); symlinks inside them are recorded in links.txt by readlink
#     (unresolved) and lstat only, never opened, hashed, stat'ed through or archived, and one whose lexically normalized
#     target relates to a protected path refuses; the file list is find -type f, each entry checked regular by lstat,
#     and every later step (manifest, sizes, re-hash, tar --files-from, sample) uses only that list;
#   - a sha256 manifest of every file is made (pinned.sha256), and its file list (htar_files.txt);
#   - hpssquota is read fresh, and the run refuses unless used + the archive's bytes <= the quota;
#   - the HPSS directory lists and holds none of the archive's names.
# Then (rev 3: htar is user-blocked on login, probe 0b88b68c; hsi works): a tiny `hsi put -` / `get -` pilot,
# removed after; the GNU tar stream (--format=gnu --no-recursion --numeric-owner --files-from=<the one list>) is
# piped through tee (its sha256 taken in flight) to `hsi put -` at the PART name; read-back 1 (one hsi get) gives the
# stream's sha256, which must equal the put's, and its member names, which must equal the list exactly; read-back 2
# extracts the sample (every .par, params.txt and flat_p*.log, xsec_graphs.root, one GiBUU FinalEvents.dat,
# nuwro_flat5d_p1.root) into a mktemp directory, compares each with its manifest line and removes it by name. Only
# when every check holds is the part renamed to the final name (hsi mv), which must then list, or it is renamed back.
# ATIME: tar's and sha256sum's reads move these unprotected files' atimes as a side effect, never as the purpose.
# Nothing is touched or refreshed to evade the purge (NERSC policy). Listing a directory moves only that directory's
# own atime. Nothing on scratch is removed except the retrieved sample; nothing is written on CFS.
# Receipts in $O (a NEW directory); their key files are also printed to stdout at the end.
# Exit 0 = the final archive is in place and verified; 9 = stopped before writing to HPSS; 1 = stopped or failed after.
P=/pscratch/sd/j/josephrb
LANE=$P/eav139-a9-hpss-20261206d
H=/home/j/josephrb/mnv-eav139-a9-hpss-20261206
R=eav139-a9-raw-20261206d
G=MINERvA-OmniFold/3d-unfolding/genie
ROOTS="$G/genie_mefhc_cv_ALL.gst.root $G/genie_mefhc_mec_ALL.gst.root $G/xsec_graphs.root $G/flux_mefhc_numu.root
$G/flux_mefhc_numu_nuwro.root $G/work_nuwro_p1 $G/work_nuwro_p2 $G/work_nuwro_p3 $G/work_nuwro_p4 $G/work_nuwro_p5
$G/work_nuwro_p6 $G/work_nuwro_p7 $G/work_nuwro_p8 $G/work_gibuu_arr s5p-20260926/gen5d s5p-20260926/gen5d_fluxfix"
SAMPLE_RE='(\.par|/params\.txt|/flat_p[1-8]\.log|/xsec_graphs\.root|/work_gibuu_arr/task1/FinalEvents\.dat|/nuwro_flat5d_p1\.root)$'
PROTECTED_SHA256=8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79
PROTECTED='# cov2d_protected_paths from docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/d2s0e1-20261127/production-config.ready.json
/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt
/pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out/ER/xsec.root
/pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root
/pscratch/sd/j/josephrb/cov2d-run-20261104
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux
/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root
/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root
/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz
/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz
/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware
/pscratch/sd/j/josephrb/s5p-20260926/bank_detector
/pscratch/sd/j/josephrb/fd-1b-20261030/pins.json
/pscratch/sd/j/josephrb/fd-1b-staged-20261102/stage1/in/flux_universes.npz
/pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/prep
/pscratch/sd/j/josephrb/fd-1b-inv-20261101/i0/in
/pscratch/sd/j/josephrb/ll5d-calib-20261108
/pscratch/sd/j/josephrb/ll5d-calib-2-20261109
/pscratch/sd/j/josephrb/ll5d-calib-3-20261110
/pscratch/sd/j/josephrb/ll5d-gate-g18-20261108
/pscratch/sd/j/josephrb/ll5d-gate-ar23-20261108
/pscratch/sd/j/josephrb/ll5d-gate-2-g18-20261110
/pscratch/sd/j/josephrb/ll5d-gate-2-ar23-20261110
/pscratch/sd/j/josephrb/ll5d-vicheck-20261110
/pscratch/sd/j/josephrb/ll5d-pilot-r1
/pscratch/sd/j/josephrb/ll5d-unfolds-r1
/pscratch/sd/j/josephrb/ll5d-bulk-r1
/pscratch/sd/j/josephrb/ll5d-null-r1
/pscratch/sd/j/josephrb/ll5d-readout-r1
/pscratch/sd/j/josephrb/cov2d-inputs-20261104
/pscratch/sd/j/josephrb/cov2d-g2r-20261112
/pscratch/sd/j/josephrb/cov2d-g2r-deploy-j1
/pscratch/sd/j/josephrb/cov2d-re2shapes-20261114
/pscratch/sd/j/josephrb/cov2d-re2shapes-20261115
/pscratch/sd/j/josephrb/cov2d-cr-g2r-20261116
/pscratch/sd/j/josephrb/cov2d-xk-g2r-20261116'
O=$LANE/hpss
TAR=$H/$R.tar
TARP=$H/$R.tar.part
set -o noclobber
export LC_ALL=C
bail() { echo "STOP (nothing archived): $*"; exit 9; }
for t in hsi hpssquota tar tee mkfifo sha256sum readlink find awk sort comm cmp; do command -v "$t" > /dev/null || bail "no $t on $(hostname)"; done
s=$(printf '%s\n' "$PROTECTED" | sha256sum | cut -d' ' -f1)
[ "$s" = "$PROTECTED_SHA256" ] || bail "the embedded protected list differs from its pinned sha256 ($s)"
PROT=$(printf '%s\n' "$PROTECTED" | grep -v '^#' | grep .)
[ "$(printf '%s\n' "$PROT" | wc -l)" -eq 36 ] || bail "the protected list does not hold 36 paths"
rel() {   # rel <a> <b>: EQUAL, UNDER or ABOVE (a against b), or nothing
  local a=${1%/} b=${2%/}
  if [ "$a" = "$b" ]; then echo EQUAL; elif [ "${a#"$b"/}" != "$a" ]; then echo UNDER
  elif [ "${b#"$a"/}" != "$b" ]; then echo ABOVE; fi; }
for r in $ROOTS; do   # every lexical relation first, before any filesystem access
  a=$P/$r
  while IFS= read -r q; do x=$(rel "$a" "$q"); [ -z "$x" ] || bail "root $a is $x protected $q"; done <<< "$PROT"
done
for r in $ROOTS; do
  a=$P/$r
  [ -e "$a" ] || bail "root $a does not exist"
  rp=$(readlink -f -- "$a") || bail "readlink -f $a"
  [ "$rp" = "$a" ] || bail "root $a has a symlinked component (realpath $rp)"
  while IFS= read -r q; do x=$(rel "$rp" "$q"); [ -z "$x" ] || bail "realpath $rp is $x protected $q"; done <<< "$PROT"
done
for f in "$LANE" "$LANE.partial"; do [ ! -e "$f" ] && [ ! -L "$f" ] || bail "$f exists"; done
cd "$P" || bail "cd $P"
spec=$(find $ROOTS ! -type f ! -type d ! -type l | head -5)
[ -z "$spec" ] || bail "the roots hold a special file: $spec"
# Symlinks inside the roots (the director and cov2d, 2026-12-06, after hpss-20261206b): each is recorded by readlink
# (unresolved) and lstat ONLY, and never opened, hashed, stat'ed through or archived. Its target, made absolute against
# the link's directory and normalized LEXICALLY (no lookup), must relate to no protected path.
norm() { printf '%s\n' "$1" | awk -F/ '{ n = 0
  for (i = 1; i <= NF; i++) { if ($i == "" || $i == ".") continue; if ($i == "..") { if (n > 0) n--; continue }; s[++n] = $i }
  o = ""; for (i = 1; i <= n; i++) o = o "/" s[i]; print (o == "" ? "/" : o) }'; }
LINKS=$(find $ROOTS -type l | sort)
LREC=""
while IFS= read -r l; do
  [ -n "$l" ] || continue
  t=$(readlink -- "$l") || bail "readlink $l"
  ls_=$(stat -c %s -- "$l") || bail "lstat $l"
  case "$t" in /*) ta=$(norm "$t");; *) ta=$(norm "$P/$(dirname -- "$l")/$t");; esac
  while IFS= read -r q; do
    x=$(rel "$ta" "$q"); [ -z "$x" ] || bail "the link $l points at $ta, $x protected $q"
  done <<< "$PROT"
  LREC="$LREC$l -> $t (lexical: $ta; lstat size $ls_)"$'\n'
done <<< "$LINKS"
mkdir "$LANE" || bail "mkdir $LANE"
mkdir "$O" || bail "mkdir $O"
umask 077
exec > >(tee -a "$O/hpss.log") 2>&1
echo "node $(hostname) $(date -u +%FT%TZ) lane $LANE target $TAR"
printf '%s' "$LREC" > "$O/links.txt"
echo "links recorded (not followed, not archived): $(grep -c . "$O/links.txt")"
find $ROOTS -type f | sort > "$O/htar_files.txt" || bail "the file list"
while IFS= read -r f; do [ -f "$f" ] && [ ! -L "$f" ] || bail "$f is not a regular file by lstat"; done < "$O/htar_files.txt"
nf=$(( $(wc -l < "$O/htar_files.txt") ))
! grep -q '[[:space:]]' "$O/htar_files.txt" || bail "a file name holds whitespace (the listing compare needs one field per name)"
[ "$nf" -gt 0 ] || bail "the file list is empty"
( while IFS= read -r f; do sha256sum -- "$f"; done < "$O/htar_files.txt" ) > "$O/pinned.sha256" || bail "the manifest"
[ "$(wc -l < "$O/pinned.sha256")" -eq "$nf" ] || bail "the manifest does not cover the list"
cmp -s <(cut -c67- "$O/pinned.sha256") "$O/htar_files.txt" || bail "the manifest's names differ from the list"
need=0
while IFS= read -r f; do sz=$(stat -c %s -- "$f") || bail "cannot size $f"; need=$(( need + sz )); done < "$O/htar_files.txt"
echo "files: $nf; bytes: $need"
hpssquota > "$O/quota-before.txt" 2>&1 || bail "hpssquota failed"
tob() { awk -v v="$1" 'BEGIN { n = v + 0; u = v; sub(/^[0-9.]+/, "", u)
  m = (u == "B") ? 1 : (u == "KiB") ? 1024 : (u == "MiB") ? 1048576 : (u == "GiB") ? 1073741824 : (u == "TiB") ? 1099511627776 : (u == "PiB") ? 1125899906842624 : -1
  if (m < 0 || v !~ /^[0-9.]+[KMGTP]?i?B$/) { print "BAD"; exit } printf "%.0f\n", n * m }'; }
qline=$(grep 'usage on HPSS' "$O/quota-before.txt" | head -1)
used=$(printf '%s\n' "$qline" | awk -F'|' '{ gsub(/ /, "", $3); print $3 }'); used=$(tob "$used")
quota=$(printf '%s\n' "$qline" | awk -F'|' '{ gsub(/ /, "", $4); print $4 }'); quota=$(tob "$quota")
case "$used$quota" in *BAD*|"") bail "cannot read the HPSS line of hpssquota: '$qline'";; esac
echo "HPSS used $used of $quota bytes; the archive needs $need"
[ $(( used + need )) -le "$quota" ] || bail "the archive does not fit the HPSS quota"
hsi -q "mkdir -p $H" 2>&1 || bail "hsi mkdir $H"
hsi -q "ls -l $H" > "$O/hsi-ls-before.txt" 2>&1 || bail "hsi could not list $H"
grep -Eq "(^|[[:space:]/])$R\.tar(\.part)?(\.idx)?\$" "$O/hsi-ls-before.txt"; g=$?
case "$g" in 0) bail "$H already holds an archive name";; 1) echo "no archive name in $H";; *) bail "grep rc $g";; esac
sha256sum --strict -c "$O/pinned.sha256" > "$O/scratch-before.log" 2>&1 || bail "scratch differs from the manifest"
fin() { echo "hpss rc=$1 $(date -u +%FT%TZ)"
  for k in links.txt quota-before.txt quota-after.txt hsi-ls-before.txt pilot.log stream.sha256 back.sha256 tf-compare.txt retrieve.log hsi-ls-after.txt; do
    [ -f "$O/$k" ] && { echo "===== $k"; cat "$O/$k"; }; done
  echo "===== pinned.sha256"; cat "$O/pinned.sha256"
  exit "$1"; }
# rev 3 (the director, 2026-12-06): htar is user-blocked on login (probe 0b88b68c: /usr/bin/htar -rw-r-----); hsi works.
# The archive is a GNU tar stream of the one regular-file list piped to `hsi put -`, sha'd in flight through tee.
# A pilot first proves `hsi put -` / `hsi get -` on a tiny object, which is then removed (no committed record had them).
PILOT="$H/.$R.put-pilot"
printf 'eav139 a9 hsi put pilot %s\n' "$(date -u +%FT%TZ)" > "$O/pilot.txt"
{ hsi -q "put - : $PILOT" < "$O/pilot.txt"; echo "pilot put rc=$?"
  hsi -q "get - : $PILOT" > "$O/pilot-back.txt"; echo "pilot get rc=$?"; } > "$O/pilot.log" 2>&1
grep -q '^pilot put rc=0$' "$O/pilot.log" && grep -q '^pilot get rc=0$' "$O/pilot.log" && cmp -s "$O/pilot.txt" "$O/pilot-back.txt"; pr=$?
hsi -q "rm $PILOT" >> "$O/pilot.log" 2>&1; echo "pilot rm rc=$?" >> "$O/pilot.log"
[ "$pr" -eq 0 ] || bail "the hsi put/get pilot failed (pilot.log); the pilot object was removed"
echo "pilot: hsi put - / get - round trip OK"
TARFLAGS="--format=gnu --no-recursion --numeric-owner"
mkfifo "$O/put.fifo" || bail "mkfifo"
sha256sum < "$O/put.fifo" | cut -c1-64 > "$O/stream.sha256" & spid=$!
tar $TARFLAGS -cf - --files-from="$O/htar_files.txt" 2> "$O/tar-c.log" | tee "$O/put.fifo" | hsi -q "put - : $TARP" > "$O/put.log" 2>&1
ps1=("${PIPESTATUS[@]}"); wait "$spid"; sw=$?; rm -f -- "$O/put.fifo"
echo "tar rc=${ps1[0]} tee rc=${ps1[1]} hsi put rc=${ps1[2]} sha rc=$sw"
LS=$(cat "$O/stream.sha256")
case "$LS" in *[!0-9a-f]*|"") LS="";; esac
[ "${ps1[0]}" -eq 0 ] && [ "${ps1[1]}" -eq 0 ] && [ "${ps1[2]}" -eq 0 ] && [ "$sw" -eq 0 ] && [ ${#LS} -eq 64 ] \
  || { echo "STOP: the streamed put failed; the part name $TARP is left"; fin 1; }
bad=0
# read-back 1, (a) + (b) fused: the whole stream's sha256 and its member names, in one hsi get
mkfifo "$O/get.fifo" || { echo "STOP: mkfifo"; fin 1; }
sha256sum < "$O/get.fifo" | cut -c1-64 > "$O/back.sha256" & spid=$!
hsi -q "get - : $TARP" 2> "$O/get1.log" | tee "$O/get.fifo" | tar -tf - > "$O/tf-names-raw.txt" 2> "$O/tar-t.log"
ps2=("${PIPESTATUS[@]}"); wait "$spid"; sw=$?; rm -f -- "$O/get.fifo"
echo "read-back 1: hsi get rc=${ps2[0]} tee rc=${ps2[1]} tar -t rc=${ps2[2]} sha rc=$sw"
[ "${ps2[0]}" -eq 0 ] && [ "${ps2[1]}" -eq 0 ] && [ "${ps2[2]}" -eq 0 ] && [ "$sw" -eq 0 ] || bad=1
if [ "$(cat "$O/back.sha256")" = "$LS" ]; then echo "(a) the read-back stream equals the put stream: $LS"
else echo "STOP: (a) the read-back stream sha256 $(cat "$O/back.sha256") differs from the put stream $LS"; bad=1; fi
sort "$O/tf-names-raw.txt" > "$O/tf-names.txt"
comm -3 "$O/htar_files.txt" "$O/tf-names.txt" > "$O/tf-compare.txt"
if [ -s "$O/tf-compare.txt" ]; then echo "STOP: (b) the archive's member list differs from the file list"; bad=1
else echo "(b) the member list equals the file list ($nf names)"; fi
# read-back 2, (c): the sample, extracted from a second stream and compared with the manifest
grep -E "$SAMPLE_RE" "$O/pinned.sha256" > "$O/sample.sha256"
ns=$(( $(wc -l < "$O/sample.sha256") ))
[ "$ns" -ge 3 ] || { echo "the sample has $ns members"; bad=1; }
T=$(mktemp -d "$LANE/retrieve.XXXXXX") || { echo "STOP: mktemp"; fin 1; }
cut -c67- "$O/sample.sha256" > "$O/sample.txt"
hsi -q "get - : $TARP" 2> "$O/get2.log" | ( cd "$T" && tar --no-recursion -xf - --files-from="$O/sample.txt" ) > "$O/retrieve-tar.log" 2>&1
ps3=("${PIPESTATUS[@]}"); echo "read-back 2: hsi get rc=${ps3[0]} tar -x rc=${ps3[1]}"
[ "${ps3[0]}" -eq 0 ] && [ "${ps3[1]}" -eq 0 ] || bad=1
( cd "$T" && sha256sum --strict -c "$O/sample.sha256" ) > "$O/retrieve.log" 2>&1 || bad=1
ne=$(grep -c ': OK$' "$O/retrieve.log"); nall=$(( $(cd "$T" && find . -type f | wc -l) ))
echo "(c) retrieved and equal to the manifest: $ne of $ns; files retrieved: $nall"
[ "$ne" -eq "$ns" ] && [ "$nall" -eq "$ns" ] || bad=1
while IFS= read -r n; do rm -f -- "$T/$n"; done < "$O/sample.txt"
( cd "$T" && find . -mindepth 1 -depth -type d -print0 | xargs -0 -r rmdir -- ) && rmdir -- "$T" \
  || { echo "the retrieved copy left files in $T"; bad=1; }
if [ "$bad" -eq 0 ]; then
  if ! hsi -q "mv $TARP $TAR" > "$O/hsi-mv.log" 2>&1; then
    echo "FAILED: the rename; the archive stays at the part name $TARP"; bad=1
  else
    hsi -q "ls -l $TAR" > "$O/hsi-ls-after.txt" 2>&1; la=$?
    if [ "$la" -eq 0 ] && grep -Eq "(^|[[:space:]/])$R\.tar\$" "$O/hsi-ls-after.txt"; then echo "renamed to $TAR and listed"
    else
      echo "FAILED: the final name does not list; renaming back to the part name"; bad=1
      hsi -q "mv $TAR $TARP" >> "$O/hsi-mv.log" 2>&1; echo "rename back rc=$?"
    fi
  fi
else
  echo "a check failed: the archive stays at the part name $TARP"
fi
hpssquota > "$O/quota-after.txt" 2>&1
fin "$bad"
