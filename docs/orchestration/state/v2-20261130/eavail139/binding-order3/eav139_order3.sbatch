#!/bin/bash
#SBATCH -A m3246
#SBATCH -C cpu
#SBATCH -q debug
#SBATCH -N 1
#SBATCH -t 00:30:00
#SBATCH -J eav139_order3
#SBATCH -o __ROOT__/job-%j.out
#SBATCH -e __ROOT__/job-%j.err
#SBATCH --licenses=scratch
#SBATCH --no-requeue
# EAVAIL139 order 3 (ORDER3-BINDING.md §3): ONE compute job, the declared deviation from "login, 0 node-h".
#   sbatch __ROOT__/eav139_order3.sbatch   (the launcher fills __ROOT__ by sed and refuses an unfilled placeholder;
#   the job name starts eav139_, so the launcher's sacct fence sees every one of ours)
# __ROOT__ is /pscratch/sd/j/josephrb/eav139-order3-<date>. The STAGE connect made it (refuse-if-exists) and filled staged/
# from the A9 HPSS tar plus the 8 validation references, ending with STAGE-PASS.txt. The job connect then adds deploy/ (the
# clone at M, clean) and inputs.json (the committed file, sha-checked). stdout/stderr go to __ROOT__/job-<id>.out/.err.
# The job reads ONLY staged/, deploy/, and A1 + the CVMFS GiBUU flux in place (the director, 2026-12-12). The shape is
# measurement-paper/phase1/mp3b/mp3b_job.sh: a COPY of setup_nuwro.sh per NuWro task under <NEW>/env/<task>, sourced
# in a subshell; no set -u (it aborts the UPS and conda activations); then the conda root_6_28 env.
# Steps, each a STOP on failure:
#   0. the job root holds STAGE-PASS.txt, staged/, deploy/ and inputs.json, and no gen5d/ or gen5d_fluxfix/ yet;
#   1. conda: the driver's verify --tag before (C-INPUT, under the C-ORIGINALS guard); the C-NULL references come from inputs.json;
#   2. UPS: C-NULL. The 135 macro (deploy's git blob at 2953727f^, sha 01e89fb2) on p1 and on the supplement must
#      give the inputs.json cnull digests bitwise. Then the 139 macro (deploy's own) on p1..p8 and on the supplement;
#   3. conda: the driver's build;
#   4. conda: the driver's verify --tag after.
# Writes only under <NEW>.
set -o pipefail
NEW=__ROOT__
case "$NEW" in /pscratch/sd/j/josephrb/eav139-order3-20[0-9][0-9][01][0-9][0-3][0-9]) ;; *) echo "[STOP] bad job root '$NEW'"; exit 2;; esac
T=$NEW/deploy
GS=$NEW/staged/MINERvA-OmniFold/3d-unfolding/genie
SS=$NEW/staged/s5p-20260926
FLAT139=$T/3d-unfolding/genie/nuwro_to_flat_5d.C
FLAT135=$NEW/code/nuwro_to_flat_5d_135.C
MACRO135_SHA=01e89fb215f1641554b750377e33ba01c1f4bc9462ccd45ae969a4499dbd9b81
MACRO139_SHA=f4d79daca331cbb702a4deea889e00513e774b270a92fc3836f85e22ae690a8e
echo "host $(hostname) start $(date -u +%FT%TZ) job ${SLURM_JOB_ID:-none} root $NEW"
[ -d "$T/.git" ] && [ -f "$NEW/inputs.json" ] && [ -d "$NEW/staged" ] || { echo "[STOP] $NEW lacks deploy/, staged/ or inputs.json"; exit 2; }
grep -qx "STAGE PASS" "$NEW/STAGE-PASS.txt" || { echo "[STOP] $NEW/STAGE-PASS.txt does not say STAGE PASS"; exit 2; }
[ -e "$NEW/gen5d" ] || [ -e "$NEW/gen5d_fluxfix" ] && { echo "[STOP] $NEW/gen5d or gen5d_fluxfix exists; refusing to overwrite"; exit 2; }
st=$(git -C "$T" status --porcelain) && [ -z "$st" ] || { echo "[STOP] deploy is dirty or unreadable"; exit 2; }
echo "deploy head $(git -C "$T" rev-parse HEAD)"
mkdir -p "$NEW/code" "$NEW/env" "$NEW/tmp" "$NEW/gen5d/nuwro_flat5d" "$NEW/gen5d_fluxfix/supp/nuwro" "$NEW/cnull" || exit 2
git -C "$T" show 2953727fc^:3d-unfolding/genie/nuwro_to_flat_5d.C > "$FLAT135" || { echo "[STOP] cannot stage the 135 macro"; exit 2; }
got135=$(sha256sum "$FLAT135" | cut -c1-64); got139=$(sha256sum "$FLAT139" | cut -c1-64)
[ "$got135" = "$MACRO135_SHA" ] || { echo "[STOP] the 135 macro is $got135, not $MACRO135_SHA"; exit 2; }
[ "$got139" = "$MACRO139_SHA" ] || { echo "[STOP] the 139 macro is $got139, not $MACRO139_SHA"; exit 2; }
echo "macros 135 $got135 139 $got139"

conda_on() {
  eval "$(/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda shell.bash hook)"
  conda activate "$HOME/.conda/envs/root_6_28"
  unset PYTHONPATH
  export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8 TMPDIR=$NEW/tmp
}
DRV=(python3 -B "$T/docs/orchestration/state/v2-20261130/eavail139/binding-order3/eav139_order3_build.py")

# 1. C-INPUT before anything is written (verify hashes every staged input, deploy file and in-place file); the C-NULL references
( conda_on
  echo "python $(command -v python3)"
  "${DRV[@]}" verify --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" --tag before || exit 3
  python3 -c 'import json,sys; c=json.load(open(sys.argv[1]))["cnull"]; print(c["p1"]["sha256"], c["supp"]["sha256"])' \
      "$NEW/inputs.json" > "$NEW/cnull/refs.txt" || exit 3
) || { echo "[STOP] verify before (rc=$?)"; exit 3; }
read -r REF_P1 REF_SUPP < "$NEW/cnull/refs.txt"
[[ "$REF_P1" =~ ^[0-9a-f]{64}$ && "$REF_SUPP" =~ ^[0-9a-f]{64}$ ]] || { echo "[STOP] bad C-NULL references"; exit 3; }

# 2. UPS env: C-NULL first (fail fast), then the 139 re-flatten
( mkdir -p "$NEW/env/nuwro" && cp "$T/3d-unfolding/genie/setup_nuwro.sh" "$NEW/env/nuwro/setup_nuwro.sh" || exit 2
  source "$NEW/env/nuwro/setup_nuwro.sh" > "$NEW/env/nuwro/setup.log" 2>&1
  cd "$NEW/cnull" || exit 2
  root -l -b -q "$FLAT135(\"$GS/work_nuwro_p1/nuwro_p1.root\",\"cnull_p1.root\")" > cnull_p1.log 2>&1 || exit 4
  root -l -b -q "$FLAT135(\"$SS/gen5d_fluxfix/supp/nuwro/nuwro_supp.root\",\"cnull_supp.root\")" > cnull_supp.log 2>&1 || exit 4
  [ "$(sha256sum cnull_p1.root | cut -c1-64)" = "$REF_P1" ] || { echo "[STOP] C-NULL FAIL p1 $(sha256sum cnull_p1.root)"; exit 5; }
  [ "$(sha256sum cnull_supp.root | cut -c1-64)" = "$REF_SUPP" ] || { echo "[STOP] C-NULL FAIL supp $(sha256sum cnull_supp.root)"; exit 5; }
  echo "C-NULL PASS p1 $REF_P1 supp $REF_SUPP $(date -u +%FT%TZ)"
  cd "$NEW/gen5d/nuwro_flat5d" || exit 2
  for i in 1 2 3 4 5 6 7 8; do
    root -l -b -q "$FLAT139(\"$GS/work_nuwro_p$i/nuwro_p$i.root\",\"nuwro_flat5d_p$i.root\")" > flat_p$i.log 2>&1 || exit 6
    [ -s "nuwro_flat5d_p$i.root" ] || exit 6
  done
  cd "$NEW/gen5d_fluxfix/supp/nuwro" || exit 2
  root -l -b -q "$FLAT139(\"$SS/gen5d_fluxfix/supp/nuwro/nuwro_supp.root\",\"nuwro_supp_flat5d.root\")" > flat_supp.log 2>&1 || exit 6
  [ -s nuwro_supp_flat5d.root ] || exit 6
  echo "FLATTEN 139 OK $(date -u +%FT%TZ)"
); rc=$?
[ "$rc" = 0 ] || { echo "[STOP] the UPS step (rc=$rc: 4 = C-NULL macro failed, 5 = C-NULL mismatch, 6 = 139 flatten)"; exit 3; }
sha256sum "$NEW"/gen5d/nuwro_flat5d/*.root "$NEW"/gen5d_fluxfix/supp/nuwro/*.root "$NEW"/cnull/*.root

# 3-4. conda: the builds, then C-INPUT again (the staged inputs are unchanged)
( conda_on
  cd "$NEW" || exit 2
  "${DRV[@]}" build --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" || exit 3
  "${DRV[@]}" verify --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" --tag after || exit 3
); rc=$?
[ "$rc" = 0 ] || { echo "[STOP] build or verify after (rc=$rc)"; exit 3; }
echo "ORDER3 PASS end $(date -u +%FT%TZ)"
