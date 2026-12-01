# FDBIAS V3-early, NuWro 17.01 N1b (the director's GO of 2026-11-30): a flavour-correct, READ-ONLY re-resolution of
# the NuWro 17.01 binary's shared libraries, fed to `bash -s` on one Perlmutter login node by connect-n1b.sh.
# It downloads nothing and writes nothing anywhere: it reads N1's namespace and /cvmfs, and prints. It never executes
# the binary or any library, and never uses ldd. Every call is bounded by `timeout` and `head`.
#   1. Refuses (rc 9) unless N1's namespace and the binary exist.
#   2. Reports the binary's RPATH/RUNPATH (readelf -d) and flags any entry outside the allowed chain; it does not follow it.
#   3. Resolves each NEEDED name ONLY in the e10:prof chain's Linux directories, in this order (first hit wins):
#        root v6_06_08 Linux64bit+3.10-2.17-e10-nu-prof/lib, then Linux64bit+2.6-2.12-e10-nu-prof/lib;
#        pythia v6_4_28e Linux64bit+3.10-2.17-gcc493a-prof/lib, then Linux64bit+2.6-2.12-gcc493a-prof/lib;
#        gcc v4_9_3a Linux64bit+3.10-2.17/lib64, /lib, then Linux64bit+2.6-2.12/lib64, /lib;
#        the product's own lib; /lib64; /usr/lib64.
#      Debug and Darwin flavours never count: a name found only there is MISSING.
#   4. `file -L` on every hit must say ELF 64-bit LSB and x86-64; otherwise the hit is NON-ELF or WRONG-ARCH.
#   5. Transitive closure: every hit in a root, pythia or gcc directory is read with readelf -d and its NEEDED names are
#      resolved the same way, until no new name appears.
#   6. VERDICT PASS only if the closure is non-empty and every name resolves to an ELF 64-bit x86-64 file in an allowed
#      directory. Anything else is FAIL, with the list.
set -u
export LC_ALL=C
NS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
L=/cvmfs/larsoft.opensciencegrid.org/products
SYSLIBS="/lib64 /usr/lib64"
if [ -n "${FDBIAS_N1B_TEST_ROOT:-}" ]; then       # the local harness only; ssh passes no environment
  NS=$FDBIAS_N1B_TEST_ROOT/ns; L=$FDBIAS_N1B_TEST_ROOT/cvmfs; SYSLIBS="$FDBIAS_N1B_TEST_ROOT/lib64 $FDBIAS_N1B_TEST_ROOT/usr/lib64"
fi
P=$NS/products/nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof
BIN=$P/bin/nuwro
CHAIN="$L/root/v6_06_08/Linux64bit+3.10-2.17-e10-nu-prof/lib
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
echo "== chain (search order; first hit wins)"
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

echo "== closure"
queue=$(needed_of "$BIN"); seen=" "; bad=""; n=0
while [ -n "$queue" ]; do
  next=""
  for lib in $queue; do
    case "$seen" in *" $lib "*) continue;; esac
    seen="$seen$lib "; n=$((n + 1)); hit=""
    while read -r d; do [ -n "$d" ] && [ -e "$d/$lib" ] && { hit="$d/$lib"; break; }; done <<< "$CHAIN"
    if [ -z "$hit" ]; then echo "MISSING $lib"; bad="$bad $lib(MISSING)"; continue; fi
    k=$(timeout 60 file -L "$hit" 2>&1 | head -n 1)
    if ! printf '%s' "$k" | grep -q 'ELF 64-bit LSB'; then echo "NON-ELF $lib -> $hit : $k"; bad="$bad $lib(NON-ELF)"; continue; fi
    if ! printf '%s' "$k" | grep -q 'x86-64'; then echo "WRONG-ARCH $lib -> $hit : $k"; bad="$bad $lib(WRONG-ARCH)"; continue; fi
    echo "FOUND $lib -> $hit"
    case "$hit" in "$L"/root/*|"$L"/pythia/*|"$L"/gcc/*) next="$next $(needed_of "$hit")";; esac
  done
  queue=$next
done
echo "closure names $n"
if [ "$n" -eq 0 ]; then
  echo "VERDICT FAIL (empty NEEDED closure)"
elif [ -n "$bad" ]; then
  echo "VERDICT FAIL:$bad"
else
  echo "VERDICT PASS ($n names, all ELF 64-bit x86-64 in the allowed chain)"
fi
echo "utc-end $(date -u +%FT%TZ)"
