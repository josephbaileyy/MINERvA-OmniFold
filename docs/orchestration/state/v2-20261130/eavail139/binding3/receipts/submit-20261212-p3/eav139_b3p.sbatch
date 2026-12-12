#!/bin/bash
#SBATCH -J eav139_b3p
#SBATCH -A m3246
#SBATCH -q regular
#SBATCH -C cpu
#SBATCH -N 1
#SBATCH --exclusive
#SBATCH -t 04:00:00
#SBATCH --licenses=scratch
#SBATCH --no-requeue
#SBATCH -o /pscratch/sd/j/josephrb/eav139-b3-p3/job-%j.out
#SBATCH -e /pscratch/sd/j/josephrb/eav139-b3-p3/job-%j.err
# EAVAIL139 binding 3, the P job (EAVAIL139-BINDING-3.md). One driver per FAMILY config (cv, mp1, b5; P rev 2 dropped re1), run
# concurrently (at most 3 at a time; PAR = 3 in P rev 2, one per family, so a failing family stops only itself), each in /pscratch/sd/j/josephrb/eav139-b3-p3/<family>. The conda setup is binding 1's (no set -e/-u before activate).
set -o pipefail
set -C
eval "$(/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda shell.bash hook)"
conda activate /global/homes/j/josephrb/.conda/envs/root_6_28 || { echo "[b3] conda activate failed"; exit 2; }
set -eu
export TMPDIR=/pscratch/sd/j/josephrb/eav139-b3-p3/tmp PYTHONUNBUFFERED=1
# M15 (ported): binding 3 has no pilot; each driver records its conda package set (env_check "record")
export EAV139_EXPECT_ENV_SHA256=none
mkdir -m 700 "$TMPDIR"
test -d /pscratch/sd/j/josephrb/eav139-b3-p3 && test ! -L /pscratch/sd/j/josephrb/eav139-b3-p3 || { echo "[b3] the job root is not a directory"; exit 3; }
test "$(git -C /pscratch/sd/j/josephrb/eav139-b3-p3/deploy rev-parse HEAD)" = "985a981b55ffede92c33337608e8b37db9dc11fe" || { echo "[b3] /pscratch/sd/j/josephrb/eav139-b3-p3/deploy is not at 985a981b55ffede92c33337608e8b37db9dc11fe"; exit 3; }
st=$(git -C /pscratch/sd/j/josephrb/eav139-b3-p3/deploy status --porcelain) || { echo "[b3] git status failed in the deploy"; exit 3; }
test -z "$st" || { echo "[b3] the deploy is dirty"; exit 3; }
cd /pscratch/sd/j/josephrb/eav139-b3-p3/deploy || exit 3
# read b3-p-r1: the list itself is the one the connect wrote (its sha is filled into this script), and no index entry
# is assume-unchanged or skip-worktree (git status would not see a change behind one)
test "$(sha256sum < /pscratch/sd/j/josephrb/eav139-b3-p3/binding-files.sha256)" = "5cc3f48e48ee19595708f9028a5a64ce15516849e50dad5defed14cbfdc6739f  -" || { echo "[b3] binding-files.sha256 is not the connect's list"; exit 3; }
lf=$(git -C /pscratch/sd/j/josephrb/eav139-b3-p3/deploy ls-files -v) || { echo "[b3] git ls-files failed"; exit 3; }
! printf '%s\n' "$lf" | grep -qv '^H ' || { echo "[b3] the deploy index has an entry not plainly tracked"; exit 3; }
sha256sum -c --strict --quiet /pscratch/sd/j/josephrb/eav139-b3-p3/binding-files.sha256 || { echo "[b3] a binding file is not at its sha"; exit 3; }
test "$(command -v python3)" = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3" || { echo "[b3] python3 is $(command -v python3), not /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"; exit 3; }
python3 -I -c 'import sys; print("[b3] python", sys.version.split()[0])'   # read b3-p-r3: -I, no startup hook before preflight
# the supervisor below needs bash arrays and `kill -0` polling (bash >= 4); test_sbatch_b2.py runs it under bash 5.2 and 4.4
[ "${BASH_VERSINFO[0]}" -ge 4 ] || { echo "[b3] bash $BASH_VERSION is older than 4"; exit 3; }
rc_all=0
pids=()
names=()
done_rc=()
run_one() {
  python3 -I -B /pscratch/sd/j/josephrb/eav139-b3-p3/deploy/docs/orchestration/state/v2-20261130/eavail139/binding3/eavail139_b3_job.py "/pscratch/sd/j/josephrb/eav139-b3-p3/deploy/docs/orchestration/state/v2-20261130/eavail139/binding3/$1" > "/pscratch/sd/j/josephrb/eav139-b3-p3/driver-${1%.json}.log" 2>&1
}
# G1 (read b2-r1, Grok): every driver pid is waited on EXACTLY ONCE, by polling, never by `wait -n` (whose reap makes a
# later `wait PID` return 127 on some bash versions). reap() records each finished driver's status; a non-zero status
# stops further launches (M13).
reap() {
  local i
  for i in "${!pids[@]}"; do
    if [ -z "${done_rc[$i]:-}" ] && ! kill -0 "${pids[$i]}" 2>/dev/null; then
      if wait "${pids[$i]}"; then done_rc[$i]=0; else done_rc[$i]=$?; fi
      echo "[b3] ${names[$i]} exit ${done_rc[$i]}"
      if [ "${done_rc[$i]}" -ne 0 ]; then
        failed=1
        # M13 (binding 2 read b2-r2, ported): a failed driver's STOP lines at once, not only after every peer exits;
        # indented, so the fetch's first-column ^[STOP] grep sees each line once, from the summary below
        grep -h '^\[STOP\]' "/pscratch/sd/j/josephrb/eav139-b3-p3/driver-${names[$i]%.json}.log" | sed 's|^|[b3] early: |' || true
        # read b3-p-r1: a driver killed outright (SIGKILL, the OOM killer) writes no STOP of its own; one is written for
        # it, first-column, so the fetch's ^[STOP] grep sees the family's failure
        if ! grep -q '^\[STOP\]' "/pscratch/sd/j/josephrb/eav139-b3-p3/driver-${names[$i]%.json}.log" 2>/dev/null; then
          echo "[STOP] ${names[$i]}: the driver exited ${done_rc[$i]} with no STOP line of its own (killed?)  <${names[$i]%.json}>"
        fi
      fi
    fi
  done
}
running() {
  local i n=0
  for i in "${!pids[@]}"; do [ -z "${done_rc[$i]:-}" ] && n=$((n + 1)); done
  echo "$n"
}
failed=0
for cfg in config-p-cv.json config-p-mp1.json config-p-b5.json; do
  reap
  while [ "$(running)" -ge 3 ]; do sleep 2; reap; done
  reap                                  # M13 (ported): a failure since the last poll is seen before this launch
  if [ "$failed" -ne 0 ]; then echo "[b3] a driver failed; $cfg and later endpoints are not launched"; rc_all=11; break; fi
  run_one "$cfg" &
  pids+=("$!"); names+=("$cfg")
done
while [ "$(running)" -gt 0 ]; do sleep 2; reap; done
reap
[ "$failed" -eq 0 ] || rc_all=11
for cfg in config-p-cv.json config-p-mp1.json config-p-b5.json; do
  [ -f "/pscratch/sd/j/josephrb/eav139-b3-p3/driver-${cfg%.json}.log" ] || continue
  # the line stays first-column (the fetch's ^[STOP] grep must see it); the config is appended
  grep -h '^\[STOP\]\|^RESULT ok' "/pscratch/sd/j/josephrb/eav139-b3-p3/driver-${cfg%.json}.log" | sed "s|\$|  <${cfg%.json}>|" || true
done
echo "[b3] all drivers done, exit $rc_all"
exit $rc_all
