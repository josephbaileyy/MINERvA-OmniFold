#!/bin/bash
# cov2d purge audit (B): an HPSS copy of protected FILES that have none, without moving a protected atime (the
# director, 2026-12-06). Run on a Perlmutter LOGIN node by `ssh … saul.nersc.gov 'bash -s' < this` (pscratch only; no
# CFS path may be listed). One connect, on the director's GO for this sha and inside cov2d's held window.
#
# Each ORIGINAL is opened exactly once, by the embedded Python, O_RDONLY | O_NOATIME | O_NOFOLLOW with no fallback,
# after an lstat; its bytes go through sha256 into a NEW staged copy (O_CREAT|O_EXCL|O_NOFOLLOW, 0400) under the lane;
# fstat must equal the lstat (ino, dev, size, mtime, ctime) and a second lstat after the close must equal the first,
# atime included, or the run STOPs before HPSS. sha256sum, tar, hsi and the retrieval touch the STAGED copies (and
# their tar) only, never an original. Login x pscratch x O_NOATIME holds (the cv read, 1306a823: before == after, atime
# included). A final lstat of every original after the archive is compared with the first.
# Before anything is written: tar, hsi, hpssquota, sha256sum, stat and the Python are present; the embedded 36 match their
# sha; every FILE is a pscratch path EQUAL or UNDER one of the 36, is its own realpath, and lstats as a regular file;
# the lane does not exist; hpssquota allows the bytes; the HPSS directory holds no archive name.
# Then (htar was not executable on login25, 2026-12-06; this is the fd-1b campaign's proven hsi pattern): a local tar
# of the STAGED copies (it must list exactly them); hsi put to the PART name; hashcreate + hashverify; hsi get into a
# mktemp dir under the lane; cmp with the local tar; every member extracted and compared with its staged sha256; the
# retrieved copies removed by name; only then is the archive renamed to the final name.
# The staged copies stay in the lane (unprotected copies of the three FILES). Nothing on CFS; no touch.
# Exit 0 = archived and verified; 9 = stopped before writing to HPSS; 1 = stopped or failed after.
P=/pscratch/sd/j/josephrb
LANE=$P/cov2d-protected-hpss-20261206
H=/home/j/josephrb/cov2d-protected-hpss-20261206
R=cov2d-protected-20261206
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
FILES="$P/MINERvA-OmniFold/2d-unfolding/baseline_flux/playlist_flux_audit.root
$P/fd-1b-staged-20261102/stage1/in/flux_universes.npz
$P/fd-1b-inv-20261101/i0/in/s1/s1_assembly.npz"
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
for t in tar hsi hpssquota sha256sum awk sort cmp stat; do command -v "$t" > /dev/null || bail "no $t on $(hostname)"; done
[ -x "$PY" ] || bail "no $PY"
s=$(printf '%s\n' "$PROTECTED" | sha256sum | cut -d' ' -f1)
[ "$s" = "$PROTECTED_SHA256" ] || bail "the embedded protected list differs from its pinned sha256 ($s)"
PROT=$(printf '%s\n' "$PROTECTED" | grep -v '^#' | grep .)
[ "$(printf '%s\n' "$PROT" | wc -l)" -eq 36 ] || bail "the protected list does not hold 36 paths"
for f in $FILES; do   # lexical first: each FILE is a pscratch path EQUAL or UNDER a protected path
  case "$f" in "$P"/*) ;; *) bail "$f is not under $P";; esac
  case "$f" in *//*|*/./*|*/../*|*/.|*/..) bail "$f is not canonical";; esac
  ok=0; while IFS= read -r q; do [ "$f" = "$q" ] && ok=1; [ "${f#"$q"/}" != "$f" ] && ok=1; done <<< "$PROT"
  [ "$ok" = 1 ] || bail "$f is not a protected path or under one (this tool is for protected files only)"
done
for f in $FILES; do
  rp=$(readlink -f -- "$f") || bail "readlink -f $f"
  [ "$rp" = "$f" ] || bail "$f has a symlinked component (realpath $rp)"
done
for x in "$LANE" "$LANE.partial"; do [ ! -e "$x" ] && [ ! -L "$x" ] || bail "$x exists"; done
mkdir "$LANE" || bail "mkdir $LANE"
mkdir "$O" "$LANE/stage" || bail "mkdir $O, stage"
umask 077
exec >| >(tee -a "$O/hpss.log") 2>&1   # >| : noclobber must not refuse the process substitution
echo "node $(hostname) $(date -u +%FT%TZ) lane $LANE target $TAR"
# --- the staged copies: each original opened once, O_NOATIME, no fallback; lstat before == fstat == lstat after
printf '%s\n' $FILES > "$O/originals.txt"
"$PY" -I -B -S - "$O/originals.txt" "$LANE/stage" "$P" "$O/originals.json" "$O/staged.sha256" <<'PYEOF' || bail "the staged copy step refused (see hpss.log); no HPSS write"
import hashlib, json, os, stat, sys
lst, stage, P, rec_path, sums_path = sys.argv[1:6]
NA = getattr(os, "O_NOATIME", None)
if NA is None:
    sys.exit("O_NOATIME is not available")
ident = lambda s: (s.st_ino, s.st_dev, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
recs, sums = [], []
for path in open(lst).read().split():
    st0 = os.lstat(path)
    if not stat.S_ISREG(st0.st_mode):
        sys.exit("%s is not a regular file" % path)
    fd = os.open(path, os.O_RDONLY | NA | os.O_NOFOLLOW)          # no fallback: a refusal ends the run
    try:
        if ident(os.fstat(fd)) != ident(st0):
            sys.exit("%s changed between lstat and open" % path)
        rel = path[len(P) + 1:]
        dst = os.path.join(stage, rel)
        os.makedirs(os.path.dirname(dst), mode=0o700, exist_ok=True)
        out = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o400)
        h, n = hashlib.sha256(), 0
        try:
            while True:
                b = os.read(fd, 1 << 22)
                if not b:
                    break
                h.update(b); n += len(b)
                while b:
                    k = os.write(out, b); b = b[k:]
        finally:
            os.close(out)
    finally:
        os.close(fd)
    st1 = os.lstat(path)
    if n != st0.st_size:
        sys.exit("%s: read %d bytes, size %d" % (path, n, st0.st_size))
    if ident(st1) != ident(st0) or st1.st_atime_ns != st0.st_atime_ns:
        sys.exit("%s: lstat after differs from before (atime %d -> %d)" % (path, st0.st_atime_ns, st1.st_atime_ns))
    recs.append({"path": path, "staged": rel, "size": n, "sha256": h.hexdigest(), "ino": st0.st_ino,
                 "mtime_ns": st0.st_mtime_ns, "ctime_ns": st0.st_ctime_ns, "atime_before_ns": st0.st_atime_ns,
                 "atime_after_ns": st1.st_atime_ns})
    sums.append("%s  %s\n" % (h.hexdigest(), rel))
with open(rec_path, "x") as f:
    json.dump(recs, f, indent=1, sort_keys=True)
with open(sums_path, "x") as f:
    f.write("".join(sums))
print("staged %d originals with O_NOATIME, every atime unchanged" % len(recs))
PYEOF
cd "$LANE/stage" || bail "cd stage"
cut -c67- "$O/staged.sha256" | sort > "$O/files.txt"
nf=$(( $(wc -l < "$O/files.txt") ))
[ "$nf" -eq "$(printf '%s\n' $FILES | wc -l)" ] || bail "the staged list does not hold every FILE"
sha256sum --strict -c "$O/staged.sha256" > "$O/staged-check.log" 2>&1 || bail "a staged copy differs from its digest"
# the tar of the STAGED copies only (htar was not executable on login25, 2026-12-06; hsi is: fd-1b's proven pattern)
tar -cf "$LANE/$R.tar" -T "$O/files.txt" || bail "tar of the staged copies"
tar -tf "$LANE/$R.tar" | sort | cmp -s - "$O/files.txt" || bail "the local tar does not list exactly the staged files"
need=$(stat -c %s -- "$LANE/$R.tar") || bail "size of the tar"
sha256sum "$LANE/$R.tar" | cut -d' ' -f1 > "$O/tar.sha256" || bail "the tar's sha256"
echo "staged files: $nf; tar bytes: $need; tar sha256 $(cat "$O/tar.sha256")"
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
grep -Eq "(^|[[:space:]/])$R\.tar(\.part)?\$" "$O/hsi-ls-before.txt"; g=$?
case "$g" in 0) bail "$H already holds an archive name";; 1) echo "no archive name in $H";; *) bail "grep rc $g";; esac
fin() { echo "hpss rc=$1 $(date -u +%FT%TZ)"
  for k in originals.json originals-after.txt quota-before.txt hsi-ls-before.txt retrieve.log hashverify.log hsi-ls-after.txt staged.sha256 tar.sha256; do
    [ -f "$O/$k" ] && { echo "===== $k"; cat "$O/$k"; }; done
  exit "$1"; }
hsi -q "put $LANE/$R.tar : $TARP" > "$O/hsi-put.log" 2>&1; r=$?; echo "hsi put rc=$r"; tail -2 "$O/hsi-put.log"
[ "$r" -eq 0 ] || { echo "STOP: hsi put rc $r (any part name $TARP is left)"; fin 1; }
bad=0
hsi -q "hashcreate $TARP" > "$O/hashcreate.log" 2>&1; hc=$?; echo "hashcreate rc=$hc"
hsi -q "hashverify $TARP" > "$O/hashverify.log" 2>&1; hv=$?; echo "hashverify rc=$hv"
[ "$hc" -eq 0 ] && [ "$hv" -eq 0 ] || bad=1
T=$(mktemp -d "$LANE/retrieve.XXXXXX") || { echo "STOP: mktemp"; fin 1; }
hsi -q "get $T/$R.tar : $TARP" > "$O/hsi-get.log" 2>&1; gr=$?; echo "hsi get rc=$gr"
[ "$gr" -eq 0 ] || bad=1
cmp -s "$T/$R.tar" "$LANE/$R.tar" && echo "retrieval cmp: identical" || { echo "STOP: the retrieved tar differs"; bad=1; }
mkdir "$T/x" || bad=1
( cd "$T/x" && tar -xf "$T/$R.tar" ) > "$O/retrieve-tar.log" 2>&1 || bad=1
( cd "$T/x" && sha256sum --strict -c "$O/staged.sha256" ) > "$O/retrieve.log" 2>&1 || bad=1
ne=$(grep -c ': OK$' "$O/retrieve.log"); nall=$(( $(cd "$T/x" && find . -type f | wc -l) ))
echo "retrieved and equal to the staged digests: $ne of $nf; files extracted: $nall"
[ "$ne" -eq "$nf" ] && [ "$nall" -eq "$nf" ] || bad=1
while IFS= read -r n; do rm -f -- "$T/x/$n"; done < "$O/files.txt"
rm -f -- "$T/$R.tar"
( cd "$T" && find . -mindepth 1 -depth -type d -print0 | xargs -0 -r rmdir -- ) && rmdir -- "$T" \
  || { echo "the retrieved copy left files in $T"; bad=1; }
# the originals once more: lstat only (atime, size, mtime, ctime, ino), compared with the staged record
"$PY" -I -B -S - "$O/originals.json" > "$O/originals-after.txt" <<'PYEOF' || bad=1
import json, os, sys
bad = 0
for r in json.load(open(sys.argv[1])):
    s = os.lstat(r["path"])
    same = (s.st_atime_ns, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_ino) == (r["atime_before_ns"], r["size"], r["mtime_ns"], r["ctime_ns"], r["ino"])
    print("%s %s atime_ns=%d" % ("UNCHANGED" if same else "CHANGED", r["path"], s.st_atime_ns))
    bad |= not same
sys.exit(1 if bad else 0)
PYEOF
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
