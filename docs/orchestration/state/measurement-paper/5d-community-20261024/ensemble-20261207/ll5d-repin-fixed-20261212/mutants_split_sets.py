"""In-memory mutants of split_sets.py: each replaces one exact text in the source, loads it in place of the module,
and runs test_split_sets.py. No file is written. Run from this directory: python3 -B mutants_split_sets.py"""
import io, os, sys, types, unittest
d = os.getcwd(); src0 = open("split_sets.py").read()
M = {
 "S1 setA_b1 not affected": ('        return item == "setA_b1"', '        return False'),
 "S2 every control affected": ('        return item == "setA_b1"', '        return True'),
 "S3 toy unaffected": ('    if role in ("toy", "stat"):', '    if role in ("stat",):'),
 "S4 unknown role defaults to unaffected": ('    raise Refused(f"role {role!r} is not classified")', '    return False'),
 "S5 new non-stat accepted": ('            if source == "new" and (r["role"], hit) != ("stat", True):', '            if False:'),
 "S6 validation role not checked": ('                if source != "rerun" or VALIDATION.get(r["role"]) != r["product"]:', '                if False:'),
 "S7 repeats accepted": ('    if len(set(names)) != len(names):', '    if False:'),
 "S8 validation counted as refree": ('                s = "validation"', '                s = "refree"'),
 "S10 rerun affected run reference-free": ('                s = ("fixval" if source == "rerun" else "refree") if hit else "cbind"', '                s = "refree" if hit else "cbind"'),
 "S9 count check dropped": ('    if got != want or set(o[0] for o in out if o[3] == "validation") != set(VALIDATION.values()):', '    if False:'),
}
sys.path.insert(0, d)
def run(src):
    for k in ("split_sets", "test_split_sets"): sys.modules.pop(k, None)
    m = types.ModuleType("split_sets"); m.__file__ = os.path.join(d, "split_sets.py")
    exec(compile(src, m.__file__, "exec"), m.__dict__); sys.modules[m.__name__] = m
    import test_split_sets as t
    r = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromModule(t))
    return r.wasSuccessful(), [x[0].id().split(".")[-1] for x in r.failures + r.errors]
ok, f = run(src0); print("BASELINE", "PASS" if ok else "FAIL", f)
for k, (a, b) in M.items():
    assert src0.count(a) == 1, k
    ok, f = run(src0.replace(a, b)); print(("SURVIVED" if ok else "killed"), k, f)
