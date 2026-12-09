#!/usr/bin/env python3
"""Fix study step (ii): the divergence test's traced unfolds. One unfold per process through RS1's A0 path.

Declaration: docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/
FIX-STUDY-DECLARATION.md rev 1.1 (§1.3 G0 and G1, §2), bound by DECISION-20261209f.

    fs_divergence_probe.py run [--workdir DIR] -- <s5p_numerics.py arguments, ONE pair of -:-, -:1, -:2, -:3>
    fs_divergence_probe.py tasks --out TSV --npz P --bkg P --expect-npz-sha256 H --expect-bkg-sha256 H --runs DIR

``run`` installs the tracer and calls ``estimator_stability_probe.main`` as FD-STAB's ``control`` stability path,
unchanged, exactly as RS1's A0 arm did (``rounding_mechanism_probe.main``). The bound pipeline modules are byte-equal to
RS1's deploy, so G0 (a) can compare this run's base with RS1's pinned A0 base bitwise. Every rebinding is a pass-through
of a name the bound code resolves at call time:

* ``omnifold_nn_core.make_estimators``: each loop estimator is wrapped (``Traced``). At each fit it records the matrix
  digest, the label and weight digests, the estimator's identity parameters and the model text. At the role's first fit
  of a matrix it records every fit row's bin index per feature by PILOT-FB G3(a)'s route: rebuild a Dataset from the
  captured matrix and the estimator's own Dataset parameters, then ``Dataset._dump_text`` (``fb_pilot_gates``, imported
  unchanged). A later fit of a byte-identical matrix with the same Dataset parameters reuses that partition, because the
  mapper is a deterministic function of the matrix and the parameters (declaration §2.2). Each split's threshold is
  also recorded in bin space: the largest training-row bin index on its feature at or below the threshold;
* ``s5n_pseudo.recorded_classifier``: the refinement's classifier is wrapped the same way;
* ``s5n_pseudo.refinement_evidence``: the refinement's operands g, 2g - 1, the clipped count and w_ref, as raw float64;
* ``s5p_numerics.unfold_one``: the unfold runs through ``s5e_trace.traced_unfold`` (as RS1's A0), whose callback gives
  the loop's own new_w (clf1's clipped odds on pass_reco, the regressor's raw predictions elsewhere), w_pull and w_push,
  and which checks its own rebuild bitwise;
* ``s5p_numerics.jittered``: J, the jitter witness. Each jittered source array must differ from the base's and equal
  an independent call of the bound jitter;
* ``s5n_pseudo.write_product``: the trace goes to ``<product stem>.div/`` with its own SHA256SUMS, and the product's meta
  gains a ``fix_study_divergence`` block;
* ``argparse.ArgumentParser.parse_args``: the runner's arguments must be RS1's declared A0 stability input
  (``rounding_mechanism_probe.check_namespace``) with exactly one of this step's four pairs.

MEASURES: one traced unfold. CANNOT AUTHORIZE: a reading (``fs_divergence_analyze.py`` evaluates G0 and G1), a
mechanism, or any change to the estimator.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import estimator_stability_probe as esp  # noqa: E402
import fb_pilot_gates as G  # noqa: E402
import omnifold_nn_core as onc  # noqa: E402
import rounding_mechanism_probe as rmp  # noqa: E402
import s5e_trace  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_numerics  # noqa: E402

SCHEMA = "fix-study-divergence/1"
PAIRS = ("-:-", "-:1", "-:2", "-:3")
TASKS = (("fs2_base_a", "-:-"), ("fs2_base_b", "-:-"), ("fs2_j1", "-:1"), ("fs2_j2", "-:2"), ("fs2_j3", "-:3"))
TAG = "fs2"
IDENTITY_KEYS = ("n_estimators", "num_leaves", "learning_rate", "random_state", "max_bin", "bin_construct_sample_cnt",
                 "deterministic", "force_row_wise", "num_threads", "min_child_samples", "min_data_in_bin",
                 "forcedbins_filename", "objective")
TREE_KEYS = ("num_leaves", "split_feature", "threshold", "decision_type", "left_child", "right_child", "leaf_value")


class Refusal(RuntimeError):
    pass


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def array_digest(a) -> dict:
    a = np.ascontiguousarray(np.asarray(a))
    return {"sha256": sha256_bytes(a.tobytes()), "dtype": str(a.dtype), "shape": list(a.shape)}


def model_trees(model_text: str) -> list:
    """Per tree, the model text's own lines for TREE_KEYS, verbatim (thresholds are written at {:.17g})."""
    trees, cur = [], None
    for ln in model_text.splitlines():
        if ln.startswith("Tree="):
            cur = {}
            trees.append(cur)
        elif ln.startswith("end of trees"):
            cur = None
        elif cur is not None and "=" in ln:
            k, v = ln.split("=", 1)
            if k in TREE_KEYS:
                cur[k] = v
    return trees


def sorted_columns(X: np.ndarray, bins: np.ndarray) -> tuple[list, list]:
    """Per feature, the training values sorted (as float64) and their bin indices in the same order."""
    X = np.asarray(X)
    order = [np.argsort(X[:, f], kind="stable") for f in range(X.shape[1])]
    return ([X[order[f], f].astype(np.float64) for f in range(X.shape[1])],
            [np.asarray(bins)[order[f], f] for f in range(X.shape[1])])


def threshold_bins(trees: list, cols: tuple[list, list]) -> list:
    """Per tree, each split's threshold in bin space: max{bin[i, f] : X[i, f] <= threshold}, -1 if no row is at or below.
    The bin mapper is monotone in the value, so this is the last bin a split sends left on the training rows."""
    xs, bs = cols
    out = []
    for t in trees:
        if "split_feature" not in t:
            out.append([])
            continue
        feats = [int(v) for v in t["split_feature"].split()]
        ths = [float(v) for v in t["threshold"].split()]
        row = []
        for f, th in zip(feats, ths):
            k = int(np.searchsorted(xs[f], th, side="right")) - 1
            row.append(int(bs[f][k]) if k >= 0 else -1)
        out.append(row)
    return out


class Trace:
    """One product's trace, written under ``<stem>.div/`` once the product is written."""

    def __init__(self, workdir: Path | None):
        self.workdir = workdir
        self.reset()

    def reset(self):
        self.seed = None
        self.order = 0
        self.iteration = 0
        self.fits: list = []
        self.files: dict = {}          # name -> bytes or ndarray
        self.matrices: dict = {}       # role -> {"sha": ..., "bins_file": ..., "params": ..., "X": ..., "bins": ...}
        self.scored: dict = {}         # role -> sha of the first scored matrix (later calls must match or are kept too)
        self.operands: dict = {}
        self.J: dict | None = None
        self.timing: dict = {"gate_seconds": 0.0}

    def bins_for(self, role: str, X: np.ndarray, params: dict) -> tuple[str, np.ndarray]:
        dig = array_digest(X)
        dsp = G.dataset_params(params)
        prev = self.matrices.get(role)
        if prev is not None and prev["digest"] == dig and prev["dataset_params"] == dsp:
            return prev["bins_file"], prev["bins"]
        t0 = time.time()
        import lightgbm as lgb
        ds = lgb.Dataset(np.asarray(X), label=np.zeros(X.shape[0]), params=dsp, free_raw_data=True).construct()
        import tempfile
        with tempfile.TemporaryDirectory(dir=self.workdir) as d:
            p = Path(d) / "dump.txt"
            ds._dump_text(str(p))
            bins = G.parse_dump(p, X.shape[1])
        if bins.shape != X.shape:
            raise Refusal(f"{role}: the dump has {bins.shape} indices for a {X.shape} matrix")
        bins = bins.astype(np.uint16 if bins.max() < 65535 else np.int64)
        name = f"bins_{role}_{len([k for k in self.files if k.startswith(f'bins_{role}_')])}.npy"
        self.files[name] = bins
        self.matrices[role] = {"digest": dig, "dataset_params": dsp, "bins_file": name, "bins": bins,
                               "cols": sorted_columns(X, bins)}
        self.timing["gate_seconds"] += time.time() - t0
        return name, bins

    def on_fit(self, role: str, est, X, y, w):
        params = est.get_params()
        X = np.asarray(X)
        bins_file, bins = self.bins_for(role, X, params)
        self._pending = {"role": role, "X": X, "bins": bins, "bins_file": bins_file, "params": params,
                         "y": array_digest(y), "w": None if w is None else array_digest(np.asarray(w, np.float64))}

    def after_fit(self, role: str, booster):
        p = self._pending
        text = booster.model_to_string()
        trees = model_trees(text)
        it = 0 if role == "ref" else self.iteration + (1 if role == "clf1" else 0)
        if role == "clf1":
            self.iteration += 1
        name = f"model_{self.order:02d}_{role}_k{it}.txt.gz"
        self.files[name] = gzip.compress(text.encode(), mtime=0)
        self.fits.append({
            "order": self.order, "role": role, "iteration": it, "matrix": array_digest(p["X"]),
            "bins_file": p["bins_file"], "labels": p["y"], "weights": p["w"],
            "identity": {k: p["params"].get(k) for k in IDENTITY_KEYS if k in p["params"]},
            "dataset_params": G.dataset_params(p["params"]), "model_file": name,
            "model_sha256": sha256_bytes(text.encode()), "n_trees": len(trees),
            "threshold_bins": threshold_bins(trees, self.matrices[role]["cols"]), "scored": []})
        self.order += 1
        self._pending = None

    def on_score(self, role: str, X):
        X = np.asarray(X)
        dig = array_digest(X)
        fit = next((f for f in reversed(self.fits) if f["role"] == role), None)
        if fit is None:
            raise Refusal(f"{role} scored before any fit")
        name = next((k for k, v in self.scored.items() if v == dig["sha256"] and k.startswith(f"scored_{role}_")), None)
        if name is None:
            name = f"scored_{role}_{len([k for k in self.scored if k.startswith(f'scored_{role}_')])}.npy"
            self.scored[name] = dig["sha256"]
            self.files[name] = np.array(X, copy=True)
        fit["scored"].append({"file": name, **dig})


class Traced:
    """Pass-through estimator: the trace sees every fit and every scoring call."""

    def __init__(self, base, role: str, trace: Trace):
        self.base, self.role, self.trace = base, role, trace

    @property
    def booster_(self):
        return getattr(self.base, "booster_", None)

    def get_params(self, deep: bool = True):
        return self.base.get_params(deep)

    def set_params(self, **params):
        self.base.set_params(**params)
        return self

    def fit(self, X, y, sample_weight=None):
        self.trace.on_fit(self.role, self.base, X, y, sample_weight)
        self.base.fit(X, y, sample_weight=sample_weight)
        self.trace.after_fit(self.role, self.base.booster_)
        return self

    def predict_proba(self, X):
        self.trace.on_score(self.role, X)
        return self.base.predict_proba(X)

    def predict(self, X):
        self.trace.on_score(self.role, X)
        return self.base.predict(X)


class LoopRecorder:
    """``s5e_trace.traced_unfold``'s recorder: the loop's own operands per iteration, as raw float64."""

    def __init__(self, trace: Trace, unf_in: dict):
        self.trace = trace
        m = np.asarray(unf_in["pass_truth"], bool)
        trace.files["pass_reco.npy"] = np.asarray(unf_in["pass_reco"], bool)[m]

    def on_iteration(self, k, w_pull, w_push, new_w):
        for name, a in (("new_w", new_w), ("w_pull", w_pull), ("w_push", w_push)):
            self.trace.files[f"op_{name}_k{k}.npy"] = np.array(a, dtype=np.float64, copy=True)

    def finish(self, unf_in, tracer):
        self.trace.operands["loop_checks"] = dict(tracer.checks)
        self.trace.operands["iterations"] = int(tracer.k)


def check_args(ns) -> str | None:
    why = rmp.check_namespace(ns, "A0")
    if why:
        return why
    pairs = s5p_numerics.parse_pairs(getattr(ns, "pairs", ""))
    allowed = set(s5p_numerics.parse_pairs(",".join(PAIRS)))
    if len(pairs) != 1 or pairs[0] not in allowed:
        return f"one pair per process, one of {','.join(PAIRS)}"
    return None


def write_trace(trace: Trace, d: Path) -> str:
    """Write every trace file and a SHA256SUMS over them; returns SHA256SUMS's own digest."""
    d.mkdir(parents=True, exist_ok=False)
    sums = []
    for name in sorted(trace.files):
        v = trace.files[name]
        p = d / name
        if isinstance(v, np.ndarray):
            with open(p, "wb") as fh:
                np.save(fh, v, allow_pickle=False)
        else:
            p.write_bytes(v)
    record = {"schema": SCHEMA, "jitter_seed": trace.seed, "fits": trace.fits, "operands": trace.operands,
              "J": trace.J}
    (d / "trace.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\n")
    for p in sorted(d.iterdir()):
        h = hashlib.sha256()
        with open(p, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 22), b""):
                h.update(block)
        sums.append(f"{h.hexdigest()}  {p.name}")
    text = "\n".join(sums) + "\n"
    (d / "SHA256SUMS").write_text(text)
    (d / "timing.json").write_text(json.dumps(trace.timing) + "\n")  # not under SHA256SUMS: never compared
    return sha256_bytes(text.encode())


@contextmanager
def install(workdir: Path | None = None):
    """Rebind for one invocation; restore on exit. Yields the trace."""
    here = rmp.sha256_path(Path(__file__).resolve())
    st = {"checked": False}
    if workdir is not None:
        Path(workdir).mkdir(parents=True, exist_ok=True)
    trace = Trace(workdir)
    saved = {"jittered": s5p_numerics.jittered, "unfold_one": s5p_numerics.unfold_one,
             "make_estimators": onc.make_estimators, "recorded_classifier": s5n_pseudo.recorded_classifier,
             "refinement_evidence": s5n_pseudo.refinement_evidence, "write_product": s5n_pseudo.write_product,
             "parse_args": argparse.ArgumentParser.parse_args}
    o = dict(saved)

    def jittered(inputs, bkg, seed):
        trace.seed = seed
        ji, jb = o["jittered"](inputs, bkg, seed)
        if seed is not None:
            edges = inputs["edges"]
            rec = {}
            for k, got, src in [(k, ji[k], inputs[k]) for k in s5p_numerics.COORD_KEYS] + \
                               [("bkg_reco", jb["bkg_reco"], bkg["bkg_reco"])]:
                again = s5e_trace.jitter_coords(src, seed, edges)
                base = np.asarray(src, np.float32).astype(np.float64)
                rec[k] = {"equals_bound_rebuild": bool(np.array_equal(got, again)),
                          "n_moved": int((np.asarray(got) != base).sum()), "digest": array_digest(got)["sha256"]}
            trace.J = {"pass": all(r["equals_bound_rebuild"] and r["n_moved"] > 0 for r in rec.values()), "arrays": rec}
        return ji, jb

    def make_estimators(kind, nvars, seed=None):
        ests = o["make_estimators"](kind, nvars, seed=seed)
        return tuple(Traced(e, r, trace) for e, r in zip(ests, ("clf1", "clf2", "reg")))

    @contextmanager
    def recorded_classifier(u2d, record):
        with o["recorded_classifier"](u2d, record):
            inner = u2d._make_bkg_classifier

            def factory(estimator, params, device):
                return Traced(inner(estimator, params, device), "ref", trace)

            u2d._make_bkg_classifier = factory
            try:
                yield
            finally:
                u2d._make_bkg_classifier = inner

    def refinement_evidence(signed_w, w_ref, g, frac, params, seconds):
        g = np.asarray(g, np.float64)
        factor = 2.0 * g - 1.0
        trace.files["op_ref_signed_w.npy"] = np.array(signed_w, dtype=np.float64, copy=True)
        trace.files["op_ref_g.npy"] = np.array(g, copy=True)
        trace.files["op_ref_factor.npy"] = factor
        trace.files["op_ref_w_ref.npy"] = np.array(w_ref, dtype=np.float64, copy=True)
        trace.operands["ref_n_clipped"] = int((factor < 0.0).sum())
        trace.operands["ref_frac_clipped"] = float(frac)
        return o["refinement_evidence"](signed_w, w_ref, g, frac, params, seconds)

    def unfold_one(exp, dtype, seed, threads, iters, unfold_fn=None):
        def traced(unf_in, config, eseed, thr, it):
            rec = LoopRecorder(trace, unf_in)
            xs, params, _ = s5e_trace.traced_unfold(unf_in, rec, eseed, thr, it)
            return xs, params
        return o["unfold_one"](exp, dtype, seed, threads, iters, unfold_fn=traced)

    def write_product(out, arrays, meta):
        if not st["checked"]:
            raise Refusal("refusing to write: the runner's arguments were never checked by the fix-study probe")
        if trace.seed is not None and not (trace.J or {}).get("pass"):
            raise Refusal(f"JITTER NOT APPLIED: {json.dumps(trace.J)}")
        out = Path(out)
        div = out.with_name(out.name[:-4] + ".div")
        tmp = out.with_name(out.name[:-4] + f".div.partial-{os.getpid()}")
        if div.exists() or tmp.exists():
            raise Refusal(f"refusing: {div} exists")
        trace.files["xsec_flat.npy"] = np.asarray(arrays["xsec_flat"])
        sums = write_trace(trace, tmp)
        block = {"schema": SCHEMA, "jitter_seed": trace.seed, "code_sha256": here, "trace_sha256sums": sums,
                 "n_fits": len(trace.fits)}
        rc = o["write_product"](out, arrays, {**meta, "fix_study_divergence": block})
        if rc == 0:
            os.replace(tmp, div)
        else:
            shutil.rmtree(tmp)
        trace.reset()
        return rc

    def parse_args(self, args=None, namespace=None):
        ns = o["parse_args"](self, args, namespace)
        if hasattr(ns, "pairs") and hasattr(ns, "construction"):  # the runner's parser, not another
            why = check_args(ns)
            if why:
                print(f"refusing: {why}", file=sys.stderr)
                raise SystemExit(2)
            st["checked"] = True
        return ns

    s5p_numerics.jittered, s5p_numerics.unfold_one = jittered, unfold_one
    onc.make_estimators, s5n_pseudo.recorded_classifier = make_estimators, recorded_classifier
    s5n_pseudo.refinement_evidence, s5n_pseudo.write_product = refinement_evidence, write_product
    argparse.ArgumentParser.parse_args = parse_args
    try:
        yield trace
    finally:
        s5p_numerics.jittered, s5p_numerics.unfold_one = saved["jittered"], saved["unfold_one"]
        onc.make_estimators, s5n_pseudo.recorded_classifier = saved["make_estimators"], saved["recorded_classifier"]
        s5n_pseudo.refinement_evidence = saved["refinement_evidence"]
        s5n_pseudo.write_product = saved["write_product"]
        argparse.ArgumentParser.parse_args = saved["parse_args"]


def task_lines(a) -> list[str]:
    st = rmp.STABILITY
    lines = ["# id\tunfolds\tscript\targv (FIX-STUDY-DECLARATION.md §2.1)"]
    for tid, pair in TASKS:
        argv = ["run", "--workdir", str(Path(a.runs) / "tmp" / tid), "--",
                "--npz", str(a.npz), "--bkg", str(a.bkg), "--expect-npz-sha256", a.expect_npz_sha256,
                "--expect-bkg-sha256", a.expect_bkg_sha256, "--config", "R", "--iters", str(st["iters"]),
                "--threads", str(st["threads"]), "--construction", "pseudo", "--truth", st["truth"],
                "--amplitude", str(st["amplitude"]), "--eavail-ratio", st["ratio"],
                "--pseudo-seed", str(st["pseudo_seed"]), f"--pairs={pair}", "--tag", TAG,
                "--out", str(Path(a.runs) / tid)]
        lines.append("\t".join([tid, "1", "fs_divergence_probe.py", *argv]))
    return lines


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["tasks"]:
        ap = argparse.ArgumentParser(prog="fs_divergence_probe.py tasks", allow_abbrev=False)
        for opt in ("--out", "--npz", "--bkg", "--runs"):
            ap.add_argument(opt, type=Path, required=True)
        ap.add_argument("--expect-npz-sha256", required=True)
        ap.add_argument("--expect-bkg-sha256", required=True)
        a = ap.parse_args(argv[1:])
        lines = task_lines(a)
        a.out.write_text("\n".join(lines) + "\n")
        print(json.dumps({"tasks": len(lines) - 1, "unfolds": len(lines) - 1}))
        return 0
    if argv[:1] != ["run"] or "--" not in argv:
        print("usage: fs_divergence_probe.py run [--workdir DIR] -- <args>", file=sys.stderr)
        return 2
    cut = argv.index("--")
    ap = argparse.ArgumentParser(prog="fs_divergence_probe.py run", allow_abbrev=False)
    ap.add_argument("--workdir", type=Path, default=None, help="where the bin-index dumps are written and removed")
    a = ap.parse_args(argv[1:cut])
    if a.workdir is not None:
        a.workdir.mkdir(parents=True, exist_ok=True)
    try:
        with install(a.workdir):
            return esp.main(["--candidate", "control", "stability", "--", *argv[cut + 1:]])
    except Refusal as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
