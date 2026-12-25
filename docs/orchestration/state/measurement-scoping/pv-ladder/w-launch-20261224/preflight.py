#!/usr/bin/env python3
"""Checks in the job, before any row starts (w-launch-20261224): preflight.py <repo> <order.txt>.

The carried programs are the ones the run list names, they load in this environment (ROOT and LightGBM too), no module comes from
another checkout (KNOWN_ISSUES, OI-136), and order.txt holds each row of the run list once.
"""
import os
import sys
from pathlib import Path


def foreign(modules, repo, prefix, own):
    """(the modules from another checkout or elsewhere on scratch, the modules whose file can't be placed), as lines of text.
    Allowed: below repo, below prefix, and own, this file itself, which lies beside repo in the job's folder. Python gives every module
    that it imports from a file an absolute path. Anything else (none, not text, relative) is no such import: a relative path is
    never tried against the current folder, and it is listed, not refused."""
    bad, unplaced = [], []
    for name, mod in sorted(modules.items()):
        try:
            f = getattr(mod, "__file__", None)
        except Exception as exc:                       # an object of ROOT's in sys.modules may answer in its own way
            f = exc
        if f is None:
            continue
        if not isinstance(f, str) or not os.path.isabs(f):
            unplaced.append(f"{name} ({type(f).__name__} {f!r:.80})")
            continue
        p = Path(f).resolve()
        if p == own or p.is_relative_to(repo) or p.is_relative_to(prefix):
            continue
        if "MINERvA-OmniFold" in str(p) or str(p).startswith("/pscratch/"):
            bad.append(f"{name} comes from {p}")
    return bad, unplaced


def main(repo, order):
    repo = Path(repo).resolve()
    sys.path.insert(0, str(repo / "nd-unfolding/pv-ladder"))
    import lightgbm
    import numpy
    import w_study_analyze  # noqa: F401
    import w_study_unfold as W

    W.s5n_pseudo.load_u2d()
    plan, plan_sha = W.load_plan()
    bad, unplaced = foreign(dict(sys.modules), repo, Path(sys.prefix).resolve(), Path(__file__).resolve())
    for line in unplaced:
        print("no full path, not checked:", line)
    if bad:
        raise SystemExit("\n".join("STOP " + line for line in bad))
    rows = Path(order).read_text().split()
    if sorted(rows) != sorted(plan["runs"]):
        raise SystemExit("STOP order.txt is not the run list")
    print(f"preflight OK: {len(rows)} rows, run list {plan_sha}, python {sys.version.split()[0]}, numpy {numpy.__version__}, lightgbm {lightgbm.__version__}")


if __name__ == "__main__":
    main(*sys.argv[1:])
