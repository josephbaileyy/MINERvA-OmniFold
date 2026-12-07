#!/usr/bin/env python3
"""Re-bind check_sec4_receipts.py's file-name literals after the body restructure (PR #2, DECISION-20261207).

Usage: rebind_sec4.py BASE CHECKER NOTE_DIR PLAN_TSV [OUT]

For every string literal in CHECKER that is exactly one of the removed body files (sec2_method.tex, ...), find the
row's anchors and move the literal to the new file that holds them. The refusal rule (director-note, 2026-12-07):
an anchor counts only if it occurs exactly once in the old file at BASE (comments stripped, whitespace collapsed,
as check_sec4's text() does) and exactly once in exactly one new file, zero times in the other three. The search
climbs from the literal through its enclosing expressions and stops at the first level with an anchor. At the
row-tuple level (a tuple inside a list or set) or at a statement it widens no further, except to its enclosing
function when every removed-file literal in that function is this same name. A level with valid anchors pointing
at two files, or with an anchor that is once in the old file but not once in exactly one new file, is REFUSED.
A literal with no anchor at any level is REFUSED. Refused literals are left unchanged for a hand edit.
Names that refer to module-level string constants are resolved. A candidate string is tried both as a literal and
(if it compiles) as a regular expression, since CHECKS rows hold patterns.

PLAN_TSV gets one row per literal. With OUT, CHECKER is copied to OUT with only the resolved literals rewritten;
CHECKER itself is never written.
"""
import ast
import re
import subprocess
import sys
from pathlib import Path

OLD = ("sec2_method.tex", "sec3_twod.tex", "sec4_higherdim.tex", "sec5_multidim.tex", "appB_negweight.tex",
       "part5_validation.tex")
NEW = ("sec2_datasets.tex", "sec3_strategy.tex", "sec4_closure.tex", "sec5_xsec.tex")
MIN_LEN = 12


def stripped(src: str) -> str:  # check_sec4's _stripped(), verbatim
    return re.sub(r"\s+", " ", re.sub(r"(?<!\\)%[^\n]*", "", src))


def count(cand: str, t: str) -> int:
    n = t.count(cand)
    if n:
        return n
    if not any(c in cand for c in "\\()[]{}+*?|^$"):
        return 0
    try:
        return len(re.findall(cand, t))
    except re.error:
        return 0


def main() -> int:
    base, checker, note, plan = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4])
    out = Path(sys.argv[5]) if len(sys.argv) > 5 else None
    old = {}
    for f in OLD:
        r = subprocess.run(["git", "-C", str(note), "show", f"{base}:./{f}"], capture_output=True, text=True)
        if r.returncode:
            print(f"REFUSE: cannot read {f} at {base}: {r.stderr.strip()}")
            return 2
        old[f] = stripped(r.stdout)
    new = {f: stripped((note / f).read_text()) for f in NEW}
    src = checker.read_text()
    tree = ast.parse(src)
    parent = {}
    for n in ast.walk(tree):
        for c in ast.iter_child_nodes(n):
            parent[c] = n
    consts, tables = {}, {}
    for st in tree.body:
        if isinstance(st, (ast.Assign, ast.AnnAssign)) and st.value is not None:
            for tg in (st.targets if isinstance(st, ast.Assign) else [st.target]):
                if isinstance(tg, ast.Name):
                    tables[tg.id] = st.value
                    if isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
                        consts[tg.id] = st.value.value

    def strings(node, seen=None):
        """String constants in node, and in the module-level values of the names it uses (recursively, once each)."""
        seen = set() if seen is None else seen
        for n in ast.walk(node):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value not in OLD and len(n.value) >= MIN_LEN:
                yield n.value
            elif isinstance(n, ast.Name) and n.id in tables and n.id not in seen:
                seen.add(n.id)
                yield from strings(tables[n.id], seen)

    def level_nodes(child, anc):
        if isinstance(anc, ast.Dict):
            for k, v in zip(anc.keys, anc.values):
                if child is k or child is v:
                    return [x for x in (k, v) if x is not None]
        return [anc]

    def judge(name, nodes):
        valid, bad = {}, []
        for nd in nodes:
            for cand in strings(nd):
                if count(cand, old[name]) != 1:
                    continue
                hits = {f: count(cand, new[f]) for f in NEW}
                where = [f for f, k in hits.items() if k]
                if len(where) == 1 and hits[where[0]] == 1:
                    valid[cand] = where[0]
                else:
                    bad.append((cand, hits))
        return valid, bad

    def fn_of(n):
        while n in parent:
            n = parent[n]
            if isinstance(n, (ast.FunctionDef, ast.Lambda)) and not isinstance(n, ast.Lambda):
                return n
        return None

    rows, edits = [], []
    lines = src.splitlines(keepends=True)
    # Local aliases: `s2, s3, aD = "sec2_method.tex", "sec3_twod.tex", "appD_reproducibility.tex"` inside a function.
    # Each later use of an alias of a removed file is a site of its own, rewritten to the new file's quoted literal.
    alias_defs, alias_def_consts, sites = {}, set(), []
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        amap = {}
        for st in ast.walk(fn):
            if isinstance(st, ast.Assign) and len(st.targets) == 1:
                tg, val = st.targets[0], st.value
                pairs = (list(zip(tg.elts, val.elts)) if isinstance(tg, ast.Tuple) and isinstance(val, ast.Tuple)
                         and len(tg.elts) == len(val.elts) else [(tg, val)])
                if any(isinstance(t, ast.Name) and isinstance(v, ast.Constant) and v.value in OLD for t, v in pairs):
                    if not all(isinstance(t, ast.Name) and isinstance(v, ast.Constant) for t, v in pairs):
                        continue
                    alias_defs[st] = (fn, pairs)
                    for t, v in pairs:
                        if v.value in OLD:
                            amap[t.id] = v.value
                            alias_def_consts.add(v)
        for x in ast.walk(fn):
            if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and x.id in amap:
                sites.append((x, amap[x.id], "alias"))
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in OLD and n not in alias_def_consts:
            sites.append((n, n.value, "literal"))
    resolved_alias, refused_alias = set(), set()
    for n, name, kind in sites:
        child, anc, verdict = n, parent.get(n), None
        levels = 0
        while anc is not None and verdict is None:
            levels += 1
            valid, bad = judge(name, level_nodes(child, anc))
            files = set(valid.values())
            if bad:
                verdict = ("REFUSE", f"level {levels} {type(anc).__name__}: anchor(s) not once in exactly one new "
                           f"file: {[(c[:60], h) for c, h in bad[:3]]}", "")
            elif len(files) > 1:
                verdict = ("REFUSE", f"level {levels} {type(anc).__name__}: anchors point at {sorted(files)}", "")
            elif files:
                f = files.pop()
                verdict = (f, f"level {levels} {type(anc).__name__}: {len(valid)} anchor(s)",
                           " || ".join(c[:70] for c in list(valid)[:2]))
            elif (isinstance(anc, ast.Tuple) and isinstance(parent.get(anc), (ast.List, ast.Set))) or isinstance(anc, ast.stmt):
                fn = fn_of(anc)
                lits = {x.value for x in ast.walk(fn) if isinstance(x, ast.Constant) and x.value in OLD} if fn else set()
                if fn is not None and lits == {name}:
                    valid, bad = judge(name, [fn])
                    files = set(valid.values())
                    if not bad and len(files) == 1:
                        f = files.pop()
                        verdict = (f, f"function {fn.name}: {len(valid)} anchor(s)",
                                   " || ".join(c[:70] for c in list(valid)[:2]))
                    else:
                        verdict = ("REFUSE", f"function {fn.name}: files {sorted(files)}, bad {len(bad)}", "")
                else:
                    verdict = ("REFUSE", f"no anchor up to {type(anc).__name__} (line {anc.lineno})", "")
            child, anc = anc, parent.get(anc)
        if verdict is None:
            verdict = ("REFUSE", "no anchor at module level", "")
        rows.append((n.lineno, n.col_offset, name if kind == "literal" else f"{name} (alias {n.id})", *verdict))
        key = (fn_of(n), n.id) if kind == "alias" else None
        if verdict[0] == "REFUSE":
            if key:
                refused_alias.add(key)
            continue
        line = lines[n.lineno - 1]
        seg = line.encode()[n.col_offset:n.end_col_offset].decode()  # ast offsets are UTF-8 bytes
        want = (n.id,) if kind == "alias" else (f'"{name}"', f"'{name}'")
        if n.lineno != n.end_lineno or seg not in want:
            rows[-1] = (*rows[-1][:3], "REFUSE", f"not a plain one-line token: {seg!r}", "")
            if key:
                refused_alias.add(key)
            continue
        q = seg[0] if kind == "literal" else '"'
        edits.append((n.lineno, n.col_offset, n.end_col_offset, q + verdict[0] + q))
        if key:
            resolved_alias.add(key)
    # An alias definition drops the removed-file aliases whose every use was rewritten; refused uses keep theirs.
    for st, (fn, pairs) in alias_defs.items():
        keep = [(t, v) for t, v in pairs if v.value not in OLD or (fn, t.id) in refused_alias]
        if len(keep) == len(pairs):
            continue
        if st.lineno != st.end_lineno:
            rows.append((st.lineno, st.col_offset, "alias definition", "REFUSE", "multi-line alias definition", ""))
            continue
        line = lines[st.lineno - 1]
        indent = line[:len(line) - len(line.lstrip())]
        q = lambda v: '"' + v.value + '"'
        new_line = (indent + ", ".join(t.id for t, _ in keep) + " = " + ", ".join(q(v) for _, v in keep) + "\n") if keep else ""
        edits.append((st.lineno, 0, len(line.encode()), new_line))
        rows.append((st.lineno, st.col_offset, "alias definition", "rewritten",
                     f"kept {[t.id for t, _ in keep]}", ""))
    rows.sort()
    with plan.open("w") as fh:
        fh.write("line\tcol\told\tnew\twhy\tanchors\n")
        for r in rows:
            fh.write("\t".join(str(x) for x in r) + "\n")
    lit = [r for r in rows if r[2] != "alias definition"]
    res = sum(1 for r in lit if r[3] != "REFUSE")
    print(f"{len(lit)} sites ({sum(1 for r in lit if 'alias' in r[2])} alias uses): {res} resolved, "
          f"{len(lit) - res} refused; {sum(1 for r in rows if r[2] == 'alias definition')} alias definition(s) touched")
    if out:
        for ln, a, b, rep in sorted(edits, reverse=True):
            s = lines[ln - 1].encode()
            lines[ln - 1] = (s[:a] + rep.encode() + s[b:]).decode()
        out.write_text("".join(lines))
        print(f"wrote {out} with {len(edits)} literal(s) rewritten")
    return 0


if __name__ == "__main__":
    sys.exit(main())
