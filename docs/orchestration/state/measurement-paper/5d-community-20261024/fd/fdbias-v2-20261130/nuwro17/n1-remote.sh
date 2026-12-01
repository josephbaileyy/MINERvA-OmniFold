# FDBIAS V3-early, NuWro 17.01 runnability probe N1 (the director's approval of 2026-11-30): the remote part, fed to
# `bash -s` on one Perlmutter login node by connect-n1.sh. It
#   1. refuses unless the namespace $NS does not exist, then creates it (the only place it writes);
#   2. fetches NuWro 17.01's SciSoft tarball into $NS/dl and refuses unless its sha256 is probe-c run 1's;
#   3. lists its members, refuses any absolute or ".." path, and untars it into $NS/products as a private UPS products dir;
#   4. prints ups/nuwro.table and lists each setupRequired/setupOptional product and version against larsoft CVMFS;
#   5. reads the binary with `file` and `readelf -d` only (NEEDED, RPATH/RUNPATH). It NEVER runs the binary or ldd
#      (ldd can execute a binary through its ELF interpreter). Each NEEDED library is looked up by name in the product's
#      own lib dirs, the listed dependency products' flavour lib dirs on CVMFS, and /lib64, /usr/lib64.
# Every external call is bounded by `timeout` and `head`. Nothing is submitted; nothing outside $NS is written.
set -u
export LC_ALL=C
NS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
[ -n "${FDBIAS_N1_TEST_NS:-}" ] && NS=$FDBIAS_N1_TEST_NS        # the local harness only; ssh passes no environment
URL=https://scisoft.fnal.gov/scisoft/packages/nuwro/v17_01/nuwro-17.01-slf6-x86_64-e10-prof.tar.bz2
PIN=9e56611524b6e4a253b32ce5e0b4e870fb82ea24d27564b9d9ad375f6e166eb8
L=/cvmfs/larsoft.opensciencegrid.org/products
BIN=nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof/bin/nuwro
TABLE=nuwro/v17_01/ups/nuwro.table

say() { echo "== $*"; }
stop() { echo "STOP $*"; echo "utc-end $(date -u +%FT%TZ)"; exit "${2:-4}"; }
echo "utc $(date -u +%FT%TZ)"; echo "node $(hostname)"; echo "ns $NS"
[ ! -e "$NS" ] || stop "the namespace exists: $NS" 9
mkdir -p "$NS/dl" "$NS/products" "$NS/logs" || stop "mkdir" 9

say "1 fetch"
code=$(timeout 1800 curl -sS --proto =https --max-time 1800 --max-filesize 1500000000 -o "$NS/dl/nuwro17.tar.bz2" \
  -w '%{http_code}' "$URL" 2> "$NS/logs/curl.err") || code="curl-rc-$?"
got=$(sha256sum "$NS/dl/nuwro17.tar.bz2" 2>/dev/null | cut -d' ' -f1)
echo "http $code bytes $(stat -c %s "$NS/dl/nuwro17.tar.bz2" 2>/dev/null) sha256 $got"
[ "$code" = "200" ] && [ "$got" = "$PIN" ] || stop "not probe-c run 1's tarball (pin $PIN)"

say "2 members"
timeout 300 tar -tjf "$NS/dl/nuwro17.tar.bz2" > "$NS/logs/members.txt" 2> "$NS/logs/members.err" || stop "tar list"
echo "members $(grep -c '' "$NS/logs/members.txt")"
if grep -qE '^/|(^|/)\.\.(/|$)' "$NS/logs/members.txt"; then stop "a member has an absolute path or .."; fi
timeout 600 tar -xjf "$NS/dl/nuwro17.tar.bz2" -C "$NS/products" --no-same-owner --no-same-permissions \
  2> "$NS/logs/extract.err" || stop "tar extract"
echo "extracted into $NS/products"

say "3 table"
[ -f "$NS/products/$TABLE" ] || stop "no $TABLE"
head -n 200 "$NS/products/$TABLE"
DEPS=$(grep -oE 'setup(Required|Optional)\([^)]*\)' "$NS/products/$TABLE" | sed -E 's/setup(Required|Optional)\(//; s/\)$//' | sort -u)
say "4 dependencies against larsoft CVMFS"
printf '%s\n' "$DEPS" | while read -r prod ver rest; do
  [ -n "$prod" ] || continue
  if [ -d "$L/$prod/$ver" ]; then
    echo "FOUND $prod $ver ($rest): $(timeout 60 ls -1 "$L/$prod/$ver" 2>&1 | head -n 20 | tr '\n' ' ')"
  else
    echo "MISSING $prod $ver ($rest)"
  fi
done

say "5 binary (file and readelf -d only; the binary is never run)"
[ -f "$NS/products/$BIN" ] || stop "no $BIN"
timeout 60 file "$NS/products/$BIN" 2>&1 | head -n 5
timeout 60 readelf -d "$NS/products/$BIN" > "$NS/logs/readelf.txt" 2>&1; echo "readelf rc=$?"
head -n 80 "$NS/logs/readelf.txt"
NEEDED=$(sed -nE 's/.*\(NEEDED\).*\[(.*)\].*/\1/p' "$NS/logs/readelf.txt")
DIRS="$NS/products/nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof/lib $NS/products/nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof/bin"
for d in $(printf '%s\n' "$DEPS" | while read -r prod ver rest; do [ -d "$L/$prod/$ver" ] && ls -d "$L/$prod/$ver"/*/lib 2>/dev/null; done); do
  DIRS="$DIRS $d"
done
DIRS="$DIRS /lib64 /usr/lib64"
say "6 NEEDED libraries resolved by name (searched: product lib, dependency flavour lib dirs, /lib64, /usr/lib64)"
nm=0; nf=0
for lib in $NEEDED; do
  hit=""
  for d in $DIRS; do [ -e "$d/$lib" ] && { hit="$d/$lib"; break; }; done
  if [ -n "$hit" ]; then echo "FOUND $lib -> $hit"; nf=$((nf + 1)); else echo "MISSING $lib"; nm=$((nm + 1)); fi
done
echo "needed $((nf + nm)) found $nf missing $nm"
echo "utc-end $(date -u +%FT%TZ)"
