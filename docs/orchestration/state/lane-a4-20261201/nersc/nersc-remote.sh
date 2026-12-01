#!/bin/bash
# Runs ON a NERSC login node via `ssh ... bash -s`. Verifies the copied epoch, restores the 369 A4 paths from the bundle
# alone into a temporary scratch clone, and records the queue and the scratch checkouts. Writes under $N and the temp dir.
set -uo pipefail
# Read-only against every checkout: no index refresh, no index.lock (git status otherwise may rewrite .git/index).
# Read-only against every checkout: no index refresh, no index.lock (git status otherwise may rewrite .git/index).
export GIT_OPTIONAL_LOCKS=0
A4_PATHS=(docs/orchestration/runs docs/orchestration/state/preflight-20260906-r5
  docs/orchestration/state/preflight-20260907-r5-followup docs/orchestration/state/r5-capture-20260910
  docs/orchestration/state/producers-oi126-r5 docs/orchestration/state/result-20260923-issue26-issue5
  docs/orchestration/state/p3f-hpss-to-cfs-20260818 docs/orchestration/state/transport-probe-20260908
  docs/orchestration/state/pm-inspection-test-evidence-20260908 nd-unfolding/pet/final_design/results/dev3N
  nd-unfolding/pet/final_design/results/s3n nd-unfolding/pet/final_design/results/smokeX
  nd-unfolding/pet/runtime_runs nd-unfolding/pet/source_audit_runs)
# The checkouts to scan: an explicit list, no glob. Built by command from the NERSC checkout paths named in records on
# main c58c0aa460fd and in the 2026-09-24 epoch's nersc-worktrees.txt, plus the frozen gate5 worktree.
CHECKOUTS=(
  /pscratch/sd/j/josephrb/MINERvA-OmniFold
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-2d-coverage-20261005
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-Analysis-Note
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-eavailscale-20260923
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-fe
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-gbdt-20260922
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-i30-20260923
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-ki84-20261006
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-l2-20260921
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-pet-packing-20260913
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-pet-routing-20260911
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-pet-routing-retry1-20260911
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-production-interface
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-s5p
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-sb1-2b35ba52
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-strip-20260923
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-wclosure-20261012
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-xr-b838fc02
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-xrl-92386d3f
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-xrl-probe-ad786c68
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-xrr-9ec77fa1
  /pscratch/sd/j/josephrb/MINERvA-OmniFold-zdet-20260918
  /pscratch/sd/j/josephrb/gate5-data-only-frozen-377c713
  /pscratch/sd/j/josephrb/pet-roundoff-preparation-20260910
  /pscratch/sd/j/josephrb/pet-runtime-numerics-20260910
  /pscratch/sd/j/josephrb/pet-runtime-synthetic-20260910
  /pscratch/sd/j/josephrb/pet-v2-source-audit-58832843
)
# cov2d's 36 protected paths, embedded by command from production-config.ready.json (cov2d_protected_paths), blob
# 44e92534f2ab at main c58c0aa460fd.
PROTECTED=(
  /pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt
  /pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out/ER/xsec.root
  /pscratch/sd/j/josephrb/2d-closeout-re2-20261023/partb/out
  /pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root
  /pscratch/sd/j/josephrb/cov2d-run-20261104
  /pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux
  /pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_MEFHC_universes_full.root
  /global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010/xr-input/runEventLoopOmniFold_MEFHC.root
  /pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz
  /pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz
  /pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware
  /pscratch/sd/j/josephrb/s5p-20260926/bank_detector
  /pscratch/sd/j/josephrb/fd-1b-20261030/pins.json
  /pscratch/sd/j/josephrb/fd-1b-staged-20261102/stage1/in/flux_universes.npz
  /pscratch/sd/j/josephrb/fd-f1-20261027/f1b3/prep
  /pscratch/sd/j/josephrb/fd-1b-inv-20261101/i0/in
  /pscratch/sd/j/josephrb/ll5d-calib-20261108
  /pscratch/sd/j/josephrb/ll5d-calib-2-20261109
  /pscratch/sd/j/josephrb/ll5d-calib-3-20261110
  /pscratch/sd/j/josephrb/ll5d-gate-g18-20261108
  /pscratch/sd/j/josephrb/ll5d-gate-ar23-20261108
  /pscratch/sd/j/josephrb/ll5d-gate-2-g18-20261110
  /pscratch/sd/j/josephrb/ll5d-gate-2-ar23-20261110
  /pscratch/sd/j/josephrb/ll5d-vicheck-20261110
  /pscratch/sd/j/josephrb/ll5d-pilot-r1
  /pscratch/sd/j/josephrb/ll5d-unfolds-r1
  /pscratch/sd/j/josephrb/ll5d-bulk-r1
  /pscratch/sd/j/josephrb/ll5d-null-r1
  /pscratch/sd/j/josephrb/ll5d-readout-r1
  /pscratch/sd/j/josephrb/cov2d-inputs-20261104
  /pscratch/sd/j/josephrb/cov2d-g2r-20261112
  /pscratch/sd/j/josephrb/cov2d-g2r-deploy-j1
  /pscratch/sd/j/josephrb/cov2d-re2shapes-20261114
  /pscratch/sd/j/josephrb/cov2d-re2shapes-20261115
  /pscratch/sd/j/josephrb/cov2d-cr-g2r-20261116
  /pscratch/sd/j/josephrb/cov2d-xk-g2r-20261116
)
SCRATCH_PREFIX=/pscratch/sd/j/josephrb
rel() { [ "$1" = "$2" ] || [ "${1#"$2"/}" != "$1" ] || [ "${2#"$1"/}" != "$2" ]; }   # equal, under or above
# checkout_status <root> <outfile>: <root> replaces $SCRATCH_PREFIX in both lists (the real root on NERSC, a stand-in in
# the harness). Skip-before-touch: a checkout equal to or under a protected path is skipped and logged before anything
# under it is stat'ed. A checkout that CONTAINS protected paths is scanned only if no A4 pathspec is equal to, under or
# above one of them (else the script refuses), and status never lists untracked files.
checkout_status() {
  local root=$1 out=$2 c d p q a contained skip dirty
  : > "$out"
  for c in "${CHECKOUTS[@]}"; do
    d=$root${c#"$SCRATCH_PREFIX"}; skip=; contained=0
    for p in "${PROTECTED[@]}"; do
      q=$root${p#"$SCRATCH_PREFIX"}
      if [ "$d" = "$q" ] || [ "${d#"$q"/}" != "$d" ]; then skip=$p; break; fi
      if [ "${q#"$d"/}" != "$q" ]; then
        contained=$((contained+1))
        for a in "${A4_PATHS[@]}"; do rel "$d/$a" "$q" && { echo "REMOTE-REFUSED: pathspec $a overlaps protected $p"; return 16; }; done
      fi
    done
    if [ -n "$skip" ]; then printf '%s\tskipped-protected\t%s\t-\n' "$c" "$skip" >> "$out"; continue; fi
    if [ ! -e "$d/.git" ]; then printf '%s\tnot-a-checkout\t-\t-\n' "$c" >> "$out"; continue; fi
    dirty=$(git --no-optional-locks -C "$d" status --porcelain --untracked-files=no -- "${A4_PATHS[@]}" 2>/dev/null | wc -l)
    printf '%s\tchecked\t%s\t%s\tcontains-protected=%s\n' "$c" "$(git --no-optional-locks -C "$d" rev-parse --short=12 HEAD 2>/dev/null)" $dirty $contained >> "$out"
  done
}
# Harness entry: bash nersc-remote.sh --loop-only <root> <outfile> [extra...] runs only the checkout loop under a stand-in root.
# Extra checkout paths after <outfile> are appended to CHECKOUTS (harness only: the protected-skip cases).
if [ "${1:-}" = --loop-only ]; then r=$2; o=$3; shift 3; CHECKOUTS+=("$@"); checkout_status "$r" "$o"; exit $?; fi
N=/global/homes/j/josephrb/evidence/repository-epochs/lane-a4-2026-12-01-6717315f
T=evidence/lane-a4-2026-12-01-6717315f
TMP=/pscratch/sd/j/josephrb/restore-test-lane-a4-20261201
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
cd "$N" || { echo "REMOTE-REFUSED: no $N"; exit 11; }
nice -n 19 sha256sum -c SHA256SUMS > nersc-sha256sum-c.txt 2>&1; rc=$?
echo "sha256sum -c rc=$rc ($(grep -c ': OK$' nersc-sha256sum-c.txt) OK of $(wc -l < SHA256SUMS))"
[ $rc -eq 0 ] || exit 12
[ -e "$TMP" ] && { echo "REMOTE-REFUSED: $TMP exists"; exit 13; }
nice -n 19 git clone -q --no-checkout "$N/repository-all.bundle" "$TMP/repo" || exit 14
{ echo "tag_commit=$(git -C $TMP/repo rev-parse $T^{commit})"; echo "tag_object=$(git -C $TMP/repo rev-parse $T)"; } > nersc-bundle-recovery-proof.txt
ok=0; bad=0
while IFS=$'\t' read -r p b s; do
  got=$(git -C "$TMP/repo" show "$T:$p" 2>/dev/null | sha256sum | cut -d' ' -f1)
  if [ "$got" = "$s" ]; then ok=$((ok+1)); else bad=$((bad+1)); echo "MISMATCH $p" >> nersc-bundle-recovery-proof.txt; fi
done < family-blobs.tsv
echo "restored_ok=$ok mismatches=$bad of $(wc -l < family-blobs.tsv)" >> nersc-bundle-recovery-proof.txt
echo "restore: ok=$ok bad=$bad"
rm -rf "$TMP"
squeue --me > nersc-squeue.txt 2>&1; echo "squeue --me: $(($(wc -l < nersc-squeue.txt) - 1)) jobs"
checkout_status /pscratch/sd/j/josephrb nersc-scratch-checkouts.txt || exit 15
echo "scratch checkouts: $(grep -c $'	checked	' nersc-scratch-checkouts.txt) checked, $(grep -c $'	skipped-protected	' nersc-scratch-checkouts.txt) skipped (protected), $(grep -c $'	not-a-checkout	' nersc-scratch-checkouts.txt) not a checkout; with A4-path changes: $(awk -F'	' '$2=="checked" && $4>0' nersc-scratch-checkouts.txt | wc -l)"
echo "REMOTE OK end=$(date -u +%FT%TZ)"
