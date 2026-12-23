#!/usr/bin/env python3
"""One noise-free fit of the joint generator tests at 139.57 MeV: s5p_converge.py with a 139.57 MeV ratio file.

    python3 -B joint139/fit139.py --npz F --bkg F --expect-bkg-sha256 H --ratio {F,M2,M4}-<generator>-139.json --out FILE.npz [--for-r] [--threads 32]

s5p_converge.py makes the fit, unchanged: the full simulation, weighted to the generator's ratio, is unfolded with itself. No Poisson noise, no
background and no seed. The settings are those of the 135 MeV fits (``SETTINGS``) and can't be changed on the command line. This program only reads
the ratio with ratios139.read_ratio, which takes 139.57 MeV files only, and records the definition and the loaded code. ``--for-r`` takes a changed
file of rfiles139.py (amendment 2) and nothing else; without it such a file is refused.

MEASURES: the noise-free result for one simulated truth. CANNOT AUTHORIZE: a job, or a statement about a generator.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import nullexp139  # noqa: E402
import noatime139  # noqa: E402
import ratios139  # noqa: E402
import s5p_converge  # noqa: E402

CONTRACT = ratios139.REPO / "docs/orchestration/state/s5c/contract.json"
SETTINGS = {"construction": "asimov_same", "truth": "fine_ratio", "amplitude": 1.0, "iters": 5, "estimator_seed": 42}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("--npz", "--bkg", "--ratio", "--out"):
        ap.add_argument(name, type=Path, required=True)
    ap.add_argument("--expect-bkg-sha256", required=True)
    ap.add_argument("--for-r", action="store_true")
    ap.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    a = ap.parse_args(argv)
    try:
        r = ratios139.read_ratio(a.ratio, a.for_r)
        if ratios139.FILES[r["name"]][0] != "fine":
            raise ratios139.Stop(f"{a.ratio} is not a fine, merged-by-2 or merged-by-4 hypothesis")
        args = ["--npz", str(a.npz), "--bkg", str(a.bkg), "--expect-npz-sha256", ratios139.EVENTS_SHA, "--expect-bkg-sha256", a.expect_bkg_sha256,
                "--s5c-contract", str(CONTRACT), "--eavail-ratio", str(a.ratio), "--threads", str(a.threads), "--out", str(a.out)]
        for k, v in SETTINGS.items():
            args += [f"--{k.replace('_', '-')}", str(v)]
        record = {"eavail_definition": ratios139.MASS, "ratio": r["name"], "for_r": a.for_r, "code_sha256": nullexp139.loaded_code()}
        with nullexp139.replaced(nullexp139.Ratios(a.ratio, for_r=a.for_r), None, record, nullexp139.Markers(a.out.parent, a.out.stem)):
            return s5p_converge.main(args)
    except (ratios139.Stop, ValueError) as e:
        print(f"STOP {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    noatime139.install()                                                       # before any file is read
    sys.exit(main())
