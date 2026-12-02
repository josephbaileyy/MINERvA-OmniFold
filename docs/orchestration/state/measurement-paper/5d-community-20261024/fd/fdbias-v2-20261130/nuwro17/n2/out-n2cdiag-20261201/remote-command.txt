# FDBIAS V3-early, NuWro 17.01 N2c-diag (the director's ruling of 2026-12-01, after N2b's PREFLIGHT-FAIL): READ-ONLY.
# Fed to `bash -s` on one Perlmutter login node by connect-n2cdiag.sh. It decides N2c's design (route (a): no $HOME
# write; libpcre.so.0 pinned; liblzma.so.0 from the SL6 container's lib dir). It writes nothing, sources no setup
# script, and never executes NuWro or any library (readelf and file only read). It:
#   1. lists liblzma.so.0* and libpcre.so.0* (ls -la, sha256, file -L, readelf -d NEEDED/RPATH/RUNPATH of each regular
#      file or link target) in the container's lib64 and usr/lib64, and in /lib64 and /usr/lib64;
#   2. prints readelf -d NEEDED/RPATH/RUNPATH of both ROOT v6_06_08 libCore.so builds (2.6-2.12 and 3.10-2.17);
#   3. lists $HOME/.genie_compatlibs (ls -la, and each entry's readlink);
#   4. for each of N2b's 54 closure names (make_n2cdiag.py takes them from out-n2b-fetch-20261201/listing.out), says
#      whether the name exists in the container's lib64 or usr/lib64: what an appended container dir could shadow,
#      since ld.so searches every LD_LIBRARY_PATH entry before /lib64 and /usr/lib64.
set -u
export LC_ALL=C
C=/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3
L=/cvmfs/larsoft.opensciencegrid.org/products
SYS="/lib64 /usr/lib64"
SHIM=$HOME/.genie_compatlibs
if [ -n "${FDBIAS_N2CDIAG_TEST_ROOT:-}" ]; then     # the local harness only; ssh passes no environment
  T=$FDBIAS_N2CDIAG_TEST_ROOT; C=$T/container; L=$T/cvmfs; SYS="$T/lib64 $T/usr/lib64"; SHIM=$T/home/.genie_compatlibs
fi
NAMES="ld-linux-x86-64.so.2 libCore.so libEG.so libEGPythia6.so libGeom.so libGpad.so libGraf.so libGraf3d.so libHist.so libMathCore.so libMatrix.so libMinuit.so libMultiProc.so libNet.so libPhysics.so libPostscript.so libPythia6.so libRIO.so libRint.so libThread.so libTree.so libTreePlayer.so libVMC.so libbrotlicommon.so.1 libbrotlidec.so.1 libbz2.so.1 libc.so.6 libcom_err.so.2 libcrypt.so.1 libcrypto.so.10 libcrypto.so.3 libdl.so.2 libfreetype.so.6 libgcc_s.so.1 libgfortran.so.3 libgssapi_krb5.so.2 libjitterentropy.so.3 libk5crypto.so.3 libkeyutils.so.1 libkrb5.so.3 libkrb5support.so.0 liblzma.so.0 libm.so.6 libpcre.so.0 libpcre2-8.so.0 libpng16.so.16 libpthread.so.0 libquadmath.so.0 libresolv.so.2 librt.so.1 libselinux.so.1 libssl.so.10 libstdc++.so.6 libz.so.1"
dyn() { timeout 60 readelf -d "$1" 2>&1 | grep -E '\((NEEDED|RPATH|RUNPATH)\)' | head -n 80; echo "readelf rc ${PIPESTATUS[0]}"; }
echo "utc $(date -u +%FT%TZ)"; echo "node $(hostname)"

echo "== 1 liblzma.so.0* and libpcre.so.0*"
for d in "$C/lib64" "$C/usr/lib64" $SYS; do
  echo "-- $d"
  n=0
  for f in "$d"/liblzma.so.0* "$d"/libpcre.so.0*; do
    { [ -e "$f" ] || [ -L "$f" ]; } || continue; n=$((n + 1))
    echo "--- $(ls -la "$f" 2>&1)"
    echo "    readlink -f $(readlink -f "$f" 2>&1)"
    echo "    sha256 $(sha256sum "$f" 2>/dev/null | cut -d' ' -f1)"
    echo "    file -L $(timeout 60 file -L "$f" 2>&1 | head -n 1)"
    dyn "$f" | sed 's/^/    /'
  done
  echo "matches $n"
done

echo "== 2 libCore.so, both builds"
for fl in Linux64bit+2.6-2.12-e10-nu-prof Linux64bit+3.10-2.17-e10-nu-prof; do
  f=$L/root/v6_06_08/$fl/lib/libCore.so
  echo "-- $f sha256 $(sha256sum "$f" 2>/dev/null | cut -d' ' -f1)"
  dyn "$f"
done

echo "== 3 the shim $SHIM"
ls -la "$SHIM" 2>&1 | head -n 40
for f in "$SHIM"/*; do { [ -e "$f" ] || [ -L "$f" ]; } && echo "  $(basename "$f") -> $(readlink "$f" 2>&1)"; done

echo "== 4 N2b's closure names present in the container's lib dirs"
k=0
for nm in $NAMES; do
  a=no; b=no; [ -e "$C/lib64/$nm" ] && a=yes; [ -e "$C/usr/lib64/$nm" ] && b=yes
  echo "$nm lib64=$a usr/lib64=$b"; k=$((k + 1))
done
echo "names $k"
echo "utc-end $(date -u +%FT%TZ)"
