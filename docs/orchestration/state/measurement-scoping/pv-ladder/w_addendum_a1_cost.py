#!/usr/bin/env python3
"""The unfold counts, node-hours, batch walls and the tier-2 trigger's basis numbers of W-ABLATION-ADDENDUM-A1.md §5.5/§7,
computed from the counts (DIR-RULING-W-ADDENDUM-A1-20261215 fix 1: "Recompute from the counts; don't patch numbers by
hand").

    python3 w_addendum_a1_cost.py            print every figure
    python3 w_addendum_a1_cost.py --check    exit 1 unless each figure appears in the addendum in its exact text

MEASURES: arithmetic on the addendum's stated counts and the two MEASURED rates below. CANNOT AUTHORIZE: any run.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOC = HERE / "W-ABLATION-ADDENDUM-A1.md"

GPU_PER_UNFOLD = 0.0367   # GPU node-h: step wall 528 s on a node packed 4 x 32 (gpu-timing REPORT :22-23,70)
CPU_PER_UNFOLD = 0.0451   # CPU node-h: J5, five unfolds in 811 s = 0.2253 node-h (pv-ladder REPORT §8)
STEP_WALL_S = 528         # the longer measured step wall
LANES = 4                 # unfolds per GPU node per batch
ITERS = 5                 # configuration (e)'s iterations per unfold
K = (1, 2, 3, 5, 8)       # §5.4's nested convergence runs
CONV_INPUTS = 2           # §5.4 runs on the nominal closure AND on data
ARMS = ("A1", "A2", "A3", "A3r", "A4c", "A4")
EXTRA = {"A2-R": 2, "C1": 1}
CLIP_ARMS, CLIP_SET = 3, 1 + 2 + 4   # step 3: A2, A4c, A4 on data, both closures and I1-I4
TIER1 = 100 * 2 * 3                  # 100 toys x 2 truths x 3 arms (A1, A2, A4)
TIER2 = 50 * 100 * 3                 # 50 bootstraps x 100 toys x 3 arms
V2_TEST = 3 * 2                      # A1, A2, A4 on nominal closure and data
TOYS = 100                           # tier 1's toys per truth and arm


def batches(unfolds: float, nodes: int) -> int:
    return math.ceil(math.ceil(unfolds / LANES) / nodes)


def hours(unfolds: float, nodes: int) -> float:
    return batches(unfolds, nodes) * STEP_WALL_S / 3600


def phi(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def figures() -> list[tuple[str, str]]:
    conv_one = sum(K) / ITERS
    conv = CONV_INPUTS * conv_one
    per_arm = 1 + 2 + 4 + 3 + 10 + 1 + conv
    core = len(ARMS) * per_arm + sum(EXTRA.values())
    step3 = CLIP_ARMS * CLIP_SET
    step4 = core - step3
    no_t2 = core + TIER1 + V2_TEST
    with_t2 = no_t2 + TIER2
    g = lambda n: f"{n * GPU_PER_UNFOLD:.2f}"  # noqa: E731
    se_diff = math.sqrt(2) / math.sqrt(TOYS)          # sd of a difference of two 100-toy means, in sigma_toy
    z = 0.5 / se_diff
    p_one = 2 * (1 - phi(z))
    n_cmp = 16 * 3 * 2                                # regions x arm pairs (A1, A2, A4) x truths
    cov0 = phi(1) - phi(-1)
    cov_b = phi(1 - 0.5) - phi(-1 - 0.5)
    se_cov = math.sqrt(cov0 * (1 - cov0) / TOYS)
    gb = lambda n: f"{n * GPU_PER_UNFOLD:.1f}"  # noqa: E731
    mins = lambda n: f"{hours(n, 1) * 60:.0f} min"  # noqa: E731
    return [  # (name, the exact text of the addendum that carries the figure)
        ("convergence", f"{sum(K)} iteration-units ≈ {conv_one:.1f} unfolds per input; on two inputs, {conv:.1f} per arm"),
        ("core per arm", f"Per arm, the core set is {per_arm:.1f}: data 1 + 2 closures + 4 injections + 3 priors + 10 "
                         f"rounding + 1 seed check + {conv:.1f}"),
        ("core total", f"6 arms ({', '.join(ARMS)}) = {len(ARMS) * per_arm:.1f}, plus A2-R (2) and C1 (1): **{core:.1f}.**"),
        ("step 3 row", f"| Step 3, clipping isolation | {step3} | {g(step3)} | {batches(step3, 1)} batches × {STEP_WALL_S} s "
                       f"≈ {mins(step3)} on 1 node |"),
        ("step 4 row", f"| Step 4, rest of the core set | {step4:.1f} | {g(step4)} | {batches(step4, 1)} batches ≈ "
                       f"{hours(step4, 1):.1f} h on 1 node, {hours(step4, 4):.1f} h on 4 |"),
        ("tier 1 row", f"| Coverage tier 1 | {TIER1} | {gb(TIER1)} | {batches(TIER1, 1)} batches ≈ {hours(TIER1, 4):.1f} h "
                       f"on 4 nodes, {hours(TIER1, 16):.1f} h on 16 |"),
        ("tier 2 row", f"| {TIER2:,} | {gb(TIER2)} | {batches(TIER2, 1):,} batches ≈ {hours(TIER2, 32):.0f} h on 32 nodes |"),
        ("v2 test row", f"| v2-estimator test | {V2_TEST} | {g(V2_TEST)} | {batches(V2_TEST, 1)} batches ≈ {mins(V2_TEST)} |"),
        ("total without tier 2", f"| **Total without tier 2** | **{no_t2:.1f}** | **{gb(no_t2)}** |"),
        ("total with tier 2", f"| **Total with tier 2** | **{with_t2:,.1f}** | **{gb(with_t2)}** |"),
        ("CPU", f"core set: {core:.1f} × {CPU_PER_UNFOLD} = {core * CPU_PER_UNFOLD:.1f} CPU node-h. Coverage tier 1 on CPU: "
                f"{TIER1 * CPU_PER_UNFOLD:.1f}."),
        ("basis: sd of a difference", f"A difference of two has at most {se_diff:.3f} σ_toy"),
        ("basis: z", f"So 0.5 σ_toy is z = {z:.2f}."),
        ("basis: noise triggers", f"Toy noise alone gives {n_cmp} comparisons × {p_one:.1e} = {n_cmp * p_one:.2f} expected "
                                  "triggers"),
        ("basis: coverage", f"coverage from {cov0 * 100:.1f} % to {cov_b * 100:.1f} %: {(cov0 - cov_b) * 100:.1f} points"),
        ("basis: coverage se", f"standard error on 100 toys is {se_cov * 100:.1f} points"),
    ]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    figs = figures()
    text = DOC.read_text() if a.check else ""
    missing = []
    for name, value in figs:
        print(f"{name}\t{value}")
        if a.check and value not in text:
            missing.append((name, value))
    if missing:
        for name, value in missing:
            print(f"MISSING from {DOC.name}: {name}: {value!r}", file=sys.stderr)
        return 1
    if a.check:
        print(f"OK: all {len(figs)} figures appear in {DOC.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
