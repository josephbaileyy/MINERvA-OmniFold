# FDBIAS V3-early, NuWro 17.01 N1c (the director's GO of 2026-12-01): N1b again, READ-ONLY, with the build's compat shim
# $HOME/.genie_compatlibs added to the chain. Fed to `bash -s` on one Perlmutter login node by connect-n1c.sh.
# It downloads nothing and writes nothing anywhere; it never executes the binary or any library and never uses ldd.
# N1b's seven conditions apply, with the director's N1c changes:
#   1. The shim directory comes FIRST, as the build puts it: setup_nuwro.sh:38 (and setup_genie.sh:64) do
#      export LD_LIBRARY_PATH="${GENIE_COMPAT}:${LD_LIBRARY_PATH}", ahead of the UPS products.
#   2. Only the README's four shim libraries may resolve from it (README.md:20-22; the file names setup_genie.sh:51-53
#      links): libpcreposix.so.0[.0.0.0], libpcre.so.0[.0.0.1], libssl.so.10, libcrypto.so.10. Any other name that
#      resolves there is OUT-OF-POLICY, a FAIL.
#   3. Each closure name is printed with its parent (the library that NEEDs it).
#   4. Each shim hit gets: its symlink target (readlink, one level), `file -L`, sha256sum, and readelf -d NEEDED,
#      which joins the transitive closure in the same chain.
# The comparison with N1b's resolutions ("rest unchanged") is made locally afterwards, from both committed outputs.
set -u
export LC_ALL=C
NS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
L=/cvmfs/larsoft.opensciencegrid.org/products
SYSLIBS="/lib64 /usr/lib64"
SHIM=$HOME/.genie_compatlibs
if [ -n "${FDBIAS_N1C_TEST_ROOT:-}" ]; then       # the local harness only; ssh passes no environment
  NS=$FDBIAS_N1C_TEST_ROOT/ns; L=$FDBIAS_N1C_TEST_ROOT/cvmfs; SYSLIBS="$FDBIAS_N1C_TEST_ROOT/lib64 $FDBIAS_N1C_TEST_ROOT/usr/lib64"
  SHIM=$FDBIAS_N1C_TEST_ROOT/home/.genie_compatlibs
fi
WHITE='^(libpcreposix\.so\.0(\.0\.0)?|libpcre\.so\.0(\.0\.1)?|libssl\.so\.10|libcrypto\.so\.10)$'
P=$NS/products/nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof
BIN=$P/bin/nuwro
CHAIN="$SHIM
$L/root/v6_06_08/Linux64bit+3.10-2.17-e10-nu-prof/lib
$L/root/v6_06_08/Linux64bit+2.6-2.12-e10-nu-prof/lib
$L/pythia/v6_4_28e/Linux64bit+3.10-2.17-gcc493a-prof/lib
$L/pythia/v6_4_28e/Linux64bit+2.6-2.12-gcc493a-prof/lib
$L/gcc/v4_9_3a/Linux64bit+3.10-2.17/lib64
$L/gcc/v4_9_3a/Linux64bit+3.10-2.17/lib
$L/gcc/v4_9_3a/Linux64bit+2.6-2.12/lib64
$L/gcc/v4_9_3a/Linux64bit+2.6-2.12/lib
$P/lib"
for s in $SYSLIBS; do CHAIN="$CHAIN
$s"; done

echo "utc $(date -u +%FT%TZ)"; echo "node $(hostname)"
[ -d "$NS" ] && [ -f "$BIN" ] || { echo "STOP N1's namespace or binary is absent: $BIN"; exit 9; }
echo "== chain (search order; first hit wins; the shim first, as setup_nuwro.sh:38)"
printf '%s\n' "$CHAIN" | while read -r d; do [ -n "$d" ] && echo "$([ -d "$d" ] && echo present || echo absent) $d"; done

needed_of() { timeout 60 readelf -d "$1" 2>/dev/null | sed -nE 's/.*\(NEEDED\).*\[(.*)\].*/\1/p'; }
in_chain() { printf '%s\n' "$CHAIN" | grep -qxF "$1"; }

echo "== binary RPATH/RUNPATH (reported; not followed)"
RP=$(timeout 60 readelf -d "$BIN" 2>/dev/null | grep -E '\((RPATH|RUNPATH)\)' | head -n 20)
if [ -n "$RP" ]; then
  printf '%s\n' "$RP"
  printf '%s\n' "$RP" | sed -nE 's/.*\[(.*)\].*/\1/p' | tr ':' '\n' | while read -r r; do
    [ -n "$r" ] || continue; in_chain "$r" && echo "rpath in-chain $r" || echo "rpath OUT-OF-CHAIN $r (not followed)"
  done
else
  echo "no RPATH or RUNPATH"
fi

echo "== closure (name <- parent)"
queue=""; for x in $(needed_of "$BIN"); do queue="$queue $x|nuwro"; done
seen=" "; bad=""; n=0
while [ -n "$queue" ]; do
  next=""
  for item in $queue; do
    lib=${item%%|*}; par=${item#*|}
    case "$seen" in *" $lib "*) continue;; esac
    seen="$seen$lib "; n=$((n + 1)); hit=""; hd=""
    while read -r d; do [ -n "$d" ] && [ -e "$d/$lib" ] && { hit="$d/$lib"; hd=$d; break; }; done <<< "$CHAIN"
    if [ -z "$hit" ]; then echo "MISSING $lib <- $par"; bad="$bad $lib(MISSING)"; continue; fi
    if [ "$hd" = "$SHIM" ] && ! printf '%s' "$lib" | grep -qE "$WHITE"; then
      echo "OUT-OF-POLICY $lib <- $par -> $hit (not one of the README's four shim libraries)"; bad="$bad $lib(OUT-OF-POLICY)"; continue
    fi
    k=$(timeout 60 file -L "$hit" 2>&1 | head -n 1)
    if ! printf '%s' "$k" | grep -q 'ELF 64-bit LSB'; then echo "NON-ELF $lib <- $par -> $hit : $k"; bad="$bad $lib(NON-ELF)"; continue; fi
    if ! printf '%s' "$k" | grep -q 'x86-64'; then echo "WRONG-ARCH $lib <- $par -> $hit : $k"; bad="$bad $lib(WRONG-ARCH)"; continue; fi
    echo "FOUND $lib <- $par -> $hit"
    if [ "$hd" = "$SHIM" ]; then
      echo "  SHIM $lib readlink $(readlink "$hit" 2>&1 | head -n 1)"
      echo "  SHIM $lib file -L $k"
      echo "  SHIM $lib sha256 $(timeout 60 sha256sum "$hit" 2>&1 | cut -d' ' -f1)"
      echo "  SHIM $lib needed $(needed_of "$hit" | tr '\n' ' ')"
    fi
    case "$hit" in "$L"/root/*|"$L"/pythia/*|"$L"/gcc/*|"$SHIM"/*)
      for x in $(needed_of "$hit"); do next="$next $x|$lib"; done;;
    esac
  done
  queue=$next
done
echo "closure names $n"
if [ "$n" -eq 0 ]; then
  echo "VERDICT FAIL (empty NEEDED closure)"
elif [ -n "$bad" ]; then
  echo "VERDICT FAIL:$bad"
else
  echo "VERDICT PASS ($n names, all ELF 64-bit x86-64 in the allowed chain; shim names within the README's four)"
fi
echo "utc-end $(date -u +%FT%TZ)"
