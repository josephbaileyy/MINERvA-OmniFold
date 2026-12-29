"""The first test of candidate 10, with D's truth and split names."""
from pathlib import Path
import sys
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "loop_tests"))
import lp_design as LP

TRUTHS = LP.JUDGED["D"]
SPLITS = LP.SPLITS
NOMINAL = LP.NOMINAL
ITERATIONS = LP.KINDS["plain"]["iters"]
FITS = ("first", "missed", "last")
FIT_LABELS = tuple(f"{k}/{fit}" for k in range(1, ITERATIONS + 1) for fit in FITS)

NODE_SECONDS = 2 * 3600
NODE_CORES, NODE_BYTES = 128, 512_000_000_000
RUN_BYTES = 8_000_000_000
THREADS = 32  # Preserve D's estimator configuration for the exact trees control.
LANES = min(NODE_CORES // THREADS, NODE_BYTES // RUN_BYTES)
MEM_MIB = RUN_BYTES // (1024 * 1024)

OUT_G, PRINT_G = 1.00, 0.90
REVERSE_RTOL = 1e-6
GRADIENT_LIMIT = 1e-10
MADE_UP_RMS = 0.01
START_SEED, START_WIDTH = 1, 0.1


class Run(NamedTuple):
    kind: str
    truth: str
    seed: int

    @property
    def name(self):
        return f"sf_{self.kind}_{self.truth}_s{self.seed}"

    @property
    def plain(self):
        return LP.Task("plain", self.truth, self.seed)


FIRST = Run("smooth", "gibuu", SPLITS[0])
REVERSE = FIRST._replace(kind="reverse")
TREES = FIRST._replace(kind="trees")
COMMON = tuple(Run("smooth", truth, seed) for seed in SPLITS for truth in TRUTHS)
STARTING = Run("smooth", NOMINAL, SPLITS[0])
RUNS = (FIRST, *(run for run in COMMON if run != FIRST), STARTING, REVERSE, TREES)
EXTRAS = {"sf_true_last_q3": "q3", "sf_true_last_gibuu": "gibuu"}
TOY = "sf_made_up"
QUEUE = tuple(run.name for run in RUNS) + (TOY, *EXTRAS)


def extra_source(name):
    truth = EXTRAS[name]
    raise NotImplementedError(
        f"{name}: section 2 asks for one true-weight last fit at {truth}; "
        "it does not specify split 997000, split 997001, or the whole simulation"
    )


def gradient_ids():
    return {f"{run.name}/{label}" for run in RUNS if run != TREES for label in FIT_LABELS} | set(EXTRAS)


def price(elapsed, first_seconds, queued):
    """Price bounded batches on one node, using the isolated full-run time.

    Budget one full measured run even for each short smooth control or extra.
    D supplies the prior estimate for the unchanged plain trees.
    """
    times = [LP.SECONDS["plain"] if name == TREES.name else first_seconds for name in queued]
    return elapsed + sum(max(times[i:i + LANES]) for i in range(0, len(times), LANES))
