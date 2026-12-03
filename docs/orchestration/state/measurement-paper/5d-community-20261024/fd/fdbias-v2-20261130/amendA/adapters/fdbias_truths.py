"""FDBIAS Amendment A: the per-truth adapters for the build truths (a wrapper; nothing it imports is edited).

A0-L (record b5d82620) found that fd_1b_toys runs three of the 11 build truths unchanged (nominal, W2, W3). The
other eight need a weight model that fd_1b_toys.truth_model does not name, because truth_model hard-codes
("ratio_nd", 1.0) for every non-nominal truth. This module supplies those models without changing any imported byte.

  adapter (i)   W1, stage0c_gibuu: model "eavail_shape" (s5n_pseudo.truth_weight's own branch, s5n_pseudo.py:95-98),
                for a ratio of schema s5n-eavail-ratio/1;
  adapter (ii)  A7_mnvtune, A7_genie_cv, A7_genie_mec, A7_nuwro, A7_gibuu: model "coarse_ratio" or "fine_ratio",
                which s5p_truths.install(s5n_pseudo) adds to s5n_pseudo.truth_weight, for schema s5p-coarse-ratio/1
                or s5p-fine-ratio/1. The fine ratios' rho arrays sit in pinned pscratch npz files (ratio["rho_npz"]),
                so the four fine truths can only be weighted where that file exists (NERSC).

Patches, all made and undone by adapted() in this process only (PATCHES):
  fd_1b_toys.truth_model   replaced by a lookup that answers the adapted truths and delegates every other truth to the
                           original function unchanged;
  s5n_pseudo.truth_weight  wrapped by s5p_truths.install (adapter (ii) only), which dispatches coarse_ratio and
                           fine_ratio and delegates every other name to the function it wraps;
  s5n_pseudo.TRUTHS        extended by s5p_truths.install (adapter (ii) only).
fd_1b_toys.run's own native install (s5e_candidate.install, which adds ratio_nd) is not this module's: it patches
s5n_pseudo.truth_weight, TRUTHS, refine_params and code_digests, as every LL5D run already does.

Ratios are loaded by pin only: the pin comes from fd_f0_regrade (RATIO / HYP), the file is the tracked JSON whose
sha256 equals it, and the schema must be the adapter's.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# FDBIAS_TRUTHS_REPO (mutant runner only) points a copy of this file, kept outside the repository, at the repository.
REPO = Path(os.environ.get("FDBIAS_TRUTHS_REPO") or subprocess.run(
    ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
ND = REPO / "nd-unfolding"
if str(ND) not in sys.path:
    sys.path.insert(0, str(ND))

import fd_1b_toys  # noqa: E402
import fd_f0_regrade  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_truths  # noqa: E402

NATIVE = ("nominal", "W2", "W3")
ADAPTER_I = ("W1", "stage0c_gibuu")
ADAPTER_II = ("A7_mnvtune", "A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu")
I_SCHEMA = "s5n-eavail-ratio/1"
II_MODEL = {"s5p-coarse-ratio/1": "coarse_ratio", "s5p-fine-ratio/1": "fine_ratio"}
NATIVE_SCHEMA = "s5e-shape-ratio/1"
PATCHES = ("fd_1b_toys.truth_model", "s5n_pseudo.truth_weight", "s5n_pseudo.TRUTHS")
SEARCH_ROOTS = ("docs/orchestration/state", "nd-unfolding")


class Refusal(Exception):
    pass


def pin_of(truth: str) -> str | None:
    """The truth's ratio pin, from fd_f0_regrade's own record (None for nominal)."""
    entry = {t["name"]: t for t in fd_f0_regrade.TRUTHS}[truth]
    if "ident" in entry:
        return entry["ident"]["eavail_ratio_sha256"]
    if "d16" in entry:
        return fd_f0_regrade.HYP[entry["d16"]]
    raise Refusal(f"{truth}: no committed ratio pin (closure_nuwro's ratio is read by A0-N)")


def find_by_sha(pin: str, roots=SEARCH_ROOTS) -> Path:
    out = subprocess.run(["git", "-C", str(REPO), "ls-files", "-z", "--", *[f"{r}/*.json" for r in roots]],
                         capture_output=True, text=True, check=True).stdout
    for rel in out.split("\0"):
        if rel and hashlib.sha256((REPO / rel).read_bytes()).hexdigest() == pin:
            return REPO / rel
    raise Refusal(f"no tracked JSON has sha256 {pin}")


def load_ratio(truth: str) -> tuple[dict | None, str | None]:
    """(ratio, sha256) for a build truth, loaded by pin and schema-checked for its class."""
    if truth == "nominal":
        return None, None
    if truth not in NATIVE + ADAPTER_I + ADAPTER_II:
        raise Refusal(f"{truth} is not an adapted or native build truth")
    pin = pin_of(truth)
    path = find_by_sha(pin)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != pin:
        raise Refusal(f"{path}: sha256 changed under the read")
    ratio = json.loads(data)
    schema = ratio.get("schema")
    want = (NATIVE_SCHEMA,) if truth in NATIVE else (I_SCHEMA,) if truth in ADAPTER_I else tuple(II_MODEL)
    if schema not in want:
        raise Refusal(f"{truth}: schema {schema} is not {want}")
    return ratio, pin


def model_for(truth: str, ratio: dict | None) -> tuple[str, float]:
    if truth in ADAPTER_I:
        return "eavail_shape", 1.0
    if truth in ADAPTER_II:
        return II_MODEL[ratio["schema"]], 1.0
    raise Refusal(f"{truth} is not adapted")


@contextlib.contextmanager
def adapted(ratios: dict[str, dict], adapters: tuple[str, ...] = ("I", "II")):
    """Install the enabled adapters for the given adapted truths (truth -> loaded ratio); restore every patched
    attribute on exit, normal or not. Native truths keep fd_1b_toys.truth_model's answer."""
    for t in ratios:
        if t in ADAPTER_I and "I" not in adapters or t in ADAPTER_II and "II" not in adapters:
            raise Refusal(f"{t} needs an adapter that is not enabled ({adapters})")
        if t not in ADAPTER_I + ADAPTER_II:
            raise Refusal(f"{t} is not an adapted truth")
    table = {t: model_for(t, r) for t, r in ratios.items()}
    saved = (fd_1b_toys.truth_model, s5n_pseudo.truth_weight, s5n_pseudo.TRUTHS)
    original = saved[0]
    try:
        if "II" in adapters:
            s5p_truths.install(s5n_pseudo)

        def truth_model(truth: str) -> tuple[str, float]:
            return table[truth] if truth in table else original(truth)

        fd_1b_toys.truth_model = truth_model
        yield table
    finally:
        fd_1b_toys.truth_model, s5n_pseudo.truth_weight, s5n_pseudo.TRUTHS = saved


def code_digests() -> dict:
    return {rel: hashlib.sha256((REPO / rel).read_bytes()).hexdigest() for rel in (
        "nd-unfolding/fd_1b_toys.py", "nd-unfolding/s5n_pseudo.py", "nd-unfolding/s5p_truths.py",
        "nd-unfolding/s5e_deform.py", "nd-unfolding/s5e_candidate.py", "nd-unfolding/fd_f0_regrade.py")}
