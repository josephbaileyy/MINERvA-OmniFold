#!/usr/bin/env python3
"""One side of the statistical resampling alone: ``s5n_pseudo.bootstrap_replica`` with only the named streams varied.

    rep = part_replica(exp, b, ("simulation", "background"))      # any of "data", "simulation", "background", at least one

  "data":        the observed counts            (stream b)
  "simulation":  the unfolding half's weights   (stream b + 10,000,000)
  "background":  the background template         (stream b + 20,000,000)

bootstrap_replica runs first, with all its streams. Then every stream that isn't named gets the experiment's own arrays back. So a named stream has
exactly the numbers that it has in the joint replica b, and all three together are the joint replica. The completeness keeps the un-resampled truth
weights in every case (KNOWN_ISSUES 113).

"Data only" can mean the data alone or the data with the background template. A product must therefore record ``names(vary)``, not such a word.

It needs only s5n_pseudo.py, in this folder or the one above. It also works with that file at 1a08792570e688c0ff428a5d0c57848559b49531.
CANNOT AUTHORIZE: a job, or a statement about the cause of a spread."""
from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(p) for p in (_HERE, _HERE.parent) if (p / "s5n_pseudo.py").is_file() and str(p) not in sys.path]
import s5n_pseudo  # noqa: E402

KEYS = {"data": ("obs_counts",), "simulation": ("w_truth", "w_reco"), "background": ("tmpl_w",)}
CHANGED = {k for keys in KEYS.values() for k in keys} | {s5n_pseudo.s5c_unfold.COMP_KEY}
_joint = s5n_pseudo.bootstrap_replica     # kept here, so that this function may take its place in s5n_pseudo


def names(vary) -> list[str]:
    """The varied streams in a fixed order, for the record. Refuses an unknown, repeated or missing name, and a bare string."""
    if isinstance(vary, str):
        raise ValueError(f"the streams must be a list of names, not the word {vary!r}")
    vary = list(vary)
    if not vary or len(set(vary)) != len(vary) or not set(vary) <= set(KEYS):
        raise ValueError(f"the streams are {vary}, not one or more of {list(KEYS)}")
    return [k for k in KEYS if k in vary]


def part_replica(exp: dict, b: int, vary) -> dict:
    vary = names(vary)
    rep = _joint(exp, b)
    changed = {k for k in {*rep, *exp} if k not in rep or k not in exp or rep[k] is not exp[k]}
    if changed != CHANGED:
        raise RuntimeError(f"the joint resampling changed {sorted(changed)}, not {sorted(CHANGED)}")
    for stream, keys in KEYS.items():
        if stream not in vary:
            rep.update({k: exp[k] for k in keys})
    return rep
