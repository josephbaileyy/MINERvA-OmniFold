#!/usr/bin/env python3
"""The larger-tree test (step 1 of the bias plan): its 50 runs, the 32 rounding repeats after a pass, their controls and the check inside the dry job.

Declaration: DECLARATION-step1.md, sha256 ``DECLARATION_SHA256``; the runs of arm OD are defined in its annex.

THE LOOP, THE ARMS AND THE RUNNER ARE NOT RE-IMPLEMENTED. One run is ``s5p_nullexp.main`` with the arms of
``missed_event/met_arms.py``; larger trees come from the runner's own ``--capacity`` (``s5p_numerics
.omnifold_capacity``). New here: ten iterations, the drawn shapes (``lt_shapes``) and the rounding repeats.

A task is (arm, trees, truth, seed, shift):
  arm    B0 traced, ten iterations (iteration 5 is kept as ``xs_k5``); B0u untraced, five; OP two; OD five
  trees  S = 100 trees, 8 leaves (the method as used); L = 400 trees, 31 leaves. The refinement keeps 400 and 31.
  shift  0, or 1-8: every coordinate moved by up to half a unit in its last float32 digit, never across a bin edge
         (``s5p_numerics.jittered``). The truth weights are those of the unmoved events.

THE PRODUCT, ``<run dir>/runs/<arm><trees>/<truth>/<runner_name>``, holds ``met_probe``'s arrays (its docstring names
them) with K the arm's iterations, and ``xs_k5`` and, for ten iterations, ``xs_k10``. ``meta`` has the runner's record
and the block ``lt`` (``BLOCK`` names its fields).

MEASURES: the declared products, and whether the controls pass. CANNOT AUTHORIZE: a reading (lt_read.py), an estimator
change, or a run. Nothing here prints a bias, a gain or a spread: ``say`` is the only way out.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
import traceback
import types
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for _p in (HERE, ND, ND / "tier3", ND / "pv-ladder", ND / "prior_retention", ND / "missed_event"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import met_probe as M  # noqa: E402  (inputs, pins, staging, comparisons)
import lt_shapes as S  # noqa: E402

MA, P, T, esp = M.MA, M.P, M.T, M.esp
Refused, sha256_path, read_json = M.Refused, M.sha256_path, M.read_json
SCHEMA = "larger-trees/1"
DECLARATION_SHA256 = "d0be120e5831337a78362faff11da3ce93dc2b9ba8fb5a22b54fbd8dddaae5d6"
CODE_PINS = {**M.CODE_PINS,
             "nd-unfolding/missed_event/met_arms.py": "7b2b5a99f9eee14a175437534f14623e4e36c03fb1c708b607d75d4db943f8ba",
             "nd-unfolding/missed_event/met_probe.py": "4d00435559d1ed1e3bc68c30d65847875540a3f74ff882aaa057ab33041359f2"}
OWN_CODE = ("lt_shapes.py", "lt_probe.py")
READERS = ("lt_read.py", "lt_read_annex.py")  # their sums go into the manifest, before the first product exists
TECHNICAL = 75  # a run's exit code after an I/O or memory error; with a signal (128 and more), the only repeatable ends
STRENGTHS = HERE / "strengths.json"  # lt_shapes.measure's record, made by the sizes job
DRAW = HERE / "draw.json"  # lt_shapes.draw's record, with the sha256 of the strengths
SOURCES = [e for e in M.SOURCES if e["role"] != "ratio_genie_mec"]

# ------------------------------------------------------------------------------------------- the design (section 3)
TREES = {"S": (100, 8), "L": (400, 31)}
REFINEMENT = (400, 31)
ITERS = {"B0": 10, "B0u": 5, "OP": 2, "OD": 5}
PRIMARY, SPLITS = 991000, (994001, 994002, 994003, 994004)
SHIFTS = tuple(range(1, 9))
DEV = ("D1", "D2", "D3", "D4")
USED = ("gibuu", "nuwro", "q3")
NOMINAL = "nominal"
JOBS = ("dry1", "dry2", "mainA", "mainB")  # dry1 and dry2 are the two parts of one job
FIRST = JOBS[:3]  # what is graded; mainB, the rounding repeats, runs only after a pass
GRADE_SCHEMA = "larger-trees-read/1"
N_TASKS = {"dry1": 4, "dry2": 14, "mainA": 32, "mainB": 32}
LANES = {"dry1": 4, "dry2": 8, "mainA": 8, "mainB": 8}
JOB_LIMIT_H = {"sizes": 0.25, "dry": 2.25, "mainA": 2.5, "mainB": 3.25}  # together the cap, 8.25 node-hours
SECONDS = {"B0S": 1149.0, "B0L": 2903.0, "B0uS": 527.0, "B0uL": 1404.0, "ODS": 575.0, "ODL": 1452.0, "OPS": 230.0,
           "OPL": 581.0}  # section 7's estimates, eight at once; the dry job replaces them
GATE_FRACTION = 0.95
MEMORY_FRACTION = 0.8
_RNG = np.random.default_rng  # noise-free fake data swap this for a stand-in that draws nothing; a shift needs the real one


class Task(NamedTuple):
    arm: str
    trees: str
    truth: str
    seed: int
    shift: int = 0

    @property
    def kind(self) -> str:
        return self.arm + self.trees

    @property
    def tid(self) -> str:
        return f"lt_{self.kind}_{self.truth}_s{self.seed}" + (f"_j{self.shift}" if self.shift else "")


def design() -> dict:
    """The committed strengths and draw: {"record", "shapes", "dev": D1.. -> shape}. Refuses a pair that doesn't belong
    together, or more weak truths than allowed."""
    rec, d = read_json(STRENGTHS), read_json(DRAW)
    try:
        if d.get("strengths_sha256") != sha256_path(STRENGTHS):
            raise S.ShapeError("draw.json was made from other strengths")
        if {k: d.get(k) for k in ("commit", "held_back", "development")} != S.draw(str(d.get("commit"))):
            raise S.ShapeError("draw.json is not the draw of its commit")
        made = (rec["declaration_sha256"], rec["input_sha256"], rec["code_sha256"]["lt_shapes.py"])
        if made != (DECLARATION_SHA256, SOURCES[0]["sha256"], sha256_path(HERE / "lt_shapes.py")):
            raise S.ShapeError("strengths.json was made from another declaration, event file or lt_shapes.py")
        S.check_strong(rec, d)
        return {"record": rec, "shapes": S.check_record(rec), "dev": d["development"], "commit": d["commit"]}
    except (S.ShapeError, KeyError, TypeError) as e:
        raise Refused(str(e)) from None


def tasks_of(job: str, dev: dict) -> list[Task]:
    """A job's tasks in queue order: longest first, then by id."""
    d1 = dev["D1"]

    def pair(truth, seed=PRIMARY, shift=0, arm="B0"):
        return [Task(arm, t, truth, seed, shift) for t in TREES]
    if job == "dry1":
        out = [Task(arm, "L", "gibuu", PRIMARY) for arm in ITERS]
    elif job == "dry2":
        out = [Task(arm, "S", "gibuu", PRIMARY) for arm in ITERS] + pair(NOMINAL) + pair("gibuu", SPLITS[0], arm="OD")
        out += [t for s in SPLITS[:3] for t in pair("gibuu", s)]
    elif job == "mainA":
        out = [t for x in (*dev.values(), "nuwro", "q3") for t in pair(x)]
        out += [t for s in SPLITS for t in pair(d1, s)] + pair("gibuu", SPLITS[3]) + pair("q3", arm="OP")
        out += [t for x in ("nuwro", "q3") for s in (PRIMARY, SPLITS[0]) for t in pair(x, s, arm="OD")]
    elif job == "mainB":
        out = [t for x in (d1, "gibuu") for j in SHIFTS for t in pair(x, shift=j)]
    else:
        raise Refused(f"unknown job {job!r}")
    if len(set(out)) != N_TASKS[job] or len(out) != N_TASKS[job]:
        raise Refused(f"{job} has {len(out)} tasks, not the declared {N_TASKS[job]}")
    return sorted(out, key=lambda t: (-SECONDS[t.kind], t.tid))


def all_tasks(dev: dict, jobs=JOBS) -> list[Task]:
    return [t for j in jobs for t in tasks_of(j, dev)]


def part_of(t: Task) -> str:
    """What a task's loss or failed control voids (sections 4 and 6). "printed": the splits, which have no rule; "main B":
    the rounding repeats, which run after the grade."""
    if t.arm in ("OP", "OD"):
        return {"OP": "section 5", "OD": "annex"}[t.arm]
    if t.shift:
        return "main B"
    return "printed" if t.arm == "B0" and t.seed != PRIMARY else "grade"


def alternative(truth: str, des: dict) -> dict | None:
    """A truth's file, kind, strength and sha256 for the runner; None for the starting simulation."""
    if truth == NOMINAL:
        return None
    if truth in USED:
        what, kind, amp = M.ALTERNATIVE[truth]
        return {"role": what if what in {e["role"] for e in SOURCES} else None, "path": what, "kind": kind, "amp": amp,
                "sha256": CODE_PINS.get(what) or M.pin_of(what)}
    if truth not in des["dev"].values():
        raise Refused(f"{truth} is not a truth of this step")
    return {"role": None, "path": str(STRENGTHS.relative_to(REPO)), "kind": S.TRUTH_PREFIX + truth,
            "amp": des["shapes"][truth]["strength"], "sha256": sha256_path(STRENGTHS)}


# ------------------------------------------------------------------------------------------- what may be printed
_size, _count = M._is_size, M.is_count
SAYABLE = {**dict.fromkeys(("tasks", "staged", "checked", "failed"), _count),
           **dict.fromkeys(("largest_deviation", "wall_h", "limit_h", "peak_gib", "needed_gib", "allowed_gib", "slowdown"), _size),
           "job": lambda x: x in (*JOBS, "dry", "sizes"), "control": lambda x: x in CONTROLS,
           "pass": lambda x: isinstance(x, bool), "voids": lambda x: set(x) <= {"grade", "section 5", "annex", "main B"},
           "queued": lambda x: set(x) == set(JOBS) and all(_count(v) for v in x.values())}


def say(**rec) -> None:
    bad = sorted(k for k, v in rec.items() if k not in SAYABLE or not SAYABLE[k](v))
    if bad:
        raise RuntimeError(f"not printable before the one read: {bad}")
    print(json.dumps(rec), flush=True)


# ------------------------------------------------------------------------------------------- the queue
def own_digest(with_design: bool = True) -> str:
    """One sha256 over the digests of this study's code and, for the runs, its strengths and draw."""
    files = [HERE / n for n in OWN_CODE] + ([STRENGTHS, DRAW] if with_design else [])
    return hashlib.sha256("".join(sha256_path(f) for f in files).encode()).hexdigest()


def manifest(sources=None) -> dict:
    return {"schema": SCHEMA, "declaration_sha256": DECLARATION_SHA256, "files": SOURCES if sources is None else sources,
            "readers": {n: sha256_path(HERE / n) for n in READERS}}


def runner_argv(run_dir: Path, t: Task, des: dict) -> list[str]:
    """The runner's noise-free line at the starting simulation for this split, with this task's settings."""
    stage, runs = Path(run_dir) / "stage", Path(run_dir) / "runs"
    at = {e["role"]: stage / e["name"] for e in SOURCES}
    a = types.SimpleNamespace(npz=at["of_inputs_5d"], bkg=at["bkg_dump"], bank=at["bank_cv"].parent, runs=runs,
                              detector_dir=stage / "no-detector-band-is-drawn",
                              expect_npz_sha256=M.pin_of("of_inputs_5d"), expect_bkg_sha256=M.pin_of("bkg_dump"))
    argv = P.runner_argv(a, "B0", NOMINAL, t.seed)
    for opt, value in (("--iters", str(ITERS[t.arm])), ("--tag", tag_of(t)), ("--out", str(runs / t.kind / t.truth))):
        T._set(argv, opt, value)
    if t.trees == "L":
        argv += ["--capacity", ",".join(map(str, TREES["L"]))]
    alt = alternative(t.truth, des)
    if alt is not None:
        argv += ["--alternative", str(at.get(alt["role"], alt["path"])), "--alternative-truth", alt["kind"],
                 "--alternative-amplitude", str(alt["amp"])]
    return argv


def tag_of(t: Task) -> str:
    """The runner names its file <tag>_s<seed>.npz, so a shift goes in front of the seed there."""
    return f"lt_{t.kind}_{t.truth}" + (f"_shift{t.shift}" if t.shift else "")


def runner_name(t: Task) -> str:
    return f"{tag_of(t)}_s{t.seed}.npz"


def product_path(runs: Path, t: Task) -> Path:
    return Path(runs) / t.kind / t.truth / runner_name(t)


def queue_lines(run_dir: Path, job: str, des: dict) -> list[str]:
    """Tab-separated id, kind, seconds, script, arguments; each line carries ``own_digest``."""
    code = own_digest()
    out = [f"# larger-tree queue {job}: columns id, kind, seconds, script, arguments (longest first)",
           f"# declaration sha256 {DECLARATION_SHA256}"]
    for t in tasks_of(job, des["dev"]):
        argv = ["run", "--task", t.tid, "--stage", f"{run_dir}/stage.json", "--code", code, "--",
                *runner_argv(run_dir, t, des)]
        out.append("\t".join([t.tid, t.kind, str(SECONDS[t.kind]), "larger_trees/lt_probe.py", *argv]))
    return out


def check_stage(rec: dict, sources=None) -> dict[str, Path]:
    want = SOURCES if sources is None else sources
    files = {e["role"]: e for e in rec["files"]}
    if rec.get("declaration_sha256") != DECLARATION_SHA256 or len(files) != len(rec["files"]) or \
            set(files) != {e["role"] for e in want}:
        raise Refused("the stage record is not this study's")
    for e in want:
        got = files[e["role"]]
        if got["sha256"] != e["sha256"] or Path(got["copy"]) != Path(rec["dest"]) / e["name"]:
            raise Refused(f"the stage record's {e['role']} is not the pinned 139.57 MeV file")
    return {role: Path(e["copy"]) for role, e in files.items()}


def preflight(run_dir: Path, job: str) -> None:
    """Before a job writes anything: the pins, the inputs' lists, the strengths and the draw, the queues line for line,
    and for the dry job the manifest and the inputs themselves."""
    P.check_pins(CODE_PINS, REPO)
    M.check_139()
    if job == "sizes":
        M.check_sources(SOURCES[:1])
        return
    des = design()
    if job == "dry":
        if read_json(run_dir / "manifest.json") != manifest():
            raise Refused("the manifest is not this study's")
        M.check_sources(SOURCES)
    else:
        check_stage(read_json(run_dir / "stage.json"))
    if job == "mainB":
        check_passed(run_dir, des["dev"])
    for q in ("dry1", "dry2") if job == "dry" else (job,):
        if (run_dir / "queues" / f"{q}.tsv").read_text() != "\n".join(queue_lines(run_dir, q, des)) + "\n":
            raise Refused(f"the {q} queue is not the declared {N_TASKS[q]} tasks")


def listed(run_dir: Path, dev: dict, jobs=FIRST) -> dict[str, str]:
    """{path under the run folder: sha256} from the jobs' SHA256SUMS, each of which names only its own job's products."""
    out: dict[str, str] = {}
    for job in jobs:
        f = run_dir / f"log-{job}" / "SHA256SUMS"
        own = {str(product_path(run_dir / "runs", t).relative_to(run_dir)) for t in tasks_of(job, dev)}
        for ln in f.read_text().splitlines():
            m = re.fullmatch(r"([0-9a-f]{64})  (runs/\S+)", ln)
            if not m or m[2] not in own or m[2] in out:
                raise Refused(f"{f}: a line is not a sha256 and one of this job's products")
            out[m[2]] = m[1]
    return out


def check_passed(run_dir: Path, dev: dict) -> None:
    """The rounding repeats need the finished grade as ``grade.json`` in the run folder: of these products, with a candidate
    that goes on."""
    if not (run_dir / "grade.json").exists():
        raise Refused("the rounding repeats run only after a pass: there is no grade.json")
    g = read_json(run_dir / "grade.json")
    if (g.get("schema"), g.get("declaration_sha256")) != (GRADE_SCHEMA, DECLARATION_SHA256) \
            or g.get("product_sha256") != listed(run_dir, dev):
        raise Refused("grade.json is not the grade of these products")
    if g.get("graded") is not True or g.get("goes_on") not in ("L5", "L10"):
        raise Refused("the rounding repeats run only after a pass: no candidate goes on")


# ------------------------------------------------------------------------------------------- the checks of one run
def check_namespace(ns, t: Task, des: dict, run_dir: Path) -> str | None:
    """The refusal, decided on the runner's own parsed arguments."""
    if getattr(ns, "config", None) != "R":
        return "every arm is built on configuration (e): --config must be R"
    if not (getattr(ns, "expectation", False) and getattr(ns, "no_nuisance", False)):
        return "the pseudo-data are noise-free: --expectation and --no-nuisance are required"
    if getattr(ns, "mc_fraction", None) != "half":
        return "every run unfolds with half of the simulation"
    if getattr(ns, "iters", None) != ITERS[t.arm]:
        return f"arm {t.arm} runs {ITERS[t.arm]} iterations, not {getattr(ns, 'iters', None)}"
    if getattr(ns, "capacity", None) != (None if t.trees == "S" else ",".join(map(str, TREES["L"]))):
        return f"trees {t.trees} are {TREES[t.trees]}: --capacity {getattr(ns, 'capacity', None)} is not"
    if getattr(ns, "pseudo_seeds", None) != f"{t.seed}:{t.seed}":
        return f"the split of this task is {t.seed}"
    if getattr(ns, "estimator_seed", None) != 42 or getattr(ns, "threads", None) != 32:
        return "the estimator seed is 42 and the thread count 32"
    if Path(ns.out) / f"{ns.tag}_s{t.seed}.npz" != product_path(run_dir / "runs", t):
        return f"the product of this task is {product_path(run_dir / 'runs', t)}"
    if ns.expect_npz_sha256 != M.pin_of("of_inputs_5d") or ns.expect_bkg_sha256 != M.pin_of("bkg_dump"):
        return "the expected input digests are not the 139.57 MeV files'"
    if str(getattr(ns, "hypothesis", "")) != M.HYPOTHESIS:
        return f"the hypothesis is {M.HYPOTHESIS}"
    alt = alternative(t.truth, des)
    if (alt is None) != (getattr(ns, "alternative", None) is None):
        return f"truth {t.truth} has {'no' if alt is None else 'an'} alternative"
    if alt is not None and (ns.alternative_truth, float(ns.alternative_amplitude)) != (alt["kind"], alt["amp"]):
        return f"truth {t.truth} is {alt['kind']} at {alt['amp']}"
    return None


def check_files(ns, t: Task, des: dict, copies: dict[str, Path]) -> dict[str, str | None]:
    """Every input is the staged copy, or the committed file, that carries its pin; returns the digests."""
    alt = alternative(t.truth, des)
    pins = input_pins(t, des)
    where = {"of_inputs_5d": (ns.npz, copies["of_inputs_5d"]), "bkg_dump": (ns.bkg, copies["bkg_dump"]),
             "bank_cv": (ns.bank / "cv.npz", copies["bank_cv"]), "hypothesis": (ns.hypothesis, REPO / M.HYPOTHESIS)}
    if alt is not None:
        where["alternative"] = (ns.alternative, copies[alt["role"]] if alt["role"] else REPO / alt["path"])
    for role, (got, want) in where.items():
        if Path(got).resolve() != Path(want).resolve():
            raise Refused(f"{role}: {got} is not the staged or committed file")
        if role not in ("of_inputs_5d", "bkg_dump") and sha256_path(Path(got)) != pins[role]:  # the runner hashes those
            raise Refused(f"{role}: {got} is not its pinned file")
    return pins


def input_pins(t: Task, des: dict) -> dict[str, str | None]:
    alt = alternative(t.truth, des)
    return {**{r: M.pin_of(r) for r in ("of_inputs_5d", "bkg_dump", "bank_cv")},
            "hypothesis": CODE_PINS[M.HYPOTHESIS], "alternative": alt and alt["sha256"]}


# ------------------------------------------------------------------------------------------- the product
def product_arrays(arm: str) -> dict:
    """Every array of an arm's product: name -> (i or f, shape)."""
    out = dict(M.RUNNER_ARRAYS)
    if arm != "B0u":
        out.update(M.TRACE_ARRAYS)
        out.update({f"xs_k{k}": ("f", (M._F,)) for k in (5, 10) if k <= ITERS[arm]})
    size = {M._F: M.N_FINE, M._K: ITERS[arm]}
    return {k: (kind, tuple(size.get(n, n) for n in shape)) for k, (kind, shape) in out.items()}


def array_problem(arrays, arm: str) -> str | None:
    want = product_arrays(arm)
    names = set(arrays)
    if names != set(want):
        return f"the product's arrays are not the documented ones: {sorted(names ^ set(want))}"
    for k, (kind, shape) in want.items():
        x = np.asarray(arrays[k])
        if x.shape != shape or x.dtype != (np.int64 if kind == "i" else np.float64) or not np.all(np.isfinite(x)):
            return f"{k} is not a finite {kind}8 array of shape {shape}"
    return None


BLOCK = ("schema", "declaration_sha256", "arm", "trees", "truth", "seed", "shift", "iters", "input_sha256",
         "code_sha256", "input_columns", "evidence")


def code_digests() -> dict[str, str]:
    own = {f"nd-unfolding/larger_trees/{f.name}": sha256_path(f) for f in (*(HERE / n for n in OWN_CODE), STRENGTHS, DRAW)}
    return {**CODE_PINS, **own}


def block(t: Task, des: dict, evidence, columns=None) -> dict:
    vals = (SCHEMA, DECLARATION_SHA256, t.arm, t.trees, t.truth, t.seed, t.shift, ITERS[t.arm], input_pins(t, des),
            code_digests(), list(P.AXES) if columns is None else columns, evidence)
    return dict(zip(BLOCK, vals))


@contextmanager
def install(t: Task, des: dict, stage_rec: dict):
    """Rebinds, for one run, the runner's parse, build, unfold and writer."""
    import s5c_pseudo
    import s5e_trace
    import s5n_pseudo
    import s5p_numerics as N
    copies = check_stage(stage_rec)
    run_dir = Path(stage_rec["dest"]).parent
    state = {"columns": None, "builds": 0, "unfolds": 0, "r_A": None, "trace": {}, "evidence": None}
    saved = [(argparse.ArgumentParser, "parse_args", argparse.ArgumentParser.parse_args),
             (s5n_pseudo, "build_pseudo", s5n_pseudo.build_pseudo), (N, "unfold_one", N.unfold_one),
             (s5n_pseudo, "write_product", s5n_pseudo.write_product)]
    orig_parse, orig_build, orig_unfold, orig_write = (v for _, _, v in saved)
    # s5p_nullexp.main installs these through s5e_candidate and s5p_truths and never takes them out
    saved += [(s5n_pseudo, k, getattr(s5n_pseudo, k)) for k in ("refine_params", "code_digests", "truth_weight", "TRUTHS")]

    def parse_args(self, args=None, namespace=None):
        ns = orig_parse(self, args, namespace)
        if hasattr(ns, "pseudo_seeds"):  # the runner's own parse
            why = check_namespace(ns, t, des, run_dir)
            if why:
                raise Refused(why)
            if product_path(run_dir / "runs", t).exists():
                raise Refused(f"the product of {t.tid} exists")
            check_files(ns, t, des, copies)
            state["columns"] = list(P.check_columns(Path(ns.npz)))
        return ns

    def build_pseudo(inputs, bkg, truth_name, amplitude, split_key, pseudo_seed, ratio=None, **kw):
        if kw.get("no_background") or kw.get("prior_matches_truth"):
            raise Refused("the runner asked for a development option this study does not declare")
        r = np.asarray(s5n_pseudo.truth_weight(truth_name, inputs, amplitude, ratio), float)
        if t.shift:
            before = N.cell_membership(inputs, bkg["bkg_reco"])
            stand_in, np.random.default_rng = np.random.default_rng, _RNG
            try:
                inputs, bkg = N.jittered(inputs, bkg, t.shift)
            finally:
                np.random.default_rng = stand_in
            after = N.cell_membership(inputs, bkg["bkg_reco"])
            if any(not np.array_equal(before[k], after[k]) for k in before):
                raise Refused(f"shift {t.shift} moved an event into another cell")
        out = orig_build(inputs, bkg, truth_name, amplitude, split_key, pseudo_seed, ratio, **kw)
        state["r_A"] = r[~s5c_pseudo.half_mask(inputs["MCgen"].shape[0], split_key)]
        state["builds"] += 1
        return out

    def unfold_one(exp, dtype, estimator_seed, threads, iters, unfold_fn=None):
        if unfold_fn is not None:
            raise Refused("unfold_one was given an unfold function: the arm's own is the only one")
        if state["r_A"] is None or len(state["r_A"]) != len(exp["MCgen"]):
            raise Refused("r was not captured on the unfolding half")
        state["unfolds"] += 1
        dtype = np.float64 if t.shift else dtype  # float32 would round a shift away
        if t.arm == "B0u":
            return orig_unfold(exp, dtype, estimator_seed, threads, iters)
        feat, w_ref, ev = s5e_trace.measured_side(exp, estimator_seed, threads, None, dtype)
        unf_in = s5e_trace.unf_inputs(exp, feat, w_ref)
        rec = MA.MetRecorder(unf_in, state["r_A"], T._cell_matrix(), T._fine_map(), iters)
        xs, params, tracer = MA.traced_unfold(unf_in, rec, estimator_seed, threads, iters, t.arm, state["r_A"])
        state["trace"] = rec.arrays(tracer)
        state["evidence"] = {**tracer.evidence, "max_rel_close": rec.max_rel_close, "trace_checks": tracer.checks}
        return xs, {"refinement": ev, "estimator_params": params}

    def write_product(out, arrays, meta):
        if state["columns"] is None or state["builds"] != 1 or state["unfolds"] != 1:
            raise Refused(f"nothing is written: {state['builds']} builds, {state['unfolds']} unfolds")
        arrays = {**arrays, **state["trace"]}
        meta = {**meta, "lt": block(t, des, state["evidence"], state["columns"])}
        why = array_problem(arrays, t.arm) or trees_problem(meta, t)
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


def run(tid: str, stage_json: Path, code: str, rest: list[str]) -> int:
    P.check_pins(CODE_PINS, REPO)
    if code != own_digest():
        raise Refused("the code, the strengths or the draw is not the one this queue was written with")
    why = P.refuse_argv(rest)
    if why:
        raise Refused(why)
    des = design()
    t = {x.tid: x for x in all_tasks(des["dev"])}.get(tid)
    if t is None:
        raise Refused(f"{tid} is not a declared task")
    import s5p_nullexp
    rec = read_json(stage_json)
    if Path(stage_json) != Path(rec["dest"]).parent / "stage.json":
        raise Refused(f"{stage_json} is not the stage record of its own run folder")
    try:
        with install(t, des, rec), esp.pvl_truth(), S.shape_truth(des["commit"]):
            return s5p_nullexp.main(list(rest))
    except S.ShapeError as e:
        raise Refused(str(e)) from None


# ------------------------------------------------------------------------------------------- the controls
def trees_problem(meta: dict, t: Task) -> str | None:
    """Control "the right trees": trees, leaves and iterations read back from the fitted objects."""
    fits = [(e.get("n_estimators"), e.get("num_leaves"), e.get("num_threads")) for e in meta["estimator_params"]]
    if fits != [(*TREES[t.trees], 32)] * 3:
        return f"the three fits have {fits}, not {TREES[t.trees]}"
    ref = meta["refinement"]
    got = ref.get("ran") is True and tuple(ref["classifier_params"].get(k) for k in ("n_estimators", "num_leaves"))
    if got != REFINEMENT:
        return f"the background refinement has {got}, not {REFINEMENT}"
    ev = meta["lt"]["evidence"]
    if t.arm != "B0u" and ev["trace_checks"] != dict.fromkeys(("step1_mc_weights", "step2_pull_weights"), ITERS[t.arm]):
        return "the tracer's rebuild did not run at every iteration"
    return None


def product_problem(p: dict, meta: dict, t: Task, des: dict) -> str | None:
    """Why this file is not the product of this task, or None."""
    import s5c_pseudo
    ev = meta["lt"]["evidence"]
    bad = [k for k, v in block(t, des, ev).items() if meta["lt"].get(k) != v]
    alt, pins = alternative(t.truth, des), input_pins(t, des)
    runner = {"pseudo_seed": t.seed, "split_key": s5c_pseudo.split_key_for(t.seed), "iters": ITERS[t.arm], "config": "R",
              "capacity": None if t.trees == "S" else list(TREES["L"]), "nuisance_draw": None,
              "development": {"expectation": True, "mc_fraction": "half"},
              "input_npz_sha256": pins["of_inputs_5d"], "bkg_dump_sha256": pins["bkg_dump"]}
    bad += [k for k, v in runner.items() if k not in meta or meta[k] != v]
    if meta["hypothesis"]["sha256"] != pins["hypothesis"]:
        bad.append("hypothesis")
    got = meta["alternative"] and tuple(meta["alternative"][k] for k in ("sha256", "truth", "amplitude"))
    if got != (alt and (alt["sha256"], alt["kind"], alt["amp"])):
        bad.append("alternative")
    if bad:
        return f"the product's record differs in {bad}"
    if (ev is None) != (t.arm == "B0u"):
        return "the arm's record is missing, or an untraced run has one"
    if ev is not None:
        k = ITERS[t.arm]
        for name, on in {"max_rel_oracle": t.arm in ("OD", "OP"), "fill_is_regressors": t.arm == "OD"}.items():
            if len(ev[name]) != (k if on else 0) or not np.all(np.isfinite(np.asarray(ev[name], float))):
                return f"{name} is not one finite entry per iteration"
        if not (_size(ev["max_rel_close"]) and np.isfinite(ev["max_rel_close"])):
            return "max_rel_close is not a finite number"
    return array_problem(p, t.arm)


def sums_deviation(p: dict, ev: dict) -> float:
    """The fine-cell sums, turned into the sixteen cells, against Tier 3's own numbers, at every iteration."""
    dev = [ev["max_rel_close"]]
    for i in range(len(p["X16_pull"])):
        miss = MA.to_cells(p, p["wtpull_miss"][i])
        dev += [M._relative(MA.to_cells(p, p["wtpull_det"][i] + p["wtpull_miss"][i]), p["X16_pull"][i]),
                M._relative(miss, p["miss_share16"][i] * p["X16_pull"][i])]
    return float(np.max(dev))


CONTROLS = {  # name -> its limit. A failure voids "section 5" for OP, "annex" for OD, otherwise the grade. A missing
    # split, shift or OD run voids nothing: it is only reported.
    "product": 0.0,  # each file with its task (settings, hashes, arrays), and no file more
    "inputs-139": 0.0,  # each input's pin with the committed 139.57 MeV lists
    "same-estimator": 0.0,  # xs_k5 of the traced ten-iteration run with the untraced five-iteration one, bit for bit
    "trees": 0.0,  # trees, leaves and iterations as fitted
    "truth": 0.0,  # the true array, counts and starting sums of every run at the same truth and split, bit for bit
    "OP": MA.ARM_TOL,
    "annex": MA.ARM_TOL,
    "sums": MA.SUM_RTOL,
}
_VOIDS = {x: x for x in ("section 5", "annex", "main B")}  # everything else: the grade
TRUTH_KEYS = ("xtrue_flat", *(f"{k}{off}_{s}" for k in ("n", "wt", "wtr") for off in ("", "_off") for s in MA.SIDES))


def controls(run_dir: Path, jobs: tuple[str, ...]) -> dict:
    """The controls on the products of ``jobs``. A file that no declared task writes fails."""
    runs, des = Path(run_dir) / "runs", design()
    tasks = [t for j in jobs for t in tasks_of(j, des["dev"])]
    out = {c: {"pass": True, "checked": 0, "largest_deviation": 0.0, "failed": [], "voids": []} for c in CONTROLS}

    def note(control, what, dev, ok=True, part="grade", lost=False):
        c, dev = out[control], float(dev)
        c["checked"] += 1
        c["largest_deviation"] = max(c["largest_deviation"], dev if dev == dev else float("inf"))
        if not (ok and dev <= CONTROLS[control]):
            c["pass"] = False
            c["failed"].append(what)
            if not (lost and part in ("printed", "annex", "main B")):
                c["voids"] = sorted({*c["voids"], _VOIDS.get(part, "grade")})

    try:
        M.check_139()
        note("inputs-139", "inputs", 0.0)
    except Refused:
        note("inputs-139", "inputs", 0.0, ok=False)
    found = {str(f.relative_to(runs)) for f in runs.rglob("*") if f.is_file()} if runs.exists() else set()
    extra = found - {str(product_path(runs, t).relative_to(runs)) for t in all_tasks(des["dev"])}
    others = {str(product_path(runs, t).relative_to(runs)) for t in set(all_tasks(des["dev"])) - set(tasks)}
    extra = {f for f in extra if f.split(".partial-")[0] not in others}  # another job may be writing its own product now
    if extra:
        note("product", f"{len(extra)} files that no task writes", 0.0, ok=False)
    first, k5, plain = {}, {}, {}
    for t in sorted(tasks, key=lambda t: (t.arm != "B0", t.shift, t.tid)):  # the others are compared with B0
        part = part_of(t)
        try:
            p, meta = M.load_product(product_path(runs, t))
            why = product_problem(p, meta, t, des)
        except Exception:  # noqa: BLE001  whatever is wrong with a file fails it
            why = "missing or unreadable"
        note("product", t.tid, 0.0, ok=why is None, part=part, lost=not product_path(runs, t).exists())
        if why is not None:
            continue
        note("trees", t.tid, 0.0, ok=trees_problem(meta, t) is None, part=part)
        if t.arm == "B0u":
            plain[t.trees] = p
            keys = ("xtrue_flat",)
        else:
            keys = TRUTH_KEYS
            note("sums", t.tid, sums_deviation(p, meta["lt"]["evidence"]), part=part)
        if t == Task("B0", t.trees, "gibuu", PRIMARY):
            k5[t.trees] = p["xs_k5"]
        ref = first.setdefault((t.truth, t.seed), {k: p[k] for k in keys})
        note("truth", t.tid, 0.0, ok=all(k in ref and T.same(p[k], ref[k])["pass"] for k in keys), part=part)
        if t.arm in ("OP", "OD"):
            dev, whole = M.arm_deviation(p, meta["lt"]["evidence"], t.arm)
            note("OP" if t.arm == "OP" else "annex", t.tid, dev, ok=whole, part=part)
    for t in tasks:
        if t.arm == "B0u":
            a, b = plain.get(t.trees), k5.get(t.trees)
            ok = a is not None and b is not None and T.same(a["xsec_flat"], b)["pass"]
            note("same-estimator", t.tid, 0.0, ok=ok)
    n = {a: sum(t.arm == a for t in tasks) for a in ITERS}
    needed = {"product": len(tasks), "inputs-139": 1, "same-estimator": n["B0u"], "trees": len(tasks), "truth": len(tasks),
              "OP": n["OP"], "annex": n["OD"], "sums": len(tasks) - n["B0u"]}
    for c, v in out.items():
        v["pass"] = v["pass"] and v["checked"] >= needed[c]
    return {"schema": SCHEMA, "declaration_sha256": DECLARATION_SHA256, "jobs": list(jobs), "tasks": len(tasks),
            "controls": out, "pass": all(v["pass"] for v in out.values())}


# ------------------------------------------------------------------------------------------- time and memory
def peak_kib(text: str) -> int:
    """The peak memory in the output of /usr/bin/time -v."""
    m = re.search(r"Maximum resident set size \(kbytes\): (\d+)", text)
    if not m or int(m[1]) <= 0:
        raise Refused("a task's peak memory can't be read")
    return int(m[1])


def node_kib(path: Path = Path("/proc/meminfo")) -> int:
    m = re.search(r"^MemTotal:\s+(\d+) kB$", path.read_text(), re.M)
    if not m:
        raise Refused("the node's memory can't be read")
    return int(m[1])


def between(run_dir: Path, log: Path, meminfo: Path = Path("/proc/meminfo")) -> dict:
    """The check between the dry job's two parts (section 7): the four runs ended, their controls pass, and eight times
    the largest peak plus the copied inputs is at most 80% of the node's memory."""
    ids = [t.tid for t in tasks_of("dry1", design()["dev"])]
    if any(not (log / f"{i}.end").exists() for i in ids):
        raise Refused("part 1 has a run that never ended")
    res = controls(run_dir, ("dry1",))
    peak = max(peak_kib((log / "tasks" / f"{i}.time").read_text()) for i in ids)
    staged = sum(Path(e["copy"]).stat().st_size for e in read_json(run_dir / "stage.json")["files"])
    needed, allowed = LANES["dry2"] * peak + staged / 1024, MEMORY_FRACTION * node_kib(meminfo)
    g = 1024.0 ** 2
    return {"controls": res, "peak_gib": peak / g, "needed_gib": needed / g, "allowed_gib": allowed / g,
            "pass": bool(res["pass"] and needed <= allowed)}


def measured(log: Path) -> dict[str, float]:
    """Mean seconds per kind of the tasks that ended in one log folder."""
    acc: dict[str, list[float]] = {}
    for tid, r in P.read_log(log).items():
        if "start" in r and "end" in r:
            acc.setdefault(tid.split("_")[1], []).append(r["end"] - r["start"])
    return {k: sum(v) / len(v) for k, v in acc.items()}


def dry_rates(log1: Path, log2: Path) -> dict:
    """Seconds per kind with eight at once: part 2's own, and part 1's times the slowdown of the ten-iteration run with
    larger trees between four and eight at once (section 7)."""
    one, two = measured(log1), measured(log2)
    if "B0L" not in one or "B0L" not in two:
        raise Refused("the ten-iteration run with larger trees was not timed in both parts")
    slow = two["B0L"] / one["B0L"]
    rates = {k: two.get(k, one[k] * slow if k in one else None) for k in SECONDS}
    if any(v is None or not v > 0 for v in rates.values()):
        raise Refused(f"no time for {sorted(k for k, v in rates.items() if not v)}")
    return {"slowdown": slow, "seconds": rates}


def project(now: float, t0: float, queue, rec: dict, rates: dict, lanes: int) -> float:
    """Hours: the job so far plus its projected rest. A kind runs at its mean in this job, else at ``rates``, else at the
    queue's seconds."""
    acc: dict[str, list[float]] = {}
    for tid, r in rec.items():
        if "start" in r and "end" in r:
            acc.setdefault(tid.split("_")[1], []).append(r["end"] - r["start"])
    est = {**{k: s for _, k, s in queue}, **rates, **{k: sum(v) / len(v) for k, v in acc.items()}}
    busy = [max(0.0, est[k] - (now - rec[i]["start"])) for i, k, _ in queue if "start" in rec.get(i, {}) and "end" not in rec[i]]
    waiting = [est[k] for i, k, _ in queue if "start" not in rec.get(i, {})]
    return (max(0.0, now - t0) + P.pack(waiting, lanes, busy)) / 3600


def gate(task: str, queue_path: Path, log: Path, t0: float, limit_h: float, job: str, rates_path: Path | None,
         now: float | None = None) -> int:
    """0: start the task (its start is recorded). 4: it already ended. 3: stop; nothing further starts."""
    now = time.time() if now is None else now
    stop = log / "STOP"
    if stop.exists():
        return 3
    if (log / f"{task}.end").exists():
        return 4
    queue, why = P.read_queue(queue_path), None
    rates = {} if rates_path is None else read_json(rates_path)["seconds"]
    wall = project(now, t0, queue, P.read_log(log), rates, LANES[job])
    if task not in {i for i, _, _ in queue}:
        why = f"task {task} is not in the queue"
    elif job.startswith("main") and not {k for _, k, _ in queue} <= set(rates):
        why = "a kind has no time from the dry job: nothing starts on an assumed one"
    elif not wall <= GATE_FRACTION * limit_h:
        why = f"projected {wall:.2f} h exceeds {GATE_FRACTION} x the job's limit {limit_h} h: ask the director"
    if why:
        esp.write_stop(stop, json.dumps({"reason": why, "task": task, "projected_h": wall}, indent=1) + "\n")
        return 3
    tmp = log / f"{task}.start.tmp"
    tmp.write_text(f"{now}\n")
    tmp.replace(log / f"{task}.start")
    return 0


# ------------------------------------------------------------------------------------------- the sizes and the draw
def sizes(run_dir: Path) -> None:
    """Copies the event file, reads true values and weights alone, and writes ``strengths.json`` to the run folder."""
    rec = P.stage(SOURCES[:1], run_dir / "stage")
    npz = Path(rec["files"][0]["copy"])
    P.check_columns(npz)
    with np.load(npz, allow_pickle=True) as z:  # the data and the reconstructed values stay unread
        inputs = {k: z[k] for k in ("MCgen", "pass_truth", "w_truth", "denom_nd", "flux", "data_pot", "n_nucleons")}
        inputs["edges"] = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
    out = S.measure(inputs, T._fine_map())
    S.check_record(out)
    out.update(declaration_sha256=DECLARATION_SHA256, input_sha256=SOURCES[0]["sha256"],
               code_sha256={"lt_shapes.py": sha256_path(HERE / "lt_shapes.py"), "lt_probe.py": sha256_path(HERE / "lt_probe.py")})
    M._write_new(run_dir / "strengths.json", json.dumps(out, indent=1) + "\n")


def product_sums(run_dir: Path, job: str) -> str:
    """The job's SHA256SUMS: one line per product that exists, for its own tasks only."""
    files = [product_path(run_dir / "runs", t) for t in tasks_of(job, design()["dev"])]
    return "".join(f"{sha256_path(f)}  {f.relative_to(run_dir)}\n" for f in files if f.exists())


def leftovers(run_dir: Path, job: str, log: Path) -> list[str]:
    """What a killed job left of the tasks that never ended: unfinished files, or a product without its end mark."""
    out = []
    for t in tasks_of(job, design()["dev"]):
        f = product_path(run_dir / "runs", t)
        if not (log / f"{t.tid}.end").exists() and f.parent.exists():
            out += [str(x) for x in sorted(f.parent.iterdir()) if x == f or x.name.startswith(f.name + ".partial-")]
    return out


def make_draw(commit: str) -> None:
    """Writes draw.json. The commit must be the one that brought these strengths: it has them, its first parent not."""
    rel = str(STRENGTHS.relative_to(REPO))

    def show(rev):
        r = subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{rel}"], capture_output=True, timeout=60)
        return r.stdout if r.returncode == 0 else None
    try:
        d = S.draw(commit)
    except S.ShapeError as e:
        raise Refused(str(e)) from None
    if show(commit) != STRENGTHS.read_bytes() or show(f"{commit}^1") is not None:
        raise Refused(f"{commit} is not the commit that brought {rel} to main")
    M._write_new(DRAW, json.dumps({**d, "strengths_sha256": sha256_path(STRENGTHS)}, indent=1) + "\n")


# ------------------------------------------------------------------------------------------- main
def _main(argv: list[str]) -> int:
    cmds = ("run", "tasks", "manifest", "preflight", "stage", "verify-stage", "gate", "between", "rates", "controls",
            "limit", "sizes", "draw", "sums", "leftovers")
    cmd, rest = (argv[0], argv[1:]) if argv else ("", [])
    if cmd not in cmds:
        raise Refused(f"the command is one of {', '.join(cmds)}")
    ap = argparse.ArgumentParser(prog=f"lt_probe.py {cmd}", allow_abbrev=False)
    if cmd == "run":
        if "--" not in rest:
            raise Refused("run needs -- and the runner's arguments")
        i = rest.index("--")
        ap.add_argument("--task", required=True)
        ap.add_argument("--stage", type=Path, required=True)
        ap.add_argument("--code", required=True)
        a = ap.parse_args(rest[:i])
        return run(a.task, a.stage, a.code, rest[i + 1:])
    if cmd == "limit":
        ap.add_argument("job", choices=tuple(JOB_LIMIT_H))
        minutes = round(JOB_LIMIT_H[ap.parse_args(rest).job] * 60)
        print(f"{minutes // 60}:{minutes % 60:02d}:00")
        return 0
    if cmd == "draw":
        ap.add_argument("commit")
        make_draw(ap.parse_args(rest).commit)
        return 0
    if cmd == "gate":
        ap.add_argument("--queue", type=Path, required=True)
        ap.add_argument("--log", type=Path, required=True)
        ap.add_argument("--rates", type=Path)
        ap.add_argument("--t0", type=float, required=True)
        ap.add_argument("--limit-h", type=float, required=True)
        ap.add_argument("--task", required=True)
        ap.add_argument("--job", choices=JOBS, required=True)
        a = ap.parse_args(rest)
        return gate(a.task, a.queue, a.log, a.t0, a.limit_h, a.job, a.rates)
    ap.add_argument("--run-dir", type=Path, required=True)
    if cmd in ("preflight", "controls"):
        ap.add_argument("--job", choices=("sizes", "dry", "mainA", "mainB"), required=True)
    if cmd in ("sums", "leftovers"):
        ap.add_argument("--job", choices=JOBS, required=True)
        ap.add_argument("--log", type=Path, required=True)
    if cmd in ("controls", "between", "rates"):
        ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(rest)
    d = a.run_dir
    if not d.is_absolute():
        raise Refused("--run-dir is an absolute path")
    if cmd == "tasks":
        des = design()
        texts = {j: "\n".join(queue_lines(d, j, des)) + "\n" for j in JOBS}
        for j, text in texts.items():
            M._write_new(d / "queues" / f"{j}.tsv", text)
        say(queued=N_TASKS)
    elif cmd == "manifest":
        M.check_139()
        M._write_new(d / "manifest.json", json.dumps(manifest(), indent=1) + "\n")
    elif cmd == "preflight":
        preflight(d, a.job)
    elif cmd == "sums":
        M._write_new(a.log / "SHA256SUMS", product_sums(d, a.job))
    elif cmd == "leftovers":
        for f in leftovers(d, a.job, a.log):
            print(f)
    elif cmd == "sizes":
        sizes(d)
        say(job="sizes", **{"pass": True})
    elif cmd == "stage":
        if read_json(d / "manifest.json") != manifest():
            raise Refused("the manifest is not this study's")
        rec = {**P.stage(SOURCES, d / "stage"), "declaration_sha256": DECLARATION_SHA256}
        M._write_new(d / "stage.json", json.dumps(rec, indent=1) + "\n")
        say(staged=len(rec["files"]))
    elif cmd == "verify-stage":
        rec = read_json(d / "stage.json")
        check_stage(rec)
        P.verify_stage(rec)
    elif cmd == "between":
        res = between(d, d / "log-dry1")
        M._write_new(a.out, json.dumps(res, indent=1) + "\n")
        say(job="dry1", **{k: res[k] for k in ("peak_gib", "needed_gib", "allowed_gib", "pass")})
        return 0 if res["pass"] else 1
    elif cmd == "rates":
        res = dry_rates(d / "log-dry1", d / "log-dry2")
        M._write_new(a.out, json.dumps(res, indent=1) + "\n")
        say(slowdown=res["slowdown"])
    elif cmd == "controls":
        jobs = {"dry": ("dry1", "dry2"), "mainA": ("dry1", "dry2", "mainA"), "mainB": ("dry1", "dry2", "mainB")}.get(a.job)
        if jobs is None:
            raise Refused("the sizes job has no controls of its own")
        res = controls(d, jobs)
        M._write_new(a.out, json.dumps(res, indent=1) + "\n")
        for name, c in res["controls"].items():
            say(control=name, **{**c, "failed": len(c["failed"])})
        say(job=a.job, tasks=res["tasks"], **{"pass": res["pass"]})
        return 0 if res["pass"] else 1
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        return _main(argv)
    except Refused as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2
    except (OSError, MemoryError) as e:
        if argv[:1] == ["run"]:  # an unfold's own failure keeps its traceback, in the task's log
            traceback.print_exc()
            return TECHNICAL
        if isinstance(e, MemoryError):
            raise
        print(f"refusing: {type(e).__name__}: {e.filename}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
