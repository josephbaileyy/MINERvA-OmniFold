#!/bin/bash
# Runs INSIDE a throwaway Linux container (harness.sh starts it) with tmpfs at /pscratch and /global, so the probe's
# real paths exist and nothing outside the container is touched. /code holds the six files at their pins.
# MODE full (python 3.11 + numpy): normal, mutant and EPERM cases, cleanup cases.  MODE py36: 3.6 compatibility.
set -u
MODE=${1:?}
P=/pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201
CFSR=/global/cfs/cdirs/m3246/josephrb/cov2d-noatime-probe-20261201
NS=/pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201
pass=0; fail=0
chk() { if [ "$2" = 0 ]; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
row() { grep -P "^$1\t$2\t$3\t" /out/table.tsv | cut -f5; }   # node fs path -> verdict
expect() { v=$(row "$1" "$2" "$3"); [ "$v" = "$4" ]; chk "$1 $2 $3 = $4 (got ${v:-none})" $?; }
mkdir -p /pscratch/sd/j/josephrb /global/cfs/cdirs/m3246/josephrb /out
deploy() {   # as the driver's step 2, with cp in place of ssh cat; $1 = directory of code to install
  mkdir -m 700 $P $P/code $P/out $P/code/ibuchi $P/code/ibuchi/nd-unfolding
  for f in noatime_probe.py probe-node.sh cov2dprobe.sbatch ibucov_f_remote.py \
           ibuchi/nd-unfolding/eavail139_patch.py ibuchi/nd-unfolding/eavail_pion_mass.py; do cp "$1/$f" "$P/code/$f"; done
}
PY=$(command -v python3)
export COV2D_PROBE_PY=$PY COV2D_PROBE_WAIT=1
if [ "$MODE" = py36 ]; then
  export COV2D_PROBE_CONDA=/nonexistent/python
  deploy /code
  $PY -I -B $P/code/noatime_probe.py setup login > /out/setup.txt 2>&1; chk "py36 setup rc 0" $?
  [ "$(grep -c '^SETUP' /out/setup.txt)" = 8 ]; chk "py36 setup made 8 files" $?
  bash $P/code/probe-node.sh login > /out/node-login.txt 2>&1
  $PY -I -B $P/code/noatime_probe.py sweep login > /out/sweep.txt 2>&1
  $PY -I -B /code/noatime_probe.py classify /out > /out/classify.txt 2>&1; chk "py36 classify rc 0" $?
  for fs in cfs pscratch; do
    expect login $fs plain-control DETECTED; expect login $fs own-open SAFE
    expect login $fs ibucov_f_remote.stage SAFE; expect login $fs eavail139_patch.read_noatime NOT-RUN
  done
  $PY -I -B $P/code/noatime_probe.py cleanup > /out/cleanup.txt 2>&1; chk "py36 cleanup rc 0" $?
  [ ! -e $P ] && [ ! -e $CFSR ] && [ ! -e $NS ]; chk "py36 cleanup removed all three roots" $?
  echo "harness py36: $pass passed, $fail failed"; [ $fail = 0 ]; exit $?
fi

export COV2D_PROBE_CONDA=$PY
# mutants for the dtn label: each code path loses O_NOATIME (the classifier must call all three UNSAFE)
mkdir -p /mut/ibuchi/nd-unfolding; cp -r /code/. /mut/
sed -i 's/flags |= na | os.O_NOFOLLOW/flags |= os.O_NOFOLLOW/' /mut/noatime_probe.py
sed -i 's/return os.O_RDONLY | na | os.O_NOFOLLOW/return os.O_RDONLY | os.O_NOFOLLOW/' /mut/ibucov_f_remote.py
sed -i 's/return os.O_RDONLY | na | os.O_NOFOLLOW/return os.O_RDONLY | os.O_NOFOLLOW/' /mut/ibuchi/nd-unfolding/eavail139_patch.py
for f in noatime_probe.py ibucov_f_remote.py ibuchi/nd-unfolding/eavail139_patch.py; do
  ! cmp -s /code/$f /mut/$f; chk "mutant differs: $f" $?
done

# case 1: setup refuses an existing root, then a clean setup
mkdir -p $CFSR; deploy /code
$PY -I -B $P/code/noatime_probe.py setup login dtn compute > /out/setup-refused.txt 2>&1; r=$?
[ $r = 9 ] && grep -q 'exists; setup never reuses' /out/setup-refused.txt; chk "setup refuses an existing probe root (rc $r)" $?
rmdir $CFSR
$PY -I -B $P/code/noatime_probe.py setup login dtn compute > /out/setup.txt 2>&1; chk "setup rc 0" $?
[ "$(grep -c '^SETUP' /out/setup.txt)" = 24 ]; chk "setup made 24 files" $?
$PY -I -B $P/code/noatime_probe.py read-own /etc/hostname > /out/notprobe.txt 2>&1; r=$?
[ $r = 9 ]; chk "read-own refuses a file outside the probe roots (rc $r)" $?

# case 2: login, the real code
bash $P/code/probe-node.sh login > /out/node-login.txt 2>&1
# case 3: dtn, the three mutants installed in place of the real code
for f in noatime_probe.py ibucov_f_remote.py ibuchi/nd-unfolding/eavail139_patch.py; do cp /mut/$f $P/code/$f; done
bash $P/code/probe-node.sh dtn > /out/node-dtn.txt 2>&1
for f in noatime_probe.py ibucov_f_remote.py ibuchi/nd-unfolding/eavail139_patch.py; do cp /code/$f $P/code/$f; done
# case 4: compute, read as uid 65534 (not the owner, no CAP_FOWNER): O_NOATIME opens must fail with EPERM
chmod 755 $P $CFSR $P/compute $CFSR/compute $P/code $P/code/ibuchi $P/code/ibuchi/nd-unfolding /pscratch/sd/j/josephrb \
  /global/cfs/cdirs/m3246/josephrb; chmod 644 $P/compute/* $CFSR/compute/* $P/shas.tsv $P/code/*.py $P/code/*.sh \
  $P/code/ibuchi/nd-unfolding/*.py; chmod 777 $NS
setpriv --reuid=65534 --regid=65534 --clear-groups env HOME=/tmp COV2D_PROBE_PY=$PY COV2D_PROBE_CONDA=$PY \
  COV2D_PROBE_WAIT=1 bash $P/code/probe-node.sh compute > /out/node-compute.txt 2>&1
$PY -I -B $P/code/noatime_probe.py sweep login dtn compute > /out/sweep.txt 2>&1
$PY -I -B /code/noatime_probe.py classify /out > /out/classify.txt 2>&1; chk "classify rc 0" $?
for fs in cfs pscratch; do
  expect login $fs plain-control DETECTED
  expect login $fs own-open SAFE
  expect login $fs ibucov_f_remote.stage SAFE
  expect login $fs eavail139_patch.read_noatime SAFE
  expect dtn $fs plain-control DETECTED
  expect dtn $fs own-open UNSAFE
  expect dtn $fs ibucov_f_remote.stage UNSAFE
  expect dtn $fs eavail139_patch.read_noatime UNSAFE
  expect compute $fs plain-control DETECTED
  expect compute $fs own-open REFUSED
  expect compute $fs ibucov_f_remote.stage REFUSED
  expect compute $fs eavail139_patch.read_noatime REFUSED
done
grep -q 'ERRNO 1' /out/node-compute.txt; chk "the EPERM case reports errno 1" $?

# case 5: a control that cannot detect (atime already newer than mtime and fresh) makes SAFE impossible
python3 - <<'EOF'
import sys
sys.path.insert(0, "/code")
import noatime_probe as npb, os, shutil
src = "/out"; dst = "/out-nodetect"
shutil.rmtree(dst, ignore_errors=True); shutil.copytree(src, dst)
t = open(dst + "/node-login.txt").read().splitlines()
out = []
for line in t:
    f = line.split("\t")
    if f[0] == "READ" and f[1] == "plain":
        f[5] = f[4]          # the control's atime did not move
        line = "\t".join(f)
    if f[0] == "STAT" and f[3] == "ctrl.bin" and len(f) >= 9:
        f[8] = str(npb.OLD_NS); line = "\t".join(f)
    out.append(line)
open(dst + "/node-login.txt", "w").write("\n".join(out) + "\n")
s = [l for l in open(dst + "/sweep.txt").read().splitlines()]
s = ["\t".join(f[:8] + [str(npb.OLD_NS)]) if (f[0] == "STAT" and f[2] == "login" and f[3] == "ctrl.bin") else l
     for l, f in ((l, l.split("\t")) for l in s)]
open(dst + "/sweep.txt", "w").write("\n".join(s) + "\n")
EOF
$PY -I -B /code/noatime_probe.py classify /out-nodetect > /dev/null 2>&1
v=$(grep -P '^login\tcfs\town-open\t' /out-nodetect/table.tsv | cut -f5); [ "$v" = INCONCLUSIVE ]
chk "an undetecting control turns own-open SAFE into INCONCLUSIVE (got $v)" $?
v=$(grep -P '^login\tcfs\tplain-control\t' /out-nodetect/table.tsv | cut -f5); [ "$v" = NOT-DETECTED ]
chk "the doctored control reads NOT-DETECTED (got $v)" $?

# case 6: cleanup leaves an unknown file and says so; then a second cleanup after removing it empties everything
touch $P/out/unexpected.txt
$PY -I -B $P/code/noatime_probe.py cleanup > /out/cleanup1.txt 2>&1; r=$?
[ $r = 9 ] && grep -q "^LEFT	$P/out	unexpected.txt" /out/cleanup1.txt && [ -e $P/out/unexpected.txt ]
chk "cleanup leaves an unknown file in place and exits 9 (rc $r)" $?
[ ! -e $CFSR ] && [ ! -e $NS ]; chk "cleanup still removed the CFS root and the namespace" $?
rm $P/out/unexpected.txt
$PY -I -B /code/noatime_probe.py cleanup > /out/cleanup2.txt 2>&1; r=$?   # the first cleanup removed the installed copy
[ $r = 0 ] && [ ! -e $P ]; chk "a second cleanup empties the pscratch root (rc $r)" $?
echo "harness full: $pass passed, $fail failed"; [ $fail = 0 ]
