#!/bin/bash
# N2's local harness. Nothing is contacted. Stub ssh, squeue, sacct, sbatch, UPS `setup`, root, readelf, file, timeout;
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
printf '#!/bin/bash\n[ "$1" = "-c" ] && shift 2; wc -c < "$1" | tr -d " "\n' > "$H/bin/stat"
chmod +x "$H/bin/"*
export PATH="$H/bin:$PATH" USER=tester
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
  echo x > "$W/$RL/libCore.so"; printf 'libssl.so.10\n' > "$W/$RL/libCore.so.needed"; echo x > "$W/lib64/libc.so.6"
  echo ssl > "$W/cont/libssl.so.1.0.1e"; ln -s "$W/cont/libssl.so.1.0.1e" "$W/home/.genie_compatlibs/libssl.so.10"
  cat > "$W/cvmfs/setup" <<UPS
sc=\$(cat "$W/scenario")
[ "\$sc" = UPSNOUNSET ] && : "\$UNSET_AT_SOURCE_TIME"
setup() { [ "\$*" = "-H Linux64bit+2.6-2.12 nuwro v17_01 -q e10:prof" ] || return 7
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
  sed -E "s/^TB_PIN=[0-9a-f]{64}$/TB_PIN=$tp/; s/^FLUX_PIN=[0-9a-f]{64}$/FLUX_PIN=$fp/; s/^SHIM_PINS=.*$/SHIM_PINS=\"$sp\"/" "$P/n2-job.sh" > "$W/job.sh"
  cmp -s "$P/n2-job.sh" "$W/job.sh" && { echo "  FAIL testjob: no pin substituted"; FAILS=$((FAILS + 1)); }
}
job() {  # job <label> <root> <expected outcome> <expected exit> <expected executions>
  local W=$2 ex out n newp; echo "== $1"; mkdir -p "$W/ns/run"; find "$W" -type f -o -type l | sort > "$W/before.txt"
  (cd "$W" && FDBIAS_N2_TEST_ROOT="$W" FDBIAS_N2_TEST_BIN="$H/bin" bash "$W/job.sh" > "$W/job.out" 2>&1; echo $? > "$W/exit")
  grep -E "^OUTCOME|^PREFLIGHT (PASS|FAIL)|^NOTE" "$W/job.out" | sed "s|$H/||g" | sed 's/^/  /'
  ex=$(cat "$W/exit"); out=$(cat "$W/ns/run/outcome.txt" 2>/dev/null); n=$(grep -c run "$W/EXECUTIONS" 2>/dev/null); n=${n:-0}
  find "$W" -type f -o -type l | sort > "$W/after.txt"
  newp=$(comm -13 "$W/before.txt" "$W/after.txt" | grep -v "^$W/ns/run/" | grep -v -E "^$W/(job.out|after.txt|before.txt|EXECUTIONS|exit)$" | sed "s|$H/||g" | tr '\n' ' ')
  ok "outcome.txt" "$out" "$3"; ok "exit" "$ex" "$4"; ok "executions" "$n" "$5"; ok "new paths outside run/" "$newp" ""
}
RS=$(shasum -a 256 "$P/submit-remote.sh" | cut -d' ' -f1); RF=$(shasum -a 256 "$P/fetch-remote.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) n2-job $(shasum -a 256 "$P/n2-job.sh" | cut -d' ' -f1) submit-remote $RS fetch-remote $RF"
echo "connect-n2-submit $(shasum -a 256 "$P/connect-n2-submit.sh" | cut -d' ' -f1) connect-n2-fetch $(shasum -a 256 "$P/connect-n2-fetch.sh" | cut -d' ' -f1)"

# ---- connects
for k in submit fetch; do
  R=$([ $k = submit ] && echo "$RS" || echo "$RF")
  rm -f "$H/ssh.argv" "$H/ssh.stdin"; echo "== C-$k-1 wrong GO sha"
  bash "$P/connect-n2-$k.sh" deadbeef "$H/c1$k" > /dev/null 2>&1; ok "rc" "$?" 3; ok "ssh called" "$([ -e "$H/ssh.argv" ] && echo yes || echo no)" no
  mkdir "$H/c2$k"; echo "== C-$k-2 output dir exists"
  bash "$P/connect-n2-$k.sh" "$R" "$H/c2$k" > /dev/null 2>&1; ok "rc" "$?" 3; ok "ssh called" "$([ -e "$H/ssh.argv" ] && echo yes || echo no)" no
  mkdir "$H/cp$k"; cp "$P/connect-n2-$k.sh" "$P/$k-remote.sh" "$H/cp$k/"; echo "# x" >> "$H/cp$k/$k-remote.sh"; R2=$(shasum -a 256 "$H/cp$k/$k-remote.sh" | cut -d' ' -f1)
  echo "== C-$k-3 a changed remote copy, GO naming it (BOUND differs)"
  bash "$H/cp$k/connect-n2-$k.sh" "$R2" "$H/c3$k" > /dev/null 2>&1; ok "rc" "$?" 3; ok "ssh called" "$([ -e "$H/ssh.argv" ] && echo yes || echo no)" no
  echo "== C-$k-4 good"
  bash "$P/connect-n2-$k.sh" "$R" "$H/g$k" > /dev/null 2>&1; ok "rc" "$?" 0
  ok "stdin == $k-remote.sh" "$(cmp -s "$H/ssh.stdin" "$P/$k-remote.sh" && echo yes || echo no)" yes
done

# ---- submit
sub() {  # sub <label> <root> <expected first line prefix> <run/ expected: yes|no> [script]
  local s=${5:-$P/submit-remote.sh} first; echo "== $1"
  (FDBIAS_N2_TEST_ROOT="$2" bash -s < "$s" > "$2.sub" 2>&1)
  first=$(grep -E "^(STOP|SUBMITTED)" "$2.sub" | head -n 1 | sed "s|$H/||g"); echo "  $first"
  ok "result" "$(printf '%s' "$first" | grep -qF -- "$3" && echo match || echo "no match")" match
  ok "run/ exists" "$([ -e "$2/ns/run" ] && echo yes || echo no)" "$4"
}
LIVE="other_job|COMPLETED|100|1"
mkdir -p "$H/s1"; sub "S1 namespace absent" "$H/s1" "STOP N1's namespace is absent" no
world "$H/s2" PASS; mkdir "$H/s2/ns/run"; sub "S2 run/ exists" "$H/s2" "exists (N2 is single-use)" yes
world "$H/s3" PASS; echo "fdbias_n2 PENDING" > "$H/s3/squeue.txt"; sub "S3 an fdbias_ job pending" "$H/s3" "STOP an fdbias_ job is pending" no
world "$H/s4" PASS; printf '%s\nfdbias_old|COMPLETED|720|1\n' "$LIVE" > "$H/s4/sacct.txt"; sub "S4 cap: 0.2 charged + 0.5 > 0.6" "$H/s4" "STOP the cap" no
world "$H/s4b" PASS; printf '%s\nfdbias_old|COMPLETED|361|1\n' "$LIVE" > "$H/s4b/sacct.txt"; sub "S4b cap, exact: 361 + 1800 > 2160 node-s (0.1003 node-h rounds to 0.100)" "$H/s4b" "STOP the cap" no
world "$H/s5" PASS; printf '%s\nfdbias_old|COMPLETED|180|1\n' "$LIVE" > "$H/s5/sacct.txt"; sub "S5 good (0.05 charged)" "$H/s5" "SUBMITTED fdbias_n2 job 4242" yes
ok "S5 job script in run/ == n2-job.sh" "$(cmp -s "$H/s5/ns/run/n2-job.sh" "$P/n2-job.sh" && echo yes || echo no)" yes
ok "S5 sbatch argv" "$(sed "s|$H/||g" "$H/s5/sbatch.argv" 2>/dev/null)" "--parsable -o s5/ns/run/slurm-%j.out -e s5/ns/run/slurm-%j.out s5/ns/run/n2-job.sh"
world "$H/s5b" PASS; printf '%s\nfdbias_old|COMPLETED|360|1\n' "$LIVE" > "$H/s5b/sacct.txt"; sub "S5b boundary: 0.1 charged + 0.5 = 0.6" "$H/s5b" "SUBMITTED" yes
world "$H/s6" PASS; : > "$H/s6/squeue.fail"; sub "S6 squeue fails" "$H/s6" "STOP squeue failed" no
world "$H/s7" PASS; : > "$H/s7/sacct.fail"; sub "S7 sacct fails" "$H/s7" "STOP sacct failed" no
world "$H/s8" PASS; sub "S8 sacct answers nothing (exit 0, no rows)" "$H/s8" "STOP sacct returned no rows" no
world "$H/s9" PASS; printf '%s\nfdbias_old|COMPLETED|Unknown|1\n' "$LIVE" > "$H/s9/sacct.txt"; sub "S9 a malformed fdbias_ row" "$H/s9" "STOP a malformed fdbias_ sacct row" no
world "$H/s10" PASS; echo "$LIVE" > "$H/s10/sacct.txt"; : > "$H/s10/sbatch.fail"; sub "S10 sbatch fails (run/ stays, as declared)" "$H/s10" "STOP sbatch failed" yes
world "$H/s11" PASS; echo "$LIVE" > "$H/s11/sacct.txt"; sed 's/^random_seed = 1$/random_seed = 2/' "$P/submit-remote.sh" > "$H/s11.sh"
ok "S11 tamper applied" "$(cmp -s "$H/s11.sh" "$P/submit-remote.sh" && echo no || echo yes)" yes
sub "S11 the embedded job changed (not its pin)" "$H/s11" "STOP the embedded job script is not its pin" no "$H/s11.sh"

# ---- the job
jw() { d="$H/j_$1"; world "$d" "$2"; }   # jw <tag> <scenario>
jw PASS PASS; testjob "$d"; job "J1 PASS" "$d" PASS 0 1
ok "J1 binary copied (not a link)" "$([ -f "$d/ns/run/home/bin/nuwro" ] && [ ! -L "$d/ns/run/home/bin/nuwro" ] && echo yes || echo no)" yes
ok "J1 data link" "$(readlink "$d/ns/run/home/data" | sed "s|$H/||")" "j_PASS/$FQ/nuwro/data"
ok "J1 event1.so link" "$(readlink "$d/ns/run/home/bin/event1.so" | sed "s|$H/||")" "j_PASS/$FQ/bin/event1.so"
ok "J1 shim pin line" "$(grep -c '^  SHIM libssl.so.10 .* sha256 [0-9a-f]\{64\} pin [0-9a-f]\{64\}$' "$d/ns/run/preflight.txt")" 1
jw SEGV SEGV; testjob "$d"; job "J3 rc 139" "$d" PROF-SEGFAULT 4 1
jw SEGVTXT1 SEGVTXT1; testjob "$d"; job "J3b rc 1 with ROOT's segmentation violation text" "$d" PROF-SEGFAULT 4 1
jw TIMEOUTSEGV TIMEOUTSEGV; testjob "$d"; job "J3c timeout (124) after segmentation text" "$d" PROF-SEGFAULT 4 0
jw SEGVTXT0 SEGVTXT0; testjob "$d"; job "J3d rc 0, 100 entries, segmentation text in the log" "$d" PASS 0 1
ok "J3d NOTE recorded" "$(grep -c '^NOTE rc 0 but 1 segmentation' "$d/ns/run/rc.txt")" 1
jw TIMEOUT TIMEOUT; testjob "$d"; job "J4 timeout (124)" "$d" TIMEOUT 5 0
jw KILL137 KILL137; testjob "$d"; job "J4b rc 137 after a few seconds (a kill, not the timeout)" "$d" OTHER-FAIL 6 1
jw OTHER OTHER; testjob "$d"; job "J5 rc 2" "$d" OTHER-FAIL 6 1
jw WRONGCOUNT WRONGCOUNT; testjob "$d"; job "J6 rc 0, 99 entries" "$d" OTHER-FAIL 6 1
jw UPSFAIL UPSFAIL; testjob "$d"; job "J7 UPS setup returns 1" "$d" OTHER-FAIL 6 0
jw UPSERREXIT UPSERREXIT; testjob "$d"; job "J7b UPS setup turns on errexit and fails (the shell exits; the EXIT trap declares it)" "$d" OTHER-FAIL 6 0
ok "J7b message" "$(grep -c 'before an outcome was declared' "$d/job.out")" 1
jw UPSNOUNSET UPSNOUNSET; testjob "$d"; job "J7c UPS scripts expand unset variables (nounset must not kill the job)" "$d" PASS 0 1
jw UPSNOLD UPSNOLD; testjob "$d"; job "J7d UPS leaves LD_LIBRARY_PATH empty (no trailing ':' = no cwd entry)" "$d" PREFLIGHT-FAIL 3 0
ok "J7d no EMPTY-LD-ENTRY" "$(grep -c EMPTY-LD-ENTRY "$d/ns/run/preflight.txt")" 0
jw UPSEMPTYENTRY UPSEMPTYENTRY; testjob "$d"; job "J7e an empty LD_LIBRARY_PATH entry" "$d" PREFLIGHT-FAIL 3 0
ok "J7e reason" "$(grep -c '^EMPTY-LD-ENTRY' "$d/ns/run/preflight.txt")" 1
jw UPSDARWIN UPSDARWIN; testjob "$d"; job "J7f a Darwin directory on LD_LIBRARY_PATH" "$d" PREFLIGHT-FAIL 3 0
jw pre PASS; rm "$d/lib64/libc.so.6"; testjob "$d"; job "J2 a missing library" "$d" PREFLIGHT-FAIL 3 0
jw pol PASS; echo libxxhash.so.0 >> "$d/$RL/libCore.so.needed"; echo x > "$d/home/.genie_compatlibs/libxxhash.so.0"; testjob "$d"; job "J8 OUT-OF-POLICY from the shim" "$d" PREFLIGHT-FAIL 3 0
jw nelf PASS; echo "ASCII text" > "$d/$RL/libCore.so.kind"; testjob "$d"; job "J13 NON-ELF" "$d" PREFLIGHT-FAIL 3 0
jw arch PASS; echo "ELF 64-bit LSB shared object, ARM aarch64" > "$d/$RL/libCore.so.kind"; testjob "$d"; job "J14 WRONG-ARCH" "$d" PREFLIGHT-FAIL 3 0
jw empty PASS; : > "$d/$FQ/bin/nuwro.needed"; testjob "$d"; job "J15 empty NEEDED" "$d" PREFLIGHT-FAIL 3 0
jw rdf PASS; : > "$d/$RL/libCore.so.readelf-fail"; testjob "$d"; job "J16 readelf fails on a library (its children unknown)" "$d" PREFLIGHT-FAIL 3 0
jw shadow PASS; mkdir -p "$d/shadow"; echo other > "$d/shadow/libssl.so.10"; echo "$d/shadow" > "$d/$RL/libCore.so.rpath"; testjob "$d"; job "J17 RPATH-SHADOW: an RPATH dir holds another libssl.so.10" "$d" PREFLIGHT-FAIL 3 0
ok "J17 reason" "$(grep -c '^RPATH-SHADOW libssl.so.10' "$d/ns/run/preflight.txt")" 1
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
jw re PASS; testjob "$d"; mkdir -p "$d/ns/run"; echo x > "$d/ns/run/started"; echo PASS > "$d/ns/run/outcome.txt"; job "J12 run/ already started (the first outcome is kept)" "$d" PASS 6 0
ok "J12 refused.txt" "$(grep -c refused "$d/ns/run/refused.txt" 2>/dev/null)" 1

# ---- fetch
fe() {  # fe <label> <root> <expected first STOP or 'none'>
  local first; echo "== $1"; (FDBIAS_N2_TEST_ROOT="$2" bash -s < "$P/fetch-remote.sh" > "$2.fe" 2>&1)
  first=$(grep -E "^STOP" "$2.fe" | head -n 1); ok "stop" "${first:-none}" "$3"
}
d="$H/j_PASS"
echo "4242|fdbias_n2|RUNNING|0:0|s|e|00:01:00|60|1|nid1" > "$d/sacct.txt"; fe "F1 the job not terminal" "$d" "STOP the job is not terminal: RUNNING"
printf '4242|fdbias_n2|COMPLETED|0:0|s|e|00:02:00|120|1|nid1\n4243|fdbias_n2|FAILED|1:0|s|e|00:00:10|10|1|nid2\n' > "$d/sacct.txt"; fe "F2 two fdbias_n2 jobs" "$d" "STOP expected exactly one fdbias_n2 job, found 2"
: > "$d/sacct.txt"; fe "F3 no fdbias_n2 job" "$d" "STOP expected exactly one fdbias_n2 job, found 0"
: > "$d/sacct.fail"; fe "F4 sacct fails" "$d" "STOP sacct failed: sacct: error: fake failure"; rm "$d/sacct.fail"
echo "4242|fdbias_n2|COMPLETED|0:0|s|e|00:02:00|120|1|nid1" > "$d/sacct.txt"; find "$d" -type f | sort > "$H/fb.txt"; fe "F5 good" "$d" none; find "$d" -type f | sort > "$H/fa.txt"
ok "F5 outcome printed" "$(grep -A1 '^--- outcome.txt sha256' "$d.fe" | tail -n 1)" PASS
ok "F5 files written by fetch" "$(comm -13 "$H/fb.txt" "$H/fa.txt" | grep -v -E '\.fe$' | wc -l | tr -d ' ')" 0
echo "HARNESS cases $CASES fails $FAILS"
[ "$FAILS" = 0 ]
