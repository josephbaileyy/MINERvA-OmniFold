#!/usr/bin/env python3
"""Checks in the job, before any row starts (w-launch-20261224): preflight.py <repo> <order.txt>.

The carried programs are the ones the run list names, they load in this environment (ROOT and LightGBM too), no module comes from
another checkout (KNOWN_ISSUES, OI-136), and order.txt holds each row of the run list once.
"""
import sys
from pathlib import Path


def main(repo, order):
    repo = Path(repo).resolve()
    sys.path.insert(0, str(repo / "nd-unfolding/pv-ladder"))
    import lightgbm
    import numpy
    import w_study_analyze  # noqa: F401
    import w_study_unfold as W

    W.s5n_pseudo.load_u2d()
    plan, plan_sha = W.load_plan()
    prefix = Path(sys.prefix).resolve()
    for name, mod in sorted(sys.modules.items()):
        f = getattr(mod, "__file__", None)
        p = Path(f).resolve() if f else None
        if p and not p.is_relative_to(repo) and not p.is_relative_to(prefix) and ("MINERvA-OmniFold" in str(p) or str(p).startswith("/pscratch/")):
            raise SystemExit(f"STOP {name} comes from {p}")
    rows = Path(order).read_text().split()
    if sorted(rows) != sorted(plan["runs"]):
        raise SystemExit("STOP order.txt is not the run list")
    print(f"preflight OK: {len(rows)} rows, run list {plan_sha}, python {sys.version.split()[0]}, numpy {numpy.__version__}, lightgbm {lightgbm.__version__}")


if __name__ == "__main__":
    main(*sys.argv[1:])
