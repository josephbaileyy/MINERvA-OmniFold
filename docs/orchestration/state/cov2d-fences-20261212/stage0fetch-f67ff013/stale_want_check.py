import ast, sys, re
plants, fence, runout = sys.argv[1:4]
fsrc = open(fence).read()
tree = ast.parse(open(plants).read())
L = None
for n in tree.body:
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PLANTS":
        L = n.value
assert L is not None
ok_names = {}
for l in open(runout):
    m = re.match(r"^(OK|MISS)\s+(.*?)\s+rc=", l)
    if m:
        ok_names[m.group(2).strip()] = m.group(1)
tot = hits = dyn = 0
for e in L.elts:
    tot += 1
    name = ast.literal_eval(e.elts[0]) if isinstance(e.elts[0], ast.Constant) else ast.unparse(e.elts[0])
    w = e.elts[2]
    if isinstance(w, ast.Constant) and isinstance(w.value, str):
        want = w.value
        insrc = want in fsrc
    else:
        want = ast.unparse(w); insrc = None; dyn += 1
    if insrc is not True:
        hits += 1
        print("NOT-LITERAL-IN-FENCE %-8s run=%-5s %-46s want=%r" % (insrc, ok_names.get(name, "?"), name[:46], want[:90]))
print("plants %d, want not a literal substring of the fence: %d (non-constant wants: %d)" % (tot, hits, dyn))
