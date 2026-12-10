"""Fix study step (iii)'s ONE rerun: the derived job file sbatch_pfb_s_rerun.sh is the bound sbatch_pfb_s.sh with only
the lines listed here changed. The compute-director ruled on 2026-12-10, after job 62947303 read INCOMPLETE by the
round-1 wall-projection stop. The run is a pure repeat: a fresh root, --time 1:15:00, and the projection limit tied to
the time limit (3 x w1 <= TL - prep - 300 s). Nothing else changes. tests/test_pfb_s_rerun.py rebuilds the derived file
from its parent and this table and requires the result to equal the file byte for byte.

An entry is {parent line number (1-based): replacement lines}. An insertion repeats the parent line first.
"""
PARENT = "sbatch_pfb_s.sh"
PARENT_SHA256 = "fc13560691759bf5c8088fcaecf9dd620751020fa8d0ded7d8173003d74cffa0"  # at M 2741a8b0
DERIVED = "sbatch_pfb_s_rerun.sh"
ROOT_RERUN = "/pscratch/sd/j/josephrb/pfbs-20261210"
TL_S = 4500  # --time=1:15:00: 1.25 node-h on one exclusive node, under the raised 1.4 cap
MARGIN_S = 300

CHANGES = {
    1: ["#!/usr/bin/env -S -u BASH_ENV -u ENV /bin/bash --noprofile --norc",
        "# DERIVED (fix study step (iii) rerun; the compute-director, 2026-12-10): sbatch_pfb_s.sh with ONLY the lines in",
        "# tests/pfb_s_rerun_derived.py changed: --time 1:15:00, the root pfbs-20261210, the TimeLimit preflight, and the",
        "# wall projection 3 x round 1 <= 4,500 s - (the time before round 1) - 300 s. It runs from any path: sbatch runs a",
        "# spool copy, and $D is the bound deploy at the pin, unchanged. Older comments below describe the parent's values."],
    8: ["#SBATCH --time=1:15:00"],
    122: ["ROOT_DECLARED=" + ROOT_RERUN],
    126: ['JOB="${SLURM_JOB_ID:-local}"',
          "JOBT0=$(date +%s)  # the rerun: the job's start, for the projection's prep term"],
    181: ['    [ "$TL" = "01:15:00" ] \\'],
    182: ["""        || preflight "Slurm's TimeLimit '$TL' is not --time=1:15:00 (the 1.4 node-h cap)\""""],
    266: [f"PROJ_LIMIT=$(( {TL_S} - (t0 - JOBT0) - {MARGIN_S} ))",
          'if [ $(( 3 * w1 )) -gt "$PROJ_LIMIT" ]; then'],
    267: ['    status "{\\"interrupted\\": \\"the round-1 wall projection: 3 x ${w1}s > ${PROJ_LIMIT} s'
          f' ({TL_S} s - $(( t0 - JOBT0 )) s before round 1 - {MARGIN_S} s)\\", \\"round1\\": \\"PASS\\"}}"'],
}


def derive(parent_text: str) -> str:
    lines = parent_text.split("\n")
    out = []
    for i, ln in enumerate(lines, 1):
        out.extend(CHANGES.get(i, [ln]))
    return "\n".join(out)
