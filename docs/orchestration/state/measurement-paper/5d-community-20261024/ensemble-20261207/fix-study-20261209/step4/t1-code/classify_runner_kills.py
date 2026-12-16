#!/usr/bin/env python3
"""Kill reasons for fs4_t1_runner_mutation's mutants (ops slot-2 request, 2026-12-14).

Re-applies each mutation exactly as fs4_t1_runner_mutation.main's one() does (the anchor must occur once, a fresh
M0.mirror per mutant, run_suite on the named test), and prints per mutant:
  label | named test | verdict | kind | reason
verdict: KILLED (the named test is in M0.failing), SURVIVED, or NOT-APPLIED (anchor count != 1).
kind: FAIL (an assertion) or ERROR (an exception) for the named test's own block; HARNESS if the output shows a
barrier STOP ("node steps started within"), a TimeoutExpired / "timed out", or a setUpClass error.
A kill whose kind is HARNESS is not counted as killed (ops: re-run it on its own).

    classify_runner_kills.py <worktree> [--only SUBSTRING]
"""
import argparse
import re
import sys
import tempfile
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("worktree", type=Path)
ap.add_argument("--only", default=None)
a = ap.parse_args()
sys.path.insert(0, str(a.worktree / "nd-unfolding" / "tests"))
import fs4_t1_runner_mutation as R  # noqa: E402

M0, ND = R.M0, R.ND
assert ND.resolve() == (a.worktree / "nd-unfolding").resolve(), (ND, a.worktree)
HARNESS = re.compile(r"node steps started within|TimeoutExpired|timed out|ERROR: setUpClass|ERROR: tearDownClass")


def block(out: str, test: str) -> str:
    """The named test's FAIL/ERROR block (from its header to the next ===== separator)."""
    m = re.search(rf"^(FAIL|ERROR): {re.escape(test)} .*?(?=^={10,}|^-{10,}\nRan |\Z)", out, re.M | re.S)
    return m.group(0) if m else ""


todo = [m for m in R.MUTATIONS if not a.only or a.only in m[0]]
counts = {}
for label, fname, old, new, test in todo:
    src = (ND / fname).read_text()
    if src.count(old) != 1:
        verdict, kind, reason = "NOT-APPLIED", "-", f"anchor occurs {src.count(old)} times"
    else:
        with tempfile.TemporaryDirectory() as d:
            nd = M0.mirror(Path(d))
            (nd / fname).write_text(src.replace(old, new))
            try:
                _, out = R.run_suite(nd, test)
            except Exception as exc:  # the runner's own 1800 s timeout
                out = f"HARNESS-EXC {type(exc).__name__}: {exc}"
        fails = M0.failing(out)
        b = block(out, test)
        if HARNESS.search(out):
            kind = "HARNESS"
        elif b:
            kind = b.split(":", 1)[0]
        else:
            kind = "-"
        verdict = "KILLED" if test in fails else "SURVIVED"
        lines = [l.strip() for l in b.splitlines() if l.strip()]
        exc_line = next((l for l in reversed(lines) if re.match(r"^\w+(Error|Exception|Expired)\b", l)), "")
        h = HARNESS.search(out)
        reason = (f"harness: {h.group(0)!r}; " if h else "") + exc_line[:220]
    counts[(verdict, kind)] = counts.get((verdict, kind), 0) + 1
    print(f"{verdict:11s} | {kind:7s} | {label} | {test} | {reason}", flush=True)
print("CLASSIFY ::", ", ".join(f"{v}/{k}={n}" for (v, k), n in sorted(counts.items())), f"({len(todo)} mutations)")
bad = sum(n for (v, k), n in counts.items() if v != "KILLED" or k not in ("FAIL", "ERROR"))
print("CLASSIFY ::", "ALL KILLED BY THEIR OWN TEST'S ASSERTION OR EXCEPTION" if bad == 0 else f"{bad} NOT CLEANLY KILLED")
sys.exit(0 if bad == 0 else 1)
