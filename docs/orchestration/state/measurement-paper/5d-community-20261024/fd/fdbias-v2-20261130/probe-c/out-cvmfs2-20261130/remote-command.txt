# FDBIAS V3 config-only follow-up (probe-c, run 2): the corrected remote part, fed to `bash -s` on one Perlmutter
# login node by connect-cfg2.sh. Run 1 (cfg-remote.sh e962ca3b) found from each release's UPS table that $GENIE is
# <flavour>/GENIE-Generator (v3) or <flavour>/GENIE_R21210 (v2_12_10c), so the configuration is $GENIE/config. This
# script reads exactly those directories: listings, and the contents of NAMED configuration files only, each under
# `timeout 60` and `head`. No data file, no spline, no find, nothing written on the cluster.
set -u
export LC_ALL=C
L=/cvmfs/larsoft.opensciencegrid.org/products/genie
# G18_02a and G21_11a are left out: they are COVFIX's sealed validation truths, and option B does not need them.
TUNES="G00_00b G18_01a G18_01b G18_02b G18_10a G18_10b G18_10i G18_10j G21_11b AR23_20i AR25_20i AR25_22i"
CONFIGS="$L/v2_12_10c/Linux64bit+2.6-2.12-c2-prof/GENIE_R21210/config
$L/v3_04_00/Linux64bit+3.10-2.17-c7-prof/GENIE-Generator/config
$L/v3_06_02h/Linux64bit+3.10-2.17-e28-prof/GENIE-Generator/config"

run() {  # run <label> <command...>: the label, the bounded output, the rc
  echo "== $1"; shift
  timeout 60 "$@" 2>&1 | head -n "${HEADN:-300}"
  echo "rc=${PIPESTATUS[0]}"
}

echo "utc $(date -u +%FT%TZ)"
echo "node $(hostname)"
run "revision larsoft" getfattr -n user.revision /cvmfs/larsoft.opensciencegrid.org
while read -r c; do
  [ -n "$c" ] || continue
  HEADN=400 run "1 ls $c" ls -1 "$c"
  # 2. the named tune configurations (v3)
  for t in $TUNES; do
    [ -d "$c/$t" ] || continue
    run "2 ls $c/$t" ls -1 "$c/$t"
    for x in ModelConfiguration.xml TuneGeneratorList.xml CommonParam.xml; do
      [ -f "$c/$t/$x" ] && HEADN=400 run "2 cat $c/$t/$x" cat "$c/$t/$x"
    done
  done
  # 3. the top-level model selection files (v3) and the build's physics options (v2)
  for x in ModelConfiguration.xml TuneGeneratorList.xml UserPhysicsOptions.xml EventGeneratorListAssembler.xml; do
    [ -f "$c/$x" ] && HEADN=600 run "3 cat $c/$x" cat "$c/$x"
  done
done <<< "$CONFIGS"
echo "utc-end $(date -u +%FT%TZ)"
