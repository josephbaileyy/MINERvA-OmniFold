import glob, json, os, sys
root = os.getcwd()
sys.path.insert(0, os.path.join(root, "docs/orchestration"))
import verify_hash_bindings as v
MINE = "docs/orchestration/state/note-audit-20261202/tunev1-integral/out/tunev1_integral.json"
def inv(skip):
    pairs = []
    for f in (glob.glob(os.path.join(root, "docs/**/*.json"), recursive=True)
              + glob.glob(os.path.join(root, "nd-unfolding/**/*.json"), recursive=True)):
        rel = os.path.relpath(f, root)
        if rel == skip:
            continue
        try:
            doc = json.load(open(f))
        except (json.JSONDecodeError, OSError):
            continue
        if isinstance(doc, dict) and v.NEGATIVE_CONTROL_MARKER in doc:
            continue
        try:
            v.collect(doc, rel, pairs, [], [])
        except OSError:
            continue
    return v.receipt_inventory(pairs, root, v.tracked_paths(root))
r0, d0 = inv(MINE)
r1, d1 = inv(None)
print(f"without: {len(r0)} rows, sha256 {d0} (constant {v.RECEIPT_BINDING_COUNT} / {v.RECEIPT_BINDING_SHA256[:8]})")
print(f"with:    {len(r1)} rows, sha256 {d1}")
for r in sorted(set(r1) - set(r0)):
    ok = v.sha256(os.path.join(root, r[0])) == r[1]
    print(f"  ADDED   {r[0]} {r[1][:8]} {'OK' if ok else 'MISMATCH'}")
for r in sorted(set(r0) - set(r1)):
    print(f"  REMOVED {r[0]} {r[1][:8]}")
