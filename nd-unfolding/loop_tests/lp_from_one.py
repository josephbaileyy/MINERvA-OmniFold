#!/usr/bin/env python3
"""``lp_probe.py`` or ``lp_read.py`` of a deploy, unchanged, with another limit in one check (the record of 28 December 2026 in the
README.md beside the declaration).

    lp_from_one.py DEPLOY <lp_probe.py's arguments>
    lp_from_one.py DEPLOY read <lp_read.py's arguments>

THE CHECK. In a run with true weights at the unchanged simulation, whose last fit uses trees, every weight is 1 and there is nothing
to learn. In every round the last fit's answer must then be 1 for every event. ``lp_probe.FROM_ONE`` is the largest distance allowed.
It was 1e-12, which is less than LightGBM's own rounding on this many events; here it is 1e-6. Nothing else changes: not the fits,
not the trees and leaves allowed, not when the check applies.

WHAT A RUN ADDS. It prints the distance of each round before the check decides, so a refused run shows it too. Its product's block
``lp`` names this limit, the old one and this file's sha256; the distances are in ``evidence`` as before.

It is sent along with the job script, because the deploy's code is named in the finished products and in the queue.
CANNOT AUTHORIZE: a run, another limit, or the same limit in any other check.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

WAS, LIMIT = 1e-12, 1e-6


def install(L, running: bool) -> None:
    """The new limit in ``L`` (the deploy's lp_probe); for a run also the printed line and the product's entry."""
    if L.FROM_ONE != WAS:
        raise L.Refused(f"lp_probe.py's limit is {L.FROM_ONE}, not {WAS}")
    L.FROM_ONE = LIMIT
    if not running:
        return
    check, block = L.settings_problem, L.block
    entry = {"limit": LIMIT, "was": WAS, "lp_from_one_sha256": hashlib.sha256(Path(__file__).resolve().read_bytes()).hexdigest()}

    def settings_problem(meta, t):
        off = (meta["lp"]["evidence"] or {}).get("last_from_one")
        if off:
            print("[lp] from one: " + json.dumps({"task": t.tid, "limit": LIMIT, "rounds": off}), flush=True)
        return check(meta, t)
    L.settings_problem, L.block = settings_problem, lambda t, evidence, more: block(t, evidence, {**more, "from_one": entry})


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) < 2 or not Path(argv[0]).is_absolute():
        print("usage: lp_from_one.py DEPLOY <lp_probe.py's arguments> | DEPLOY read <lp_read.py's arguments>", file=sys.stderr)
        return 2
    deploy, rest = Path(argv[0]), argv[1:]
    sys.path.insert(0, str(deploy / "nd-unfolding" / "loop_tests"))
    import lp_probe as L
    if L.HERE != (deploy / "nd-unfolding" / "loop_tests").resolve():
        print(f"refusing: lp_probe.py came from {L.HERE}", file=sys.stderr)
        return 2
    try:
        install(L, rest[0] == "run")
    except L.Refused as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2
    if rest[0] == "read":
        import lp_read
        return lp_read.main(rest[1:])
    return L.main(rest)


if __name__ == "__main__":
    sys.exit(main())
