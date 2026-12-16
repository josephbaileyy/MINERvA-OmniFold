"""Static GPU-use scan of every Python module the fs4 T1 job can reach (E5, the director's GPU question).
Roots: every python entry the T1 job calls (the queue rows' runners, the members compose, the env checks, the readout's
list/manifest/readout). Follows level-0 imports resolvable under nd-unfolding/ and 2d-unfolding/ (the paths the modules
add). Prints the closure, the external packages, every line naming a GPU/device API, and every dict/kwarg key 'device'
or 'device_type'. Exit 0 always; the reader judges the hits."""
import ast, os, re, sys
ROOT = sys.argv[1]
SEARCH = [os.path.join(ROOT, "nd-unfolding"), os.path.join(ROOT, "2d-unfolding")]
ROOTS = ["fs4_t1_entry.py", "fs4_t1_members.py", "fs4_t1_queue.py", "fs4_t0_entry.py", "fs4_t0_queue.py",
         "estimator_stability_probe.py", "s5p_numerics.py", "s5p_nullexp.py", "s5e_candidate.py",
         "s5c_coverage.py", "s1_assemble.py", "fs4t1_manifest.py", "fs4t1_readout.py"]
def resolve(name):
    for d in SEARCH:
        for c in (name.replace(".", "/") + ".py", name.replace(".", "/") + "/__init__.py"):
            p = os.path.join(d, c)
            if os.path.exists(p):
                return p
    return None
todo = [os.path.join(SEARCH[0], r) for r in ROOTS]
missing = [t for t in todo if not os.path.exists(t)]
seen, ext = set(), set()
while todo:
    f = todo.pop()
    if f in seen or not os.path.exists(f):
        continue
    seen.add(f)
    for n in ast.walk(ast.parse(open(f).read())):
        names = [a.name for a in n.names] if isinstance(n, ast.Import) else (
            [n.module] if isinstance(n, ast.ImportFrom) and n.module and n.level == 0 else [])
        for nm in names:
            p = resolve(nm)
            (todo.append(p) if p else ext.add(nm.split(".")[0]))
rel = lambda p: os.path.relpath(p, ROOT)
print("roots missing:", missing)
print("closure (%d modules):" % len(seen), " ".join(sorted(rel(p) for p in seen)))
print("external packages:", " ".join(sorted(ext)))
api = re.compile(r"cuda|gpu|torch|tensorflow|jax|cupy|CUDA_VISIBLE|device_type|tree_method", re.I)
print("\n--- lines naming a GPU/device API:")
for f in sorted(seen):
    for i, l in enumerate(open(f), 1):
        if api.search(l):
            print("%s:%d: %s" % (rel(f), i, l.rstrip()[:160]))
print("\n--- every 'device'/'device_type' key in a dict literal, a call keyword, or a subscript store:")
for f in sorted(seen):
    for n in ast.walk(ast.parse(open(f).read())):
        hit = None
        if isinstance(n, ast.Dict):
            for k in n.keys:
                if isinstance(k, ast.Constant) and k.value in ("device", "device_type"):
                    hit = "dict key %r" % k.value
        elif isinstance(n, ast.keyword) and n.arg in ("device", "device_type"):
            hit = "keyword %s=%s" % (n.arg, ast.unparse(n.value))
        elif isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) and n.slice.value in ("device", "device_type"):
            hit = "subscript [%r]" % n.slice.value
        if hit:
            print("%s:%d: %s" % (rel(f), getattr(n, "lineno", getattr(getattr(n, "value", None), "lineno", 0)), hit))
