#!/bin/bash
#SBATCH -A m3246_g
#SBATCH -C gpu
#SBATCH -q debug
#SBATCH -N 1
#SBATCH --gpus-per-node=4
#SBATCH --exclusive
#SBATCH -t 00:30:00
#SBATCH -J eav139_order3
#SBATCH -o /pscratch/sd/j/josephrb/eav139-order3-20261215/job-%j.out
#SBATCH -e /pscratch/sd/j/josephrb/eav139-order3-20261215/job-%j.err
#SBATCH --licenses=scratch
#SBATCH --no-requeue
# EAVAIL139 order 3 (ORDER3-BINDING.md §3): ONE compute job, the declared deviation from "login, 0 node-h".
# GPU NODE (the director, 2026-12-15: the critical-path jobs leave the m3246 CPU allocation): one gpu debug node on
#   m3246_g, requested as every m3246_g job here is (-C gpu --gpus-per-node=4 -N 1 --exclusive; sacct shows QOS
#   gpu_debug). The job uses no GPU: its steps are single-core macros and the conda driver (8 threads), which a
#   64-core, 256 GB GPU node holds (the September builds took 15-140 s each, single-core).
#   sbatch /pscratch/sd/j/josephrb/eav139-order3-20261215/eav139_order3.sbatch   (the launcher fills /pscratch/sd/j/josephrb/eav139-order3-20261215 by sed and refuses an unfilled placeholder;
#   the job name starts eav139_, so the launcher's sacct fence sees every one of ours)
# /pscratch/sd/j/josephrb/eav139-order3-20261215 is /pscratch/sd/j/josephrb/eav139-order3-<date>. The STAGE connect made it (refuse-if-exists) and filled staged/
# from the A9 HPSS tar plus the 8 validation references, ending with STAGE-PASS.txt. The job connect then adds deploy/ (the
# clone at M, clean) and inputs.json (the committed file, sha-checked). stdout/stderr go to /pscratch/sd/j/josephrb/eav139-order3-20261215/job-<id>.out/.err.
# The job reads ONLY staged/, deploy/, and A1 + the CVMFS GiBUU flux in place (the director, 2026-12-12). The shape is
# measurement-paper/phase1/mp3b/mp3b_job.sh: a COPY of setup_nuwro.sh per NuWro task under <NEW>/env/<task>, sourced
# in a subshell; no set -u (it aborts the UPS and conda activations); then the conda root_6_28 env.
# Steps, each a STOP on failure:
#   0. the job root holds STAGE-PASS.txt, staged/, deploy/ and inputs.json, and no gen5d/ or gen5d_fluxfix/ yet;
#   0b. rev 7: the SL6 compat shim in env/genie_compat, then the real-env probe (the UPS ROOT builds a TTree), ~1 min;
#   1. conda: the driver's verify --tag before (C-INPUT, under the C-ORIGINALS guard), the C-NULL references included;
#   2. UPS (env/nuwro): the 135 macro (deploy's git blob at 2953727f^, sha 01e89fb2) re-flattens p1 and the supplement;
#   2b. conda: C-NULL (rev 11): the driver's cnull, MP-3b's control C1. Each frozen reference at its inputs.json digest
#      (whole file), then the fresh file equal to it in the twelve named branches and nTotal. A fresh ROOT file's own
#      bytes differ (job 63352965 compared them and could not pass). Nothing of 139 runs before C-NULL PASS;
#   2c. UPS (env/nuwro139, its own copy): the 139 macro (deploy's own) on p1..p8 and on the supplement;
#   3. conda: the driver's build;
#   4. conda: the driver's verify --tag after.
# Writes only under <NEW> (umask 077; every job dir is refused if it exists). The connect submits under env -i with
# HOME=/tmp, so HOME is set here explicitly; conda_on VERIFIES the activation (python path and CONDA_PREFIX) and the
# UPS setup is checked (read 1, 12-12). inputs.json and the deploy HEAD are checked against the digests the connect
# filled in (da9485ec66c01dce6dea4a28f9692174f9bb568761de445a0f6b63629370fc00, 94fec68b5afd497c4df86fd8e7fb5f9334ffdb3c) before anything reads them.
set -o pipefail
umask 077
NEW=/pscratch/sd/j/josephrb/eav139-order3-20261215
export HOME=/global/homes/j/josephrb
ENV_PREFIX=/global/homes/j/josephrb/.conda/envs/root_6_28
INPUTS_SHA=da9485ec66c01dce6dea4a28f9692174f9bb568761de445a0f6b63629370fc00
M=94fec68b5afd497c4df86fd8e7fb5f9334ffdb3c
case "$NEW" in /pscratch/sd/j/josephrb/eav139-order3-20[0-9][0-9][01][0-9][0-3][0-9]) ;; *) echo "[STOP] bad job root '$NEW'"; exit 2;; esac
T=$NEW/deploy
GS=$NEW/staged/MINERvA-OmniFold/3d-unfolding/genie
SS=$NEW/staged/s5p-20260926
FLAT139=$T/3d-unfolding/genie/nuwro_to_flat_5d.C
FLAT135=$NEW/code/135/nuwro_to_flat_5d.C      # rev 6: ROOT calls the function named after the FILE (job 63062532)
MACRO135_SHA=01e89fb215f1641554b750377e33ba01c1f4bc9462ccd45ae969a4499dbd9b81
MACRO139_SHA=f4d79daca331cbb702a4deea889e00513e774b270a92fc3836f85e22ae690a8e
echo "host $(hostname) start $(date -u +%FT%TZ) job ${SLURM_JOB_ID:-none} root $NEW"
[ -d "$T/.git" ] && [ -f "$NEW/inputs.json" ] && [ -d "$NEW/staged" ] || { echo "[STOP] $NEW lacks deploy/, staged/ or inputs.json"; exit 2; }
printf 'STAGE PASS\n' | cmp -s - "$NEW/STAGE-PASS.txt" || { echo "[STOP] $NEW/STAGE-PASS.txt is not exactly STAGE PASS"; exit 2; }
[ -e "$NEW/gen5d" ] || [ -e "$NEW/gen5d_fluxfix" ] && { echo "[STOP] $NEW/gen5d or gen5d_fluxfix exists; refusing to overwrite"; exit 2; }
st=$(git -C "$T" status --porcelain) && [ -z "$st" ] || { echo "[STOP] deploy is dirty or unreadable"; exit 2; }
[ "$(git -C "$T" rev-parse HEAD)" = "$M" ] || { echo "[STOP] deploy is not at $M"; exit 2; }
[ "$(sha256sum "$NEW/inputs.json" | cut -c1-64)" = "$INPUTS_SHA" ] || { echo "[STOP] inputs.json is not $INPUTS_SHA"; exit 2; }
echo "deploy head $M; inputs.json $INPUTS_SHA"
# read 2: the job's own records are written by path later; none may exist yet (a planted link would be followed)
for f in verify-before.json verify-after.json order3-receipt.json; do
  [ ! -e "$NEW/$f" ] && [ ! -L "$NEW/$f" ] || { echo "[STOP] $NEW/$f exists"; exit 2; }
done
for d in code env tmp gen5d gen5d_fluxfix cnull; do
  [ ! -e "$NEW/$d" ] && [ ! -L "$NEW/$d" ] || { echo "[STOP] $NEW/$d exists"; exit 2; }
  mkdir "$NEW/$d" || { echo "[STOP] mkdir $NEW/$d"; exit 2; }
done
mkdir "$NEW/code/135" "$NEW/gen5d/nuwro_flat5d" "$NEW/gen5d_fluxfix/supp" "$NEW/gen5d_fluxfix/supp/nuwro" "$NEW/env/nuwro" "$NEW/env/nuwro139" "$NEW/env/probe" "$NEW/env/genie_compat" || exit 2
# rev 7 (job 63095589: "libssl.so.10: cannot open shared object file", so libTree failed to load). GENIE_COMPAT is this
# job's own env/genie_compat, and setup_nuwro.sh adds only libxxhash.so.0 there; the SL6 shims come from setup_genie.sh
# (:48-58), which wrote them into $HOME/.genie_compatlibs, the dir MP-3b and the September builds used. So the shim is
# filled here: the pinned real targets of 3d-unfolding/genie/pg_pins.json compat_libs (regular files, sha-checked), and
# setup_genie.sh's pcre links, each linked only if its target exists, as setup_genie.sh does.
MC=/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3
shim() {   # shim NAME TARGET [SHA256]: one new link env/genie_compat/NAME -> TARGET
  local got
  if [ -n "${3:-}" ]; then
    [ -f "$2" ] && [ ! -L "$2" ] || { echo "[STOP] shim target $2 is not a regular file"; return 1; }
    got=$(sha256sum "$2" | cut -c1-64) && [ "$got" = "$3" ] || { echo "[STOP] shim target $2 is ${got:-unreadable}, not $3"; return 1; }
  fi
  [ ! -e "$NEW/env/genie_compat/$1" ] && [ ! -L "$NEW/env/genie_compat/$1" ] || { echo "[STOP] shim $1 exists"; return 1; }
  ln -s "$2" "$NEW/env/genie_compat/$1" || { echo "[STOP] cannot link shim $1"; return 1; }
}
shim libssl.so.10 "$MC/usr/lib64/libssl.so.1.0.1e" 09014658ec1cf8732017a140682980df6c1b864000d03785d0190b9c159e36b8 || exit 2
shim libcrypto.so.10 "$MC/usr/lib64/libcrypto.so.1.0.1e" e2d490bd55499035af622d53386ea8a45601f4d62747a495a2e657df6ca73c1b || exit 2
for l in usr/lib64/libpcreposix.so.0 usr/lib64/libpcreposix.so.0.0.0 lib64/libpcre.so.0 lib64/libpcre.so.0.0.1; do
  if [ -e "$MC/$l" ]; then shim "$(basename "$l")" "$MC/$l" || exit 2; else echo "shim: no $MC/$l (skipped, as setup_genie.sh does)"; fi
done
echo "shim: $(ls "$NEW/env/genie_compat" | tr '\n' ' ')"
# rev 7: the real-env probe, before any staging work. The UPS ROOT must construct and fill a TTree under this shim, so an
# environment failure costs about a minute, not a cycle (the laptop ROOT cannot stand in for it). The probe sources its
# OWN copy of setup_nuwro.sh (env/probe), as MP-3b gives each task one, so the UPS step's env/nuwro copy and its
# nuwro_home_dbg links are made once (read 6: a second source would re-run `ln -sf` onto the data dir link).
cp "$T/3d-unfolding/genie/setup_nuwro.sh" "$NEW/env/probe/setup_nuwro.sh" || exit 2
printf '%s\n' 'void probe_ttree() {' '  TTree t("t", "t"); int x = 1;' '  if (!t.Branch("x", &x)) gSystem->Exit(1);' \
  '  if (t.Fill() <= 0 || t.GetEntries() != 1) gSystem->Exit(1);' '  printf("PROBE TTREE OK\n");' '}' > "$NEW/tmp/probe_ttree.C" || exit 2
( export TMPDIR=$NEW/tmp GENIE_COMPAT=$NEW/env/genie_compat
  source "$NEW/env/probe/setup_nuwro.sh" > "$NEW/env/probe/setup.log" 2>&1 || exit 1
  command -v root > /dev/null || exit 1
  cd "$NEW/tmp" || exit 1
  root -n -l -b -q "$NEW/tmp/probe_ttree.C" > "$NEW/env/probe/probe.log" 2>&1 || exit 1
  grep -q -E 'cannot open shared object|Failed to load library|unresolved while linking|Failed to call' "$NEW/env/probe/probe.log"
  [ "$?" = 1 ] || exit 1      # read 6: only a clean scan (grep rc 1) passes; rc 2 (unreadable) is not clean
  grep -qx 'PROBE TTREE OK' "$NEW/env/probe/probe.log" || exit 1
) || { echo "[STOP] the UPS ROOT env probe failed (env/probe/probe.log, env/probe/setup.log)"; exit 3; }
echo "ENV PROBE OK $(date -u +%FT%TZ)"
git -C "$T" show 2953727fc^:3d-unfolding/genie/nuwro_to_flat_5d.C > "$FLAT135" || { echo "[STOP] cannot stage the 135 macro"; exit 2; }
got135=$(sha256sum "$FLAT135" | cut -c1-64); got139=$(sha256sum "$FLAT139" | cut -c1-64)
[ "$got135" = "$MACRO135_SHA" ] || { echo "[STOP] the 135 macro is $got135, not $MACRO135_SHA"; exit 2; }
[ "$got139" = "$MACRO139_SHA" ] || { echo "[STOP] the 139 macro is $got139, not $MACRO139_SHA"; exit 2; }
echo "macros 135 $got135 139 $got139"
# rev 6: `root -q 'X.C(args)'` calls the function named X; a file of another name is only loaded and root exits 0
for mac in "$FLAT135" "$FLAT139"; do
  fn=$(basename "$mac" .C)
  grep -q "^void $fn(const char\* fin, const char\* fout) {\$" "$mac" || { echo "[STOP] $mac defines no $fn(fin, fout); root would only load it"; exit 2; }
done

conda_on() {   # returns nonzero unless the env is the one named, by python path AND CONDA_PREFIX
  local hook
  hook=$(/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda shell.bash hook) || return 1
  eval "$hook" || return 1
  conda activate "$ENV_PREFIX" || return 1
  unset PYTHONPATH
  export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8 TMPDIR=$NEW/tmp
  [ "${CONDA_PREFIX:-}" = "$ENV_PREFIX" ] || { echo "[STOP] CONDA_PREFIX is '${CONDA_PREFIX:-}', not $ENV_PREFIX"; return 1; }
  [ "$(command -v python3)" = "$ENV_PREFIX/bin/python3" ] || { echo "[STOP] python3 is $(command -v python3)"; return 1; }
  # read 2: the RUNNING interpreter is the env's (an activation hook could set PYTHONHOME or a different bin/python3)
  [ -z "${PYTHONHOME:-}" ] || { echo "[STOP] PYTHONHOME is set ($PYTHONHOME)"; return 1; }
  [ "$(python3 -I -c 'import sys; print(sys.prefix)')" = "$ENV_PREFIX" ] || { echo "[STOP] python3's sys.prefix is not $ENV_PREFIX"; return 1; }
}
# rev 6: one root call; its rc alone proves nothing (a missing function is a warning and rc 0), so the log and the output decide
flat() {   # flat MACRO INPUT OUTPUT LOG
  local g
  [ ! -e "$3" ] && [ ! -L "$3" ] || { echo "[STOP] $3 exists before root ($1)"; return 1; }
  root -n -l -b -q "$1(\"$2\",\"$3\")" > "$4" 2>&1 || { echo "[STOP] root rc=$? on $1 -> $3"; return 1; }
  grep -q "Failed to call" "$4"; g=$?
  [ "$g" = 1 ] || { echo "[STOP] root did not call $(basename "$1" .C) in $1 ($4; grep rc=$g)"; return 1; }
  [ -f "$3" ] && [ ! -L "$3" ] && [ -s "$3" ] || { echo "[STOP] root wrote no $3 ($1)"; return 1; }
}
DRV=(python3 -s -B "$T/docs/orchestration/state/v2-20261130/eavail139/binding-order3/eav139_order3_build.py")

# 1. C-INPUT before anything is written (verify hashes every staged input, deploy file and in-place file, and the C-NULL references)
( conda_on || exit 3
  echo "python $(command -v python3)"
  "${DRV[@]}" verify --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" --tag before || exit 3
) || { echo "[STOP] verify before (rc=$?)"; exit 3; }

# 2. UPS env: the 135 re-flatten of p1 and the supplement, for C-NULL
( cp "$T/3d-unfolding/genie/setup_nuwro.sh" "$NEW/env/nuwro/setup_nuwro.sh" || exit 2
  export TMPDIR=$NEW/tmp GENIE_COMPAT=$NEW/env/genie_compat       # setup_nuwro.sh's default is $HOME/.genie_compatlibs
  source "$NEW/env/nuwro/setup_nuwro.sh" > "$NEW/env/nuwro/setup.log" 2>&1 || { echo "[STOP] setup_nuwro.sh failed"; exit 2; }
  command -v root > /dev/null || { echo "[STOP] no root after setup_nuwro.sh"; exit 2; }
  cd "$NEW/cnull" || exit 2
  flat "$FLAT135" "$GS/work_nuwro_p1/nuwro_p1.root" cnull_p1.root cnull_p1.log || exit 4
  flat "$FLAT135" "$SS/gen5d_fluxfix/supp/nuwro/nuwro_supp.root" cnull_supp.root cnull_supp.log || exit 4
); rc=$?
[ "$rc" = 0 ] || { echo "[STOP] the UPS 135 step (rc=$rc: 2 = env, 4 = C-NULL macro failed)"; exit 3; }

# 2b. conda: C-NULL (rev 11, DIR-RULING-ORDER3-R11-20261217), MP-3b's C1; it prints the C-NULL PASS line, else a [STOP]
( conda_on || exit 3
  "${DRV[@]}" cnull --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" || exit 5
); rc=$?
[ "$rc" = 0 ] || { echo "[STOP] C-NULL (rc=$rc: 3 = conda, 5 = C1 failed; cnull/cnull.json)"; exit 3; }

# 2c. UPS env from its OWN copy (read 6: one copy is never sourced twice): the 139 re-flatten
( cp "$T/3d-unfolding/genie/setup_nuwro.sh" "$NEW/env/nuwro139/setup_nuwro.sh" || exit 2
  export TMPDIR=$NEW/tmp GENIE_COMPAT=$NEW/env/genie_compat
  source "$NEW/env/nuwro139/setup_nuwro.sh" > "$NEW/env/nuwro139/setup.log" 2>&1 || { echo "[STOP] setup_nuwro.sh (139) failed"; exit 2; }
  command -v root > /dev/null || { echo "[STOP] no root after setup_nuwro.sh (139)"; exit 2; }
  cd "$NEW/gen5d/nuwro_flat5d" || exit 2
  for i in 1 2 3 4 5 6 7 8; do
    flat "$FLAT139" "$GS/work_nuwro_p$i/nuwro_p$i.root" "nuwro_flat5d_p$i.root" "flat_p$i.log" || exit 6
  done
  cd "$NEW/gen5d_fluxfix/supp/nuwro" || exit 2
  flat "$FLAT139" "$SS/gen5d_fluxfix/supp/nuwro/nuwro_supp.root" nuwro_supp_flat5d.root flat_supp.log || exit 6
  echo "FLATTEN 139 OK $(date -u +%FT%TZ)"
); rc=$?
[ "$rc" = 0 ] || { echo "[STOP] the UPS 139 step (rc=$rc: 2 = env, 6 = 139 flatten)"; exit 3; }
sha256sum "$NEW"/gen5d/nuwro_flat5d/*.root "$NEW"/gen5d_fluxfix/supp/nuwro/*.root "$NEW"/cnull/*.root \
    || { echo "[STOP] sha256 of the flattened files"; exit 3; }

# 3-4. conda: the builds, then C-INPUT again (the staged inputs are unchanged)
( conda_on || exit 3
  cd "$NEW" || exit 2
  "${DRV[@]}" build --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" || exit 3
  "${DRV[@]}" verify --inputs "$NEW/inputs.json" --new "$NEW" --tree "$T" --tag after || exit 3
); rc=$?
[ "$rc" = 0 ] || { echo "[STOP] build or verify after (rc=$rc)"; exit 3; }
echo "ORDER3 PASS end $(date -u +%FT%TZ)"
