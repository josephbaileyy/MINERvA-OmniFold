"""Mutants of the class verifier: each removes or weakens one check; test_ensemble_class_verify.py must fail on every
one.

    python3 -B mutants_class_verify.py [--out mutants-class-verify.txt]

It works on MIRRORS, never the live tree: a temp directory holding a copy of this package at its repo path, the
worktree's .git file (the roster test reads the roster with `git show HEAD:`), and a symlink to the repo's
nd-unfolding. The BASELINE (a mirror unmutated) must pass first. A mutant SURVIVES if the tests pass. Each line names
the tests that failed.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO)
V = "ensemble_class_verify.py"

MUTANTS = [
    ("V1 a member outside the roster accepted", V,
     'outside = sorted(m for m in rows if members.get(m) != rows[m]["reference_sha256"])', "outside = []"),
    ("V2 missing members not reported", V, '"missing": sorted(set(members) - set(rows))', '"missing": []'),
    ("V3 file digests not compared", V, "    if got != digest:\n        raise Incomplete(",
     "    if False:\n        raise Incomplete("),
    ("V4 roster and manifest pins not compared", V, "    if got != digest:\n        raise Refused(",
     "    if False:\n        raise Refused("),
    ("V5 done verdict ignored", V, ' or done.get("verdict") != "PASS":', ":"),
    ("V6 done schema ignored", V, 'if done.get("schema") != DONE_SCHEMA[kind] or ', "if "),
    ("V7 SHA256SUMS not compared with the done marker", V, "    if listed != products:", "    if False:"),
    ("V8 the done marker's list not checked", V, 'if products.get(rel) != row[f"{k}_sha256"]:', "if False:"),
    ("V9 run.json fields not checked", V, "if run.get(key) != value:", "if False:"),
    ("V10 a null node accepted", V, 'if not isinstance(run.get("node"), str) or not run["node"]:', "if False:"),
    ("V11 side file C-LINK skipped", V, "        common.check_product_link(side_meta, product)", "        pass"),
    ("V12 column C-LINK skipped", V, 'if col_meta.get("product_identity_sha256") != identity:', "if False:"),
    ("V13 column dtype not checked", V,
     'if w.ndim != 1 or w.dtype.name != col_meta.get("dtype") or w.size != col_meta.get("n_rows"):', "if False:"),
    ("V14 symlinks followed", V, "        if path.is_symlink():", "        if False:"),
    ("V15 dotted paths accepted", V,
     'if not rel or rel.startswith("/") or any(part in ("", ".", "..") for part in rel.split("/")):', "if False:"),
    ("V16 an (A) member without a column accepted", V,
     'if kind == "A" and not HEX64.fullmatch(row["column_sha256"]):', "if False:"),
    ("V17 a (B) member with a column accepted", V,
     'if kind == "B" and (row["column"], row["column_sha256"]) != ("-", "-"):', "if False:"),
    ("V18 a repeated manifest member accepted", V, '        if row["member"] in rows:', "        if False:"),
    ("V19 the report may be overwritten", V, "        if os.path.lexists(a.report):", "        if False:"),
    ("V20 the manifest header not checked", V, 'if lines[1] != "\\t".join(MANIFEST_COLUMNS):', "if False:"),
    ("V21 side file schema not checked", V,
     'if side_meta.get("schema") != common.SCHEMA_UNION or "union_xsec" not in side:', "if False:"),
    ("V22 column schema not checked", V,
     'if col_meta.get("schema") != common.SCHEMA_COLUMN or set(col) != {"w", "meta"}:', "if False:"),
    ("V23 column and side file may disagree", V, "            if col_meta.get(key) != side_meta.get(key):",
     "            if False:"),
    ("V24 a repeated roster row accepted", V, '        if r["file_name"] in members:', "        if False:"),
    ("V25 laterals treated as (B)", V, '"universes": "A", "laterals": "A",', '"universes": "A", "laterals": "B",'),
    ("V26 a product outside the done marker's directory accepted", V,
     "            rel = files[k].relative_to(ddir).as_posix()",
     "            rel = os.path.relpath(files[k], ddir)"),
    ("V27 roster rows of other content counted", V,
     '        if r["content"] != ROSTER_CONTENT or r["ensemble"] != klass:', '        if r["ensemble"] != klass:'),
    ("V28 the manifest's line endings not checked", V, 'if not text.endswith("\\n") or "\\r" in text or lines[0]',
     "if lines[0]"),
    ("V29 a non-uniform code set accepted", V, '    if report["members"] and not report["code_uniform"]:',
     "    if False:"),
    ("V30 --expect-code-sha256 not compared", V, '    elif expect_code is not None and report["code_sha256"] != expect_code:',
     "    elif False:"),
    ("V31 the done marker's schema not per kind", V, 'if done.get("schema") != DONE_SCHEMA[kind] or ',
     'if done.get("schema") not in DONE_SCHEMA.values() or '),
    ("V32 a side file with no code set accepted", V,
     '    if not isinstance(code, dict) or not code or not all(isinstance(v, str) and HEX64.fullmatch(v) for v in code.values()):',
     "    if False:"),
]


def mirror(root):
    dst = root / "repo"
    (dst / REL).parent.mkdir(parents=True)
    shutil.copytree(HERE, dst / REL, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt"))
    shutil.copy(REPO / ".git", dst / ".git") if (REPO / ".git").is_file() else os.symlink(REPO / ".git", dst / ".git")
    os.symlink(REPO / "nd-unfolding", dst / "nd-unfolding")
    return dst / REL


def run(pkg):
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    t = subprocess.run(["nice", "-n", "19", sys.executable, "-B", str(pkg / "test_ensemble_class_verify.py")],
                       capture_output=True, text=True, timeout=1800, env=env)
    fails = [l.split(" (")[0] for l in t.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
    tail = [l for l in t.stderr.splitlines() if l.startswith(("Ran ", "OK", "FAILED"))]
    return t.returncode == 0, "; ".join(fails + tail[-2:])


def one(tmp, i, mutant):
    name, rel, old, new = mutant
    pkg = mirror(tmp / f"m{i}")
    try:
        f = pkg / rel
        src = f.read_text()
        if src.count(old) != 1:
            return name, None, f"NOT APPLIED ({src.count(old)} matches)"
        f.write_text(src.replace(old, new))
        return (name, *run(pkg))
    finally:
        shutil.rmtree(tmp / f"m{i}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "mutants-class-verify.txt")
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    st = subprocess.run(["git", "-C", str(HERE), "status", "--porcelain", "--", "."], capture_output=True, text=True,
                        check=True)
    lines, survived = [f"HEAD {head.stdout.strip()} package porcelain=[{st.stdout.strip()}]"], 0
    with tempfile.TemporaryDirectory(prefix="classver-mut-") as tmp:
        tmp = Path(tmp)
        ok, info = run(mirror(tmp / "base"))
        lines.append(f"BASELINE {'PASS' if ok else 'FAIL'}  {info}")
        print(lines[-1], flush=True)
        if not ok:
            a.out.write_text("\n".join(lines) + "\n")
            return 2
        with ThreadPoolExecutor(a.jobs) as pool:
            for name, ok, info in pool.map(lambda im: one(tmp, *im), enumerate(MUTANTS)):
                survived += ok is not False
                lines.append(f"{name}: {'NOT APPLIED' if ok is None else 'SURVIVED' if ok else 'killed'}  {info}")
                print(lines[-1], flush=True)
    lines.append(f"mutants={len(MUTANTS)} survived_or_unapplied={survived}")
    a.out.write_text("\n".join(lines) + "\n")
    print(lines[-1])
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
