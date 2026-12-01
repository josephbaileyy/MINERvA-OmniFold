# FDBIAS V3-early, NuWro 17.01 N2-diag (the director's ruling of 2026-12-01, after N2's OTHER-FAIL): READ-ONLY.
# Fed to `bash -s` on one Perlmutter login node by connect-n2diag.sh. It decides N2b's design: does $NS/products lack
# the UPS database file (.upsfiles/dbconfig) that `setup` needs, as N2's ups.err ("has no v17_01 version") suggests?
# It writes nothing, sources no UPS setup script, runs no `setup`, and never executes NuWro or any library. It:
#   1. lists $NS/products, products/nuwro and products/nuwro/v17_01.version (ls -la);
#   2. prints each file in v17_01.version/ and ups/nuwro.table (cat, bounded);
#   3. finds any .upsfiles under $NS/products (depth <= 3), lists each and prints the files in it;
#   4. prints the larsoft CVMFS products dir's .upsfiles/dbconfig, for comparison;
#   5. the real-resolver probe (the director's reuse rule: a stub replaced UPS in N2's harness): UPS's own read-only
#      `ups list -aK+ nuwro`, run as the ups binary from CVMFS directly (no setup script), against $NS/products,
#      against $NS/products plus CVMFS, and against CVMFS alone; each bounded by timeout 60, with its rc.
set -u
export LC_ALL=C
NS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
L=/cvmfs/larsoft.opensciencegrid.org/products
if [ -n "${FDBIAS_N2DIAG_TEST_ROOT:-}" ]; then     # the local harness only; ssh passes no environment
  NS=$FDBIAS_N2DIAG_TEST_ROOT/ns; L=$FDBIAS_N2DIAG_TEST_ROOT/cvmfs
fi
P=$NS/products
show() {  # show <file>: its sha256 and up to 400 lines
  echo "--- $1 sha256 $(sha256sum "$1" 2>/dev/null | cut -d' ' -f1)"; head -n 400 "$1" 2>&1; echo "--- end $1"
}
echo "utc $(date -u +%FT%TZ)"; echo "node $(hostname)"
[ -d "$P" ] || { echo "STOP the products dir is absent: $P"; exit 9; }

echo "== 1 listings"
for d in "$P" "$P/nuwro" "$P/nuwro/v17_01.version"; do echo "-- ls -la $d"; ls -la "$d" 2>&1; done

echo "== 2 version files and the table"
n=0
for f in "$P"/nuwro/v17_01.version/*; do [ -f "$f" ] && { show "$f"; n=$((n + 1)); }; done
echo "version files $n"
[ -f "$P/nuwro/v17_01/ups/nuwro.table" ] && show "$P/nuwro/v17_01/ups/nuwro.table" || echo "ABSENT $P/nuwro/v17_01/ups/nuwro.table"

echo "== 3 .upsfiles under $P (depth <= 3)"
u=0
while IFS= read -r d; do
  [ -n "$d" ] || continue; u=$((u + 1)); echo "-- ls -la $d"; ls -la "$d" 2>&1
  for f in "$d"/*; do [ -f "$f" ] && show "$f"; done
done <<< "$(find "$P" -maxdepth 3 -name .upsfiles -type d 2>/dev/null)"
echo "upsfiles dirs $u"

echo "== 4 CVMFS dbconfig"
[ -f "$L/.upsfiles/dbconfig" ] && show "$L/.upsfiles/dbconfig" || echo "ABSENT $L/.upsfiles/dbconfig"

echo "== 5 real-resolver probe: ups list -aK+ nuwro (UPS's own read-only listing)"
UPSBIN=""
for f in "$L"/ups/*/Linux64bit+3.10-2.17/bin/ups "$L"/ups/*/Linux64bit+2.6-2.12/bin/ups; do [ -x "$f" ] && UPSBIN=$f; done
echo "ups binary ${UPSBIN:-none} (the last match; candidates follow)"
ls -d "$L"/ups/*/Linux64bit*/bin/ups 2>&1 | head -n 20
if [ -n "$UPSBIN" ]; then
  for db in "$P" "$P:$L" "$L"; do
    echo "-- ups list -aK+ nuwro -z $db"
    timeout 60 env PRODUCTS="$db" UPS_DIR="$(dirname "$(dirname "$UPSBIN")")" "$UPSBIN" list -aK+ nuwro -z "$db" 2>&1 | head -n 60
    echo "rc ${PIPESTATUS[0]}"
  done
else
  echo "PROBE-UNAVAILABLE no ups binary under $L/ups"
fi
echo "utc-end $(date -u +%FT%TZ)"
