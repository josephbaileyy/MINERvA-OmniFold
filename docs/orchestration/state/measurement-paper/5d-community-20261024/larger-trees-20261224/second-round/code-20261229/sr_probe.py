#!/usr/bin/env python3
"""One run of the second round's first tests (rules b1b7b75b with ADDENDUM-1): test 0, and methods 1, 3 and 1 + 3.

    sr_probe.py run --task ID --run-dir DIR --code SHA256 -- <s5p_nullexp arguments>      (a queue line; a regression of test 0 has no arguments)

TWO JOBS. ``test0``: the 58 fits of ``sr_test0``. ``methods``: the runs of ``sr_design`` for the case that ``case.json`` names. The step ``case`` writes
it once, after test 0's read; until then only ``test0`` can run. The jobs share the preparation (``sr_columns``). An unfold is ``s5p_nullexp.main``, unchanged, installed as ``lp_probe.install`` does it; to
``lp_probe``'s checks every unfold here is its kind "plain" (today's method without background), and only what differs is checked here.

PRODUCTS, ``<run dir>/runs/<kind>/<truth>/<task>.npz``. Unfolds: test D's arrays, and ``first_wm`` and ``first_wr``: the sums per fine cell of
w_reco x the first fit's answer in iteration 1, and of w_reco x r, over the detected events of the unfolded half, in the loop's weights,
which count that half twice (``first_sums`` takes the 2 out). Regressions: ``sr_test0.sums``.
``meta`` has the block ``sr``: the task, the inputs' and the code's sha256, and what was read back from the fits.

THE TIE TO TEST D. ``plain`` at GiBUU, split 997000, must equal D's stored run in every array of it, bit for bit, and the first fits of
test 0 D's first iteration. D's nine runs are pinned (``D_RUNS``), and so is the code that made them.

MEASURES: the products of the rules. CANNOT AUTHORIZE: a reading, a change of the method, or a run. It prints counts, times and pass or fail.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
import time
import traceback
from contextlib import contextmanager
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[7]
HOME = str(HERE.relative_to(REPO))
for _p in (HERE, REPO / "nd-unfolding/loop_tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import lp_probe as L  # noqa: E402
import sr_columns as C  # noqa: E402
import sr_design as D  # noqa: E402
import sr_loop as S  # noqa: E402
import sr_test0 as Z  # noqa: E402

M, P, T, MA, LA, esp = L.M, L.P, L.T, L.MA, L.LA, L.esp
Refused, sha256_path, read_json = L.Refused, L.sha256_path, L.read_json
SCHEMA = "second-round/1"
JOBS = ("test0", "methods")
KINDS = {**D.KINDS, Z.FIRST: {"first": None, "true": None}}
READERS = ("sr_read.py",)
OWN_CODE = ("sr_columns.py", "sr_design.py", "sr_loop.py", "sr_probe.py", "sr_test0.py")
LOOP_TESTS = {  # the files that made test D
    "lp_arms.py": "f803a228aeef9b4b51795b30ae65fb289f6fbefd0168bf6bdf2aaab79145e18a",
    "lp_design.py": "e1f686fc85473c8ed962e64ee7020f411cf4786f08460686575347d81f7dd9d4",
    "lp_prep.py": "50a08414af8bb8c31979a0f31508f8a165ee07f76b855029777d93033af1ed98",
    "lp_probe.py": "7c534d1b4966123b684fc5ec9ef02dfc32638cf2994c3fd93f8c1b31d7ce734b",
    "lp_rules.py": "d114f4231671d08c12efa0300d3d51f4cc62aaa572155382778f5df3d8c3d844"}
CODE_PINS = {**L.CODE_PINS, **{f"nd-unfolding/loop_tests/{n}": h for n, h in LOOP_TESTS.items()}}
# The old cluster file's copy in the project space, made and read back twice by job 63944547 on 26 December 2026
# (loop-tests-20261224/cluster-copy-20261226). lp_probe's path is on scratch, where NERSC deletes the file on 11 January 2027. The sum is lp_probe's.
CLOUDS = "/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/clusterfile-20261226/MINERvA-OmniFold/nd-unfolding/of_inputs_pc_fullcloud.npz"
D_RUN = "/pscratch/sd/j/josephrb/loop139-20261226T080948Z/run"
D_RUNS = {  # test D's runs of today's method: receipts of fetch-20261228T204744Z
    ("gibuu", 997000): "107dd0d74eb769d7aa10aeab3a5ad110b9fe7c0a47270943676ea18e2866e0bb", ("gibuu", 997001): "7302b2ea24bc2302a7342a76aa8d3757c52d76f22436d5373250df7d1b90ad9d",
    ("nominal", 997000): "5174028534b2eecd11f18ec3029aea7c1341be58ab7cc0bc18f72712fa9870f3", ("nuwro", 997000): "849d397fa008da8c7de1f16711aa2e6787ac4724793445a7327118b3edc35587",
    ("nuwro", 997001): "5ff86a8f2983f9724ba09ae4ff5b596eddbae72328f110ed9972caf76f92b211", ("protons", 997000): "bc37ab42b2d7fb04d9e2270cb37f8db7b794c6e93fbd76be2251b95c038081c2",
    ("protons", 997001): "1594f27df8bf7ee307b4911a2f441ded335b4db37759703f30981e40a58d9ace", ("q3", 997000): "1504d62cf84bf0236387af18927075f78e487f77749eed26a6de70bc8e2df572",
    ("q3", 997001): "0658aea14a9cc9f71e148297b9693ea535455f4bcf9bad9b820d10cfb4dae7bb"}
COLUMNS, EVENTS = "prep/columns.npz", "prep/events.npz"  # under the run folder; each one's sha256 lies beside it
CASE = "case.json"
RECORD = "prep/columns.json"  # the columns' record by itself: the read at home needs it, and not the columns
LANES = 8
CAP_H = {"test0": 1.0}
P_FRACTION = 0.95
SECONDS = {"plain": 570.0, "m3c": 640.0, "m3": 640.0, "m1": 720.0, "m1x": 720.0, "m13": 790.0, "m13x": 790.0, Z.FIRST: 200.0,  # my estimates, eight at once; D took 545 to 616 s
           **dict.fromkeys((*Z.INPUTS, Z.COUNTED), 300.0)}
ALONE = 1.5  # a fit that ran alone on the node is taken to be so much slower with seven others beside it
TIMED = Z.Fit("five15", "q3", D.SPLITS[0])  # test 0's first regression: it runs alone, and is timed before the others start


# ------------------------------------------------------------------------------------------- the tasks
def is_fit(t) -> bool:
    return isinstance(t, Z.Fit) and t.inputs != Z.FIRST


def kind_of(t) -> str:
    return t.inputs if isinstance(t, Z.Fit) else t.kind


def iters_of(t) -> int:
    return 1 if kind_of(t) == Z.FIRST else D.ITERS


def tasks_of(job: str, case: str | None = None) -> list:
    """In the order in which they start. Test 0: the first fits, which also write each truth's weights; the timed regression; the others."""
    if job == "test0":
        f = Z.fits()
        return [x for x in f if x.inputs == Z.FIRST] + [TIMED] + [x for x in f if is_fit(x) and x != TIMED]
    if job != "methods":
        raise Refused(f"unknown job {job!r}")
    ts = D.tasks(case)
    return ts[:2] + sorted(ts[2:], key=lambda t: -SECONDS[t.kind])


def limit_h(job: str, case: str | None) -> float:
    if job != "test0" and case is None:
        raise Refused("no case is fixed for the methods")
    return CAP_H["test0"] if job == "test0" else D.CAP_H[case]


def needs(t) -> set[str]:
    if isinstance(t, Z.Fit):
        return ({"fifteen"} if t.inputs not in ("five", "true", Z.FIRST) else set()) | ({"n_protons"} if t.truth == "protons" or t.inputs == Z.COUNTED else set())
    return D.needs(t)


def product_path(runs: Path, t) -> Path:
    return Path(runs) / kind_of(t) / t.truth / f"{t.tid}.npz"


def as_plain(t) -> L.Task:
    """The task as ``lp_probe`` sees it. "neutrons", like "protons", is a truth that the runner doesn't know: it sees the starting simulation."""
    return L.Task("plain", "protons" if t.truth == "neutrons" else t.truth, t.seed)


def runner_argv(run_dir: Path, t) -> list[str]:
    argv, out = L.runner_argv(run_dir, as_plain(t)), product_path(Path(run_dir) / "runs", t)
    for opt, value in (("--iters", str(iters_of(t))), ("--tag", t.tid.rsplit("_s", 1)[0]), ("--out", str(out.parent))):
        T._set(argv, opt, value)
    return argv


def own_digest() -> str:
    return hashlib.sha256("".join(sha256_path(HERE / n) for n in OWN_CODE).encode()).hexdigest()


def code_digests() -> dict[str, str]:
    return {**CODE_PINS, **{f"{HOME}/{n}": sha256_path(HERE / n) for n in OWN_CODE}}


# ------------------------------------------------------------------------------------------- the checks of one run
def check_namespace(ns, t, run_dir: Path) -> str | None:
    if ns.iters != iters_of(t) or Path(ns.out) / f"{ns.tag}_s{t.seed}.npz" != product_path(Path(run_dir) / "runs", t):
        return f"{t.tid}: not the task's iterations, out or tag"
    p = as_plain(t)
    seen = copy.copy(ns)
    seen.iters, seen.tag, seen.out = D.ITERS, f"lp_{p.kind}_{p.truth}", L.product_path(Path(run_dir) / "runs", p).parent
    return L.check_namespace(seen, p, run_dir)


def pinned(f: Path) -> Path:
    """A file of the preparation whose sha256 lies beside it."""
    try:
        want = f.with_name(f.name + ".sha256").read_text().split()[0]
        if sha256_path(f) != want:
            raise Refused(f"{f.name} is not the file that was written")
    except (OSError, IndexError) as e:
        raise Refused(f"{f.name} can't be read ({type(e).__name__})") from None
    return f


def columns_record(run_dir: Path) -> dict:
    rec = read_json(Path(run_dir) / RECORD)
    if rec.get("same_events") is not True or rec.get("events_sha256") != M.pin_of("of_inputs_5d") or rec.get("rules_sha256") != D.RULES_SHA256:
        raise Refused("the columns were not made from this event file by these rules")
    return rec


def load_columns(run_dir: Path, names) -> dict:
    f = pinned(Path(run_dir) / COLUMNS)
    rec, sha = columns_record(run_dir), sha256_path(f)
    if rec["columns_sha256"] != sha:
        raise Refused("the columns are not the ones of their record")
    if ("fifteen" in names and not rec["fifteen_ok"]) or ("four" in names and not rec["four_ok"]):
        raise Refused("a control of the preparation failed: these columns may not be used")
    with np.load(f, allow_pickle=False) as z:
        return {**{n: z[n] for n in names}, "events": rec["events"], "sha256": sha}


def weights_path(run_dir: Path, t) -> Path:
    return Path(run_dir) / "prep" / "weights" / f"r_{t.truth}_s{t.seed}.npz"


def save_new(f: Path, **arrays) -> None:
    """Whole or not at all, never over another file, with its sha256 beside it."""
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists():
        raise Refused(f"{f.name} exists")
    part = f.with_name(f.name + ".partial")
    with open(part, "wb") as fh:
        np.savez(fh, **arrays)
    part.rename(f)
    f.with_name(f.name + ".sha256").write_text(f"{sha256_path(f)}  {f.name}\n")


# ------------------------------------------------------------------------------------------- the product
class Recorder(MA.MetRecorder):
    """``MetRecorder`` and, in iteration 1, the first fit's answer summed with ``w_reco`` over the detected events: test 0's "today's first fit"."""

    def __init__(self, unf_in, r, M16, fm, iters):
        super().__init__(unf_in, r, M16, fm, iters)
        self.w_reco = np.asarray(unf_in["w_reco"], float)[np.asarray(unf_in["pass_truth"], bool)]

    def on_iteration(self, k, w_pull, w_push, new_w):
        super().on_iteration(k, w_pull, w_push, new_w)
        if k == 1:
            for name, x in (("first_wm", new_w), ("first_wr", self.r)):
                self.sums[name] = MA.cell_sums(self.tflat[self.pr], (self.w_reco * x)[self.pr], self.ncell)


OURS = ("first_wm", "first_wr")
TWICE = 2.0  # build_pseudo gives both halves twice their weight, so that each stands for the whole simulation


def first_sums(p: dict) -> dict:
    """A first fit's product as ``sr_test0.judge`` wants it. A wrong factor would be refused there: the true sums must be the regressions'."""
    return {"wm": p["first_wm"] / TWICE, "wr": p["first_wr"] / TWICE}


FIT_ARRAYS = {"wm": (M.N_FINE,), "wr": (M.N_FINE,), "w": (M.N_FINE,), "variance": (2,)}


def array_problem(p: dict, t) -> str | None:
    if is_fit(t):
        bad = set(p) != set(FIT_ARRAYS) or any(np.shape(p[n]) != s for n, s in FIT_ARRAYS.items())
        return "the sums are not the documented ones" if bad or not all(np.all(np.isfinite(p[n])) for n in p) else None
    if any(n not in p or np.shape(p[n]) != (M.N_FINE,) or not np.all(np.isfinite(p[n])) for n in OURS):
        return "the first fit's sums are missing"
    like = "plain" if iters_of(t) == D.ITERS else "net1s1"  # lp_probe's kind with one traced iteration has the same arrays
    return L.array_problem({k: v for k, v in p.items() if k not in OURS}, like)


def block(t, evidence, more: dict) -> dict:
    return {"schema": SCHEMA, "rules_sha256": D.RULES_SHA256, "addendum_sha256": D.ADDENDUM_SHA256, "task": t.tid, "kind": kind_of(t), "truth": t.truth,
            "seed": t.seed, "input_sha256": L.input_pins(as_plain(t)), "code_sha256": code_digests(), "evidence": evidence, **more}


def fit_problem(meta: dict, t) -> str | None:
    """A regression's settings and rows, read back."""
    ev = meta["sr"]["evidence"]
    want = {**Z.SETTINGS, "num_threads": L.THREADS}
    if ev["settings"] != want or not ev["objective"].startswith("regression") or "sqrt" in ev["objective"]:
        return "the regression was not made with the rules' settings"
    n = Z.INPUTS.get(t.inputs, 20)
    if ev["inputs"] != t.inputs or ev["columns"] != n or len(ev["gain_by_column"]) != n or not 1 <= ev["trees"] <= want["n_estimators"]:
        return "the regression saw other columns, or has another number of trees"
    if ev["held_out"] != round(Z.HELD_OUT * (ev["held_out"] + ev["trained_on"])) or not ev["judged"] > 0:
        return "the held-out tenth is not a tenth"
    return None


def settings_problem(meta: dict, t) -> str | None:
    """What was fitted, read back: the background, the columns of every fit, the trees."""
    if is_fit(t):
        return fit_problem(meta, t)
    k, sr, n = KINDS[kind_of(t)], meta["sr"], iters_of(t)
    if bool((meta.get("refinement") or {}).get("ran")) or sr["background"]["template_rows"] or sr["background"]["events"]:
        return "there is background in a run without it"
    fits = [(e.get("n_estimators"), e.get("num_leaves"), e.get("num_threads"), e.get("random_state")) for e in meta["estimator_params"]]
    if fits != [(*LA.TREES["small"], L.THREADS, L.ESTIMATOR_SEED)] * 3:
        return f"the loop's three fits were made as {fits}"
    ev = sr["evidence"]
    if ev["trace_checks"] != dict.fromkeys(("step1_mc_weights", "step2_pull_weights"), n):
        return "the weights were not rebuilt at every iteration"
    if (ev["true_weights"], ev["continued"], ev["last"]) != (False, False, "small"):
        return "the last fit is not today's"
    a, b = (5 + D.COLUMNS[k[x]] for x in ("first", "true"))
    if ev["columns"] != {"step1": [a] * n, "step2": [b] * n, "reg": [b] * n}:
        return f"the fits saw {ev['columns']} columns"
    roles = [r for r, on in (("reg", b > 5), ("step1", a > 5), ("step2", b > 5)) if on]
    if ev["extra_columns_checked"] != {f"{r} {w}": n for r in roles for w in ("ask", "fit")}:
        return "an extra column was not compared with the file in every fit"
    if len(ev["models"]) != n or any((m.get("trees"), m.get("num_leaves")) != LA.TREES["small"] or m.get("most_leaves", 99) > 8 for m in ev["models"]):
        return "a last fit doesn't have 100 trees with 8 leaves"
    return None


# ------------------------------------------------------------------------------------------- one unfold
@contextmanager
def install(t, run_dir: Path, stage_rec: dict):
    """``lp_probe.install`` for these kinds: rebinds the runner's parse, ``build_pseudo``, ``unfold_one`` and ``write_product``, and puts them back."""
    import s5c_pseudo
    import s5e_trace
    import s5n_pseudo
    import s5p_numerics as N
    k, copies = KINDS[kind_of(t)], L.check_stage(stage_rec)
    state = {"checked": False, "builds": 0, "unfolds": 0, "r_A": None, "first": None, "true": None, "trace": {}, "evidence": None, "more": {}}
    saved = [(argparse.ArgumentParser, "parse_args", argparse.ArgumentParser.parse_args), (s5n_pseudo, "build_pseudo", s5n_pseudo.build_pseudo),
             (N, "unfold_one", N.unfold_one), (s5n_pseudo, "write_product", s5n_pseudo.write_product)]
    orig_parse, orig_build, _, orig_write = (v for _, _, v in saved)
    saved += [(s5n_pseudo, n, getattr(s5n_pseudo, n)) for n in ("refine_params", "code_digests", "truth_weight", "TRUTHS")]

    def parse_args(self, args=None, namespace=None):
        ns = orig_parse(self, args, namespace)
        if hasattr(ns, "pseudo_seeds"):  # the runner's own parse
            why = check_namespace(ns, t, run_dir)
            if why:
                raise Refused(why)
            if product_path(run_dir / "runs", t).exists():
                raise Refused(f"the product of {t.tid} exists")
            L.check_files(ns, as_plain(t), copies)
            state["more"]["input_columns"] = list(P.check_columns(Path(ns.npz)))
            state["checked"] = True
        return ns

    def build_pseudo(inputs, bkg, truth_name, amplitude, split_key, pseudo_seed, ratio=None, **kw):
        if kw.get("no_background") or kw.get("prior_matches_truth"):
            raise Refused("the runner asked for a development option by itself")
        half = s5c_pseudo.half_mask(len(inputs["MCgen"]), split_key)
        r = np.asarray(s5n_pseudo.truth_weight(truth_name, inputs, amplitude, ratio), float)
        more, five, every, col = state["more"], inputs, None, {}
        if needs(t):
            col = load_columns(run_dir, needs(t))
            more["columns_sha256"] = col["sha256"]
            if col["events"] != len(half):
                raise Refused("the columns have another number of events")
        truth_was = s5n_pseudo.truth_weight
        if t.truth in ("protons", "neutrons"):
            if not np.all(r == 1.0):
                raise Refused("the runner's truth is not the starting simulation")
            r = LA.more_protons(col["n_protons"], inputs, half) if t.truth == "protons" else S.harder_neutrons(col["neutron_energy"], inputs, half)
            s5n_pseudo.truth_weight = lambda *a, **b: r
        if k["first"]:
            fifteen = col["fifteen"]
            if k["first"] == "shuffled":
                fifteen = S.shuffled(fifteen, half[np.asarray(inputs["pass_reco"], bool)])
            inputs, bkg, every = S.widen(inputs, bkg, fifteen)
        try:
            exp, x_true, info = orig_build(inputs, bkg, truth_name, amplitude, split_key, pseudo_seed, ratio, **dict(kw, no_background=True))
        finally:
            s5n_pseudo.truth_weight = truth_was
        if every is not None:
            state["first"] = S.first_rows(five, every, half, S.fake_data_rows(five, half, r, exp["obs"]))
        if k["true"]:
            state["true"] = (col["four"] if k["true"] == "four" else S.constant(len(half)))[~half]
        if kind_of(t) == Z.FIRST:  # the regressions of test 0 learn exactly the weights that the loop's fake data have
            rows, _ = Z.used_rows(five)
            save_new(weights_path(run_dir, t), rows=rows, r=r[rows], side=half[rows])
        state["r_A"] = r[~half]
        more["background"] = {"template_rows": int(len(exp["tmpl_w"])), "events": float(info["pseudo_background_events"])}
        state["builds"] += 1
        return exp, x_true, info

    def unfold_one(exp, dtype, estimator_seed, threads, iters, unfold_fn=None):
        if unfold_fn is not None:
            raise Refused("unfold_one was given an unfold function: the task's own is the only one")
        if state["r_A"] is None or len(state["r_A"]) != len(exp["MCgen"]):
            raise Refused("r was not captured on the unfolding half")
        state["unfolds"] += 1
        feat, w_ref, ev = s5e_trace.measured_side(exp, estimator_seed, threads, None, dtype)
        unf_in = s5e_trace.unf_inputs(exp, feat, w_ref)
        rec = Recorder(unf_in, state["r_A"], T._cell_matrix(), T._fine_map(), iters)
        xs, params, tracer = S.traced_unfold(unf_in, rec, estimator_seed, threads, iters, state["r_A"], state["first"], state["true"])
        state["trace"] = rec.arrays(tracer)
        state["evidence"] = {**tracer.record(), "max_rel_close": rec.max_rel_close}
        return xs, {"refinement": ev, "estimator_params": params}

    def write_product(out, arrays, meta):
        if not state["checked"] or state["builds"] != 1 or state["unfolds"] != 1:
            raise Refused(f"nothing is written: {state['builds']} builds, {state['unfolds']} unfolds")
        arrays = {**arrays, **state["trace"]}
        meta = {**meta, "sr": block(t, state["evidence"], state["more"])}
        why = array_problem(arrays, t) or settings_problem(meta, t)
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


# ------------------------------------------------------------------------------------------- one regression
def run_fit(t, run_dir: Path) -> int:
    t0, out = time.time(), product_path(run_dir / "runs", t)
    if out.exists():
        raise Refused(f"the product of {t.tid} exists")
    with np.load(pinned(run_dir / EVENTS), allow_pickle=False) as z:
        ev = {n: z[n] for n in z.files if n != "record"}
    f = pinned(weights_path(run_dir, t))
    with np.load(f, allow_pickle=False) as z:
        rows, r, side = z["rows"], z["r"], z["side"]
    if not np.array_equal(rows, ev["rows"]):
        raise Refused("the weights belong to other events")
    p, rec = Z.fit(ev, side, r, t.inputs, L.THREADS, M.N_FINE)
    meta = {"sr": block(t, rec, {"events_sha256": sha256_path(run_dir / EVENTS), "weights_sha256": sha256_path(f)}), "seconds": round(time.time() - t0, 3)}
    why = array_problem(p, t) or settings_problem(meta, t)
    if why:
        raise Refused(f"nothing is written: {why}")
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".partial-0")
    with open(part, "wb") as fh:
        np.savez(fh, meta=json.dumps(meta), **p)
    part.rename(out)
    print(json.dumps({"out": out.name, "rc": 0, "seconds": meta["seconds"]}))
    return 0


def run(tid: str, run_dir: Path, code: str, rest: list[str]) -> int:
    P.check_pins(CODE_PINS, L.REPO)
    if code != own_digest():
        raise Refused("the code is not the one this queue was written with")
    if not run_dir.is_absolute():
        raise Refused("--run-dir is an absolute path")
    t = {x.tid: x for j in JOBS for x in todo(run_dir, j)}.get(tid)
    if t is None:
        raise Refused(f"{tid} is not a task of this run folder")
    if is_fit(t):
        if rest:
            raise Refused("a regression takes no runner's arguments")
        return run_fit(t, run_dir)
    why = P.refuse_argv(rest)
    if why:
        raise Refused(why)
    import s5p_nullexp
    rec = read_json(run_dir / "stage.json")
    if Path(rec["dest"]) != run_dir / "stage":
        raise Refused("stage.json is not the record of this run folder")
    with install(t, run_dir, rec), esp.pvl_truth():
        return s5p_nullexp.main(list(rest))


# ------------------------------------------------------------------------------------------- queues and the jobs' steps
def case_record(case: str) -> dict:
    if case not in D.CASES:
        raise Refused(f"the case is one of {', '.join(D.CASES)}, as the director says")
    return {"schema": SCHEMA, "rules_sha256": D.RULES_SHA256, "case": case}


def case_of(run_dir: Path) -> str | None:
    """The case of the methods, or None while nobody has fixed it."""
    f = Path(run_dir) / CASE
    if not f.exists():
        return None
    got = read_json(f)
    if got != case_record(got.get("case")):
        raise Refused(f"{CASE} is not this study's")
    return got["case"]


def queued(run_dir: Path, job: str) -> list:
    case = case_of(run_dir)
    return tasks_of(job, case) if job == "test0" or case else []


def stopped(run_dir: Path) -> dict[str, str]:
    """The columns that a control of the preparation took away."""
    if not (Path(run_dir) / RECORD).exists():
        return {}
    rec = columns_record(run_dir)
    return {**({} if rec["fifteen_ok"] else {"fifteen": "more than 1 in 1,000 detected events have a bad cluster"}),
            **({} if rec["four_ok"] else {"four": "fewer than 98% of the missed events have a stored particle"})}


def todo(run_dir: Path, job: str) -> list:
    gone = set(stopped(run_dir))
    return [t for t in queued(run_dir, job) if not needs(t) & gone]


def queue_text(run_dir: Path, job: str) -> str:
    code = own_digest()
    out = [f"# second round, queue {job}: columns id, kind, seconds, script, arguments (in the order of their start)", f"# rules sha256 {D.RULES_SHA256}"]
    for t in queued(run_dir, job):
        argv = ["run", "--task", t.tid, "--run-dir", str(run_dir), "--code", code, "--", *([] if is_fit(t) else runner_argv(run_dir, t))]
        out.append("\t".join([t.tid, kind_of(t), str(SECONDS[kind_of(t)]), "sr_probe.py", *argv]))
    return "\n".join(out) + "\n"


def manifest() -> dict:
    return {"schema": SCHEMA, "rules_sha256": D.RULES_SHA256, "addendum_sha256": D.ADDENDUM_SHA256, "files": L.SOURCES,
            "clouds": {"src": CLOUDS, "sha256": L.CLOUDS_SHA256}, "test_d": {f"{t} {s}": h for (t, s), h in D_RUNS.items()},
            "readers": {n: sha256_path(HERE / n) for n in READERS}}


def check_manifest(run_dir: Path) -> None:
    if read_json(run_dir / "manifest.json") != manifest():
        raise Refused("the manifest is not this study's")


def preflight(run_dir: Path, job: str) -> None:
    """Before a job writes anything: pins, inputs, manifest, the queue line for line, and test D's stored runs."""
    P.check_pins(CODE_PINS, L.REPO)
    M.check_139()
    check_manifest(run_dir)
    if not (run_dir / "stage.json").exists():
        M.check_sources(L.SOURCES)
    else:
        L.check_stage(read_json(run_dir / "stage.json"))
    if not queued(run_dir, job):
        raise Refused("no case is fixed for the methods")
    if (run_dir / "queues" / f"{job}.tsv").read_text() != queue_text(run_dir, job):
        raise Refused(f"the {job} queue is not the declared one")
    for key in D_RUNS:
        stored(*key)


def stored(truth: str, seed: int, d_run: Path | None = None) -> tuple[dict, dict]:
    """One of test D's runs of today's method, from the bytes that carry its pin. ``d_run``: D's run folder, if not the one at NERSC."""
    import io
    f = L.product_path(Path(d_run or D_RUN) / "runs", L.Task("plain", truth, seed))
    raw = f.read_bytes()
    if hashlib.sha256(raw).hexdigest() != D_RUNS[truth, seed]:
        raise Refused(f"test D's {f.name} is not the pinned one")
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        p = {n: z[n] for n in z.files}
    return p, json.loads(str(p.pop("meta")))


def prepare(run_dir: Path) -> int:
    """The columns, and test 0's events. 0: done (``stopped`` says what may not be used). 3: the cluster file is another one: nothing runs."""
    import s5c_unfold
    out = run_dir / COLUMNS
    out.parent.mkdir(parents=True, exist_ok=True)
    at = L.check_stage(read_json(run_dir / "stage.json"))["of_inputs_5d"]
    rc = C.main(["--clouds", CLOUDS, "--clouds-sha256", L.CLOUDS_SHA256, "--events", str(at), "--events-sha256", M.pin_of("of_inputs_5d"), "--out", str(out)])
    if rc:
        return rc
    inputs = s5c_unfold.load_inputs(at)
    with np.load(pinned(out), allow_pickle=False) as z:
        fifteen = z["fifteen"] if "fifteen" in z.files else np.zeros((int(np.sum(inputs["pass_reco"])), 15), np.float32)
        ev, rec = Z.events(inputs, fifteen, z["n_protons"]), json.loads(str(z["record"]))
    save_new(run_dir / EVENTS, **ev)
    M._write_new(run_dir / RECORD, json.dumps({**rec, "columns_sha256": sha256_path(out)}, indent=1) + "\n")
    return 0


# ------------------------------------------------------------------------------------------- the controls
CONTROLS = {"product": 0.0, "inputs-139": 0.0, "settings": 0.0, "truth": 0.0, "sums": MA.SUM_RTOL,
            "same-as-d": 0.0,  # today's method through this program equals test D's stored run bit for bit, and its inputs and code are the same
            "first-as-d": 0.0,  # each first fit equals D's first iteration, bit for bit
            "constant": 0.0}  # method 3 with four constants equals today's method bit for bit
LOOP_KEYS = ("xsec_flat", "xtrue_flat")


def product_problem(p: dict, meta: dict, t) -> str | None:
    import s5c_pseudo
    sr = meta["sr"]
    bad = [n for n, v in block(t, sr["evidence"], {}).items() if sr.get(n) != v]
    if is_fit(t):
        return f"the product's record differs in {bad}" if bad else array_problem(p, t)
    pins, alt = L.input_pins(as_plain(t)), L.alternative(as_plain(t).truth)
    runner = {"pseudo_seed": t.seed, "split_key": s5c_pseudo.split_key_for(t.seed), "iters": iters_of(t), "config": "R", "capacity": None, "nuisance_draw": None,
              "development": {"expectation": True, "mc_fraction": "half"}, "input_npz_sha256": pins["of_inputs_5d"], "bkg_dump_sha256": pins["bkg_dump"]}
    bad += [n for n, v in runner.items() if n not in meta or meta[n] != v]
    if meta["hypothesis"]["sha256"] != pins["hypothesis"]:
        bad.append("hypothesis")
    got = meta["alternative"] and tuple(meta["alternative"][n] for n in ("sha256", "truth", "amplitude"))
    if got != (alt and (alt["sha256"], alt["kind"], alt["amp"])):
        bad.append("alternative")
    if ("columns_sha256" in sr) != bool(needs(t)) or sr["input_columns"] != list(P.AXES):
        bad.append("columns")
    return f"the product's record differs in {bad}" if bad else array_problem(p, t)


def same_code_as_d(meta: dict, d: dict) -> bool:
    """D's inputs, its runner's files and the loop's pinned files are this run's."""
    a, b = meta["sr"], d["lp"]
    mine = {**a["code_sha256"]}
    return a["input_sha256"] == b["input_sha256"] and all(mine.get(n) == h for n, h in b["code_sha256"].items() if n != "nd-unfolding/loop_tests/net_estimator.py") and \
        meta["code_sha256"] == d["code_sha256"]


def controls(run_dir: Path, job: str, d_run: Path | None = None) -> dict:
    run_dir = Path(run_dir)
    runs, tasks = run_dir / "runs", todo(run_dir, job)
    out = {c: {"pass": True, "checked": 0, "largest_deviation": 0.0, "failed": []} for c in CONTROLS}

    def note(control, what, ok=True, dev=0.0):
        c, dev = out[control], float(dev)
        c["checked"] += 1
        c["largest_deviation"] = max(c["largest_deviation"], dev if dev == dev else float("inf"))
        if not (ok and dev <= CONTROLS[control]):
            c["pass"] = False
            c["failed"].append(what)

    try:
        M.check_139()
        note("inputs-139", "inputs")
    except Refused:
        note("inputs-139", "inputs", False)
    every = {str(product_path(runs, t).relative_to(runs)) for j in JOBS for t in queued(run_dir, j)}
    extra = {str(f.relative_to(runs)) for f in runs.rglob("*") if f.is_file()} - every if runs.exists() else set()
    if extra:
        note("product", f"{len(extra)} files that no task writes", False)
    truths, columns, today = {}, set(), None
    for t in tasks:
        try:
            p, meta = M.load_product(product_path(runs, t))
            why = product_problem(p, meta, t)
        except Exception:  # noqa: BLE001  whatever is wrong with a file fails it
            why = "missing or unreadable"
        note("product", t.tid, why is None)
        if why is not None:
            continue
        note("settings", t.tid, settings_problem(meta, t) is None)
        columns.add(meta["sr"].get("columns_sha256") or meta["sr"].get("events_sha256"))
        if is_fit(t):
            continue
        x = {n: p[n] for n in ("xtrue_flat", "first_wr", *L.TRUTH_KEYS)}
        ref = truths.setdefault((t.truth, t.seed), x)
        note("truth", t.tid, all(T.same(x[n], ref[n])["pass"] for n in x))
        note("sums", t.tid, dev=L.L.sums_deviation(p, meta["sr"]["evidence"]))
        if t == D.SAME:
            today, (d, dm) = p, stored(t.truth, t.seed, d_run)
            note("same-as-d", t.tid, set(d) == set(p) - set(OURS) and all(T.same(p[n], d[n])["pass"] for n in d) and same_code_as_d(meta, dm))
        if t == D.CONSTANT:
            note("constant", t.tid, today is not None and all(T.same(p[n], today[n])["pass"] for n in today))
        if kind_of(t) == Z.FIRST:
            d, dm = stored(t.truth, t.seed, d_run)
            same = all(T.same(p[n][0], d[n][0])["pass"] for n in L.FIRST_ITERATION) and all(T.same(p[n], d[n])["pass"] for n in ("xtrue_flat", *L.TRUTH_KEYS))
            note("first-as-d", t.tid, same and same_code_as_d(meta, dm))
    if len(columns - {None}) > (2 if job == "test0" else 1):  # the columns' file and, in test 0, the events' file
        note("product", "the runs did not share one preparation", False)
    unfolds = [t for t in tasks if not is_fit(t)]
    needed = {"product": len(tasks), "settings": len(tasks), "inputs-139": 1, "truth": len(unfolds), "sums": len(unfolds), "same-as-d": int(job == "methods"),
              "constant": int(job == "methods"), "first-as-d": sum(kind_of(t) == Z.FIRST for t in tasks)}
    for c, v in out.items():
        v["pass"] = v["pass"] and v["checked"] >= needed[c]
    return {"schema": SCHEMA, "rules_sha256": D.RULES_SHA256, "job": job, "case": case_of(run_dir), "tasks": len(tasks), "controls": out, "stopped": stopped(run_dir),
            "pass": all(v["pass"] for v in out.values())}


# ------------------------------------------------------------------------------------------- time
def rates(tasks: list, rec: dict) -> dict[str, float]:
    """Seconds per kind. A kind that hasn't run yet takes its estimate times how much slower than theirs the finished ones of its sort were:
    regressions and unfolds apart. While only the timed regression has finished, which ran alone, ``ALONE`` is added."""
    took = {t: rec[t.tid]["end"] - rec[t.tid]["start"] for t in tasks if {"start", "end"} <= set(rec.get(t.tid, {}))}
    out = dict(SECONDS)
    for sort in (True, False):
        mine = {t: s for t, s in took.items() if is_fit(t) == sort}
        if mine:
            slower = float(np.mean([s * (ALONE if set(mine) == {TIMED} else 1.0) / SECONDS[kind_of(t)] for t, s in mine.items()]))
            out.update({kind_of(t): SECONDS[kind_of(t)] * slower for t in tasks if is_fit(t) == sort})
    return out


def gate(run_dir: Path, task: str, job: str, t0: float, limit: float, now: float | None = None) -> int:
    """0: start (recorded). 4: it has ended. 3: stop, nothing further starts."""
    now = time.time() if now is None else now
    log = Path(run_dir) / f"log-{job}"
    if (log / "STOP").exists():
        return 3
    if (log / f"{task}.end").exists():
        return 4
    tasks, rec = todo(run_dir, job), P.read_log(log)
    r = rates(tasks, rec)
    busy = [max(0.0, r[kind_of(t)] - (now - rec[t.tid]["start"])) for t in tasks if "start" in rec.get(t.tid, {}) and "end" not in rec[t.tid]]
    wall = (max(0.0, now - t0) + P.pack([r[kind_of(t)] for t in tasks if "start" not in rec.get(t.tid, {})], LANES, busy)) / 3600
    why = None
    if task not in {t.tid for t in tasks}:
        why = f"task {task} is not in the queue"
    elif not wall <= P_FRACTION * limit:
        why = f"projected {wall:.2f} h exceeds {P_FRACTION} x the job's limit {limit} h: ask the director"
    if why:
        esp.write_stop(log / "STOP", json.dumps({"reason": why, "task": task, "projected_h": wall}, indent=1) + "\n")
        return 3
    tmp = log / f"{task}.start.tmp"
    tmp.write_text(f"{now}\n")
    tmp.replace(log / f"{task}.start")
    return 0


def waves(run_dir: Path, job: str) -> list[list]:
    """What may start together. Each wave waits for the one before it."""
    ts = todo(run_dir, job)
    if job == "methods":
        return [ts]
    first = [t for t in ts if not is_fit(t)]
    timed = [t for t in ts if t == TIMED] or [t for t in ts if is_fit(t)][:1]
    return [first, timed, [t for t in ts if is_fit(t) and t not in timed]]


# ------------------------------------------------------------------------------------------- what may be printed
SAYABLE = {**dict.fromkeys(("tasks", "staged", "checked", "failed"), M.is_count), "largest_deviation": M._is_size, "job": lambda x: x in JOBS,
           "control": lambda x: x in CONTROLS, "pass": lambda x: isinstance(x, bool), "queued": lambda x: set(x) <= set(JOBS) and all(M.is_count(v) for v in x.values()),
           "stopped": lambda x: set(x) <= {"fifteen", "four"}}


def say(**rec) -> None:
    bad = sorted(k for k, v in rec.items() if k not in SAYABLE or not SAYABLE[k](v))
    if bad:
        raise RuntimeError(f"not printable before the read: {bad}")
    print(json.dumps(rec), flush=True)


STEPS = ("tasks", "manifest", "case", "preflight", "stage", "verify-stage", "prepare", "todo", "gate", "leftovers", "sums", "controls", "limit")


def _step(cmd: str, rest: list[str]) -> int:
    ap = argparse.ArgumentParser(prog=f"sr_probe.py {cmd}", allow_abbrev=False)
    ap.add_argument("--run-dir", type=Path, required=True)
    if cmd not in ("manifest", "case", "stage", "verify-stage", "prepare"):
        ap.add_argument("--job", choices=JOBS, required=True)
    if cmd == "case":
        ap.add_argument("--case", choices=tuple(D.CASES), required=True)
    if cmd == "todo":
        ap.add_argument("--wave", type=int, required=True)
    if cmd == "gate":
        ap.add_argument("--task", required=True)
        ap.add_argument("--limit-h", type=float, required=True)
        ap.add_argument("--t0", type=float, required=True)
    a = ap.parse_args(rest)
    d = a.run_dir
    if not d.is_absolute():
        raise Refused("--run-dir is an absolute path")
    if cmd == "manifest":
        M.check_139()
        M._write_new(d / "manifest.json", json.dumps(manifest(), indent=1) + "\n")
    elif cmd == "case":  # once; the same case again changes nothing
        check_manifest(d)
        if case_of(d) is None:
            M._write_new(d / CASE, json.dumps(case_record(a.case), indent=1) + "\n")
        elif case_of(d) != a.case:
            raise Refused("another case is fixed already: ask the director")
    elif cmd == "tasks":
        M._write_new(d / "queues" / f"{a.job}.tsv", queue_text(d, a.job))
        say(queued={a.job: len(queued(d, a.job))})
    elif cmd == "limit":
        minutes = round(limit_h(a.job, case_of(d)) * 60)
        print(f"{minutes // 60}:{minutes % 60:02d}:00")
    elif cmd == "preflight":
        preflight(d, a.job)
    elif cmd == "stage":
        check_manifest(d)
        rec = {**P.stage(L.SOURCES, d / "stage"), "declaration_sha256": L.D.DECLARATION_SHA256}  # what lp_probe.check_stage asks for
        M._write_new(d / "stage.json", json.dumps(rec, indent=1) + "\n")
        say(staged=len(rec["files"]))
    elif cmd == "verify-stage":
        rec = read_json(d / "stage.json")
        L.check_stage(rec)
        P.verify_stage(rec)
        pinned(d / COLUMNS), pinned(d / EVENTS)
    elif cmd == "prepare":
        rc = prepare(d)
        if rc == 0:
            say(stopped=stopped(d))
        return rc
    elif cmd == "todo":
        w = waves(d, a.job)
        if a.wave >= len(w):
            return 1
        print("\n".join(t.tid for t in w[a.wave]))
    elif cmd == "gate":
        return gate(d, a.task, a.job, a.t0, a.limit_h)
    elif cmd == "leftovers":  # of runs that never ended: unfinished files, a product without its end mark, a first fit's weights
        for t in todo(d, a.job):
            if not (d / f"log-{a.job}" / f"{t.tid}.end").exists():
                f, w = product_path(d / "runs", t), weights_path(d, t)
                near = [x for g in (f, *((w,) if kind_of(t) == Z.FIRST else ())) if g.parent.exists() for x in sorted(g.parent.iterdir()) if x.name.startswith(g.name)]
                print("".join(f"{x}\n" for x in near), end="")
    elif cmd == "sums":
        files = [product_path(d / "runs", t) for t in todo(d, a.job)]
        M._write_new(d / f"log-{a.job}" / "SHA256SUMS", "".join(f"{sha256_path(f)}  {f.relative_to(d)}\n" for f in files if f.exists()))
    elif cmd == "controls":
        res = controls(d, a.job)
        M._write_new(d / f"log-{a.job}" / "controls.json", json.dumps(res, indent=1) + "\n")
        for name, c in res["controls"].items():
            say(control=name, **{**c, "failed": len(c["failed"])})
        say(job=a.job, tasks=res["tasks"], **{"pass": res["pass"]})
        return 0 if res["pass"] else 1
    return 0


def _main(argv: list[str]) -> int:
    if argv and argv[0] in STEPS:
        return _step(argv[0], argv[1:])
    if argv[:1] != ["run"] or "--" not in argv:
        raise Refused("the command is: run --task ID --run-dir DIR --code SHA256 -- <the runner's arguments>")
    i = argv.index("--")
    ap = argparse.ArgumentParser(prog="sr_probe.py run", allow_abbrev=False)
    ap.add_argument("--task", required=True)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--code", required=True)
    a = ap.parse_args(argv[1:i])
    return run(a.task, a.run_dir, a.code, argv[i + 1:])


def main(argv=None) -> int:
    try:
        return _main(list(sys.argv[1:] if argv is None else argv))
    except (Refused, C.P.PrepError, S.TraceError) as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2
    except (OSError, MemoryError):
        traceback.print_exc()
        return L.TECHNICAL


if __name__ == "__main__":
    sys.exit(main())
