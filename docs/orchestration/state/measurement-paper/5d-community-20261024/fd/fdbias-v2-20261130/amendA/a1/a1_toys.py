#!/usr/bin/env python3
"""FDBIAS Amendment A, A1: the toy driver (DRAFT, IN PROGRESS; NOT BOUND). Design: A1-DESIGN-DRAFT-20261206.md (accepted by
the director 2026-12-06).

This file holds A1's truth list, its seed ledger (rev 2 §9) and its truth dispatch. The toy item and the capture
follow in later commits.
- TRUTHS: the 11 build truths in §2's listing (the director's answer 1), k = 1..11.
- REPLAY: LL5D's g18 and ar23, used only by C-REPLAY, with LL5D's own seeds and ll5d.truths_r.
- seed(truth, t, n) = 4,800,000 + 1,000·k + t (§9), the same seed in both readings. ledger_check() refuses a duplicate
  and any overlap with another §9 range.
- r_k: inside fdbias_core.adapted(), as Session.truth_weight(truth, inputs). The adapters are (i) W1 and
  stage0c_gibuu, (ii) the five A7 truths, and (iii) closure_nuwro, bound 2026-12-05 (adapter_iii.py 76d9e8c1 at M
  d96ebd6a). nominal, W2 and W3 are native. Nothing the core imports is edited.
"""
from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
ADAPTERS_DIR = HERE.parent / "adapters"

TRUTHS = ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv",      # GENIE
          "W1", "W3", "A7_nuwro", "closure_nuwro",                         # NuWro
          "stage0c_gibuu", "A7_gibuu")                                     # GiBUU
REPLAY = ("g18", "ar23")
FAMILY = {"nominal": "GENIE", "A7_mnvtune": "GENIE", "W2": "GENIE", "A7_genie_mec": "GENIE", "A7_genie_cv": "GENIE",
          "W1": "NuWro", "W3": "NuWro", "A7_nuwro": "NuWro", "closure_nuwro": "NuWro",
          "stage0c_gibuu": "GiBUU", "A7_gibuu": "GiBUU"}
ADAPTER_OF = {"W1": "I", "stage0c_gibuu": "I", "A7_mnvtune": "II", "A7_genie_cv": "II", "A7_genie_mec": "II",
              "A7_nuwro": "II", "A7_gibuu": "II", "closure_nuwro": "III"}
NATIVE = ("nominal", "W2", "W3")
FINE = ("A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu")     # fine ratios: their rho npz are on pscratch

SEED_BASE = 4_800_000
BLOCK = 1_000
# every other bound range of rev 2 §9 (inclusive). V3-CAL's 4,815,000 + i has no bound upper end, so A1 treats
# everything from 4,815,000 below the V3 reserve as V3-CAL's.
OTHER_RANGES = (
    ("LL5D G18", 4_751_000, 4_759_999),
    ("LL5D AR23", 4_761_000, 4_769_999),
    ("LL5D 4,770,100-4,770,600", 4_770_100, 4_770_600),
    ("pilot", 4_812_000, 4_812_099),
    ("A2", 4_813_000, 4_813_999),
    ("A0-N paired draw", 4_814_000, 4_814_099),
    ("V3-CAL (4,815,000 + i)", 4_815_000, 4_899_999),
    ("V3 reserve", 4_900_000, 4_999_999),
)


class Refusal(Exception):
    pass


def k_of(truth: str) -> int:
    if truth not in TRUTHS:
        raise Refusal(f"{truth!r} is not one of the 11 build truths")
    return TRUTHS.index(truth) + 1


def seed(truth: str, t: int, n: int) -> int:
    """§9: 4,800,000 + 1,000·k + t, for t = 0..n-1, with n <= 1,000 (one block per truth)."""
    if not (isinstance(n, int) and 1 <= n <= BLOCK and isinstance(t, int) and 0 <= t < n):
        raise Refusal(f"t={t!r}, n={n!r}: need 0 <= t < n <= {BLOCK}")
    return SEED_BASE + BLOCK * k_of(truth) + t


def ledger(n: int, truths=TRUTHS) -> list[tuple[str, int, int, int]]:
    """Rows (truth, k, t, seed) for t = 0..n-1, in §2's order."""
    return [(tr, k_of(tr), t, seed(tr, t, n)) for tr in truths for t in range(n)]


def ledger_check(rows, extra_occupied=()) -> dict:
    """Refuses a duplicate seed, a seed in any other §9 range, a seed in `extra_occupied` (for example, the seeds in
    LL5D's committed calibration receipts, which A3's package supplies), or a row whose seed is not its formula's."""
    seen = {}
    for tr, k, t, s in rows:
        if k != k_of(tr) or s != SEED_BASE + BLOCK * k + t:
            raise Refusal(f"row {(tr, k, t, s)} is not §9's formula")
        if s in seen:
            raise Refusal(f"seed {s} is used twice: {seen[s]} and {(tr, t)}")
        seen[s] = (tr, t)
        for name, lo, hi in OTHER_RANGES:
            if lo <= s <= hi:
                raise Refusal(f"seed {s} ({tr}, t={t}) lies in {name} {lo}-{hi}")
    clash = sorted(set(seen) & set(int(x) for x in extra_occupied))
    if clash:
        raise Refusal(f"seeds already occupied: {clash[:5]}")
    return {"rows": len(seen), "min": min(seen), "max": max(seen), "ranges_checked": len(OTHER_RANGES),
            "extra_checked": len(set(extra_occupied))}


def _core():
    """The bound adapter core and its three adapters, imported as modules from the core's own directory (the core
    refuses any other module object)."""
    if str(ADAPTERS_DIR) not in sys.path:
        sys.path.insert(0, str(ADAPTERS_DIR))
    import adapter_i
    import adapter_ii
    import adapter_iii
    import fdbias_core
    return fdbias_core, {"I": adapter_i, "II": adapter_ii, "III": adapter_iii}


def adapters_for(truth: str) -> tuple:
    """The adapter modules a truth needs: () for a native truth, else exactly its own."""
    k_of(truth)
    core, mods = _core()
    return () if truth in NATIVE else (mods[ADAPTER_OF[truth]],)


@contextmanager
def truth_session(truth: str, external_npz: str | None = None):
    """One truth's checked scope: open_bound reads its pinned ratio at HEAD, and adapted() yields a Session whose
    truth_weight(truth, inputs) is r_k. A real fine ratio needs external_npz="A0-N" (its rho npz is read on pscratch,
    outside readset). One truth per process: the scope is single-threaded and process-global."""
    core, _ = _core()
    ads = adapters_for(truth)
    if truth in FINE and external_npz != "A0-N":
        raise Refusal(f"{truth} is a fine ratio: its rho npz is on pscratch; pass external_npz='A0-N' on NERSC")
    bound = core.open_bound([truth], ads)
    with core.adapted(bound, ads, external_npz=external_npz) as session:
        yield session, bound


def r_for(session, truth: str, inputs: dict):
    """r_k = Session.truth_weight(truth, inputs): s5n_pseudo.truth_weight(*fd_1b_toys.truth_model(truth), inputs, ratio)
    with the ratio taken from the sealed snapshot, never from the caller."""
    import numpy as np
    r = np.asarray(session.truth_weight(truth, inputs), float)
    n = inputs["MCgen"].shape[0]
    if r.shape != (n,) or not np.all(np.isfinite(r)):
        raise Refusal(f"{truth}: r has shape {r.shape} or is not finite")
    return r
