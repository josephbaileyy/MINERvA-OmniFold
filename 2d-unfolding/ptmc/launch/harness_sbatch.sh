#!/bin/bash
# Harness for pilot.sbatch and replicas.sbatch (a harmless-worker test, in debian:bookworm-slim). Copies with R, PY
# and the conda hook substituted run against stubs: srun records each step's --job-name and returns SRUN_FAIL_FOR's rc;
# squeue prints SQUEUE_L (the job's time limit) or fails; the conda hook prints a no-op conda or fails on CONDA_FAIL.
# One case per gate: every unit runs exactly once and is recorded, a failure propagates, and each script refuses every
# missing precondition (the node count, the stage, the rows pin, the conda hook, the record directory, the time limit).
set -u
H=/tmp/hs; rm -rf $H; mkdir -p $H/bin
pass=0; fail=0
ok() { if [ "$1" = 0 ]; then pass=$((pass+1)); echo "ok   $2"; else fail=$((fail+1)); echo "FAIL $2"; fi; }
cat > $H/bin/srun <<'S'
#!/bin/bash
for a in "$@"; do case "$a" in --job-name=*) n=${a#--job-name=};; esac; done
echo "$n" >> /tmp/hs/steps
[ "${SRUN_FAIL_FOR:-}" = "$n" ] && exit 1
exit 0
S
cat > $H/bin/squeue <<'S'
#!/bin/bash
[ "${SQUEUE_FAIL:-}" = 1 ] && exit 1
echo "${SQUEUE_L:-02:24:00}"
S
cat > $H/bin/seq <<'S'
#!/bin/bash
echo "$*" >> /tmp/hs/seq.calls
exec /usr/bin/seq "$@"
S
printf '#!/bin/bash\n"$@"\n' > $H/bin/time; chmod +x $H/bin/*
mkdir -p $H/global/conda/bin $H/activate.d $H/.conda/envs/root_6_28
# the hook prints a conda() that, like real conda, sources the environment's activate.d script into the calling shell;
# that script reads an unset variable, as root_6_28's activate-binutils_linux-64.sh does (pilot attempt 1, 62150363)
cat > $H/global/conda/bin/conda <<'S'
#!/bin/bash
[ "${CONDA_FAIL:-}" = 1 ] && exit 1
cat <<'F'
conda() {
  [ "$1" = activate ] || return 0
  . /tmp/hs/activate.d/fake.sh
  [ "${CONDA_RC:-0}" = 0 ] || return "$CONDA_RC"
  if [ -z "${CONDA_NOPREFIX:-}" ]; then
    if [ -n "${CONDA_CANON:-}" ]; then export CONDA_PREFIX="$(readlink -f "$2")"; else export CONDA_PREFIX="$2"; fi
  fi
}
F
S
ln -s $H $H/homelink  # a symlinked HOME, as NERSC's /global/homes/j/josephrb resolves to /global/u2/j/josephrb
printf ': "$PTMC_HARNESS_UNSET_VAR"\n' > $H/activate.d/fake.sh
chmod +x $H/global/conda/bin/conda
export PATH=$H/bin:$PATH HOME=$H SLURM_JOB_ID=4242 SLURM_JOB_NODELIST=nid[1-5]
unset PTMC_HARNESS_UNSET_VAR CONDA_PREFIX
PIN=cbf34bd8cad0f4978dc1aea22713eb5057bf521118dc7ce8d10b93b30defcb03
mk() { sed -e "s#/pscratch/sd/j/josephrb/ptmc-20261128#$H/R#g" -e "s#/usr/bin/time#$H/bin/time#" \
          -e "s#/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda#$H/global/conda/bin/conda#" \
          /h/$1 > $H/$1; }
fresh() { rm -rf $H/R $H/steps; mkdir -p $H/R/stage $H/R/logs; echo $PIN > $H/R/stage/rows.sha256; }
ready() { fresh; touch $H/R/stage/ready; }
proceed() { fresh; mkdir -p $H/R/units $H/R/pilot-post $H/R/replicas-check; echo PROCEED > $H/R/pilot-post/PROCEED
            echo 144 > $H/R/pilot-post/time_limit_minutes
            echo '{"recheck": "SAME", "time_limit_minutes": 144}' > $H/R/replicas-check/recheck.json; }
P() { out=$(SQUEUE_L=${PL:-1:00:00} SLURM_JOB_NUM_NODES=${NN:-2} bash $H/pilot.sbatch 2>&1); rc=$?; }
Q() { out=$(SLURM_JOB_NUM_NODES=${NN:-5} bash $H/replicas.sbatch 2>&1); rc=$?; }
refused() { [ "$rc" = 2 ] && printf '%s' "$out" | grep -q "REFUSED: $1" && [ ! -e $H/steps ]; }
# pilot
mk pilot.sbatch
ready; NN=3 P; refused "the allocation has '3' nodes"; ok $? "pilot: 3 nodes refuses"
ready; PL=1:30:00 P; refused "the job's time limit is 90 minutes, not 60"; ok $? "pilot: a time limit other than ptmc_remote.sh's 60 refuses"
ready; out=$(SQUEUE_FAIL=1 SQUEUE_L=1:00:00 SLURM_JOB_NUM_NODES=2 bash $H/pilot.sbatch 2>&1); rc=$?; refused "squeue failed"; ok $? "pilot: a failed squeue refuses"
fresh; P; refused "the stage is not ready"; ok $? "pilot: no ready refuses"
ready; mkdir $H/R/units; P; refused "units exists"; ok $? "pilot: an existing units dir refuses"
ready; echo abc > $H/R/stage/rows.sha256; P; refused "rows.sha256 is not the pinned rows"; ok $? "pilot: a wrong rows pin refuses"
ready; rm $H/R/stage/rows.sha256; P; refused "rows.sha256 unreadable"; ok $? "pilot: no rows.sha256 refuses"
ready; out=$(CONDA_FAIL=1 SQUEUE_L=1:00:00 SLURM_JOB_NUM_NODES=2 bash $H/pilot.sbatch 2>&1); rc=$?
refused "the conda hook failed"; ok $? "pilot: a failed conda hook refuses"
ready; mkdir -p $H/R/logs/pilot-4242; P; refused "mkdir"; ok $? "pilot: an existing record dir refuses"
ready; P
want=$(printf '%s\n' p_off_c p_R_c p_off_b1 p_R_b1 p_off_b2 p_off_b3 p_off_b4 p_off_b5 | sort | tr '\n' ' ')
[ "$rc" = 0 ] && [ "$(sort $H/steps | tr '\n' ' ')" = "$want" ] && [ "$(awk '$2=="0"' $H/R/logs/pilot-4242/outcomes | wc -l)" = 8 ]
ok $? "pilot: the 8 units, once each, 8 outcomes recorded"
ready; out=$(SRUN_FAIL_FOR=p_off_b3 SQUEUE_L=1:00:00 SLURM_JOB_NUM_NODES=2 bash $H/pilot.sbatch 2>&1); rc=$?
[ "$rc" = 6 ] && grep -qx 'p_off_b3 1' $H/R/logs/pilot-4242/outcomes && [ "$(wc -l < $H/R/logs/pilot-4242/outcomes)" = 8 ]
ok $? "pilot: a failed unit exits 6, every outcome recorded"
# replicas
mk replicas.sbatch
proceed; NN=4 Q; refused "the allocation has '4' nodes"; ok $? "replicas: 4 nodes refuses"
fresh; mkdir -p $H/R/units $H/R/pilot-post; Q; refused "no PROCEED"; ok $? "replicas: no PROCEED refuses"
proceed; rm $H/R/pilot-post/time_limit_minutes; Q; refused "no authorized time limit"; ok $? "replicas: no L refuses"
proceed; echo 1x > $H/R/pilot-post/time_limit_minutes; Q; refused "the authorized time limit"; ok $? "replicas: a malformed L refuses"
proceed; rm $H/R/replicas-check/recheck.json; Q; refused "no recheck record"; ok $? "replicas: no recheck record refuses (B1)"
proceed; echo 4300 > $H/R/replicas-check/recheck.claim; Q; refused "the recheck is claimed by job '4300'; this is job 4242"
ok $? "replicas: a recheck claimed by another job refuses, no lane started (confirm-3 B1)"
proceed; echo 145 > $H/R/pilot-post/time_limit_minutes; out=$(SQUEUE_L=2:25:00 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "the recheck record does not authorize L = 145"; ok $? "replicas: a stale L file the recheck did not authorize refuses (B1)"
proceed; out=$(SQUEUE_FAIL=1 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "squeue failed"; ok $? "replicas: a failed squeue refuses"
proceed; out=$(SQUEUE_L=UNLIMITED SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "the job's time limit 'UNLIMITED' does not parse"; ok $? "replicas: an UNLIMITED time limit refuses"
proceed; out=$(SQUEUE_L='1*1:00' SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "the job's time limit '1\*1:00' does not parse"; ok $? "replicas: a limit that bash arithmetic would evaluate refuses"
proceed; out=$(SQUEUE_L=02:24:01 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "the job's time limit is 145 minutes"; ok $? "replicas: a limit one second over L refuses"
proceed; out=$(SQUEUE_L=1-00:00:00 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "the job's time limit is 1440 minutes"; ok $? "replicas: a day-form limit over L refuses"
proceed; echo abc > $H/R/stage/rows.sha256; Q; refused "rows.sha256 is not the pinned rows"; ok $? "replicas: a wrong rows pin refuses"
proceed; out=$(CONDA_FAIL=1 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "the conda hook failed"; ok $? "replicas: a failed conda hook refuses"
proceed; mkdir -p $H/R/logs/replicas-4242; Q; refused "mkdir"; ok $? "replicas: an existing record dir refuses"
proceed; out=$(SQUEUE_L=2:00:00 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "the job's time limit is 120 minutes; the authorized L is 144"; ok $? "replicas: a limit below L refuses (it must be exactly L)"
proceed; rm -f $H/seq.calls; out=$(SQUEUE_L=2:24:00 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
[ "$rc" = 0 ] && [ ! -e $H/seq.calls ] && [ "$(cat $H/R/replicas-check/recheck.claim)" = 4242 ] && [ "$(awk '$3 == "0"' $H/R/logs/replicas-4242/lanes | wc -l)" = 20 ] && [ "$(sort -u $H/steps | wc -l)" = 199 ] && [ "$(wc -l < $H/steps)" = 199 ] && \
  ! grep -qx 'p_R_b1' $H/steps && grep -qx p_R_b2 $H/steps && grep -qx p_R_b200 $H/steps && \
  [ "$(cat $H/R/logs/replicas-4242/lane_* | awk '$2=="0"' | wc -l)" = 199 ] && grep -qx 'p_R_b22 0' $H/R/logs/replicas-4242/lane_0
ok $? "replicas: b = 2..200, 199 steps, each once, 199 outcomes, 20 lanes (no seq), lane 0 takes b22"
proceed; out=$(SRUN_FAIL_FOR=p_R_b57 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
[ "$rc" = 6 ] && [ "$(wc -l < $H/steps)" = 199 ] && grep -qx 'p_R_b57 1' $H/R/logs/replicas-4242/lane_15 && \
  grep -qx 'p_R_b77 0' $H/R/logs/replicas-4242/lane_15
ok $? "replicas: a failed unit exits 6, its lane continues, its outcome recorded"
# the activation (PTMC-REPILOT-DESIGN.md section 2a): the stub has teeth; set +u around it only; CONDA_PREFIX checked
printf 'set -u\neval "$(%s/global/conda/bin/conda shell.bash hook)"\nconda activate /x || echo REFUSED\n' "$H" > $H/teeth.sh
out=$(bash $H/teeth.sh 2>&1); rc=$?
[ "$rc" != 0 ] && printf '%s' "$out" | grep -q "unbound variable" && ! printf '%s' "$out" | grep -q REFUSED
ok $? "stub: under nounset its activate.d script aborts the caller (attempt 1), so || never runs"
ready; out=$(CONDA_RC=1 SQUEUE_L=1:00:00 SLURM_JOB_NUM_NODES=2 bash $H/pilot.sbatch 2>&1); rc=$?
refused "conda activate"; ok $? "pilot: a failed activation refuses"
ready; out=$(CONDA_NOPREFIX=1 SQUEUE_L=1:00:00 SLURM_JOB_NUM_NODES=2 bash $H/pilot.sbatch 2>&1); rc=$?
refused "conda activate did not set CONDA_PREFIX to root_6_28"; ok $? "pilot: an activation that sets no CONDA_PREFIX refuses"
ready; out=$(env -u SLURM_JOB_NODELIST SQUEUE_L=1:00:00 SLURM_JOB_NUM_NODES=2 bash $H/pilot.sbatch 2>&1); rc=$?
[ "$rc" != 0 ] && [ "$rc" != 2 ] && printf '%s' "$out" | grep -q "SLURM_JOB_NODELIST: unbound variable" && [ ! -e $H/steps ]
ok $? "pilot: nounset is back after the activation (an unset SLURM_JOB_NODELIST aborts)"
proceed; out=$(CONDA_RC=1 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "conda activate" && [ ! -e $H/R/replicas-check/recheck.claim ]; ok $? "replicas: a failed activation refuses before the recheck claim"
proceed; out=$(CONDA_NOPREFIX=1 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "conda activate did not set CONDA_PREFIX to root_6_28" && [ ! -e $H/R/replicas-check/recheck.claim ]; ok $? "replicas: no CONDA_PREFIX refuses before the recheck claim"
proceed; out=$(CONDA_FAIL=1 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
refused "the conda hook failed" && [ ! -e $H/R/replicas-check/recheck.claim ]; ok $? "replicas: a failed hook refuses before the recheck claim"
proceed; out=$(env -u SLURM_JOB_NODELIST SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
[ "$rc" != 0 ] && [ "$rc" != 2 ] && printf '%s' "$out" | grep -q "SLURM_JOB_NODELIST: unbound variable" && [ ! -e $H/steps ]
ok $? "replicas: nounset is back after the activation (an unset SLURM_JOB_NODELIST aborts)"
# after the independent read (Grok, 2026-11-29): a symlinked HOME with the canonical CONDA_PREFIX activates
ready; out=$(HOME=$H/homelink CONDA_CANON=1 SQUEUE_L=1:00:00 SLURM_JOB_NUM_NODES=2 bash $H/pilot.sbatch 2>&1); rc=$?
[ "$rc" = 0 ] && [ "$(wc -l < $H/steps)" = 8 ]; ok $? "pilot: a symlinked HOME with the canonical CONDA_PREFIX activates and runs"
proceed; out=$(HOME=$H/homelink CONDA_CANON=1 SQUEUE_L=2:24:00 SLURM_JOB_NUM_NODES=5 bash $H/replicas.sbatch 2>&1); rc=$?
[ "$rc" = 0 ] && [ "$(wc -l < $H/steps)" = 199 ]; ok $? "replicas: a symlinked HOME with the canonical CONDA_PREFIX activates and runs"
echo "pass $pass fail $fail"; [ "$fail" = 0 ]
