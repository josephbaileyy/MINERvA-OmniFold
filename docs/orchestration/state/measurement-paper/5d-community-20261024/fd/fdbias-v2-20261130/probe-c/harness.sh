#!/bin/bash
# probe-c's local harness: stub ssh and curl first on PATH; nothing is contacted. Usage: harness.sh <empty work dir>
set -u
P="$(cd "$(dirname "$0")" && pwd)"
H=${1:?work dir}; [ -d "$H" ] && [ -z "$(ls -A "$H")" ] || { echo "need an empty dir"; exit 2; }
mkdir -p "$H/bin" "$H/srv"
cat > "$H/bin/ssh" <<EOF
#!/bin/bash
echo "ARGV \$*" > "$H/ssh.argv"; cat > "$H/ssh.stdin"; echo "fake listing"; echo "fake banner" >&2; exit 0
EOF
# curl stub: serves files from \$H/srv by the URL's path tail; the http code is 200 if present, else 404.
cat > "$H/bin/curl" <<EOF
#!/bin/bash
echo "\$*" >> "$H/curl.argv"
o=""; url=""; while [ \$# -gt 0 ]; do case "\$1" in -o) o=\$2; shift;; https://*) url=\$1;; esac; shift; done
rel=\${url#https://scisoft.fnal.gov/scisoft/packages/}; src="\${SRV:-$H/srv}/\$rel"; [ "\${rel%/}" != "\$rel" ] && src="\${src}index.html"
if [ -f "\$src" ]; then cp "\$src" "\$o"; printf 200; else : > "\$o"; printf 404; fi
EOF
printf '#!/bin/bash\nshift; exec "$@"\n' > "$H/bin/timeout"
printf '#!/bin/bash\necho stub-getfattr "$@"; exit 1\n' > "$H/bin/getfattr"
chmod +x "$H/bin/"*
export PATH="$H/bin:$PATH"
mk_tar() {  # mk_tar <out.tar.bz2> <extra member path or "">
  local t; t=$(mktemp -d "$H/t.XXXX"); mkdir -p "$t/nuwro/data" "$t/nuwro/bin"
  echo "nucleus_model = 1" > "$t/nuwro/data/params.txt"; echo "x" > "$t/nuwro/data/params_all.txt"
  echo "#!/bin/sh" > "$t/nuwro/bin/nuwro"; echo "binary" > "$t/nuwro/data/SF.dat"
  (cd "$t" && tar -cjf "$1" nuwro)
  if [ -n "$2" ]; then python3 -I - "$1" "$2" <<'PY'
import sys, tarfile, io, bz2
path, member = sys.argv[1], sys.argv[2]
raw = bz2.open(path).read(); buf = io.BytesIO(raw)
with tarfile.open(fileobj=buf, mode="a") as tf:
    data = b"evil"; ti = tarfile.TarInfo(member); ti.size = len(data); tf.addfile(ti, io.BytesIO(data))
open(path, "wb").write(bz2.compress(buf.getvalue()))
PY
  fi
}
serve() {  # serve <version> <tarball name> <extra member>   (into ${SRV:-$H/srv})
  local R=${SRV:-$H/srv}; mkdir -p "$R/nuwro/$1"
  printf '<a href="nuwro-21.09.1-sl7-x86_64-e20-debug.tar.bz2">d</a>\n<a href="%s">p</a>\n<a href="../">up</a>\n' "$2" > "$R/nuwro/$1/index.html"
  mk_tar "$R/nuwro/$1/$2" "$3"
  mk_tar "$R/nuwro/$1/nuwro-21.09.1-sl7-x86_64-e20-debug.tar.bz2" ""
}
RS=$(shasum -a 256 "$P/cfg-remote.sh" | cut -d' ' -f1); NS=$(shasum -a 256 "$P/nuwro-scisoft.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) cfg-remote $RS connect-cfg $(shasum -a 256 "$P/connect-cfg.sh" | cut -d' ' -f1) nuwro-scisoft $NS"
echo "== C1 connect: wrong GO sha"; bash "$P/connect-cfg.sh" deadbeef "$H/c1" 2>&1; echo "rc=$? out=$([ -e "$H/c1" ] && echo yes || echo no) ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/c2"; echo "== C2 connect: out exists"; bash "$P/connect-cfg.sh" "$RS" "$H/c2" 2>&1; echo "rc=$? ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/cp"; cp "$P/connect-cfg.sh" "$P/cfg-remote.sh" "$H/cp/"; echo "# x" >> "$H/cp/cfg-remote.sh"; R2=$(shasum -a 256 "$H/cp/cfg-remote.sh" | cut -d' ' -f1)
echo "== C3 connect: changed remote copy, GO naming it"; bash "$H/cp/connect-cfg.sh" "$R2" "$H/c3" 2>&1; echo "rc=$? ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C4 connect: good"; bash "$P/connect-cfg.sh" "$RS" "$H/c4" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]}"; sed "s|$H|H|g" "$H/ssh.argv"
cmp -s "$H/ssh.stdin" "$P/cfg-remote.sh" && echo "stdin == cfg-remote.sh"; (cd "$H/c4" && shasum -a 256 -c SHA256SUMS 2>&1 | grep -c ': OK')
echo "== C5 cfg-remote.sh locally (stub timeout/getfattr; no /cvmfs on the Mac)"; (cd "$H" && bash -s < "$P/cfg-remote.sh" > "$H/c5.out" 2>&1; echo "bash rc=$?"); echo "labels $(grep -c '^== ' "$H/c5.out") rc-lines $(grep -c '^rc=' "$H/c5.out")"
echo "== N1 nuwro: wrong GO sha"; bash "$P/nuwro-scisoft.sh" 00 "$H/n1" 2>&1; echo "rc=$? curl=$([ -e "$H/curl.argv" ] && echo yes || echo no)"
mkdir "$H/n2"; echo "== N2 nuwro: out exists"; bash "$P/nuwro-scisoft.sh" "$NS" "$H/n2" 2>&1; echo "rc=$? curl=$([ -e "$H/curl.argv" ] && echo yes || echo no)"
serve v17_01 nuwro-17.01-sl7-x86_64-e20-prof.tar.bz2 ""
serve v21_09_1 nuwro-21.09.1-sl7-x86_64-e20-prof.tar.bz2 ""
echo "== N3 nuwro: good (prof picked; only params*.txt extracted)"; bash "$P/nuwro-scisoft.sh" "$NS" "$H/n3" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]}"
sed "s|$H|H|g" "$H/n3/log.txt" | grep -v '^utc'; for v in v17_01 v21_09_1; do echo "$v extracted: $(cd "$H/n3/$v/extract" && find . -type f | sort | tr '\n' ' ')"; done
export SRV="$H/srv4"; serve v17_01 nuwro-17.01-sl7-x86_64-e20-prof.tar.bz2 "nuwro/../params_evil.txt"; serve v21_09_1 nuwro-21.09.1-sl7-x86_64-e20-prof.tar.bz2 ""
echo "== N4 nuwro: a planted ../ params member"; bash "$P/nuwro-scisoft.sh" "$NS" "$H/n4" 2>&1 | sed "s|$H|H|g"; grep -E "v17_01" "$H/n4/log.txt"; echo "evil extracted anywhere: $(find "$H" -name params_evil.txt -not -path "$H/srv*" | wc -l | tr -d ' ')"
export SRV="$H/srv5"; mkdir -p "$SRV/nuwro/v17_01"; echo '<a href="readme.txt">r</a>' > "$SRV/nuwro/v17_01/index.html"; serve v21_09_1 nuwro-21.09.1-sl7-x86_64-e20-prof.tar.bz2 ""
echo "== N5 nuwro: no tarball matches the rule"; bash "$P/nuwro-scisoft.sh" "$NS" "$H/n5" 2>&1 | sed "s|$H|H|g"; grep -E "v17_01" "$H/n5/log.txt"
grep -c "max-filesize 1500000000" "$H/curl.argv" | sed 's/^/downloads with the 1.5 GB cap: /'
grep -c -- "--proto =https" "$H/curl.argv" | sed 's/^/curl calls with --proto =https: /'; wc -l < "$H/curl.argv" | sed 's/^/curl calls in all: /'
