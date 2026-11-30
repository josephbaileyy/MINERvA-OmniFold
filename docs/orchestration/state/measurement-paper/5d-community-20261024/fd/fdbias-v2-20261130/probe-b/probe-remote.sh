# FDBIAS V3 option B availability probe: the remote listing (FDBIAS-DECLARATION rev 1 §4.1, O-3).
# Fed to `bash -s` on one Perlmutter login node by connect-probe.sh. Directory listings and CVMFS extended attributes
# only: no file is opened for reading, nothing is written on the cluster, no find, no stat of a data file.
# Every listing is bounded by `timeout 60` and `head`. A failing listing prints its rc and the probe goes on.
set -u
export LC_ALL=C
L=/cvmfs/larsoft.opensciencegrid.org/products
N=/cvmfs/nova.opensciencegrid.org/externals

run() {  # run <label> <command...>: print the label, the bounded output and the rc
  echo "== $1"; shift
  timeout 60 "$@" 2>&1 | head -n 400
  echo "rc=${PIPESTATUS[0]}"
}

echo "utc $(date -u +%FT%TZ)"
echo "node $(hostname)"

# 1. Which repositories this client has mounted (autofs lists only mounted ones), and the two used below.
run "1 ls /cvmfs" ls -1 /cvmfs
for r in larsoft.opensciencegrid.org nova.opensciencegrid.org; do
  for a in user.fqrn user.revision user.root_hash; do
    run "1 getfattr $a $r" getfattr -n "$a" "/cvmfs/$r"
  done
done

# 2. larsoft products: the product names, then the generator products' versions.
run "2 ls larsoft products" ls -1 "$L"
for p in nuwro genie genie_xsec gibuu neut; do
  run "2 ls larsoft $p" ls -1 "$L/$p"
done

# 3. GENIE v3 spline tune directories, one per version (session 1 of 11-24 listed v3_04_00 only).
for v in v3_00_02 v3_00_04 v3_00_04a v3_00_04_ub2 v3_02_00 v3_06_00 v3_06_02_sbn1 v3_06_02_sbn2; do
  run "3 ls genie_xsec $v/NULL" ls -1 "$L/genie_xsec/$v/NULL"
done

# 4. NuWro: each version's flavour directories and, one level down, their data directory's file names
#    (the shipped parameter files and nuclear-model tables are named there).
for d in "$L"/nuwro/v*; do
  [ -d "$d" ] || continue
  run "4 ls $d" ls -1 "$d"
  for f in "$d"/Linux64bit*; do
    [ -d "$f" ] || continue
    run "4 ls $f/data" ls -1 "$f/data"
  done
done

# 5. NOvA externals: the product names, and GiBUU's versions.
run "5 ls nova externals" ls -1 "$N"
run "5 ls nova externals gibuu" ls -1 "$N/gibuu"

echo "utc-end $(date -u +%FT%TZ)"
