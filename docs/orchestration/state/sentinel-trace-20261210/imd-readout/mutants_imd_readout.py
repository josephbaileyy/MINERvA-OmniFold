"""Mutation test of imd_readout.py: each mutant must make test_imd_readout.py fail.

Runs on a temporary copy that keeps the repo's relative layout (the tests read ../imd-query/imd_remote.py and
nd-unfolding/ensemble/ensemble_common.py). A BASELINE run of the unmutated copy must pass first. The live tree is not
touched. Usage: python3 -I -B mutants_imd_readout.py [--out FILE]
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
REL = HERE.relative_to(REPO)
COPY = [REL / "imd_readout.py", REL / "test_imd_readout.py", REL / "imd-rows.txt",
        REL.parent / "imd-query" / "imd_remote.py", Path("nd-unfolding/ensemble/ensemble_common.py")]
MUTANTS = [
    ("M1 flux by published pT bin", "fine_ip = bins(OUR_PT, pt_r)", "fine_ip = bins(PUB_PT, pt_r)"),
    ("M2 bins side=left", 'b = np.searchsorted(e, x, side="right") - 1', 'b = np.searchsorted(e, x, side="left") - 1'),
    ("M3 no cm2 factor", 'contrib = k["cm2_per_m2"] * w_r /', 'contrib = w_r /'),
    ("M4 no area division", '"density_cm2_per_GeV2_per_nucleon": (integral / area).tolist()',
     '"density_cm2_per_GeV2_per_nucleon": integral.tolist()'),
    ("M5 no sentinel check", "if not np.all(q3[rows] == SENTINEL):", "if False:"),
    ("M6 no population-equality check", "if int(np.count_nonzero(q3 == SENTINEL)) != rows.size:", "if False:"),
    ("M7 no fine-cell check", "if not np.all(np.asarray(fine_index)[rows] < 0):", "if False:"),
    ("M8 no (pT,p) digest", "if hashlib.sha256(pp.tobytes()).hexdigest() != ROW_PIN[2]:", "if False:"),
    ("M9 no row digest", "if hashlib.sha256(rows.tobytes()).hexdigest() != ROW_PIN[1]:", "if False:"),
    ("M10 no increasing check", "if rows.size != ROW_PIN[0] or np.any(np.diff(rows) <= 0):", "if rows.size != ROW_PIN[0]:"),
    ("M11 NaN weight allowed", "if not np.all(np.isfinite(w_r)) or np.any(w_r < 0):", "if np.any(w_r < 0):"),
    ("M12 negative weight allowed", "if not np.all(np.isfinite(w_r)) or np.any(w_r < 0):", "if not np.all(np.isfinite(w_r)):"),
    ("M13 no upper p-par check", "or np.any(pz_r >= pub_pz[-1]):", "or False:"),
    ("M14 dumper column allowed",
     'if cmeta.get("n_rows_present") != int(t["entry"].size) or cmeta.get("row_set_sha256") != entry_sha:', "if False:"),
    ("M15 n_rows_present not checked",
     'if cmeta.get("n_rows_present") != int(t["entry"].size) or cmeta.get("row_set_sha256") != entry_sha:',
     'if cmeta.get("row_set_sha256") != entry_sha:'),
    ("M16 table entry digest not checked", 'if tmeta.get("entry_sha256") != entry_sha:', "if False:"),
    ("M17 entry != position allowed", 'if not np.array_equal(d["entry"], np.arange(d["entry"].size)):', "if False:"),
    ("M18 weights summed in float32", "w_r = np.asarray(w[rows], np.float64)", "w_r = np.asarray(w[rows], np.float32)"),
    ("M19 out-exists check removed", "if out.exists() or out.is_symlink():", "if False:"),
    ("M20 constants not pinned", "k = load_constants(pinned(Path(args.constants), args.constants_sha))",
     "k = load_constants(Path(args.constants))"),
    ("M21 weights not pinned", "d = from_evw5d(pinned(Path(args.evw5d), args.weights_sha))", "d = from_evw5d(Path(args.evw5d))"),
    ("M22 column not pinned", "with np.load(pinned(path, digest), allow_pickle=False) as a:",
     "with np.load(path, allow_pickle=False) as a:"),
    ("M23 table not pinned", "table_and_columns(pinned(Path(args.table), args.table_sha), cols)",
     "table_and_columns(Path(args.table), cols)"),
    ("M24 cm2 value not checked", 'if k["cm2_per_m2"].shape != () or float(k["cm2_per_m2"]) != 1e4:', "if False:"),
    ("M25 p-par edges not checked",
     'if not np.array_equal(k["edges_0"], np.asarray(OUR_PT)) or not np.array_equal(k["edges_1"], np.asarray(PUB_PZ)):',
     'if not np.array_equal(k["edges_0"], np.asarray(OUR_PT)):'),
    ("M26 one flux for all", 'k["flux"][fine_ip]', 'k["flux"][0]'),
    ("M27 count doubled", "np.add.at(count, (ip, iz), 1)", "np.add.at(count, (ip, iz), 2)"),
    ("M28 trailing newline not required", 'if not text.endswith("\\n") or any(', "if any("),
    ("M29 column schema not checked", 'if cmeta.get("schema") != COLUMN_SCHEMA or cmeta.get("n_rows")',
     'if cmeta.get("n_rows")'),
    ("M30 table schema not checked", 'if tmeta.get("schema") != TABLE_SCHEMA or tmeta.get("n_rows")',
     'if tmeta.get("n_rows")'),
    ("M31 flux sign not checked", 'or np.any(k["flux"] <= 0):', "or False:"),
    ("M33 float32-edge check removed", "if np.any(b != b32):", "if False:"),
    ("M34 column dtype meta not checked", 'if cmeta.get("dtype") != w.dtype.name:', "if False:"),
    ("M32 pin constant changed", 'ROW_PIN = (1327, "d8482094', 'ROW_PIN = (1328, "d8482094'),
]


def run_tests(root: Path) -> int:
    pkg = root / REL
    r = subprocess.run([sys.executable, "-I", "-B", "test_imd_readout.py"], cwd=pkg, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300,
                       env={"PATH": "/usr/bin:/bin", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
    return r.returncode


def main(argv):
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
    lines = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for rel in COPY:
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / rel, root / rel)
        target = root / REL / "imd_readout.py"
        original = target.read_text()
        base = run_tests(root)
        lines.append(f"BASELINE rc={base}")
        if base != 0:
            lines.append("BASELINE FAILED: no mutant run")
            print("\n".join(lines))
            return 1
        killed = 0
        for name, old, new in MUTANTS:
            n = original.count(old)
            if n != 1:
                lines.append(f"{name}: ANCHOR count {n} (not run)")
                continue
            target.write_text(original.replace(old, new, 1))
            rc = run_tests(root)
            target.write_text(original)
            ok = rc != 0
            killed += ok
            lines.append(f"{name}: {'KILLED' if ok else 'SURVIVED'} (rc={rc})")
        lines.append(f"TOTAL {killed}/{len(MUTANTS)} killed")
    text = "\n".join(lines) + "\n"
    print(text, end="")
    if out:
        out.write_text(text)
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
