#!/usr/bin/env python3
"""Do the T1 readout's two bit-for-bit comparisons hold here? Run on the login node before the readout job is submitted
(the director, 2026-12-24).

fs4t1_readout.py compares two results exactly with numbers computed earlier at NERSC: G4(b)'s recomputed sigma_rel_pct
with s5e's assess receipt (else G4(b) reads INVALID), and the (T0,R) closures' RMS and MAX with T0's printed ones (else the
readout stops). numpy's matrix product can differ in the last bits with the number of threads, so the check and the job
both run with 1.

IT READS the 100 sigma replicas, the 18 (T0,R) closure products that T0's manifest names, T0's manifest and readout, and
committed files. It reads no T1 product: it has no argument for T1's root. The calculations are the readout's own.

IT PRINTS one line per comparison, "equal" or "not equal"; for "not equal" also how many values differ and the largest
relative difference. It never prints a value. An error prints its kind only. It ends itself after LIMIT_S seconds.

    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 -B nd-unfolding/fs4t1_tie_check.py \\
        --t0-manifest FILE --t0-manifest-sha256 HEX --t0-readout FILE --t0-readout-sha256 HEX --repo .

EXIT: 0 both equal; 1 a comparison is not equal; 2 the check could not be made.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import sys
from pathlib import Path

THREADS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
LIMIT_S = 600
N_CLOSURES = 18


class NotMade(Exception):
    """The check could not be made; the text holds no value."""


def compare(name: str, got: list, want: list) -> tuple:
    """(equal, the line to print). Exact: float ==, and the same number of finite values."""
    if len(got) != len(want) or not got:
        raise NotMade(f"{name}: {len(got)} values against {len(want)}")
    if not all(isinstance(v, float) and abs(v) < float("inf") for v in [*got, *want]):
        raise NotMade(f"{name}: a value is not a finite float")
    differ = [(g, w) for g, w in zip(got, want) if g != w]
    if not differ:
        return True, f"{name}: equal ({len(got)} values)"
    largest = max(abs(g - w) / max(abs(g), abs(w)) for g, w in differ)
    return False, f"{name}: not equal, {len(differ)} of {len(got)} values differ, largest relative difference {largest:.1e}"


def pinned_json(path: str, sha256: str, M) -> dict:
    data = M.read_bytes(path)
    if M.sha256_bytes(data) != sha256:
        raise NotMade(f"{os.path.basename(path)} is not the pinned file")
    return json.loads(data)


def check(a) -> list:
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import estimator_stability_analyze as esa
    import fs4_manifest as M
    import fs4_readout as R
    import fs4t1_readout as Rd
    import s5e_analyze_candidate as sac
    repo = Path(a.repo)
    t0m = pinned_json(a.t0_manifest, a.t0_manifest_sha256, M)
    t0r = pinned_json(a.t0_readout, a.t0_readout_sha256, M)
    U, names = esa.functionals(R.read_pinned(repo, R.S5C_CONTRACT, R.S5C_CONTRACT_SHA256))
    receipt = R.read_pinned(repo, R.SIGMA_RECEIPT, esa.SIGMA_RECEIPT_SHA256)
    if list(receipt["functional_names"]) != list(names):
        raise NotMade("the sigma receipt's functionals are not the reported ones")
    first, last = R.read_pinned(repo, Rd.AMENDMENT3, Rd.AMENDMENT3_SHA256)["development"]["K5"]["bootstrap_seeds"]
    sigma_dir, record = Path(Rd.SIGMA_DIR), {}
    with Rd.recorded_load(None, record):
        sig, reps = sac.sigma_from(sigma_dir, U, first, last)
    if sorted(record) != sorted(M.norm(sigma_dir / f"boot_b{b}.npz") for b in range(first, last + 1)):
        raise NotMade("the replicas read are not the declared list")
    rel = (100 * sig / np.abs(reps.mean(0))).tolist()  # as fs4t1_readout.g4b
    R.read_pinned(repo, R.H2_DEFINITION, R.H2_DEFINITION_SHA256)  # cell_matrix reads it by its path
    M16 = esa.cell_matrix(str(repo / R.H2_DEFINITION))
    rows = [r for r in t0m["rows"] if r["cell"] == "T0R" and r["family"] == "B"]
    printed = t0r["closures_for_T1"]["T0R"]
    if len(rows) != N_CLOSURES or sorted(r["name"] for r in rows) != sorted(printed):
        raise NotMade(f"T0's manifest and readout do not name the same {N_CLOSURES} closures")
    got, want = [], []
    for name, b in sorted(Rd.closures(esa, rows, M16).items()):
        rms, mx, _ = esa.bias_metrics(b)
        got += [rms, mx]
        want += [printed[name]["rms"], printed[name]["max"]]
    return [compare("sigma", rel, list(receipt["sigma_rel_pct"])), compare("T0 closures", got, want)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("t0-manifest", "t0-readout"):
        ap.add_argument(f"--{name}", required=True)
        ap.add_argument(f"--{name}-sha256", required=True)
    ap.add_argument("--repo", default=".")
    a = ap.parse_args(argv)
    threads = {k: os.environ.get(k) for k in THREADS}
    if set(threads.values()) != {"1"}:
        print(f"check not made: the thread count is not 1 ({threads})")
        return 2
    signal.signal(signal.SIGALRM, signal.SIG_DFL)  # the system ends the process, whatever it is doing
    signal.alarm(LIMIT_S)
    try:
        results = check(a)
    except NotMade as exc:
        print(f"check not made: {exc}")
        return 2
    except (Exception, SystemExit) as exc:  # its text could hold a value; some shared modules end with SystemExit
        print(f"check not made: {type(exc).__name__}")
        return 2
    finally:
        signal.alarm(0)
    for _, line in results:
        print(line)
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
