#!/usr/bin/env python3
"""Closure scan (read b2-r1, B3): every code file the binding-2 job runs, from both trees (the deploy at M and the dump
tree c1cba7bf), scanned for protected or out-of-namespace path literals.

The code files are exactly the pilot config's `code` map, which make_config_b2.py builds by an AST walk of each
tree's local import closure. Each line containing one of the 36 protected paths, `baseline_flux`, a NuE-constraint or
FluxReweighter name, `/global/cfs`, `of_inputs_5d.npz` or `/pscratch/` (comments and docstrings excluded) is reduced to
(tree, file, enclosing function, pattern) and the multiset must EQUAL the allowlist below. A new hit, or a hit
moving to module level, fails; so does an allowlisted hit that disappears (the list would then hide a change).

ALLOWLIST, each with the reason the job never reaches it:
- unfold_2d_omnifold_unbinned.py main(): its own argparse default (baseline_flux/flux_integral_universes_MEFHC.root)
  and its _OF_PY sys.path insert. main() runs only when that module is executed as a script; the job imports it.
- unfold_nd_omnifold_unbinned.py main(): its own argparse --mcfile / flux defaults. Same reason.
- unfold_nd_omnifold_unbinned.py <module>: _DATA_ROOT, a string constant, used only by those main() defaults.
- s5p_input_dumps.py main() (dump tree only): the lateral --mcfile default, a PROTECTED path (under
  .../2d-unfolding/baseline_flux, entry 7 of the list). This main() DOES run
  in the dump step, so the default is defused by the driver: step_dump refuses an argv without --mcfile and --cv-npz,
  and requires every input to be a file this run produced (test_eavail139_b2_job.py: TestDump, TestRead1Fixes).
"""
import ast
import json
import subprocess
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
HIST = "c1cba7bfb214a82abde5580c72c9ef3c4704e73f"

ALLOW = Counter({
    ("hist", "unfold_2d_omnifold_unbinned.py", "main", "baseline_flux"): 1,
    ("hist", "unfold_2d_omnifold_unbinned.py", "main", "/pscratch/"): 1,
    ("hist", "s5p_input_dumps.py", "main", "PROTECTED"): 1,
    ("hist", "unfold_nd_omnifold_unbinned.py", "<module>", "/pscratch/"): 1,
    ("hist", "unfold_nd_omnifold_unbinned.py", "main", "baseline_flux"): 2,
    ("M", "unfold_2d_omnifold_unbinned.py", "main", "baseline_flux"): 1,
    ("M", "unfold_2d_omnifold_unbinned.py", "main", "/pscratch/"): 1,
    ("M", "unfold_nd_omnifold_unbinned.py", "<module>", "/pscratch/"): 1,
    ("M", "unfold_nd_omnifold_unbinned.py", "main", "baseline_flux"): 2,
})


def scopes(text):
    tree = ast.parse(text)
    fn, doc = {}, set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for line in range(n.lineno, n.end_lineno + 1):
                fn.setdefault(line, []).append(n.name)
        if (isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
                and isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant)
                and isinstance(n.body[0].value.value, str)):
            doc.update(range(n.body[0].lineno, n.body[0].end_lineno + 1))
    return fn, doc


def line_tags(line, prot, others):
    """N5 (read b2-r2): EVERY pattern occurrence on the line counts, not the first only. A protected path is masked out
    first, so its own /pscratch/ or baseline_flux substring is not counted twice."""
    rest, tags = line, []
    for p in prot:
        if p in rest:
            tags += ["PROTECTED"] * rest.count(p)
            rest = rest.replace(p, " ")
    for p in others:
        tags += [p] * rest.count(p)
    return tags


def hits():
    cfg = json.loads((HERE / "config-pilot-BeamAngleX_1.json").read_text())
    prot = [l.strip() for l in (HERE / "protected-list.txt").read_text().splitlines() if l.startswith("/")]
    pats = prot + ["baseline_flux", "NuEConstraint", "FluxReweighter", "flux_reweighter", "/global/cfs",
                   "of_inputs_5d.npz", "/pscratch/"]
    out = Counter()
    for k in sorted(cfg["code"]):
        if "/deploy-hist/" in k:
            rel, tree = k.split("/deploy-hist/", 1)[1], "hist"
            text = subprocess.run(["git", "-C", str(WT), "show", f"{HIST}:{rel}"], capture_output=True, text=True,
                                  check=True).stdout
        else:
            rel, tree = k.split("/deploy/", 1)[1], "M"
            text = (WT / rel).read_text()
        fn, doc = scopes(text)
        for i, line in enumerate(text.splitlines(), 1):
            if line.strip().startswith("#") or i in doc:
                continue
            for tag in line_tags(line, prot, pats[len(prot):]):
                out[(tree, rel.split("/")[-1], (fn.get(i) or ["<module>"])[-1], tag)] += 1
    return out


class TestLineTags(unittest.TestCase):
    def test_a_second_token_on_an_allowlisted_line_counts(self):
        line = 'p = "/pscratch/sd/x"  ; q = "/global/cfs/cdirs/y"'
        self.assertEqual(sorted(line_tags(line, [], ["/global/cfs", "/pscratch/"])), ["/global/cfs", "/pscratch/"])

    def test_a_protected_path_is_not_double_counted(self):
        prot = ["/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux"]
        self.assertEqual(line_tags(f'd = "{prot[0]}"', prot, ["baseline_flux", "/pscratch/"]), ["PROTECTED"])

    def test_repeats_count(self):
        self.assertEqual(line_tags('"/pscratch/a", "/pscratch/b"', [], ["/pscratch/"]), ["/pscratch/", "/pscratch/"])


class TestClosure(unittest.TestCase):
    def test_the_closure_holds_exactly_the_allowlisted_path_literals(self):
        got = hits()
        self.assertEqual(got, ALLOW, f"new: {dict(got - ALLOW)}; gone: {dict(ALLOW - got)}")

    def test_no_nue_or_cfs_reference_anywhere_in_the_closure(self):
        for key in hits():
            self.assertNotIn(key[3], ("NuEConstraint", "FluxReweighter", "flux_reweighter", "/global/cfs"), key)


if __name__ == "__main__":
    unittest.main(verbosity=2)
