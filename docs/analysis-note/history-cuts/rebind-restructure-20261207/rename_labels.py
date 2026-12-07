"""Label-rename for the moves PR (JE 2026-12-07): evaluate() labels that still name a pre-move file.
Rule 1: a row label 'Bn-m <stem>: ...' whose <stem> is a pre-move file takes the stem of the row's own home argument.
Rule 2: a cited 'appB_negweight.tex:N' token in a label is replaced by basename:line of the item's A4_PINS entry at
        the same position; every other token must already equal its pin (asserted).
Rule 3: audit 1 item 13 '(sec2_method.tex's definition)' names the file its lambda reads (asserted from the source).
Only file names and line numbers change. Writes the table and the patched file; never edits the input in place.
usage: rename_labels.py <check_sec4_receipts.py> <out.py> <table.tsv>"""
import ast, os, re, sys
src_path, out_path, tab_path = sys.argv[1:4]
src = open(src_path, encoding="utf-8").read()
tree = ast.parse(src)
OLD = ("appB_negweight", "sec2_method")
# A4_PINS literal dict plus A4_PINS.update({...}) blocks
pins = {}
for node in ast.walk(tree):
    d = None
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "A4_PINS" for t in node.targets):
        d = node.value
    elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "update"
          and isinstance(node.func.value, ast.Name) and node.func.value.id == "A4_PINS"):
        d = node.args[0]
    if isinstance(d, ast.Dict):
        for k, v in zip(d.keys, d.values):
            pins[ast.literal_eval(k)] = [(ast.literal_eval(e.elts[0]), ast.literal_eval(e.elts[1])) for e in v.elts]
rows = []
for node in ast.walk(tree):
    if isinstance(node, ast.Tuple) and len(node.elts) >= 3 and isinstance(node.elts[0], ast.Constant) \
            and isinstance(node.elts[0].value, str) and isinstance(node.elts[1], ast.Constant):
        lab = node.elts[0].value
        if any(o in lab for o in OLD):
            rows.append((node.lineno, lab, node.elts[1].value, ast.get_source_segment(src, node.elts[3]) if len(node.elts) > 3 else ""))
table = []
for ln, lab, home, lam in rows:
    new = lab
    m = re.match(r"^(B\d+-\d+b?) (\w+): (.*)$", lab, re.S)
    if m:
        item, stem, cites = m.groups()
        if stem in OLD:
            new = f"{item} {os.path.splitext(home)[0]}: {cites}"
        toks = cites.split("; ")
        pl = pins[item]
        assert len(toks) == len(pl), (item, toks, pl)
        newtoks = []
        for t, (p, n) in zip(toks, pl):
            want = f"{os.path.basename(p.split(':', 1)[-1])}:{n}"
            if any(t.startswith(o + ".tex:") for o in OLD):
                newtoks.append(want)
            else:
                assert t == want, (item, t, want); newtoks.append(t)
        new = new.split(": ", 1)[0] + ": " + "; ".join(newtoks)
    elif lab.startswith("audit 1 item 13"):
        reads = re.findall(r'text\("([^"]+)"', lam)
        assert reads == ["sec2_datasets.tex"], reads
        new = lab.replace("(sec2_method.tex's definition)", f"({reads[0]}'s definition)")
    else:
        raise SystemExit(f"unhandled label at line {ln}: {lab}")
    assert not any(o in new for o in OLD), new
    table.append((ln, lab, new))
# apply: each changed literal fragment must occur exactly once in the source
out = src
for ln, lab, new in table:
    a = lab.split(": ", 1)[0] + ":" if lab[0] == "B" else "(sec2_method.tex's definition)"
    b = new.split(": ", 1)[0] + ":" if lab[0] == "B" else new[new.index("("):]
    frag_pairs = [(f'("{a}', f'("{b}')] if lab[0] == "B" else [(a, b)]
    for o in re.findall(r"(?:appB_negweight|sec2_method)\.tex:\d+", lab):
        pass
    for x, y in frag_pairs:
        if x != y:
            assert out.count(x) == 1, (x, out.count(x)); out = out.replace(x, y)
# Rule 2 tokens (B4-5, B4-9) are in the first literal of the label
for ln, lab, new in table:
    for o, nw in zip(re.findall(r"[\w.-]+\.(?:tex|md|py):\d+", lab), re.findall(r"[\w.-]+\.(?:tex|md|py):\d+", new)):
        if o != nw:
            assert out.count(o) == 1, (o, out.count(o)); out = out.replace(o, nw)
open(out_path, "w", encoding="utf-8").write(out)
with open(tab_path, "w", encoding="utf-8") as f:
    f.write("line\told_label\tnew_label\n")
    for ln, lab, new in table:
        f.write(f"{ln}\t{lab}\t{new}\n")
print(f"RENAME :: {len(table)} labels; {sum(l != n for _, l, n in table)} changed; out={out_path}")
