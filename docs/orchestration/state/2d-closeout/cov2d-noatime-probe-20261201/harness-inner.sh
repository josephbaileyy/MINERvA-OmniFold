#!/bin/bash
# Runs INSIDE a throwaway Linux container (harness.sh starts it) with tmpfs at /pscratch and /global, so the probe's
# real paths exist and nothing outside the container is touched. /code holds the six files at their pins.
# MODE full (python 3.11 + numpy): real code, mutants, a non-owner reader, evidence-gate negatives, path and cleanup
# cases.  MODE py36: the probe and remote.py under Python 3.6.
set -u
MODE=${1:?}
P=/pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201
CFSR=/global/cfs/cdirs/m3246/josephrb/cov2d-noatime-probe-20261201
NS=/pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201
pass=0; fail=0
chk() { if [ "$2" = 0 ]; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
# verdict of one row: node fs path [size] (table columns: node fs path interpreter size age verdict detail)
row() { awk -F'\t' -v n="$1" -v f="$2" -v p="$3" -v z="${5:-4MiB}" '$1==n && $2==f && $3==p && $5==z {print $7}' "$4"; }
expect() { v=$(row "$1" "$2" "$3" /out/table.tsv "${5:-4MiB}"); [ "$v" = "$4" ]; chk "$1 $2 $3 ${5:-4MiB} = $4 (got ${v:-none})" $?; }
mkdir -p /pscratch/sd/j/josephrb /global/cfs/cdirs/m3246/josephrb /out
make_sac() {   # the four approved SAC files, as sparse stand-ins with their exact size, atime and mtime
  python3 -c '
import os, sys
sys.path.insert(0, "/code")
import noatime_probe as npb
for n, v in npb.SAC.items():
    p, size, at, mt = v[:4]
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.truncate(size)
    os.utime(p, ns=(at, mt))
'
}
make_sac
SACDIR=/global/cfs/cdirs/m3246/josephrb/mnv-p3f-pet-fullevent-final
deploy() {   # as the driver's step 2, with cp in place of ssh cat; $1 = directory of code to install
  mkdir -m 700 $P $P/code $P/out $P/code/ibuchi $P/code/ibuchi/nd-unfolding
  for f in noatime_probe.py probe-node.sh cov2dprobe.sbatch ibucov_f_remote.py \
           ibuchi/nd-unfolding/eavail139_patch.py ibuchi/nd-unfolding/eavail_pion_mass.py; do cp "$1/$f" "$P/code/$f"; done
}
PY=$(command -v python3)
export COV2D_PROBE_PY=$PY
if [ "$MODE" = py36 ]; then
  export COV2D_PROBE_CONDA=/nonexistent/python
  deploy /code
  $PY -I -B $P/code/noatime_probe.py setup login > /out/setup.txt 2>&1; chk "py36 setup rc 0" $?
  [ "$(grep -c '^SETUP' /out/setup.txt)" = 11 ]; chk "py36 setup made 11 files (8 + 3 big)" $?
  bash $P/code/probe-node.sh login > /out/node-login.txt 2>&1; chk "py36 login node rc 0" $?
  $PY -I -B $P/code/noatime_probe.py sweep login > /out/sweep.txt 2>&1; chk "py36 sweep rc 0" $?
  $PY -I -B /code/noatime_probe.py classify /out > /out/classify.txt 2>&1; chk "py36 classify rc 0" $?
  for fs in cfs pscratch; do
    expect login $fs plain-control DETECTED-ALL; expect login $fs own-open SAFE
    expect login $fs ibucov_f_remote.stage SAFE; expect login $fs eavail139_patch.read_noatime NOT-RUN
  done
  expect login cfs ibucov_f_remote.stage SAFE 8MiB; expect login pscratch ibucov_f_remote.stage SAFE 8MiB
  expect login pscratch eavail139_patch.read_noatime NOT-RUN 8MiB
  [ "$(awk -F'\t' '$1=="login" && $5 ~ /^[0-9]+B$/' /out/table.tsv | wc -l)" = 0 ]; chk "py36: no SAC row on login (login x CFS is banned)" $?
  [ "$(cat /out/repro.txt)" = "$(printf 'REPRO dtn MISSING\nREPRO compute MISSING')" ]; chk "py36 repro.txt: both nodes MISSING (not run)" $?
  $PY -I -B $P/code/noatime_probe.py cleanup > /out/cleanup.txt 2>&1; chk "py36 cleanup rc 0" $?
  [ "$(ls $SACDIR | wc -l)" = 4 ]; chk "py36 cleanup left all four SAC files alone" $?
  [ ! -e $P ] && [ ! -e $CFSR ] && [ ! -e $NS ]; chk "py36 cleanup removed all three roots" $?
  echo "harness py36: $pass passed, $fail failed"; [ $fail = 0 ]; exit $?
fi

export COV2D_PROBE_CONDA=$PY
# mutants for the dtn label: each code path loses O_NOATIME (the classifier must call all three UNSAFE)
mkdir -p /mut; cp -r /code/. /mut/
sed -i 's/        flags |= na$/        flags |= 0/' /mut/noatime_probe.py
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
[ "$(grep -c '^SETUP' /out/setup.txt)" = 29 ]; chk "setup made 29 files (24 + 5 big)" $?
big=$(grep -P '^SETUP\tcfs\tlogin\tbigr.bin\t' /out/setup.txt | cut -f8,10,11)
[ "$big" = "$((8 << 20))	1792770770214610703	1792770770214610703" ]; chk "bigr.bin: 8 MiB here, mtime = atime = the CV's old atime ($big)" $?
$PY -I -B $P/code/noatime_probe.py read-plain $SACDIR/runEventLoopOmniFold_P3F_PET_FE_BeamAngleY_0_1B.root > /out/sacrplain.txt 2>&1; r=$?
[ $r = 9 ]; chk "read-plain refuses a remote SAC file (it is read only by remote.py) (rc $r)" $?
$PY -I -B $P/code/noatime_probe.py read-own $SACDIR/runEventLoopOmniFold_P3F_PET_FE_BeamAngleY_1_1B.root > /out/sacpown.txt 2>&1; r=$?
[ $r = 9 ]; chk "read-own refuses a SAC file (rc $r)" $?
$PY -I -B $P/code/noatime_probe.py read-plain $SACDIR/runEventLoopOmniFold_P3F_PET_FE_BeamAngleX_0_1B.root > /out/spent.txt 2>&1; r=$?
[ $r = 9 ]; chk "read-plain refuses rev 3's spent SAC file (rc $r)" $?
$PY -I -B $P/code/noatime_probe.py read-own /etc/hostname > /out/notprobe.txt 2>&1; r=$?
[ $r = 9 ] && grep -q 'closed list' /out/notprobe.txt; chk "read-own refuses a path off the closed list (rc $r)" $?
$PY -I -B $P/code/noatime_probe.py read-own $P/login/../login/own.bin > /out/dotdot.txt 2>&1; r=$?
[ $r = 9 ]; chk "read-own refuses a non-canonical spelling of a probe path (rc $r)" $?

# case 2: login, the real code
bash $P/code/probe-node.sh login > /out/node-login.txt 2>&1; chk "login node rc 0" $?
# case 3: dtn, the three mutants installed in place of the real code
for f in noatime_probe.py ibucov_f_remote.py ibuchi/nd-unfolding/eavail139_patch.py; do cp /mut/$f $P/code/$f; done
bash $P/code/probe-node.sh dtn > /out/node-dtn.txt 2>&1; chk "dtn node (mutants) rc 0" $?
for f in noatime_probe.py ibucov_f_remote.py ibuchi/nd-unfolding/eavail139_patch.py; do cp /code/$f $P/code/$f; done
# case 4: compute, read as uid 65534: not the owner, no CAP_FOWNER
chmod 755 $P $CFSR $P/compute $CFSR/compute $P/code $P/code/ibuchi $P/code/ibuchi/nd-unfolding /pscratch/sd/j/josephrb \
  /global/cfs/cdirs/m3246/josephrb; chmod 644 $P/compute/* $CFSR/compute/* $P/shas.tsv $P/code/*.py $P/code/*.sh \
  $P/code/ibuchi/nd-unfolding/*.py; chmod 777 $NS
setpriv --reuid=65534 --regid=65534 --clear-groups env HOME=/tmp COV2D_PROBE_PY=$PY COV2D_PROBE_CONDA=$PY \
  bash $P/code/probe-node.sh compute > /out/node-compute.txt 2>&1; r=$?
[ $r != 0 ]; chk "non-owner node exits non-zero (rc $r)" $?
$PY -I -B $P/code/noatime_probe.py sweep login dtn compute > /out/sweep.txt 2>&1; chk "sweep rc 0" $?
$PY -I -B /code/noatime_probe.py classify /out > /out/classify.txt 2>&1; chk "classify rc 0" $?
for fs in cfs pscratch; do
  expect login $fs plain-control DETECTED-ALL
  expect login $fs own-open SAFE
  expect login $fs ibucov_f_remote.stage SAFE
  expect login $fs eavail139_patch.read_noatime SAFE
  expect dtn $fs plain-control DETECTED-ALL
  expect dtn $fs own-open UNSAFE
  expect dtn $fs ibucov_f_remote.stage UNSAFE
  expect dtn $fs eavail139_patch.read_noatime UNSAFE
  v=$(awk -F'\t' -v f=$fs '$1=="compute" && $2==f {print $3"="$7}' /out/table.tsv); [ "$v" = "*=INVALID" ]
  chk "compute $fs (non-owner) is one INVALID row (got $v)" $?
  grep -qP "^REFUSED: PermissionError: \[Errno 1\].*$CFSR|^REFUSED: PermissionError: \[Errno 1\].*$P" /out/node-compute.txt
  chk "remote.py refuses the non-owner's O_NOATIME open with EPERM" $?
  grep -q "^IBUCHI-RC $fs compute ibuchi.bin 3$" /out/node-compute.txt; chk "read_noatime refuses the non-owner on $fs (rc 3)" $?
done
expect login cfs ibucov_f_remote.stage SAFE 8MiB
expect login pscratch ibucov_f_remote.stage SAFE 8MiB; expect login pscratch eavail139_patch.read_noatime SAFE 8MiB
[ "$(awk -F'\t' '$5=="8MiB"' /out/table.tsv | wc -l)" = 3 ]; chk "three big-file rows on login (compute is the non-owner case)" $?
[ "$(awk -F'\t' '$1=="login" && $5 ~ /^[0-9]+B$/' /out/table.tsv | wc -l)" = 0 ]; chk "no SAC row on login (login x CFS is banned)" $?
expect dtn cfs plain-control-sac DETECTED-ALL 2483656348B
expect dtn cfs ibucov_f_remote.stage UNSAFE 2483679629B
n=$(awk -F'\t' '$1=="dtn" && $2=="cfs" && $5 ~ /^[0-9]+B$/ && $8 ~ /node class dtn, host [^;]+; CFS mount [^ ]+ [^ ]+ [^ ]+/' /out/table.tsv | wc -l)
[ "$n" = 2 ]; chk "both dtn SAC rows record the node class, host and CFS mount type ($n)" $?
grep -qx 'REPRO dtn UNSAFE' /out/repro.txt; chk "repro.txt: REPRO dtn UNSAFE (the dtn case runs remote.py without O_NOATIME)" $?
grep -qx 'REPRO compute MISSING' /out/repro.txt; chk "repro.txt: REPRO compute MISSING (the non-owner node is INVALID)" $?
grep -q '^STEP-FAIL probe read-own' /out/node-compute.txt; chk "the non-owner's own-open is refused before any open" $?

# case 5: evidence-gate negatives, each on a doctored copy of the receipts (the classifier must not say SAFE)
doctor() {   # name, python body operating on login text t and sweep text w; expects the login cfs own-open verdict $2
  rm -rf /d; cp -r /out /d; rm -f /d/table.tsv
  python3 - "$3" <<'PYEOF'
import sys
t = open("/d/node-login.txt").read(); w = open("/d/sweep.txt").read()
exec(sys.argv[1])
open("/d/node-login.txt", "w").write(t); open("/d/sweep.txt", "w").write(w)
PYEOF
  $PY -I -B /code/noatime_probe.py classify /d > /dev/null 2>&1
  v=$(awk -F'\t' '$1=="login" && $2=="cfs" && ($3=="own-open" || $3=="*") {print $7}' /d/table.tsv)
  [ "$v" = "$2" ]; chk "gate: $1 -> $2 (got ${v:-none})" $?
}
doctor "no post30 section" INVALID 't = t.split("== AFTER30")[0]'
doctor "no END marker" INVALID 'import re; t = re.sub(r"(?m)^== END .*\n", "", t)'
doctor "a STEP-FAIL line" INVALID 't = t + "STEP-FAIL probe stat post30 cfs login rc=9\n"'
doctor "a short wait" INVALID 'import re; a = int(re.search(r"(?m)^== WAIT-BEGIN (\d+)$", t).group(1)); t = re.sub(r"(?m)^== AFTER30 \d+$", "== AFTER30 %d" % (a + 3), t)'
doctor "sweep rows missing" INVALID 'w = "\n".join(l for l in w.splitlines() if "\tcfs\tlogin\t" not in l) + "\n"'
doctor "a duplicated pre STAT row" INVALID 'import re; m = re.search(r"(?m)^STAT\tpre\tcfs\tlogin\town.bin\t.*$", t).group(0); t = t.replace(m, m + "\n" + m)'
doctor "an own-read digest mismatch" INVALID 'import re; t = re.sub(r"(?m)^(READ\town\tcfs\tlogin\town.bin\tERRNO 0\t.*\t)[0-9a-f]{64}$", lambda m: m.group(1) + "0" * 64, t)'
doctor "own.bin moved only in the sweep" UNSAFE 'import re; w = re.sub(r"(?m)^(STAT\tsweep\tcfs\tlogin\town.bin\t(?:[^\t]*\t){5})\d+$", lambda m: m.group(1) + "1796000000000000000", w)'
cat > /dsac.py <<'DSACEOF'
import sys
t = open("/d/node-dtn.txt").read(); w = open("/d/sweep.txt").read(); s = open("/d/setup.txt").read()
exec(sys.argv[1])
open("/d/node-dtn.txt", "w").write(t); open("/d/sweep.txt", "w").write(w); open("/d/setup.txt", "w").write(s)
DSACEOF
doctor_sac() {   # name, expected dtn remote-SAC verdict (and repro state), python body editing t (dtn), w, s
  rm -rf /d; cp -r /out /d; rm -f /d/table.tsv /d/repro.txt
  python3 /dsac.py "$3"
  $PY -I -B /code/noatime_probe.py classify /d > /dev/null 2>&1
  v=$(awk -F'\t' '$1=="dtn" && $2=="cfs" && (($3=="ibucov_f_remote.stage" && $5=="2483679629B") || $3=="sac") {print $7}' /d/table.tsv | head -1)
  r=$(grep '^REPRO dtn ' /d/repro.txt)
  [ "$v" = "$2" ] && [ "$r" = "REPRO dtn $2" ]; chk "repro gate: $1 -> $2 (got ${v:-none}, $r)" $?
}
doctor_sac "the remote SAC file did not move" SAFE 'import re
def k(m): return m.group(1) + "1787026761650618766"
t = re.sub(r"(?m)^(STAT\tpost30\tcfs\tdtn\tdtnr.bin\t(?:[^\t]*\t){5})\d+$", k, t)
w = re.sub(r"(?m)^(STAT\tsweep\tcfs\tdtn\tdtnr.bin\t(?:[^\t]*\t){5})\d+$", k, w)'
doctor_sac "the SAC control did not move" NOT-BINDING 'import re
def k(m): return m.group(1) + "1787027066793572189"
t = re.sub(r"(?m)^(STAT\tpost30\tcfs\tdtn\tdtnp.bin\t(?:[^\t]*\t){5})\d+$", k, t)
w = re.sub(r"(?m)^(STAT\tsweep\tcfs\tdtn\tdtnp.bin\t(?:[^\t]*\t){5})\d+$", k, w)
t = re.sub(r"(?m)^(READ\tplain\tcfs\tdtn\tdtnp.bin\tERRNO 0\t\d+\t)\d+", k, t)'
doctor_sac "the remote SAC pre lstat is not the approved one" INVALID-FIXTURE 'import re; t = re.sub(r"(?m)^(STAT\tpre\tcfs\tdtn\tdtnr.bin\t(?:[^\t]*\t){5})\d+$", lambda m: m.group(1) + "1790000000000000000", t)'
doctor_sac "a created file's set atime did not hold: the SAC verdict still stands (ii)" UNSAFE 'import re; s = re.sub(r"(?m)^(SETUP\tcfs\tdtn\tctrl.bin\t(?:[^\t]*\t){6})\d+$", lambda m: m.group(1) + "1796000000000000000", s)'
v=$(awk -F'\t' '$1=="dtn" && $2=="cfs" && $3=="*" {print $7}' /d/table.tsv); [ "$v" = INVALID-FIXTURE ]
chk "(ii) ... while the created-file pair itself is INVALID-FIXTURE (got ${v:-none})" $?
# (i) whole-second storage: accepted only when the pair's own control shows it in the same run
cat > /dws.py <<'DWSEOF'
import re, sys
mode = sys.argv[1]
s = open("/d/setup.txt").read(); t = open("/d/node-login.txt").read(); w = open("/d/sweep.txt").read()
def trunc(m):  # a STAT/SETUP row of pscratch login: truncate its mtime and atime to whole seconds
    f = m.group(0).split("\t")
    f[-2] = str(int(f[-2]) // 10**9 * 10**9); f[-1] = str(int(f[-1]) // 10**9 * 10**9)
    return "\t".join(f)
if mode == "lustre-like":   # everything on pscratch/login stored to whole seconds, the control included
    s = re.sub(r"(?m)^SETUP\tpscratch\tlogin\t.*$", trunc, s)
    t = re.sub(r"(?m)^STAT\t(pre|post30)\tpscratch\tlogin\t.*$", trunc, t)
    w = re.sub(r"(?m)^STAT\tsweep\tpscratch\tlogin\t.*$", trunc, w)
    def rtr(m):
        f = m.group(0).split("\t"); f[6] = str(int(f[6]) // 10**9 * 10**9); f[7] = str(int(f[7]) // 10**9 * 10**9)
        return "\t".join(f)
    t = re.sub(r"(?m)^READ\t\w+\tpscratch\tlogin\t.*$", rtr, t)
    # the probe's own reads (pscratch) and remote/ibuchi before-atimes must follow the truncated pre values
    t = re.sub(r'("atime_ns": )(\d+)', lambda m: m.group(1) + str(int(m.group(2)) // 10**9 * 10**9), t)
elif mode == "big-only":    # only the big files' atimes truncated; the control still shows nanoseconds
    def bt(m):
        f = m.group(0).split("\t"); f[-1] = str(int(f[-1]) // 10**9 * 10**9); return "\t".join(f)
    s = re.sub(r"(?m)^SETUP\tpscratch\tlogin\tbig[ri].bin\t.*$", bt, s)
    t = re.sub(r"(?m)^STAT\t(pre|post30)\tpscratch\tlogin\tbig[ri].bin\t.*$", bt, t)
    w = re.sub(r"(?m)^STAT\tsweep\tpscratch\tlogin\tbig[ri].bin\t.*$", bt, w)
open("/d/setup.txt", "w").write(s); open("/d/node-login.txt", "w").write(t); open("/d/sweep.txt", "w").write(w)
DWSEOF
for mode in lustre-like big-only; do
  rm -rf /d; cp -r /out /d; rm -f /d/table.tsv /d/repro.txt; python3 /dws.py $mode
  $PY -I -B /code/noatime_probe.py classify /d > /dev/null 2>&1
  v=$(awk -F'\t' '$1=="login" && $2=="pscratch" && ($3=="*" || ($3=="eavail139_patch.read_noatime" && $5=="8MiB")) {print $7}' /d/table.tsv | head -1)
  if [ $mode = lustre-like ]; then
    want=SAFE; m=$(awk -F'\t' '$1=="login" && $2=="pscratch" && $3=="plain-control" {print $8}' /d/table.tsv | grep -c 'whole-second timestamps')
    [ "$v" = SAFE ] && [ "$m" = 1 ]; chk "(i) whole-second storage shown by the control: the big files pass the fixture (got ${v:-none}, control says whole-second: $m)" $?
  else
    [ "$v" = INVALID-FIXTURE ]; chk "(i) truncated big-file atimes with a nanosecond control stay INVALID-FIXTURE (got ${v:-none})" $?
  fi
done
doctor_sac "remote.py did not read the remote SAC file to EOF" INVALID 'import re; t = re.sub(r"(?m)^REFUSED: \S+BeamAngleY_0_1B.root sha256 .*$", "REFUSED: something else", t)'
doctor "control moved only immediately" INCONCLUSIVE 'import re
def keep(m): return m.group(1) + "1790812800000000000"
t = re.sub(r"(?m)^(STAT\tpost30\tcfs\tlogin\tctrl.bin\t(?:[^\t]*\t){5})\d+$", keep, t)
w = re.sub(r"(?m)^(STAT\tsweep\tcfs\tlogin\tctrl.bin\t(?:[^\t]*\t){5})\d+$", keep, w)'

# case 6: paths and cleanup
mv $P/login/own.bin /tmp/own.real; ln -s /tmp/own.real $P/login/own.bin
$PY -I -B $P/code/noatime_probe.py read-own $P/login/own.bin > /out/symlink.txt 2>&1; r=$?
[ $r = 9 ] && grep -q 'single-link regular file' /out/symlink.txt; chk "read-own refuses a probe path that is a symlink (rc $r)" $?
mkdir -p /tmp/victim; echo keep > /tmp/victim/compute-1.out; rmdir $P/out 2>/dev/null || true; ln -s /tmp/victim $P/out
$PY -I -B /code/noatime_probe.py cleanup 1 > /out/cleanup1.txt 2>&1; r=$?
[ $r = 9 ] && [ -e /tmp/victim/compute-1.out ] && [ -e /tmp/own.real ] && grep -q "^LEFT	$P/out (not a real directory)" /out/cleanup1.txt
chk "cleanup follows no symlink: the victim and the symlink target survive, both reported (rc $r)" $?
[ ! -e $CFSR ] && [ ! -e $NS ]; chk "cleanup still removed the CFS root and the namespace" $?
rm $P/out $P/login/own.bin
$PY -I -B /code/noatime_probe.py cleanup > /out/cleanup2.txt 2>&1; r=$?   # the first cleanup removed the installed copy
[ $r = 0 ] && [ ! -e $P ]; chk "a second cleanup empties the pscratch root (rc $r)" $?
echo "harness full: $pass passed, $fail failed"; [ $fail = 0 ]
