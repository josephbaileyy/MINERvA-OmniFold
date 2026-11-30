# FDBIAS V3 config-only follow-up (probe-c): the remote part, fed to `bash -s` on one Perlmutter login node by
# connect-cfg.sh. Directory listings, and the contents of NAMED configuration files only (GENIE tune
# ModelConfiguration / UserPhysicsOptions XML, UPS table files), each under `timeout 60` and `head`. No data file, no
# spline, no find, nothing written on the cluster. A missing path prints its rc and the script goes on.
set -u
export LC_ALL=C
L=/cvmfs/larsoft.opensciencegrid.org/products
N=/cvmfs/nova.opensciencegrid.org/externals
# G18_02a and G21_11a are left out: they are COVFIX's sealed validation truths, and option B does not need them.
TUNES="G00_00b G18_01a G18_01b G18_02b G18_10a G18_10b G18_10i G18_10j G21_11b AR23_20i AR25_20i AR25_22i"

run() {  # run <label> <command...>: the label, the bounded output, the rc
  echo "== $1"; shift
  timeout 60 "$@" 2>&1 | head -n "${HEADN:-300}"
  echo "rc=${PIPESTATUS[0]}"
}

echo "utc $(date -u +%FT%TZ)"
echo "node $(hostname)"
for r in larsoft.opensciencegrid.org nova.opensciencegrid.org; do
  run "revision $r" getfattr -n user.revision "/cvmfs/$r"
done

# 1. GENIE: the UPS table (it defines where $GENIE and its config live) and the product layout, for the build's
#    v2_12_10c and two v3 releases.
for v in v2_12_10c v3_04_00 v3_06_02h; do
  run "1 ls genie/$v" ls -1 "$L/genie/$v"
  run "1 table genie/$v" cat "$L/genie/$v/ups/genie.table"
  for f in "$L/genie/$v"/Linux64bit*prof; do
    [ -d "$f" ] || continue
    run "1 ls $f" ls -1 "$f"
    for c in "$f/config" "$f/genie/config" "$f/share/genie/config" "$f/source/config"; do
      [ -d "$c" ] || continue
      HEADN=400 run "1 ls config $c" ls -1 "$c"
      # 2. the named model configurations
      for t in $TUNES; do
        [ -d "$c/$t" ] || continue
        run "2 ls $c/$t" ls -1 "$c/$t"
        for x in ModelConfiguration.xml TuneGeneratorList.xml CommonParam.xml; do
          [ -f "$c/$t/$x" ] && HEADN=400 run "2 cat $c/$t/$x" cat "$c/$t/$x"
        done
      done
      # 3. the build's v2 configuration: the physics options and the generator lists
      for x in UserPhysicsOptions.xml EventGeneratorListAssembler.xml; do
        [ -f "$c/$x" ] && HEADN=600 run "3 cat $c/$x" cat "$c/$x"
      done
    done
    break
  done
done

# 4. genie_phyopt: what it holds, two levels.
run "4 ls genie_phyopt" ls -1 "$L/genie_phyopt"
for d in "$L"/genie_phyopt/v*; do
  [ -d "$d" ] || continue
  run "4 ls $d" ls -1 "$d"
done

# 5. GiBUU on NOvA externals: each version's top level and one level below, and its table.
for v in v2016 v2019; do
  run "5 ls gibuu/$v" ls -1 "$N/gibuu/$v"
  run "5 table gibuu/$v" cat "$N/gibuu/$v/ups/gibuu.table"
  for d in "$N/gibuu/$v"/*; do
    [ -d "$d" ] || continue
    run "5 ls $d" ls -1 "$d"
  done
done

# 6. NuWro v21_09_1 on larsoft (the build's): the table and one level inside each flavour.
run "6 table nuwro/v21_09_1" cat "$L/nuwro/v21_09_1/ups/nuwro.table"
for f in "$L/nuwro/v21_09_1"/Linux64bit*; do
  [ -d "$f" ] || continue
  run "6 ls $f" ls -1 "$f"
done

echo "utc-end $(date -u +%FT%TZ)"
