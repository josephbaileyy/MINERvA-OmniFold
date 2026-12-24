#!/usr/bin/env python3
"""One simulated experiment of the joint generator tests at 139.57 MeV: s5p_nullexp.py with weighted flux versions.

    python3 -B joint139/nullexp139.py --npz F --bkg F --expect-bkg-sha256 H --bank D --detector-dir D --hypothesis R [--alternative R]
        --flux-weights FILE|equal [--development half|quarter] --pseudo-seeds FIRST:LAST --tag T --out D [--threads 32] [--stop-file F]

s5p_nullexp.py makes the experiment, unchanged (its bytes are pinned by other packages). This program replaces four things while it runs:

* the flux version: one of the 100, drawn with the weights of the neutrino-electron constraint file (FIRST-RULES.md, rule 1). s5p_nullexp's own draw is
  made first and in full, so for one seed every other random choice is the same with and without the weights. ``equal``, and a table of equal
  weights, keep the old draw;
* the interaction bands: the fixed list BANDS, the 33 of version 2's covariance (JOINT-139, amendment 3). s5p_nullexp.py draws every band in the bank's folder.
  LEFT_OUT may lie there and isn't drawn, because it is byte for byte the shift Rvn1pi (KNOWN_ISSUES.md, row 92). Any other difference from the list stops the program;
* the ratio files are read with ratios139.read_ratio, which takes 139.57 MeV files only;
* every product also records what is in ``record``: the definition, the flux rule with the file's sha256, and the sha256 of every loaded file
  of this repository.

START MARKERS (JOINT-139, amendment 1): each experiment that begins leaves <out>/started/<tag>_s<seed>.<Slurm job>.<step>, the first one before any
input is read and each later one when its turn comes. An experiment without a result and without a marker of that job never started.
``--stop-file``: once this file exists (a fault of the run), no further experiment begins, and the program ends without an error.

The settings are those of the 135 MeV tests and can't be changed on the command line: configuration R, 5 iterations, estimator seed 42, all detector
bands, amplitude 1. ``--development`` makes the noise-free runs of the half-simulation shift (no nuisance draw, every Poisson count at its mean).

MEASURES: one simulated experiment. CANNOT AUTHORIZE: a job, a p-value or a statement about a generator.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import noatime139  # noqa: E402
import ratios139  # noqa: E402
import s1_assemble  # noqa: E402
import s5p_nullexp as ne  # noqa: E402

N_FLUX, LEFT_OUT = 100, s1_assemble.DROPPED
BANDS = {"2p2h": 3} | {b: 2 for b in s1_assemble.MODEL_BANDS_2}                  # {band: its number of universes}; freeze139.py's form check reads it too
TRUTH = {"s5e-shape-ratio": "ratio_nd", "s5p-cond-ratio": "cond_ratio"}
FIXED = ["--config", "R", "--iters", "5", "--estimator-seed", "42"]


def flux_weights(path: Path) -> np.ndarray:
    """The 100 weights by universe number, scaled to sum 1. s1_assemble checks the file's sha256 and takes the lines in order; a missing, doubled or
    non-finite number is refused here, because it would shift every later weight to another universe."""
    w = s1_assemble.flux_weights(Path(path))
    rows = [t for t in map(str.split, Path(path).read_text().splitlines()) if len(t) == 3 and t[0] == "Flux" and int(t[1]) < N_FLUX]
    if sorted(int(t[1]) for t in rows) != list(range(N_FLUX)) or not np.all(np.isfinite(w)):
        raise ratios139.Stop(f"{path}: not one finite weight for each of the universes 0 to {N_FLUX - 1}")
    return w / w.sum()


def weighted(old_draw, w: np.ndarray):
    def draw(rng, flux_ids, groups, *bands):
        if flux_ids != list(range(N_FLUX)):
            raise ratios139.Stop(f"the bank holds the flux versions {flux_ids}, not 0 to {N_FLUX - 1}")
        d = old_draw(rng, flux_ids, groups, *bands)
        if np.ptp(w) == 0:                                                     # equal weights: the old draw is already right (control 4)
            return d
        return d | {"flux": int(rng.choice(N_FLUX, p=w))}
    return draw


def fixed_bands(old_bands):
    def model_bands(bank) -> list:
        want, there = [f"{b}_{i}" for b, n in BANDS.items() for i in range(n)], set(old_bands(bank)) - {f"{LEFT_OUT}_{i}" for i in (0, 1)}
        if there != set(want):
            raise ratios139.Stop(f"{bank}: missing interaction universes {sorted(set(want) - there)[:5]}, unknown ones {sorted(there - set(want))[:5]}")
        return sorted(want)
    return model_bands


class Ratios:
    """The ratio files of this run, in the form that s5p_nullexp's weight functions take. It hands them the raw JSON; only a file read here is known."""

    def __init__(self, *paths, for_r: bool = False):
        self.by_text = {json.dumps(json.loads(Path(p).read_text()), sort_keys=True): ratios139.read_ratio(p, for_r) for p in paths}

    def __call__(self, raw):
        if raw is None:
            return None
        try:
            return self.by_text[json.dumps(raw, sort_keys=True)]
        except KeyError:
            raise ratios139.Stop("a ratio file changed after it was checked")


def loaded_code() -> dict:
    """The sha256 of every file of this repository that this process has loaded, by its path in the repository."""
    root = HERE.parents[1]
    files = {Path(__file__).resolve()} | {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
    return {str(f.relative_to(root)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(files) if f.is_relative_to(root) and not f.name.startswith("test_")}


class Stopped(Exception):
    """The run has a fault, so no further experiment begins."""


class Markers:
    def __init__(self, out: Path, tag: str, stop: Path | None = None):
        self.out, self.tag, self.stop, self.done = Path(out), tag, stop, set()
        self.job = f"{os.environ.get('SLURM_JOB_ID', 'local')}.{os.environ.get('SLURM_STEP_ID', '0')}"

    def __call__(self, seed: int) -> None:
        if seed in self.done or (self.out / f"{self.tag}_s{seed}.npz").exists():
            return
        if self.stop is not None and self.stop.exists():
            raise Stopped
        (self.out / "started").mkdir(parents=True, exist_ok=True)
        with open(self.out / "started" / f"{self.tag}_s{seed}.{self.job}", "x") as f:
            f.write(f"{os.uname().nodename} {int(time.time())}\n")
        self.done.add(seed)


@contextlib.contextmanager
def replaced(ratios: Ratios, w: np.ndarray | None, record: dict, mark: Markers):
    truths, pseudo, split = ne.s5p_truths, ne.s5n_pseudo, ne.s5c_pseudo.split_key_for
    old = (ne.draw, truths.hypothesis_weight, truths.install, pseudo.truth_weight, pseudo.write_product)
    bands = ne.model_bands

    def split_key_for(seed):                    # s5p_nullexp asks for it once, when it begins an experiment
        mark(seed)
        return split(seed)

    def install(mod):
        old[2](mod)
        inner = mod.truth_weight
        mod.truth_weight = lambda name, inputs, amplitude, r: inner(name, inputs, amplitude, ratios(r))

    ne.model_bands = fixed_bands(bands)
    if w is not None:
        ne.draw = weighted(ne.draw, w)
    truths.hypothesis_weight = lambda gen, edges, wt, r, amplitude=1.0: old[1](gen, edges, wt, ratios(r), amplitude)
    truths.install = install
    ne.s5c_pseudo.split_key_for = split_key_for
    pseudo.write_product = lambda out, arrays, meta: old[4](out, arrays, meta | {"joint139": record})
    try:
        yield
    finally:
        ne.draw, truths.hypothesis_weight, truths.install, pseudo.truth_weight, pseudo.write_product = old
        ne.s5c_pseudo.split_key_for, ne.model_bands = split, bands


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("--npz", "--bkg", "--bank", "--detector-dir", "--hypothesis", "--out"):
        ap.add_argument(name, type=Path, required=True)
    ap.add_argument("--alternative", type=Path, default=None)
    ap.add_argument("--expect-bkg-sha256", required=True)
    ap.add_argument("--flux-weights", required=True, help="the constraint file, or 'equal'")
    ap.add_argument("--development", choices=("half", "quarter"), default=None)
    ap.add_argument("--pseudo-seeds", required=True)
    ap.add_argument("--tag", required=True)
    ap.add_argument("--threads", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "32")))
    ap.add_argument("--stop-file", type=Path, default=None)
    a = ap.parse_args(argv)
    mark = Markers(a.out, a.tag, a.stop_file)
    try:
        mark(int(a.pseudo_seeds.split(":")[0]))
        w = None if a.flux_weights == "equal" else flux_weights(Path(a.flux_weights))
        hyp = ratios139.read_ratio(a.hypothesis)
        if ratios139.FILES[hyp["name"]][0] not in ("coarse", "fine"):
            raise ratios139.Stop(f"{a.hypothesis} is not a hypothesis")
        ratios = Ratios(a.hypothesis, *([a.alternative] if a.alternative else []))
        args = ["--npz", str(a.npz), "--bkg", str(a.bkg), "--bank", str(a.bank), "--detector-dir", str(a.detector_dir), "--expect-npz-sha256",
                ratios139.EVENTS_SHA, "--expect-bkg-sha256", a.expect_bkg_sha256, "--hypothesis", str(a.hypothesis), "--pseudo-seeds", a.pseudo_seeds,
                "--threads", str(a.threads), "--tag", a.tag, "--out", str(a.out), *FIXED]
        if a.alternative:
            alt = ratios139.read_ratio(a.alternative)
            if alt["schema"].split("/")[0] not in TRUTH:
                raise ratios139.Stop(f"{a.alternative} is not one of P1 to P3")
            args += ["--alternative", str(a.alternative), "--alternative-truth", TRUTH[alt["schema"].split("/")[0]], "--alternative-amplitude", "1.0"]
        if a.development:
            args += ["--no-nuisance", "--expectation", "--mc-fraction", a.development]
        record = {"eavail_definition": ratios139.MASS,
                  "flux_draw": {"rule": "equal"} if w is None else {"rule": "constraint weights", "sha256": s1_assemble.CONSTRAINT_SHA256},
                  "code_sha256": loaded_code()}
        with replaced(ratios, w, record, mark):
            return ne.main(args)
    except Stopped:
        print("the run has a fault: no further experiment begins")
        return 0
    except (ratios139.Stop, ValueError) as e:
        print(f"STOP {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    noatime139.install()                                                       # before any file is read
    sys.exit(main())
