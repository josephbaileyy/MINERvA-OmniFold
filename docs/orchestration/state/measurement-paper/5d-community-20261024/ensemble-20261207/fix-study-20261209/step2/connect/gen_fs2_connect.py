"""Generate fs2_submit.sh from fs2_submit.template.sh with computed values (never typed). Run from the worktree root:

    PY=<a python with lightgbm 4.6.0> python3 -B <this dir>/gen_fs2_connect.py [COMMIT]

The queue is the probe's own `tasks` output for the template's NPZ/BKG/NEW (read from its assignment lines), so the
submit script's queue pin and its inputs cannot disagree. The blobs and the declaration's sha256 are read at COMMIT
(default HEAD); the RS1 base pin is read from RS1's committed runs-SHA256SUMS.
"""
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

D = Path(__file__).resolve().parent
C = subprocess.check_output(["git", "rev-parse", sys.argv[1] if len(sys.argv) > 1 else "HEAD"], text=True).strip()
FILES = ["nd-unfolding/fs_divergence_probe.py", "nd-unfolding/fs_divergence_analyze.py", "nd-unfolding/sbatch_fs2.sh",
         "nd-unfolding/rounding_mechanism_probe.py", "nd-unfolding/s5p_numerics.py", "nd-unfolding/s5n_pseudo.py",
         "nd-unfolding/s5e_trace.py", "nd-unfolding/s5c_unfold.py", "nd-unfolding/omnifold_nn_core.py",
         "nd-unfolding/estimator_stability_probe.py", "nd-unfolding/fb_pilot_gates.py", "nd-unfolding/s5e_candidate.py",
         "2d-unfolding/unfold_2d_omnifold_unbinned.py"]
DECL = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/"
        "FIX-STUDY-DECLARATION.md")
SUMS = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rounding-stability-20261106/receipts/"
        "full-a1/read/runs-SHA256SUMS")


def assigned(src: str) -> dict:
    """The template's NAME=value lines, with $NAME references to earlier ones expanded."""
    out = {}
    for m in re.finditer(r"^([A-Z_]+)=(\S+)$", src, re.M):
        out[m.group(1)] = re.sub(r"\$([A-Z_]+)", lambda r: out[r.group(1)], m.group(2))
    return out


def main() -> int:
    src = (D / "fs2_submit.template.sh").read_text()
    v = assigned(src)
    blobs = "\n".join(f"{subprocess.check_output(['git', 'rev-parse', f'{C}:{f}'], text=True).strip()} {f}"
                      for f in FILES)
    decl_sha = hashlib.sha256(subprocess.check_output(["git", "show", f"{C}:{DECL}"])).hexdigest()
    rs1 = [ln.split()[0] for ln in open(SUMS) if ln.rstrip().endswith("runs/A0/rs1_A0_b-_j-.npz")]
    assert len(rs1) == 1, rs1
    with tempfile.TemporaryDirectory() as t:
        q = Path(t) / "queue.tsv"
        subprocess.run([os.environ["PY"], "-B", "nd-unfolding/fs_divergence_probe.py", "tasks", "--out", str(q),
                        "--npz", v["NPZ"], "--bkg", v["BKG"], "--expect-npz-sha256", v["NPZ_SHA"],
                        "--expect-bkg-sha256", v["BKG_SHA"], "--runs", v["NEW"] + "/runs"], check=True,
                       stdout=subprocess.DEVNULL)
        q_sha = hashlib.sha256(q.read_bytes()).hexdigest()
    vals = {"@RS1@": rs1[0], "@QSHA@": q_sha, "@DECL@": decl_sha, "@BLOBS@": blobs, "@NB@": str(len(FILES))}
    for k, val in vals.items():
        assert src.count(k) >= 1, k
        src = src.replace(k, val)
    left = re.findall(r"@[A-Z0-9]+@", src)
    assert not left, left
    (D / "fs2_submit.sh").write_text(src)
    print(C, "queue", q_sha, "decl", decl_sha, "rs1", rs1[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
