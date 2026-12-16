"""D03 (director 2026-12-16, on #1990 read 2): no refinement override that reaches the T1 job can carry a device key.

The fs4 T1 job runs every step under ``srun --gres=none`` (DIR-RULING-T1-GRES-NONE-20261216). The one path by which a
caller can add LightGBM parameters to the refinement is ``s5e_trace.measured_side(exp, seed, threads, refine_override)``
-> ``refine_variant(..., override)`` -> ``{**s5n_pseudo.refine_params(...), **override}``. This test reads (AST, no
import) every module in the T1 job's import closure and holds:

  I1  every call of ``measured_side`` / ``refine_variant`` passes the literal ``None`` as the override, or is one of the
      ALLOWED sites below (a pure forward of the caller's own parameter, or the s5e_trace CLI);
  I2  every ALLOWED site still exists (a stale list fails), and a forward passes exactly its own parameter;
  I3  the s5e_trace CLI builds its override from a dict literal whose keys are only n_estimators and num_leaves, and the
      T1 job file never runs s5e_trace.py;
  I4  the closure is the one the E5 GPU scan measured (46 modules; a change fails so the list is re-judged).
Planted cases (PlantedCases) prove each judgement fails on a bad source.
"""
import ast
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ND = os.path.dirname(HERE)
REPO = os.path.dirname(ND)
SEARCH = [ND, os.path.join(REPO, "2d-unfolding")]
# The T1 job's python entries (as gpu-scan-e5/gpu_scan.py, the E5 GPU scan's ROOTS).
ROOTS = ["fs4_t1_entry.py", "fs4_t1_members.py", "fs4_t1_queue.py", "fs4_t0_entry.py", "fs4_t0_queue.py",
         "estimator_stability_probe.py", "s5p_numerics.py", "s5p_nullexp.py", "s5e_candidate.py",
         "s5c_coverage.py", "s1_assemble.py", "fs4t1_manifest.py", "fs4t1_readout.py"]
CLOSURE_SIZE = 46            # gpu-scan-e5/gpu-scan.txt "closure (46 modules)"
OVERRIDE_POS = {"measured_side": 3, "refine_variant": 4}
OVERRIDE_KW = {"measured_side": "refine_override", "refine_variant": "override"}
# (module, enclosing function, callee): what the site may pass instead of None.
ALLOWED = {
    ("nd-unfolding/s5e_trace.py", "measured_side", "refine_variant"): ("forward", "refine_override"),
    ("nd-unfolding/rounding_mechanism_probe.py", "measured_side", "measured_side"): ("forward", "override"),
    ("nd-unfolding/s5e_trace.py", "main", "measured_side"): ("cli", "refine_override"),
}
CLI_KEYS = {"n_estimators", "num_leaves"}
JOB = os.path.join(ND, "sbatch_fs4_t1.sh")


def resolve(name):
    for d in SEARCH:
        for c in (name.replace(".", "/") + ".py", name.replace(".", "/") + "/__init__.py"):
            p = os.path.join(d, c)
            if os.path.exists(p):
                return p
    return None


def closure():
    todo, seen = [os.path.join(ND, r) for r in ROOTS], set()
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        if not os.path.exists(f):
            raise AssertionError(f"T1 root or import {f} missing")
        seen.add(f)
        for n in ast.walk(ast.parse(open(f).read())):
            names = [a.name for a in n.names] if isinstance(n, ast.Import) else (
                [n.module] if isinstance(n, ast.ImportFrom) and n.module and n.level == 0 else [])
            for nm in names:
                p = resolve(nm)
                if p:
                    todo.append(p)
    return {os.path.relpath(p, REPO): open(p).read() for p in seen}


def callee(call):
    f = call.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else (
        f.slice.value if isinstance(f, ast.Subscript) and isinstance(f.slice, ast.Constant) else None)


def override_arg(call, name):
    for k in call.keywords:
        if k.arg == OVERRIDE_KW[name]:
            return k.value
    i = OVERRIDE_POS[name]
    return call.args[i] if len(call.args) > i else None


def sites(rel, src):
    """[(module, enclosing function, callee, override node, line)] for every measured_side/refine_variant call."""
    out = []

    def walk(node, fn):
        for ch in ast.iter_child_nodes(node):
            f = ch.name if isinstance(ch, (ast.FunctionDef, ast.AsyncFunctionDef)) else fn
            if isinstance(ch, ast.Call) and callee(ch) in OVERRIDE_POS:
                out.append((rel, fn, callee(ch), override_arg(ch, callee(ch)), ch.lineno))
            walk(ch, f)
    walk(ast.parse(src), "<module>")
    return out


def cli_override_keys(src):
    """Key sets of every dict literal assigned to refine_override inside s5e_trace.main (None if not a dict)."""
    keys = []
    for fn in ast.walk(ast.parse(src)):
        if isinstance(fn, ast.FunctionDef) and fn.name == "main":
            for n in ast.walk(fn):
                if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "refine_override" for t in n.targets):
                    v = n.value.body if isinstance(n.value, ast.IfExp) else n.value
                    keys.append({k.value for k in v.keys if isinstance(k, ast.Constant)}
                                if isinstance(v, ast.Dict) and all(isinstance(k, ast.Constant) for k in v.keys) else None)
    return keys


def judge(mods, job_text):
    """Failure strings for a {relpath: source} closure and the job file's text."""
    fails, used = [], set()
    for rel, src in sorted(mods.items()):
        for mod, fn, name, arg, line in sites(rel, src):
            if isinstance(arg, ast.Constant) and arg.value is None:
                continue
            rule = ALLOWED.get((mod, fn, name))
            if rule is None:
                fails.append(f"I1 {mod}:{line} {fn}() passes a non-None override to {name}")
                continue
            used.add((mod, fn, name))
            if not (isinstance(arg, ast.Name) and arg.id == rule[1]):
                fails.append(f"I2 {mod}:{line} {fn}() must pass exactly its {rule[1]} to {name}")
    for k in sorted(set(ALLOWED) - used):
        fails.append(f"I2 allowed site {k} no longer exists: re-judge ALLOWED")
    tr = mods.get("nd-unfolding/s5e_trace.py")
    if tr is None:
        fails.append("I3 s5e_trace.py is not in the closure: re-judge")
    else:
        ks = cli_override_keys(tr)
        if not ks or any(k is None or not k <= CLI_KEYS for k in ks):
            fails.append(f"I3 s5e_trace.main builds refine_override with keys {ks}, allowed only {sorted(CLI_KEYS)}")
    if "s5e_trace" in job_text:
        fails.append("I3 the T1 job file names s5e_trace: its CLI override would reach the job")
    return fails


class Invariant(unittest.TestCase):
    def test_closure_is_the_scanned_one(self):
        self.assertEqual(len(closure()), CLOSURE_SIZE, "the T1 closure changed: re-run the GPU scan and re-judge D03")

    def test_no_override_reaches_t1_with_a_device_key(self):
        with open(JOB) as f:
            job = f.read()
        self.assertEqual(judge(closure(), job), [])


GOOD_TRACE = '''
def refine_variant(feat, signed, seed, threads, override):
    return override
def measured_side(exp, seed, threads, refine_override, coords_dtype=None):
    return refine_variant(1, 2, seed, threads, refine_override)
def main():
    refine_override = {"n_estimators": 1, "num_leaves": 2} if cap else None
    measured_side(e, 1, 2, refine_override)
'''
GOOD_PROBE = '''
def measured_side(exp, seed, threads, override, coords_dtype=None):
    return o["measured_side"](exp, seed, threads, override, coords_dtype)
def unfold_one(exp):
    return s5e_trace.measured_side(exp, 1, 2, None, 3)
'''
T, P = "nd-unfolding/s5e_trace.py", "nd-unfolding/rounding_mechanism_probe.py"


class PlantedCases(unittest.TestCase):
    def mods(self, **over):
        m = {T: GOOD_TRACE, P: GOOD_PROBE}
        m.update({{"trace": T, "probe": P, "other": "nd-unfolding/x.py"}[k]: v for k, v in over.items()})
        return m

    def test_good_passes(self):
        self.assertEqual(judge(self.mods(), "srun python3 fs4_t1_entry.py"), [])

    def test_device_override_at_a_new_site_fails(self):
        bad = 'import s5e_trace\ndef f(e):\n    return s5e_trace.measured_side(e, 1, 2, {"device_type": "gpu"})\n'
        self.assertTrue(any(x.startswith("I1") for x in judge(self.mods(other=bad), "")))

    def test_keyword_override_fails(self):
        bad = 'def f(e):\n    return measured_side(e, 1, 2, refine_override=ov)\n'
        self.assertTrue(any(x.startswith("I1") for x in judge(self.mods(other=bad), "")))

    def test_refine_variant_called_directly_fails(self):
        bad = 'def f(a, b):\n    return refine_variant(a, b, 1, 2, {"device": "cuda"})\n'
        self.assertTrue(any(x.startswith("I1") for x in judge(self.mods(other=bad), "")))

    def test_forward_that_adds_a_key_fails(self):
        bad = GOOD_TRACE.replace("threads, refine_override)\ndef main", "threads, {**refine_override, 'device_type': 'gpu'})\ndef main")
        self.assertNotEqual(bad, GOOD_TRACE)
        self.assertTrue(any(x.startswith("I2") for x in judge(self.mods(trace=bad), "")))

    def test_removed_allowed_site_fails(self):
        bad = GOOD_PROBE.replace('o["measured_side"](exp, seed, threads, override, coords_dtype)', "None")
        self.assertTrue(any("no longer exists" in x for x in judge(self.mods(probe=bad), "")))

    def test_cli_device_key_fails(self):
        bad = GOOD_TRACE.replace('"num_leaves": 2}', '"num_leaves": 2, "device_type": "gpu"}')
        self.assertNotEqual(bad, GOOD_TRACE)
        self.assertTrue(any(x.startswith("I3") for x in judge(self.mods(trace=bad), "")))

    def test_cli_non_literal_override_fails(self):
        bad = GOOD_TRACE.replace('{"n_estimators": 1, "num_leaves": 2}', "json.loads(a.override)")
        self.assertTrue(any(x.startswith("I3") for x in judge(self.mods(trace=bad), "")))

    def test_job_running_s5e_trace_fails(self):
        self.assertTrue(any(x.startswith("I3") for x in judge(self.mods(), "srun python3 s5e_trace.py --refine-capacity 1,2")))


if __name__ == "__main__":
    unittest.main()
