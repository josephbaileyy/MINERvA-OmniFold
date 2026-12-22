#!/usr/bin/env python3
"""Broken copies of nd-unfolding/v2_vf_inputs.py, each run against its tests in a scratch folder; the working tree isn't changed.
    python3 -B mutants_v2_vf_inputs.py        exit 0 when the tests pass and every broken copy fails them"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ND = ROOT / "nd-unfolding"
M = [
    ("version 1's V_F isn't compared", 'close(V_F, F.read_matrix_csv(raw["v_f_csv"].decode())) and close(L', "close(L"),
    ("version 1's L isn't compared", 'raw["v_f_csv"].decode())) and close(L, np.array(fl["L"], float))', 'raw["v_f_csv"].decode()))'),
    ("control R is loose", "report(\"R\", \"version 1's C_e gives version 1's V_F and L, to 1e-12\",\n           close(", 'report("R", "version 1\'s V_F and L", True or close('),
    ("the comparison is loose", "<= V.TOL * float(np.abs(b).max())", "<= 1e-6 * float(np.abs(b).max())"),
    ("the bands are shifted", 'fl["trigger"][f"R{r + 1}"]', 'fl["trigger"][f"R{3 - r}"]'),
    ("another kind of product passes", 'dp["schema"] == "fd-data-product-cpl/1" and ', ""),
    ("the cells' order isn't checked", ' and [c["cell"] for c in dp["cells"]] == V.CELLS', ""),
    ("the product's digest isn't checked", 'A.pinned(product, product_sha, "the data product", "D")', "product.read_bytes()"),
    ("the S1 file's digest isn't checked", 'A.pinned(s1, s1_sha, "the S1 file", "D")', "s1.read_bytes()"),
    ("the definition isn't checked", 'meta.get("definition") == DEFINITION', "True"),
    ("a file without a definition passes", 'meta.get("definition") == DEFINITION', 'meta.get("definition", DEFINITION) == DEFINITION'),
    ("C_e isn't compared", 'V.same_bits(np.array(dp["matrices"]["C_e"], float), Ce)', "True"),
    ("C_e is compared loosely", 'V.same_bits(np.array(dp["matrices"]["C_e"], float), Ce)', 'close(np.array(dp["matrices"]["C_e"], float), Ce)'),
    ("the shape isn't checked", "Ce.shape == (V.N, V.N) and ", ""),
    ("an asymmetric C_e passes", " and V.symmetric(Ce))", ")"),
    ("a lost mode passes", "bool(w[-1] > B.KEEP_REL * w[0])", "True"),
    ("a mode at zero passes", "bool(w[-1] > B.KEEP_REL * w[0])", "bool(w[-1] > -1e-9 * w[0])"),
    ("an L that doesn't commute passes", " and close(L @ Ce, Ce @ L))", ")"),
    ("version 1's V_F is written", "    return V_F, L, w", '    return F.read_matrix_csv((ND.parent / V.SOURCES["v_f_csv"]).read_text()), L, w'),
    ("an existing file is replaced", "not any(p.exists() or p.is_symlink() for p in out)", "True"),
    ("only one file is looked for", "not any(p.exists() or p.is_symlink() for p in out)", "not out[0].exists()"),
    ("the label is missing", '"label": LABEL,', '"label": "",'),
    ("the record isn't marked preliminary", '"status": "PRELIMINARY"', '"status": ""'),
    ("the CSV's digest is another", "hashlib.sha256(csv).hexdigest()", "hashlib.sha256(csv[:-1]).hexdigest()"),
    ("the inputs' digests are swapped", '{"data_product_cpl": a.product[1], "s1_npz": a.s1[1]}', '{"s1_npz": a.product[1], "data_product_cpl": a.s1[1]}'),
    ("the band edges are off by one", "float(w[j - 1] / w[j])", "float(w[j] / w[j + 1])"),
    ("a file made meanwhile is replaced", "os.link(part, p) ", "os.replace(part, p); open(part, 'x').close() "),
    ("the first file stays when the second can't be written", "            os.unlink(p)\n", "            pass\n"),
    ("the unfinished files stay", "            os.unlink(part)\n", "            pass\n"),
    ("a V_F that isn't L C_e L^T passes", "close(L @ Ce @ L.T, V_F) and ", ""),
    ("an asymmetric V_F - C_e passes", " and V.symmetric(V_F - Ce))", ")"),
    ("an S1 file without meta or C_e isn't refused by name", '        report("D", "the S1 file holds C_e and meta", {"C_e", "meta"} <= set(z.files), z.files)\n', ""),
    ("version 1's factors are read without their digest", 'raw = {k: A.pinned(repo / V.SOURCES[k], V.PINS[k], k, "R") for', "raw = {k: (repo / V.SOURCES[k]).read_bytes() for"),
    ("the comparison allows 1e-11", "<= V.TOL * float(np.abs(b).max())", "<= 1e-11 * float(np.abs(b).max())"),
    ("C_e is compared as numbers", 'V.same_bits(np.array(dp["matrices"]["C_e"], float), Ce)', 'np.array_equal(np.array(dp["matrices"]["C_e"], float), Ce)'),
    ("an infinite C_e reaches the eigenmodes", 'report("M", "C_e is a finite, symmetric 16 x 16 matrix", Ce.shape == (V.N, V.N) and bool(np.all(np.isfinite(Ce))) and V.symmetric(Ce))',
     'report("M", "C_e is a finite, symmetric 16 x 16 matrix", Ce.shape == (V.N, V.N) and (not np.all(np.isfinite(Ce)) or V.symmetric(Ce)))'),
    ("the record names another OpenBLAS copy", '{f"{Path(p).parent.name}/{Path(p).name}": dict', '{f"{Path(p).parent.name}/another.so": dict'),
    ("the record names another core", '("version", "core", "threads")', '("core", "version", "threads")'),
    ("the L that is written is scaled", '"L": L.tolist()', '"L": (L * 1.001).tolist()'),
]


def run(text):
    with tempfile.TemporaryDirectory(prefix="v2vf-") as t:
        t = Path(t)
        for p in ROOT.iterdir():
            if p.name not in ("nd-unfolding", ".git"):
                (t / p.name).symlink_to(p)
        (t / "nd-unfolding").mkdir()
        for p in ND.iterdir():
            if p.suffix == ".py":                                    # copies: a linked module would put the real folder on the path
                shutil.copy(p, t / "nd-unfolding")
            elif p.name not in ("tests", "__pycache__"):
                (t / "nd-unfolding" / p.name).symlink_to(p)
        (t / "nd-unfolding/tests").mkdir()
        shutil.copy(ND / "tests/test_v2_vf_inputs.py", t / "nd-unfolding/tests")
        (t / "nd-unfolding/v2_vf_inputs.py").write_text(text)
        where = subprocess.run([sys.executable, "-B", "-c", "import sys; sys.path[:0] = ['tests']; import test_v2_vf_inputs as T; print(T.P.__file__)"],
                               cwd=t / "nd-unfolding", capture_output=True, text=True)
        if where.stdout.strip() != str(t / "nd-unfolding/v2_vf_inputs.py"):
            sys.exit(f"STOP: the tests import {where.stdout.strip() or where.stderr[-600:]}, not the broken copy")
        r = subprocess.run([sys.executable, "-B", "tests/test_v2_vf_inputs.py"], cwd=t / "nd-unfolding", capture_output=True, text=True, timeout=120,
                           env={**os.environ, "OPENBLAS_NUM_THREADS": "1"})
        return r.returncode, [ln for ln in r.stderr.splitlines() if ln.startswith(("FAIL:", "ERROR:", "Ran"))]


src = (ND / "v2_vf_inputs.py").read_text()
rc, said = run(src)
print("unbroken:", rc, said)
bad = rc
for name, a, b in M:
    if src.count(a) != 1:
        sys.exit(f"STOP: {name}: its text is there {src.count(a)} times")
    rc, said = run(src.replace(a, b))
    ok = rc != 0 and said and said[-1].startswith("Ran")
    bad += not ok
    print("CAUGHT  " if ok else "MISSED  ", name, "|", said[0][:110] if said else "")
print("all caught" if not bad else "NOT all caught", f"({len(M)} broken copies)")
sys.exit(bool(bad))
