#!/usr/bin/env python3
"""CAUSE-RUN: unfolded results folded back to reconstructed counts, for a normal and for changed hadron responses.

    cause_run.py stage --form F --run-dir OUT --dest DIR --truth JSON --truth-sha256 S
                                       the form's inputs copied once (O_NOATIME), each compared with its sha256
    cause_run.py pretasks --stage JSON                    the checks before the first unfold
    cause_run.py precheck --task ID --stage JSON --run-dir OUT        one of them: a row match or a small real fit
    cause_run.py queue --stage JSON                       the tasks of what was staged, most important first
    cause_run.py run --task ID --stage JSON --run-dir OUT one task: one unfold (step B) or one fold (step A)
    cause_run.py gate --task ID --stage JSON --log DIR --t0 EPOCH      0 start, 3 stop, 4 already ended, 5 no time left
    cause_run.py check --stage JSON --run-dir OUT --out JSON          the controls, and which parts are complete
    cause_run.py limit --form F                           the form's time limit

THE FORMS (the director, 2026-12-23): ``all`` is one job with every part. Or two jobs: ``first``, the parts that need no
truth table (S = none), and later ``second``, the others with the control again.

STEP A, no unfolding: our data's existing results for the normal response and ten changed ones. Every simulated event
carries its saved final weight and is counted at its OWN file's reconstructed values.
STEP B, unfolds of fake data at 139.57 MeV, without noise and without background, on FD-CT-3B's construction
(``fd_ct_closure.py``): the fake data are the simulated events themselves, at the reconstructed values of a normal or a
changed response and with their true weights; the unfold always uses the normal response. Settings: version 2's ordinary
ones (``s5c_unfold`` "deterministic", 100 trees with 8 leaves, seed 42, 32 threads), traced by ``t3p_arms``.

  B2   truth "ours", normal response, 10 iterations. B1, the same with 5, is this run's first five iterations: the loop
       doesn't know how many follow. It is written as its own product as soon as iteration 5 is done.
  B4   the simulation's own truth, ten changed responses (four particles and the whole recoil, each down and up)
  C0   the simulation's own truth, normal response: the control
  B3   as B1, but every missed event gets its true weight at every iteration (arm MO)
  B5   truth "ours" with the ten changed responses

THE WHOLE RECOIL exists at 135 MeV only. The two definitions differ in the true E_avail and in ``denom_nd``, so only
MCreco is taken from those two files. Everything else comes from the normal 139.57 MeV file, after ``match`` has compared
every other variable row by row.

BEFORE THE FIRST UNFOLD every changed file is matched with the normal one, and the real estimators fit a part of the
events in every arm of the form. If one of these checks fails, the job stops.

THE TRUTH "OURS": science's table (``--truth``, its sha256 from the go). An event's true weight is (the product of all
factors at its true values) ^ a, or outside ^ a if a value is undefined or off the edges of any factor. The table comes
from our counts: it is a private file, and only its sha256 is public. The task ``T`` writes the simulation's and this
truth's sums before any unfold.

THE PRODUCT ``runs/<id>.npz``. K = iterations. Every sum X comes as X_box (1176 boxes of all five observables, science's
hist_h.py), X_muon (T1's 224 bins in pT and p_parallel) and X_out [muon in T1's bins but no box, muon outside T1's bins].
Reconstructed sums run over events that pass both selections, unless named otherwise.
  T       reco_prior, reco_true      w_reco, and w_reco x true weight
          nontrue_prior, nontrue_true   the same for reconstructed events that fail the truth selection
          true_prior, true_true      w_truth, and w_truth x true weight, at the true values
  step B  reco_push, reco_push2, reco_pull   (K, ...)   w_reco x w_push, its square, w_reco x w_pull
          reco_fake                  the fake data, counted like our real data: before the unfold cuts to its window
          reco_used                  the part of them inside the window, which the unfold gets
          reco_true, reco_prior, reco_n   the unfold's own events with their true weights, with weight 1, and counted
          true_push (K, ...), true_true, true_prior     w_truth, at the true values
  step A  reco_push, reco_push2      w_reco x final weight, and its square
          reco_prior, reco_n         as above; nontrue_prior as in T
          data                       measured events
          bkg, bkg2                  this response's own background, and its square
  all     meta (a JSON text)

A box can hold a single event, so the products stay in the hub: never in the repository.

MEASURES: these sums. CANNOT AUTHORIZE: a reading (the rules are science's), a choice of response, an estimator change.
It prints names, counts, times and passes, never a sum.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
for _p in (HERE, ND, ND / "tier3", ND / "pv-ladder", ND / "missed_event", ND / "ensemble", ND / "ref_g1"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

SCHEMA = "cause-run/1"
INPUTS = HERE / "inputs.json"
INPUTS_SHA256 = "62814ca631d77a26a6f62f3a92e226563a6de7bb159188f5050927449ac816a3"
SPECIES = ("proton", "meson", "em", "other")
RESPONSES_A = ("zero", *(f"{s}_{d}" for s in (*SPECIES, "xtalk") for d in ("m1", "p1")))
RECOIL = ("recoil_m4", "recoil_p4")
RESPONSES_B = (*(f"{s}_{d}" for s in SPECIES for d in ("m1", "p1")), *RECOIL)
SAME = ("MCgen", "w_truth", "pass_truth", "w_reco", "pass_reco", "denom_nd", "flux", "data_pot", "n_nucleons")
EAVAIL = 2  # the column of MCgen that the pion mass changes
AXES = ("pt", "pz", "eavail", "q3", "W")
PT = (0, .075, .15, .25, .325, .4, .475, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5)  # T1's muon bins
PZ = (1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60)
BOXES = ((0, .7, 4.5), (1.5, 4.5, 60), (0, .1, .2, .4, .8, 1.5, 3, 100), (0, .2, .4, .6, .8, 1.2, 2, 100),
         (0, 1.1, 1.4, 1.8, 2.2, 3, 100))  # hist_h.py's EDGES
N_BOX, N_MUON = 1176, 224
SEED, THREADS, LANES = 42, 32, 8
CAPACITY = {"n_estimators": 100, "num_leaves": 8}
FORMS = {"all": (("T", "A", "B2", "C0", "B4", "B4 recoil", "B3", "B5", "B5 recoil"), "01:12:00"),  # 1.2 node-hours
         "first": (("A", "C0", "B4", "B4 recoil"), "01:00:00"),
         "second": (("T", "B2", "C0", "B3", "B5", "B5 recoil"), "00:48:00")}
RESERVE_S = 240  # for the checks and checksums at the end
TRIAL_ROWS = 400_000
# Five iterations took 11 to 13 minutes in FD-CT-3B's job (60499106: 13 closures, 8 at a time on one node, 26:08, at most
# 20.1 GB each), and the tracer added 16% in the missed-event test's first job (575 s against 498 s). 900 s is the upper
# end of the two together. The gate takes the slowest one measured in this job instead, if that is longer.
FIVE_S = 900.0
FOLD_S = 180.0


class Refused(RuntimeError):
    """An input, setting or product isn't what this program was written for."""


def say(**rec) -> None:
    allowed = {"task", "check", "pass", "rows", "variables", "files", "seconds", "left_out", "tasks", "complete",
               "source", "reco_muon_also_equal"}
    if set(rec) - allowed:
        raise RuntimeError(f"not printable: {sorted(set(rec) - allowed)}")
    print(json.dumps(rec), flush=True)


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while block := fh.read(1 << 24):
            h.update(block)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------- the tasks
def tasks(staged: set[str], form: str) -> list[dict]:
    """The form's tasks in the director's order, without a case whose response wasn't staged (the recoil files only)."""
    def b(i, part, truth, resp, arm="B0", iters=5):
        return dict(id=i, part=part, kind="unfold", truth=truth, response=resp, arm=arm, iters=iters)
    out = [dict(id="T", part="T", kind="truth", truth="ours", response="zero")]
    out += [dict(id=f"A_{v}", part="A", kind="fold", truth="nominal", response=v) for v in RESPONSES_A]
    out += [b("B2", "B2", "ours", "zero", iters=10), b("C0", "C0", "nominal", "zero")]
    part = lambda p, v: f"{p} recoil" if v in RECOIL else p  # noqa: E731  (the recoil cases may be left out)
    out += [b(f"B4_{v}", part("B4", v), "nominal", v) for v in RESPONSES_B]
    out += [b("B3", "B3", "ours", "zero", arm="MO")]
    out += [b(f"B5_{v}", part("B5", v), "ours", v) for v in RESPONSES_B]
    return [t for t in out if t["part"] in FORMS[form][0] and f"npz_{t['response']}" in staged]


def roles(form: str) -> set[str]:
    """The files the form reads."""
    todo = tasks({f"npz_{v}" for v in (*RESPONSES_A, *RECOIL)}, form)
    return {"npz_zero", *(f"npz_{t['response']}" for t in todo),
            *(f"{k}_{t['response']}" for t in todo if t["kind"] == "fold" for k in ("bkg", "weights"))}


def limit_s(form: str) -> int:
    h, m, s = map(int, FORMS[form][1].split(":"))
    return h * 3600 + m * 60 + s


def products(task: dict) -> list[str]:
    return ["B1", "B2"] if task["id"] == "B2" else [task["id"]]


def estimate(task: dict, five_s: float = FIVE_S) -> float:
    return FOLD_S if task["kind"] != "unfold" else five_s * task["iters"] / 5


# ------------------------------------------------------------------------------------------- staging
def read_inputs() -> list[dict]:
    if sha256(INPUTS) != INPUTS_SHA256:
        raise Refused("inputs.json isn't the pinned list")
    return json.loads(INPUTS.read_text())["files"]


def stage_one(entry: dict, dest: Path) -> dict | None:
    """The first of the entry's places whose file has the sha256 is copied. None if an optional file has none."""
    import ref_g1
    target, tried = dest / entry["name"], []
    for src in entry["places"]:
        try:
            if ref_g1.copy_noatime(Path(src), target) == entry["sha256"]:
                return {"role": entry["role"], "source": src, "copy": str(target), "sha256": entry["sha256"]}
            tried.append(f"{src}: another sha256")
        except (OSError, ref_g1.GateFailure) as exc:
            tried.append(f"{src}: {type(exc).__name__}")
        target.unlink(missing_ok=True)
    if entry.get("optional"):
        return None
    raise Refused(f"{entry['role']}: {tried}")


def stage(form: str, run_dir: Path, dest: Path, truth: Path, truth_sha256: str) -> dict:
    need = roles(form)
    files = [f for f in read_inputs() if f["role"] in need]
    if (truth_sha256 == "none") != (form == "first") or truth.exists() == (truth_sha256 == "none"):
        raise Refused("the form first runs without a truth table, the others need one with its sha256")
    if truth_sha256 != "none":
        files.append({"role": "truth_ours", "places": [str(truth)], "sha256": truth_sha256, "name": "truth.json"})
    dest.mkdir(parents=True)  # refuses an existing folder
    with ThreadPoolExecutor(LANES) as pool:
        got = list(pool.map(lambda e: stage_one(e, dest), files))
    left = [e["role"] for e, g in zip(files, got) if g is None]
    rec = {"schema": SCHEMA, "form": form, "files": {g["role"]: g for g in got if g}, "left_out": left}
    with open(run_dir / "stage.json", "x") as fh:
        json.dump(rec, fh, indent=1)
    for g in rec["files"].values():
        if g["role"].split("_", 1)[1] in RECOIL:
            say(check="stage", source=g["source"])
    say(check="stage", files=len(rec["files"]), left_out=left)
    return rec


# ------------------------------------------------------------------------------------------- cells and sums
def boxes(x: np.ndarray) -> np.ndarray:
    """Every row's box, -1 for a value that is undefined or off the edges. Lower edge included, upper edge not."""
    out, ok = np.zeros(len(x), np.int64), np.ones(len(x), bool)
    for k, e in enumerate(BOXES):
        v = np.asarray(x[:, k], float)
        ok &= (v >= e[0]) & (v < e[-1])  # false for nan
        out = out * (len(e) - 1) + np.searchsorted(e, v, side="right") - 1
    return np.where(ok, out, -1)


def muon_bins(x: np.ndarray) -> np.ndarray:
    """Every row's T1 bin, -1 outside. As in T1, the last upper edge belongs to the last bin."""
    out, ok = np.zeros(len(x), np.int64), np.ones(len(x), bool)
    for k, e in enumerate((PT, PZ)):
        v = np.asarray(x[:, k], float)
        ok &= (v >= e[0]) & (v <= e[-1])
        out = out * (len(e) - 1) + np.minimum(np.searchsorted(e, v, side="right") - 1, len(e) - 2)
    return np.where(ok, out, -1)


class Counter:
    """Sums of weights over fixed rows, per box, per muon bin and outside, compared with the rows' total every time."""

    def __init__(self, x: np.ndarray):
        self.box, self.muon = boxes(x), muon_bins(x)
        lost = self.box < 0
        self.lost = [np.flatnonzero(lost & (self.muon >= 0)), np.flatnonzero(lost & (self.muon < 0))]

    def __call__(self, name: str, w=None) -> dict:
        from met_arms import cell_sums
        w = np.ones(len(self.box)) if w is None else np.asarray(w, float)
        if w.shape != self.box.shape or not np.all(np.isfinite(w)):
            raise Refused("a weight is missing or isn't finite")
        box, muon = cell_sums(self.box, w, N_BOX), cell_sums(self.muon, w, N_MUON)
        out, total, size = np.array([w[i].sum() for i in self.lost]), float(w.sum()), float(np.abs(w).sum())
        if abs(float(box.sum() + out.sum()) - total) > 1e-10 * size or \
                abs(float(muon.sum() + out[1]) - total) > 1e-10 * size:
            raise Refused("the bins and the rest don't add up to the events' total")
        return {f"{name}_box": box, f"{name}_muon": muon, f"{name}_out": out}


def by_iteration(rows: list[dict]) -> dict:
    return {k: np.stack([r[k] for r in rows]) for k in rows[0]}


# ------------------------------------------------------------------------------------------- the truth "ours"
def table_factor(table: dict, x: np.ndarray) -> np.ndarray:
    """Every event's true weight at its true values ``x``."""
    if table["schema"] != "science-t1g-truth/2" or [a.lower() for a in AXES] != table["axes"] or not table["factors"]:
        raise Refused("the truth's table has another form")
    ok, r = np.ones(len(x), bool), np.ones(len(x))
    for f in table["factors"]:
        edges, values = [np.asarray(e, float) for e in f["edges"]], np.asarray(f["values"], float)
        if len(f["axes"]) != len(edges) or len(set(f["axes"])) != len(edges) or not set(f["axes"]) <= set(range(5)) or \
                values.shape != tuple(len(e) - 1 for e in edges) or not all(np.all(np.diff(e) > 0) for e in edges):
            raise Refused("a factor's axes, edges and values don't belong together")
        idx = []
        for axis, e in zip(f["axes"], edges):
            v = np.asarray(x[:, axis], float)
            ok &= (v >= e[0]) & (v < e[-1])  # false for nan
            idx.append(np.clip(np.searchsorted(e, v, side="right") - 1, 0, len(e) - 2))
        r *= values[tuple(idx)]
    r = np.where(ok, r, float(table["outside"]))
    if not np.all(np.isfinite(r)) or np.any(r <= 0):
        raise Refused("every event needs one positive true weight")
    return r ** float(table["a"])


def true_weights(stage: dict, truth: str, d: dict) -> np.ndarray:
    if truth == "nominal":
        return np.ones(len(d["MCgen"]))
    return table_factor(json.loads(Path(stage["files"]["truth_ours"]["copy"]).read_text()), np.asarray(d["MCgen"]))


# ------------------------------------------------------------------------------------------- the inputs of one task
def load_file(stage: dict, response: str) -> dict:
    import pvl_lib
    import s5c_unfold
    path = Path(stage["files"][f"npz_{response}"]["copy"])
    with np.load(path, allow_pickle=True) as z:
        if pvl_lib.npz_axes(z) != AXES:
            raise Refused(f"{response}: not the five observables")
    d = s5c_unfold.load_inputs(path)
    for e, b in zip(d["edges"], BOXES):  # as hist_h.py's control 3: a box is a union of the unfold's cells
        if e[0] != b[0] or e[-1] != b[-1] or not all(np.min(np.abs(e - x)) < 1e-12 for x in b):
            raise Refused(f"{response}: the grid lacks an edge of the boxes")
    return d


def same(a, b) -> bool:
    a, b = np.asarray(a), np.asarray(b)
    return a.shape == b.shape and a.dtype == b.dtype and a.tobytes() == b.tobytes()


def match(normal: dict, other: dict, recoil: bool) -> list[str]:
    """Compares the two files bit for bit, row by row, in every variable but MCreco; for the 135 MeV recoil files also
    without the true E_avail and ``denom_nd``. Returns the variables compared, and refuses at the first difference."""
    done = []

    def need(name, a, b):
        if not same(a, b):
            raise Refused(f"the events differ in {name}")
        done.append(name)

    for k in SAME:
        if recoil and k == "denom_nd":
            continue
        if recoil and k == "MCgen":
            for i, axis in enumerate(AXES):
                if i != EAVAIL:
                    need(f"true {axis}", normal[k][:, i], other[k][:, i])
            continue
        need(k, normal[k], other[k])
    need("edges", np.concatenate(normal["edges"]), np.concatenate(other["edges"]))
    a, b = np.asarray(normal["MCreco"]), np.asarray(other["MCreco"])
    if a.shape != b.shape or a.dtype != b.dtype:
        raise Refused("MCreco has another shape or type")
    return done


def fake_data(normal: dict, reco: np.ndarray, r: np.ndarray) -> tuple[dict, dict]:
    """``fd_ct_closure.mismatch_inputs`` with a true weight: the events that pass both selections, at the reconstructed
    values ``reco``, with weight w_reco x r. The unfold gets those inside its window, no background, so no refinement
    runs. Returns its inputs and the sums of all fake events and of the used ones."""
    keep = np.asarray(normal["pass_reco"], bool) & np.asarray(normal["pass_truth"], bool)
    w = np.asarray(normal["w_reco"], float) * r
    sums = Counter(reco[keep])("reco_fake", w[keep])
    for k, e in enumerate(normal["edges"]):
        keep &= (reco[:, k] >= e[0]) & (reco[:, k] < e[-1])
    keep &= w > 0
    exp = {k: normal[k] for k in (*SAME, "MCreco", "edges")}
    exp.update(obs=reco[keep], obs_counts=w[keep], tmpl=np.zeros((0, reco.shape[1]), reco.dtype), tmpl_w=np.zeros(0))
    return exp, {**sums, **Counter(exp["obs"])("reco_used", exp["obs_counts"])}


# ------------------------------------------------------------------------------------------- one unfold
class Recorder:
    """``t3p_arms.traced_unfold_arm``'s recorder: the sums after every iteration. ``at_five`` runs after the fifth."""

    def __init__(self, unf_in: dict, r: np.ndarray, at_five=None):
        m = np.asarray(unf_in["pass_truth"], bool)
        self.pr = np.asarray(unf_in["pass_reco"], bool)[m]
        self.wt, self.wr = (np.asarray(unf_in[k], float)[m] for k in ("w_truth", "w_reco"))
        self.wr, r = self.wr[self.pr], np.asarray(r, float)[m]
        self.reco = Counter(np.asarray(unf_in["MCreco"])[m][self.pr])
        self.true = Counter(np.asarray(unf_in["MCgen"])[m])
        self.at_five, self.steps, self.checks = at_five, [], None
        self.fixed = {**self.reco("reco_true", self.wr * r[self.pr]), **self.reco("reco_prior", self.wr),
                      **self.reco("reco_n"), **self.true("true_true", self.wt * r), **self.true("true_prior", self.wt)}

    def on_iteration(self, k, w_pull, w_push, new_w):
        if k != len(self.steps) + 1:
            raise Refused("the iterations came out of order")
        f = self.wr * np.asarray(w_push, float)[self.pr]
        self.steps.append({**self.reco("reco_push", f), **self.reco("reco_push2", f ** 2),
                           **self.reco("reco_pull", self.wr * np.asarray(w_pull, float)[self.pr]),
                           **self.true("true_push", self.wt * w_push)})
        if k == 5 and self.at_five:
            self.at_five(self.out())

    def out(self) -> dict:
        return {**self.fixed, **by_iteration(self.steps)}

    def finish(self, unf_in, tracer):
        self.checks = {**tracer.checks, "arm": tracer.evidence["arm"]}


def write(path: Path, arrays: dict, meta: dict) -> None:
    import s5n_pseudo
    if path.exists() or s5n_pseudo.write_product(path, arrays, meta) != 0:
        raise Refused(f"{path.name} exists")


def base_meta(task: dict, stage: dict, files: list[str]) -> dict:
    return {"schema": SCHEMA, "status": "PRELIMINARY", "task": task, "input_sha256": {
        r: stage["files"][r]["sha256"] for r in files}, "code_sha256": code_digests(),
        "slurm_job": os.environ.get("SLURM_JOB_ID"), "numpy": np.__version__}


def code_digests() -> dict:
    """Every project file this process has imported, by its path below nd-unfolding or 2d-unfolding."""
    root = ND.parent
    files = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
    files.add(Path(__file__).resolve())
    return {str(p.relative_to(root)): sha256(p) for p in sorted(files) if root in p.parents and p.suffix == ".py"}


def check_params(params: list) -> None:
    want = {**CAPACITY, "random_state": SEED, "num_threads": THREADS, "deterministic": True, "force_row_wise": True}
    if len(params) != 3 or any(p.get(k) != v for p in params for k, v in want.items()):
        raise Refused("the three estimators don't have the ordinary settings")


def one_unfold(normal: dict, reco: np.ndarray, r: np.ndarray, arm: str, iters: int, at_five=None):
    """Unfolds the fake data at ``reco`` with true weights ``r``. Returns the sums, the estimators, the trace, and the
    number of fake events. ``at_five`` gets the sums after iteration 5."""
    import s5e_candidate
    import s5e_trace
    import t3p_arms
    s5e_candidate.install("R")
    exp, fake = fake_data(normal, reco, r)
    feat, w_ref, ev = s5e_trace.measured_side(exp, SEED, THREADS, None, np.float32)
    if ev["ran"] is not False or not np.array_equal(w_ref, exp["obs_counts"]):
        raise Refused("the fake data must reach the unfold unchanged")
    unf_in = s5e_trace.unf_inputs(exp, feat, w_ref)
    rec = Recorder(unf_in, r, at_five and (lambda sums: at_five({**sums, **fake})))
    _, params, _ = t3p_arms.traced_unfold_arm(unf_in, rec, SEED, THREADS, iters, arm, r)
    check_params(params)
    return {**rec.out(), **fake}, params, rec.checks, len(feat)


def matched(stage: dict, run_dir: Path, v: str) -> list[str]:
    """The variables in which response v's file was compared with the normal one before the first unfold."""
    if v == "zero":
        return []
    rec = json.loads((run_dir / "pre" / f"match_{v}.json").read_text())
    if rec["sha256"] != [stage["files"][f"npz_{x}"]["sha256"] for x in ("zero", v)] or not rec["variables"]:
        raise Refused(f"{v}: not matched with the normal file")
    return rec["variables"]


def unfold(task: dict, stage: dict, run_dir: Path) -> None:
    t0, resp = time.time(), task["response"]
    compared, normal = matched(stage, run_dir, resp), load_file(stage, "zero")
    reco = np.asarray(normal["MCreco"]) if resp == "zero" else np.asarray(load_file(stage, resp)["MCreco"])
    r = true_weights(stage, task["truth"], normal)
    files = ["npz_zero"] + [f"npz_{resp}"] * (resp != "zero") + ["truth_ours"] * (task["truth"] == "ours")
    meta = {**base_meta(task, stage, files), "compared": compared, "rows": len(reco)}

    def save(name, arrays, **extra):
        write(run_dir / "runs" / f"{name}.npz", arrays,
              {**meta, "product": name, "seconds": round(time.time() - t0, 1), **extra})

    five = (lambda sums: save("B1", sums, iterations=5)) if task["id"] == "B2" else None
    arrays, params, trace, n = one_unfold(normal, reco, r, task["arm"], task["iters"], five)
    save(task["id"], arrays, iterations=task["iters"], trace=trace, estimator_params=params, n_fake=n)


# ------------------------------------------------------------------------------------------- before the first unfold
def pretasks(stage: dict) -> list[str]:
    """A row match for every changed file, then a small real fit for every arm of the form."""
    todo = tasks(set(stage["files"]), stage["form"])
    return [f"match_{v}" for v in sorted({t["response"] for t in todo} - {"zero"})] + \
        [f"fit_{a}" for a in sorted({t["arm"] for t in todo if t["kind"] == "unfold"})]


def precheck(name: str, stage: dict, run_dir: Path) -> None:
    if name not in pretasks(stage):
        raise Refused(f"{name} isn't a check of this run")
    kind, what = name.split("_", 1)
    t0, normal = time.time(), load_file(stage, "zero")
    if kind == "match":
        other = load_file(stage, what)
        names = match(normal, other, what in RECOIL)
        a, b = np.asarray(normal["MCreco"]), np.asarray(other["MCreco"])
        if same(a, b):
            raise Refused(f"{what}: the reconstructed values aren't changed")
        rec = {"variables": names, "rows": len(a), "reco_muon_also_equal": same(a[:, :2], b[:, :2])}  # not required
        full = {**rec, "sha256": [stage["files"][f"npz_{x}"]["sha256"] for x in ("zero", what)]}
    else:  # the first rows, two iterations, at the reconstructed values of one changed file
        changed = next(t["response"] for t in tasks(set(stage["files"]), stage["form"]) if t["response"] in RESPONSES_B)
        part = {k: np.asarray(normal[k])[:TRIAL_ROWS] for k in
                ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco")}
        r = true_weights(stage, "nominal" if stage["form"] == "first" else "ours", part)
        reco = np.asarray(load_file(stage, changed)["MCreco"])[:TRIAL_ROWS]
        arrays, _, _, n = one_unfold({**normal, **part}, reco, r, what, 2)
        if n == 0 or np.any(arrays["reco_push_box"].sum(axis=1) <= 0):
            raise Refused("the small fit gave no counts")
        full = rec = {"rows": len(reco)}
    (run_dir / "pre").mkdir(exist_ok=True)
    with open(run_dir / "pre" / f"{name}.json", "x") as fh:
        json.dump(full, fh)
    say(check=name, **{"pass": True}, seconds=round(time.time() - t0, 1), **rec)


# ------------------------------------------------------------------------------------------- one fold (step A)
def final_push(path: Path, npz_sha: str, d: dict) -> np.ndarray:
    """The unfolding weight of every event that passes the truth selection. The file holds w_truth x weight, float32."""
    import ensemble_common
    m = np.asarray(d["pass_truth"], bool)
    with np.load(path, allow_pickle=False) as z:
        if set(z.files) != {"w", "meta"}:
            raise Refused("the weight file holds something else")
        w, meta = np.asarray(z["w"]), json.loads(str(z["meta"]))
    rows = np.flatnonzero(m).astype(np.uint32)
    if (meta["input_npz_sha256"], meta["definition"], meta["dtype"]) != (npz_sha, "139", "float32") or \
            w.shape != rows.shape or meta["entry_sha256"] != ensemble_common.entry_sha256(rows):
        raise Refused("the weights don't belong to these events")
    wt, w = np.asarray(d["w_truth"], float)[m], w.astype(float)
    if np.any(wt < 0) or np.any((wt == 0) & (w != 0)):
        raise Refused("a weight without a starting weight")
    return np.divide(w, wt, out=np.zeros(len(w)), where=wt > 0)


def truth(task: dict, stage: dict, run_dir: Path) -> None:
    """Before any unfold: the simulation and the truth "ours" at 139.57 MeV, for science's distance."""
    t0, d = time.time(), load_file(stage, "zero")
    r = true_weights(stage, "ours", d)
    m, pr = np.asarray(d["pass_truth"], bool), np.asarray(d["pass_reco"], bool)
    o = {}
    for name, x, w, rows in (("reco", d["MCreco"], d["w_reco"], pr & m), ("nontrue", d["MCreco"], d["w_reco"], pr & ~m),
                             ("true", d["MCgen"], d["w_truth"], m)):
        count, w = Counter(np.asarray(x)[rows]), np.asarray(w, float)[rows]
        o.update(**count(f"{name}_prior", w), **count(f"{name}_true", w * r[rows]))
    write(run_dir / "runs" / "T.npz", o, {**base_meta(task, stage, ["npz_zero", "truth_ours"]), "product": "T",
          "rows": len(m), "left_out_nontrue": int(np.sum(pr & ~m)), "seconds": round(time.time() - t0, 1)})
    say(task="T", check="reconstructed events outside the truth selection, left out of the fake data",
        rows=int(np.sum(pr & ~m)))


def fold(task: dict, stage: dict, run_dir: Path) -> None:
    t0, v = time.time(), task["response"]
    files = [f"npz_{v}", f"bkg_{v}", f"weights_{v}"]
    d = load_file(stage, v)
    compared = matched(stage, run_dir, v)
    push = final_push(Path(stage["files"][f"weights_{v}"]["copy"]), stage["files"][f"npz_{v}"]["sha256"], d)
    with np.load(stage["files"][f"bkg_{v}"]["copy"], allow_pickle=False) as z:
        bx, bw = np.asarray(z["bkg_reco"]), np.asarray(z["bkg_w"], float)
    m, pr = np.asarray(d["pass_truth"], bool), np.asarray(d["pass_reco"], bool)
    reco, wr = np.asarray(d["MCreco"]), np.asarray(d["w_reco"], float)
    count, w = Counter(reco[m & pr]), wr[m & pr]
    f = w * push[pr[m]]
    back = Counter(bx)
    o = {**count("reco_push", f), **count("reco_push2", f ** 2), **count("reco_prior", w), **count("reco_n"),
         **Counter(reco[pr & ~m])("nontrue_prior", wr[pr & ~m]), **Counter(np.asarray(d["measured"]))("data"),
         **back("bkg", bw), **back("bkg2", bw ** 2)}
    write(run_dir / "runs" / f"{task['id']}.npz", o, {**base_meta(task, stage, files), "product": task["id"],
          "compared": compared, "rows": len(reco), "seconds": round(time.time() - t0, 1)})


def run(task_id: str, stage: dict, run_dir: Path) -> None:
    task = next((t for t in tasks(set(stage["files"]), stage["form"]) if t["id"] == task_id), None)
    if task is None:
        raise Refused(f"{task_id} isn't a task of this run")
    t0 = time.time()
    {"unfold": unfold, "fold": fold, "truth": truth}[task["kind"]](task, stage, run_dir)
    say(task=task_id, **{"pass": True}, seconds=round(time.time() - t0, 1))


# ------------------------------------------------------------------------------------------- the time gate
def gate(task: dict, log: Path, t0: float, now: float, all_tasks: list[dict], limit: int) -> int:
    """Starts a task only if it would end before the limit less the reserve. A task that wouldn't is noted and left out,
    and a shorter one may still start."""
    if (log / "STOP").exists():
        (log / f"{task['id']}.left").write_text(f"{now}\n")
        return 3
    if (log / f"{task['id']}.end").exists():
        return 4
    five = FIVE_S
    for t in all_tasks:
        a, b = log / f"{t['id']}.start", log / f"{t['id']}.end"
        if t["kind"] == "unfold" and b.exists():
            five = max(five, (float(b.read_text()) - float(a.read_text())) * 5 / t["iters"])
    if now + estimate(task, five) > t0 + limit - RESERVE_S:
        (log / f"{task['id']}.left").write_text(f"{now}\n")
        return 5
    (log / f"{task['id']}.start").write_text(f"{now}\n")
    return 0


# ------------------------------------------------------------------------------------------- the controls
def check(stage: dict, run_dir: Path) -> dict:
    """What every finished product must satisfy, and which parts are complete. A part is complete only if all of its
    declared products are there and pass; the readings use complete parts only."""
    todo = tasks({f"npz_{v}" for v in (*RESPONSES_A, *RECOIL)}, "all")  # a part of another form is "not complete" here
    have, failed, parts = {}, [], {}
    for t in todo:
        for name in products(t):
            part = "B1" if name == "B1" else t["part"]
            path = run_dir / "runs" / f"{name}.npz"
            good = path.exists()
            if good:
                with np.load(path, allow_pickle=False) as z:
                    p = {k: z[k] for k in z.files}
                meta = json.loads(str(p.pop("meta")))
                good = meta["schema"] == SCHEMA and meta["product"] == name and meta["task"] == t and \
                    meta["input_sha256"] == {r: stage["files"][r]["sha256"] for r in meta["input_sha256"]} and \
                    all(np.all(np.isfinite(a)) for a in p.values())
                have[name] = p
                if not good:
                    failed.append(f"{name}: record")
            parts[part] = parts.get(part, True) and good
    b = {n: p for n, p in have.items() if n != "T" and not n.startswith("A_")}
    if "T" in have:  # the same simulation and the same truth as in the unfolds
        for n, p in b.items():
            if not same(p["reco_prior_box"], have["T"]["reco_prior_box"]):
                failed.append(f"{n}: another simulation than in T")
            if n[:2] in ("B1", "B2", "B3", "B5") and not same(p["reco_true_box"], have["T"]["reco_true_box"]):
                failed.append(f"{n}: another truth than in T")
    ref = next(iter(b.values()), None)
    for n, p in b.items():
        for k in ("reco_prior_box", "true_prior_box", "reco_n_box"):  # one simulation, one normal response
            if not same(p[k], ref[k]):
                failed.append(f"{n}: {k} differs from the other runs'")
        if (n == "C0" or n.startswith("B4_")) and not (same(p["reco_true_box"], p["reco_prior_box"])
                                                       and same(p["true_true_box"], p["true_prior_box"])):
            failed.append(f"{n}: the simulation's own truth has weights other than 1")
    ours = [p for n, p in b.items() if n[:2] in ("B1", "B2", "B3", "B5")]
    if any(not same(p["reco_true_box"], ours[0]["reco_true_box"]) for p in ours):
        failed.append("the true weights differ between runs of the same truth")
    if "B1" in have and "B2" in have and any(
            not same(have["B1"][k], have["B2"][k][:5]) for k in ("reco_push_box", "reco_pull_box", "true_push_box")):
        failed.append("B1 isn't the first five iterations of B2")
    for n in ("C0", "B1", "B3"):  # normal response: the fake data ARE the unfold's own events at their true weights
        if n in have and not all(np.allclose(have[n][f"reco_fake_{x}"], have[n][f"reco_true_{x}"], rtol=1e-12, atol=0)
                                 for x in ("box", "muon", "out")):
            failed.append(f"{n}: the fake data aren't the events with their true weights")
    a = [p for n, p in have.items() if n.startswith("A_")]
    if any(not same(p["data_box"], a[0]["data_box"]) for p in a):
        failed.append("step A: the measured events differ between the files")
    return {"schema": SCHEMA, "form": stage["form"], "pass": not failed, "failed": failed, "complete": parts,
            "left_out": stage["left_out"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    opts = {"stage": ("form", "run-dir", "dest", "truth", "truth-sha256"), "queue": ("stage",),
            "run": ("task", "stage", "run-dir"),
            "gate": ("task", "stage", "log", "t0"), "check": ("stage", "run-dir", "out"),
            "limit": ("form",), "pretasks": ("stage",), "precheck": ("task", "stage", "run-dir")}
    for cmd, names in opts.items():
        p = sub.add_parser(cmd, allow_abbrev=False)
        for n in names:
            kind = str if n in ("task", "truth-sha256", "form") else float if n == "t0" else Path
            p.add_argument(f"--{n}", required=True, type=kind, choices=FORMS if n == "form" else None)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "limit":
            print(FORMS[a.form][1])
        elif a.cmd == "stage":
            stage(a.form, a.run_dir, a.dest, a.truth, a.truth_sha256)
        else:
            rec = json.loads(a.stage.read_text())
            todo = tasks(set(rec["files"]), rec["form"])
            if a.cmd == "queue":
                print("\n".join(t["id"] for t in todo))
            elif a.cmd == "pretasks":
                print("\n".join(pretasks(rec)))
            elif a.cmd == "precheck":
                precheck(a.task, rec, a.run_dir)
            elif a.cmd == "run":
                run(a.task, rec, a.run_dir)
            elif a.cmd == "gate":
                return gate(next(t for t in todo if t["id"] == a.task), a.log, a.t0, time.time(), todo,
                            limit_s(rec["form"]))
            else:
                res = check(rec, a.run_dir)
                with open(a.out, "x") as fh:
                    json.dump(res, fh, indent=1)
                say(check="controls", **{"pass": res["pass"]}, complete=res["complete"])
                return 0 if res["pass"] else 1
    except Refused as exc:
        print(f"REFUSED {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
