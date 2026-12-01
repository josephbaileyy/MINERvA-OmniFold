#!/bin/bash
# N1c's local harness: fake CVMFS, system-lib, shim and namespace trees; stub readelf/file read per-file sidecars
# (<file>.needed, <file>.kind); the shim entries are real symlinks to a fake container. Nothing is contacted.
# Usage: harness-n1c.sh <empty work dir>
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
f=${@: -1}; r=$(readlink -f "$f" 2>/dev/null || echo "$f")
for g in "$f" "$r"; do [ -f "$g.needed" ] && { while read -r n; do [ -n "$n" ] && echo " 0x1 (NEEDED) Shared library: [$n]"; done < "$g.needed"; break; }; done
exit 0
EOF
cat > "$H/bin/file" <<'EOF'
#!/bin/bash
f=${@: -1}; r=$(readlink -f "$f" 2>/dev/null || echo "$f"); k="ELF 64-bit LSB shared object, x86-64, version 1 (SYSV)"
for g in "$f" "$r"; do [ -f "$g.kind" ] && { k=$(cat "$g.kind"); break; }; done; echo "$f: $k"
EOF
printf '#!/bin/bash\nshasum -a 256 "$@"\n' > "$H/bin/sha256sum"
printf '#!/bin/bash\nshift; exec "$@"\n' > "$H/bin/timeout"
chmod +x "$H/bin/"*
export PATH="$H/bin:$PATH"
R1="cvmfs/root/v6_06_08/Linux64bit+3.10-2.17-e10-nu-prof/lib"; GC="cvmfs/gcc/v4_9_3a/Linux64bit+3.10-2.17/lib64"
BINREL="ns/products/nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof/bin/nuwro"; CONT="container/usr/lib64"
world() {  # world <root>: the binary needs libCore (root) and libc; libCore needs libssl.so.10 and libcrypto.so.10 (shim)
  local W=$1; mkdir -p "$W/$R1" "$W/$GC" "$W/lib64" "$W/usr/lib64" "$W/$(dirname "$BINREL")" "$W/home/.genie_compatlibs" "$W/$CONT"
  printf '#!/bin/sh\ntouch "%s/EXECUTED"\n' "$H" > "$W/$BINREL"; printf 'libCore.so\nlibc.so.6\n' > "$W/$BINREL.needed"
  echo x > "$W/$R1/libCore.so"; printf 'libssl.so.10\nlibcrypto.so.10\n' > "$W/$R1/libCore.so.needed"
  echo ssl > "$W/$CONT/libssl.so.1.0.1e"; echo crypto > "$W/$CONT/libcrypto.so.1.0.1e"; printf 'libcrypto.so.10\nlibc.so.6\n' > "$W/$CONT/libssl.so.1.0.1e.needed"
  ln -s "$W/$CONT/libssl.so.1.0.1e" "$W/home/.genie_compatlibs/libssl.so.10"; ln -s "$W/$CONT/libcrypto.so.1.0.1e" "$W/home/.genie_compatlibs/libcrypto.so.10"
  echo x > "$W/lib64/libc.so.6"
}
run() {  # run <label> <root>
  echo "== $1"; (FDBIAS_N1C_TEST_ROOT="$2" bash -s < "$P/n1c-remote.sh" > "$2.out" 2>&1; echo "rc=$?")
  grep -E "^(FOUND|MISSING|NON-ELF|WRONG-ARCH|OUT-OF-POLICY|STOP|VERDICT|closure names)|^  SHIM" "$2.out" | sed "s|$H/||g"
}
RS=$(shasum -a 256 "$P/n1c-remote.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) n1c-remote $RS connect-n1c $(shasum -a 256 "$P/connect-n1c.sh" | cut -d' ' -f1)"
echo "== C1 connect: wrong GO sha"; bash "$P/connect-n1c.sh" deadbeef "$H/c1" 2>&1; echo "rc=$? ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/c2"; echo "== C2 connect: output exists"; bash "$P/connect-n1c.sh" "$RS" "$H/c2" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]} ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/cp"; cp "$P/connect-n1c.sh" "$P/n1c-remote.sh" "$H/cp/"; echo "# x" >> "$H/cp/n1c-remote.sh"; R2=$(shasum -a 256 "$H/cp/n1c-remote.sh" | cut -d' ' -f1)
echo "== C3 connect: changed remote copy, GO naming it"; bash "$H/cp/connect-n1c.sh" "$R2" "$H/c3" 2>&1; echo "rc=$? ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C4 connect: good"; bash "$P/connect-n1c.sh" "$RS" "$H/c4" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]}"; cmp -s "$H/ssh.stdin" "$P/n1c-remote.sh" && echo "stdin == n1c-remote.sh"
world "$H/t1"; run "T1 shim present (libssl, libcrypto via the shim; parents printed): PASS expected" "$H/t1"
world "$H/t2"; mv "$H/t2/home/.genie_compatlibs" "$H/t2/home/moved-away"; run "T2 shim directory absent: FAIL MISSING expected" "$H/t2"
world "$H/t3"; echo libxxhash.so.0 >> "$H/t3/$R1/libCore.so.needed"; echo x > "$H/t3/home/.genie_compatlibs/libxxhash.so.0"; run "T3 a non-whitelisted name resolving from the shim (libxxhash.so.0): FAIL OUT-OF-POLICY expected" "$H/t3"
world "$H/t4"; echo libmissing.so.1 >> "$H/t4/$CONT/libssl.so.1.0.1e.needed"; run "T4 a shim library that NEEDs a missing library: FAIL expected" "$H/t4"
world "$H/t5"; echo "Mach-O 64-bit dynamically linked shared library x86_64" > "$H/t5/$CONT/libcrypto.so.1.0.1e.kind"; run "T5 a non-ELF shim target: FAIL expected" "$H/t5"
world "$H/t6"; mkdir -p "$H/t6/cvmfs/root/v6_06_08/Darwin64bit+15-e10-nu-debug/lib"; mv "$H/t6/$R1/libCore.so" "$H/t6/cvmfs/root/v6_06_08/Darwin64bit+15-e10-nu-debug/lib/"; run "T6 Darwin-first trap kept from N1b: FAIL expected" "$H/t6"
world "$H/t7"; : > "$H/t7/$BINREL.needed"; run "T7 empty NEEDED: FAIL expected" "$H/t7"
mkdir -p "$H/t8"; run "T8 namespace absent: STOP rc 9 expected" "$H/t8"
echo "binary executed in any case: $([ -e "$H/EXECUTED" ] && echo YES || echo no)"
echo "files written into the test trees by the script: $(find "$H"/t[1-8] -newer "$H/t8.out" -type f 2>/dev/null | wc -l | tr -d ' ')"
