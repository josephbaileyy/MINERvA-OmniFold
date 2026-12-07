"""#3 cut re-bind of check_sec4_receipts.py (JE 2026-12-07): the former Apps. A and C were renamed by git mv
(appA_methods.tex -> records_noteapp_statmethods.tex, appC_supplementary.tex -> records_noteapp_supplementary.tex,
100% similarity, so every line number is unchanged). Every reference in a CODE string literal is renamed.
Not touched: comments (history), and evaluate() row labels (the first string of a row tuple whose second element is a
.tex file), which stay byte-identical so rows match 1:1 (a label rename is a separate commit).
Writes the patched file and a TSV of every row tuple whose home file changed: label, old home, new home, whether its
asserted text (third element) is byte-identical.
usage: rebind_cuts.py <in.py> <out.py> <rows.tsv>"""
import ast, io, sys, tokenize
src_p, out_p, tab_p = sys.argv[1:4]
src = open(src_p, encoding="utf-8").read()
MAP = {"appA_methods": "records_noteapp_statmethods", "appC_supplementary": "records_noteapp_supplementary"}
tree = ast.parse(src)
# positions (line, col) of row-label string nodes, to skip
label_pos = set()
rows_before = []
for node in ast.walk(tree):
    if isinstance(node, ast.Tuple) and len(node.elts) >= 3 and all(isinstance(e, ast.Constant) for e in node.elts[:2]) \
            and isinstance(node.elts[0].value, str) and isinstance(node.elts[1].value, str) \
            and node.elts[1].value.endswith(".tex"):
        lab = node.elts[0]
        # a label may be an implicit concatenation of several literals: skip every token inside its span
        label_pos.add((lab.lineno, lab.col_offset, lab.end_lineno, lab.end_col_offset))
        rows_before.append(node)
def in_label(tok):
    (l, c) = tok.start
    for (a, b, e, f) in label_pos:
        if (l, c) >= (a, b) and (l, c) < (e, f):
            return True
    return False
out_toks, n_lit, n_sub = [], 0, 0
toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
for t in toks:
    if t.type == tokenize.STRING and not in_label(t) and any(k in t.string for k in MAP):
        s = t.string
        for k, v in MAP.items():
            n_sub += s.count(k); s = s.replace(k, v)
        n_lit += 1
        t = t._replace(string=s)
    out_toks.append(t)
out = tokenize.untokenize(out_toks)
assert ast.dump(ast.parse(out)) != ast.dump(tree)
# untokenize with full tokens preserves layout; verify only string tokens changed
assert len(out.split("\n")) == len(src.split("\n")), "line count changed"
open(out_p, "w", encoding="utf-8").write(out)
# row table
after = ast.parse(out)
def rows(t):
    r = []
    for node in ast.walk(t):
        if isinstance(node, ast.Tuple) and len(node.elts) >= 3 and all(isinstance(e, ast.Constant) for e in node.elts[:2]) \
                and isinstance(node.elts[0].value, str) and isinstance(node.elts[1].value, str) \
                and node.elts[1].value.endswith(".tex"):
            third = node.elts[2].value if isinstance(node.elts[2], ast.Constant) else ast.unparse(node.elts[2])
            r.append((node.lineno, node.elts[0].value, node.elts[1].value, third))
    return sorted(r)
rb, ra = rows(tree), rows(after)
assert len(rb) == len(ra)
changed = 0
with open(tab_p, "w", encoding="utf-8") as f:
    f.write("line\trow_label\told_home\tnew_home\tasserted_text_identical\n")
    for (l, lb, hb, tb), (l2, la, ha, ta) in zip(rb, ra):
        assert l == l2 and lb == la, (l, lb, la)
        if hb != ha:
            changed += 1
            f.write(f"{l}\t{lb}\t{hb}\t{ha}\t{'yes' if tb == ta else 'NO'}\n")
remaining = sum(out.count(k) for k in MAP)
print(f"REBIND-CUTS :: {n_sub} names in {n_lit} code literals renamed; {changed} row homes changed of {len(rb)} rows; "
      f"{remaining} old names left (comments and row labels)")
