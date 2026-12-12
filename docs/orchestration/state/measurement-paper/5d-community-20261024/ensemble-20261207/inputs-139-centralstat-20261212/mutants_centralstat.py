"""In-memory mutants of make_inputs_139_centralstat.py: each replaces one exact line in the builder source, loads it in place
of the module, and runs test_inputs_139_centralstat.py. No file is written. Run from this directory: python3 -B mutants_centralstat.py"""
import sys, types, unittest, io, os
d = os.getcwd(); src0 = open("make_inputs_139_centralstat.py").read()
M = {
 "M1 base-overlap check removed": ("        if name in base_names:\n", "        if False:\n"),
 "M2 one-line check removed": ("if (len(hits) != 1 or", "if (len(hits) < 1 or"),
 "M3 hex check removed": ("                or any(c not in \"0123456789abcdef\" for c in hits[0][0])", "                or False"),
 "M4 receipt pin check removed": ("        if e[\"sha256\"].encode() not in show(rev, e[\"receipt\"], text=False):", "        if False:"),
 "M5 lane 5 dropped": ("LANES = (0, 1, 2, 3, 5)", "LANES = (0, 1, 2, 3)"),
 "M7 sha-disjointness restored (refuses lanes 2/3/5)": ("        if name in base_names:\n", "        if name in base_names or sha in {e['sha256'] for e in base}:\n"),
 "M6 sha from the bytes column": ("hits[0][0], int(hits[0][1])))", "hits[0][1].rjust(64, '0'), int(hits[0][1])))"),
}
sys.path.insert(0, d); sys.path.insert(0, os.path.abspath("../../../../../../../nd-unfolding/ensemble"))
def run(src):
    for k in ("make_inputs_139_centralstat", "test_inputs_139_centralstat"): sys.modules.pop(k, None)
    m = types.ModuleType("make_inputs_139_centralstat"); m.__file__ = os.path.join(d, "make_inputs_139_centralstat.py")
    exec(compile(src, m.__file__, "exec"), m.__dict__); sys.modules[m.__name__] = m
    try:
        import test_inputs_139_centralstat as t
        r = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromModule(t))
        return r.wasSuccessful(), [x[0].id().split(".")[-1] for x in r.failures + r.errors]
    except Exception as e:
        return False, "import error " + type(e).__name__
ok, f = run(src0); print("BASELINE", "PASS" if ok else "FAIL", f)
for k, (a, b) in M.items():
    assert src0.count(a) == 1, k
    ok, f = run(src0.replace(a, b)); print(("SURVIVED" if ok else "killed"), k, f)
