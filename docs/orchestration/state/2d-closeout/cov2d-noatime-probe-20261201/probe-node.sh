#!/bin/bash
# cov2d O_NOATIME probe: the per-node part. Run on one node as `bash probe-node.sh LABEL` (login, dtn or compute),
# after `noatime_probe.py setup` made the files. It reads only its own LABEL's probe files, once each:
#   ctrl.bin    O_RDONLY|O_NOFOLLOW (the positive control)
#   own.bin     O_RDONLY|O_NOATIME|O_NOFOLLOW (noatime_probe.py read-own)
#   ibucovf.bin ibucov_f_remote.py's `stage`, by its own bytes on stdin, as ibucov_f_connect.sh:116-118 runs it
#   ibuchi.bin  eavail139_patch.read_noatime, by its own bytes, as ibu-chi's invocation of 2026-12-01 runs it
#   bigr.bin    (CFS login; pscratch login and compute) 2 GiB, atime = mtime 39 days old: remote.py's stage
#   bigi.bin    (pscratch login and compute) 2 GiB, atime = mtime 39 days old: read_noatime
#   SAC 2, 1    (CFS, login only) the approved archival files: file 2 by a plain read (the same-run control),
#               then file 1 by remote.py's stage with a placeholder digest (read to EOF, then refused)
# then waits 30 s (measured) and stats every file again. It writes only remote.py's copies under the namespace.
# Every failed step prints STEP-FAIL and makes the exit non-zero; the classifier refuses a node with any.
set -u
P=/pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201
CFSR=/global/cfs/cdirs/m3246/josephrb/cov2d-noatime-probe-20261201
NS=/pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201
C=$P/code
SAC1=/global/cfs/cdirs/m3246/josephrb/mnv-p3f-pet-fullevent-final/runEventLoopOmniFold_P3F_PET_FE_BeamAngleX_0_1B.root
SAC2=/global/cfs/cdirs/m3246/josephrb/mnv-p3f-pet-fullevent-final/runEventLoopOmniFold_P3F_PET_FE_BeamAngleX_1_1B.root
LABEL=${1:?usage: probe-node.sh LABEL}
case "$LABEL" in login|dtn|compute) ;; *) echo "REFUSED: unknown label $LABEL"; exit 2 ;; esac
PY=${COV2D_PROBE_PY:-/usr/bin/python3}          # production: /usr/bin/python3 (remote.py's interpreter)
CONDA=${COV2D_PROBE_CONDA:-/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python}   # read_noatime's
fails=0
step() { "$@"; local r=$?; [ $r -eq 0 ] || { echo "STEP-FAIL $* rc=$r"; fails=$((fails + 1)); }; return 0; }
probe() { "$PY" -I -B "$C/noatime_probe.py" "$@"; }

echo "== NODE $LABEL utc $(date -u +%FT%TZ)"
step probe env
if [ -x "$CONDA" ]; then
  v=$("$CONDA" -I -c 'import sys; print(sys.version.split()[0])' 2>&1) || { echo "STEP-FAIL conda version"; fails=$((fails + 1)); }
  echo "IBUCHI-PYTHON $CONDA $v"
else
  echo "IBUCHI-PYTHON unavailable"
fi
for fs in cfs pscratch; do
  if [ $fs = cfs ]; then d=$CFSR/$LABEL; else d=$P/$LABEL; fi
  echo "== PAIR $fs $LABEL"
  step probe stat pre $fs "$LABEL"
  step probe read-plain "$d/ctrl.bin"
  step probe read-own "$d/own.bin"
  rnames=ibucovf.bin; inames=ibuchi.bin
  case "$LABEL/$fs" in
    login/cfs) rnames="ibucovf.bin bigr.bin" ;;
    login/pscratch|compute/pscratch) rnames="ibucovf.bin bigr.bin"; inames="ibuchi.bin bigi.bin" ;;
  esac
  for n in $rnames; do
    sha=$(probe sha $fs "$LABEL" $n) || { echo "STEP-FAIL sha $fs $LABEL $n"; fails=$((fails + 1)); continue; }
    echo "IBUCOVF-BEGIN $fs $LABEL $n"
    "$PY" -I -B - stage "$NS" "$d/$n" "$NS/$LABEL/$fs/$n" "$sha" < "$C/ibucov_f_remote.py" 2>&1
    echo "IBUCOVF-RC $fs $LABEL $n $?"
  done
  for n in $inames; do
    echo "IBUCHI-BEGIN $fs $LABEL $n"
    if [ -x "$CONDA" ]; then
      "$CONDA" -I -B -c 'import sys, json; sys.path.insert(0, sys.argv[1] + "/nd-unfolding"); sys.path.insert(0, sys.argv[1] + "/2d-unfolding")
import eavail139_patch as ep
try:
    d = ep.read_noatime(sys.argv[2]); rc = 0
except ep.PatchRefused as e:
    d = None; rc = 3
print(json.dumps({"sha256": d, "read": ep.READS[-1]}, sort_keys=True)); sys.exit(rc)' "$C/ibuchi" "$d/$n" 2>&1
      echo "IBUCHI-RC $fs $LABEL $n $?"
    else
      echo "IBUCHI-RC $fs $LABEL $n unavailable"
    fi
  done
  if [ "$LABEL/$fs" = login/cfs ]; then   # the reproduction: SAC file 2 plain (control), then file 1 by remote.py
    step probe read-plain "$SAC2"
    echo "IBUCOVF-BEGIN cfs login sac1.bin"
    "$PY" -I -B - stage "$NS" "$SAC1" "$NS/login/cfs/sac1.bin" "$(probe sha cfs login sac1.bin)" < "$C/ibucov_f_remote.py" 2>&1
    echo "IBUCOVF-RC cfs login sac1.bin $?"
  fi
done
echo "== WAIT-BEGIN $(date -u +%s)"
step sleep 30
echo "== AFTER30 $(date -u +%s)"
for fs in cfs pscratch; do step probe stat post30 $fs "$LABEL"; done
echo "== END $LABEL utc $(date -u +%FT%TZ) fails $fails"
[ $fails -eq 0 ]
