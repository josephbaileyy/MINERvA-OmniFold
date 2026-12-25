#!/usr/bin/env python3
"""One run of the test without W, and the steps of its job (rules: the note that ``wf_design.NOTE_SHA256`` names).

    wf_probe.py run --task ID --run-dir OUT --code SHA256 -- <s5p_nullexp arguments>      (a queue line)

THE LOOP TESTS' PROGRAM DOES THE RUN. ``lp_probe.install`` gives the runner today's settings, inputs and checks; ``change``
adds, for this one call, only what the task's kind names:
* "wless": ``prr_probe.column_mask("O4r")``, FD-PRR's own wrapper: the loop's reconstructed columns, for simulation and fake
  data, without the fifth, W. Only the first fit reads them. The background's refinement ran before, with all five.
* "round1", "round2": ``s5p_numerics.jittered`` with seed 1 or 2 moves every coordinate before the fake data are built, and the
  loop gets float64, or the shifts would be rounded away. The truth's weights are those of the unmoved events.
* "again": nothing. All kinds but "wless" go through the same wrapper with all five columns.

INPUTS: the copies that the loop tests' first job made (``LOOP/stage``), hashed again. REFERENCES: today's six runs, made by the
loop tests' jobs; this job copies them into its own folder by their listed sha256, so its reader opens no other folder.

THE PRODUCT, ``OUT/runs/<kind>/<truth>/<task>.npz``: as ``lp_probe`` writes it, with the block ``wf`` in ``meta``.
MEASURES: the products. CANNOT AUTHORIZE: a reading (wf_read.py), a change of the method, or a run.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
import time
import traceback
from contextlib import contextmanager
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent / "loop_tests"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import wf_design as W  # noqa: E402  (adds this test's kinds to lp_design)
import lp_probe as LP  # noqa: E402

D, M, P, T, L, esp, MA = LP.D, LP.M, LP.P, LP.T, LP.L, LP.esp, LP.MA
Refused, Task, sha256_path, read_json, product_path = LP.Refused, D.Task, LP.sha256_path, LP.read_json, LP.product_path
REPO = LP.REPO
SCHEMA = "w-first-fit/1"
_LT = "nd-unfolding/loop_tests/"
CODE_PINS = {**LP.CODE_PINS,
             "nd-unfolding/larger_trees/lt_shapes.py": "ba74d484547eebb61fadb7115cd91dfe383d3dffcdbf25ed09ef425598285fec",  # lt_probe loads it
             _LT + "lp_arms.py": "948d14df6dcf1cc883ec413aeea23ed706d316d0547a2bacf8793b2fd27e8bb7",
             _LT + "lp_design.py": "e1f686fc85473c8ed962e64ee7020f411cf4786f08460686575347d81f7dd9d4",
             _LT + "lp_prep.py": "50a08414af8bb8c31979a0f31508f8a165ee07f76b855029777d93033af1ed98",
             _LT + "lp_probe.py": "14e1dd7b1299fcb01897eb99aa1dcdf21c09ea6bfca91f82941305f3fdbf97fb",
             _LT + "lp_read.py": "c9176502e8d73348152f113e34ada7a5e281283eb64dedfd1e0d898418e13be3",
             _LT + "lp_rules.py": "d114f4231671d08c12efa0300d3d51f4cc62aaa572155382778f5df3d8c3d844",
             _LT + "net_estimator.py": "62de26ad5d291ad211b825557235a572ec70f5fa6685123fbdfd94a24ba90888"}
OWN_CODE = ("wf_design.py", "wf_probe.py")
READERS = ("wf_read.py", "wf_rules.py")  # their sums go into the manifest, before the first product exists
REFS, LOG = "ref", f"log-{W.JOB}"
MASK = {W.NO_W: "O4r", W.AXES: "O5"}
_lp_settings = LP.settings_problem  # before anything is rebound


def own_digest() -> str:
    return hashlib.sha256("".join(sha256_path(HERE / n) for n in OWN_CODE).encode()).hexdigest()


def _digest(x) -> str:
    x = np.ascontiguousarray(x)
    return hashlib.sha256(f"{x.dtype.str}{x.shape}".encode() + x.tobytes()).hexdigest()


# ------------------------------------------------------------------------------------------- the change
def moved(inputs: dict, bkg: dict, seed: int) -> tuple[dict, dict, dict]:
    """The rounding repeat's inputs, and how many values moved. Refuses if an event changes its bin (control 5)."""
    import s5p_numerics as N
    before, was = N.cell_membership(inputs, bkg["bkg_reco"]), np.random.default_rng
    # while the noise-free fake data are built, the runner swaps this name for a stand-in without draws
    np.random.default_rng = lambda s: np.random.Generator(np.random.PCG64(s))
    try:
        ji, jb = N.jittered(inputs, bkg, seed)
    finally:
        np.random.default_rng = was
    after = N.cell_membership(ji, jb["bkg_reco"])
    if set(before) != set(after) or any(not np.array_equal(before[k], after[k]) for k in before):
        raise Refused("the rounding repeat moved an event into another bin")
    pairs = {**{k: (inputs[k], ji[k]) for k in N.COORD_KEYS}, "bkg_reco": (bkg["bkg_reco"], jb["bkg_reco"])}
    return ji, jb, {k: int(np.sum(np.asarray(a, np.float32) != b)) for k, (a, b) in pairs.items()}


def block(t: Task, evidence: dict) -> dict:
    c = W.CHANGES[t.kind]
    return {"schema": SCHEMA, "note_sha256": W.NOTE_SHA256, "first_fit": list(c["first_fit"]), "jitter": c["jitter"],
            "code_sha256": {n: sha256_path(HERE / n) for n in OWN_CODE}, **evidence}


def settings_problem(meta: dict, t: Task) -> str | None:
    """Control 3: the first fit's columns as this kind has them; everything else is the loop tests' own check."""
    ev, n = meta["lp"]["evidence"], D.KINDS[t.kind]["iters"]
    want = len(W.CHANGES[t.kind]["first_fit"]) if t.kind in W.CHANGES else len(W.AXES)
    if ev["columns"]["step1"] != [want] * n:
        return f"the first fits saw {ev['columns']['step1']} columns, not {want}"
    as_today = copy.deepcopy({k: meta[k] for k in ("lp", "refinement", "estimator_params")})
    as_today["lp"]["evidence"]["columns"]["step1"] = [len(W.AXES)] * n
    return _lp_settings(as_today, t)


@contextmanager
def change(t: Task, run_dir: Path, stage_rec: dict):
    """``lp_probe.install`` with this kind's change around it. Everything is put back at the end."""
    import s5e_trace
    import s5n_pseudo
    seed, seen, mask = W.CHANGES[t.kind]["jitter"], {}, {}
    orig_write, orig_side = s5n_pseudo.write_product, s5e_trace.measured_side

    def write_product(out, arrays, meta):  # the last step before the file: lp_probe has checked the run
        if mask.get("calls") != 1 or set(seen) != {"weights_sha256", "features_sha256", "values_moved"}:
            raise Refused("nothing is written: the change was not applied exactly once")
        return orig_write(out, arrays, {**meta, "wf": block(t, {**seen, "gen": mask["gen"], "reco": mask["reco"]})})

    def measured_side(exp, estimator_seed, threads, override, dtype=np.float32):
        feat, w, ev = orig_side(exp, estimator_seed, threads, override, dtype if seed is None else np.float64)
        seen.update(weights_sha256=_digest(w), features_sha256=_digest(feat))
        if seed is not None:  # the fake data's coordinates as the first fit gets them: still off the float32 grid?
            seen["values_moved"]["first_fit"] = int(np.sum(feat != feat.astype(np.float32)))
        return feat, w, ev

    s5n_pseudo.write_product, s5e_trace.measured_side, LP.settings_problem = write_product, measured_side, settings_problem
    try:
        with P.column_mask(MASK[W.CHANGES[t.kind]["first_fit"]], mask), LP.install(t, run_dir, stage_rec):
            lp_build = s5n_pseudo.build_pseudo

            def build_pseudo(inputs, bkg, *a, **kw):
                n = {}
                if seed is not None:
                    inputs, bkg, n = moved(inputs, bkg, seed)
                seen["values_moved"] = n
                return lp_build(inputs, bkg, *a, **kw)

            s5n_pseudo.build_pseudo = build_pseudo  # lp_probe.install puts the original back
            yield seen
    finally:
        s5n_pseudo.write_product, s5e_trace.measured_side, LP.settings_problem = orig_write, orig_side, _lp_settings


# ------------------------------------------------------------------------------------------- the loop tests' folder
def loop_of(run_dir: Path) -> Path:
    loop = Path(read_json(Path(run_dir) / "manifest.json")["loop"])
    if not loop.is_absolute() or loop == Path(run_dir):
        raise Refused("the manifest names no run folder of the loop tests")
    return loop


def stage_of(loop: Path) -> dict:
    rec = read_json(loop / "stage.json")
    if Path(rec["dest"]) != loop / "stage":
        raise Refused("stage.json is not the record of the loop tests' folder")
    LP.check_stage(rec)
    return rec


def listed_references(loop: Path) -> dict[Task, str]:
    """Today's six runs -> their sha256, from two jobs of the loop tests that ended cleanly with their controls passed."""
    out, refs = {}, W.references()
    for job in sorted(set(refs.values())):
        log = loop / f"log-{job}"
        try:
            done, lines = read_json(log / "DONE"), (log / "SHA256SUMS").read_text().splitlines()
        except (Refused, OSError, ValueError) as e:
            raise Refused(f"loop_{job} has not ended cleanly ({type(e).__name__})") from None
        if done.get("job") != job or done.get("controls_pass") is not True or done.get("declaration_sha256") != D.DECLARATION_SHA256 \
                or not done.get("tasks") or done.get("ended") != done["tasks"] or any((log / x).exists() for x in ("STOP", "FAILED")):
            raise Refused(f"loop_{job} has not ended cleanly with its controls passed")
        sums = [m.groups() for ln in lines if (m := re.fullmatch(r"([0-9a-f]{64})  (runs/\S+)", ln))]
        for t in (t for t, j in refs.items() if j == job):
            got = [s for s, f in sums if f == str(product_path(Path("runs"), t))]
            if len(got) != 1:
                raise Refused(f"loop_{job} lists {len(got)} sums for {t.tid}")
            if not product_path(loop / "runs", t).is_file():
                raise Refused(f"{t.tid} is not in the loop tests' folder")
            out[t] = got[0]
    return out


def ref_path(run_dir: Path, t: Task) -> Path:
    return Path(run_dir) / REFS / f"{t.tid}.npz"


def copy_references(run_dir: Path) -> int:
    """Control 1: each of today's six runs, copied only if its bytes carry the listed sha256."""
    want = listed_references(loop_of(run_dir))
    (Path(run_dir) / REFS).mkdir()
    for t, s in want.items():
        raw = product_path(loop_of(run_dir) / "runs", t).read_bytes()
        if hashlib.sha256(raw).hexdigest() != s:
            raise Refused(f"{t.tid} is not the file its job listed")
        with open(ref_path(run_dir, t), "xb") as fh:
            fh.write(raw)
    M._write_new(Path(run_dir) / "refs.json", json.dumps({t.tid: s for t, s in want.items()}, indent=1) + "\n")
    return len(want)


# ------------------------------------------------------------------------------------------- queue and job
def runner_argv(run_dir: Path, t: Task) -> list[str]:
    argv = LP.runner_argv(loop_of(run_dir), t)
    T._set(argv, "--out", str(Path(run_dir) / "runs" / t.kind / t.truth))
    return argv


def queue_text(run_dir: Path) -> str:
    code = own_digest()
    out = ["# queue of the test without W: columns id, kind, seconds, script, arguments", f"# note sha256 {W.NOTE_SHA256}"]
    for t in W.tasks():
        argv = ["run", "--task", t.tid, "--run-dir", str(run_dir), "--code", code, "--", *runner_argv(run_dir, t)]
        out.append("\t".join([t.tid, t.kind, str(W.SECONDS), "w_first_fit/wf_probe.py", *argv]))
    return "\n".join(out) + "\n"


def manifest(loop: Path) -> dict:
    return {"schema": SCHEMA, "note_sha256": W.NOTE_SHA256, "declaration_sha256": D.DECLARATION_SHA256, "loop": str(loop),
            "files": LP.SOURCES, "readers": {n: sha256_path(HERE / n) for n in READERS}}


def preflight(run_dir: Path) -> None:
    """Before the job writes anything: the pins, the inputs' lists, the loop tests' two jobs, the manifest and the queue."""
    P.check_pins(CODE_PINS, REPO)
    M.check_139()
    loop = loop_of(run_dir)
    if read_json(Path(run_dir) / "manifest.json") != manifest(loop):
        raise Refused("the manifest is not this test's")
    listed_references(loop)
    stage_of(loop)
    seconds(run_dir)
    if (Path(run_dir) / "queues" / f"{W.JOB}.tsv").read_text() != queue_text(run_dir):
        raise Refused("the queue is not the declared one")


def seconds(run_dir: Path) -> float:
    """What one run takes: today's time in the loop tests' first job, stretched as FD-PRR's slowest run without W was."""
    today = read_json(loop_of(run_dir) / "rates.json")["seconds"]["today"]
    if not today > 0:
        raise Refused("the first job measured no time")
    return today * W.SECONDS / D.SECONDS["today"]


def run(tid: str, run_dir: Path, code: str, rest: list[str]) -> int:
    P.check_pins(CODE_PINS, REPO)
    if code != own_digest():
        raise Refused("the code is not the one this queue was written with")
    why = P.refuse_argv(rest)
    if why:
        raise Refused(why)
    t = {x.tid: x for x in W.tasks()}.get(tid)
    if t is None:
        raise Refused(f"{tid} is not a declared task")
    import s5p_nullexp
    with change(t, run_dir, stage_of(loop_of(run_dir))), esp.pvl_truth():
        return s5p_nullexp.main(list(rest))


def gate(run_dir: Path, task: str, t0: float, limit_h: float, now: float | None = None) -> int:
    """0: start the run (its start is recorded). 4: it has ended. 3: stop, nothing further starts."""
    now, log = time.time() if now is None else now, Path(run_dir) / LOG
    if (log / "STOP").exists():
        return 3
    if (log / f"{task}.end").exists():
        return 4
    s = seconds(run_dir)
    queue = [(t.tid, t.kind, s) for t in W.tasks()]
    wall = L.project(now, t0, queue, P.read_log(log), {k: s for k in W.CHANGES}, W.LANES)
    why = None
    if task not in {i for i, _, _ in queue}:
        why = f"task {task} is not in the queue"
    elif not wall <= LP.P_FRACTION * limit_h:
        why = f"projected {wall:.2f} h exceeds {LP.P_FRACTION} x the job's limit {limit_h} h: ask the director"
    if why:
        esp.write_stop(log / "STOP", json.dumps({"reason": why, "task": task, "projected_h": wall}, indent=1) + "\n")
        return 3
    tmp = log / f"{task}.start.tmp"
    tmp.write_text(f"{now}\n")
    tmp.replace(log / f"{task}.start")
    return 0


def leftovers(run_dir: Path) -> list[str]:
    """What a killed job left of the runs that never ended: unfinished files, or a product without its end mark."""
    out = []
    for t in W.tasks():
        f = product_path(Path(run_dir) / "runs", t)
        if not (Path(run_dir) / LOG / f"{t.tid}.end").exists() and f.parent.exists():
            out += [str(x) for x in sorted(f.parent.iterdir()) if x == f or x.name.startswith(f.name + ".partial-")]
    return out


# ------------------------------------------------------------------------------------------- the controls
CONTROLS = {  # name -> its limit (section 4 of the note)
    "product": 0.0,  # each file with its task (record, inputs, code, arrays), and no file more
    "inputs-139": 0.0,  # 1: each input's pin with the committed 139.57 MeV lists
    "references": 0.0,  # 1: today's six runs, by their sums, and each the product of its own task
    "same-result": 0.0,  # 2: the control run with its reference, every array bit for bit
    "settings": 0.0,  # 3: columns, trees, leaves and seeds, as fitted
    "weights": 0.0,  # 4: the fake data's weights without W are the reference's
    "same-bins": 0.0,  # 5: rounding repeats moved values, the others none; and every true sum is the reference's, bit for bit
    "sums": MA.SUM_RTOL,
}


def refinement_numbers(meta: dict) -> dict:
    """Everything the background's refinement records about the fake data's weights, except its time."""
    return {k: v for k, v in meta["refinement"].items() if k != "seconds"}


def product_problem(p: dict, meta: dict, t: Task) -> str | None:
    why = LP.product_problem(p, meta, t)
    if why or t.kind not in W.CHANGES:
        return why
    wf, c = meta["wf"], W.CHANGES[t.kind]
    want = block(t, {"gen": list(W.AXES), "reco": list(c["first_fit"])})
    bad = sorted(k for k, v in want.items() if wf.get(k) != v)
    if set(wf) != {*want, "weights_sha256", "features_sha256", "values_moved"}:
        bad.append("its entries")
    return f"the product's record of this test differs in {bad}" if bad else None


def controls(run_dir: Path) -> dict:
    """All controls. A lost run fails them as well: every rule needs all sixteen runs."""
    run_dir = Path(run_dir)
    runs, out = run_dir / "runs", {c: {"pass": True, "checked": 0, "largest_deviation": 0.0, "failed": []} for c in CONTROLS}

    def note(control, what, dev=0.0, ok=True):
        c, dev = out[control], float(dev)
        c["checked"] += 1
        c["largest_deviation"] = max(c["largest_deviation"], dev if dev == dev else float("inf"))
        if not (ok and dev <= CONTROLS[control]):
            c["pass"] = False
            c["failed"].append(what)

    def load(f: Path, t: Task):
        try:
            p, meta = M.load_product(f)
            return None if product_problem(p, meta, t) or settings_problem(meta, t) and t.kind == "today" else (p, meta)
        except Exception:  # noqa: BLE001  whatever is wrong with a file fails it
            return None

    try:
        M.check_139()
        note("inputs-139", "inputs")
    except Refused:
        note("inputs-139", "inputs", ok=False)
    try:
        sums = read_json(run_dir / "refs.json")
    except (OSError, ValueError):
        sums = {}
    refs = {}
    for t in W.references():
        f = ref_path(run_dir, t)
        x = load(f, t) if f.is_file() and sha256_path(f) == sums.get(t.tid) else None
        note("references", t.tid, ok=x is not None)
        if x:
            refs[t] = x
    found = {str(f.relative_to(runs)) for f in runs.rglob("*") if f.is_file()} if runs.exists() else set()
    extra = found - {str(product_path(runs, t).relative_to(runs)) for t in W.tasks()}
    if extra:
        note("product", f"{len(extra)} files that no task writes", ok=False)
    weights = {}
    for t in W.tasks():
        x, ref = load(product_path(runs, t), t), refs.get(W.reference(t))
        note("product", t.tid, ok=x is not None)
        if x is None:
            continue
        p, meta = x
        seed = W.CHANGES[t.kind]["jitter"]
        note("settings", t.tid, ok=settings_problem(meta, t) is None)
        note("sums", t.tid, dev=L.sums_deviation(p, meta["lp"]["evidence"]))
        n = meta["wf"]["values_moved"]
        ok = all(v > 0 for v in n.values()) and len(n) == 5 if seed else n == {}
        note("same-bins", t.tid, ok=ok and ref is not None and all(T.same(p[k], ref[0][k])["pass"] for k in ("xtrue_flat", *LP.TRUTH_KEYS)))
        if seed is None:
            weights[t] = meta["wf"]["weights_sha256"]
            note("weights", t.tid, ok=ref is not None and refinement_numbers(meta) == refinement_numbers(ref[1]))
        if t == W.CONTROL:
            note("same-result", t.tid, ok=ref is not None and set(p) == set(ref[0]) and all(T.same(p[k], ref[0][k])["pass"] for k in p))
    twin = Task("wless", W.CONTROL.truth, W.CONTROL.seed)
    note("weights", "the weights themselves", ok=twin in weights and weights[twin] == weights.get(W.CONTROL))
    plain = sum(W.CHANGES[t.kind]["jitter"] is None for t in W.tasks())
    needed = {**dict.fromkeys(CONTROLS, len(W.tasks())), "inputs-139": 1, "references": 6, "same-result": 1, "weights": plain + 1}
    for c, v in out.items():
        v["pass"] = v["pass"] and v["checked"] >= needed[c]
    return {"schema": SCHEMA, "note_sha256": W.NOTE_SHA256, "tasks": len(W.tasks()), "controls": out, "pass": all(v["pass"] for v in out.values())}


# ------------------------------------------------------------------------------------------- the command line
SAYABLE = {**dict.fromkeys(("tasks", "checked", "failed", "queued", "references"), M.is_count), "largest_deviation": M._is_size,
           "control": lambda x: x in CONTROLS, "pass": lambda x: isinstance(x, bool)}


def say(**rec) -> None:
    bad = sorted(k for k, v in rec.items() if k not in SAYABLE or not SAYABLE[k](v))
    if bad:
        raise RuntimeError(f"not printable before the one read: {bad}")
    print(json.dumps(rec), flush=True)


STEPS = ("manifest", "tasks", "preflight", "references", "verify-stage", "todo", "gate", "leftovers", "sums", "controls")


def _step(cmd: str, rest: list[str]) -> int:
    ap = argparse.ArgumentParser(prog=f"wf_probe.py {cmd}", allow_abbrev=False)
    ap.add_argument("--run-dir", type=Path, required=True)
    if cmd == "manifest":
        ap.add_argument("--loop", type=Path, required=True)
    if cmd == "gate":
        ap.add_argument("--task", required=True)
        for x in ("t0", "limit-h"):
            ap.add_argument(f"--{x}", type=float, required=True)
    a = ap.parse_args(rest)
    d = a.run_dir
    if not d.is_absolute():
        raise Refused("--run-dir is an absolute path")
    if cmd == "manifest":
        if not a.loop.is_absolute() or a.loop == d:
            raise Refused("--loop is the absolute path of the loop tests' run folder")
        M.check_139()
        M._write_new(d / "manifest.json", json.dumps(manifest(a.loop), indent=1) + "\n")
    elif cmd == "tasks":
        M._write_new(d / "queues" / f"{W.JOB}.tsv", queue_text(d))
        say(queued=len(W.tasks()))
    elif cmd == "preflight":
        preflight(d)
    elif cmd == "references":
        say(references=copy_references(d))
    elif cmd == "verify-stage":
        P.verify_stage(stage_of(loop_of(d)))
    elif cmd == "todo":
        print("\n".join(t.tid for t in W.tasks()))
    elif cmd == "gate":
        return gate(d, a.task, a.t0, a.limit_h)
    elif cmd == "leftovers":
        for f in leftovers(d):
            print(f)
    elif cmd == "sums":
        files = [*(product_path(d / "runs", t) for t in W.tasks()), *(ref_path(d, t) for t in W.references())]
        M._write_new(d / LOG / "SHA256SUMS", "".join(f"{sha256_path(f)}  {f.relative_to(d)}\n" for f in files if f.exists()))
    elif cmd == "controls":
        res = controls(d)
        M._write_new(d / LOG / "controls.json", json.dumps(res, indent=1) + "\n")
        for name, c in res["controls"].items():
            say(control=name, **{**c, "failed": len(c["failed"])})
        say(tasks=res["tasks"], **{"pass": res["pass"]})
        return 0 if res["pass"] else 1
    return 0


def _main(argv: list[str]) -> int:
    if argv == ["limit"]:
        print(f"{W.LIMIT_MIN // 60}:{W.LIMIT_MIN % 60:02d}:00")
        return 0
    if argv and argv[0] in STEPS:
        return _step(argv[0], argv[1:])
    if argv[:1] != ["run"] or "--" not in argv:
        raise Refused("the command is: run --task ID --run-dir DIR --code SHA256 -- <the runner's arguments>")
    i = argv.index("--")
    ap = argparse.ArgumentParser(prog="wf_probe.py run", allow_abbrev=False)
    ap.add_argument("--task", required=True)
    ap.add_argument("--run-dir", type=Path, required=True)
    ap.add_argument("--code", required=True)
    a = ap.parse_args(argv[1:i])
    if not a.run_dir.is_absolute():
        raise Refused("--run-dir is an absolute path")
    return run(a.task, a.run_dir, a.code, argv[i + 1:])


def main(argv=None) -> int:
    try:
        return _main(list(sys.argv[1:] if argv is None else argv))
    except Refused as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2
    except (OSError, MemoryError):
        traceback.print_exc()
        return LP.TECHNICAL


if __name__ == "__main__":
    sys.exit(main())
