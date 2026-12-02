import json, os, sys, glob
root = os.getcwd()
sys.path.insert(0, os.path.join(root, "docs/orchestration"))
import verify_hash_bindings as m
MINE = "docs/orchestration/state/note-audit-20261202/tunev1-integral/out/tunev1_integral.json"
def sets(skip):
    plain, pinned = [], []
    for f in (glob.glob(os.path.join(root, "docs/**/*.json"), recursive=True)
              + glob.glob(os.path.join(root, "nd-unfolding/**/*.json"), recursive=True)):
        rel = os.path.relpath(f, root)
        if rel == skip: continue
        try: doc = json.load(open(f))
        except (json.JSONDecodeError, OSError): continue
        if isinstance(doc, dict) and m.NEGATIVE_CONTROL_MARKER in doc: continue
        m.collect(doc, rel, plain, [], pinned)
    t = m.tracked_paths(root)
    w, _ = m.receipt_inventory(plain + pinned, root, t)
    wo, _ = m.receipt_inventory(plain, root, t)
    return set(w), set(wo)
w0, wo0 = sets(MINE); w1, wo1 = sets(None)
print(f"without the receipt: with_pins {len(w0)}, without {len(wo0)}, cost {len(w0)-len(wo0)}")
print(f"with the receipt:    with_pins {len(w1)}, without {len(wo1)}, cost {len(w1)-len(wo1)}")
for r in sorted(w1 - w0): print(f"  with_pins ADDED {r[0]} {r[1][:8]}")
for r in sorted(wo1 - wo0): print(f"  without   ADDED {r[0]} {r[1][:8]}")
for r in sorted((w0 - wo0) - (w1 - wo1)): print(f"  LEFT the cost set (now bound unpinned too): {r[0]} {r[1][:8]}")
for r in sorted((w1 - wo1) - (w0 - wo0)): print(f"  JOINED the cost set: {r[0]} {r[1][:8]}")
