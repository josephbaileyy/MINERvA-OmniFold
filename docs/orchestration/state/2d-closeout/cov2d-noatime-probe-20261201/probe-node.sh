#!/bin/bash
# cov2d O_NOATIME probe: the per-node part. Run on one node as `bash probe-node.sh LABEL` (login, dtn or compute),
# after `noatime_probe.py setup` made the files. It reads only the probe files of its own LABEL, once each:
#   ctrl.bin    plain O_RDONLY (the positive control)
#   own.bin     O_RDONLY|O_NOATIME|O_NOFOLLOW (noatime_probe.py read-own)
#   ibucovf.bin ibucov_f_remote.py's `stage`, by its own bytes on stdin, as ibucov_f_connect.sh:116-118 runs it
#   ibuchi.bin  eavail139_patch.read_noatime, by its own bytes, as ibu-chi's invocation of 2026-12-01 runs it
# then waits 30 s and stats every file again. It writes only remote.py's copy under the probe namespace.
set -u
P=/pscratch/sd/j/josephrb/cov2d-noatime-probe-20261201
NS=/pscratch/sd/j/josephrb/ibucov-f-noatime-probe-cov2d-20261201
C=$P/code
LABEL=${1:?usage: probe-node.sh LABEL}
case "$LABEL" in login|dtn|compute) ;; *) echo "REFUSED: unknown label $LABEL"; exit 2 ;; esac
PY=${COV2D_PROBE_PY:-/usr/bin/python3}
CONDA=${COV2D_PROBE_CONDA:-/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python}
probe() { "$PY" -I -B "$C/noatime_probe.py" "$@"; }
root_of() { if [ "$1" = cfs ]; then echo /global/cfs/cdirs/m3246/josephrb/cov2d-noatime-probe-20261201; else echo "$P"; fi; }

echo "== NODE $LABEL utc $(date -u +%FT%TZ)"
probe env
if [ -x "$CONDA" ]; then echo "IBUCHI-PYTHON $CONDA $("$CONDA" -c 'import sys; print(sys.version.split()[0])' 2>&1)"; else echo "IBUCHI-PYTHON unavailable"; fi
for fs in cfs pscratch; do
  d=$(root_of $fs)/$LABEL
  echo "== PAIR $fs $LABEL"
  probe stat $fs "$LABEL"
  probe read-plain "$d/ctrl.bin"
  probe read-own "$d/own.bin"
  sha=$(probe sha $fs "$LABEL" ibucovf.bin)
  echo "IBUCOVF-BEGIN $fs"
  "$PY" -I -B - stage "$NS" "$d/ibucovf.bin" "$NS/$LABEL/$fs/ibucovf.bin" "$sha" < "$C/ibucov_f_remote.py" 2>&1
  echo "IBUCOVF-RC $fs $?"
  echo "IBUCHI-BEGIN $fs"
  if [ -x "$CONDA" ]; then
    "$CONDA" -I -B -c 'import sys, json; sys.path.insert(0, sys.argv[1] + "/nd-unfolding"); sys.path.insert(0, sys.argv[1] + "/2d-unfolding")
import eavail139_patch as ep
try:
    d = ep.read_noatime(sys.argv[2]); rc = 0
except ep.PatchRefused as e:
    d = None; rc = 3
print(json.dumps({"sha256": d, "read": ep.READS[-1]}, sort_keys=True)); sys.exit(rc)' "$C/ibuchi" "$d/ibuchi.bin" 2>&1
    echo "IBUCHI-RC $fs $?"
  else
    echo "IBUCHI-RC $fs unavailable"
  fi
done
sleep "${COV2D_PROBE_WAIT:-30}"
echo "== AFTER30 utc $(date -u +%FT%TZ)"
for fs in cfs pscratch; do probe stat $fs "$LABEL"; done
echo "== END $LABEL utc $(date -u +%FT%TZ)"
