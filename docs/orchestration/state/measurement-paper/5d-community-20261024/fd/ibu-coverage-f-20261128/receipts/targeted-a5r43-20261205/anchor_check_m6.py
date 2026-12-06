"""A1 anchor check: each gate mutant's (file, anchor, replacement) at M5 and at M6, the anchor's count and line in the
target file at each, and whether its span at M6 overlaps a line rev 4.3 changed. usage: REPO M5 M6 BULKNAMES GPUNAMES"""
import ast, subprocess, sys
repo, m5, m6, bn, gn = sys.argv[1:6]
P = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/gpu-bulk/"
def show(rev, f):
    return subprocess.run(["git", "-C", repo, "show", "%s:%s%s" % (rev, P, f)], capture_output=True, text=True, check=True).stdout
def mutants(src):
    t = ast.parse(src); env = {}
    for n in t.body:
        if isinstance(n, ast.Assign):
            try:
                v = ast.literal_eval(n.value)
            except Exception:
                v = None
            for tg in n.targets:
                if isinstance(tg, ast.Name) and isinstance(v, str): env[tg.id] = v
                if isinstance(tg, ast.Tuple) and isinstance(v, tuple):
                    for a, b in zip(tg.elts, v):
                        if isinstance(b, str): env[a.id] = b
    for n in t.body:
        if isinstance(n, ast.Assign) and any(isinstance(x, ast.Name) and x.id == "MUTANTS" for x in n.targets):
            out = {}
            for e in n.value.elts:
                name = ast.literal_eval(e.elts[0]); f = e.elts[1]
                f = env[f.id] if isinstance(f, ast.Name) else ast.literal_eval(f)
                out[name] = (f, ast.literal_eval(e.elts[2]), ast.literal_eval(e.elts[3]))
            return out
def changed_lines(f):
    d = subprocess.run(["git", "-C", repo, "diff", "-U0", m5, m6, "--", P + f], capture_output=True, text=True, check=True).stdout
    s = set()
    for ln in d.splitlines():
        if ln.startswith("@@"):
            new = ln.split()[2][1:]; a, _, c = new.partition(","); a = int(a); c = int(c) if c else 1
            s.update(range(a, a + max(c, 1)))
    return s
bad = 0; rows = []
for mfile, names in (("mutants_ibucovf_bulk.py", bn), ("mutants_ibucovf_gpu.py", gn)):
    M5m, M6m = mutants(show(m5, mfile)), mutants(show(m6, mfile))
    for name in [x for x in open(names).read().split() if x]:
        e5, e6 = M5m.get(name), M6m.get(name)
        f, old, _new = e6
        t5, t6 = show(m5, f), show(m6, f)
        c5, c6 = t5.count(old), t6.count(old)
        l5 = t5[:t5.find(old)].count("\n") + 1 if c5 else 0
        l6 = t6[:t6.find(old)].count("\n") + 1 if c6 else 0
        span = set(range(l6, l6 + old.count("\n") + 1)) if c6 else set()
        ov = bool(span & changed_lines(f))
        ok = e5 == e6 and c5 == 1 and c6 == 1 and not ov
        bad += not ok
        rows.append("%-26s %-34s same=%s M5n=%d M6n=%d line %d->%d overlap=%s %s" % (name, f, e5 == e6, c5, c6, l5, l6, ov, "OK" if ok else "RERUN"))
print("\n".join(rows))
print("TOTAL %d mutants; %d need a rerun at M6" % (len(rows), bad))
sys.exit(1 if bad else 0)
