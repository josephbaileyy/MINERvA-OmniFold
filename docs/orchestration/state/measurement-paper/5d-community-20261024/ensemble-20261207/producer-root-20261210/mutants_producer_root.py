"""Mutants of the producer-root fix (the pilot-c re-smoke, 2026-12-10): each puts back a derived root, or drops the
explicit one; the named suites must fail on every one.

    python3 -B mutants_producer_root.py --out mutants-producer-root-run1.txt [--only P1 P6 ...]

It works on a MIRROR: ``git archive HEAD`` of nd-unfolding/{ensemble,tests,evw5d,ess_e} into a temporary directory
(the committed tree, never the working tree). LR_REPO names the real repository for test_ens_ll5d_b's REPO reads.
The BASELINE (the mirror unmutated) must pass first. One mutant at a time, each suite in its own pytest process.
Not here, as equivalent: re-deriving the root in check_module_origins for the three one-dir wrappers (ll5d_b, s5n,
s5p_nullexp), where ``Path(dirs[0]).parent`` IS the producer checkout; pvl's is P14.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
TREES = ("nd-unfolding/ensemble", "nd-unfolding/tests", "nd-unfolding/evw5d", "nd-unfolding/ess_e")
CAP = "nd-unfolding/ensemble/ens_capture.py"
G, R = "tests/test_code_guard.py", "tests/test_ens_capture_refree.py"
WRAPPERS = {"pvl": ("nd-unfolding/ensemble/ens_pvl_unfold.py", "tests/test_ens_s5p_nullexp_pvl.py"),
            "ll5d_b": ("nd-unfolding/ensemble/ens_ll5d_b.py", "tests/test_ens_ll5d_b.py"),
            "s5n": ("nd-unfolding/ensemble/ens_s5n_pseudo.py", "tests/test_ens_s5n_pseudo.py"),
            "s5p_nullexp": ("nd-unfolding/ensemble/ens_s5p_nullexp.py", "tests/test_ens_s5p_nullexp_pvl.py")}

MUTANTS = [
    ("P1 origins_after re-derives the root from dirs[0] (the bug)", CAP,
     "        producer_tree_scan(root, dirs)\n        rec = module_origins(dirs, {})",
     "        producer_tree_scan(Path(dirs[0]).resolve().parent, dirs)\n        rec = module_origins(dirs, {})", (G, R)),
    ("P2 tracked_origins derives its roots from the dirs", CAP,
     "    roots = {Path(root).resolve()}", "    roots = {Path(d).resolve().parent for d in dirs}", (G, R)),
    ("P3 origins_after without a root derives one", CAP,
     '            raise ec.Refused("no explicit producer root (mods[\'_producer_root\'])")',
     "            root = Path(dirs[0]).resolve().parent", (G,)),
    ("P4 check_loaded accepts _producer_dirs without a root", CAP,
     '        if mods.get("_producer_root") is None:\n'
     '            raise ec.Refused("mods has _producer_dirs but no explicit _producer_root")\n', "", (G,)),
    ("P5 check_loaded checks the _-records as modules", CAP,
     '        loaded = {k: v for k, v in mods.items() if not k.startswith("_")}', "        loaded = mods", (G,)),
]
for i, (key, (src, test)) in enumerate(WRAPPERS.items()):
    MUTANTS.append(("P%d %s run() passes no root to origins_after" % (6 + i, key), src,
                    'root=mods.get("_producer_root"))', "root=None)", (test,)))
for i, (key, (src, test)) in enumerate(WRAPPERS.items()):
    MUTANTS.append(("P%d %s load_modules does not record the root" % (10 + i, key), src,
                    '    mods["_producer_root"] = dirs.root\n', "", (G,)))
MUTANTS.append(("P14 pvl load_modules' origin check re-derives the root", WRAPPERS["pvl"][0],
                "cap.check_module_origins(dirs, mods, pinned=pinned, root=dirs.root)",
                "cap.check_module_origins(dirs, mods, pinned=pinned, root=Path(dirs[0]).resolve().parent)", (G,)))

SUITES = sorted({t for m in MUTANTS for t in m[4]})


def suite(mirror: Path, test: str) -> tuple[bool, str]:
    env = dict(os.environ, LR_REPO=str(REPO), OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    p = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "-x", test],
                       cwd=mirror / "nd-unfolding", env=env, capture_output=True, text=True)
    tail = (p.stdout.strip().splitlines() or ["(no output)"])[-1]
    failed = [ln.split(" ")[1] for ln in p.stdout.splitlines() if ln.startswith("FAILED ")]
    return p.returncode == 0, "%s: %s%s" % (test, tail, (" [" + "; ".join(failed) + "]") if failed else "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="+")
    a = ap.parse_args(argv)
    chosen = [m for m in MUTANTS if not a.only or m[0].split()[0] in a.only]
    if a.only and len(chosen) != len(set(a.only)):
        ap.error("unknown mutants in --only")
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    st = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", *TREES], capture_output=True,
                        text=True, check=True).stdout.strip()
    lines, survived = ["HEAD %s trees porcelain=[%s]" % (head, st)], 0
    with tempfile.TemporaryDirectory(prefix="proot-mut-") as d:
        mirror = Path(d)
        arch = subprocess.run(["git", "-C", str(REPO), "archive", "HEAD", *TREES], capture_output=True, check=True)
        subprocess.run(["tar", "-x", "-C", str(mirror)], input=arch.stdout, check=True)
        base = [suite(mirror, t) for t in SUITES]
        ok = all(b[0] for b in base)
        lines.append("BASELINE %s  %s" % ("PASS" if ok else "FAIL", "; ".join(b[1] for b in base)))
        if not ok:
            Path(a.out).write_text("\n".join(lines) + "\n")
            print("\n".join(lines))
            return 2
        for name, rel, old, new, tests in chosen:
            f = mirror / rel
            text = f.read_text()
            if text.count(old) != 1:
                lines.append("%s: UNAPPLIED (anchor count %d)" % (name, text.count(old)))
                survived += 1
                continue
            f.write_text(text.replace(old, new))
            try:
                res = [suite(mirror, t) for t in tests]
            finally:
                f.write_text(text)
            killed = not all(r[0] for r in res)
            survived += not killed
            lines.append("%s: %s  %s" % (name, "killed" if killed else "SURVIVED", "; ".join(r[1] for r in res)))
    lines.append("mutants=%d survived_or_unapplied=%d" % (len(chosen), survived))
    Path(a.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
