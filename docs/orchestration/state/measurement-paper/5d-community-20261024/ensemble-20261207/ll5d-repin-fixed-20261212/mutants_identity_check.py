"""In-memory mutants of identity_check.py: each replaces one exact text in the source, loads it in place of the
module, and runs test_identity_check.py. No file is written. Run from this directory: python3 -B mutants_identity_check.py"""
import io, os, sys, types, unittest
d = os.getcwd(); src0 = open("identity_check.py").read()
M = {
 "I1 rtol loosened to 1e-9": ('TOLERANCE = {np.dtype("float64"): 1e-12}', 'TOLERANCE = {np.dtype("float64"): 1e-9}'),
 "I2 unknown dtype gets a default": ('    if dt not in TOLERANCE:\n        raise', '    if False:\n        raise'),
 "I3 class (b) not checked": ('    bad_b = (xs_new[b] != 0) | (xs_ref[b] != 0)', '    bad_b = np.zeros(int(b.sum()), bool)'),
 "I4 class (c) not checked": ('    bad_z = (xs_new[z] != 0) | (xs_ref[z] != 0)', '    bad_z = np.zeros(int(z.sum()), bool)'),
 "I5 c_b>0==c accepted": ('    if impossible.any():', '    if False:'),
 "I6 finiteness not checked": ('        if not np.all(np.isfinite(v)):', '        if False:'),
 "I7 the ratio inverted": ('xs_ref[a].astype(np.float64) * (c_b[a] / c[a])', 'xs_ref[a].astype(np.float64) * (c[a] / c_b[a])'),
 "I8 the ref not scaled (old == new accepted)": ('xs_ref[a].astype(np.float64) * (c_b[a] / c[a])', 'xs_ref[a].astype(np.float64)'),
 "I9 negative completeness accepted": ('    if np.any(c_b < 0) or np.any(c < 0):', '    if False:'),
 "I10 shape check dropped": ('    if len(shapes) != 1 or xs_new.ndim != 1 or xs_new.size == 0:', '    if False:'),
 "I11 mixed dtypes accepted": ('    if np.asarray(xs_ref).dtype != dt:\n        raise', '    if False:\n        raise'),
}
sys.path.insert(0, d)
def run(src):
    for k in ("identity_check", "test_identity_check"): sys.modules.pop(k, None)
    m = types.ModuleType("identity_check"); m.__file__ = os.path.join(d, "identity_check.py")
    try:
        exec(compile(src, m.__file__, "exec"), m.__dict__)
    except Exception as e:
        return False, "load error " + type(e).__name__
    sys.modules[m.__name__] = m
    import test_identity_check as t
    r = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromModule(t))
    return r.wasSuccessful(), [x[0].id().split(".")[-1] for x in r.failures + r.errors]
ok, f = run(src0); print("BASELINE", "PASS" if ok else "FAIL", f)
for k, (a, b) in M.items():
    assert src0.count(a) == 1, k
    ok, f = run(src0.replace(a, b)); print(("SURVIVED" if ok else "killed"), k, f)
