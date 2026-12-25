#!/usr/bin/env python3
"""One run of the loop tests: ``s5p_nullexp.main``, unchanged, with the change that the task's kind names (``lp_design.KINDS``).

    lp_probe.py run --task ID --run-dir DIR --code SHA256 -- <s5p_nullexp arguments>      (a queue line)

As in ``met_probe`` and ``lt_probe``, ``install`` rebinds for this one call the runner's parse (every check on its arguments and
files runs there), ``build_pseudo`` (the fake data: no background, more columns, more protons, another start), ``unfold_one``
(the traced unfold with ``lp_arms``) and ``write_product``, and puts everything back.

THE PRODUCT, ``<run dir>/runs/<kind>/<truth>/<task>.npz``: ``met_probe``'s arrays (its docstring names them) with K the kind's
iterations, and ``xs_k5`` and ``xs_k10`` for the kinds that get that far. For the kinds with another start, the arrays of the
unfolded half (``wt_*``, ``wtr_*``, X16_*) belong to that start; ``xtrue_flat`` never does. ``meta`` has the runner's record and
the block ``lp``: the task, its settings, the inputs' and the code's sha256, and what was read back from the fitted models.

MEASURES: the declared products. CANNOT AUTHORIZE: a reading (lp_read.py), a change of the method, or a run. It prints only what
the runner prints: the file's name, its return code and the seconds.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import traceback
import types
from contextlib import contextmanager
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for _p in (HERE, ND, ND / "tier3", ND / "pv-ladder", ND / "prior_retention", ND / "missed_event", ND / "larger_trees"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import met_probe as M  # noqa: E402  (the 139.57 MeV inputs, their pins, staging, comparisons)
import lp_arms as LA  # noqa: E402
import lp_design as D  # noqa: E402
import lt_probe as L  # noqa: E402  (its projection, sums and memory helpers)

MA, P, T, esp = M.MA, M.P, M.T, M.esp
Refused, sha256_path, read_json = M.Refused, M.sha256_path, M.read_json
Task, KINDS = D.Task, D.KINDS
SCHEMA = "loop-tests/1"
FROM_ONE = 1e-12  # control 5 at the unchanged simulation with true weights (the declaration's record, 25 December 2026)
TECHNICAL = 75  # after an I/O or memory error: the only exit code, besides a signal's, after which a run may be repeated
OLD_GIBUU = "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json"
CODE_PINS = {**M.CODE_PINS,
             "nd-unfolding/missed_event/met_arms.py": "7b2b5a99f9eee14a175437534f14623e4e36c03fb1c708b607d75d4db943f8ba",
             "nd-unfolding/missed_event/met_probe.py": "4d00435559d1ed1e3bc68c30d65847875540a3f74ff882aaa057ab33041359f2",
             OLD_GIBUU: "c001dce873f2a758b0f62c1a8abc5c39a7bafdab4025429e350dbadd1bd8638b"}
CODE_PINS["nd-unfolding/larger_trees/lt_read.py"] = "eab3716220882b72d6db24bd7f6bc7f7ca52fe8998004581f516994df97443c9"  # the reader's projection
CODE_PINS["nd-unfolding/larger_trees/spectra_sigma.json"] = "8e342eaf3c55ab8ada46a752564a2f229f848b963e4a81ff958fb5390a89fd9e"
CODE_PINS["nd-unfolding/larger_trees/lt_probe.py"] = "b9eac3f7d5afd229375adfbec213e615c323494f57200f65f6a4a56459058069"
CLOUDS = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_pc_fullcloud.npz"  # the only name there we may open
CLOUDS_SHA256 = "e61249d25fec83005a2d9e14c9d0cde09522c307e31af83124ce7c501658dbf2"  # the receipt of job 58796643, 23 September 2026
READERS = ("lp_read.py", "lp_rules.py")  # their sums go into the manifest, before the first product exists
OWN_CODE = ("lp_arms.py", "lp_design.py", "lp_prep.py", "lp_probe.py", "net_estimator.py")
SOURCES = M.SOURCES
RATIO_ROLE = {"gibuu": "ratio_gibuu", "nuwro": "ratio_nuwro", "genie_mec": "ratio_genie_mec"}
THREADS, ESTIMATOR_SEED = 32, 42
EXTRAS = "prep/extras.npz"  # lp_prep's output, under the run folder; its sha256 lies beside it
_FROM_EXTRAS = ("clusters", "shuffled")


# ------------------------------------------------------------------------------------------- what a task needs
def alternative(truth: str) -> dict | None:
    """A truth's file, kind and strength for the runner; None if the runner sees the starting simulation. "protons" is one of
    those: ``install`` puts its weights in, because the runner knows no such truth."""
    if truth in (D.NOMINAL, "protons"):
        return None
    if truth == "gibuu_old":
        return {"role": None, "path": OLD_GIBUU, "kind": "eavail_shape", "amp": 1.0, "sha256": CODE_PINS[OLD_GIBUU]}
    what, kind, amp = M.ALTERNATIVE[truth]
    staged = what in {e["role"] for e in SOURCES}
    return {"role": what if staged else None, "path": what, "kind": kind, "amp": amp,
            "sha256": M.pin_of(what) if staged else CODE_PINS[what]}


def needs_extras(t: Task) -> bool:
    return t.truth == "protons" or KINDS[t.kind]["extra"] in _FROM_EXTRAS


def product_path(runs: Path, t: Task) -> Path:
    return Path(runs) / t.kind / t.truth / f"{t.tid}.npz"


def runner_argv(run_dir: Path, t: Task) -> list[str]:
    """The runner's noise-free line for this split, with this task's iterations, truth and output."""
    stage, runs = Path(run_dir) / "stage", Path(run_dir) / "runs"
    at = {e["role"]: stage / e["name"] for e in SOURCES}
    a = types.SimpleNamespace(npz=at["of_inputs_5d"], bkg=at["bkg_dump"], bank=at["bank_cv"].parent, runs=runs,
                              detector_dir=stage / "no-detector-band-is-drawn",
                              expect_npz_sha256=M.pin_of("of_inputs_5d"), expect_bkg_sha256=M.pin_of("bkg_dump"))
    argv = P.runner_argv(a, "B0", "nominal", t.seed)
    for opt, value in (("--iters", str(KINDS[t.kind]["iters"])), ("--tag", f"lp_{t.kind}_{t.truth}"),
                       ("--out", str(runs / t.kind / t.truth))):
        T._set(argv, opt, value)
    alt = alternative(t.truth)
    if alt is not None:
        argv += ["--alternative", str(at.get(alt["role"], alt["path"])), "--alternative-truth", alt["kind"],
                 "--alternative-amplitude", str(alt["amp"])]
    return argv


def own_digest() -> str:
    return hashlib.sha256("".join(sha256_path(HERE / n) for n in OWN_CODE).encode()).hexdigest()


def code_digests() -> dict[str, str]:
    return {**CODE_PINS, **{f"nd-unfolding/loop_tests/{n}": sha256_path(HERE / n) for n in OWN_CODE}}


# ------------------------------------------------------------------------------------------- the checks of one run
def check_stage(rec: dict) -> dict[str, Path]:
    files = {e["role"]: e for e in rec["files"]}
    if rec.get("declaration_sha256") != D.DECLARATION_SHA256 or len(files) != len(rec["files"]) or \
            set(files) != {e["role"] for e in SOURCES}:
        raise Refused("the stage record is not this study's")
    for e in SOURCES:
        got = files[e["role"]]
        if got["sha256"] != e["sha256"] or Path(got["copy"]) != Path(rec["dest"]) / e["name"]:
            raise Refused(f"the stage record's {e['role']} is not the pinned 139.57 MeV file")
    return {role: Path(e["copy"]) for role, e in files.items()}


def check_namespace(ns, t: Task, run_dir: Path) -> str | None:
    """The refusal, decided on the runner's own parsed arguments."""
    k, alt = KINDS[t.kind], alternative(t.truth)
    want = {"config": "R", "expectation": True, "no_nuisance": True, "mc_fraction": "half", "iters": k["iters"], "capacity": None,
            "pseudo_seeds": f"{t.seed}:{t.seed}", "estimator_seed": ESTIMATOR_SEED, "threads": THREADS,
            "expect_npz_sha256": M.pin_of("of_inputs_5d"), "expect_bkg_sha256": M.pin_of("bkg_dump"),
            "hypothesis": Path(M.HYPOTHESIS), "alternative_truth": alt and alt["kind"],
            "alternative_amplitude": alt["amp"] if alt else 1.0}
    bad = sorted(n for n, v in want.items() if getattr(ns, n, "missing") != v)
    if (getattr(ns, "alternative", None) is None) != (alt is None):
        bad.append("alternative")
    if Path(ns.out) / f"{ns.tag}_s{t.seed}.npz" != product_path(Path(run_dir) / "runs", t):
        bad.append("out or tag")
    return f"{t.tid}: not the declared {', '.join(bad)}" if bad else None


def input_pins(t: Task) -> dict[str, str | None]:
    alt, start = alternative(t.truth), KINDS[t.kind]["start"]
    return {**{r: M.pin_of(r) for r in ("of_inputs_5d", "bkg_dump", "bank_cv")}, "hypothesis": CODE_PINS[M.HYPOTHESIS],
            "alternative": alt and alt["sha256"], "start": start and M.pin_of(RATIO_ROLE[start])}


def check_files(ns, t: Task, copies: dict[str, Path]) -> None:
    """Every input is the staged copy, or the committed file, that carries its pin. The runner itself hashes the two largest."""
    alt, start, pins = alternative(t.truth), KINDS[t.kind]["start"], input_pins(t)
    where = {"of_inputs_5d": (ns.npz, copies["of_inputs_5d"]), "bkg_dump": (ns.bkg, copies["bkg_dump"]),
             "bank_cv": (ns.bank / "cv.npz", copies["bank_cv"]), "hypothesis": (ns.hypothesis, REPO / M.HYPOTHESIS)}
    if alt is not None:
        where["alternative"] = (ns.alternative, copies[alt["role"]] if alt["role"] else REPO / alt["path"])
    if start:
        where["start"] = (copies[RATIO_ROLE[start]],) * 2
    for role, (got, want) in where.items():
        if Path(got).resolve() != Path(want).resolve():
            raise Refused(f"{role}: {got} is not the staged or committed file")
        if role not in ("of_inputs_5d", "bkg_dump") and sha256_path(Path(got)) != pins[role]:
            raise Refused(f"{role}: {got} is not its pinned file")


def load_extras(run_dir: Path, events: int) -> dict:
    """lp_prep's arrays, from the bytes whose sha256 the job wrote beside them; control 3 must have passed."""
    f = Path(run_dir) / EXTRAS
    try:
        want = f.with_name(f.name + ".sha256").read_text().split()[0]
        if sha256_path(f) != want:
            raise Refused("the cluster summaries are not the file that the preparation wrote")
        with np.load(f, allow_pickle=False) as z:
            out = {"clusters": z["clusters"], "n_protons": z["n_protons"], "record": json.loads(str(z["record"])), "sha256": want}
    except (OSError, IndexError, KeyError) as e:
        raise Refused(f"the cluster summaries can't be read ({type(e).__name__})") from None
    if out["record"].get("same_events") is not True or out["record"].get("events_sha256") != M.pin_of("of_inputs_5d"):
        raise Refused("control 3 has not passed on this event file")
    if len(out["clusters"]) != events or len(out["n_protons"]) != events:
        raise Refused("the cluster summaries have another number of events")
    return out


def net_maker(kind: dict):
    """A function that makes a new network with the declared settings, or None."""
    if kind["net"] is None:
        return None
    name, seed = kind["net"]
    n, c = D.NETS[name], D.NET_COMMON
    from net_estimator import NetEstimator
    return lambda: NetEstimator(regression=kind["last"] == "net_regression", layer_sizes=n["layers"], activation=c["activation"],
                                epochs=n["epochs"], batch_size=c["batch_size"], lr=n["learning_rate"],
                                final_lr=n["final_learning_rate"], validation_fraction=c["validation_share"],
                                patience=n["patience"], seed=seed, num_threads=D.NET_THREADS)


# ------------------------------------------------------------------------------------------- the product
def product_arrays(kind: str) -> dict:
    """Every array of a kind's product: name -> (i or f, shape)."""
    k, out = KINDS[kind], dict(M.RUNNER_ARRAYS)
    if k["traced"]:
        out.update(M.TRACE_ARRAYS)
        out.update({f"xs_k{n}": ("f", (M._F,)) for n in (5, 10) if n <= k["iters"]})
    size = {M._F: M.N_FINE, M._K: k["iters"]}
    return {n: (what, tuple(size.get(x, x) for x in shape)) for n, (what, shape) in out.items()}


def array_problem(arrays, kind: str) -> str | None:
    want = product_arrays(kind)
    if set(arrays) != set(want):
        return f"the product's arrays are not the documented ones: {sorted(set(arrays) ^ set(want))}"
    for n, (what, shape) in want.items():
        x = np.asarray(arrays[n])
        if x.shape != shape or x.dtype != (np.int64 if what == "i" else np.float64) or not np.all(np.isfinite(x)):
            return f"{n} is not a finite {what}8 array of shape {shape}"
    return None


def block(t: Task, evidence, more: dict) -> dict:
    return {"schema": SCHEMA, "declaration_sha256": D.DECLARATION_SHA256, "kind": t.kind, "truth": t.truth, "seed": t.seed,
            "settings": json.loads(json.dumps(KINDS[t.kind])), "input_sha256": input_pins(t), "code_sha256": code_digests(),
            "evidence": evidence, **more}


# ------------------------------------------------------------------------------------------- one run
@contextmanager
def install(t: Task, run_dir: Path, stage_rec: dict):
    import s5c_pseudo
    import s5e_trace
    import s5n_pseudo
    import s5p_numerics as N
    k, copies = KINDS[t.kind], check_stage(stage_rec)
    state = {"checked": False, "builds": 0, "unfolds": 0, "r_A": None, "trace": {}, "evidence": None, "more": {}}
    saved = [(argparse.ArgumentParser, "parse_args", argparse.ArgumentParser.parse_args),
             (s5n_pseudo, "build_pseudo", s5n_pseudo.build_pseudo), (N, "unfold_one", N.unfold_one),
             (s5n_pseudo, "write_product", s5n_pseudo.write_product)]
    orig_parse, orig_build, orig_unfold, orig_write = (v for _, _, v in saved)
    # s5p_nullexp.main installs these through s5e_candidate and s5p_truths and never takes them out
    saved += [(s5n_pseudo, n, getattr(s5n_pseudo, n)) for n in ("refine_params", "code_digests", "truth_weight", "TRUTHS")]

    def parse_args(self, args=None, namespace=None):
        ns = orig_parse(self, args, namespace)
        if hasattr(ns, "pseudo_seeds"):  # the runner's own parse
            why = check_namespace(ns, t, run_dir)
            if why:
                raise Refused(why)
            if product_path(run_dir / "runs", t).exists():
                raise Refused(f"the product of {t.tid} exists")
            check_files(ns, t, copies)
            state["more"]["input_columns"] = list(P.check_columns(Path(ns.npz)))
            state["checked"] = True
        return ns

    def build_pseudo(inputs, bkg, truth_name, amplitude, split_key, pseudo_seed, ratio=None, **kw):
        if kw.get("no_background") or kw.get("prior_matches_truth"):
            raise Refused("the runner asked for a development option by itself")
        half = s5c_pseudo.half_mask(len(inputs["MCgen"]), split_key)
        r = np.asarray(s5n_pseudo.truth_weight(truth_name, inputs, amplitude, ratio), float)
        more, extras = state["more"], load_extras(run_dir, len(half)) if needs_extras(t) else None
        if extras:
            more["extras_sha256"] = extras["sha256"]
        rp = None
        if k["start"]:
            rec = json.loads(copies[RATIO_ROLE[k["start"]]].read_text())
            rp = np.asarray(esp.pvl_ratio_weight(inputs, 1.0, rec), float)[~half]
        truth_was = s5n_pseudo.truth_weight
        if t.truth == "protons":
            if not np.all(r == 1.0):
                raise Refused("the runner's truth under more protons is not the starting simulation")
            r = LA.more_protons(extras["n_protons"], inputs, half)
            s5n_pseudo.truth_weight = lambda *a, **b: r
        if k["extra"]:
            cols = LA.true_columns(inputs) if k["extra"] == "true" else extras["clusters"]
            if k["extra"] == "shuffled":
                cols = LA.shuffled(cols, inputs["pass_reco"])
            det = np.asarray(inputs["pass_reco"], bool)
            more["undefined_extra"] = int(np.sum(np.any(np.asarray(cols)[det] == LA.UNDEFINED, axis=1)))
            inputs, bkg = LA.widen(inputs, bkg, cols)
        try:
            exp, x_true, info = orig_build(inputs, bkg, truth_name, amplitude, split_key, pseudo_seed, ratio,
                                           **dict(kw, no_background=not k["background"]))
        finally:
            s5n_pseudo.truth_weight = truth_was
        state["r_A"] = r[~half]
        more["background"] = {"template_rows": int(len(exp["tmpl_w"])), "events": float(info["pseudo_background_events"])}
        if rp is not None:
            exp = LA.change_start(exp, rp)
            state["r_A"] = state["r_A"] / rp  # the truth, seen from this start
        state["builds"] += 1
        return exp, x_true, info

    def unfold_one(exp, dtype, estimator_seed, threads, iters, unfold_fn=None):
        if unfold_fn is not None:
            raise Refused("unfold_one was given an unfold function: the task's own is the only one")
        if state["r_A"] is None or len(state["r_A"]) != len(exp["MCgen"]):
            raise Refused("r was not captured on the unfolding half")
        state["unfolds"] += 1
        if not k["traced"]:
            return orig_unfold(exp, dtype, estimator_seed, threads, iters)
        feat, w_ref, ev = s5e_trace.measured_side(exp, estimator_seed, threads, None, dtype)
        unf_in = s5e_trace.unf_inputs(exp, feat, w_ref)
        rec = MA.MetRecorder(unf_in, state["r_A"], T._cell_matrix(), T._fine_map(), iters)
        xs, params, tracer = LA.traced_unfold(unf_in, rec, estimator_seed, threads, iters, state["r_A"],
                                              true_weights=k["true_weights"], continued=k["continued"], last=k["last"],
                                              net=net_maker(k))
        state["trace"] = rec.arrays(tracer)
        state["evidence"] = {**tracer.record(), "max_rel_close": rec.max_rel_close}
        return xs, {"refinement": ev, "estimator_params": params}

    def write_product(out, arrays, meta):
        if not state["checked"] or state["builds"] != 1 or state["unfolds"] != 1:
            raise Refused(f"nothing is written: {state['builds']} builds, {state['unfolds']} unfolds")
        arrays = {**arrays, **state["trace"]}
        meta = {**meta, "lp": block(t, state["evidence"], state["more"])}
        why = array_problem(arrays, t.kind) or settings_problem(meta, t)
        if why:
            raise Refused(f"nothing is written: {why}")
        state["builds"] = state["unfolds"] = 0
        return orig_write(out, arrays, meta)

    argparse.ArgumentParser.parse_args = parse_args
    s5n_pseudo.build_pseudo, N.unfold_one, s5n_pseudo.write_product = build_pseudo, unfold_one, write_product
    try:
        yield state
    finally:
        for mod, name, val in saved:
            setattr(mod, name, val)


def settings_problem(meta: dict, t: Task) -> str | None:
    """Control 5 and what belongs to it: the background, the columns, the trees or the network, read back from the run."""
    k, lp = KINDS[t.kind], meta["lp"]
    if bool((meta.get("refinement") or {}).get("ran")) != k["background"]:
        return "the background's refinement ran, or didn't, against the task"
    b = lp["background"]
    if not k["background"] and (b["template_rows"] or b["events"]):
        return "there is background in a run without it"
    fits = [(e.get("n_estimators"), e.get("num_leaves"), e.get("num_threads"), e.get("random_state")) for e in meta["estimator_params"]]
    if fits != [(100, 8, THREADS, ESTIMATOR_SEED)] * 3:
        return f"the loop's three fits were made as {fits}"
    ev, n = lp["evidence"], k["iters"]
    if not k["traced"]:
        return None if ev is None else "an untraced run has a trace"
    if ev["trace_checks"] != dict.fromkeys(("step1_mc_weights", "step2_pull_weights"), n):
        return "the weights were not rebuilt at every iteration"
    if (ev["true_weights"], ev["continued"], ev["last"]) != (k["true_weights"], k["continued"], k["last"]):
        return "the last fit is not the task's"
    if ev["columns"] != {"step1": [7 if k["extra"] else 5] * n, "step2": [5] * n, "reg": [5] * n}:
        return f"the fits saw {ev['columns']} columns"
    if k["true_weights"] and (len(ev["max_rel_oracle"]) != n or not max(ev["max_rel_oracle"]) <= MA.ARM_TOL):
        return "the true weights were not met"
    if len(ev["models"]) != n:
        return "a last fit is missing from the record"
    trees = LA.TREES["large" if k["last"].startswith("large") else "small"]
    fewest = trees[0]
    if k["true_weights"] and k["net"] is None and t.truth == D.NOMINAL:  # all weights are 1: nothing to learn, so fewer trees, but the answer is 1
        off = ev.get("last_from_one") or []
        if len(off) != n or not all(x <= FROM_ONE for x in off):
            return "the last fit had nothing to learn, and its answer is not the starting simulation"
        fewest = 1
    for m in ev["models"]:
        if k["net"] is None:
            if not fewest <= m.get("trees", 0) <= trees[0] or m.get("num_leaves") != trees[1] or m.get("most_leaves", 99) > trees[1]:
                return f"the last fit has {m.get('trees')} trees and {m.get('num_leaves')} leaves, not {trees}"
            continue
        name, seed = k["net"]
        got, d = m.get("settings", {}), D.NETS[name]
        want = {"layer_sizes": list(d["layers"]), "epochs": d["epochs"], "lr": d["learning_rate"], "final_lr": d["final_learning_rate"],
                "patience": d["patience"], "seed": seed, "batch_size": D.NET_COMMON["batch_size"], "num_threads": D.NET_THREADS,
                "activation": D.NET_COMMON["activation"], "validation_fraction": D.NET_COMMON["validation_share"],
                "regression": k["last"] == "net_regression"}
        if {**got, "layer_sizes": list(got.get("layer_sizes", ()))} != want:
            return "the network was not made with the declared settings"
        sizes = (5, *d["layers"], 1)
        if m.get("n_parameters") != sum((a + 1) * b for a, b in zip(sizes, sizes[1:])) or not 1 <= m.get("n_epochs", 0) <= d["epochs"]:
            return "the fitted network has another size or number of epochs"
    return None


def run(tid: str, run_dir: Path, code: str, rest: list[str]) -> int:
    P.check_pins(CODE_PINS, REPO)
    if code != own_digest():
        raise Refused("the code is not the one this queue was written with")
    why = P.refuse_argv(rest)
    if why:
        raise Refused(why)
    t = {x.tid: x for j in D.JOBS for x in D.tasks_of(j)}.get(tid)
    if t is None:
        raise Refused(f"{tid} is not a declared task")
    if not run_dir.is_absolute():
        raise Refused("--run-dir is an absolute path")
    import s5p_nullexp
    rec = read_json(run_dir / "stage.json")
    if Path(rec["dest"]) != run_dir / "stage":
        raise Refused("stage.json is not the record of this run folder")
    with install(t, run_dir, rec), esp.pvl_truth():
        return s5p_nullexp.main(list(rest))


# ------------------------------------------------------------------------------------------- what may be printed
_size, _count = M._is_size, M.is_count
SAYABLE = {**dict.fromkeys(("tasks", "staged", "checked", "failed", "net_seeds", "events"), _count),
           **dict.fromkeys(("largest_deviation", "wall_h", "peak_gib", "allowed_gib"), _size),
           "job": lambda x: x in D.JOBS, "control": lambda x: x in CONTROLS, "pass": lambda x: isinstance(x, bool),
           "voids": lambda x: set(x) <= set("ACDN"), "queued": lambda x: set(x) <= set(D.JOBS) and all(_count(v) for v in x.values())}


def say(**rec) -> None:
    bad = sorted(k for k, v in rec.items() if k not in SAYABLE or not SAYABLE[k](v))
    if bad:
        raise RuntimeError(f"not printable before the one read: {bad}")
    print(json.dumps(rec), flush=True)


# ------------------------------------------------------------------------------------------- queues and the job's steps
def net_seeds(run_dir: Path) -> int:
    n = read_json(Path(run_dir) / "rates.json").get("net_seeds")
    if n not in (2, 3):
        raise Refused("the first job's times leave no room for the networks: ask the director")
    return n


def queued(run_dir: Path, job: str) -> list[Task]:
    return D.tasks_of(job, net_seeds(run_dir) if job == "nets" else 3)


def no_d(run_dir: Path) -> str | None:
    """Why test D stopped at the preparation, or None."""
    f = Path(run_dir) / "prep" / "NO-D"
    return (f.read_text().strip() or "no reason given") if f.exists() else None


def todo(run_dir: Path, job: str) -> list[Task]:
    """The queue without test D's runs if control 3 failed (section 7: then D doesn't run)."""
    return [t for t in queued(run_dir, job) if not (no_d(run_dir) and D.parts_of(t) == {"D"})]


def queue_text(run_dir: Path, job: str) -> str:
    code = own_digest()
    out = [f"# loop-tests queue {job}: columns id, kind, seconds, script, arguments (longest first)",
           f"# declaration sha256 {D.DECLARATION_SHA256}"]
    for t in queued(run_dir, job):
        argv = ["run", "--task", t.tid, "--run-dir", str(run_dir), "--code", code, "--", *runner_argv(run_dir, t)]
        out.append("\t".join([t.tid, D.rate_of(t.kind), str(D.SECONDS[D.rate_of(t.kind)]), "loop_tests/lp_probe.py", *argv]))
    return "\n".join(out) + "\n"


def manifest() -> dict:
    return {"schema": SCHEMA, "declaration_sha256": D.DECLARATION_SHA256, "files": SOURCES,
            "clouds": {"src": CLOUDS, "sha256": CLOUDS_SHA256}, "readers": {n: sha256_path(HERE / n) for n in READERS}}


def preflight(run_dir: Path, job: str) -> None:
    """Before a job writes anything: the pins, the inputs' lists, the queue line for line, and for the first job the manifest
    and the inputs themselves. The old cloud file is checked by the preparation: only test D needs it."""
    P.check_pins(CODE_PINS, REPO)
    M.check_139()
    if job == "first":
        if read_json(run_dir / "manifest.json") != manifest():
            raise Refused("the manifest is not this study's")
        M.check_sources(SOURCES)
    else:
        check_stage(read_json(run_dir / "stage.json"))
    if (run_dir / "queues" / f"{job}.tsv").read_text() != queue_text(run_dir, job):
        raise Refused(f"the {job} queue is not the declared one")


def prepare(run_dir: Path) -> int:
    """Control 3 and the cluster summaries. 0: done. 3: the cluster file or its events differ, test D doesn't run (prep/NO-D says why)."""
    import lp_prep
    out = Path(run_dir) / EXTRAS
    out.parent.mkdir(parents=True)
    events = check_stage(read_json(Path(run_dir) / "stage.json"))["of_inputs_5d"]
    rc = lp_prep.main(["--clouds", CLOUDS, "--clouds-sha256", CLOUDS_SHA256, "--events", str(events), "--events-sha256",
                       M.pin_of("of_inputs_5d"), "--out", str(out)])
    if rc == 0:
        M._write_new(out.with_name(out.name + ".sha256"), f"{sha256_path(out)}  {out.name}\n")
    return rc


# ------------------------------------------------------------------------------------------- the controls
CONTROLS = {  # name -> its limit (section 7)
    "product": 0.0,  # each file with its task (record, inputs, code, arrays), and no file more
    "inputs-139": 0.0,  # 1: each input's pin with the committed 139.57 MeV lists
    "same-estimator": 0.0,  # 2: today's setting with the untraced runner, bit for bit
    "same-events": 0.0,  # 3: the preparation's record
    "starts": MA.SUM_RTOL,  # 4: another start has other starting sums, and with r the same truth as today's run
    "settings": 0.0,  # 5: trees, leaves, layers, epochs, seeds, columns and background, as fitted
    "true-weights": MA.ARM_TOL,  # 5: w_pull = r
    "truth": 0.0,  # one truth and split: the same true array, and the same starting sums at the same start, bit for bit
    "first-iteration": 0.0,  # 7: the continued fit's first iteration with today's, bit for bit
    "sums": MA.SUM_RTOL,
}  # positive weights and unchanged efficiencies (4) and 6 are refusals inside the runs: such a run leaves no product
TRUTH_KEYS = tuple(f"{k}{off}_{s}" for k in ("n", "wt", "wtr") for off in ("", "_off") for s in MA.SIDES)
FIRST_ITERATION = ("X16_pull", "X16_push", *(f"wtpull{off}_{s}" for off in ("", "_off") for s in MA.SIDES))


def product_problem(p: dict, meta: dict, t: Task) -> str | None:
    """Why this file is not the product of this task, or None."""
    import s5c_pseudo
    lp, k, pins, alt = meta["lp"], KINDS[t.kind], input_pins(t), alternative(t.truth)
    bad = [n for n, v in block(t, lp["evidence"], {"input_columns": list(P.AXES)}).items() if lp.get(n) != v]
    runner = {"pseudo_seed": t.seed, "split_key": s5c_pseudo.split_key_for(t.seed), "iters": k["iters"], "config": "R",
              "capacity": None, "nuisance_draw": None, "development": {"expectation": True, "mc_fraction": "half"},
              "input_npz_sha256": pins["of_inputs_5d"], "bkg_dump_sha256": pins["bkg_dump"]}
    bad += [n for n, v in runner.items() if n not in meta or meta[n] != v]
    if meta["hypothesis"]["sha256"] != pins["hypothesis"]:
        bad.append("hypothesis")
    got = meta["alternative"] and tuple(meta["alternative"][n] for n in ("sha256", "truth", "amplitude"))
    if got != (alt and (alt["sha256"], alt["kind"], alt["amp"])):
        bad.append("alternative")
    if ("extras_sha256" in lp) != needs_extras(t):
        bad.append("extras")
    return f"the product's record differs in {bad}" if bad else array_problem(p, t.kind)


def controls(run_dir: Path, jobs: tuple[str, ...]) -> dict:
    """The controls on the products of ``jobs``. ``voids`` names the tests that a failure takes with it. Control 3 alone doesn't
    fail a job: without it test D doesn't run (``stopped`` says why), and the other tests go on."""
    run_dir = Path(run_dir)
    runs, tasks = run_dir / "runs", [t for j in jobs for t in todo(run_dir, j)]
    out = {c: {"pass": True, "checked": 0, "largest_deviation": 0.0, "failed": [], "voids": []} for c in CONTROLS}

    def note(control, what, parts, dev=0.0, ok=True):
        c, dev = out[control], float(dev)
        c["checked"] += 1
        c["largest_deviation"] = max(c["largest_deviation"], dev if dev == dev else float("inf"))
        if not (ok and dev <= CONTROLS[control]):
            c["pass"] = False
            c["failed"].append(what)
            c["voids"] = sorted({*c["voids"], *parts})

    try:
        M.check_139()
        note("inputs-139", "inputs", "ACDN")
    except Refused:
        note("inputs-139", "inputs", "ACDN", ok=False)
    note("same-events", "events", "D", ok=no_d(run_dir) is None)
    found = {str(f.relative_to(runs)) for f in runs.rglob("*") if f.is_file()} if runs.exists() else set()
    every = {str(product_path(runs, t).relative_to(runs)) for j in D.JOBS for t in D.tasks_of(j)}
    mine = {str(product_path(runs, t).relative_to(runs)) for t in tasks}
    extra = {f for f in found - every if f.split(".partial-")[0] not in every - mine}  # the other job may be writing now
    if extra:
        note("product", f"{len(extra)} files that no task writes", "ACDN", ok=False)
    truths, sums, plain, today = {}, {}, None, {}
    for t in sorted(tasks, key=lambda t: (t.kind != "today", t.tid)):  # the others are compared with today's
        parts, k = D.parts_of(t), KINDS[t.kind]
        try:
            p, meta = M.load_product(product_path(runs, t))
            why = product_problem(p, meta, t)
        except Exception:  # noqa: BLE001  whatever is wrong with a file fails it
            why = "missing or unreadable"
        note("product", t.tid, parts, ok=why is None)
        if why is not None:
            continue
        note("settings", t.tid, parts, ok=settings_problem(meta, t) is None)
        x = truths.setdefault((t.truth, t.seed), p["xtrue_flat"])
        ok = T.same(p["xtrue_flat"], x)["pass"]
        if not k["traced"]:
            plain = p["xsec_flat"]
        else:
            s = sums.setdefault((t.truth, t.seed, k["start"]), {n: p[n] for n in TRUTH_KEYS})
            ok = ok and all(T.same(p[n], s[n])["pass"] for n in TRUTH_KEYS)
            note("sums", t.tid, parts, dev=L.sums_deviation(p, meta["lp"]["evidence"]))
        note("truth", t.tid, parts, ok=ok)
        if t.kind == "today":
            today[t.truth, t.seed] = {"xsec_flat": p["xsec_flat"], **{n: p[n][0] for n in FIRST_ITERATION}, **{n: p[n] for n in TRUTH_KEYS}}
        if k["true_weights"]:
            note("true-weights", t.tid, parts, dev=M.arm_deviation(p, meta["lp"]["evidence"], "OP")[0])
        ref = today.get((t.truth, t.seed))
        if k["start"] and ref:
            dev = max(M._relative(p[n], ref[n]) for n in TRUTH_KEYS if n.startswith("wtr"))
            same = all(T.same(p[n], ref[n])["pass"] for n in TRUTH_KEYS if n.startswith("n_"))
            note("starts", t.tid, parts, dev=dev, ok=same and M._relative(p["wt_det"], ref["wt_det"]) > 1e-3)
        if t.kind == "cont" and ref:
            note("first-iteration", t.tid, parts, ok=all(T.same(p[n][0], ref[n])["pass"] for n in FIRST_ITERATION))
    n = {"untraced": 0, "cont": 0, "op": 0, "starts": 0}
    for t in tasks:
        n["untraced"] += t.kind == "untraced"
        n["cont"] += t.kind == "cont" and Task("today", t.truth, t.seed) in tasks
        n["starts"] += KINDS[t.kind]["start"] is not None
        n["op"] += KINDS[t.kind]["true_weights"]
        if t.kind == "untraced":
            b = today.get((t.truth, t.seed), {}).get("xsec_flat")
            note("same-estimator", t.tid, "ACDN", ok=plain is not None and b is not None and T.same(plain, b)["pass"])
    needed = {"product": len(tasks), "inputs-139": 1, "same-estimator": n["untraced"], "same-events": 1, "settings": len(tasks), "starts": n["starts"],
              "true-weights": n["op"], "truth": len(tasks), "first-iteration": n["cont"], "sums": len(tasks) - n["untraced"]}
    for c, v in out.items():
        v["pass"] = v["pass"] and v["checked"] >= needed[c]
    return {"schema": SCHEMA, "declaration_sha256": D.DECLARATION_SHA256, "jobs": list(jobs), "tasks": len(tasks),
            "controls": out, "stopped": {"D": no_d(run_dir)} if no_d(run_dir) else {},
            "pass": all(v["pass"] for c, v in out.items() if c != "same-events")}


# ------------------------------------------------------------------------------------------- time and memory
def rates(run_dir: Path, wall_h: float, meminfo: Path = Path("/proc/meminfo")) -> dict:
    """After the first job: seconds per kind, whether eight of the largest run fit into 80% of the node's memory, and the
    networks' training seeds: three if each job stays within its limit and everything within the cap, else two, else 0 (ask the director). A kind that the
    first job didn't time runs at the time of the timed kind with the same estimate."""
    log, acc = Path(run_dir) / "log-first", {}
    for tid, r in P.read_log(log).items():
        if "start" in r and "end" in r:
            acc[D.rate_of(tid.split("_")[1])] = r["end"] - r["start"]
    want = {D.rate_of(t.kind) for t in todo(run_dir, "first")}
    if set(acc) != want or not all(v > 0 for v in acc.values()):
        raise Refused(f"no time for {sorted(want ^ set(acc))}")
    before = [x for r in P.read_log(Path(run_dir) / "log-first-first").values() for x in r.values()]
    wall_h += (max(before) - min(before)) / 3600 if before else 0.0  # a job that failed and was repeated has cost its hours too
    slower = max(acc[k] / D.SECONDS[k] for k in ("today", "untraced"))
    like = {"opR": "opL", "opC": "today"}
    out = {k: acc.get(k) or acc.get(like.get(k, "today")) or s * slower for k, s in D.SECONDS.items()}
    left = {}
    for n in (3, 2):
        left[n] = [P.pack([out[D.rate_of(t.kind)] for t in ts], D.LANES) / 3600 / P_FRACTION
                   for ts in (todo(run_dir, "trees"), D.tasks_of("nets", n))]
    cap = sum(D.JOB_LIMIT_H.values())
    peak = max(L.peak_kib((log / "tasks" / f"{t.tid}.time").read_text()) for t in todo(run_dir, "first")) * D.LANES
    allowed = 0.8 * L.node_kib(meminfo)
    seeds = next((n for n in (3, 2) if wall_h + sum(left[n]) <= cap and
                  all(x <= D.JOB_LIMIT_H[j] for x, j in zip(left[n], ("trees", "nets")))), 0)
    g = 1024.0 ** 2
    return {"seconds": out, "wall_h": wall_h, "left_h": {str(n): dict(zip(("trees", "nets"), v)) for n, v in left.items()}, "net_seeds": seeds,
            "peak_gib": peak / g, "allowed_gib": allowed / g, "pass": bool(seeds and peak <= allowed)}


P_FRACTION = 0.95  # a job starts nothing that would end after this share of its limit


def gate(run_dir: Path, task: str, job: str, t0: float, limit_h: float, now: float | None = None) -> int:
    """0: start the run (its start is recorded). 4: it has ended. 3: stop, nothing further starts."""
    now = time.time() if now is None else now
    log = Path(run_dir) / f"log-{job}"
    if (log / "STOP").exists():
        return 3
    if (log / f"{task}.end").exists():
        return 4
    known = read_json(Path(run_dir) / "rates.json")["seconds"] if job != "first" else D.SECONDS
    queue = [(t.tid, t.kind, known[D.rate_of(t.kind)]) for t in todo(run_dir, job)]
    wall = L.project(now, t0, queue, P.read_log(log), {k: s for _, k, s in queue}, D.LANES)
    why = None
    if task not in {i for i, _, _ in queue}:
        why = f"task {task} is not in the queue"
    elif not wall <= P_FRACTION * limit_h:
        why = f"projected {wall:.2f} h exceeds {P_FRACTION} x the job's limit {limit_h} h: ask the director"
    if why:
        esp.write_stop(log / "STOP", json.dumps({"reason": why, "task": task, "projected_h": wall}, indent=1) + "\n")
        return 3
    tmp = log / f"{task}.start.tmp"
    tmp.write_text(f"{now}\n")
    tmp.replace(log / f"{task}.start")
    return 0


def leftovers(run_dir: Path, job: str) -> list[str]:
    """What a killed job left of the runs that never ended: unfinished files, or a product without its end mark."""
    out = []
    for t in todo(run_dir, job):
        f = product_path(run_dir / "runs", t)
        if not (run_dir / f"log-{job}" / f"{t.tid}.end").exists() and f.parent.exists():
            out += [str(x) for x in sorted(f.parent.iterdir()) if x == f or x.name.startswith(f.name + ".partial-")]
    return out


def _step(cmd: str, rest: list[str]) -> int:
    ap = argparse.ArgumentParser(prog=f"lp_probe.py {cmd}", allow_abbrev=False)
    ap.add_argument("--run-dir", type=Path, required=True)
    if cmd not in ("manifest", "stage", "verify-stage", "prepare", "rates"):
        ap.add_argument("--job", choices=D.JOBS, required=True)
    if cmd == "gate":
        ap.add_argument("--task", required=True)
        ap.add_argument("--limit-h", type=float, required=True)
    if cmd in ("gate", "rates"):
        ap.add_argument("--t0", type=float, required=True)
    a = ap.parse_args(rest)
    d = a.run_dir
    if not d.is_absolute():
        raise Refused("--run-dir is an absolute path")
    if cmd == "tasks":
        M._write_new(d / "queues" / f"{a.job}.tsv", queue_text(d, a.job))
        say(queued={a.job: len(queued(d, a.job))})
    elif cmd == "manifest":
        M.check_139()
        M._write_new(d / "manifest.json", json.dumps(manifest(), indent=1) + "\n")
    elif cmd == "preflight":
        preflight(d, a.job)
    elif cmd == "stage":
        if read_json(d / "manifest.json") != manifest():
            raise Refused("the manifest is not this study's")
        rec = {**P.stage(SOURCES, d / "stage"), "declaration_sha256": D.DECLARATION_SHA256}
        M._write_new(d / "stage.json", json.dumps(rec, indent=1) + "\n")
        say(staged=len(rec["files"]))
    elif cmd == "verify-stage":
        rec = read_json(d / "stage.json")
        check_stage(rec)
        P.verify_stage(rec)
    elif cmd == "prepare":
        return prepare(d)
    elif cmd == "todo":
        print("\n".join(t.tid for t in todo(d, a.job)))
    elif cmd == "gate":
        return gate(d, a.task, a.job, a.t0, a.limit_h)
    elif cmd == "leftovers":
        for f in leftovers(d, a.job):
            print(f)
    elif cmd == "sums":
        files = [product_path(d / "runs", t) for t in todo(d, a.job)]
        M._write_new(d / f"log-{a.job}" / "SHA256SUMS", "".join(f"{sha256_path(f)}  {f.relative_to(d)}\n" for f in files if f.exists()))
    elif cmd == "rates":
        res = rates(d, (time.time() - a.t0) / 3600)
        M._write_new(d / "rates.json", json.dumps(res, indent=1) + "\n")
        say(**{k: res[k] for k in ("wall_h", "net_seeds", "peak_gib", "allowed_gib", "pass")})
        return 0 if res["pass"] else 1
    elif cmd == "controls":
        res = controls(d, ("first",) if a.job == "first" else ("first", a.job))
        M._write_new(d / f"log-{a.job}" / "controls.json", json.dumps(res, indent=1) + "\n")
        for name, c in res["controls"].items():
            say(control=name, **{**c, "failed": len(c["failed"])})
        say(job=a.job, tasks=res["tasks"], **{"pass": res["pass"]})
        return 0 if res["pass"] else 1
    return 0


STEPS = ("tasks", "manifest", "preflight", "stage", "verify-stage", "prepare", "todo", "gate", "leftovers", "sums", "rates", "controls")


def _main(argv: list[str]) -> int:
    if argv[:1] == ["limit"] and len(argv) == 2 and argv[1] in D.JOBS:
        minutes = round(D.JOB_LIMIT_H[argv[1]] * 60)
        print(f"{minutes // 60}:{minutes % 60:02d}:00")
        return 0
    if argv and argv[0] in STEPS:
        return _step(argv[0], argv[1:])
    if argv[:1] != ["run"] or "--" not in argv:
        raise Refused("the command is: run --task ID --run-dir DIR --code SHA256 -- <the runner's arguments>")
    i = argv.index("--")
    ap = argparse.ArgumentParser(prog="lp_probe.py run", allow_abbrev=False)
    ap.add_argument("--task", required=True)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--code", required=True)
    a = ap.parse_args(argv[1:i])
    return run(a.task, a.run_dir, a.code, argv[i + 1:])


def main(argv=None) -> int:
    try:
        return _main(list(sys.argv[1:] if argv is None else argv))
    except Refused as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2
    except (OSError, MemoryError):
        traceback.print_exc()
        return TECHNICAL


if __name__ == "__main__":
    sys.exit(main())
