#!/bin/bash
# N1b's local harness: fake CVMFS, system-lib and namespace trees; stub readelf and file read per-file sidecars
# (<file>.needed, <file>.rpath, <file>.kind). Nothing is contacted. Usage: harness-n1b.sh <empty work dir>
set -u
P="$(cd "$(dirname "$0")" && pwd)"
H=${1:?work dir}; [ -d "$H" ] && [ -z "$(ls -A "$H")" ] || { echo "need an empty dir"; exit 2; }
mkdir -p "$H/bin"
cat > "$H/bin/ssh" <<EOF
#!/bin/bash
echo "ARGV \$*" > "$H/ssh.argv"; cat > "$H/ssh.stdin"; echo "fake listing"; exit 0
EOF
cat > "$H/bin/readelf" <<'EOF'
#!/bin/bash
f=${@: -1}
[ -f "$f.rpath" ] && echo " 0x000000000000000f (RPATH)              Library rpath: [$(cat "$f.rpath")]"
[ -f "$f.needed" ] && while read -r n; do [ -n "$n" ] && echo " 0x0000000000000001 (NEEDED)             Shared library: [$n]"; done < "$f.needed"
exit 0
EOF
cat > "$H/bin/file" <<'EOF'
#!/bin/bash
f=${@: -1}; k="ELF 64-bit LSB shared object, x86-64, version 1 (SYSV), dynamically linked"
[ -f "$f.kind" ] && k=$(cat "$f.kind"); echo "$f: $k"
EOF
printf '#!/bin/bash\nshift; exec "$@"\n' > "$H/bin/timeout"
chmod +x "$H/bin/"*
export PATH="$H/bin:$PATH"
R1="cvmfs/root/v6_06_08/Linux64bit+3.10-2.17-e10-nu-prof/lib"; R1D="cvmfs/root/v6_06_08/Darwin64bit+15-e10-nu-debug/lib"
R1G="cvmfs/root/v6_06_08/Linux64bit+3.10-2.17-e10-nu-debug/lib"; PY="cvmfs/pythia/v6_4_28e/Linux64bit+2.6-2.12-gcc493a-prof/lib"
GC="cvmfs/gcc/v4_9_3a/Linux64bit+3.10-2.17/lib64"; BINREL="ns/products/nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof/bin/nuwro"
world() {  # world <root>: a good chain; the binary needs libCore (root), libPythia6 (pythia) and libc (system)
  local W=$1; mkdir -p "$W/$R1" "$W/$PY" "$W/$GC" "$W/lib64" "$W/usr/lib64" "$W/$(dirname "$BINREL")"
  printf '#!/bin/sh\ntouch "%s/EXECUTED"\n' "$H" > "$W/$BINREL"; chmod +x "$W/$BINREL"
  printf 'libCore.so\nlibPythia6.so\nlibc.so.6\n' > "$W/$BINREL.needed"; echo "/nonexistent/lib:$W/$R1" > "$W/$BINREL.rpath"
  echo x > "$W/$R1/libCore.so"; printf 'libstdc++.so.6\nlibm.so.6\n' > "$W/$R1/libCore.so.needed"
  echo x > "$W/$PY/libPythia6.so"; echo x > "$W/$GC/libstdc++.so.6"; printf 'libgcc_s.so.1\n' > "$W/$GC/libstdc++.so.6.needed"
  echo x > "$W/$GC/libgcc_s.so.1"; echo x > "$W/lib64/libc.so.6"; echo x > "$W/lib64/libm.so.6"
}
run() {  # run <label> <root>
  echo "== $1"; (FDBIAS_N1B_TEST_ROOT="$2" bash -s < "$P/n1b-remote.sh" > "$2.out" 2>&1; echo "rc=$?")
  grep -E "^(FOUND|MISSING|NON-ELF|WRONG-ARCH|STOP|VERDICT|closure names|rpath |no RPATH)" "$2.out" | sed "s|$H/||g"
}
RS=$(shasum -a 256 "$P/n1b-remote.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) n1b-remote $RS connect-n1b $(shasum -a 256 "$P/connect-n1b.sh" | cut -d' ' -f1)"
echo "== C1 connect: wrong GO sha"; bash "$P/connect-n1b.sh" deadbeef "$H/c1" 2>&1; echo "rc=$? ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/c2"; echo "== C2 connect: output exists"; bash "$P/connect-n1b.sh" "$RS" "$H/c2" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]} ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/cp"; cp "$P/connect-n1b.sh" "$P/n1b-remote.sh" "$H/cp/"; echo "# x" >> "$H/cp/n1b-remote.sh"; R2=$(shasum -a 256 "$H/cp/n1b-remote.sh" | cut -d' ' -f1)
echo "== C3 connect: changed remote copy, GO naming it"; bash "$H/cp/connect-n1b.sh" "$R2" "$H/c3" 2>&1; echo "rc=$? ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C4 connect: good"; bash "$P/connect-n1b.sh" "$RS" "$H/c4" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]}"; cmp -s "$H/ssh.stdin" "$P/n1b-remote.sh" && echo "stdin == n1b-remote.sh"
world "$H/t1"; run "T1 good chain (transitive: libCore -> libstdc++ -> libgcc_s): PASS expected; RPATH reported" "$H/t1"
world "$H/t2"; mkdir -p "$H/t2/$R1D"; mv "$H/t2/$R1/libCore.so" "$H/t2/$R1D/"; run "T2 Darwin-first trap (libCore only in Darwin): FAIL expected" "$H/t2"
world "$H/t3"; mkdir -p "$H/t3/$R1G"; mv "$H/t3/$R1/libCore.so" "$H/t3/$R1G/"; run "T3 debug-only trap (libCore only in Linux e10-nu-debug): FAIL expected" "$H/t3"
world "$H/t4"; : > "$H/t4/$BINREL.needed"; run "T4 empty NEEDED: FAIL expected (not vacuous)" "$H/t4"
world "$H/t5"; echo libZ.so >> "$H/t5/$R1/libCore.so.needed"; run "T5 transitive missing (libCore needs libZ): FAIL expected" "$H/t5"
world "$H/t6"; echo "Mach-O 64-bit dynamically linked shared library x86_64" > "$H/t6/$R1/libCore.so.kind"; run "T6 non-ELF hit: FAIL expected" "$H/t6"
world "$H/t7"; echo "ELF 64-bit LSB shared object, ARM aarch64" > "$H/t7/$PY/libPythia6.so.kind"; run "T7 wrong arch: FAIL expected" "$H/t7"
mkdir -p "$H/t8"; run "T8 namespace absent: STOP rc 9 expected" "$H/t8"
echo "binary executed in any case: $([ -e "$H/EXECUTED" ] && echo YES || echo no)"
echo "files written into the test trees by the script: $(find "$H"/t[1-8] -newer "$H/t8.out" -type f 2>/dev/null | wc -l | tr -d ' ')"
