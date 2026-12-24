# The S3 gate (a) model-card probe of GDNu2001a00000 (DIR-RULING-S3-GATEA-1219; scope DIR-RULING-S3-GATEA-PROBE-SCOPE-1219):
# the remote part, fed to `/bin/bash -s probe` on one Perlmutter login node by connect_gdnu_probe.sh, in FDBIAS probe-c's
# form (its cfg2-remote.sh, run 2). Everything it reads is on CVMFS, in the PUBLIC GENIE-Generator v3_04_00 config tree
# (the tree probe-c read for G18_10a) and in genie_xsec v3_04_00. It reads:
#   1. the larsoft repository's revision (getfattr);
#   2. GDNu20_01a's configuration directory: its listing, and the contents of the NAMED files ModelConfiguration.xml,
#      TuneGeneratorList.xml and CommonParam.xml, each only if a regular file (not a link); then each subdirectory that
#      listing names (at most MAXSUB, each a plain directory, not a link): its listing and the same three named files;
#   3. the NO-LLM key diff: for each CMC the ruling excludes (EXCLUDED), its ModelConfiguration.xml against GDNu20_01a's,
#      printing ONLY the <param name> keys whose values differ or that one side lacks, then a count line. No value and
#      no other byte of either file is printed: an excluded CMC's file is never shown (no one reads G18_02a's or
#      G21_11a's by eye; the ruling);
#   4. the listing of genie_xsec v3_04_00's GDNu2001a00000-k120-e200 directory (a listing only: no file in it is read).
# Every command runs under `timeout 60`; printed output is bounded by `head`. No find, no glob, no spline or data file,
# nothing written anywhere, never the covfix-pg private products.
set -u
export LC_ALL=C
[ "${1:-}" = probe ] || { echo "PROBE-USAGE: expected the one argument probe"; exit 2; }
# --- environment-bound constants (the test rewrites only this block)
R=/cvmfs/larsoft.opensciencegrid.org
G=$R/products/genie/v3_04_00/Linux64bit+3.10-2.17-c7-prof/GENIE-Generator/config
X=$R/products/genie_xsec/v3_04_00/NULL/GDNu2001a00000-k120-e200
# --- end of the block
C=$G/GDNu20_01a
EXCLUDED="AR23_20i G18_10a G18_02a G21_11a"
MAXSUB=8
NAMED="ModelConfiguration.xml TuneGeneratorList.xml CommonParam.xml"

run() {  # run <label> <command...>: the label, the bounded output, the rc
  echo "== $1"; shift
  timeout 60 "$@" 2>&1 | head -n "${HEADN:-300}"
  echo "rc=${PIPESTATUS[0]}"
}

named() {  # named <dir>: cat each NAMED file that is a regular file and not a link; say which are absent or links
  local x
  for x in $NAMED; do
    if [ -L "$1/$x" ]; then echo "== skip link $1/$x"
    elif [ -f "$1/$x" ]; then HEADN=600 run "cat $1/$x" cat -- "$1/$x"
    else echo "== absent $1/$x"
    fi
  done
}

# keydiff <a> <b>: the <param ...name="K"...> keys of two ModelConfiguration files whose values differ (after XML
# comments are removed and whitespace is collapsed; a key given twice keeps all its values, in order) or that only one
# file has. Prints "K <key>" lines, sorted, then one "S" count line, and nothing else from either file.
keydiff() {
  timeout 60 awk '
    function parse(s, m,    i, j, k, rec, head, val, name) {
      while ((i = index(s, "<!--")) > 0) {
        j = index(substr(s, i + 4), "-->")
        if (j == 0) { s = substr(s, 1, i - 1); bad++; break }
        s = substr(s, 1, i - 1) substr(s, i + 4 + j + 2)
      }
      while ((i = index(s, "<param ")) > 0) {
        s = substr(s, i)
        j = index(s, "</param>")
        if (j == 0) { bad++; break }
        rec = substr(s, 1, j - 1); s = substr(s, j + 8)
        k = index(rec, ">")
        if (k == 0) { bad++; continue }
        head = substr(rec, 1, k - 1); val = substr(rec, k + 1)
        if (!match(head, / name="[^"]*"/)) { bad++; continue }
        name = substr(head, RSTART + 7, RLENGTH - 8)
        gsub(/[ \t\r\n]+/, " ", val); sub(/^ /, "", val); sub(/ $/, "", val)
        m[name] = (name in m) ? m[name] "\037" val : val
        n[FILEN]++
      }
    }
    FNR == 1 { f++ }
    { t[f] = t[f] $0 "\n" }
    END {
      if (f != 2) { print "S keydiff-error files-read " f; exit 3 }
      FILEN = 1; parse(t[1], a); FILEN = 2; parse(t[2], b)
      for (x in a) if (!(x in b) || a[x] != b[x]) d[x] = 1
      for (x in b) if (!(x in a)) d[x] = 1
      c = 0; for (x in d) { print "K " x; c++ }
      print "S params-a " (n[1] + 0) " params-b " (n[2] + 0) " differing-keys " c " unparsed " (bad + 0)
    }' "$1" "$2"
}

echo "utc $(date -u +%FT%TZ)"
echo "node $(hostname)"
run "revision larsoft" getfattr -n user.revision "$R"
HEADN=100 run "ls -la $C" ls -la -- "$C"
named "$C"
n=0
while IFS= read -r s; do
  case "$s" in ''|.|..) continue ;; esac
  [ -d "$C/$s" ] && [ ! -L "$C/$s" ] || continue
  n=$((n + 1))
  [ "$n" -le "$MAXSUB" ] || { echo "== more than $MAXSUB subdirectories: stopped"; break; }
  HEADN=100 run "ls -la $C/$s" ls -la -- "$C/$s"
  named "$C/$s"
done < <(timeout 60 ls -1A -- "$C" 2>/dev/null | head -n 100)
echo "subdirectories $n"
A=$C/ModelConfiguration.xml
for e in $EXCLUDED; do
  B=$G/$e/ModelConfiguration.xml
  echo "== keydiff GDNu20_01a $e"
  if [ -L "$A" ] || [ ! -f "$A" ] || [ ! -s "$A" ]; then echo "S keydiff-refused GDNu20_01a file not a non-empty regular file"
  elif [ -L "$B" ] || [ ! -f "$B" ] || [ ! -s "$B" ]; then echo "S keydiff-refused $e file not a non-empty regular file"
  else
    keydiff "$A" "$B" | sort | head -n 400
    echo "rc=${PIPESTATUS[0]}"
  fi
done
HEADN=100 run "ls -la $X" ls -la -- "$X"
echo "utc-end $(date -u +%FT%TZ)"
echo "PROBE DONE"
