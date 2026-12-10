"""Static evidence that no pilot-c member uses a GPU (the director, 2026-12-09: the steps run with --gres=none).

For the wrapper at HEAD and for each producer commit the committed tables name, this reads the code from git blobs (no
checkout) and builds an import closure:

* seeds: every non-test module of the wrapper's nd-unfolding/ensemble/ plus evw5d.py and ess_capture.py (at HEAD); at a
  producer commit, every module that closure imports or names by a string literal (``--writer s5p_numerics``,
  importlib), and every table command token that names a module;
* a module name resolves to every ``<dir>/<name>.py`` (or package ``__init__.py``) in SEARCH at that commit, so an
  ambiguous name is over-included, never missed; closure files are parsed with ast (imports, string literals).

Code, not text, is judged (ast, with the enclosing function of each finding):

* a GPU-capable package imported at module level: FAIL, never allowed;
* one imported inside a function, a call keyword device/device_type/tree_method/gpu_id whose value is not the constant
  "cpu", a kind=/estimator= keyword that is the constant "nn" or not a constant, or a ``.cuda`` attribute: a finding,
  which passes only if ALLOW names its (path, function, what) with the verified reason.

Lines that merely mention a GPU word (comments, option lists, dict keys) are counted per file for the reader, not
judged. Exit 0 only if every finding is allowed; exit 1 otherwise (fail closed).

    python3 -I -B gpu_free.py [--repo REPO] [--head REV]
"""
import argparse
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
SEARCH = ("nd-unfolding", "nd-unfolding/ensemble", "nd-unfolding/pv-ladder", "nd-unfolding/ess_e", "nd-unfolding/evw5d")
TABLES = ("tables/pilot-members.json", "tables/smoke-members.json", "tables/smoke-lr-members.json",
          "../pilot-20261208/tables/lr-members.json")
GPU_PACKAGES = {"torch", "cupy", "tensorflow", "jax", "jaxlib", "xgboost", "numba", "cudf", "cuml", "pycuda", "keras",
                "catboost", "triton"}
PATTERN = re.compile(r"torch|cupy|tensorflow|\bjax\b|xgboost|numba|cuda|\bgpu|device_type|\bdevice\s*=|tree_method",
                     re.I)
DEVICE_KW = {"device", "device_type", "tree_method", "gpu_id", "gpu_platform_id", "gpu_device_id"}
KIND_KW = {"kind", "estimator"}
_NN = ("the Keras MLP is built only for kind == \"nn\" (omnifold_nn_core.make_estimators); every call in the closure "
       "passes kind=\"lgbm\" or estimator=\"lgbm\" (pvl_unfold.py:60, s5c_unfold.py:126, s5e_trace.py:417, "
       "s5n_pseudo.py:272: no kind/estimator finding below), and the members' stderr shows LGBMClassifier/LGBMRegressor "
       "only (smoke 62927881)")
_MAIN = ("in unfold_nd_omnifold_unbinned.main(), the script's own CLI (--device, default \"cpu\"); the members import "
         "its functions and never run it as a script (no table command and no wrapper file names it)")
#: (path, function, what) -> the verified reason. Anything else fails.
ALLOW = {
    ("nd-unfolding/omnifold_nn_core.py", "_build_mlp", "import tensorflow"): _NN,
    ("nd-unfolding/omnifold_nn_core.py", "KerasMLP._compile", "import tensorflow"): _NN,
    ("nd-unfolding/omnifold_nn_core.py", "KerasMLP.fit", "import tensorflow"): _NN,
    ("nd-unfolding/unfold_nd_omnifold_unbinned.py", "main", "device=<non-constant>"): _MAIN,
    ("nd-unfolding/unfold_nd_omnifold_unbinned.py", "main", "estimator=<non-constant>"): _MAIN + " (--estimator, default \"lgbm\")",
    ("nd-unfolding/seedscan_split.py", "main", "kind=<non-constant>"):
        ("in seedscan_split.main(), the script's own CLI (--kind, default \"lgbm\"); no table command and no wrapper file "
         "names it (git grep at HEAD); the closure includes it only because it over-includes by name"),
}


class Finder(ast.NodeVisitor):
    def __init__(self):
        self.scope, self.found = [], []

    def note(self, node, what, fatal=False):
        self.found.append((node.lineno, ".".join(self.scope) or "<module>", what, fatal))

    def visit_FunctionDef(self, node):
        self.scope.append(node.name)
        self.generic_visit(node)
        self.scope.pop()

    visit_AsyncFunctionDef = visit_ClassDef = visit_FunctionDef

    def _imported(self, node, name):
        if name.split(".")[0] in GPU_PACKAGES:
            in_function = any(True for _ in self.scope)
            self.note(node, f"import {name.split('.')[0]}", fatal=not in_function)

    def visit_Import(self, node):
        for a in node.names:
            self._imported(node, a.name)

    def visit_ImportFrom(self, node):
        if node.level == 0 and node.module:
            self._imported(node, node.module)

    def visit_Call(self, node):
        for kw in node.keywords:
            const = isinstance(kw.value, ast.Constant)
            if kw.arg in DEVICE_KW and not (const and kw.value.value == "cpu"):
                self.note(node, f"{kw.arg}={kw.value.value!r}" if const else f"{kw.arg}=<non-constant>")
            if kw.arg in KIND_KW and (not const or kw.value.value == "nn"):
                self.note(node, f"{kw.arg}={kw.value.value!r}" if const else f"{kw.arg}=<non-constant>")
        self.generic_visit(node)

    def visit_Attribute(self, node):
        if node.attr == "cuda":
            self.note(node, ".cuda")
        self.generic_visit(node)


def git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if check and r.returncode != 0:
        raise SystemExit(f"REFUSED: git {' '.join(args)}: {r.stderr.decode().strip()}")
    return r


def module_map(repo, rev):
    files = git(repo, "ls-tree", "-r", "--name-only", rev, "--", "nd-unfolding").stdout.decode().splitlines()
    mods = {}
    for f in files:
        d, _, base = f.rpartition("/")
        if d in SEARCH and base.endswith(".py"):
            mods.setdefault(base[:-3], []).append(f)
        pd, _, pkg = d.rpartition("/")
        if base == "__init__.py" and pd in SEARCH:
            mods.setdefault(pkg, []).append(f)
    return mods


def names_in(src, path):
    try:
        tree = ast.parse(src, filename=path)
    except SyntaxError as exc:
        raise SystemExit(f"REFUSED: {path} does not parse: {exc}")
    imports, strings = set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imports.add(node.module.split(".")[0])
            imports |= {a.name for a in node.names}       # `from pkg import mod`: mod may be a local module
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(r"[A-Za-z_]\w*", node.value):
            strings.add(node.value)
    return imports, strings


def closure(repo, rev, seeds, mods):
    seen, todo, third, hits, texts = set(), list(seeds), set(), [], {}
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        src = git(repo, "cat-file", "blob", f"{rev}:{path}").stdout.decode()
        imports, strings = names_in(src, path)
        for name in imports | strings:
            if name in mods:
                todo += [p for p in mods[name] if p not in seen]
        third |= {n for n in top_imports(src) if n not in mods and n not in sys.stdlib_module_names}
        finder = Finder()
        finder.visit(ast.parse(src, filename=path))
        hits += [(path, *f) for f in finder.found]
        words = sum(1 for line in src.splitlines() if PATTERN.search(line))
        if words:
            texts[path] = words
    return sorted(seen), sorted(third), hits, texts


def top_imports(src):
    out = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            out |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            out.add(node.module.split(".")[0])
    return out


def table_tokens():
    tokens, commits = set(), set()
    for rel in TABLES:
        doc = json.loads((HERE / rel).read_text())
        for entry in [doc.get("table") or {}] + doc["attempts"]:
            if entry.get("producer_commit"):
                commits.add(entry["producer_commit"])
            tokens |= {t for t in entry.get("cmd", []) if re.fullmatch(r"[A-Za-z_]\w*", t)}
    return tokens, sorted(commits)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=REPO)
    ap.add_argument("--head", default="HEAD")
    a = ap.parse_args(argv)
    head = git(a.repo, "rev-parse", a.head).stdout.decode().strip()
    tokens, commits = table_tokens()
    out, bad = [f"gpu_free: wrapper {head}; producer commits {' '.join(commits)}",
                f"patterns: {PATTERN.pattern}", f"GPU-capable packages: {' '.join(sorted(GPU_PACKAGES))}"], 0
    wmods = module_map(a.repo, head)
    wseeds = [p for n, ps in wmods.items() for p in ps
              if p.startswith("nd-unfolding/ensemble/") and not n.startswith("test_")]
    wseeds += ["nd-unfolding/evw5d/evw5d.py", "nd-unfolding/ess_e/ess_capture.py"]
    wfiles, wthird, whits, wtexts = closure(a.repo, head, wseeds, {})       # the wrapper's own files, not its imports' producers
    names = set(tokens)
    for p in wfiles:
        i, s = names_in(git(a.repo, "cat-file", "blob", f"{head}:{p}").stdout.decode(), p)
        names |= i | s
    sections = [("wrapper", head, wfiles, wthird, whits, wtexts)]
    for c in commits:
        mods = module_map(a.repo, c)
        seeds = sorted({p for n in names if n in mods for p in mods[n]})
        files, third, hits, texts = closure(a.repo, c, seeds, mods)
        sections.append((f"producer {c[:12]}", c, files, third, hits, texts))
    for label, rev, files, third, hits, texts in sections:
        out.append(f"== {label} at {rev}: {len(files)} files")
        out += [f"  file {f}" for f in files]
        out.append(f"  third-party imports: {' '.join(third) or '-'}")
        for path, line, scope, what, fatal in hits:
            why = None if fatal else ALLOW.get((path, scope, what))
            verdict = "FATAL (module-level GPU import)" if fatal else ("ALLOWED: " + why if why else "NOT ALLOWED")
            out.append(f"  finding {path}:{line} in {scope}: {what}  => {verdict}")
            bad += why is None
        out += [f"  text-only mentions (not judged) {p}: {n} lines" for p, n in sorted(texts.items())]
    out.append(f"GPU-FREE {'PASS' if bad == 0 else 'FAIL'} ({bad} unallowed findings)")
    print("\n".join(out))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
