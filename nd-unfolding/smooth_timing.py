#!/usr/bin/env python3
"""Fix-study B4: host timing of the C2 (S-RFF) refinement, by default at production row counts (plan §2 caveat).

    smooth_timing.py run --threads T --out OUT.json [--n-obs N] [--n-tmpl N] [--grid D:c,...] [--data-seed S] [--stub-overlap]
                         [--child-timeout SECONDS]
    smooth_timing.py one --threads T --D D --c C --n-obs N --n-tmpl N --data-seed S      (internal: one config)
    <torch python> smooth_timing.py mlp --threads T --epochs E --out OUT.json [--batch 4096] [--n-hidden 3] [--width 128]

PLAN §2: "M1's host timing must measure the refinement seconds at production rows before the development GO", so
the +50% smooth-fit cap on the GPU line is replaced by a measurement. Each configuration runs in its own fresh
interpreter (``one``) with OMP/OPENBLAS/MKL_NUM_THREADS = T set before numpy loads (srff_refine requires it), so the
peak RSS and the timings are per configuration.

A grid token spl:c times C3' (spl_refine.refine_stay_positive_spl, template-quantile knots) the same way (LR,
SRFF-OVERLAP-1221). --stub-overlap skips the O(N^2) hull LP and records that it did. Without it, the refine module must
take overlap_info (SRFF-OVERLAP-1221's fix, #2485); each row records the decision path (axis_gap, subsample or full),
the subsample size k, its seed and the row count, so a production-size run is also the which-path pre-run.

What it measures, per (D, c): the wall seconds of the whole refine_stay_positive_srff call; inside it, the convex-hull
overlap check (_check_overlap) and the L-BFGS-B solve (seconds, nit and nfev summed over every minimize call, with
the call count, captured by wrapping srff_refine.minimize from here; srff_refine's bytes are not changed); the peak RSS
of the process; and, when threadpoolctl imports, the thread count each loaded BLAS/OpenMP pool reports. mlp gives
per-epoch seconds only when it saw exactly one torch.randperm per epoch.

What it does NOT measure (stated in the output): the 5-D inputs live only at NERSC, so the rows are SYNTHETIC, by
default at the production counts (a run at other counts is labelled REDUCED) (defaults from T0 FULL's fs4-manifest-full.json: the modal pseudo-data experiment has 2,978,984
observed and 310,254 template rows). Observed rows are N(0, I5) at weight 1; template rows are N(0.25, I5) at weights
uniform in [0.1, 0.5]. L-BFGS iteration counts on real rows may differ. The host is not a NERSC node, and T is the
host's thread count, not production's 32.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path

_HERE = Path(__file__).resolve()
_TWO_D = _HERE.parent.parent / "2d-unfolding"
N_OBS = 2978984
N_TMPL = 310254
SEED = 1042
TOL = 1e-10
MAX_ITER = 3000
SPL = 0  # grid token "spl:c" times C3' (spl_refine) instead of an S-RFF width D
GRID = tuple((D, c) for D in (64, 128, 256) for c in (1e-4, 1e-3, 1e-2))
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def synthetic(n_obs: int, n_tmpl: int, data_seed: int):
    import numpy as np

    rng = np.random.default_rng(data_seed)
    obs = rng.standard_normal((n_obs, 5))
    tmpl = rng.standard_normal((n_tmpl, 5)) + 0.25
    feat = np.concatenate([obs, tmpl])
    signed = np.concatenate([np.ones(n_obs), -rng.uniform(0.1, 0.5, n_tmpl)])
    return feat, signed, tmpl


def counts_caveat(n_obs: int, n_tmpl: int) -> str:
    """LR F6: say 'production counts' only when the rows are exactly the T0 FULL S member's counts."""
    if (n_obs, n_tmpl) == (N_OBS, N_TMPL):
        return f"rows are synthetic at production counts ({N_OBS} + {N_TMPL}); real-row iterations may differ"
    return f"rows are synthetic at REDUCED counts ({n_obs} + {n_tmpl}), not production ({N_OBS} + {N_TMPL})"


def blas_threads(threads: int) -> dict:
    """LR F9: what the loaded BLAS/OpenMP pools report, not only what the environment asked for."""
    try:
        from threadpoolctl import threadpool_info
    except ImportError:
        return {"checked": False, "why": "threadpoolctl not importable"}
    info = [{k: pool.get(k) for k in ("user_api", "internal_api", "num_threads", "version")} for pool in threadpool_info()]
    return {"checked": True, "pools": info, "all_match": bool(info) and all(p["num_threads"] == threads for p in info)}


def one(threads: int, D: int, c: float, n_obs: int, n_tmpl: int, data_seed: int, stub_overlap: bool = False) -> dict:
    for var in THREAD_VARS:
        if os.environ.get(var) != str(threads):
            raise SystemExit(f"{var} must be {threads} before numpy loads")
    import resource

    import numpy as np

    sys.path.insert(0, str(_TWO_D))
    feat, signed, tmpl = synthetic(n_obs, n_tmpl, data_seed)
    lam = c * (n_obs + n_tmpl)
    if D == SPL:  # C3' (S-SPL): template-quantile knots, 8 per axis and 4 per pair axis
        import spl_refine as mod
        check_name, refusal = "_require_overlap", mod.SPLRefusal
        kw = dict(axis_knots=mod.template_knots(tmpl, 8), pair_knots=mod.template_knots(tmpl, 4))
        fit = mod.refine_stay_positive_spl
    else:
        import srff_refine as mod
        check_name, refusal = "_check_overlap", mod.SRFFRefusal
        freq, phase = mod.draw_frequencies(5, D, SEED)
        kw = dict(mean=tmpl.mean(axis=0), sd=tmpl.std(axis=0, ddof=0), freq=freq, phase=phase)
        fit = mod.refine_stay_positive_srff
    import inspect

    params = inspect.signature(fit).parameters
    takes_info = "overlap_info" in params or any(v.kind is inspect.Parameter.VAR_KEYWORD for v in params.values())
    if not stub_overlap and not takes_info:
        raise SystemExit(f"{mod.__name__} predates SRFF-OVERLAP-1221's fix (no overlap_info): an unstubbed run would "
                         "take the O(N^2) LP")
    info: dict = {}
    seen: dict = {"module": mod.__name__, "lbfgs_calls": 0, "lbfgs_s": 0.0, "nit": 0, "nfev": 0, "success": True,
                  "messages": []}
    original_min, original_overlap = mod.minimize, getattr(mod, check_name)

    def timed_minimize(*args, **kwargs):  # LR F9: every call is summed and counted, not only the last
        t = time.perf_counter()
        result = original_min(*args, **kwargs)
        seen.update(lbfgs_s=seen["lbfgs_s"] + time.perf_counter() - t, nit=seen["nit"] + int(result.nit),
                    nfev=seen["nfev"] + int(result.nfev), success=seen["success"] and bool(result.success),
                    lbfgs_calls=seen["lbfgs_calls"] + 1)
        seen["messages"].append(str(result.message))  # LR N6: every call's message, not only the last
        return result

    def timed_overlap(*args, **kwargs):
        if stub_overlap:  # SRFF-OVERLAP-1221: the hull LP is O(N^2); skipped, never claimed as checked
            seen["overlap"] = "stubbed (not solved)"
            return None
        t = time.perf_counter()
        try:
            return original_overlap(*args, **kwargs)
        finally:  # LR N6: summed and counted over every call
            seen["overlap_s"] = seen.get("overlap_s", 0.0) + time.perf_counter() - t
            seen["overlap_calls"] = seen.get("overlap_calls", 0) + 1

    mod.minimize = timed_minimize
    setattr(mod, check_name, timed_overlap)
    t0 = time.perf_counter()
    status = "ok"
    try:
        extra = {} if stub_overlap else {"overlap_info": info}
        w, g, frac = fit(feat, signed, **kw, lam=lam, threads=threads, tol=TOL, max_iter=MAX_ITER, **extra)
        seen["frac_clipped"] = float(frac)
    except refusal as exc:
        status = f"refused: {exc}"
    if not stub_overlap:
        seen["overlap_info"] = info  # overlap_path, k, seed, n_rows as the module recorded them
    seen.update(D=D, c=c, lam=lam, total_s=time.perf_counter() - t0, status=status, blas_threads=blas_threads(threads),
                peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0)
    return seen


def run(threads: int, out: Path, n_obs: int, n_tmpl: int, grid, data_seed: int, stub_overlap: bool = False,
        child_timeout=None) -> dict:
    if out.exists():
        raise SystemExit(f"refusing to overwrite {out}")
    env = {**os.environ, **{v: str(threads) for v in THREAD_VARS}}
    rows = []
    for D, c in grid:
        cmd = [sys.executable, "-I", "-B", str(_HERE), "one", "--threads", str(threads), "--D", str(D), "--c", repr(c),
               "--n-obs", str(n_obs), "--n-tmpl", str(n_tmpl), "--data-seed", str(data_seed)]
        cmd += ["--stub-overlap"] if stub_overlap else []
        try:  # a full O(N^2) LP at production rows never ends: a bounded child records that instead of hanging
            proc = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=child_timeout)
        except subprocess.TimeoutExpired as exc:
            tail = exc.stderr.decode() if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            rows.append({"D": D, "c": c, "status": f"child timeout after {child_timeout} s", "stderr_tail": tail[-2000:]})
        else:
            if proc.returncode != 0:
                rows.append({"D": D, "c": c, "status": f"child rc {proc.returncode}", "stderr_tail": proc.stderr[-2000:]})
            else:
                rows.append(json.loads(proc.stdout.strip().splitlines()[-1]))
        print(json.dumps(rows[-1], sort_keys=True), file=sys.stderr, flush=True)
    doc = {"schema": "smooth-timing/1", "synthetic_rows": True, "n_obs": n_obs, "n_tmpl": n_tmpl, "data_seed": data_seed,
           "seed": SEED, "tol": TOL, "max_iter": MAX_ITER, "threads": threads, "overlap_stubbed": stub_overlap,
           "child_timeout_s": child_timeout,
           "host": {"node": platform.node(), "machine": platform.machine(), "cpus": os.cpu_count(),
                    "python": platform.python_version()},
           "production_counts": (n_obs, n_tmpl) == (N_OBS, N_TMPL),
           "caveats": [counts_caveat(n_obs, n_tmpl), "host timing, not a NERSC node; production runs 32 threads"]
                      + (["the _check_overlap hull LP was stubbed (SRFF-OVERLAP-1221: O(N^2)); total_s excludes it"]
                         if stub_overlap else []),
           "overlap_paths": [[r["D"], r["c"], r.get("overlap_info", {}).get("overlap_path")] for r in rows],
           "rows": rows}
    out.write_text(json.dumps(doc, sort_keys=True, indent=1) + "\n")
    return doc


def mlp(threads: int, epochs: int, batch: int, n_hidden: int, width: int, n_obs: int, n_tmpl: int, data_seed: int,
        out: Path) -> dict:
    """C4 (S-MLP, cpu): time `epochs` epochs at production rows; run under a python that has torch."""
    if out.exists():
        raise SystemExit(f"refusing to overwrite {out}")
    for var in THREAD_VARS:
        if os.environ.get(var) != str(threads):
            raise SystemExit(f"{var} must be {threads} before numpy loads")
    import resource

    import numpy as np

    sys.path.insert(0, str(_TWO_D))
    import mlp_refine
    torch = mlp_refine.torch
    torch.set_num_threads(threads)
    feat, signed, tmpl = synthetic(n_obs, n_tmpl, data_seed)
    marks = []
    original_randperm = torch.randperm

    def marked_randperm(*args, **kwargs):  # mlp_refine draws one permutation per epoch
        marks.append(time.perf_counter())
        return original_randperm(*args, **kwargs)

    mlp_refine.torch.randperm = marked_randperm
    t0 = time.perf_counter()
    status = "ok"
    try:
        _, _, frac = mlp_refine.refine_stay_positive_mlp(
            feat, signed, mean=tmpl.mean(axis=0), sd=tmpl.std(axis=0, ddof=0), n_hidden=n_hidden, width=width,
            lr=1e-3, betas=(0.9, 0.999), eps=1e-8, weight_decay=1e-2, epochs=epochs, batch_size=batch, seed=SEED,
            device="cpu")
    except mlp_refine.MLPRefusal as exc:
        status, frac = f"refused: {exc}", float("nan")
    t_end = time.perf_counter()
    mlp_refine.torch.randperm = original_randperm
    marks_ok = len(marks) == epochs  # LR F9: per-epoch figures assume one randperm per epoch; else none are given
    epoch_s = [b - a for a, b in zip(marks, marks[1:])] if marks_ok else []
    median = float(np.median(epoch_s)) if epoch_s else None
    tail_s = t_end - marks[-1] if marks and marks_ok else None  # the last epoch plus the full-batch evaluation
    doc = {"schema": "smooth-timing-mlp/1", "synthetic_rows": True, "n_obs": n_obs, "n_tmpl": n_tmpl,
           "data_seed": data_seed, "seed": SEED, "threads": threads, "torch_threads": torch.get_num_threads(),
           "epochs": epochs, "batch_size": batch, "n_hidden": n_hidden, "width": width, "device": "cpu",
           "status": status, "frac_clipped": float(frac), "epoch_marks": len(marks), "epoch_marks_ok": marks_ok,
           "setup_s": (marks[0] - t0) if marks else None, "blas_threads": blas_threads(threads),
           "production_counts": (n_obs, n_tmpl) == (N_OBS, N_TMPL),
           "epoch_s": epoch_s, "median_epoch_s": median, "tail_s": tail_s,
           "eval_s_est": (tail_s - median) if median is not None else None, "total_s": t_end - t0,
           "peak_rss_mib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0,
           "versions": {"torch": torch.__version__, "numpy": np.__version__, "python": platform.python_version()},
           "host": {"node": platform.node(), "machine": platform.machine(), "cpus": os.cpu_count()},
           "caveats": [counts_caveat(n_obs, n_tmpl), "host timing, not a NERSC node",
                       "optimizer settings are placeholders (lr 1e-3, AdamW defaults, weight decay 1e-2); "
                       "per-epoch cost does not depend on them"]}
    out.write_text(json.dumps(doc, sort_keys=True, indent=1) + "\n")
    return doc


def parse_grid(text: str):
    grid = []
    for item in text.split(","):
        D, _, c = item.partition(":")
        grid.append((SPL if D == "spl" else int(D), float(c)))
    return tuple(grid)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    o = sub.add_parser("one")
    m = sub.add_parser("mlp")
    m.add_argument("--epochs", type=int, required=True)
    m.add_argument("--batch", type=int, default=4096)
    m.add_argument("--n-hidden", type=int, default=3)
    m.add_argument("--width", type=int, default=128)
    m.add_argument("--out", type=Path, required=True)
    for p in (r, o, m):
        p.add_argument("--threads", type=int, required=True)
        p.add_argument("--n-obs", type=int, default=N_OBS)
        p.add_argument("--n-tmpl", type=int, default=N_TMPL)
        p.add_argument("--data-seed", type=int, default=20261221)
    r.add_argument("--out", type=Path, required=True)
    for p in (r, o):
        p.add_argument("--stub-overlap", action="store_true")
    r.add_argument("--grid", type=parse_grid, default=GRID)
    r.add_argument("--child-timeout", type=float, default=None, help="seconds per configuration (unbounded if omitted)")
    o.add_argument("--D", type=int, required=True)
    o.add_argument("--c", type=float, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "mlp":
        mlp(a.threads, a.epochs, a.batch, a.n_hidden, a.width, a.n_obs, a.n_tmpl, a.data_seed, a.out)
    elif a.cmd == "one":
        print(json.dumps(one(a.threads, a.D, a.c, a.n_obs, a.n_tmpl, a.data_seed, a.stub_overlap), sort_keys=True))
    else:
        run(a.threads, a.out, a.n_obs, a.n_tmpl, a.grid, a.data_seed, a.stub_overlap, a.child_timeout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
