#!/bin/bash
#SBATCH --account=m3246
#SBATCH --constraint=cpu
#SBATCH --qos=debug
#SBATCH --nodes=1
#SBATCH --time=00:30:00
#SBATCH --exclusive
#SBATCH --no-requeue
#SBATCH --export=ALL,HOME=/global/homes/j/josephrb
# Fix study step (iv), T1: the prep-cost probe (fs4_t1_prep_probe.py; the compute-director's direction of 2026-12-10:
# measure prep's threading on the real set build before the runner is written). One debug node, 0:30: eight copies
# of step (iii)'s S-member prep at once, set E1 only, each timed by phase and by role, and each built E1 file compared
# with step (iii)'s set at pfbs-20261210/edges (read only, at its INDEX sha256). Writes only under <root>, which must
# be new; the edges it builds are used by nothing.
#   sbatch --job-name=fs4_t1_prepprobe --output=<root>-%j.out sbatch_fs4_t1_prep_probe.sh <deploy> <pin> <root>
# Refuses (exit 2, before anything is read) unless: inside a Slurm job; Slurm's readback shows QOS debug or debug_*
# and TimeLimit 00:30:00; the deploy is at <pin> with no modified or untracked file; <root> does not exist; the
# reference INDEX is at its pinned sha256 (each copy re-checks it on the bytes it compares). The probe's own exit is
# the job's: 0 only if all eight copies built, recorded, and compared equal.
set -u
fail() { echo "[fs4p] refusing: $*" >&2; exit 2; }
[ $# -eq 3 ] || fail "usage: sbatch_fs4_t1_prep_probe.sh <deploy> <pin> <root>"
D="$1"; PIN="$2"; OUT="$3"
NPZ=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz
BKG=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz
IDX=/pscratch/sd/j/josephrb/pfbs-20261210/edges/INDEX.json
IDX_SHA256=8c9e81f5e40be6d3d08e92bd3d222c1d2b07d5957b8ef4b8c52cab68ce659927
COPIES=8
[ -n "${SLURM_JOB_ID-}" ] || fail "outside a Slurm job"
JOBINFO=$(scontrol show job "$SLURM_JOB_ID") || fail "scontrol show job failed"
QOS=$(printf '%s\n' "$JOBINFO" | tr ' ' '\n' | sed -n 's/^QOS=//p' | head -1)
TL=$(printf '%s\n' "$JOBINFO" | tr ' ' '\n' | sed -n 's/^TimeLimit=//p' | head -1)
case "$QOS" in debug|debug_*) ;; *) fail "QOS is '$QOS', not debug" ;; esac
[ "$TL" = 00:30:00 ] || fail "TimeLimit is '$TL', not 00:30:00"
head_sha=$(git -C "$D" rev-parse HEAD 2>/dev/null) || fail "the deploy $D is not a git checkout"
[ "$head_sha" = "$PIN" ] || fail "deploy HEAD=$head_sha, pinned $PIN"
st=$(git --no-optional-locks -C "$D" status --porcelain) || st="(git status failed)"
[ -z "$st" ] || fail "the deploy has modified tracked or untracked files: $st"
[ ! -e "$OUT" ] && [ ! -L "$OUT" ] || fail "the root $OUT exists"
idx=$(sha256sum "$IDX" 2>/dev/null | cut -d' ' -f1)
[ "$idx" = "$IDX_SHA256" ] || fail "the reference INDEX $IDX is not at $IDX_SHA256 (got '$idx')"
# set -u is off for the source only: setup_salloc_env.sh reads variables a job submitted under env -i may not have
# (its line 23 reads SCRATCH; its conda hook and sub-setups are not written for set -u), and under set -u a
# non-interactive bash exits at the first one (exit 1), before this line's fail() could report. Job 62964340 left an
# empty .out (the source's stderr was discarded), so first the same source under set -u, in a subshell that changes
# nothing here, its rc and stderr written to the .out as the evidence; then the real source, its stderr kept.
chk=$( ( set -u; source "$D/setup_salloc_env.sh" ) 2>&1 > /dev/null ); chk_rc=$?
echo "[fs4p] set -u source check: rc=$chk_rc" >&2
[ -z "$chk" ] || printf '%s\n' "$chk" | sed 's/^/[fs4p] set -u source check: /' >&2
set +u
source "$D/setup_salloc_env.sh" > /dev/null || fail "setup_salloc_env.sh failed"
set -u
echo "[fs4p] setup sourced" >&2
cd "$D/nd-unfolding" || fail "no nd-unfolding in the deploy"
RATIO="$D/$(python3 -c 'import sys; sys.path.insert(0, "."); import rounding_mechanism_probe as r; print(r.STABILITY["ratio"])')" \
    || fail "the stability ratio path"
echo "[fs4p] job=$SLURM_JOB_ID host=$(hostname) pin=$PIN qos=$QOS start=$(date -u +%FT%TZ) nproc=$(nproc)"
python3 -c 'import lightgbm, numpy, sys; print("[fs4p] python", sys.version.split()[0], "numpy", numpy.__version__, "lightgbm", lightgbm.__version__)'
env | grep -E '^(OMP|MKL|OPENBLAS|NUMEXPR)_' | sed 's/^/[fs4p] env /'
python3 -B fs4_t1_prep_probe.py run --copies "$COPIES" --out "$OUT" --compare-index "$IDX" \
    --compare-index-sha256 "$IDX_SHA256" -- \
    --npz "$NPZ" --bkg "$BKG" --expect-npz-sha256 07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f \
    --expect-bkg-sha256 2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955 --config R --iters 5 \
    --threads 32 --construction pseudo --truth eavail_shape --amplitude 1.0 --eavail-ratio "$RATIO" \
    --pseudo-seed 990000 --pairs=-:- --tag fs4_t1_probe --out "$OUT/prep-unused"
rc=$?
echo "[fs4p] probe rc=$rc end=$(date -u +%FT%TZ)"
exit "$rc"
