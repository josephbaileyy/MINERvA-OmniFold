"""How close may the projection be to MINERvA's result before rounding alone puts a number of the comparison step over its frozen limit?

    closeness.py REHEARSAL_DIR [REPO]      (made-up numbers only: the rehearsal's projection.npz and check.npz)

The two arrays of the 205 bins keep the rounding differences that the two programs' own event sums gave them. Both are multiplied, bin by bin, by the
same factors, so that the checker's f lies at MINERvA's value times 1 + CLOSE x a normal number, and f's covariances follow. Then both programs'
comparisons are run and held to the frozen limits. Then again with an extra relative difference in every bin of f, of random sign, to find where a limit
would fail. Printed: the largest number, and those that need a matrix solve, in units of their limits."""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

D = Path(sys.argv[1]).resolve()
if not (D / "given" / "MADE-UP.txt").exists() and "made-up" not in D.parts:
    raise SystemExit("STOP: this is for a rehearsal's folder only")
REPO = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else D / "repo"
sys.path.insert(0, str(REPO / "nd-unfolding"))
import v2_projection_check_read as cr  # noqa: E402
import v2_projection_compare as vq  # noqa: E402

P = D / "repo/docs/orchestration/state/v2-5d-20261222/projection"
theirs, ours = ({k: z[k] for k in z.files} for z in (np.load(P / "projection/projection.npz"), np.load(P / "check/check.npz")))
cell16 = np.array(json.loads((P / "check/check.json").read_text())["cell16_of_union"])
pub = cr.published(cr.Files())
m, f = pub["m"][ours["M205/cells"]], ours["M205/f"].copy()
print(f"{f.size} bins; the two programs' f differ by at most {np.max(np.abs(theirs['M205/f'] / f - 1)):.1e}, sigma by {np.max(np.abs(np.sqrt(np.diag(theirs['M205/V']) / np.diag(ours['M205/V'])) - 1)):.1e} (relative)")


def scaled(a: dict, s: np.ndarray) -> dict:
    a = dict(a)
    for k in ("M205/f", "M205/g", "M205/X_stat"):
        a[k] = a[k] * s
    for k in ("M205/V", "M205/V_stat"):
        a[k] = a[k] * np.outer(s, s)
    return a


rng = np.random.default_rng(1)
sign, step = rng.choice([-1.0, 1.0], f.size), rng.normal(size=f.size)
for close, err in ((None, 0), *((c, e) for c in (0.05, 0.01, 0.001) for e in (0, 2.2e-16, 1e-14, 1e-13))):
    s = np.ones(f.size) if close is None else m * (1 + close * step) / f
    a, b = scaled(ours, s), scaled(theirs, s)
    b["M205/f"] = b["M205/f"] * (1 + err * sign)                # an extra rounding difference in every bin, of random sign
    with tempfile.TemporaryDirectory() as t:
        for k, v in vq.compare(b).items():
            (Path(t) / k).write_bytes(vq.pj.dump({**v, "controls_sha256": "x"}))
        mine = cr.comparisons(a, pub, cell16)
        worst, near = cr.over_limit_2(mine, cr.their_comparisons(Path(t), "x"), cr.full_ratio(a, pub))
    over = [k for k, v in worst.items() if not v <= 1]
    top = max(worst, key=worst.get)
    print(f"{'as rehearsed' if close is None else f'{100 * close:g} % from MINERvA'}, extra difference {err:.1e}: {len(worst)} numbers, {len(over)} over {over}; largest {top} {worst[top]:.2g}; "
          + ", ".join(f"{k.split('/')[1]} {worst[k]:.2g}" for k in sorted(near) if not k.startswith("eigen")), flush=True)
