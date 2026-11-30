#!/bin/bash
# nuwro-defaults.sh's local harness: stub curl serving fake tarballs; nothing is contacted. Usage: harness3.sh <empty dir>
set -u
P="$(cd "$(dirname "$0")" && pwd)"
H=${1:?work dir}; [ -d "$H" ] && [ -z "$(ls -A "$H")" ] || { echo "need an empty dir"; exit 2; }
mkdir -p "$H/bin" "$H/srv/nuwro/v17_01" "$H/srv/nuwro/v21_09_1"
cat > "$H/bin/curl" <<EOF
#!/bin/bash
echo "\$*" >> "$H/curl.argv"
o=""; url=""; while [ \$# -gt 0 ]; do case "\$1" in -o) o=\$2; shift;; https://*) url=\$1;; esac; shift; done
src="$H/srv/\${url#https://scisoft.fnal.gov/scisoft/packages/}"
if [ -f "\$src" ]; then cp "\$src" "\$o"; printf 200; else : > "\$o"; printf 404; fi
EOF
chmod +x "$H/bin/curl"; export PATH="$H/bin:$PATH"
mk() {  # mk <tarball> <src dir inside>
  local t; t=$(mktemp -d "$H/t.XXXX"); mkdir -p "$t/$2"
  for f in params.h params_all.h params.xml; do echo "// $f default" > "$t/$2/$f"; done
  echo "binary" > "$t/$2/nuwro.o"; echo "x" > "$t/$2/other.h"
  (cd "$t" && tar -cjf "$1" "${2%%/*}")
}
S17=nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof/nuwro/src; S21=nuwro/v21_09_1/Linux64bit+3.10-2.17-e20-prof/nuwro-nuwro_21.09.1/src
mk "$H/srv/nuwro/v17_01/nuwro-17.01-slf6-x86_64-e10-prof.tar.bz2" "$S17"
mk "$H/srv/nuwro/v21_09_1/nuwro-21.09.1-sl7-x86_64-e20-prof.tar.bz2" "$S21"
NS=$(shasum -a 256 "$P/nuwro-defaults.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) nuwro-defaults $NS"
echo "== D1 wrong GO sha"; bash "$P/nuwro-defaults.sh" 00 "$H/d1" 2>&1; echo "rc=$? curl=$([ -e "$H/curl.argv" ] && echo yes || echo no)"
mkdir "$H/d2"; echo "== D2 output exists"; bash "$P/nuwro-defaults.sh" "$NS" "$H/d2" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]} curl=$([ -e "$H/curl.argv" ] && echo yes || echo no)"
echo "== D3 the real pins against fake tarballs (not run 1's)"; bash "$P/nuwro-defaults.sh" "$NS" "$H/d3" 2>&1 | sed "s|$H|H|g"; grep -E "REFUSED|extracted" "$H/d3/log.txt"; echo "extracted files: $(find "$H/d3" -path '*extract*' -type f | wc -l | tr -d ' ')"
# D4: a test copy whose pins are the fake tarballs' own shas
A=$(shasum -a 256 "$H/srv/nuwro/v17_01/nuwro-17.01-slf6-x86_64-e10-prof.tar.bz2" | cut -d' ' -f1)
B=$(shasum -a 256 "$H/srv/nuwro/v21_09_1/nuwro-21.09.1-sl7-x86_64-e20-prof.tar.bz2" | cut -d' ' -f1)
mkdir "$H/cp"; sed -E "s/(e10-prof\.tar\.bz2\|)[0-9a-f]{64}/\1$A/; s/(e20-prof\.tar\.bz2\|)[0-9a-f]{64}/\1$B/" "$P/nuwro-defaults.sh" > "$H/cp/nuwro-defaults.sh"
CS=$(shasum -a 256 "$H/cp/nuwro-defaults.sh" | cut -d' ' -f1)
echo "== D4 test copy pinned to the fake tarballs"; bash "$H/cp/nuwro-defaults.sh" "$CS" "$H/d4" 2>&1 | sed "s|$H|H|g"; grep -E "download|extracted|REFUSED" "$H/d4/log.txt" | sed "s/sha256 [0-9a-f]*/sha256 <fake>/"
for v in v17_01 v21_09_1; do echo "$v: $(cd "$H/d4/$v/extract" && find . -type f | sort | sed 's|.*/src/|src/|' | tr '\n' ' ')"; done
echo "curl calls with --proto =https and the 1.5 GB cap: $(grep -c -- '--proto =https --max-time 1800 --max-filesize 1500000000' "$H/curl.argv") of $(grep -c '' "$H/curl.argv")"
