#!/usr/bin/env python3
"""Tabulate every validator's tolerances and flag functions that MIX absolute and relative units.

THE HEURISTIC THIS MECHANISES. Read a validator's checks against each other before reading any of them
against the physics. Three times in two days a guard was written in different units from its neighbours,
and twice the correct scale was two lines away:

  BEN-044  `combine_cstat_bkgsub_100rep.compute_cstat` -- symmetry `> 1e-30` ABSOLUTE beside a PSD check
           written relative, on a matrix whose entries are ~1e-79.
  BEN-070  `p4_lib` covariance validator -- symmetry `/max(1e-300, max|C|)` and PSD `-ratio*abs(ev[-1])`
           both RELATIVE, then the diagonal `>= -1e-30` ABSOLUTE.
  OI-12    `p4_validate_active_lateral_fps.mat_gates` -- asymmetry and PSD relative, the diagonal `>= -1e-30`
           absolute, in one function, with the eigenvalues already in scope. Repaired 2026-10-29.

The inconsistency is far easier to see than either check's correctness, which is what makes it a
mechanisable review rule rather than a judgement call.

CLASSIFICATION, done on the AST rather than by regex, because `-1e-9 * max(eig, 1.0)` and
`abs(a-b)/total < 1e-9` are the same characters in different shapes and regexes get this wrong. For each
comparison against a numeric tolerance:

  RELATIVE  the tolerance is multiplied/divided by a scale (`1e-12 * abs(ev[-1])`), OR the compared
            quantity is itself a quotient (`max|C-C^T| / denom < tol`), OR the compared name/call
            announces a ratio (`rel_asymmetry`, `_relmax(...)`, `..._over_gap`).
  ABSOLUTE  a bare literal compared against a raw quantity.
  FLOOR     the literal is an argument of `max()`/`min()` beside another expression -- a div-by-zero
            guard like `max(1e-300, max|C|)`, not a tolerance. Counted as neither.

TOLERANCE CUT: 0 < |literal| <= 1e-2. This keeps real tolerances (1e-30, 1e-12, 5e-4) and excludes physics
BARS (recovery >= 0.80, floor/gap <= 0.10, residual/gap <= 0.20), which are absolute *by specification*
and would otherwise flag every criterion function spuriously. An exact zero (`delta >= 0.0`) is excluded too:
a zero threshold has no units (`x >= 0` and `x / scale >= 0` are the same check), so it can never mix units, and
counting it would make every non-negativity check an ABSOLUTE row beside every relative tolerance. The cut is
stated because it is the one judgement in the tool.

SCOPE: a function's rows are the comparisons in its own body. A nested `def` is judged as its own function
and does not count toward the enclosing one (its decorators and default values do, being evaluated there).
Lambdas and class bodies have no row set of their own, so their comparisons stay with the enclosing function.

POWER: the sweep must flag a known instance before it prints. Until OI-12 that was the live
`p4_validate_active_lateral_fps.mat_gates`. Its repair made the control fail, as designed. The control is now
`nd-unfolding/tests/fixtures/units_auditor_control/mat_gates_pre_oi12.py`, the pre-repair function frozen verbatim.
The sweep has to discover it by its own walk, so a walk that skips the tree still fails.
"""
import argparse
import ast
import os

TOL_CUT = 1e-2
REL_NAME_HINTS = ("rel", "ratio", "frac", "_over_", "relmax", "relerr", "pct", "percent")


def _num(node):
    """Return the float value if `node` is a numeric literal or a negated one, else None."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
            and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        v = _num(node.operand)
        return None if v is None else -v
    return None


def _names_in(node):
    out = []
    for n in ast.walk(node):
        if isinstance(n, ast.Name):
            out.append(n.id)
        elif isinstance(n, ast.Attribute):
            out.append(n.attr)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str):
            out.append(n.value)
    return [s.lower() for s in out]


def _announces_ratio(node):
    return any(h in s for s in _names_in(node) for h in REL_NAME_HINTS)


def _has_division(node):
    return any(isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div) for n in ast.walk(node))


def _is_floor_literal(parents, node):
    """True if this literal sits inside max()/min() alongside another argument."""
    p = parents.get(id(node))
    while p is not None:
        if isinstance(p, ast.Call) and isinstance(p.func, ast.Name) \
                and p.func.id in ("max", "min") and len(p.args) >= 2:
            return True
        if isinstance(p, ast.Compare):
            return False
        p = parents.get(id(p))
    return False


def _scaled(parents, node):
    """True if the literal is multiplied or divided by something (i.e. a relative tolerance)."""
    p = parents.get(id(node))
    while p is not None and not isinstance(p, ast.Compare):
        if isinstance(p, ast.BinOp) and isinstance(p.op, (ast.Mult, ast.Div)):
            other = p.right if p.left is node or _contains(p.left, node) else p.left
            if _num(other) is None:          # scaled by an expression, not by another literal
                return True
        node = p
        p = parents.get(id(p))
    return False


def _contains(hay, needle):
    return any(n is needle for n in ast.walk(hay))


def _own_scope(fn):
    """Yield the nodes of `fn` like ast.walk, but not the bodies of nested defs (judged on their own)."""
    todo = [fn]
    while todo:
        node = todo.pop()
        yield node
        if node is not fn and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            todo.extend(node.decorator_list)
            todo.extend(d for d in node.args.defaults + node.args.kw_defaults if d is not None)
            continue
        todo.extend(ast.iter_child_nodes(node))


def classify_function(fn, src_lines, parents):
    """Return list of dicts, one per tolerance comparison in `fn`'s own scope (see SCOPE)."""
    rows = []
    for cmp_node in sorted((n for n in _own_scope(fn) if isinstance(n, ast.Compare)),
                           key=lambda n: (n.lineno, n.col_offset)):
        operands = [cmp_node.left] + list(cmp_node.comparators)
        lits = [(o, _num(o)) for o in operands]
        lits = [(o, v) for o, v in lits if v is not None and v != 0.0 and abs(v) <= TOL_CUT]
        # a literal may also be nested, e.g. `ev[0] >= -1e-12 * abs(ev[-1])`
        if not lits:
            for o in operands:
                for n in ast.walk(o):
                    v = _num(n)
                    if v is not None and v != 0.0 and abs(v) <= TOL_CUT:
                        lits.append((n, v))
                        break
        if not lits:
            continue
        lit_node, tol = lits[0]
        if _is_floor_literal(parents, lit_node):
            kind = "FLOOR"
        elif _scaled(parents, lit_node):
            kind = "RELATIVE"
        else:
            other = [o for o in operands if not _contains(o, lit_node)]
            if any(_has_division(o) or _announces_ratio(o) for o in other):
                kind = "RELATIVE"
            else:
                kind = "ABSOLUTE"
        ln = cmp_node.lineno
        rows.append({"line": ln, "tol": tol, "kind": kind,
                     "src": src_lines[ln - 1].strip()[:130] if ln - 1 < len(src_lines) else ""})
    return rows


def sweep_file(path, rel):
    try:
        src = open(path, encoding="utf-8", errors="replace").read()
        tree = ast.parse(src)
    except (OSError, SyntaxError):
        return []
    lines = src.split("\n")
    parents = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[id(child)] = node
    out = []
    for fn in [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]:
        rows = classify_function(fn, lines, parents)
        kinds = {r["kind"] for r in rows}
        if "ABSOLUTE" in kinds and "RELATIVE" in kinds:
            out.append({"file": rel, "func": fn.name, "lineno": fn.lineno, "rows": rows})
    return out


def sweep(root):
    skip = {".git", "__pycache__", "worktrees", "node_modules", ".pytest_cache"}
    hits, n_files = [], 0
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip]
        for fn in filenames:
            if not fn.endswith(".py") or fn == os.path.basename(__file__):
                continue
            p = os.path.join(dirpath, fn)
            if os.path.islink(p):
                continue
            rel = os.path.relpath(p, root)
            if rel.split(os.sep)[0] == "orchestration":
                continue
            n_files += 1
            hits.extend(sweep_file(p, rel))
    return hits, n_files


KNOWN_LIVE = (os.path.join("nd-unfolding", "tests", "fixtures", "units_auditor_control", "mat_gates_pre_oi12.py"),
              "mat_gates")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    _here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(_here)))
    ap.add_argument("--min-files", type=int, default=200)
    ap.add_argument("--markdown", action="store_true", help="emit the table as markdown")
    a = ap.parse_args()

    hits, n_files = sweep(a.root)
    if n_files < a.min_files:
        raise SystemExit(f"[units] visited only {n_files} .py files under {a.root} (floor "
                         f"{a.min_files}); a sweep that matches nothing reports success, so this fails "
                         f"closed rather than printing a clean table.")

    # POWER: the frozen control must be found, or the walk or the classifier has regressed.
    found_live = any(h["file"] == KNOWN_LIVE[0] and h["func"] == KNOWN_LIVE[1] for h in hits)
    print(f"POWER (positive control {KNOWN_LIVE[0]}:{KNOWN_LIVE[1]}): "
          f"{'FOUND' if found_live else '*** NOT FOUND ***'}")
    if not found_live:
        print("  -> the frozen control was moved or edited, or the walk or classifier has regressed. "
              "Refusing to present the table until resolved.")
        raise SystemExit(3)
    print()

    hits.sort(key=lambda h: (h["file"], h["lineno"]))
    if a.markdown:
        print("| file | function | absolute checks | relative checks | floors |")
        print("|---|---|---|---|---|")
        for h in hits:
            ab = [r for r in h["rows"] if r["kind"] == "ABSOLUTE"]
            re_ = [r for r in h["rows"] if r["kind"] == "RELATIVE"]
            fl = [r for r in h["rows"] if r["kind"] == "FLOOR"]
            f_ab = "; ".join(f"L{r['line']} `{r['tol']:g}`" for r in ab)
            f_re = "; ".join(f"L{r['line']} `{r['tol']:g}`" for r in re_)
            print(f"| `{h['file']}` | `{h['func']}` | {f_ab} | {f_re} | {len(fl)} |")
    else:
        print(f"=== {len(hits)} function(s) MIX absolute and relative tolerances "
              f"({n_files} .py files) ===")
        for h in hits:
            print(f"\n{h['file']}:{h['lineno']}  {h['func']}()")
            for r in sorted(h["rows"], key=lambda r: r["line"]):
                print(f"  L{r['line']:<5} {r['kind']:<9} tol={r['tol']:<10g} {r['src']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
