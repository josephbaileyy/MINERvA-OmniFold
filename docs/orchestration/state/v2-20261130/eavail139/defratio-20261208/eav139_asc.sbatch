#!/bin/bash
#SBATCH -A m3246
#SBATCH -C cpu
#SBATCH -q debug
#SBATCH -N 1
#SBATCH -t 00:20:00
#SBATCH -J eav139_asc
#SBATCH -o /pscratch/sd/j/josephrb/eav139-asc-20261208/job-%j.out
#SBATCH -e /pscratch/sd/j/josephrb/eav139-asc-20261208/job-%j.err
# EAVAIL139: the E_avail definition ratio of the note's low-recoil comparison (README.md). One step: asc_defratio.py
# reads MP-2's twelve S1 dumps with O_NOATIME (no input's atime moves) and writes one JSON under out/. Nothing else is
# written on NERSC. The connect uploads this file and the script, and checks both by sha256 before sbatch.
set -o pipefail
D=/pscratch/sd/j/josephrb/eav139-asc-20261208
S1=/pscratch/sd/j/josephrb/measurement-paper/phase1/mp2/s1
PY=/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 TMPDIR=$D/tmp
cd "$D/tmp" || exit 2
echo "host $(hostname) start $(date -u +%FT%TZ)"
sha256sum "$D/asc_defratio.py" "$D/eav139_asc.sbatch"
srun -n 1 -c 8 "$PY" -I -B "$D/asc_defratio.py" "$S1" "$D/out/defratio.json"
rc=$?
echo "RESULT rc=$rc $(date -u +%FT%TZ)"
[ "$rc" = 0 ] && sha256sum "$D/out/defratio.json"
exit "$rc"
