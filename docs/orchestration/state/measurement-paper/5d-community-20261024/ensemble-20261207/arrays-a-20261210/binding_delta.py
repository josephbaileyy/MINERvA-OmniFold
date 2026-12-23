import sys, os, glob, json, importlib.util
root = sys.argv[1]; pkg = sys.argv[2]
spec = importlib.util.spec_from_file_location('v', os.path.join(root, 'docs/orchestration/verify_hash_bindings.py'))
v = importlib.util.module_from_spec(spec); spec.loader.exec_module(v)
def pairs(exclude):
    out = []
    for f in (glob.glob(os.path.join(root, "docs/**/*.json"), recursive=True)
              + glob.glob(os.path.join(root, "nd-unfolding/**/*.json"), recursive=True)):
        rel = os.path.relpath(f, root)
        if exclude and rel.startswith(pkg + "/"):
            continue
        try: doc = json.load(open(f))
        except (json.JSONDecodeError, OSError): continue
        if isinstance(doc, dict) and v.NEGATIVE_CONTROL_MARKER in doc: continue
        try: v.collect(doc, rel, out, [], [])
        except OSError: continue
    return out
tr = v.tracked_paths(root)
a, da = v.receipt_inventory(pairs(True), root, tr)
b, db = v.receipt_inventory(pairs(False), root, tr)
print(f"without {len(a)} {da}\nwith    {len(b)} {db}\nconstant {v.RECEIPT_BINDING_COUNT} {v.RECEIPT_BINDING_SHA256}")
A, B = dict(a), dict(b)
added = sorted(set(B) - set(A)); removed = sorted(set(A) - set(B)); rep = sorted(k for k in A if k in B and A[k] != B[k])
print(f"added {len(added)} removed {len(removed)} repointed {len(rep)}")
bad = 0
for k in added:
    ok = v.sha256(os.path.join(root, k)) == B[k]; bad += not ok
    print(f"  ADDED  {k}  {B[k][:8]}  {'OK' if ok else 'MISMATCH'}")
for k in removed: print(f"  REMOVED {k}")
for k in rep: print(f"  REPOINTED {k}")
print(f"mismatches {bad}")
