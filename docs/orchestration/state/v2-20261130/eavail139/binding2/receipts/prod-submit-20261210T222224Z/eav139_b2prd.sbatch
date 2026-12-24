#!/bin/bash
#SBATCH -J eav139_b2prd
#SBATCH -A m3246
#SBATCH -q regular
#SBATCH -C cpu
#SBATCH -N 1
#SBATCH --exclusive
#SBATCH -t 01:38:00
#SBATCH --licenses=scratch,cfs
#SBATCH --no-requeue
#SBATCH -o /pscratch/sd/j/josephrb/eav139-b2-prod/job-%j.out
#SBATCH -e /pscratch/sd/j/josephrb/eav139-b2-prod/job-%j.err
# EAVAIL139 binding 2 (EAVAIL139-BINDING-2.md). One driver per endpoint config, run concurrently (at most 9 at
# a time), each in its own namespace /pscratch/sd/j/josephrb/eav139-b2-prod/<endpoint>. The conda setup is binding 1's (no set -e/-u before activate).
set -o pipefail
set -C
eval "$(/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda shell.bash hook)"
conda activate /global/homes/j/josephrb/.conda/envs/root_6_28 || { echo "[b2] conda activate failed"; exit 2; }
set -eu
export TMPDIR=/pscratch/sd/j/josephrb/eav139-b2-prod/tmp PYTHONUNBUFFERED=1
# M15 (the director, 2026-12-04): the pilot records its conda package set ('none'); prod must match the pilot's sha
export EAV139_EXPECT_ENV_SHA256=b98508218de7c50286fa1c08b8d467cb47a0996596ecb4fa235f03c965a375ea
mkdir -m 700 "$TMPDIR"
test -d /pscratch/sd/j/josephrb/eav139-b2-prod && test ! -L /pscratch/sd/j/josephrb/eav139-b2-prod || { echo "[b2] the job root is not a directory"; exit 3; }
for pair in "/pscratch/sd/j/josephrb/eav139-b2-prod/deploy 12476abf19186771567a5e7d209942b149ddd8d9"; do
  set -- $pair
  test "$(git -C "$1" rev-parse HEAD)" = "$2" || { echo "[b2] $1 is not at $2"; exit 3; }
  st=$(git -C "$1" status --porcelain) || { echo "[b2] git status failed in $1"; exit 3; }
  test -z "$st" || { echo "[b2] $1 is dirty"; exit 3; }
done
cd /pscratch/sd/j/josephrb/eav139-b2-prod/deploy || exit 3
# read b3-p-r1 (ported): the list is the one the connect wrote (its sha is filled into this script), and no index entry
# of the deploy is assume-unchanged or skip-worktree
test "$(sha256sum < /pscratch/sd/j/josephrb/eav139-b2-prod/binding-files.sha256)" = "5988331f33431497b9e2bce0323ee21c83aaa1a842470603b5ccc1103b86ca2e  -" || { echo "[b2] binding-files.sha256 is not the connect's list"; exit 3; }
for d in /pscratch/sd/j/josephrb/eav139-b2-prod/deploy; do
  lf=$(git -C "$d" ls-files -v) || { echo "[b2] git ls-files failed in $d"; exit 3; }
  ! printf '%s\n' "$lf" | grep -qv '^H ' || { echo "[b2] the index of $d has an entry not plainly tracked"; exit 3; }
done
sha256sum -c --strict --quiet /pscratch/sd/j/josephrb/eav139-b2-prod/binding-files.sha256 || { echo "[b2] a binding file is not at its sha"; exit 3; }
test "$(command -v python3)" = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3" || { echo "[b2] python3 is $(command -v python3), not /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"; exit 3; }
python3 -c 'import sys; print("[b2] python", sys.version.split()[0])'
# the supervisor below needs bash arrays and `kill -0` polling (bash >= 4); test_sbatch_b2.py runs it under bash 5.2 and 4.4
[ "${BASH_VERSINFO[0]}" -ge 4 ] || { echo "[b2] bash $BASH_VERSION is older than 4"; exit 3; }
rc_all=0
pids=()
names=()
done_rc=()
run_one() {
  python3 -I -B /pscratch/sd/j/josephrb/eav139-b2-prod/deploy/docs/orchestration/state/v2-20261130/eavail139/binding2/eavail139_b2_job.py "/pscratch/sd/j/josephrb/eav139-b2-prod/deploy/docs/orchestration/state/v2-20261130/eavail139/binding2/$1" > "/pscratch/sd/j/josephrb/eav139-b2-prod/driver-${1%.json}.log" 2>&1
}
# G1 (read b2-r1, Grok): every driver pid is waited on EXACTLY ONCE, by polling, never by `wait -n` (whose reap makes a
# later `wait PID` return 127 on some bash versions). reap() records each finished driver's status; a non-zero status
# stops further launches (M13).
reap() {
  local i
  for i in "${!pids[@]}"; do
    if [ -z "${done_rc[$i]:-}" ] && ! kill -0 "${pids[$i]}" 2>/dev/null; then
      if wait "${pids[$i]}"; then done_rc[$i]=0; else done_rc[$i]=$?; fi
      echo "[b2] ${names[$i]} exit ${done_rc[$i]}"
      if [ "${done_rc[$i]}" -ne 0 ]; then
        failed=1
        # M13 (read b2-r2): a failed driver's STOP lines at once, not only after every peer exits; indented, so the
        # fetch's first-column ^[STOP] grep sees each line once, from the summary below
        grep -h '^\[STOP\]' "/pscratch/sd/j/josephrb/eav139-b2-prod/driver-${names[$i]%.json}.log" | sed 's|^|[b2] early: |' || true
        # read b3-p-r1 (ported): a driver killed outright writes no STOP; one is written for it, first-column
        if ! grep -q '^\[STOP\]' "/pscratch/sd/j/josephrb/eav139-b2-prod/driver-${names[$i]%.json}.log" 2>/dev/null; then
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
for cfg in config-prod-BeamAngleX_0.json config-prod-BeamAngleY_0.json config-prod-BeamAngleY_1.json config-prod-MuonResolution_0.json config-prod-MuonResolution_1.json config-prod-Muon_Energy_MINERvA_0.json config-prod-Muon_Energy_MINERvA_1.json config-prod-Muon_Energy_MINOS_0.json config-prod-Muon_Energy_MINOS_1.json; do
  reap
  while [ "$(running)" -ge 9 ]; do sleep 2; reap; done
  reap                                  # M13 (read b2-r2): a failure since the last poll is seen before this launch
  if [ "$failed" -ne 0 ]; then echo "[b2] a driver failed; $cfg and later endpoints are not launched"; rc_all=11; break; fi
  run_one "$cfg" &
  pids+=("$!"); names+=("$cfg")
done
while [ "$(running)" -gt 0 ]; do sleep 2; reap; done
reap
[ "$failed" -eq 0 ] || rc_all=11
for cfg in config-prod-BeamAngleX_0.json config-prod-BeamAngleY_0.json config-prod-BeamAngleY_1.json config-prod-MuonResolution_0.json config-prod-MuonResolution_1.json config-prod-Muon_Energy_MINERvA_0.json config-prod-Muon_Energy_MINERvA_1.json config-prod-Muon_Energy_MINOS_0.json config-prod-Muon_Energy_MINOS_1.json; do
  [ -f "/pscratch/sd/j/josephrb/eav139-b2-prod/driver-${cfg%.json}.log" ] || continue
  # the line stays first-column (the fetch's ^[STOP] grep must see it); the config is appended
  grep -h '^\[STOP\]\|^RESULT ok' "/pscratch/sd/j/josephrb/eav139-b2-prod/driver-${cfg%.json}.log" | sed "s|\$|  <${cfg%.json}>|" || true
done
echo "[b2] all drivers done, exit $rc_all"
exit $rc_all
