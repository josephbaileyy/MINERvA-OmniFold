#!/bin/bash
# End-to-end test of noatime-probe-connect.sh with no NERSC contact. One throwaway container (python:3.11-slim +
# numpy, tmpfs at /pscratch and /global) stands in for every NERSC host. A stub `ssh` on PATH drops the options and
# the host and runs the command in the container. Stub `sbatch` and `sacct` run the job script in the background as
# job 4242. The four SAC files are sparse stand-ins with their approved size and times. The real local gates
# still run: pins, git fetch, the guard from origin/main and the cert.
# Usage: e2e-stub.sh <code-dir with the six files> <new-out-dir>. Exit = the driver's exit.
set -u
CODE=${1:?}; OUT=${2:?}
HERE=$(cd "$(dirname "$0")" && pwd)
C=cov2dprobe-e2e
STUB=/Users/josephbailey/cov2d-probe-e2e-stub
[ ! -e "$STUB" ] || { echo "REFUSED: $STUB exists"; exit 3; }
docker rm -f $C > /dev/null 2>&1
docker run -d --name $C --tmpfs /pscratch:rw,relatime --tmpfs /global:rw,relatime python:3.11-slim sleep 3000 > /dev/null || exit 3
docker exec $C bash -c '
pip install -q --disable-pip-version-check --root-user-action=ignore numpy > /dev/null 2>&1 || exit 7
ln -s /usr/local/bin/python3 /usr/bin/python3
mkdir -p /pscratch/sd/j/josephrb /global/cfs/cdirs/m3246/josephrb /global/homes/j/josephrb/.conda/envs/root_6_28/bin
ln -s /usr/local/bin/python3 /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python
python3 - <<"PYX"
import os
d = "/global/cfs/cdirs/m3246/josephrb/mnv-p3f-pet-fullevent-final/runEventLoopOmniFold_P3F_PET_FE_"
for p, size, at, mt in ((d + "BeamAngleY_0_1B.root", 2483679629, 1787026761650618766, 1787026713378964632),
                        (d + "BeamAngleY_1_1B.root", 2483656348, 1787027066793572189, 1787027018955672650),
                        (d + "Muon_Energy_MINERvA_0_1B.root", 2483672293, 1787027373591834936, 1787027325308525121),
                        (d + "Muon_Energy_MINERvA_1_1B.root", 2483669147, 1787027682399579097, 1787027635131052508)):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    f = open(p, "wb"); f.truncate(size); f.close()
    os.utime(p, ns=(at, mt))
PYX
cat > /usr/local/bin/sbatch <<"EOF"
#!/bin/bash
o=; while [ $# -gt 1 ]; do [ "$1" = -o ] && o=${2//%j/4242}; shift; done
[ -n "$o" ] || { echo "stub sbatch: no -o" >&2; exit 1; }
( bash "$1" > "$o" 2>&1; echo $? > /tmp/job-4242-rc ) < /dev/null > /dev/null 2>&1 &
echo 4242
EOF
cat > /usr/local/bin/sacct <<"EOF"
#!/bin/bash
case "$*" in
  *"-j 4242"*) if [ -e /tmp/job-4242-rc ]; then r=$(cat /tmp/job-4242-rc)
                 if [ "$r" = 0 ]; then echo "4242|cov2dprobe|COMPLETED|0:0|40"; else echo "4242|cov2dprobe|FAILED|$r:0|40"; fi
               else echo "4242|cov2dprobe|RUNNING|0:0|5"; fi ;;
  *) : ;;
esac
EOF
chmod +x /usr/local/bin/sbatch /usr/local/bin/sacct' || { docker rm -f $C > /dev/null; exit 3; }
mkdir -p "$STUB"
cat > "$STUB/ssh" <<'EOF'
#!/bin/bash
while [ $# -gt 0 ]; do case "$1" in -o) shift 2 ;; -*) shift ;; *) break ;; esac; done
shift   # the host
exec docker exec -i -e COV2D_PROBE_BIG_MIB=8 cov2dprobe-e2e bash -c "$*"
EOF
chmod +x "$STUB/ssh"
COV2D_PROBE_BIG_MIB=8 PATH="$STUB:$PATH" bash "$HERE/noatime-probe-connect.sh" "$OUT" "$CODE"; rc=$?   # the local classify must expect 8 MiB too
echo "driver rc $rc"
n=$(docker exec $C bash -c 'ls -A /pscratch/sd/j/josephrb /global/cfs/cdirs/m3246/josephrb | grep -v -e "^/" -e "^$" -e "^mnv-p3f-pet-fullevent-final$" | wc -l')
s=$(docker exec $C bash -c 'ls /global/cfs/cdirs/m3246/josephrb/mnv-p3f-pet-fullevent-final | wc -l')
echo "SAC stand-ins still present: $s"
[ "$s" = 4 ] || rc=9
echo "entries left under the stand-in parents: $n"
[ "$n" = 0 ] || rc=9
docker rm -f $C > /dev/null
rm -rf /Users/josephbailey/cov2d-probe-e2e-stub
exit $rc
