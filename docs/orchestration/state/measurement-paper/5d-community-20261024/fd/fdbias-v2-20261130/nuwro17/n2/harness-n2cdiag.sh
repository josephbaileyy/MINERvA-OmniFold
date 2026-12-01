#!/bin/bash
# N2c-diag's local harness: fake container, CVMFS, system and shim trees; stub readelf/file read per-file sidecars
# (<file>.needed, <file>.kind, <file>.readelf-fail); stub ssh, sha256sum, timeout. Every check states its expected value;
# rc 0 only if all pass (FAILS counter). Nothing is contacted, and no library is executed.
# Usage: harness-n2cdiag.sh <empty work dir>
set -u
P="$(cd "$(dirname "$0")" && pwd)"
H=${1:?work dir}; [ -d "$H" ] && [ -z "$(ls -A "$H")" ] || { echo "need an empty dir"; exit 2; }
FAILS=0; CHECKS=0
check() { CHECKS=$((CHECKS + 1)); if [ "$2" = "$3" ]; then echo "  ok   $1: $3"; else echo "  FAIL $1: expected '$2' got '$3'"; FAILS=$((FAILS + 1)); fi; }
has() { grep -qF -- "$2" "$1" && echo yes || echo no; }
mkdir -p "$H/bin"
cat > "$H/bin/ssh" <<S
#!/bin/bash
echo "ARGV \$*" > "$H/ssh.argv"; cat > "$H/ssh.stdin"; echo "fake listing"; exit 0
S
cat > "$H/bin/readelf" <<'S'
#!/bin/bash
f=${@: -1}; r=$(readlink -f "$f" 2>/dev/null || echo "$f")
for g in "$f" "$r"; do
  [ -f "$g.readelf-fail" ] && { echo "readelf: Error: fake" >&2; exit 1; }
  [ -f "$g.needed" ] && { while read -r n; do [ -n "$n" ] && echo " 0x0000000000000001 (NEEDED)             Shared library: [$n]"; done < "$g.needed"; exit 0; }
done; exit 0
S
cat > "$H/bin/file" <<'S'
#!/bin/bash
f=${@: -1}; r=$(readlink -f "$f" 2>/dev/null || echo "$f"); k="ELF 64-bit LSB shared object, x86-64"
[ -f "$r.kind" ] && k=$(cat "$r.kind"); echo "$f: $k"
S
printf '#!/bin/bash\nshasum -a 256 "$@"\n' > "$H/bin/sha256sum"
printf '#!/bin/bash\nshift; exec "$@"\n' > "$H/bin/timeout"
chmod +x "$H/bin/"*
export PATH="$H/bin:$PATH"
world() {  # world <root>: the SL6 container has libpcre.so.0 (lib64) and liblzma.so.0 (usr/lib64), plus libc.so.6 and libz.so.1
  local W=$1 RA=cvmfs/root/v6_06_08/Linux64bit+2.6-2.12-e10-nu-prof/lib RB=cvmfs/root/v6_06_08/Linux64bit+3.10-2.17-e10-nu-prof/lib
  mkdir -p "$W/container/lib64" "$W/container/usr/lib64" "$W/lib64" "$W/usr/lib64" "$W/$RA" "$W/$RB" "$W/home/.genie_compatlibs"
  echo pcre > "$W/container/lib64/libpcre.so.0.0.1"; ln -s libpcre.so.0.0.1 "$W/container/lib64/libpcre.so.0"; printf 'libc.so.6\nlibpthread.so.0\n' > "$W/container/lib64/libpcre.so.0.0.1.needed"
  echo lzma > "$W/container/usr/lib64/liblzma.so.0.0.0"; ln -s liblzma.so.0.0.0 "$W/container/usr/lib64/liblzma.so.0"; printf 'libpthread.so.0\nlibc.so.6\n' > "$W/container/usr/lib64/liblzma.so.0.0.0.needed"
  echo c6 > "$W/container/lib64/libc.so.6"; echo z6 > "$W/container/lib64/libz.so.1"
  echo lzma5 > "$W/usr/lib64/liblzma.so.5"
  echo core6 > "$W/$RA/libCore.so"; printf 'libpcre.so.0\nliblzma.so.0\nlibz.so.1\n' > "$W/$RA/libCore.so.needed"
  echo core7 > "$W/$RB/libCore.so"; printf 'libpcre.so.1\nliblzma.so.5\nlibz.so.1\n' > "$W/$RB/libCore.so.needed"
  ln -s "$W/container/usr/lib64/libssl.so.10" "$W/home/.genie_compatlibs/libssl.so.10"; ln -s "$W/container/lib64/libpcre.so.0" "$W/home/.genie_compatlibs/libpcre.so.0"
}
run() {  # run <root>: prints the rc; <root>.writes = entries the script created or changed in <root>
  touch "$1.pre"; (FDBIAS_N2CDIAG_TEST_ROOT="$1" bash -s < "$P/n2cdiag-remote.sh" > "$1.out" 2>&1; echo $?)
  find "$1" -newer "$1.pre" 2>/dev/null | wc -l | tr -d ' ' > "$1.writes"
}
RS=$(shasum -a 256 "$P/n2cdiag-remote.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) n2cdiag-remote $RS connect-n2cdiag $(shasum -a 256 "$P/connect-n2cdiag.sh" | cut -d' ' -f1)"
echo "== C1 connect: wrong GO sha -> rc 3, no ssh"
bash "$P/connect-n2cdiag.sh" deadbeef "$H/c1" > /dev/null 2>&1; r=$?; check C1.rc 3 "$r"; check C1.ssh no "$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C2 connect: output exists -> rc 3, no ssh"
mkdir "$H/c2"; bash "$P/connect-n2cdiag.sh" "$RS" "$H/c2" > /dev/null 2>&1; r=$?; check C2.rc 3 "$r"; check C2.ssh no "$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C3 connect: changed remote copy, GO naming it -> rc 3 (BOUND), no ssh"
mkdir "$H/cp"; cp "$P/connect-n2cdiag.sh" "$P/n2cdiag-remote.sh" "$H/cp/"; echo "# x" >> "$H/cp/n2cdiag-remote.sh"; R2=$(shasum -a 256 "$H/cp/n2cdiag-remote.sh" | cut -d' ' -f1)
bash "$H/cp/connect-n2cdiag.sh" "$R2" "$H/c3" > "$H/c3.txt" 2>&1; r=$?; check C3.rc 3 "$r"; check C3.bound yes "$(has "$H/c3.txt" "REFUSED: BOUND")"; check C3.ssh no "$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C4 connect: good -> rc 0, stdin byte-equal, BatchMode, no ControlMaster"
bash "$P/connect-n2cdiag.sh" "$RS" "$H/c4" > /dev/null 2>&1; r=$?; check C4.rc 0 "$r"; check C4.stdin same "$(cmp -s "$H/ssh.stdin" "$P/n2cdiag-remote.sh" && echo same || echo differs)"
check C4.argv "ARGV -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 saul.nersc.gov bash -s" "$(cat "$H/ssh.argv")"
# (3 matches per container dir: the .so.0 link, its target, and the stub readelf sidecar <target>.needed, which the glob also matches)
echo "== T1 the full world -> each match listed with sha, file and NEEDED; both libCore builds; the shim; 54 names"
world "$H/t1"; r=$(run "$H/t1"); check T1.rc 0 "$r"
check T1.lib64-matches 3 "$(awk '/^-- .*\/container\/lib64$/{f=1;next} /^matches /{if(f){print $2; exit}}' "$H/t1.out")"
check T1.usrlib64-matches 3 "$(awk '/^-- .*\/container\/usr\/lib64$/{f=1;next} /^matches /{if(f){print $2; exit}}' "$H/t1.out")"
check T1.sys-matches "0 0" "$(awk '/^-- .*\/t1\/(lib64|usr\/lib64)$/{f=1;next} /^matches /{if(f){printf "%s ", $2; f=0}}' "$H/t1.out" | sed 's/ $//')"
check T1.lzma-sha yes "$(has "$H/t1.out" "sha256 $(shasum -a 256 "$H/t1/container/usr/lib64/liblzma.so.0.0.0" | cut -d' ' -f1)")"
check T1.lzma-needed yes "$(has "$H/t1.out" "Shared library: [libpthread.so.0]")"
check T1.core6-needs-lzma0 yes "$(awk '/Linux64bit\+2.6-2.12-e10-nu-prof\/lib\/libCore.so/{f=1;next} /^-- /{f=0} f' "$H/t1.out" | grep -qF '[liblzma.so.0]' && echo yes || echo no)"
check T1.core7-needs-lzma5 yes "$(awk '/Linux64bit\+3.10-2.17-e10-nu-prof\/lib\/libCore.so/{f=1;next} /^== /{f=0} f' "$H/t1.out" | grep -qF '[liblzma.so.5]' && echo yes || echo no)"
check T1.shim-link yes "$(has "$H/t1.out" "libpcre.so.0 -> $H/t1/container/lib64/libpcre.so.0")"
check T1.names 54 "$(sed -n 's/^names //p' "$H/t1.out")"
check T1.libc-shadow "libc.so.6 lib64=yes usr/lib64=no" "$(grep '^libc.so.6 ' "$H/t1.out")"
check T1.lzma-row "liblzma.so.0 lib64=no usr/lib64=yes" "$(grep '^liblzma.so.0 ' "$H/t1.out")"
check T1.end yes "$(has "$H/t1.out" "utc-end")"
echo "== T2 nothing anywhere -> matches 0 in each of the 4 dirs"
mkdir -p "$H/t2/container/lib64" "$H/t2/container/usr/lib64" "$H/t2/lib64" "$H/t2/usr/lib64"; r=$(run "$H/t2"); check T2.rc 0 "$r"
check T2.zero 4 "$(grep -c '^matches 0$' "$H/t2.out")"; check T2.names 54 "$(sed -n 's/^names //p' "$H/t2.out")"
echo "== T3 readelf fails on libCore (2.6-2.12) -> its rc printed, not swallowed by the pipe"
world "$H/t3"; touch "$H/t3/cvmfs/root/v6_06_08/Linux64bit+2.6-2.12-e10-nu-prof/lib/libCore.so.readelf-fail"; r=$(run "$H/t3"); check T3.rc 0 "$r"
check T3.readelf-rc1 1 "$(grep -c '^readelf rc 1$' "$H/t3.out")"
echo "== W nothing written; no setup, no source; no library executed"
for t in t1 t2 t3; do check "W.$t.writes" 0 "$(cat "$H/$t.writes")"; done
check W.no-setup 0 "$(grep -vE '^[[:space:]]*#' "$P/n2cdiag-remote.sh" | grep -cE '(^|[^A-Za-z_])(source|\.) +[^ ]*setup|(^|[;&| ])setup ')"
check W.setup-check-live 1 "$(printf 'x=1\nsource /cvmfs/p/setup\n' | grep -vE '^[[:space:]]*#' | grep -cE '(^|[^A-Za-z_])(source|\.) +[^ ]*setup|(^|[;&| ])setup ')"
check W.no-redirect-write 0 "$(grep -vE '^[[:space:]]*#' "$P/n2cdiag-remote.sh" | grep -E '>' | grep -vE '2>&1|2>/dev/null' | wc -l | tr -d ' ')"
echo "== G1 make_n2cdiag.py on a copy reproduces the remote and the connect"
mkdir -p "$H/gen/out-n2b-fetch-20261201"; cp "$P/make_n2cdiag.py" "$P/n2cdiag-remote.template.sh" "$P/connect-n2diag.sh" "$H/gen/"; cp "$P/out-n2b-fetch-20261201/listing.out" "$H/gen/out-n2b-fetch-20261201/"
(cd "$H/gen" && python3 -I -B make_n2cdiag.py > /dev/null 2>&1); check G1.rc 0 "$?"
for f in n2cdiag-remote.sh connect-n2cdiag.sh; do check "G1.$f" same "$(cmp -s "$H/gen/$f" "$P/$f" && echo same || echo differs)"; done
echo "checks $CHECKS fails $FAILS"
[ "$FAILS" = 0 ]
