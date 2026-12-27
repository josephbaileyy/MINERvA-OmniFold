#!/usr/bin/env python3
"""MT2 probe: the 214 tasks, one unfold of one arm, the gate and the controls of the missed-event test at the other
eight closure truths. Rules: ``mt2_arms.RULES_SHA256`` (sections 2, 3, 5 and 6).

    mt2_probe.py run --arm A --truth T --stage STAGE_JSON --code SHA256 -- <s5p_nullexp arguments>   (a queue line)
    mt2_probe.py tasks --run-dir OUT | manifest --run-dir OUT | preflight --run-dir OUT --job {dry,main}
    mt2_probe.py stage --run-dir OUT | verify-stage --run-dir OUT
    mt2_probe.py gate --task ID --queue TSV --log DIR --t0 EPOCH --limit-h H --job {dry,main}
    mt2_probe.py controls --run-dir OUT --job {dry,main} --out JSON
    mt2_probe.py pair --run-dir OUT --old DIR
    mt2_probe.py price | limit {dry,main}

ONE TASK IS THE FIRST TEST'S (``missed_event/met_probe.py``, pinned and unchanged): its checks on the runner's arguments and
files, its capture of the true weights, its product. ``settings`` replaces, while it is in force, only what the rules change:

* the arms and their code: ``mt2_arms`` (weight 0, OW);
* the truths, their files and pins, and the task list. The first test's three truths keep their names: gibuu, q3, nuwro;
* the way two kinds of 139.57 MeV ratio files are read, because the 135 MeV programs refuse them on purpose. The four truths in
  all fine bins (nuwro_cv, gibuu_cv, genie_cv, genie_mec_cv) are the runner's hypothesis, read by ``ratios139.read_ratio``.
  stage0c_gibuu, W1, W2 and W3 are its alternative on top of the unchanged prior, read through ``ratio_guard139``. Both are
  the readers of version 2's closure tests;
* the record's schema and rules, and for OW two more arrays.

THE PRODUCT: ``<run dir>/runs/<arm>/<truth>/met_<arm>_<truth>_s<seed>.npz``, with the arrays that ``met_probe``'s text
describes. OW also has, with ``odds`` of ``mt2_arms``:
  wtodds_det          (F,)     sum of w_truth x odds of the detected events per fine cell
  wtodds_off_det      ()       the same off the grid
``meta["met"]["evidence"]`` also has zero_weight_events (detected and missed events with true weight 0), odds (OW: the
classifier's record; null otherwise) and ow_fits (OW: weighted fits whose weights were checked; 0 otherwise).

MEASURES: the declared products, and whether the controls pass. CANNOT AUTHORIZE: a reading, an estimator change, or a run.
Nothing here prints an error quantity, a spread or a weight sum: ``met_probe.say`` is the only way out.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
_V2 = "docs/orchestration/state/v2-20261130"
_GUARD = f"{_V2}/eavail139/binding-f0-ratios"
for _p in (HERE, ND / "missed_event", ND, ND / "tier3", ND / "pv-ladder", ND / "prior_retention", ND / "joint139",
           REPO / _GUARD):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import met_probe as MP  # noqa: E402  (the first test's program)
import mt2_arms as MA2  # noqa: E402
import ratio_guard139  # noqa: E402
import ratios139  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_truths  # noqa: E402

MA, P, T, Refused = MP.MA, MP.P, MP.T, MP.Refused
SCHEMA = "missed-event-transfer-2/1"

# ------------------------------------------------------------------------------------------- the pins
_RATIOS = f"{_V2}/joint139-20261223/inputs/ratios"
SHAPE_LIST = f"{MP._P5D}/ensemble-20261207/shapes139-20261225/ratios.sha256"
CODE_PINS = {
    **MP.CODE_PINS,
    "nd-unfolding/missed_event/met_arms.py": "7b2b5a99f9eee14a175437534f14623e4e36c03fb1c708b607d75d4db943f8ba",
    "nd-unfolding/missed_event/met_probe.py": "4d00435559d1ed1e3bc68c30d65847875540a3f74ff882aaa057ab33041359f2",
    "nd-unfolding/joint139/ratios139.py": "6122ad76aaadde92b0fe29746a3ab9e44b1475f10b10bc13da9f7988fb6da4c9",
    "nd-unfolding/s5p_alt_ratios.py": "3cf1ea4d8847b08b468014bae8710460200878faa41a03a8cda2d673fe894a1c",
    f"{_GUARD}/ratio_guard139.py": "e64d8b2abdf60411950e5e7f28c71350f465e154b828f67bcc80bca9bf6f76f4",
    f"{_V2}/eavail139/binding-order3/receipts/fetch-r11-20261217T182447Z/out/order3-receipt.json.txt":
        "51bd9dcdbd8fd9892984a203fe26eb4e43529234006366a573d04be01998daac",
    SHAPE_LIST: "c515583ab9f5d8e60e4abe9905e6ab2c4f18f20fcc270a02678f0e494185248d",
    f"{_RATIOS}/F-nuwro_cv-139.json": "b9071fcb9fde46c55debd2aec0a568ab83cd741885a877719e601004268f354d",
    f"{_RATIOS}/F-gibuu_cv-139.json": "b2872e07340088f9eadafe9bf7998d85d98eeccc9118aa79d0e331e622a266ee",
    f"{_RATIOS}/F-genie_cv-139.json": "b4de0fe12c5dbf3c49a366f777ec0ff9635035a5919af6c6991efddbc9bf8cc7",
    f"{_RATIOS}/F-genie_mec-139.json": "2da75e88cf34bed93771404bb6e4e02c71ec107fd40d75875e4a76725c3e54a9",
    f"{_RATIOS}/rho-F-nuwro_cv-139.npz": "5867cb0e7b8150b97b6b474c1f8939b4d2bdc018af7ba912eecf9c90122f5a4b",
    f"{_RATIOS}/rho-F-gibuu_cv-139.npz": "a06a54e407d6ab03b8d5ebb11e0d5b52a3dca0857b786745004ef0d57da55dbb",
    f"{_RATIOS}/rho-F-genie_cv-139.npz": "83f1099bfbf8859fc2f0d240a42dadf1334479c1794f3b67341a348cbc772c3b",
    f"{_RATIOS}/rho-F-genie_mec-139.npz": "52e99e86bc703349597716712d339598e0b1eabae8b0e41bea59f1d9220c3869",
}
OWN_CODE = ("mt2_arms.py", "mt2_probe.py", "mt2_selftest.py")  # these can't pin themselves: every queue line has their digest
SENT = f"{MP.SCRATCH}/mt2-ratios-20261225"  # the four shape files aren't in the repository: the submit writes them there
SHAPES = {  # truth -> (file, sha256, truth kind of s5n_pseudo.truth_weight); SHAPE_LIST has the same sums
    "stage0c_gibuu": ("eavail-ratio-gibuu-over-genie-def139.json", "216ec78db1feecc704982f804af6991dd6e3e41202743f5616b3a3fbe647ce7c", "eavail_shape"),
    "W1": ("w1-nuwro-over-genie-eavail-def139.json", "ff55827429afbcd30f84e7c1c3f6c156098a83f166cdd49fdd2d922aca70b7db", "eavail_shape"),
    "W2": ("w2-genie-mec-over-cv-eavailW-def139.json", "3d210c75c157d19f67c021a3da52a95a80aaa8e8ecd21b6896687e26bd49794e", "ratio_nd"),
    "W3": ("w3-nuwro-over-genie-pt-pz-eavail-def139.json", "09ba8e3f131658ec5cbbacbd2f0aafdcdc6292688867aa75ac7159443fe6ebb2", "ratio_nd"),
}
OLD_ROLES = ("of_inputs_5d", "bkg_dump", "bank_cv", "ratio_gibuu", "ratio_nuwro")
SOURCES = [e for e in MP.SOURCES if e["role"] in OLD_ROLES] + [
    {"role": f"shape_{t}", "src": f"{SENT}/{name}", "name": f"ratios/{name}", "sha256": sha} for t, (name, sha, _) in SHAPES.items()]
FINE = {t: f"{_RATIOS}/F-{f}-139.json" for t, f in  # truth -> the hypothesis file; its array lies beside it
        (("nuwro_cv", "nuwro_cv"), ("gibuu_cv", "gibuu_cv"), ("genie_cv", "genie_cv"), ("genie_mec_cv", "genie_mec"))}
STORED = {  # the first test's two products that this test repeats, as its jobs' END fetches printed them
    ("B0", "gibuu", 991000): "1620319996eca01f646a2b1815d9b6d578475f54400942066bf4c1d7cfd0f64e",
    ("OD", "gibuu", 991000): "919d9805fcfe60bfef6b03eb0b52d76e34b7c5aebf5a5d411ccf536609dca9b3",
}

# ------------------------------------------------------------------------------------------- the design (section 3)
SEEDS, FOUR = MP.SEEDS, MP.SEEDS[:4]
EIGHT = (*FINE, *SHAPES)
TRUTHS = (*EIGHT, "gibuu", "q3", "nuwro")
ARMS, ITERS = MA2.ARMS, MA2.ITERS
ALTERNATIVE = {**{t: None for t in FINE}, **{t: (f"shape_{t}", v[2], 1.0) for t, v in SHAPES.items()},
               **{t: MP.ALTERNATIVE[t] for t in ("gibuu", "q3", "nuwro")}}
JOBS = ("dry", "main")
N_TASKS = {"dry": 8, "main": 206}
JOB_LIMIT_H = {"dry": 0.75, "main": 6.75}  # together the rules' limit, 7.5 node-hours


def all_tasks() -> list[tuple[str, str, int]]:
    """The 214 unfolds (arm, truth, seed). Refuses to return anything but 8 + 206 distinct ones."""
    out = [(arm, t, s) for arm in ("B0", "OD") for t in EIGHT for s in SEEDS]
    out += [("CA", t, s) for t in (*EIGHT, "q3", "nuwro") for s in FOUR]
    out += [("OW", t, s) for t in TRUTHS for s in FOUR] + list(STORED)
    counts = {j: sum(job_of(*t) == j for t in set(out)) for j in JOBS}
    if len(set(out)) != len(out) or counts != N_TASKS:
        raise Refused(f"the task list is not the declared {N_TASKS}: {len(out)} tasks, {counts} distinct")
    return out


# The two repeats, every arm at a truth that has weights of 0, and B0 and OW at one more truth of the other kind of file
DRY = {*STORED, *((arm, "gibuu_cv", FOUR[0]) for arm in ARMS), ("B0", "W3", FOUR[0]), ("OW", "W3", FOUR[0])}


def job_of(arm: str, truth: str, seed: int) -> str:
    return "dry" if (arm, truth, seed) in DRY else "main"


def job_tasks(job: str) -> list[tuple[str, str, int]]:
    return sorted((t for t in all_tasks() if job_of(*t) == job), key=lambda t: MP.task_id(*t))


def price() -> dict:
    return {j: {"tasks": len(job_tasks(j)), "wall_h": P.pack([MP.TASK_S] * len(job_tasks(j))) / 3600,
                "limit_h": JOB_LIMIT_H[j]} for j in JOBS}


# ------------------------------------------------------------------------------------------- the first test's program, set to this one
def own_digest() -> str:
    return hashlib.sha256("".join(MP.sha256_path(HERE / n) for n in OWN_CODE).encode()).hexdigest()


def code_digests() -> dict[str, str]:
    return {**CODE_PINS, **{f"nd-unfolding/missed_event_2/{n}": MP.sha256_path(HERE / n) for n in OWN_CODE}}


_old = {name: getattr(MP, name) for name in ("product_arrays", "evidence_problem", "arm_deviation", "check_139", "SOURCES")}


def product_arrays(arm: str) -> dict:
    out = _old["product_arrays"](arm)
    if arm == "OW":
        out |= {"wtodds_det": ("f", (MP.N_FINE,)), "wtodds_off_det": ("f", ())}
    return out


def evidence_problem(p: dict, ev: dict | None, arm: str) -> str | None:
    """The first test's check with the rule the arm shares, then this test's three entries."""
    why = _old["evidence_problem"](p, ev, MA2.FIRST_TEST_ARM[arm])
    if why:
        return why
    zero = ev["zero_weight_events"]
    if set(zero) != set(MA.SIDES) or not all(MP.is_count(n) for n in zero.values()):
        return "zero_weight_events is not two counts"
    if arm != "OW":
        return None if ev["odds"] is None and ev["ow_fits"] == 0 else "an arm without odds has a record of them"
    o = ev["odds"]
    detected = int(p["n_det"].sum() + p["n_off_det"])
    if ev["ow_fits"] != ITERS[arm] or o["same_settings_as_step2"] is not True or o["cut"] != MA2.ODDS_CUT or o["detected"] != detected:
        return "OW's classifier or its weights are not the declared ones"
    if not (MP.is_count(o["at_cut"]) and 0 <= o["weight_share_at_cut"] <= 1 and 0 < o["effective_number"] <= detected * (1 + 1e-9) and len(o["sha256"]) == 64):
        return "OW's record is not complete"
    return None


def arm_deviation(p: dict, ev: dict, arm: str) -> tuple[float, bool]:
    return _old["arm_deviation"](p, ev, MA2.FIRST_TEST_ARM[arm])


def check_139() -> None:
    """Every input is at 139.57 MeV: the first test's six by its own check, the four shapes by the closure package's list
    (their labels are checked when they are read), the four hypotheses by their own reader."""
    here, MP.SOURCES = MP.SOURCES, _old["SOURCES"]
    try:
        _old["check_139"]()
    finally:
        MP.SOURCES = here
    listed = {name: sha for sha, name in (x.split("  ", 1) for x in (REPO / SHAPE_LIST).read_text().splitlines())}
    if listed != {name: sha for name, sha, _ in SHAPES.values()}:
        raise Refused(f"the four shape files are not those of {SHAPE_LIST}")
    for path in FINE.values():
        try:
            ratios139.read_ratio(REPO / path)
        except ValueError as e:
            raise Refused(f"{path}: {e}") from None


def check_shapes(folder: Path) -> None:
    """The four shape files in this folder have their sums, and the guard takes them as 139.57 MeV ratios."""
    for name, sha, _ in SHAPES.values():
        f = folder / name
        if not f.is_file() or MP.sha256_path(f) != sha:
            raise Refused(f"{f} is missing or not its pinned file")
        try:
            ratio_guard139.check_ratio_definition(MP.read_json(f), "139")
        except ValueError as e:
            raise Refused(f"{name}: {e}") from None


@contextmanager
def settings(truth: str | None = None):
    """The first test's program with this test's rules; ``truth`` for one task. Everything is put back on exit."""
    old_weight, old_install = s5p_truths.hypothesis_weight, s5p_truths.install

    def hypothesis_weight(gen, edges, w_truth, ratio, amplitude=1.0):
        if (truth in FINE) != (ratio.get("schema") == "s5p-fine-ratio/2"):
            raise Refused(f"truth {truth}: the hypothesis has format {ratio.get('schema')}")
        if truth in FINE:
            ratio = ratios139.read_ratio(REPO / FINE[truth])
        return old_weight(gen, edges, w_truth, ratio, amplitude)

    def install(module):
        if truth in SHAPES:  # s5e_candidate has put its dispatch in by now, which the guard asks for
            ratio_guard139.install(module, "139")
        old_install(module)

    new = [(MP, k, v) for k, v in (
        ("SCHEMA", SCHEMA), ("DECLARATION_SHA256", MA2.RULES_SHA256), ("CODE_PINS", CODE_PINS), ("SOURCES", SOURCES),
        ("ARMS", ARMS), ("ITERS", ITERS), ("ALTERNATIVE", ALTERNATIVE), ("HYPOTHESIS", FINE.get(truth, MP.HYPOTHESIS)),
        ("all_tasks", all_tasks), ("CONTROLS", CONTROLS), ("own_digest", own_digest), ("code_digests", code_digests),
        ("product_arrays", product_arrays), ("evidence_problem", evidence_problem), ("arm_deviation", arm_deviation),
        ("check_139", check_139))]
    new += [(MA, "MetRecorder", MA2.Recorder), (MA, "traced_unfold", MA2.traced_unfold),
            (s5p_truths, "hypothesis_weight", hypothesis_weight), (s5p_truths, "install", install)]
    saved = [(mod, name, getattr(mod, name)) for mod, name, _ in new]
    for mod, name, value in new:
        setattr(mod, name, value)
    try:
        yield
    finally:
        for mod, name, value in saved:
            setattr(mod, name, value)


def runner_argv(run_dir: Path, arm: str, truth: str, seed: int) -> list[str]:
    """The first test's line, with this truth's hypothesis."""
    with settings(truth):
        argv = MP.runner_argv(run_dir, arm, truth, seed)
        T._set(argv, "--hypothesis", MP.HYPOTHESIS)
    return argv


def run(arm: str, truth: str, stage_json: Path, code: str, rest: list[str]) -> int:
    with settings(truth):
        return MP.run(arm, truth, stage_json, code, rest)


def queue_lines(run_dir: Path, job: str) -> list[str]:
    code = own_digest()
    lines = [f"# MT2 queue {job}: columns id, arm, seconds, script, arguments (longest first)",
             f"# rules sha256 {MA2.RULES_SHA256}"]
    for arm, t, s in job_tasks(job):
        argv = ["run", "--arm", arm, "--truth", t, "--stage", f"{run_dir}/stage.json", "--code", code,
                "--", *runner_argv(run_dir, arm, t, s)]
        lines.append("\t".join([MP.task_id(arm, t, s), arm, str(MP.TASK_S), "missed_event_2/mt2_probe.py", *argv]))
    return lines


def preflight(run_dir: Path, job: str) -> None:
    """Before a job writes anything: the pins, the inputs' lists, the queue line for line, and for the dry job the manifest
    and the inputs themselves."""
    P.check_pins(CODE_PINS, REPO)
    check_139()
    if job == "dry":
        MP.check_manifest(MP.read_json(run_dir / "manifest.json"))
    else:
        MP.check_stage(MP.read_json(run_dir / "stage.json"))
        check_shapes(run_dir / "stage" / "ratios")
    if (run_dir / "queues" / f"{job}.tsv").read_text() != "\n".join(queue_lines(run_dir, job)) + "\n":
        raise Refused(f"the {job} queue is not the declared {N_TASKS[job]} tasks")
    if job == "dry":
        MP.check_sources(SOURCES)
        check_shapes(Path(SENT))


# ------------------------------------------------------------------------------------------- the controls
CONTROLS = {  # each one's limit; every one ends in pass or fail, counts and the largest deviation
    "product": 0.0,  # each file with its task (arm, truth, seed, iterations, hashes, arrays), and no file more
    "inputs-139": 0.0,  # check_139
    "same-start": 0.0,  # one split has one set of events: counts and sums of w_truth, at every truth and arm, bit for bit
    "same-truth": 0.0,  # one truth and split: the true arrays and the events' true sums, in every arm, bit for bit
    "OD": MA.ARM_TOL,  # OD and OW: detected w_pull with r, per event and per cell; missed new_w with the regressor's own
    "CA": MA.ARM_TOL,  # missed with detected mean w_pull in supported cells; elsewhere new_w with the regressor's
    "same-odds": 0.0,  # OW: one split has one set of odds, at every truth, bit for bit
    "zero-weights": 0.0,  # events with true weight 0 only at the four truths in all fine bins, as many in every arm
    "sums": MA.SUM_RTOL,  # the fine-cell sums with the events' totals and, in the 16 cells, with Tier 3's: all, missed
}
_START = tuple(f"{k}{off}_{s}" for k in ("n", "wt") for off in ("", "_off") for s in MA.SIDES)
_TRUE = ("xtrue_flat", *(f"wtr{off}_{s}" for off in ("", "_off") for s in MA.SIDES))


def controls(run_dir: Path, job: str) -> dict:
    """The controls that need no error quantity, on the dry job's products or on all 214. ``pair`` is the one with the first
    test's stored files. Where only one arm ran at a truth and split, "same-truth" has nothing to compare: the final
    reader compares it with the first test's file."""
    runs = Path(run_dir) / "runs"
    tasks = job_tasks("dry") + (job_tasks("main") if job == "main" else [])
    out = {c: {"pass": True, "checked": 0, "largest_deviation": 0.0, "failed": []} for c in CONTROLS}

    def note(control, what, dev, ok=True):
        c, dev = out[control], float(dev)
        c["checked"] += 1
        c["largest_deviation"] = max(c["largest_deviation"], dev if dev == dev else float("inf"))
        if not (ok and dev <= CONTROLS[control]):
            c["pass"] = False
            c["failed"].append(what)

    def compare(control, seen, key, now, what):
        """The first product of a group is kept; every later one is compared with it."""
        if key in seen:
            ref = seen[key]
            note(control, what, max(MP._relative(now[k], ref[k]) for k in now), ok=all(T.same(now[k], ref[k])["pass"] for k in now))
        else:
            seen[key] = now

    with settings():
        try:
            check_139()
            note("inputs-139", "inputs", 0.0)
        except (Refused, OSError):
            note("inputs-139", "inputs", 0.0, ok=False)
    found = {str(f.relative_to(runs)) for f in runs.rglob("*") if f.is_file()}
    extra = found - {str(MP.product_path(runs, *t).relative_to(runs)) for t in tasks}
    if extra:
        note("product", f"{len(extra)} files that no task writes", 0.0, ok=False)
    start, true, odds, zero, kept = {}, {}, {}, {}, 0
    for t in tasks:
        arm, truth, seed = t
        what = MP.task_id(*t)
        with settings(truth):
            try:
                p, meta = MP.load_product(MP.product_path(runs, *t))
                why = MP.product_problem(p, meta, *t)
            except Exception:  # noqa: BLE001  whatever is wrong with a file (missing, cut short, a field gone) fails it
                why = "missing or unreadable"
            note("product", what, 0.0, ok=why is None)
            if why is not None:
                continue
            ev = meta["met"]["evidence"]
            compare("same-start", start, seed, {k: p[k] for k in _START}, what)
            compare("same-truth", true, (truth, seed), {k: p[k] for k in _TRUE}, what)
            if arm != "B0":
                dev, whole = MP.arm_deviation(p, ev, arm)
                note("CA" if arm == "CA" else "OD", what, dev, ok=whole)
                kept += ev["ca_missed_kept"] if arm == "CA" else 0
            if arm == "OW":
                same = odds.setdefault(seed, ev["odds"]) == ev["odds"]
                note("same-odds", what, 0.0, ok=same)
            n = ev["zero_weight_events"]
            note("zero-weights", what, 0.0, ok=n == zero.setdefault((truth, seed), n) and (truth in FINE or not any(n.values())))
            note("sums", what, MP.sums_deviation(p, ev, arm))
    n = {a: sum(t[0] == a for t in tasks) for a in ARMS}
    splits, places = len({t[2] for t in tasks}), len({t[1:] for t in tasks})
    needed = {"product": len(tasks), "inputs-139": 1, "same-start": len(tasks) - splits, "same-truth": len(tasks) - places,
              "OD": n["OD"] + n["OW"], "CA": n["CA"], "same-odds": n["OW"], "zero-weights": len(tasks), "sums": len(tasks)}
    for c, v in out.items():
        v["pass"] = v["pass"] and v["checked"] >= needed[c] > 0
    out["CA"]["missed_kept"] = kept
    return {"schema": SCHEMA, "rules_sha256": MA2.RULES_SHA256, "job": job, "tasks": len(tasks), "controls": out,
            "pass": all(v["pass"] for v in out.values())}


def pair(run_dir: Path, old: Path) -> dict:
    """B0 and OD at the first test's GiBUU truth, split 991000: every array of the new product with the stored one, bit for bit.
    ``old`` is the first test's ``runs`` folder, or any folder with the same two paths below it."""
    rows = []
    for t, sha in STORED.items():
        f = MP.product_path(old, *t)
        if not f.is_file() or MP.sha256_path(f) != sha:
            raise Refused(f"{f} is missing or not the first test's product")
        a, _ = MP.load_product(MP.product_path(Path(run_dir) / "runs", *t))
        b, _ = MP.load_product(f)
        same = set(a) == set(b) and all(T.same(a[k], b[k])["pass"] for k in b)
        dev = max(MP._relative(a[k], b[k]) if k in a else float("inf") for k in b)
        rows.append({"task": MP.task_id(*t), "arrays": len(b), "pass": bool(same), "largest_deviation": float(dev)})
    return {"schema": SCHEMA, "rows": rows, "pass": all(r["pass"] for r in rows)}


# ------------------------------------------------------------------------------------------- main
def _main(argv: list[str]) -> int:
    cmds = ("run", "tasks", "manifest", "preflight", "stage", "verify-stage", "gate", "controls", "pair", "price", "limit")
    cmd, rest = (argv[0], argv[1:]) if argv else ("", [])
    if cmd not in cmds:
        raise Refused(f"the command is one of {', '.join(cmds)}")
    ap = argparse.ArgumentParser(prog=f"mt2_probe.py {cmd}", allow_abbrev=False)
    if cmd == "run":
        if "--" not in rest:
            raise Refused("run needs -- and the runner's arguments")
        i = rest.index("--")
        ap.add_argument("--arm", choices=ARMS, required=True)
        ap.add_argument("--truth", choices=TRUTHS, required=True)
        ap.add_argument("--stage", type=Path, required=True)
        ap.add_argument("--code", required=True)
        a = ap.parse_args(rest[:i])
        return run(a.arm, a.truth, a.stage, a.code, rest[i + 1:])
    if cmd == "price":
        for j, v in price().items():
            MP.say(job=j, **v)
        return 0
    if cmd == "limit":
        ap.add_argument("job", choices=JOBS)
        minutes = round(JOB_LIMIT_H[ap.parse_args(rest).job] * 60)
        print(f"{minutes // 60}:{minutes % 60:02d}:00")
        return 0
    if cmd == "gate":
        for opt in ("--queue", "--log"):
            ap.add_argument(opt, type=Path, required=True)
        for opt in ("--t0", "--limit-h"):
            ap.add_argument(opt, type=float, required=True)
        ap.add_argument("--task", required=True)
        ap.add_argument("--job", choices=JOBS, required=True)
        a = ap.parse_args(rest)
        return MP.gate(a.task, a.queue, a.log, a.t0, a.limit_h, a.job)
    ap.add_argument("--run-dir", type=Path, required=True)
    if cmd in ("preflight", "controls"):
        ap.add_argument("--job", choices=JOBS, required=True)
    if cmd in ("controls", "pair"):
        ap.add_argument("--out", type=Path, required=True)
    if cmd == "pair":
        ap.add_argument("--old", type=Path, required=True)
    a = ap.parse_args(rest)
    d = a.run_dir
    if not d.is_absolute():
        raise Refused("--run-dir is an absolute path")  # the runner's working folder is the deploy, not the caller's
    with settings():
        if cmd == "tasks":
            texts = {j: "\n".join(queue_lines(d, j)) + "\n" for j in JOBS}
            for j, text in texts.items():
                MP._write_new(d / "queues" / f"{j}.tsv", text)
            MP.say(queued=dict(N_TASKS))
        elif cmd == "manifest":
            check_139()
            MP._write_new(d / "manifest.json", json.dumps(MP.manifest(), indent=1) + "\n")
        elif cmd == "preflight":
            preflight(d, a.job)
        elif cmd == "stage":
            m = MP.read_json(d / "manifest.json")
            MP.check_manifest(m)
            rec = {**P.stage(m["files"], d / "stage"), "declaration_sha256": MA2.RULES_SHA256}
            MP._write_new(d / "stage.json", json.dumps(rec, indent=1) + "\n")
            MP.say(staged=len(rec["files"]))
        elif cmd == "verify-stage":
            rec = MP.read_json(d / "stage.json")
            MP.check_stage(rec)
            P.verify_stage(rec)
        elif cmd == "pair":
            res = pair(d, a.old)
            MP._write_new(a.out, json.dumps(res, indent=1) + "\n")
            for r in res["rows"]:
                print(f"[mt2] {r['task']} with the first test's file: {r['arrays']} arrays "
                      f"{'equal' if r['pass'] else 'NOT equal, largest deviation %.3e' % r['largest_deviation']}", flush=True)
            return 0 if res["pass"] else 1
        elif cmd == "controls":
            res = controls(d, a.job)
            MP._write_new(a.out, json.dumps(res, indent=1) + "\n")
            for name, c in res["controls"].items():
                MP.say(control=name, **{**c, "failed": len(c["failed"])})
            MP.say(job=a.job, tasks=res["tasks"], **{"pass": res["pass"]})
            return 0 if res["pass"] else 1
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        return _main(argv)
    except Refused as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        if argv[:1] == ["run"]:  # an unfold's own failure keeps its traceback, in the task's log
            raise
        print(f"refusing: {type(e).__name__}: {e.filename}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
