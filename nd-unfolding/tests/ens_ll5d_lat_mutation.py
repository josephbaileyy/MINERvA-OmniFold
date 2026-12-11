"""Mutation check of test_ens_ll5d_lat.py: one planted defect per rule of ens_ll5d_lat.py (C-LAT and the Δ_b^∪ builder,
ENSEMBLE-DECLARATION.md §3.3 and §5).

The test inserts its own ``../ensemble`` first on sys.path, so each mutant runs in a temporary copy of the tree:
``nd-unfolding/ensemble/`` (with the one mutated file) and ``nd-unfolding/tests/test_ens_ll5d_lat.py``. LR_REPO points
the test's grader snapshot at this checkout. Each mutation must make its NAMED test fail, not merely some test. A kill is
reported as FAIL (an assertion) or ERROR (an exception the test did not expect); both count. Exit 0
only if every mutation is killed by its named test and the unmutated copy runs all EXPECTED_TESTS and passes.

    python3 -B nd-unfolding/tests/ens_ll5d_lat_mutation.py
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
TEST = "test_ens_ll5d_lat.py"
MOD = "ens_ll5d_lat.py"
EXPECTED_TESTS = 17  # a run that stops early can exit 0 with fewer: refuse it

# (label, old, new, the test that must fail)
MUTATIONS = [
    ("MINOS: one endpoint's scale on both endpoints",
     "x0 = x0 * s[0][parent][lift]", "x0 = x0 * s[1][parent][lift]",
     "Lat.test_minos_each_endpoint_scaled_before_the_difference"),
    ("MINOS: scale indexed by the union pT bin, not its parent",
     "parent = ec.union_to_fine_pt(ue, fine_edges)", "parent = np.arange(len(ue[0]) - 1) % s.shape[1]",
     "Lat.test_minos_uses_the_parent_fine_pt_bin"),
    ("MINOS without its X01 rescale accepted",
     'raise ec.Refused("MINOS: the X01 rescale is required")', "scale = np.ones((2, len(np.asarray(fine_edges[0])) - 1))",
     "Lat.test_scale_rules"),
    ("a band other than MINOS takes a scale", "elif scale is not None:", "elif False:", "Lat.test_scale_rules"),
    ("the rescale's shape unchecked", "if s.shape != (2, n_pt):", "if s.ndim != 2:", "Lat.test_scale_rules"),
    ("endpoints reversed", "return x1 - x0", "return x0 - x1", "Lat.test_c_lat_passes_every_band"),
    ("union volume dropped from the parent sum", " * ec.volume(ue))", ")",
     "Producer.test_union_to_fine_is_the_graders_parent_map"),
    ("fine volume not divided out", 'return (agg / ec.volume(fe)).ravel(order="C")', 'return agg.ravel(order="C")',
     "Producer.test_union_to_fine_is_the_graders_parent_map"),
    ("fine cells flattened in Fortran order", 'ravel(order="C")', 'ravel(order="F")',
     "Producer.test_union_to_fine_is_the_graders_parent_map"),
    ("C-LAT gate 10x looser than the constant", "ok = rel <= LAT_RTOL", "ok = rel <= 10 * LAT_RTOL",
     "Lat.test_tolerance_is_1e12_at_the_edge"),
    ("C-LAT constant 1e-11", "LAT_RTOL = 1e-12", "LAT_RTOL = 1e-11", "Producer.test_constants_are_the_producers"),
    ("relative to the mean |ref|, not the max",
     "scale = float(np.max(np.abs(ref)))", "scale = float(np.mean(np.abs(ref)))",
     "Lat.test_relative_is_max_miss_over_max_reference"),
    ("relative per cell, not max over max", "rel = miss / scale",
     "rel = float(np.max(np.abs(ours - ref) / np.where(ref == 0, 1.0, np.abs(ref))))",
     "Lat.test_relative_is_max_miss_over_max_reference"),
    ("a vanished band passes any miss",
     'rel, ok = (0.0 if miss == 0.0 else float("inf")), miss == 0.0',
     'rel, ok = (0.0 if miss == 0.0 else float("inf")), True', "Surr.test_vanished_band"),
    ("C-LAT shapes unchecked", "if ours.shape != (N_CELLS,) or ref.shape != (N_CELLS,):", "if False:",
     "Lat.test_shapes_must_match"),
    ("C-LAT shapes only equal, not 16 (empty passes vacuously)",
     "if ours.shape != (N_CELLS,) or ref.shape != (N_CELLS,):", "if ours.shape != ref.shape and ref.size > 1:",
     "Lat.test_shapes_must_match"),
    ("side file: members unchecked (KeyError, not Refused)", "    if missing:\n", "    if False:\n",
     "SideFiles.test_missing_members_refused"),
    ("side file: union-edge digest unchecked", 'if meta.get("union_edges_sha256") != ec.edges_sha256(ue):', "if False:",
     "SideFiles.test_other_edges_refused"),
    ("side file: fine-edge digest unchecked", 'if meta.get("fine_edges_sha256") != ec.edges_sha256(fe):', "if False:",
     "SideFiles.test_other_edges_refused"),
    ("side file: union edge arrays unchecked",
     'if not np.array_equal(np.asarray(side[f"union_edges_{k}"], float), e):', "if False:",
     "SideFiles.test_other_edges_refused"),
    ("side file: union_xsec shape unchecked", "if x.shape != shape:", "if False:", "SideFiles.test_other_edges_refused"),
    ("MINOS band name not the producer's", 'MINOS = "Muon_Energy_MINOS"', 'MINOS = "Muon_Energy_MINOS_"',
     "Producer.test_constants_are_the_producers"),
]


def tree(tmp: Path, old: str | None = None, new: str | None = None) -> Path:
    """A copy of ensemble/ and the test under tmp/nd-unfolding, with MOD mutated; the test's path."""
    nd = tmp / "nd-unfolding"
    shutil.copytree(ND / "ensemble", nd / "ensemble", ignore=shutil.ignore_patterns("__pycache__"))
    (nd / "tests").mkdir(parents=True)
    shutil.copy2(ND / "tests" / TEST, nd / "tests" / TEST)
    if old is not None:
        p = nd / "ensemble" / MOD
        src = p.read_text()
        if src.count(old) != 1:
            raise SystemExit(f"mutation anchor found {src.count(old)} times, not once: {old!r}")
        p.write_text(src.replace(old, new))
    return nd / "tests" / TEST


def run(test: Path, *names: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "LR_REPO": os.environ.get("LR_REPO") or str(REPO), "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, "-B", str(test), *names], capture_output=True, text=True, env=env,
                          cwd=test.parent, timeout=600)


def main() -> int:
    ok = True
    with tempfile.TemporaryDirectory() as t:
        r = run(tree(Path(t)))
        m = re.search(r"^Ran (\d+) tests?", r.stderr, re.M)
        n = int(m.group(1)) if m else -1
        base = r.returncode == 0 and n == EXPECTED_TESTS and "\nOK" in r.stderr
        print(f"BASELINE {'PASS' if base else 'FAIL'}: rc={r.returncode}, ran {n} of {EXPECTED_TESTS}")
        ok &= base
    killed = 0
    for label, old, new, name in MUTATIONS:
        with tempfile.TemporaryDirectory() as t:
            r = run(tree(Path(t), old, new), name)
            dead = r.returncode != 0 and re.search(r"^Ran 1 test", r.stderr, re.M) is not None
            how = "FAIL" if re.search(r"^FAILED \(failures=1\)", r.stderr, re.M) else "ERROR"
        killed += dead
        ok &= dead
        print(f"{'KILLED  ' if dead else 'SURVIVED'} {how if dead else '':5} {label}  [{name}]")
    print(f"MUTANTS {killed}/{len(MUTATIONS)} killed by their named tests")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
