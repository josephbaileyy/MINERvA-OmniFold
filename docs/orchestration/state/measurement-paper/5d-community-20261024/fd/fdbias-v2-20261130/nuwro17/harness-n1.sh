#!/bin/bash
# N1's local harness: stub ssh, curl, sha256sum, stat, readelf, file, timeout; fake tarballs; nothing is contacted.
# The fake nuwro binary writes a marker if it is ever executed. Usage: harness-n1.sh <empty work dir>
set -u
P="$(cd "$(dirname "$0")" && pwd)"
H=${1:?work dir}; [ -d "$H" ] && [ -z "$(ls -A "$H")" ] || { echo "need an empty dir"; exit 2; }
mkdir -p "$H/bin" "$H/srv"
cat > "$H/bin/ssh" <<EOF
#!/bin/bash
echo "ARGV \$*" > "$H/ssh.argv"; cat > "$H/ssh.stdin"; echo "fake listing"; exit 0
EOF
cat > "$H/bin/curl" <<EOF
#!/bin/bash
echo "\$*" >> "$H/curl.argv"
o=""; while [ \$# -gt 0 ]; do [ "\$1" = "-o" ] && o=\$2; shift; done
cp "\${SRV_TB:?}" "\$o" && printf 200
EOF
printf '#!/bin/bash\nshasum -a 256 "$@"\n' > "$H/bin/sha256sum"
printf '#!/bin/bash\n[ "$1" = "-c" ] && shift 2; wc -c < "$1" | tr -d " "\n' > "$H/bin/stat"
printf '#!/bin/bash\nshift; exec "$@"\n' > "$H/bin/timeout"
printf '#!/bin/bash\necho "$1: ELF 64-bit LSB executable (stub)"\n' > "$H/bin/file"
cat > "$H/bin/readelf" <<'EOF'
#!/bin/bash
echo " 0x0000000000000001 (NEEDED)             Shared library: [libNuwroFake.so]"
echo " 0x0000000000000001 (NEEDED)             Shared library: [libCore.so.5.34]"
echo " 0x000000000000000f (RPATH)              Library rpath: [/nonexistent]"
EOF
chmod +x "$H/bin/"*
export PATH="$H/bin:$PATH"
mk() {  # mk <out.tar.bz2> <extra member or "">
  local t; t=$(mktemp -d "$H/t.XXXX"); local f=nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof
  mkdir -p "$t/nuwro/v17_01/ups" "$t/$f/bin" "$t/$f/lib"
  printf 'FILE=TABLE\nPRODUCT=nuwro\n  setupRequired( root v5_34_32 -q e10:prof )\n  setupOptional( gcc v4_9_3 )\n' > "$t/nuwro/v17_01/ups/nuwro.table"
  printf '#!/bin/sh\ntouch "%s/EXECUTED"\n' "$H" > "$t/$f/bin/nuwro"; chmod +x "$t/$f/bin/nuwro"
  echo lib > "$t/$f/lib/libNuwroFake.so"
  (cd "$t" && tar -cjf "$1" nuwro)
  if [ -n "$2" ]; then python3 -I - "$1" "$2" <<'PY'
import sys, tarfile, io, bz2
path, member = sys.argv[1], sys.argv[2]
buf = io.BytesIO(bz2.open(path).read())
with tarfile.open(fileobj=buf, mode="a") as tf:
    ti = tarfile.TarInfo(member); ti.size = 4; tf.addfile(ti, io.BytesIO(b"evil"))
open(path, "wb").write(bz2.compress(buf.getvalue()))
PY
  fi
}
mk "$H/srv/good.tar.bz2" ""; mk "$H/srv/evil.tar.bz2" "nuwro/../../evil.txt"
RS=$(shasum -a 256 "$P/n1-remote.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) n1-remote $RS connect-n1 $(shasum -a 256 "$P/connect-n1.sh" | cut -d' ' -f1)"
echo "== C1 connect: wrong GO sha"; bash "$P/connect-n1.sh" deadbeef "$H/c1" 2>&1; echo "rc=$? ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/c2"; echo "== C2 connect: output exists"; bash "$P/connect-n1.sh" "$RS" "$H/c2" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]} ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/cp"; cp "$P/connect-n1.sh" "$P/n1-remote.sh" "$H/cp/"; echo "# x" >> "$H/cp/n1-remote.sh"; R2=$(shasum -a 256 "$H/cp/n1-remote.sh" | cut -d' ' -f1)
echo "== C3 connect: changed remote copy, GO naming it"; bash "$H/cp/connect-n1.sh" "$R2" "$H/c3" 2>&1; echo "rc=$? ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C4 connect: good"; bash "$P/connect-n1.sh" "$RS" "$H/c4" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]}"; sed "s|$H|H|g" "$H/ssh.argv"; cmp -s "$H/ssh.stdin" "$P/n1-remote.sh" && echo "stdin == n1-remote.sh"
mkdir "$H/ns1"; echo "== R1 remote: the namespace exists"; (FDBIAS_N1_TEST_NS="$H/ns1" SRV_TB="$H/srv/good.tar.bz2" bash -s < "$P/n1-remote.sh" 2>&1 | sed "s|$H|H|g" | grep -E "STOP|^ns"; echo "rc=${PIPESTATUS[0]}")
echo "== R2 remote: the real pin against a fake tarball"; (FDBIAS_N1_TEST_NS="$H/ns2" SRV_TB="$H/srv/good.tar.bz2" bash -s < "$P/n1-remote.sh" > "$H/r2.out" 2>&1; echo "rc=$?"); grep -E "STOP|^http" "$H/r2.out" | sed "s|$H|H|g; s/sha256 [0-9a-f]*/sha256 <fake>/"; echo "products extracted: $(find "$H/ns2/products" -type f 2>/dev/null | wc -l | tr -d ' ')"
GS=$(shasum -a 256 "$H/srv/good.tar.bz2" | cut -d' ' -f1); ES=$(shasum -a 256 "$H/srv/evil.tar.bz2" | cut -d' ' -f1)
sed -E "s/^PIN=[0-9a-f]{64}$/PIN=$GS/" "$P/n1-remote.sh" > "$H/n1-good.sh"; sed -E "s/^PIN=[0-9a-f]{64}$/PIN=$ES/" "$P/n1-remote.sh" > "$H/n1-evil.sh"
echo "== R3 remote: test copy pinned to the good fake tarball"; (FDBIAS_N1_TEST_NS="$H/ns3" SRV_TB="$H/srv/good.tar.bz2" bash -s < "$H/n1-good.sh" > "$H/r3.out" 2>&1; echo "rc=$?"); grep -E "^== |^FOUND|^MISSING|^needed|STOP|setupRequired|setupOptional" "$H/r3.out" | sed "s|$H|H|g"
echo "binary executed: $([ -e "$H/EXECUTED" ] && echo YES || echo no)"
echo "== R4 remote: test copy pinned to a tarball with a ../ member"; (FDBIAS_N1_TEST_NS="$H/ns4" SRV_TB="$H/srv/evil.tar.bz2" bash -s < "$H/n1-evil.sh" > "$H/r4.out" 2>&1; echo "rc=$?"); grep -E "STOP" "$H/r4.out"; echo "evil.txt anywhere outside srv: $(find "$H" -name evil.txt -not -path "$H/srv/*" | wc -l | tr -d ' '); products extracted: $(find "$H/ns4/products" -type f 2>/dev/null | wc -l | tr -d ' ')"
echo "writes outside the test namespaces: $(find "$H" -newer "$H/srv/evil.tar.bz2" -type f -not -path "$H/ns*" -not -path "$H/c*" -not -name '*.out' -not -name 'ssh.*' -not -name 'curl.argv' -not -name 'n1-*.sh' | sed "s|$H/||" | tr '\n' ' ')"
echo "curl calls with --proto =https and the cap: $(grep -c -- '--proto =https --max-time 1800 --max-filesize 1500000000' "$H/curl.argv") of $(grep -c '' "$H/curl.argv")"
