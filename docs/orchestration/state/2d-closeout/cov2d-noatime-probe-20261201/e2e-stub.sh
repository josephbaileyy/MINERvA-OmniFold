#!/bin/bash
# End-to-end test of noatime-probe-connect.sh with no NERSC contact. One throwaway container (python:3.11-slim +
# numpy, tmpfs at /pscratch and /global) stands in for every NERSC host. A stub `ssh` on PATH drops the options and
# the host and runs the command in the container. Stub `sbatch` and `sacct` run the job script in the background as
# job 4242. The real local gates still run: pins, git fetch, the guard from origin/main and the cert.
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
cat > /usr/local/bin/sbatch <<"EOF"
#!/bin/bash
s=${@: -1}; o=$(grep "^#SBATCH -o " "$s" | cut -d" " -f3 | sed "s/%j/4242/")
( bash "$s" > "$o" 2>&1; touch /tmp/job-4242-done ) < /dev/null > /dev/null 2>&1 &
echo 4242
EOF
cat > /usr/local/bin/sacct <<"EOF"
#!/bin/bash
case "$*" in *"-j 4242"*) if [ -e /tmp/job-4242-done ]; then echo "4242|cov2dprobe|COMPLETED|40|1"; else echo "4242|cov2dprobe|RUNNING|5|1"; fi ;; *) : ;; esac
EOF
chmod +x /usr/local/bin/sbatch /usr/local/bin/sacct' || { docker rm -f $C > /dev/null; exit 3; }
mkdir -p "$STUB"
cat > "$STUB/ssh" <<'EOF'
#!/bin/bash
while [ $# -gt 0 ]; do case "$1" in -o) shift 2 ;; -*) shift ;; *) break ;; esac; done
shift   # the host
exec docker exec -i cov2dprobe-e2e bash -c "$*"
EOF
chmod +x "$STUB/ssh"
PATH="$STUB:$PATH" bash "$HERE/noatime-probe-connect.sh" "$OUT" "$CODE"; rc=$?
echo "driver rc $rc"
docker exec $C bash -c 'echo "left in /pscratch/sd/j/josephrb: $(ls -A /pscratch/sd/j/josephrb | wc -l)"; echo "left in /global/cfs/cdirs/m3246/josephrb: $(ls -A /global/cfs/cdirs/m3246/josephrb | wc -l)"'
docker rm -f $C > /dev/null
rm -rf /Users/josephbailey/cov2d-probe-e2e-stub
exit $rc
