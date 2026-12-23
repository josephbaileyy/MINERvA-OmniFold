# cov2d read-only probe (director ask 2026-12-13 ~05:3xZ): does NERSC refuse an xfer sbatch without -C cron? --test-only submits nothing.
unset PYTHONPATH
for v in $(compgen -e SBATCH_) $(compgen -e SLURM_) $(compgen -e SQUEUE_) $(compgen -e SACCT_); do unset "$v"; done
echo "probe host=$(hostname) utc=$(date -u +%FT%TZ)"
echo "== with -C cron"; sbatch --test-only -A m3246 -q xfer -C cron --licenses=SCRATCH -t 5 --wrap true 2>&1; echo "== rc $?"
echo "== without -C"; sbatch --test-only -A m3246 -q xfer --licenses=SCRATCH -t 5 --wrap true 2>&1; echo "== rc $?"
echo "== end utc=$(date -u +%FT%TZ)"
