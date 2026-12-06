#!/bin/bash
#SBATCH -J eav139_u1a
#SBATCH -A m3246
#SBATCH -q regular
#SBATCH -C cpu
#SBATCH -N 1
#SBATCH --exclusive
#SBATCH -t 02:30:00
#SBATCH --licenses=scratch
#SBATCH --no-requeue
#SBATCH -o /pscratch/sd/j/josephrb/eav139-u1a/job-%j.out
#SBATCH -e /pscratch/sd/j/josephrb/eav139-u1a/job-%j.err
# EAVAIL139 binding U1, a U job (EAVAIL139-BINDING-U1.md): binding 3's P job script with the U driver and the
# historical-pin worktree checks. One driver per LANE config, run concurrently (at most 8 at a time, so a failing
# lane stops only itself), each in /pscratch/sd/j/josephrb/eav139-u1a/<lane>. The conda setup is binding 1's (no set -e/-u before activate).
set -o pipefail
set -C
eval "$(/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda shell.bash hook)"
conda activate /global/homes/j/josephrb/.conda/envs/root_6_28 || { echo "[b3] conda activate failed"; exit 2; }
set -eu
export TMPDIR=/pscratch/sd/j/josephrb/eav139-u1a/tmp PYTHONUNBUFFERED=1
# M15 (ported): binding 3 has no pilot; each driver records its conda package set (env_check "record")
export EAV139_EXPECT_ENV_SHA256=none
mkdir -m 700 "$TMPDIR"
test -d /pscratch/sd/j/josephrb/eav139-u1a && test ! -L /pscratch/sd/j/josephrb/eav139-u1a || { echo "[b3] the job root is not a directory"; exit 3; }
test "$(git -C /pscratch/sd/j/josephrb/eav139-u1a/deploy rev-parse HEAD)" = "1e30cb91cce12a61f03217a01d4e730a791fa4f0" || { echo "[b3] /pscratch/sd/j/josephrb/eav139-u1a/deploy is not at 1e30cb91cce12a61f03217a01d4e730a791fa4f0"; exit 3; }
st=$(git -C /pscratch/sd/j/josephrb/eav139-u1a/deploy status --porcelain) || { echo "[b3] git status failed in the deploy"; exit 3; }
test -z "$st" || { echo "[b3] the deploy is dirty"; exit 3; }
# binding U1: each historical-pin worktree at its sha and clean (the producers run from these, at their pins)
for h in deploy-abdc88c5=abdc88c52b909cfc1eb658ae97bd9defc8f640e7 deploy-d5617470=d5617470a7d08215e1da5622722d348da6a148d1 deploy-fc8d1ee8=fc8d1ee8148b060cdcf68817bb2b852862ad28af; do
  d=${h%%=*}; v=${h#*=}
  test "$(git -C "/pscratch/sd/j/josephrb/eav139-u1a/$d" rev-parse HEAD)" = "$v" || { echo "[u1] /pscratch/sd/j/josephrb/eav139-u1a/$d is not at $v"; exit 3; }
  st=$(git -C "/pscratch/sd/j/josephrb/eav139-u1a/$d" status --porcelain) || { echo "[u1] git status failed in $d"; exit 3; }
  test -z "$st" || { echo "[u1] $d is dirty"; exit 3; }
done
# read u1-r1: no bytecode cache anywhere in the trees the producers import from (the drivers also set an absent
# PYTHONPYCACHEPREFIX); -B only stops writing caches, not reading them
pyc=$(find /pscratch/sd/j/josephrb/eav139-u1a/deploy $(for h in deploy-abdc88c5=abdc88c52b909cfc1eb658ae97bd9defc8f640e7 deploy-d5617470=d5617470a7d08215e1da5622722d348da6a148d1 deploy-fc8d1ee8=fc8d1ee8148b060cdcf68817bb2b852862ad28af; do printf '%s ' "/pscratch/sd/j/josephrb/eav139-u1a/${h%%=*}"; done) \( -name __pycache__ -o -name '*.pyc' \) -print -quit) \
    || { echo "[u1] the bytecode-cache search failed"; exit 3; }
test -z "$pyc" || { echo "[u1] a bytecode cache exists in a producer tree: $pyc"; exit 3; }
cd /pscratch/sd/j/josephrb/eav139-u1a/deploy || exit 3
# read b3-p-r1: the list itself is the one the connect wrote (its sha is filled into this script), and no index entry
# is assume-unchanged or skip-worktree (git status would not see a change behind one)
test "$(sha256sum < /pscratch/sd/j/josephrb/eav139-u1a/binding-files.sha256)" = "ef11745a2bbf98b6d27a992cb18c56117b6f6e61539d3bf1f618343351ecb339  -" || { echo "[b3] binding-files.sha256 is not the connect's list"; exit 3; }
lf=$(git -C /pscratch/sd/j/josephrb/eav139-u1a/deploy ls-files -v) || { echo "[b3] git ls-files failed"; exit 3; }
! printf '%s\n' "$lf" | grep -qv '^H ' || { echo "[b3] the deploy index has an entry not plainly tracked"; exit 3; }
sha256sum -c --strict --quiet /pscratch/sd/j/josephrb/eav139-u1a/binding-files.sha256 || { echo "[b3] a binding file is not at its sha"; exit 3; }
test "$(command -v python3)" = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3" || { echo "[b3] python3 is $(command -v python3), not /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"; exit 3; }
python3 -I -c 'import sys; print("[b3] python", sys.version.split()[0])'   # read b3-p-r3: -I, no startup hook before preflight
# the supervisor below needs bash arrays and `kill -0` polling (bash >= 4); test_sbatch_b2.py runs it under bash 5.2 and 4.4
[ "${BASH_VERSINFO[0]}" -ge 4 ] || { echo "[b3] bash $BASH_VERSION is older than 4"; exit 3; }
rc_all=0
pids=()
names=()
done_rc=()
run_one() {
  python3 -I -B /pscratch/sd/j/josephrb/eav139-u1a/deploy/docs/orchestration/state/v2-20261130/eavail139/binding-u1/eavail139_u1_job.py "/pscratch/sd/j/josephrb/eav139-u1a/deploy/docs/orchestration/state/v2-20261130/eavail139/binding-u1/$1" > "/pscratch/sd/j/josephrb/eav139-u1a/driver-${1%.json}.log" 2>&1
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
        grep -h '^\[STOP\]' "/pscratch/sd/j/josephrb/eav139-u1a/driver-${names[$i]%.json}.log" | sed 's|^|[b3] early: |' || true
        # read b3-p-r1: a driver killed outright (SIGKILL, the OOM killer) writes no STOP of its own; one is written for
        # it, first-column, so the fetch's ^[STOP] grep sees the family's failure
        if ! grep -q '^\[STOP\]' "/pscratch/sd/j/josephrb/eav139-u1a/driver-${names[$i]%.json}.log" 2>/dev/null; then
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
for cfg in config-ua-lane0.json config-ua-lane1.json config-ua-lane2.json config-ua-lane3.json config-ua-lane4.json config-ua-lane5.json config-ua-lane6.json config-ua-lane7.json; do
  reap
  while [ "$(running)" -ge 8 ]; do sleep 2; reap; done
  reap                                  # M13 (ported): a failure since the last poll is seen before this launch
  if [ "$failed" -ne 0 ]; then echo "[b3] a driver failed; $cfg and later endpoints are not launched"; rc_all=11; break; fi
  run_one "$cfg" &
  pids+=("$!"); names+=("$cfg")
done
while [ "$(running)" -gt 0 ]; do sleep 2; reap; done
reap
[ "$failed" -eq 0 ] || rc_all=11
for cfg in config-ua-lane0.json config-ua-lane1.json config-ua-lane2.json config-ua-lane3.json config-ua-lane4.json config-ua-lane5.json config-ua-lane6.json config-ua-lane7.json; do
  [ -f "/pscratch/sd/j/josephrb/eav139-u1a/driver-${cfg%.json}.log" ] || continue
  # the line stays first-column (the fetch's ^[STOP] grep must see it); the config is appended
  grep -h '^\[STOP\]\|^RESULT ok' "/pscratch/sd/j/josephrb/eav139-u1a/driver-${cfg%.json}.log" | sed "s|\$|  <${cfg%.json}>|" || true
done
echo "[b3] all drivers done, exit $rc_all"
exit $rc_all
