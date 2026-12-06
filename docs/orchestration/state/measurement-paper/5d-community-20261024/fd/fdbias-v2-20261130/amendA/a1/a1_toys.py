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
A1_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a1"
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


# ------------------------------------------------------------------------------------------------- the toy item


def _nd():
    nd = HERE.parents[len(Path(A1_REL).parts) - 1] / "nd-unfolding"      # the repository root, then nd-unfolding
    if str(nd) not in sys.path:
        sys.path.insert(0, str(nd))
    import fd_1b_mc as mc
    import fd_1b_toys as toys
    import ll5d
    import ll5d_b
    import s1_assemble as sa
    return mc, toys, ll5d, ll5d_b, sa


_PREPARED = []


def prepare() -> None:
    """The LL5D toy path's one-time setup, exactly as ll5d_b.run_unfold does it before any item (ll5d_b.py:296-298):
    clear fd_1b_inv's open log, then s5e_candidate.install(fd_1b_toys.CONFIG), which installs ratio_nd into s5n_pseudo
    (W2 and W3's truth model). Once per process: install wraps s5n_pseudo's functions, so a second call is refused."""
    if _PREPARED:
        raise Refusal("prepare() has already run in this process")
    mc, toys, ll5d, ll5d_b, sa = _nd()
    import fd_1b_inv as inv
    import s5e_candidate
    inv.OPENED.clear()
    s5e_candidate.install(toys.CONFIG)
    _PREPARED.append(toys.CONFIG)


def check_seed(truth: str, s: int) -> None:
    """A replay truth takes only LL5D's declared seeds; a build truth only seeds in its own §9 block."""
    _, _, ll5d, _, _ = _nd()
    if truth in REPLAY:
        if s not in ll5d.TOY_SEEDS[truth]:
            raise Refusal(f"replay {truth}: {s} is not one of LL5D's declared seeds")
        return
    lo = SEED_BASE + BLOCK * k_of(truth)
    if not (isinstance(s, int) and lo <= s < lo + BLOCK):
        raise Refusal(f"{truth}: seed {s} is outside its §9 block {lo}-{lo + BLOCK - 1}")


def ut_stop(U, x_true, truth: str, reading: str, s: int):
    """LL5D's U·T <= 0 STOP (LL5D §3.4, §5.1), per toy and reading: every reporting cell of U T_{t,g} must be finite and
    positive. A STOP is a refusal; nothing is repaired."""
    import numpy as np
    ut = np.asarray(U, float) @ np.asarray(x_true, float).ravel(order="C")
    if not (np.all(np.isfinite(ut)) and np.all(ut > 0)):
        bad = [int(c) for c in np.flatnonzero(~(np.isfinite(ut) & (ut > 0)))]
        raise Refusal(f"STOP U·T <= 0: {truth} {reading} seed {s}, cells {bad}")
    return ut


def toy_item(a, world: dict, truth: str, reading: str, s: int, r, U, unfold_fn=None):
    """One toy product (truth, reading, seed): ll5d_b.run_item's toy branch (ll5d_b.py:261-274) with r given (r_k from
    the truth's Session, or ll5d.truths_r for a replay truth), the seed checked by the ledger, and the U·T STOP."""
    import numpy as np
    mc, toys, ll5d, ll5d_b, sa = _nd()
    if reading not in ll5d.READINGS:
        raise Refusal(f"reading {reading!r} is not one of {ll5d.READINGS}")
    check_seed(truth, s)
    inputs, bkg = world["inputs"], world["bkg"]
    load = lambda tag: ll5d.verified_weights(world, a, tag)  # noqa: E731
    d = toys.draw_for_seed(s, mc.via_noatime(toys.flux_probabilities, a.flux_constraint), world["groups"])
    tags = ll5d.reading_draws([mc.draw_universes(d)], reading)[0]
    if sum(x.rpartition("_")[0] == sa.FLUX for x in tags) != 1:
        raise Refusal(f"toy {reading}_{s}: its draw does not hold exactly one Flux universe")
    ui, ub, _, nrec = ll5d_b.nature_inputs(world, load, tags, r)
    exp, x_true = mc.toy_experiment(inputs, bkg, ui, ub, r, s)
    x_true = np.asarray(x_true, float)
    if not np.all(np.isfinite(x_true)):
        raise Refusal("a non-finite truth")
    ut_stop(U, x_true, truth, reading, s)
    xs, ev = (unfold_fn or mc._unfold)(exp, a.threads)
    arrays = {"xsec_flat": xs.ravel(order="C"), "xtrue_flat": x_true.ravel(order="C"), **nrec["arrays"]}
    meta = dict(ev, draw=d, reading=reading, universes=tags, nature=nrec["record"])
    return ll5d_b.check_finite(arrays), meta


def no_draw_check(inputs: dict, bkg: dict, r, s: int) -> dict:
    """C-NODRAW (rev 2 §7 A0's no-draw path, applied to A1): the toy path with no universe drawn (the nominal MC as the
    nature) reproduces the central truth under the comparison rule:
    |a_i - ref_i| <= 1e-9 |ref_i| + 1e-15 max|ref|, equal support masks, |sum a - sum ref| <= 1e-9 sum ref."""
    import numpy as np
    mc, _, _, _, _ = _nd()
    ref = np.asarray(mc.mean_experiment(inputs, bkg, r)[1], float).ravel(order="C")
    a = np.asarray(mc.toy_experiment(inputs, bkg, inputs, bkg, r, s)[1], float).ravel(order="C")
    mx = float(np.max(np.abs(ref)))
    bins = int(np.sum(np.abs(a - ref) > 1e-9 * np.abs(ref) + 1e-15 * mx))
    masks = bool(np.array_equal(ref > 1e-15 * mx, a > 1e-15 * mx))
    norm = bool(abs(a.sum() - ref.sum()) <= 1e-9 * ref.sum())
    return {"bins_out": bins, "masks_equal": masks, "norm_ok": norm, "pass": bins == 0 and masks and norm}
