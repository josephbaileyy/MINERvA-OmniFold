#!/usr/bin/env python3
"""Check purity139's products and list their digests: check_purity139.py <PW>. Run by job.sh after the last step.

The expected file names come from tasks-139.tsv, never from a listing. For each one: it opens; its cross section, and a
pseudo-experiment's true cross section, have the analysis grid's shape and only finite values, none negative and not all zero; its record names
the pinned input or inputs, the estimator settings, its own seed, split key and background choice, and the pinned code; a pseudo-experiment has signal
events, and background events exactly if it should. A fit without background must have as many signal events as the fit with the same seed and
background. It prints names, sizes, digests and verdicts. It prints no cross section and combines nothing. Exit 0 only if every product passes.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

GRID = (14, 16, 7, 7, 6)
EXTRA = {"bin_construct_sample_cnt": 2**31 - 1, "deterministic": True, "force_row_wise": True, "num_threads": 32}     # s5c_unfold.config_params("deterministic", 32)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def expected(tasks, bkg_sha):
    """[(task, file, what its record must say)]. The driver takes no digest for the background file, so its pin comes from the list of inputs."""
    out = []
    for line in tasks.splitlines():
        name, entry, *a = line.split("\t")

        def opt(o):
            return a[a.index(o) + 1]
        want = {"input_npz_sha256": opt("--expect-npz-sha256"), "config": opt("--config"), "estimator_seed": int(opt("--estimator-seed")), "threads": 32, "iters": 5,
                "extra_params": EXTRA}
        if entry == "s5c_pseudo.py":
            want |= {"schema": "s5c-pseudo/1", "bkg_dump_sha256": bkg_sha, "truth": opt("--truth"), "amplitude": 0.0, "split_key": int(opt("--split-key")),
                     "pseudo_seed": int(opt("--pseudo-seed")), "no_background": "--no-background" in a}
        else:
            want |= {"schema": "s5c-unfold/1", "permute_seed": None}
        out.append((name, Path(opt("--out")), want))
    return out


def problem(p, want, code):
    """None if the product passes, else what is wrong with it."""
    if p.is_symlink() or not p.is_file():
        return "missing"
    with np.load(p, allow_pickle=False) as z:
        shape, meta = tuple(z["shape"].tolist()), json.loads(str(z["meta"]))
        xs = {k: z[k] for k in ("xsec_flat", "xtrue_flat")[:2 if "pseudo_seed" in want else 1]}
    if shape != GRID:
        return "its shape is not the analysis grid's"
    for k, x in xs.items():
        if x.shape != (int(np.prod(GRID)),) or not np.isfinite(x).all():
            return f"its {k} is not finite in its declared shape"
        if (x < 0).any() or not (x > 0).any():
            return f"its {k} has a negative cell or is zero everywhere"
    for k, v in want.items():
        if k not in meta or meta[k] != v or type(meta[k]) is not type(v):
            return f"its record's {k} is not {v}"
    if "pseudo_seed" in want:
        n = meta["experiment"]
        if not n["pseudo_signal_events"] > 0 or (n["pseudo_background_events"] > 0) == want["no_background"]:
            return "its pseudo-data has no signal, or the wrong background choice"
    got = meta["code_sha256"]
    need = {"s5c_unfold.py", "s5c_pseudo.py" if "pseudo_seed" in want else "omnifold_nn_core.py"}
    bad = sorted(k for k in need | set(got) if got.get(k) is None or got[k] != code.get(k))
    return f"its record names other code: {bad}" if bad else None


def signal_events(p):
    with np.load(p, allow_pickle=False) as z:
        return json.loads(str(z["meta"]))["experiment"]["pseudo_signal_events"]


def main(argv):
    pw = Path(argv[0])
    (bkg,) = [ln.split("  ", 1)[0] for ln in (pw / "INPUTS-P139.sha256").read_text().splitlines() if ln.endswith("/bkg_dump.npz")]
    rows = expected((pw / "tasks-139.tsv").read_text().replace("@PW@", str(pw)), bkg)
    code = {Path(f).name: h for h, f in (ln.split("  ", 1) for ln in (pw / "code.sha256").read_text().splitlines())}
    bad, lines = 0, []
    partner = {w["pseudo_seed"]: p for _, p, w in rows if w.get("no_background") is False}
    for name, p, want in rows:
        try:
            why = problem(p, want, code)
            if not why and want.get("no_background") and signal_events(p) != signal_events(partner[want["pseudo_seed"]]):
                why = "its signal count differs from the fit with background and the same seed"
        except Exception as e:  # an unreadable product is a failed product, and the others are still checked
            why = f"unreadable ({type(e).__name__})"
        rel = p.relative_to(pw)
        if why:
            bad += 1
            print(f"BAD {rel} task={name}: {why}")
        else:
            lines.append(f"{sha(p)}  {rel}\n")
            print(f"OK {rel} task={name} bytes={p.stat().st_size}")
    with open(pw / "products.sha256", "x") as f:
        f.writelines(lines)
    names = {p for _, p, _ in rows}
    for p in sorted(q for q in (pw / "out").rglob("*") if q.is_file() and q not in names):
        print(f"EXTRA {p.relative_to(pw)}")
    print(f"PRODUCTS {len(lines)} of {len(rows)} pass")
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
