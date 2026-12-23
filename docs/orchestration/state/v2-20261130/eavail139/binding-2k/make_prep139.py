#!/usr/bin/env python3
"""Step 2k: derive the DEF 139 PV-prep job, sbatch_pvl_prep139.sh, from the PV ladder's bound prep job
``nd-unfolding/pv-ladder/sbatch_pvl_prep.sh`` (sha256 PARENT_SHA256, pv-ladder RUN.md:34), by the table EDITS only.

Every edit's anchor must occur exactly once in the parent, and the parent must be at its pinned sha256, or the
derivation refuses. What the table changes, and nothing else:
  E1 the usage comment: this file's name, no rung list, the config;
  E2 the rung argument: none is taken; the rung is L-5D-PV, the only rung the 139 config holds;
  E3 the package paths: the committed config-139.json in the deploy (clean at the pin, so its bytes are the commit's);
  E4 before any step: the config must exist, and C-DEF (check_def139_inputs.py, through the same import guard)
     must PASS, or the job exits 3 before pvl_cells/pvl_ratios read anything;
  E5 each step reads the 139 config (--config);
  E6 the steps: ratios only (DIR-RULING-2K-RATIOS-ONLY-20261214). On the 5D npz pvl_cells.py refuses unless the
     support rule gives s5p's 39 EW and s5c's 109 J cells, sets made at 135; no 139 record tests that, and the
     (B) 139 table needs only the ratio pins. A 139 PV-ladder verdict (139 support sets) is KI D02;
  E7 the environment (read 1 of stages 1+2, 2026-12-14): root_6_28 by full prefix through the conda 24.10.0 hook with
     every status checked, then order 3's conda_on checks (CONDA_PREFIX, python's path, no PYTHONHOME, sys.prefix), a
     private TMPDIR and the working directory under <OUT>; not setup_salloc_env.sh, whose nested sources are unchecked
     and which sets TMPDIR from an unset $SCRATCH under the connect's env -i;
  E8 the deploy check fails closed: a failing git status counts as dirty (the parent counted stdout lines only);
  E10 (KI 129, 2026-12-16) python -V must succeed and print exactly ``Python 3.11.<n>``; with E7's prefix probe now
     status-checked and E8's assume-unchanged/skip-worktree check, read 2's residuals in the launcher are closed;
  E9 the node (the director, 2026-12-15: the critical-path jobs leave the m3246 CPU allocation): one m3246_g gpu node,
     requested as every m3246_g job here is (--constraint=gpu --gpus-per-node=4 --exclusive; with the connect's
     --qos=debug, sacct shows QOS gpu_debug); the job uses no GPU (one python process); --ntasks/--cpus-per-task kept.
Each anchor occurs exactly once in the ORIGINAL parent and once in the text it edits. --check compares bytes and the
executable bit.

  make_prep139.py --out sbatch_pvl_prep139.sh     write (refuses an existing file)
  make_prep139.py --check sbatch_pvl_prep139.sh   exit 1 on any drift
"""
import argparse
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
PARENT = "nd-unfolding/pv-ladder/sbatch_pvl_prep.sh"
PARENT_SHA256 = "54cb0c151ef42bdb5d0bced736cc35410c7c6bc52f6118440478a3f6f7c9db55"
PKG = "docs/orchestration/state/v2-20261130/eavail139/binding-2k"

EDITS = [
    ("E1",
     "#   sbatch --qos=debug --time=0:20:00 --job-name=pvl_prep --output=<OUT>/logs/%x_%j.out \\\n"
     "#          sbatch_pvl_prep.sh <deploy> <pin> <OUT> <rung> [<rung> ...]\n",
     "#   sbatch --qos=debug --time=0:20:00 --job-name=<the GO's job name> --output=<OUT>/logs/%x_%j.out \\\n"
     f"#          {PKG}/sbatch_pvl_prep139.sh <deploy> <pin> <OUT>\n"
     "# DEF 139 (step 2k): rung L-5D-PV only, reading the committed config-139.json (make_pvl_config139.py); C-DEF first.\n"),
    ("E2",
     '[ "$#" -gt 0 ] || { echo "[pvl] name at least one rung" >&2; exit 2; }\n',
     '[ "$#" -eq 0 ] || { echo "[pvl] the 139 prep takes no rung list: its rung is L-5D-PV" >&2; exit 2; }\n'
     "set -- L-5D-PV\n"),
    ("E3",
     'V="$D/nd-unfolding/pv-ladder"\n',
     'V="$D/nd-unfolding/pv-ladder"\n'
     f'K="$D/{PKG}"; CFG="$K/config-139.json"\n'),
    ("E4",
     "export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1\n",
     "export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1\n"
     '[ -f "$CFG" ] && [ ! -L "$CFG" ] || { echo "[pvl] refusing: no committed $CFG in the deploy" >&2; exit 3; }\n'
     'echo "[pvl] config-139 sha256 $(sha256sum "$CFG" | cut -d" " -f1)"\n'
     'python "$D/nd-unfolding/mnv_guarded_run.py" --expect-root "$D" --inventory "$OUT/inventory/prep-cdef.jsonl" \\\n'
     '    --label "pvl:prep-cdef" -- "$K/check_def139_inputs.py" --config "$CFG" \\\n'
     '    || { echo "[pvl] refusing: C-DEF did not pass; nothing was prepared" >&2; exit 3; }\n'),
    ("E5a",
     'if [ "$step" = cells ]; then args=(--rung "$rung" --out "$OUT/prep/cells/$rung.json")\n',
     'if [ "$step" = cells ]; then args=(--config "$CFG" --rung "$rung" --out "$OUT/prep/cells/$rung.json")\n'),
    ("E5b",
     'else args=(--rung "$rung" --out "$OUT/prep/ratios"); fi\n',
     'else args=(--config "$CFG" --rung "$rung" --out "$OUT/prep/ratios"); fi\n'),
    ("E6",
     "    for step in cells ratios; do\n",
     "    for step in ratios; do   # ratios only (DIR-RULING-2K-RATIOS-ONLY-20261214): no 139 cells, see make_prep139.py E6\n"),
    ("E7",
     "source /pscratch/sd/j/josephrb/MINERvA-OmniFold/setup_salloc_env.sh > \"$OUT/logs/env-prep-${SLURM_JOB_ID}.log\" 2>&1\n",
     'mkdir -m 700 "$OUT/tmp" || { echo "[pvl] refusing: cannot make $OUT/tmp" >&2; exit 2; }\n'
     'export TMPDIR="$OUT/tmp"; cd "$OUT" || { echo "[pvl] refusing: cannot enter $OUT" >&2; exit 2; }\n'
     "# E7 (make_prep139.py): root_6_28 by full prefix through the conda 24.10.0 hook, each status checked (U-A's\n"
     "# activation, binding-u1 eav139_u1a.sbatch:18-19); not setup_salloc_env.sh, whose nested sources are unchecked\n"
     "export HOME=/global/homes/j/josephrb   # read 2: as order 3 (eav139_order3.sbatch:29-37), not the submit's HOME\n"
     "CONDA_HOOK=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n"
     "ENV_PREFIX=/global/homes/j/josephrb/.conda/envs/root_6_28\n"
     '{ hook=$("$CONDA_HOOK" shell.bash hook) && eval "$hook" && conda activate "$ENV_PREFIX"; } \\\n'
     '    > "$OUT/logs/env-prep-${SLURM_JOB_ID}.log" 2>&1 || { echo "[pvl] refusing: conda activation of $ENV_PREFIX failed" >&2; exit 2; }\n'
     "unset PYTHONPATH\n"
     "# order 3's conda_on checks (eav139_order3.sbatch:121-125), which passed on a compute node in its 12-12 job\n"
     '[ "${CONDA_PREFIX:-}" = "$ENV_PREFIX" ] && [ "$(command -v python)" = "$ENV_PREFIX/bin/python" ] && [ -z "${PYTHONHOME:-}" ] \\\n'
     '    && pfx=$(python -I -c \'import sys; print(sys.prefix)\' 2>&1) && [ "$pfx" = "$ENV_PREFIX" ] \\\n'
     '    || { echo "[pvl] refusing: the running python is not the one in $ENV_PREFIX" >&2; exit 2; }\n'),
    ("E8",
     'dirty=$(( $(git -C "$D" status --porcelain --untracked-files=no 2>/dev/null | wc -l) + \\\n'
     '         $(git -C "$D" status --porcelain --untracked-files=all -- nd-unfolding 3d-unfolding/genie 2d-unfolding/pv2d 2>/dev/null | wc -l) ))\n',
     'if st=$(git -C "$D" status --porcelain --untracked-files=no) && \\\n'
     '   su=$(git -C "$D" status --porcelain --untracked-files=all -- nd-unfolding 3d-unfolding/genie 2d-unfolding/pv2d) && \\\n'
     '   lv=$(git -C "$D" ls-files -v); then\n'
     '    dirty=0; [ -z "$st$su" ] || dirty=1\n'
     "    # KI 129: an index entry marked assume-unchanged (a lowercase tag) or skip-worktree (S) hides an edit from status;\n"
     "    # the tags are matched case-sensitively whatever the startup options (read 1: nocasematch reads h as H)\n"
     "    shopt -u nocasematch\n"
     '    [[ $\'\\n\'$lv =~ $\'\\n\'[^H] ]] && { echo "[pvl] the deploy has assume-unchanged or skip-worktree entries (E8: counted as dirty)" >&2; dirty=1; }\n'
     'else\n'
     '    echo "[pvl] git status failed in the deploy (E8: counted as dirty)" >&2; dirty=1\n'
     'fi\n'),
    ("E10",
     'case "$(python -V 2>&1)" in\n'
     '    *3.11*) ;;\n'
     '    *) echo "[pvl] refusing: environment did not activate ($(python -V 2>&1))" >&2; exit 2 ;;\n'
     'esac\n',
     "# E10 (KI 129): python -V must succeed and print exactly Python 3.11.<n> (the parent matched any *3.11* substring)\n"
     'pyv=$(python -V 2>&1) && [[ $pyv =~ ^Python\\ 3\\.11\\.[0-9]+$ ]] \\\n'
     '    || { echo "[pvl] refusing: environment did not activate (python -V: $pyv)" >&2; exit 2; }\n'),
    ("E9",
     "#SBATCH --account=m3246\n"
     "#SBATCH --constraint=cpu\n"
     "#SBATCH --nodes=1\n",
     "#SBATCH --account=m3246_g\n"
     "#SBATCH --constraint=gpu\n"
     "#SBATCH --nodes=1\n"
     "#SBATCH --gpus-per-node=4\n"
     "#SBATCH --exclusive\n"),
]


class Stop(Exception):
    pass


def derive(parent: bytes) -> str:
    got = hashlib.sha256(parent).hexdigest()
    if got != PARENT_SHA256:
        raise Stop(f"{PARENT} is {got}, not the pinned {PARENT_SHA256}: re-derive deliberately")
    text = orig = parent.decode()
    for name, old, new in EDITS:
        n0, n = orig.count(old), text.count(old)
        if n0 != 1 or n != 1:
            raise Stop(f"{name}: its anchor occurs {n0} times in the parent and {n} times in the edited text, not once")
        text = text.replace(old, new)
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--out", type=Path)
    g.add_argument("--check", type=Path)
    a = ap.parse_args(argv)
    try:
        text = derive((REPO / PARENT).read_bytes())
        if a.check is not None:
            if not a.check.is_file() or a.check.is_symlink() or a.check.read_bytes() != text.encode() \
                    or a.check.stat().st_mode & 0o111 != 0o111:
                print(f"[DRIFT] {a.check} is not the derivation", file=sys.stderr)
                return 1
            print(f"[OK] {a.check} is the derivation of {PARENT} @ {PARENT_SHA256[:16]}")
            return 0
        if a.out.exists() or a.out.is_symlink():
            raise Stop(f"{a.out} exists; refusing to overwrite")
        a.out.write_text(text)
        a.out.chmod(0o755)
        print(f"[OK] wrote {a.out} sha256 {hashlib.sha256(text.encode()).hexdigest()}")
        return 0
    except Stop as e:
        print(f"[STOP] {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
