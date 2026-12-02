# FDBIAS V3E package (a), remote side: hash the installed GENIE TuneId.h / TuneId.cxx of v3_00_04a (cov2d condition (a)).
# Fed to `timeout 120 env -u BASH_ENV -u TID_TEST_ROOT -u TID_TEST_T -u TID_TEST_HPIN -u TID_TEST_CPIN bash --norc
# --noprofile -s` by connect-tid.sh. Fixed lists only: two flavours (committed by r2) and three candidate paths per
# flavour; nothing is listed, walked or searched, and no path outside the lists is touched. No `config/` path is on any
# list. It writes nothing. Every command runs under `timeout`; every command's stderr goes to /dev/null; stdout carries
# only the closed list below (the connector checks it):
#   TID HDR v1 | TID FLAVOUR <f> | TID FILE <f> <relpath> <sha256> | TID MATCH <f> h|cxx yes|no|absent |
#   TID VERDICT PASS - | TID VERDICT HEADER-ONLY - | TID VERDICT FAIL <reason> | TID END
# Symlinks: the flavour dir and every component of every candidate path are checked with test -L first; a link is
# FAIL LINK and is never followed (test -f, test -d and sha256sum would follow it).
set -u
set -o pipefail
export LC_ALL=C
umask 077
L=/cvmfs/larsoft.opensciencegrid.org/products
T=60
H_PIN=61e3704dddb23ad021e36c6595ff4e1517db1a33c11de63dcf0aece8e679e3af   # TuneId.h at GENIE tag R-3_00_04
C_PIN=269d6395de1c7bb5f4688c7fee4eeadafd58dffae1d86097c70170170bbc93d2   # TuneId.cxx at GENIE tag R-3_00_04
if [ -n "${TID_TEST_ROOT:-}" ]; then   # harness only; the connector's remote command unsets all TID_TEST_* variables
  L=$TID_TEST_ROOT/cvmfs/products
  case "${TID_TEST_T:-}" in [1-9]) T=$TID_TEST_T ;; esac
  case "${TID_TEST_HPIN:-}" in [0-9a-f]*) H_PIN=$TID_TEST_HPIN ;; esac
  case "${TID_TEST_CPIN:-}" in [0-9a-f]*) C_PIN=$TID_TEST_CPIN ;; esac
fi
G=$L/genie/v3_00_04a
FLAVOURS="Linux64bit+3.10-2.17-c2-prof Linux64bit+3.10-2.17-e17-prof"
CANDIDATES="GENIE-Generator/src/Framework/Utils/TuneId.h include/GENIE/Framework/Utils/TuneId.h GENIE-Generator/src/Framework/Utils/TuneId.cxx"

say() { printf 'TID %s\n' "$*"; }
verdict() { say "VERDICT $1 $2"; say "END"; exit 0; }
# nolink <path>: FAIL LINK if the path is a symlink (test -f, test -d and sha256sum all follow links); reads nothing
nolink() {
  timeout "$T" test -L "$1" 2>/dev/null; r=$?
  [ "$r" -eq 1 ] && return 0
  [ "$r" -eq 0 ] && verdict FAIL LINK
  verdict FAIL TEST-ERROR
}

say "HDR v1"
for f in $FLAVOURS; do
  nolink "$G/$f"
  timeout "$T" test -d "$G/$f" 2>/dev/null || verdict FAIL FLAVOURS
  say "FLAVOUR $f"
done

anybad=0; nocand=0; withcxx=0; nocxx=0; summary=""
for f in $FLAVOURS; do
  hn=0; hbad=0; cn=0; cbad=0
  for rel in $CANDIDATES; do
    p=$G/$f/$rel
    d=$G/$f
    for c in $(printf '%s' "$rel" | tr '/' ' '); do   # every component under the flavour, the candidate itself last
      d=$d/$c
      nolink "$d"                                   # test -L first: it never follows the link
      timeout "$T" test -e "$d" 2>/dev/null || break  # absent: the rest of this path cannot exist
    done
    timeout "$T" test -f "$p" 2>/dev/null; r=$?
    [ "$r" -eq 1 ] && continue
    [ "$r" -eq 0 ] || verdict FAIL TEST-ERROR
    h=$(timeout "$T" sha256sum "$p" 2>/dev/null | cut -c1-64) || verdict FAIL HASH-ERROR
    case "$h" in ""|*[!0-9a-f]*) verdict FAIL HASH-ERROR ;; esac
    [ "${#h}" -eq 64 ] || verdict FAIL HASH-ERROR
    say "FILE $f $rel $h"
    case "$rel" in
      *.h)   hn=$((hn + 1)); [ "$h" = "$H_PIN" ] || hbad=1 ;;
      *.cxx) cn=$((cn + 1)); [ "$h" = "$C_PIN" ] || cbad=1 ;;
    esac
  done
  if [ "$hn" -eq 0 ]; then hm=absent; nocand=1; elif [ "$hbad" -eq 0 ]; then hm=yes; else hm=no; anybad=1; fi
  if [ "$cn" -eq 0 ]; then cm=absent; nocxx=1; elif [ "$cbad" -eq 0 ]; then cm=yes; withcxx=1; else cm=no; anybad=1; withcxx=1; fi
  summary="$summary$f $hm $cm
"
done
printf '%s' "$summary" | while read -r f hm cm; do
  [ -n "$f" ] || continue
  say "MATCH $f h $hm"
  say "MATCH $f cxx $cm"
done
[ "$nocand" -eq 0 ] || verdict FAIL NO-CANDIDATE
[ "$anybad" -eq 0 ] || verdict FAIL MISMATCH
if [ "$withcxx" -eq 1 ] && [ "$nocxx" -eq 1 ]; then verdict FAIL CXX-PARTIAL; fi
if [ "$withcxx" -eq 1 ]; then verdict PASS -; fi
verdict HEADER-ONLY -
