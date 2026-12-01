#!/bin/bash
# N2c's local harness: N2b's (harness-n2b.sh), renamed, plus the pinned libpcre shim entry and the job-private compat dir. Nothing is contacted. Stub ssh, squeue, sacct, sbatch, UPS `setup`, root, readelf, file, timeout;
# a harmless-worker stand-in for the nuwro binary (it writes a fake log and counts its own executions). Every case
# states its expected result; a mismatch is counted, and the harness exits non-zero if any case fails.
# Limits (cannot be shown locally): the real `timeout -k` killing a hung process; the real ROOT entry count (the root
# stub reads a count the stand-in writes); the real ld.so search (the pre-flight's model of it is what is tested).
# Usage: harness-n2.sh <empty work dir>
set -u
P="$(cd "$(dirname "$0")" && pwd)"
H=${1:?work dir}; [ -d "$H" ] && [ -z "$(ls -A "$H")" ] || { echo "need an empty dir"; exit 2; }
FAILS=0; CASES=0
ok() { CASES=$((CASES + 1)); if [ "$2" = "$3" ]; then echo "  ok   $1: $2"; else echo "  FAIL $1: got '$2', expected '$3'"; FAILS=$((FAILS + 1)); fi; }
mkdir -p "$H/bin"
cat > "$H/bin/ssh" <<EOF
#!/bin/bash
echo "ARGV \$*" > "$H/ssh.argv"; cat > "$H/ssh.stdin"; echo "fake session"; exit 0
EOF
for c in squeue sacct; do cat > "$H/bin/$c" <<EOF
#!/bin/bash
[ -f "\$FDBIAS_N2_TEST_ROOT/$c.fail" ] && { echo "$c: error: fake failure" >&2; exit 1; }
[ -f "\$FDBIAS_N2_TEST_ROOT/$c.txt" ] && cat "\$FDBIAS_N2_TEST_ROOT/$c.txt"; exit 0
EOF
done
cat > "$H/bin/sbatch" <<'EOF'
#!/bin/bash
[ -f "$FDBIAS_N2_TEST_ROOT/sbatch.fail" ] && { echo "sbatch: error: fake failure" >&2; exit 1; }
echo "$*" > "$FDBIAS_N2_TEST_ROOT/sbatch.argv"; echo 4242; exit 0
EOF
cat > "$H/bin/readelf" <<'EOF'
#!/bin/bash
# sidecars: <file>.needed (NEEDED names), <file>.rpath (one RPATH value), <file>.readelf-fail (exit 1)
f=${@: -1}; r=$(readlink -f "$f" 2>/dev/null || echo "$f")
cands="$f $r"; case "$f" in */home/bin/nuwro) cands="$cands $FDBIAS_N2_TEST_ROOT/ns/products/nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof/bin/nuwro";; esac
for g in $cands; do
  if [ -f "$g.needed" ] || [ -f "$g.readelf-fail" ] || [ -f "$g.rpath" ]; then
    [ -f "$g.readelf-fail" ] && { echo "readelf: Error: fake" >&2; exit 1; }
    [ -f "$g.rpath" ] && echo " 0x000000000000000f (RPATH)              Library rpath: [$(cat "$g.rpath")]"
    [ -f "$g.needed" ] && while read -r n; do [ -n "$n" ] && echo " 0x0000000000000001 (NEEDED)             Shared library: [$n]"; done < "$g.needed"
    exit 0
  fi
done; exit 0
EOF
cat > "$H/bin/file" <<'EOF'
#!/bin/bash
f=${@: -1}; k="ELF 64-bit LSB shared object, x86-64"; r=$(readlink -f "$f" 2>/dev/null || echo "$f")
for g in "$f" "$r"; do [ -f "$g.kind" ] && { k=$(cat "$g.kind"); break; }; done; echo "$f: $k"
EOF
cat > "$H/bin/timeout" <<'EOF'
#!/bin/bash
while [ "${1#-}" != "$1" ]; do case "$1" in -k) shift 2;; *) shift;; esac; done; shift
case "$1" in */home/bin/nuwro) case "$(cat "$FDBIAS_N2_TEST_ROOT/scenario")" in
  TIMEOUT) exit 124;; TIMEOUTSEGV) echo " *** Break *** segmentation violation"; exit 124;; esac;; esac
exec "$@"
EOF
cat > "$H/bin/root" <<'EOF'
#!/bin/bash
[ -s nuwro_n2.root ] && echo "ENTRIES $(cat nuwro_n2.root)"; exit 0
EOF
printf '#!/bin/bash\nshasum -a 256 "$@"\n' > "$H/bin/sha256sum"
cat > "$H/bin/ln" <<'EOF'
#!/bin/bash
# job scenarios: PLANTZ / HIDEPLANT plant a libz.so.1 beside compat's link; WRONGLINK points the link at a decoy
sc=$(cat "$FDBIAS_N2_TEST_ROOT/scenario" 2>/dev/null); last=${@: -1}
case "$last" in */compat/liblzma.so.0)
  case "$sc" in
    WRONGLINK) echo decoy > "$FDBIAS_N2_TEST_ROOT.decoy.so"; exec /bin/ln -s "$FDBIAS_N2_TEST_ROOT.decoy.so" "$last";;
    PLANTZ|HIDEPLANT) /bin/ln "$@" || exit $?; echo planted > "$(dirname "$last")/libz.so.1"; exit 0;;
  esac;;
esac
exec /bin/ln "$@"
EOF
cat > "$H/bin/ls" <<'EOF'
#!/bin/bash
# job scenario HIDEPLANT: `ls -A <compat>` reports only liblzma.so.0, so the planted libz.so.1 reaches the pre-flight
sc=$(cat "$FDBIAS_N2_TEST_ROOT/scenario" 2>/dev/null)
[ "$sc" = HIDEPLANT ] && [ "$1" = -A ] && case "$2" in */compat) echo liblzma.so.0; exit 0;; esac
exec /bin/ls "$@"
EOF
printf '#!/bin/bash\n[ "$1" = "-c" ] && shift 2; wc -c < "$1" | tr -d " "\n' > "$H/bin/stat"
chmod +x "$H/bin/"*
export PATH="$H/bin:$PATH" USER=tester
# ---- fixtures DERIVED BY COMMAND from the committed real outputs (the director's ruling: never retyped)
DIAG="$P/out-n2diag-20261201/listing.out"; N2F="$P/out-n2-fetch-20261201/listing.out"
REALNS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130; REALL=/cvmfs/larsoft.opensciencegrid.org/products
# CVMFS's dbconfig, byte for byte (printed whole by the diag; it must hash to the pin the submit carries)
awk -v a="--- $REALL/.upsfiles/dbconfig sha256 " -v b="--- end $REALL/.upsfiles/dbconfig" 'index($0, b) == 1 {f = 0} f; index($0, a) == 1 {f = 1}' "$DIAG" > "$H/dbconfig.real"
# the real ERROR form (block 1: the private products alone, no dbconfig), with its path to be rewritten per world
awk -v a="-- ups list -aK+ nuwro -z $REALNS/products" '$0 == a {f = 1; next} f && /^rc / {exit} f' "$DIAG" > "$H/ups-err.txt"
# the INFORMATIONAL line and the instance-line format (block 3, CVMFS alone), the 21.09 line turned into v17_01's
awk -v a="-- ups list -aK+ nuwro -z $REALL" '$0 == a {f = 1; next} f && /^rc / {exit} f' "$DIAG" > "$H/ups-cvmfs.txt"
grep '^INFORMATIONAL' "$H/ups-cvmfs.txt" > "$H/ups-info.txt"
grep -F '"nuwro" "v21_09_1" "Linux64bit+3.10-2.17" "e20:prof"' "$H/ups-cvmfs.txt" \
  | sed 's/"v21_09_1"/"v17_01"/; s/"Linux64bit+3.10-2.17"/"Linux64bit+2.6-2.12"/; s/"e20:prof"/"e10:prof"/' > "$H/ups-pass.txt"
# N2's real ups.err (what `setup` printed with no dbconfig)
awk '/^--- ups.err sha256 /{f = 1; next} f && /^--- /{exit} f' "$N2F" > "$H/setup-err.txt"
DBC_PIN=$(sed -nE 's/^DBC_PIN=([0-9a-f]{64})$/\1/p' "$P/submit-remote-n2c.sh")
echo "== D fixtures derived from the committed outputs"
ok "D1 dbconfig.real sha256 == the submit's DBC_PIN" "$(shasum -a 256 "$H/dbconfig.real" | cut -d' ' -f1)" "$DBC_PIN"
ok "D2 ERROR form: 2 ERROR lines, path is the real products" "$(grep -c '^ERROR' "$H/ups-err.txt") $(grep -c -F "$REALNS/products" "$H/ups-err.txt")" "2 2"
ok "D3 one INFORMATIONAL line" "$(wc -l < "$H/ups-info.txt" | tr -d ' ')" 1
ok "D4 the v17_01 instance line (the 21.09 format, trailing field kept)" "$(cat "$H/ups-pass.txt")" '"nuwro" "v17_01" "Linux64bit+2.6-2.12" "e10:prof" "" '
ok "D5 N2's setup error" "$(grep -c "has no v17_01 version" "$H/setup-err.txt")" 1
# the stub ups: like the real one it exits 0 whatever it prints (the diag shows ERROR with rc 0). With the db's
# dbconfig present it lists the v17_01 instance; without it, the real ERROR form. <root>/upsmode overrides:
# ERRFORCE (the ERROR form anyway), ERRPLUS (instance line, then an ERROR line), NOLINE, TWO (the line twice),
# RC1PASS (instance line, exit 1)
cat > "$H/ups.stub" <<EOF
#!/bin/bash
echo "\$*" >> "\$FDBIAS_N2_TEST_ROOT/ups.argv"; db=\${@: -1}; mode=\$(cat "\$FDBIAS_N2_TEST_ROOT/upsmode" 2>/dev/null)
cat "$H/ups-info.txt"
errform() { sed "s|$REALNS/products|\$db|g" "$H/ups-err.txt"; }
case "\$mode" in
  ERRFORCE) errform; exit 0;;
  ERRPLUS) cat "$H/ups-pass.txt"; sed -n 2p "$H/ups-err.txt" | sed "s|$REALNS/products|\$db|g"; exit 0;;
  NOLINE) exit 0;;
  TWO) cat "$H/ups-pass.txt" "$H/ups-pass.txt"; exit 0;;
  RC1PASS) cat "$H/ups-pass.txt"; exit 1;;
  PREFIXED) sed 's/^/ /' "$H/ups-pass.txt"; exit 0;;
esac
if [ -f "\$db/.upsfiles/dbconfig" ]; then cat "$H/ups-pass.txt"; else errform; fi
exit 0
EOF
FQ="ns/products/nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof"; RL="cvmfs/root/v6_06_08/Linux64bit+2.6-2.12-e10-nu-prof/lib"
world() {  # world <root> <scenario>: nuwro needs libCore (root) and libc; libCore needs libssl.so.10 (the shim)
  local W=$1; mkdir -p "$W/$FQ/bin" "$W/$FQ/nuwro/data" "$W/ns/dl" "$W/flux" "$W/home/.genie_compatlibs" "$W/$RL" "$W/lib64" "$W/usr/lib64" "$W/cont"
  echo "$2" > "$W/scenario"; echo tarball > "$W/ns/dl/nuwro17.tar.bz2"; echo flux > "$W/flux/flux_mefhc_numu_nuwro.root"
  cat > "$W/$FQ/bin/nuwro" <<NUW
#!/bin/bash
echo run >> "$W/EXECUTIONS"
case "\$(cat "$W/scenario")" in
  SEGV) echo "test events ..."; exit 139;;
  SEGVTXT1) echo " *** Break *** segmentation violation"; exit 1;;
  SEGVTXT0) echo " *** Break *** segmentation violation (survived)"; echo 100 > nuwro_n2.root; exit 0;;
  OTHER) echo "some error"; exit 2;;
  KILL137) exit 137;;
  WRONGCOUNT) echo 99 > nuwro_n2.root; exit 0;;
  *) echo "Dyn summary: qel 40 res 30 dis 20 coh 1 mec 9 (stand-in)"; echo 100 > nuwro_n2.root; exit 0;;
esac
NUW
  chmod +x "$W/$FQ/bin/nuwro"; printf 'libCore.so\nlibc.so.6\n' > "$W/$FQ/bin/nuwro.needed"
  echo dict > "$W/$FQ/bin/event1.so"; echo pcm > "$W/$FQ/bin/event1dict_rdict.pcm"
  echo x > "$W/$RL/libCore.so"; printf 'libssl.so.10\nliblzma.so.0\nlibz.so.1\n' > "$W/$RL/libCore.so.needed"; echo x > "$W/lib64/libc.so.6"
  mkdir -p "$W/container/usr/lib64"; echo lzma0 > "$W/container/usr/lib64/liblzma.so.0.0.0"; echo z > "$W/lib64/libz.so.1"
  echo ssl > "$W/cont/libssl.so.1.0.1e"; ln -s "$W/cont/libssl.so.1.0.1e" "$W/home/.genie_compatlibs/libssl.so.10"
  mkdir -p "$W/cvmfs/.upsfiles" "$W/cvmfs/ups/v6_0_8/Linux64bit+2.6-2.12/bin"; cp "$H/dbconfig.real" "$W/cvmfs/.upsfiles/dbconfig"
  cp "$H/ups.stub" "$W/cvmfs/ups/v6_0_8/Linux64bit+2.6-2.12/bin/ups"; chmod +x "$W/cvmfs/ups/v6_0_8/Linux64bit+2.6-2.12/bin/ups"
  cat > "$W/cvmfs/setup" <<UPS
sc=\$(cat "$W/scenario")
[ "\$sc" = UPSNOUNSET ] && : "\$UNSET_AT_SOURCE_TIME"
setup() { [ "\$*" = "-H Linux64bit+2.6-2.12 nuwro v17_01 -q e10:prof" ] || return 7
  [ -f "$W/ns/products/.upsfiles/dbconfig" ] || { cat "$H/setup-err.txt" >&2; return 1; }
  case "\$sc" in
    UPSFAIL) return 1;;
    UPSERREXIT) set -e; false;;
    UPSNOUNSET) : "\$UNSET_IN_SETUP";;
    UPSNOLD) export NUWRO_FQ_DIR="$W/$FQ"; return 0;;
    UPSEMPTYENTRY) export NUWRO_FQ_DIR="$W/$FQ"; export LD_LIBRARY_PATH="$W/$RL::$W/lib64"; return 0;;
    UPSDARWIN) mkdir -p "$W/cvmfs/root/Darwin64bit+15/lib"; export NUWRO_FQ_DIR="$W/$FQ"; export LD_LIBRARY_PATH="$W/cvmfs/root/Darwin64bit+15/lib:$W/$RL"; return 0;;
  esac
  export NUWRO_FQ_DIR="$W/$FQ"; export LD_LIBRARY_PATH="$W/$RL\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"; return 0; }
UPS
}
testjob() {  # testjob <root> [shim pins]: the job pinned to this world's fake tarball, flux and shim
  local W=$1 tp fp sp; tp=$(shasum -a 256 "$W/ns/dl/nuwro17.tar.bz2" | cut -d' ' -f1); fp=$(shasum -a 256 "$W/flux/flux_mefhc_numu_nuwro.root" | cut -d' ' -f1)
  sp=${2:-"libssl.so.10=$(shasum -a 256 "$W/cont/libssl.so.1.0.1e" | cut -d' ' -f1)"}
  lp=$(shasum -a 256 "$W/container/usr/lib64/liblzma.so.0.0.0" 2>/dev/null | cut -d' ' -f1); lp=${lp:-none}
  sed -E "s/^TB_PIN=[0-9a-f]{64}$/TB_PIN=$tp/; s/^FLUX_PIN=[0-9a-f]{64}$/FLUX_PIN=$fp/; s/^SHIM_PINS=.*$/SHIM_PINS=\"$sp\"/; s/^LZMA_PIN=[0-9a-f]{64}$/LZMA_PIN=$lp/" "$P/n2c-job.sh" > "$W/job.sh"
  cmp -s "$P/n2c-job.sh" "$W/job.sh" && { echo "  FAIL testjob: no pin substituted"; FAILS=$((FAILS + 1)); }
}
job() {  # job <label> <root> <expected outcome> <expected exit> <expected executions>
  local W=$2 ex out n newp; echo "== $1"; mkdir -p "$W/ns/run-n2c"; find "$W" -type f -o -type l | sort > "$W/before.txt"
  (cd "$W" && FDBIAS_N2_TEST_ROOT="$W" FDBIAS_N2_TEST_BIN="$H/bin" bash "$W/job.sh" > "$W/job.out" 2>&1; echo $? > "$W/exit")
  grep -E "^OUTCOME|^PREFLIGHT (PASS|FAIL)|^NOTE" "$W/job.out" | sed "s|$H/||g" | sed 's/^/  /'
  ex=$(cat "$W/exit"); out=$(cat "$W/ns/run-n2c/outcome.txt" 2>/dev/null); n=$(grep -c run "$W/EXECUTIONS" 2>/dev/null); n=${n:-0}
  find "$W" -type f -o -type l | sort > "$W/after.txt"
  newp=$(comm -13 "$W/before.txt" "$W/after.txt" | grep -v "^$W/ns/run-n2c/" | grep -v -E "^$W/(job.out|after.txt|before.txt|EXECUTIONS|exit)$" | sed "s|$H/||g" | tr '\n' ' ')
  ok "outcome.txt" "$out" "$3"; ok "exit" "$ex" "$4"; ok "executions" "$n" "$5"; ok "new paths outside run/" "$newp" ""
}
RS=$(shasum -a 256 "$P/submit-remote-n2c.sh" | cut -d' ' -f1); RF=$(shasum -a 256 "$P/fetch-remote-n2c.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) n2c-job $(shasum -a 256 "$P/n2c-job.sh" | cut -d' ' -f1) submit-remote $RS fetch-remote $RF"
echo "connect-n2c-submit $(shasum -a 256 "$P/connect-n2c-submit.sh" | cut -d' ' -f1) connect-n2c-fetch $(shasum -a 256 "$P/connect-n2c-fetch.sh" | cut -d' ' -f1)"

# ---- connects
for k in submit fetch; do
  R=$([ $k = submit ] && echo "$RS" || echo "$RF")
  rm -f "$H/ssh.argv" "$H/ssh.stdin"; echo "== C-$k-1 wrong GO sha"
  bash "$P/connect-n2c-$k.sh" deadbeef "$H/c1$k" > /dev/null 2>&1; ok "rc" "$?" 3; ok "ssh called" "$([ -e "$H/ssh.argv" ] && echo yes || echo no)" no
  mkdir "$H/c2$k"; echo "== C-$k-2 output dir exists"
  bash "$P/connect-n2c-$k.sh" "$R" "$H/c2$k" > /dev/null 2>&1; ok "rc" "$?" 3; ok "ssh called" "$([ -e "$H/ssh.argv" ] && echo yes || echo no)" no
  mkdir "$H/cp$k"; cp "$P/connect-n2c-$k.sh" "$P/$k-remote-n2c.sh" "$H/cp$k/"; echo "# x" >> "$H/cp$k/$k-remote-n2c.sh"; R2=$(shasum -a 256 "$H/cp$k/$k-remote-n2c.sh" | cut -d' ' -f1)
  echo "== C-$k-3 a changed remote copy, GO naming it (BOUND differs)"
  bash "$H/cp$k/connect-n2c-$k.sh" "$R2" "$H/c3$k" > /dev/null 2>&1; ok "rc" "$?" 3; ok "ssh called" "$([ -e "$H/ssh.argv" ] && echo yes || echo no)" no
  echo "== C-$k-4 good"
  bash "$P/connect-n2c-$k.sh" "$R" "$H/g$k" > /dev/null 2>&1; ok "rc" "$?" 0
  ok "stdin == $k-remote-n2c.sh" "$(cmp -s "$H/ssh.stdin" "$P/$k-remote-n2c.sh" && echo yes || echo no)" yes
done

# ---- submit
sub() {  # sub <label> <root> <expected first line prefix> <run/ expected: yes|no> [script]
  local s=${5:-$P/submit-remote-n2c.sh} first; echo "== $1"
  (FDBIAS_N2_TEST_ROOT="$2" bash -s < "$s" > "$2.sub" 2>&1; echo $? > "$2.rc")
  first=$(grep -E "^(STOP|SUBMITTED|OUTCOME)" "$2.sub" | head -n 1 | sed "s|$H/||g"); echo "  $first"
  ok "result" "$(printf '%s' "$first" | grep -qF -- "$3" && echo match || echo "no match")" match
  ok "run/ exists" "$([ -e "$2/ns/run-n2c" ] && echo yes || echo no)" "$4"
  [ -n "${6:-}" ] && ok ".upsfiles/dbconfig present" "$([ -f "$2/ns/products/.upsfiles/dbconfig" ] && echo yes || echo no)" "$6"
  return 0
}
dbc_ok() {  # dbc_ok <root>: the products' dbconfig is CVMFS's bytes, not writable, and alone in .upsfiles
  local U=$1/ns/products/.upsfiles
  echo "$(cmp -s "$U/dbconfig" "$H/dbconfig.real" && echo same || echo differs) $([ -w "$U/dbconfig" ] && echo writable || echo ro) $(ls -A "$U" | tr '\n' ' ')"
}
LIVE="other_job|COMPLETED|100|1"
mkdir -p "$H/s1"; sub "S1 namespace absent" "$H/s1" "STOP N1's namespace is absent" no
world "$H/s2" PASS; mkdir "$H/s2/ns/run-n2c"; sub "S2 run/ exists" "$H/s2" "exists (N2c is single-use)" yes
world "$H/s3" PASS; echo "fdbias_n2c PENDING" > "$H/s3/squeue.txt"; sub "S3 an fdbias_ job pending" "$H/s3" "STOP an fdbias_ job is pending" no
world "$H/s4" PASS; printf '%s\nfdbias_old|COMPLETED|720|1\n' "$LIVE" > "$H/s4/sacct.txt"; sub "S4 cap: 0.2 charged + 0.5 > 0.6 (nothing written: the cap precedes the dbconfig copy)" "$H/s4" "STOP the cap" no "" no
world "$H/s4b" PASS; printf '%s\nfdbias_old|COMPLETED|361|1\n' "$LIVE" > "$H/s4b/sacct.txt"; sub "S4b cap, exact: 361 + 1800 > 2160 node-s (0.1003 node-h rounds to 0.100)" "$H/s4b" "STOP the cap" no
world "$H/s5" PASS; printf '%s\nfdbias_old|COMPLETED|180|1\n' "$LIVE" > "$H/s5/sacct.txt"; sub "S5 good (0.05 charged; no .upsfiles before: the copy is made, then the resolver lists v17_01)" "$H/s5" "SUBMITTED fdbias_n2c job 4242" yes "" yes
ok "S5 dbconfig: CVMFS's bytes, read-only, alone" "$(dbc_ok "$H/s5")" "same ro dbconfig "
ok "S5 dbconfig mode exactly 444" "$(python3 -I -c 'import os,sys; print(oct(os.stat(sys.argv[1]).st_mode & 0o777))' "$H/s5/ns/products/.upsfiles/dbconfig")" 0o444
ok "S5 ups argv (the diag's probe command, once)" "$(sed "s|$H/||g" "$H/s5/ups.argv")" "list -aK+ nuwro -z s5/ns/products"
ok "S5 the resolver listing printed verbatim" "$(grep -cxF "$(cat "$H/ups-pass.txt")" "$H/s5.sub")" 1
ok "S5 gate line" "$(grep -c '^resolver gate passed' "$H/s5.sub")" 1
ok "S5 exit 0" "$(cat "$H/s5.rc")" 0
ok "S5 job name in the script written" "$(grep -c '^#SBATCH -J fdbias_n2c$' "$H/s5/ns/run-n2c/n2c-job.sh")" 1
ok "S5 job script in run/ == n2c-job.sh" "$(cmp -s "$H/s5/ns/run-n2c/n2c-job.sh" "$P/n2c-job.sh" && echo yes || echo no)" yes
ok "S5 sbatch argv" "$(sed "s|$H/||g" "$H/s5/sbatch.argv" 2>/dev/null)" "--parsable -o s5/ns/run-n2c/slurm-%j.out -e s5/ns/run-n2c/slurm-%j.out s5/ns/run-n2c/n2c-job.sh"
world "$H/s5b" PASS; printf '%s\nfdbias_old|COMPLETED|360|1\n' "$LIVE" > "$H/s5b/sacct.txt"; sub "S5b boundary: 0.1 charged + 0.5 = 0.6" "$H/s5b" "SUBMITTED" yes
world "$H/s6" PASS; : > "$H/s6/squeue.fail"; sub "S6 squeue fails" "$H/s6" "STOP squeue failed" no
world "$H/s7" PASS; : > "$H/s7/sacct.fail"; sub "S7 sacct fails" "$H/s7" "STOP sacct failed" no
world "$H/s8" PASS; sub "S8 sacct answers nothing (exit 0, no rows)" "$H/s8" "STOP sacct returned no rows" no
world "$H/s9" PASS; printf '%s\nfdbias_old|COMPLETED|Unknown|1\n' "$LIVE" > "$H/s9/sacct.txt"; sub "S9 a malformed fdbias_ row" "$H/s9" "STOP a malformed fdbias_ sacct row" no
world "$H/s10" PASS; echo "$LIVE" > "$H/s10/sacct.txt"; : > "$H/s10/sbatch.fail"; sub "S10 sbatch fails (run/ stays, as declared)" "$H/s10" "STOP sbatch failed" yes
world "$H/s11" PASS; echo "$LIVE" > "$H/s11/sacct.txt"; sed 's/^random_seed = 1$/random_seed = 2/' "$P/submit-remote-n2c.sh" > "$H/s11.sh"
ok "S11 tamper applied" "$(cmp -s "$H/s11.sh" "$P/submit-remote-n2c.sh" && echo no || echo yes)" yes
sub "S11 the embedded job changed (not its pin)" "$H/s11" "STOP the embedded job script is not its pin" no "$H/s11.sh" no
# ---- N2b: the UPS database file and the resolver gate
ns() { world "$1" PASS; echo "$LIVE" > "$1/sacct.txt"; }   # ns <root>: a world the cap and sacct gates pass
mku() { mkdir "$1/ns/products/.upsfiles"; cp "$H/dbconfig.real" "$1/ns/products/.upsfiles/dbconfig"; chmod 444 "$1/ns/products/.upsfiles/dbconfig"; }
ns "$H/u1"; echo ERRFORCE > "$H/u1/upsmode"; sub "U1 the resolver prints the real ERROR form (rc 0): RESOLVER-REFUSED" "$H/u1" "OUTCOME RESOLVER-REFUSED: 0 line(s)" no "" yes
ok "U1 exit 7" "$(cat "$H/u1.rc")" 7
{ cat "$H/ups-info.txt"; sed "s|$REALNS/products|$H/u1/ns/products|g" "$H/ups-err.txt"; } > "$H/u1.want"
awk '/^== end resolver listing$/{f = 0} f; /^== resolver: /{f = 1}' "$H/u1.sub" > "$H/u1.got"
ok "U1 the whole listing printed verbatim (== the derived ERROR block)" "$(cmp -s "$H/u1.want" "$H/u1.got" && echo same || echo differs)" same
ok "U1 sbatch not called" "$([ -e "$H/u1/sbatch.argv" ] && echo yes || echo no)" no
ok "U1 dbconfig left in place, as declared" "$(dbc_ok "$H/u1")" "same ro dbconfig "
ns "$H/u2"; echo ERRPLUS > "$H/u2/upsmode"; sub "U2 the v17_01 line AND an ERROR line: RESOLVER-REFUSED" "$H/u2" "OUTCOME RESOLVER-REFUSED: 1 line(s)" no "" yes
ns "$H/u3"; echo NOLINE > "$H/u3/upsmode"; sub "U3 no instance line, no ERROR: RESOLVER-REFUSED" "$H/u3" "OUTCOME RESOLVER-REFUSED: 0 line(s)" no "" yes
ns "$H/u4"; echo TWO > "$H/u4/upsmode"; sub "U4 the v17_01 line twice: RESOLVER-REFUSED" "$H/u4" "OUTCOME RESOLVER-REFUSED: 2 line(s)" no "" yes
ns "$H/u5"; echo RC1PASS > "$H/u5/upsmode"; sub "U5 a clean listing with ups rc 1 (the rc decides nothing): SUBMITTED" "$H/u5" "SUBMITTED fdbias_n2c" yes "" yes
ns "$H/u6"; echo changed >> "$H/u6/cvmfs/.upsfiles/dbconfig"; sub "U6 CVMFS's dbconfig not its pin: nothing written" "$H/u6" "STOP CVMFS's dbconfig is not its pin" no "" no
ok "U6 no .upsfiles dir made" "$([ -e "$H/u6/ns/products/.upsfiles" ] && echo yes || echo no)" no
ns "$H/u7"; mku "$H/u7"; sub "U7 .upsfiles already holds exactly the pinned dbconfig: reused, SUBMITTED" "$H/u7" "SUBMITTED fdbias_n2c" yes "" yes
ok "U7 reuse reported" "$(grep -c '^dbconfig already present' "$H/u7.sub")" 1
ns "$H/u8"; mku "$H/u8"; echo x > "$H/u8/ns/products/.upsfiles/other"; sub "U8 .upsfiles holds an extra entry" "$H/u8" "ns/products/.upsfiles does not hold exactly one entry, dbconfig: dbconfig other" no "" yes
ns "$H/u9"; mkdir "$H/u9/ns/products/.upsfiles"; echo wrong > "$H/u9/ns/products/.upsfiles/dbconfig"; chmod 444 "$H/u9/ns/products/.upsfiles/dbconfig"; sub "U9 an existing dbconfig that is not the pin" "$H/u9" "/dbconfig is not its pin" no "" yes
ok "U9 the existing file untouched" "$(cat "$H/u9/ns/products/.upsfiles/dbconfig")" wrong
ns "$H/u10"; mku "$H/u10"; chmod 644 "$H/u10/ns/products/.upsfiles/dbconfig"; sub "U10 an existing pinned dbconfig that is writable" "$H/u10" "/dbconfig is writable" no "" yes
ns "$H/u11"; mkdir "$H/u11/elsewhere"; cp "$H/dbconfig.real" "$H/u11/elsewhere/dbconfig"; ln -s "$H/u11/elsewhere" "$H/u11/ns/products/.upsfiles"; sub "U11 .upsfiles is a symlink" "$H/u11" "exists and is not a plain directory" no
ns "$H/u12"; mkdir "$H/u12/ns/products/.upsfiles"; ln -s "$H/dbconfig.real" "$H/u12/ns/products/.upsfiles/dbconfig"; sub "U12 dbconfig is a symlink to the right bytes" "$H/u12" "/dbconfig is not a regular file" no
ns "$H/u13"; rm "$H/u13/cvmfs/ups/v6_0_8/Linux64bit+2.6-2.12/bin/ups"; sub "U13 no ups binary at the pinned path (after the copy)" "$H/u13" "STOP no ups binary" no "" yes
ns "$H/u14"; echo "fdbias_n2|FAILED|7|1" >> "$H/u14/sacct.txt"; sub "U14 the cap counts N2's 7 node-s (7 + 1800 <= 2160)" "$H/u14" "SUBMITTED" yes "" yes
ok "U14 charged line" "$(grep -c 'fdbias_ charged so far 7 node-s' "$H/u14.sub")" 1
ns "$H/u16"; mv "$H/u16/ns/products" "$H/u16/elsewhere"; ln -s "$H/u16/elsewhere" "$H/u16/ns/products"; sub "U16 \$NS/products is a symlink: nothing written" "$H/u16" "is a symlink" no
ok "U16 no .upsfiles in the link's target" "$([ -e "$H/u16/elsewhere/.upsfiles" ] && echo yes || echo no)" no
ns "$H/u17"; echo PREFIXED > "$H/u17/upsmode"; sub "U17 the instance line with a leading space: RESOLVER-REFUSED (the prefix is anchored)" "$H/u17" "OUTCOME RESOLVER-REFUSED: 0 line(s)" no "" yes
ns "$H/u15"; echo "fdbias_n2|FAILED|361|1" >> "$H/u15/sacct.txt"; sub "U15 the cap over all fdbias_ (N2 at 361 node-s): STOP" "$H/u15" "STOP the cap: 361 + 1800 > 2160" no "" no

# ---- the job
jw() { d="$H/j_$1"; world "$d" "$2"; mkdir "$d/ns/products/.upsfiles"; cp "$H/dbconfig.real" "$d/ns/products/.upsfiles/dbconfig"; chmod 444 "$d/ns/products/.upsfiles/dbconfig"; }   # jw <tag> <scenario>
jw PASS PASS; testjob "$d"; job "J1 PASS" "$d" PASS 0 1
ok "J1 binary copied (not a link)" "$([ -f "$d/ns/run-n2c/home/bin/nuwro" ] && [ ! -L "$d/ns/run-n2c/home/bin/nuwro" ] && echo yes || echo no)" yes
ok "J1 data link" "$(readlink "$d/ns/run-n2c/home/data" | sed "s|$H/||")" "j_PASS/$FQ/nuwro/data"
ok "J1 event1.so link" "$(readlink "$d/ns/run-n2c/home/bin/event1.so" | sed "s|$H/||")" "j_PASS/$FQ/bin/event1.so"
ok "J1 compat holds exactly the liblzma link" "$(ls -A "$d/ns/run-n2c/compat" | tr '\n' ' ')|$(readlink "$d/ns/run-n2c/compat/liblzma.so.0" | sed "s|$H/||")" "liblzma.so.0 |j_PASS/container/usr/lib64/liblzma.so.0.0.0"
ok "J1 compat is the LAST LD entry" "$(sed -n 's/^LD_LIBRARY_PATH (with compat, last)=//p' "$d/ns/run-n2c/env.txt" | tr ':' '\n' | tail -n 1 | sed "s|$H/||")" "j_PASS/ns/run-n2c/compat"
ok "J1 liblzma from compat at its pin" "$(grep -c '^  COMPAT liblzma.so.0 readlink .* sha256 [0-9a-f]\{64\} pin [0-9a-f]\{64\}$' "$d/ns/run-n2c/preflight.txt")" 1
ok "J1 libz from /lib64 (compat cannot supply it)" "$(grep '^FOUND libz.so.1 ' "$d/ns/run-n2c/preflight.txt" | sed "s|$H/||g")" "FOUND libz.so.1 <- libCore.so -> j_PASS/lib64/libz.so.1"
ok "J1 shim pin line" "$(grep -c '^  SHIM libssl.so.10 .* sha256 [0-9a-f]\{64\} pin [0-9a-f]\{64\}$' "$d/ns/run-n2c/preflight.txt")" 1
jw SEGV SEGV; testjob "$d"; job "J3 rc 139" "$d" PROF-SEGFAULT 4 1
jw SEGVTXT1 SEGVTXT1; testjob "$d"; job "J3b rc 1 with ROOT's segmentation violation text" "$d" PROF-SEGFAULT 4 1
jw TIMEOUTSEGV TIMEOUTSEGV; testjob "$d"; job "J3c timeout (124) after segmentation text" "$d" PROF-SEGFAULT 4 0
jw SEGVTXT0 SEGVTXT0; testjob "$d"; job "J3d rc 0, 100 entries, segmentation text in the log" "$d" PASS 0 1
ok "J3d NOTE recorded" "$(grep -c '^NOTE rc 0 but 1 segmentation' "$d/ns/run-n2c/rc.txt")" 1
jw TIMEOUT TIMEOUT; testjob "$d"; job "J4 timeout (124)" "$d" TIMEOUT 5 0
jw KILL137 KILL137; testjob "$d"; job "J4b rc 137 after a few seconds (a kill, not the timeout)" "$d" OTHER-FAIL 6 1
jw OTHER OTHER; testjob "$d"; job "J5 rc 2" "$d" OTHER-FAIL 6 1
jw WRONGCOUNT WRONGCOUNT; testjob "$d"; job "J6 rc 0, 99 entries" "$d" OTHER-FAIL 6 1
jw UPSFAIL UPSFAIL; testjob "$d"; job "J7 UPS setup returns 1" "$d" OTHER-FAIL 6 0
jw UPSERREXIT UPSERREXIT; testjob "$d"; job "J7b UPS setup turns on errexit and fails (the shell exits; the EXIT trap declares it)" "$d" OTHER-FAIL 6 0
ok "J7b message" "$(grep -c 'before an outcome was declared' "$d/job.out")" 1
jw UPSNOUNSET UPSNOUNSET; testjob "$d"; job "J7c UPS scripts expand unset variables (nounset must not kill the job)" "$d" PASS 0 1
jw UPSNOLD UPSNOLD; testjob "$d"; job "J7d UPS leaves LD_LIBRARY_PATH empty (no trailing ':' = no cwd entry)" "$d" PREFLIGHT-FAIL 3 0
ok "J7d no EMPTY-LD-ENTRY" "$(grep -c EMPTY-LD-ENTRY "$d/ns/run-n2c/preflight.txt")" 0
jw UPSEMPTYENTRY UPSEMPTYENTRY; testjob "$d"; job "J7e an empty LD_LIBRARY_PATH entry" "$d" PREFLIGHT-FAIL 3 0
ok "J7e reason" "$(grep -c '^EMPTY-LD-ENTRY' "$d/ns/run-n2c/preflight.txt")" 1
jw UPSDARWIN UPSDARWIN; testjob "$d"; job "J7f a Darwin directory on LD_LIBRARY_PATH" "$d" PREFLIGHT-FAIL 3 0
jw pre PASS; rm "$d/lib64/libc.so.6"; testjob "$d"; job "J2 a missing library" "$d" PREFLIGHT-FAIL 3 0
jw pol PASS; echo libxxhash.so.0 >> "$d/$RL/libCore.so.needed"; echo x > "$d/home/.genie_compatlibs/libxxhash.so.0"; testjob "$d"; job "J8 OUT-OF-POLICY from the shim" "$d" PREFLIGHT-FAIL 3 0
jw nelf PASS; echo "ASCII text" > "$d/$RL/libCore.so.kind"; testjob "$d"; job "J13 NON-ELF" "$d" PREFLIGHT-FAIL 3 0
jw arch PASS; echo "ELF 64-bit LSB shared object, ARM aarch64" > "$d/$RL/libCore.so.kind"; testjob "$d"; job "J14 WRONG-ARCH" "$d" PREFLIGHT-FAIL 3 0
jw empty PASS; : > "$d/$FQ/bin/nuwro.needed"; testjob "$d"; job "J15 empty NEEDED" "$d" PREFLIGHT-FAIL 3 0
jw rdf PASS; : > "$d/$RL/libCore.so.readelf-fail"; testjob "$d"; job "J16 readelf fails on a library (its children unknown)" "$d" PREFLIGHT-FAIL 3 0
jw shadow PASS; mkdir -p "$d/shadow"; echo other > "$d/shadow/libssl.so.10"; echo "$d/shadow" > "$d/$RL/libCore.so.rpath"; testjob "$d"; job "J17 RPATH-SHADOW: an RPATH dir holds another libssl.so.10" "$d" PREFLIGHT-FAIL 3 0
ok "J17 reason" "$(grep -c '^RPATH-SHADOW libssl.so.10' "$d/ns/run-n2c/preflight.txt")" 1
jw origin PASS; echo '$ORIGIN' > "$d/$RL/libCore.so.rpath"; testjob "$d"; job "J18 RPATH \$ORIGIN (its own dir; nothing shadowed)" "$d" PASS 0 1
jw rlib PASS; echo '$LIB/x' > "$d/$RL/libCore.so.rpath"; testjob "$d"; job "J19 RPATH with an unhandled token" "$d" PREFLIGHT-FAIL 3 0
jw rtok PASS; echo '/opt/$PLATFORM/lib' > "$d/$RL/libCore.so.rpath"; testjob "$d"; job "J19b an absolute RPATH holding an unexpanded token" "$d" PREFLIGHT-FAIL 3 0
jw rempty PASS; echo '/opt/lib:' > "$d/$RL/libCore.so.rpath"; testjob "$d"; job "J19c an RPATH with an empty field (the cwd to ld.so)" "$d" PREFLIGHT-FAIL 3 0
jw spin PASS; testjob "$d" "libssl.so.10=$(printf '0%.0s' {1..64})"; job "J20 a shim library that is not its pin" "$d" PREFLIGHT-FAIL 3 0
jw sunp PASS; testjob "$d" "libcrypto.so.10=$(printf '0%.0s' {1..64})"; job "J21 a shim library with no pin" "$d" PREFLIGHT-FAIL 3 0
jw nodata PASS; rm -r "$d/$FQ/nuwro/data"; testjob "$d"; job "J22 no data dir" "$d" OTHER-FAIL 6 0
jw tb PASS; testjob "$d"; echo changed > "$d/ns/dl/nuwro17.tar.bz2"; job "J9 tarball not its pin" "$d" OTHER-FAIL 6 0
jw fx PASS; testjob "$d"; echo changed > "$d/flux/flux_mefhc_numu_nuwro.root"; job "J10 flux not its pin" "$d" OTHER-FAIL 6 0
jw sh PASS; testjob "$d"; mv "$d/home/.genie_compatlibs" "$d/home/gone"; job "J11 shim absent" "$d" OTHER-FAIL 6 0
jw re PASS; testjob "$d"; mkdir -p "$d/ns/run-n2c"; echo x > "$d/ns/run-n2c/started"; echo PASS > "$d/ns/run-n2c/outcome.txt"; job "J12 run/ already started (the first outcome is kept)" "$d" PASS 6 0
ok "J12 refused.txt" "$(grep -c refused "$d/ns/run-n2c/refused.txt" 2>/dev/null)" 1
d="$H/j_nodb"; world "$d" PASS; testjob "$d"; job "J23 no dbconfig in the products (N2's failure, reproduced)" "$d" OTHER-FAIL 6 0
ok "J23 ups.err is N2's real text" "$(grep -c 'has no v17_01 version' "$d/ns/run-n2c/ups.err")" 1
# ---- N2c: the compat dir
jw plantz PLANTZ; testjob "$d"; job "J24 a system name (libz.so.1) planted in compat: the job's exact-contents gate refuses" "$d" OTHER-FAIL 6 0
ok "J24 reason" "$(grep -c 'does not hold exactly liblzma.so.0' "$d/job.out")" 1
jw hide HIDEPLANT; testjob "$d"; job "J24b the plant hidden from the gate: compat is LAST, yet ld.so would take libz.so.1 from it before /lib64, so the pre-flight refuses it" "$d" PREFLIGHT-FAIL 3 0
ok "J24b OUT-OF-POLICY names compat" "$(grep '^OUT-OF-POLICY libz.so.1 ' "$d/ns/run-n2c/preflight.txt" | sed "s|$H/||g")" "OUT-OF-POLICY libz.so.1 <- libCore.so -> j_hide/ns/run-n2c/compat/libz.so.1 (compat holds only liblzma.so.0)"
jw lzpin PASS; testjob "$d"; echo changed > "$d/container/usr/lib64/liblzma.so.0.0.0"; job "J25 the container liblzma is not its pin" "$d" OTHER-FAIL 6 0
ok "J25 no compat made" "$([ -e "$d/ns/run-n2c/compat" ] && echo yes || echo no)" no
jw lzgone PASS; testjob "$d"; rm "$d/container/usr/lib64/liblzma.so.0.0.0"; job "J26 the container liblzma absent" "$d" OTHER-FAIL 6 0
jw cpre PASS; testjob "$d"; mkdir -p "$d/ns/run-n2c/compat"; job "J27 compat already exists (mkdir, not -p)" "$d" OTHER-FAIL 6 0
ok "J27 reason" "$(grep -c 'could not make .*compat' "$d/job.out")" 1
jw wl WRONGLINK; testjob "$d"; job "J28 compat's link points at another file: COMPAT-PIN" "$d" PREFLIGHT-FAIL 3 0
ok "J28 reason" "$(grep -c '^COMPAT-PIN liblzma.so.0 ' "$d/ns/run-n2c/preflight.txt")" 1
jw pcre PASS; echo libpcre.so.0 >> "$d/$RL/libCore.so.needed"; echo pcre > "$d/cont/libpcre.so.0.0.1"; ln -s "$d/cont/libpcre.so.0.0.1" "$d/home/.genie_compatlibs/libpcre.so.0"
testjob "$d" "libssl.so.10=$(shasum -a 256 "$d/cont/libssl.so.1.0.1e" | cut -d' ' -f1) libpcre.so.0=$(shasum -a 256 "$d/cont/libpcre.so.0.0.1" | cut -d' ' -f1)"; job "J29 libpcre.so.0 from the shim at its pin" "$d" PASS 0 1
jw pcreun PASS; echo libpcre.so.0 >> "$d/$RL/libCore.so.needed"; echo pcre > "$d/cont/libpcre.so.0.0.1"; ln -s "$d/cont/libpcre.so.0.0.1" "$d/home/.genie_compatlibs/libpcre.so.0"
testjob "$d"; job "J29b the same without its pin (N2b's failure, reproduced)" "$d" PREFLIGHT-FAIL 3 0
echo "== P the real n2c-job.sh carries both pins from their records (derived by command)"
PCRE_REC=$(sed -nE 's/^  SHIM libpcre\.so\.0 readlink [^ ]+ sha256 ([0-9a-f]{64}) pin none$/\1/p' "$P/out-n2b-fetch-20261201/listing.out")
LZ_REC=$(awk '/\/sl6_fnal_python3\/usr\/lib64\/liblzma\.so\.0\.0\.0$/ && /^--- /{f=1; next} f && /^    sha256 /{print $2; exit}' "$P/out-n2cdiag-20261201/listing.out")
ok "P1 libpcre record found" "$(printf '%s' "$PCRE_REC" | grep -cE '^[0-9a-f]{64}$')" 1
ok "P2 liblzma record found" "$(printf '%s' "$LZ_REC" | grep -cE '^[0-9a-f]{64}$')" 1
ok "P3 SHIM_PINS has libpcre.so.0 at the N2b record" "$(grep -c "^SHIM_PINS=.*libpcre.so.0=$PCRE_REC" "$P/n2c-job.sh")" 1
ok "P4 LZMA_PIN is the N2c-diag record" "$(grep -c "^LZMA_PIN=$LZ_REC$" "$P/n2c-job.sh")" 1

# ---- fetch
fe() {  # fe <label> <root> <expected first STOP or 'none'>
  local first; echo "== $1"; (FDBIAS_N2_TEST_ROOT="$2" bash -s < "$P/fetch-remote-n2c.sh" > "$2.fe" 2>&1)
  first=$(grep -E "^STOP" "$2.fe" | head -n 1); ok "stop" "${first:-none}" "$3"
}
d="$H/j_PASS"
echo "4242|fdbias_n2c|RUNNING|0:0|s|e|00:01:00|60|1|nid1" > "$d/sacct.txt"; fe "F1 the job not terminal" "$d" "STOP the job is not terminal: RUNNING"
printf '4242|fdbias_n2c|COMPLETED|0:0|s|e|00:02:00|120|1|nid1\n4243|fdbias_n2c|FAILED|1:0|s|e|00:00:10|10|1|nid2\n' > "$d/sacct.txt"; fe "F2 two fdbias_n2c jobs" "$d" "STOP expected exactly one fdbias_n2c job, found 2"
: > "$d/sacct.txt"; fe "F3 no fdbias_n2c job" "$d" "STOP expected exactly one fdbias_n2c job, found 0"
: > "$d/sacct.fail"; fe "F4 sacct fails" "$d" "STOP sacct failed: sacct: error: fake failure"; rm "$d/sacct.fail"
echo "4242|fdbias_n2c|COMPLETED|0:0|s|e|00:02:00|120|1|nid1" > "$d/sacct.txt"; find "$d" -type f | sort > "$H/fb.txt"; fe "F5 good" "$d" none; find "$d" -type f | sort > "$H/fa.txt"
ok "F5 outcome printed" "$(grep -A1 '^--- outcome.txt sha256' "$d.fe" | tail -n 1)" PASS
ok "F5 files written by fetch" "$(comm -13 "$H/fb.txt" "$H/fa.txt" | grep -v -E '\.fe$' | wc -l | tr -d ' ')" 0
# ---- the generator reproduces the committed bytes
echo "== G1 make_n2c.py on a copy reproduces all five launch files"
mkdir -p "$H/gen/out-n2b-fetch-20261201" "$H/gen/out-n2cdiag-20261201"; cp "$P"/make_n2c.py "$P"/n2b-job.sh "$P"/submit-remote-n2b.template.sh "$P"/submit-remote-n2b.sh "$P"/fetch-remote-n2b.sh "$P"/connect-n2b-submit.sh "$P"/connect-n2b-fetch.sh "$H/gen/"
cp "$P/out-n2b-fetch-20261201/listing.out" "$H/gen/out-n2b-fetch-20261201/"; cp "$P/out-n2cdiag-20261201/listing.out" "$H/gen/out-n2cdiag-20261201/"
(cd "$H/gen" && python3 -I -B make_n2c.py > /dev/null 2>&1); ok "G1 make rc" "$?" 0
for f in n2c-job.sh submit-remote-n2c.sh fetch-remote-n2c.sh connect-n2c-submit.sh connect-n2c-fetch.sh; do ok "G1 $f" "$(cmp -s "$H/gen/$f" "$P/$f" && echo same || echo differs)" same; done
echo "HARNESS cases $CASES fails $FAILS"
[ "$FAILS" = 0 ]
