#!/usr/bin/env python3
"""The own check of the rule for replacing the method: 80 runs of today's method and of a copy of it with moved inputs.

The rule: blind-rule/blind-answer.md; the bound text that applies it: blind-rule/RULE-APPLICATION.md (``RULE`` has their
sums). This program only makes the products. What is read from them is in rule_read.py.

ONE RUN is a run of the larger-tree test's untraced arm with small trees (lt_probe: B0u, S, five iterations), with
  today  the inputs as they are
  copy   every coordinate moved by up to half a unit in its last float32 digit, never across a bin edge; it then unfolds in
         double precision, because single precision would undo the move
at one of the four development truths D1 to D4 and one of ten splits.

THE RANDOM START. starts.tsv lists one number for each of the rule's 240 runs (this check, the verdict, the final test), none
twice. It is the run's training seed, and for a copy also the seed of its move. With today's settings a training seed
changes nothing (all rows are used for the bin edges, no bagging, no feature sampling); the move does.

NOT RE-IMPLEMENTED: the runner, its checks, staging, gate and controls are lt_probe's. For one run, ``ours`` puts this
study's product path, record and seed check in the place of lt_probe's. lt_probe.py itself stays as it is, because the
strengths and the launch files carry its sum. The run folder is this study's own.

MEASURES: the declared products and whether the controls pass. CANNOT AUTHORIZE: a reading, a method, or a run. Nothing here
prints a bias, a ratio or a spread.
"""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
import re
import sys
import traceback
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import lt_probe as L  # noqa: E402

M, P, T, Refused, sha256_path, read_json = L.M, L.P, L.T, L.Refused, L.sha256_path, L.read_json
SCHEMA = "larger-trees-rule/1"
TEXTS = "docs/orchestration/state/measurement-paper/5d-community-20261024/larger-trees-20261224/blind-rule"
RULE = {f"{TEXTS}/blind-answer.md": "46926d7e05e4c7858f2b380de0e0a800a00fe63ac450888ac1e3bd13aa7dac63",
        f"{TEXTS}/blind-answer-2.md": "ed2a06fc14b2fbf60fbd8df0c82c39b2b9efecca5bbde37b2b2bf63197344a22",
        f"{TEXTS}/RULE-APPLICATION.md": "286618892f8235a4155b15ba27c59adb939944b781548f1b09a96ff9eb8f21f1"}
LT_PROBE_SHA256 = "b9eac3f7d5afd229375adfbec213e615c323494f57200f65f6a4a56459058069"
STARTS = HERE / "starts.tsv"
READER = "rule_read.py"

JOB = "check"
METHODS = ("today", "copy")
SPLITS = (991000, *range(994001, 994010))
FINAL_SPLITS = tuple(range(995000, 995010))
N_TASKS = 80
LANES = 8
JOB_LIMIT_H = 2.0  # one node, 80 runs of about 527 s, eight at once: 1.5 h


class Run(NamedTuple):
    method: str
    truth: str
    seed: int
    start: int
    arm: str = "B0u"
    trees: str = "S"

    @property
    def shift(self) -> int:
        return self.start if self.method == "copy" else 0

    @property
    def kind(self) -> str:
        return self.arm + self.trees

    @property
    def tid(self) -> str:
        return f"rule_{self.kind}_{self.method}_{self.truth}_s{self.seed}"


# ------------------------------------------------------------------------------------------- the random starts
def declared_starts() -> list[tuple[str, str, str, int]]:
    """Every run the rule needs: (part, method, truth, split). D1 to D4 and K1 to K6 stand for the truths, whose names are
    decided later."""
    out = [("check", m, d, s) for m in METHODS for d in L.DEV for s in SPLITS]
    out += [("verdict", "new", d, s) for d in L.DEV for s in SPLITS]
    return out + [("final", m, f"K{k}", s) for m in ("today", "new") for k in range(1, 7) for s in FINAL_SPLITS]


def make_starts() -> str:
    """The list as committed: multiples of ten, because the refinement trains with the start plus three."""
    rows = declared_starts()
    draw = np.random.default_rng(20261224).choice(np.arange(1, 100000), len(rows), replace=False) * 10
    return "part\tmethod\ttruth\tsplit\tstart\n" + "".join("\t".join(map(str, (*r, d))) + "\n" for r, d in zip(rows, draw))


def read_starts() -> dict[tuple, int]:
    with open(STARTS, newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    out = {(r["part"], r["method"], r["truth"], int(r["split"])): int(r["start"]) for r in rows}
    if list(out) != declared_starts() or len(rows) != len(out):
        raise Refused("starts.tsv does not name exactly the rule's runs")
    if len(set(out.values())) != len(out) or any(v < 100 or v % 10 for v in out.values()):
        raise Refused("starts.tsv has a start twice, or one that is not a multiple of ten")
    return out


def all_runs(dev: dict) -> list[Run]:
    """The 80 runs in queue order: all methods and truths of one split, then the next split."""
    starts = read_starts()
    out = [Run(m, dev[d], s, starts[JOB, m, d, s]) for s in SPLITS for d in L.DEV for m in METHODS]
    if len({r.tid for r in out}) != N_TASKS:
        raise Refused(f"the check has {len(out)} runs, not {N_TASKS}")
    return out


# ------------------------------------------------------------------------------------------- lt_probe, for one of these runs
def runner_name(r: Run) -> str:
    return f"rule_{r.kind}_{r.method}_{r.truth}_s{r.seed}.npz"


def product_path(runs: Path, r: Run) -> Path:
    return Path(runs) / r.method / r.truth / runner_name(r)


_block, _check_namespace, _array_problem = L.block, L.check_namespace, L.array_problem


def code_digests() -> dict[str, str]:
    return {f"nd-unfolding/larger_trees/{f.name}": sha256_path(f) for f in (Path(__file__).resolve(), STARTS)}


def block(r: Run, des: dict, evidence, columns=None) -> dict:
    b = _block(r, des, evidence, columns)
    return {**b, "schema": SCHEMA, "rule_sha256": RULE, "method": r.method, "start": r.start,
            "code_sha256": {**b["code_sha256"], **code_digests()}}


def check_namespace(ns, r: Run, des: dict, run_dir: Path) -> str | None:
    if getattr(ns, "estimator_seed", None) != r.start:
        return f"the random start of this run is {r.start}"
    same = copy.copy(ns)
    same.estimator_seed = 42  # the larger-tree test's only seed; everything else is checked as there
    return _check_namespace(same, r, des, run_dir)


def array_problem(arrays, arm: str) -> str | None:
    """As in lt_probe, but the unfolded result may hold a value that is not finite: the rule counts such a bin, and no run is
    repeated for it."""
    x = np.asarray(arrays["xsec_flat"]) if "xsec_flat" in arrays else None
    if x is not None and x.dtype == np.float64:
        arrays = {**arrays, "xsec_flat": np.where(np.isfinite(x), x, 0.0)}
    return _array_problem(arrays, arm)


@contextmanager
def ours():
    mine = {"product_path": product_path, "block": block, "check_namespace": check_namespace, "array_problem": array_problem}
    was = {k: getattr(L, k) for k in mine}
    for k, v in mine.items():
        setattr(L, k, v)
    try:
        yield
    finally:
        for k, v in was.items():
            setattr(L, k, v)


def product_problem(p: dict, meta: dict, r: Run, des: dict) -> str | None:
    with ours():
        why = L.product_problem(p, meta, r, des) or L.trees_problem(meta, r)
    seeds = [e.get("random_state") for e in meta["estimator_params"]] + [meta["refinement"]["classifier_params"].get("random_state")]
    if why is None and seeds != [r.start] * 3 + [r.start + 3]:
        return f"the fits started from {seeds}, not from {r.start}"
    return why


# ------------------------------------------------------------------------------------------- the queue and the checks before a job
def check_code() -> None:
    P.check_pins({**L.CODE_PINS, "nd-unfolding/larger_trees/lt_probe.py": LT_PROBE_SHA256, **RULE}, L.REPO)


def own_digest() -> str:
    return hashlib.sha256("".join([L.own_digest(), *code_digests().values()]).encode()).hexdigest()


def manifest() -> dict:
    return {**L.manifest(), "schema": SCHEMA, "rule_sha256": RULE, "starts_sha256": sha256_path(STARTS),
            "readers": {n: sha256_path(HERE / n) for n in (READER, "lt_read.py")}}


def runner_argv(run_dir: Path, r: Run, des: dict) -> list[str]:
    argv = L.runner_argv(run_dir, r, des)
    f = product_path(Path(run_dir) / "runs", r)
    T._set(argv, "--tag", f.name.rpartition("_s")[0])
    T._set(argv, "--out", str(f.parent))
    return [*argv, "--estimator-seed", str(r.start)]


def queue_text(run_dir: Path, des: dict) -> str:
    code = own_digest()
    out = ["# the rule's own check: columns id, kind, seconds, script, arguments"]
    for r in all_runs(des["dev"]):
        argv = ["run", "--task", r.tid, "--stage", f"{run_dir}/stage.json", "--code", code, "--", *runner_argv(run_dir, r, des)]
        out.append("\t".join([r.tid, r.kind, str(L.SECONDS[r.kind]), "larger_trees/rule_probe.py", *argv]))
    return "\n".join(out) + "\n"


def preflight(run_dir: Path) -> None:
    """Before the job writes anything: the pins and texts, the inputs, the manifest, the queue line for line, and the times that
    step 1's dry job measured."""
    check_code()
    M.check_139()
    des = L.design()
    if read_json(run_dir / "manifest.json") != manifest():
        raise Refused("the manifest is not this study's")
    if (run_dir / "queues" / f"{JOB}.tsv").read_text() != queue_text(run_dir, des):
        raise Refused(f"the queue is not the declared {N_TASKS} runs")
    if not read_json(run_dir / "rates.json").get("seconds", {}).get("B0uS", 0) > 0:
        raise Refused("rates.json has no time for this kind of run")
    M.check_sources(L.SOURCES)


def run(tid: str, stage_json: Path, code: str, rest: list[str]) -> int:
    check_code()
    if code != own_digest():
        raise Refused("the code, the starts, the strengths or the draw is not the one this queue was written with")
    why = P.refuse_argv(rest)
    if why:
        raise Refused(why)
    des = L.design()
    r = {x.tid: x for x in all_runs(des["dev"])}.get(tid)
    if r is None:
        raise Refused(f"{tid} is not a declared run")
    import s5p_nullexp
    rec = read_json(stage_json)
    if Path(stage_json) != Path(rec["dest"]).parent / "stage.json":
        raise Refused(f"{stage_json} is not the stage record of its own run folder")
    try:
        with ours(), L.install(r, des, rec), L.esp.pvl_truth(), L.S.shape_truth(des["commit"]):
            return s5p_nullexp.main(list(rest))
    except L.S.ShapeError as e:
        raise Refused(str(e)) from None


# ------------------------------------------------------------------------------------------- the controls
CONTROLS = ("inputs-139", "product", "truth")


def controls(run_dir: Path) -> dict:
    """product: each of the 80 files with its run (settings, trees, starts, hashes, arrays), and no file more. truth: today and
    the copy have the same true values, bit for bit. A result is not looked at."""
    runs, des = Path(run_dir) / "runs", L.design()
    todo = all_runs(des["dev"])
    out = {c: {"pass": True, "checked": 0, "failed": []} for c in CONTROLS}

    def note(control, what, ok):
        out[control]["checked"] += 1
        if not ok:
            out[control]["pass"] = False
            out[control]["failed"].append(what)
    try:
        M.check_139()
        note("inputs-139", "inputs", True)
    except Refused:
        note("inputs-139", "inputs", False)
    found = {f for f in runs.rglob("*") if f.is_file()} if runs.exists() else set()
    extra = found - {product_path(runs, r) for r in todo}
    if extra:
        note("product", f"{len(extra)} files that no run writes", False)
    true = {}
    for r in todo:
        try:
            p, meta = M.load_product(product_path(runs, r))
            why = product_problem(p, meta, r, des)
        except Exception:  # noqa: BLE001  whatever is wrong with a file fails it
            why = "missing or unreadable"
        note("product", r.tid, why is None)
        if why is None:
            true[r.method, r.truth, r.seed] = p["xtrue_flat"]
    for r in todo:
        if r.method == "copy":
            a, b = (true.get((m, r.truth, r.seed)) for m in METHODS)
            note("truth", r.tid, a is not None and b is not None and T.same(a, b)["pass"])
    return {"schema": SCHEMA, "tasks": len(todo), "controls": out, "pass": all(v["pass"] for v in out.values())}


SAYABLE = {**{k: L.SAYABLE[k] for k in ("tasks", "staged", "checked", "failed", "pass")}, "job": lambda x: x == JOB,
           "control": lambda x: x in CONTROLS, "queued": lambda x: x == N_TASKS}


def say(**rec) -> None:
    bad = sorted(k for k, v in rec.items() if k not in SAYABLE or not SAYABLE[k](v))
    if bad:
        raise RuntimeError(f"not printable before the one read: {bad}")
    print(json.dumps(rec), flush=True)


# ------------------------------------------------------------------------------------------- lists
def product_sums(run_dir: Path) -> str:
    files = [product_path(run_dir / "runs", r) for r in all_runs(L.design()["dev"])]
    return "".join(f"{sha256_path(f)}  {f.relative_to(run_dir)}\n" for f in files if f.exists())


def listed(run_dir: Path, dev: dict) -> dict[str, str]:
    """{path under the run folder: sha256} from the job's SHA256SUMS."""
    own, out = {str(product_path(run_dir / "runs", r).relative_to(run_dir)) for r in all_runs(dev)}, {}
    for ln in (run_dir / f"log-{JOB}" / "SHA256SUMS").read_text().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (runs/\S+)", ln)
        if not m or m[2] not in own or m[2] in out:
            raise Refused("a line of SHA256SUMS is not a sha256 and one of this job's products")
        out[m[2]] = m[1]
    return out


def leftovers(run_dir: Path, log: Path) -> list[str]:
    """What a killed job left of the runs that never ended: unfinished files, or a product without its end mark."""
    out = []
    for r in all_runs(L.design()["dev"]):
        f = product_path(run_dir / "runs", r)
        if not (log / f"{r.tid}.end").exists() and f.parent.exists():
            out += [str(x) for x in sorted(f.parent.iterdir()) if x == f or x.name.startswith(f.name + ".partial-")]
    return out


# ------------------------------------------------------------------------------------------- main
def _main(argv: list[str]) -> int:
    cmds = ("run", "starts", "tasks", "manifest", "preflight", "stage", "verify-stage", "gate", "controls", "limit", "sums",
            "leftovers")
    cmd, rest = (argv[0], argv[1:]) if argv else ("", [])
    if cmd not in cmds:
        raise Refused(f"the command is one of {', '.join(cmds)}")
    ap = argparse.ArgumentParser(prog=f"rule_probe.py {cmd}", allow_abbrev=False)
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
        ap.parse_args(rest)
        minutes = round(JOB_LIMIT_H * 60)
        print(f"{minutes // 60}:{minutes % 60:02d}:00")
        return 0
    if cmd == "starts":
        ap.parse_args(rest)
        M._write_new(STARTS, make_starts())
        return 0
    if cmd == "gate":
        for o, t in (("--queue", Path), ("--log", Path), ("--rates", Path), ("--t0", float), ("--limit-h", float), ("--task", str)):
            ap.add_argument(o, type=t, required=True)
        a = ap.parse_args(rest)
        # lt_probe's gate for its main job: eight at once, and nothing starts without a measured time
        return L.gate(a.task, a.queue, a.log, a.t0, a.limit_h, "mainA", a.rates)
    ap.add_argument("--run-dir", type=Path, required=True)
    if cmd in ("sums", "leftovers"):
        ap.add_argument("--log", type=Path, required=True)
    if cmd == "controls":
        ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(rest)
    d = a.run_dir
    if not d.is_absolute():
        raise Refused("--run-dir is an absolute path")
    if cmd == "tasks":
        M._write_new(d / "queues" / f"{JOB}.tsv", queue_text(d, L.design()))
        say(queued=N_TASKS)
    elif cmd == "manifest":
        M.check_139()
        M._write_new(d / "manifest.json", json.dumps(manifest(), indent=1) + "\n")
    elif cmd == "preflight":
        preflight(d)
    elif cmd == "sums":
        M._write_new(a.log / "SHA256SUMS", product_sums(d))
    elif cmd == "leftovers":
        for f in leftovers(d, a.log):
            print(f)
    elif cmd == "stage":
        if read_json(d / "manifest.json") != manifest():
            raise Refused("the manifest is not this study's")
        rec = {**P.stage(L.SOURCES, d / "stage"), "declaration_sha256": L.DECLARATION_SHA256}
        M._write_new(d / "stage.json", json.dumps(rec, indent=1) + "\n")
        say(staged=len(rec["files"]))
    elif cmd == "verify-stage":
        rec = read_json(d / "stage.json")
        L.check_stage(rec)
        P.verify_stage(rec)
    elif cmd == "controls":
        res = controls(d)
        M._write_new(a.out, json.dumps(res, indent=1) + "\n")
        for name, c in res["controls"].items():
            say(control=name, **{**c, "failed": len(c["failed"])})
        say(job=JOB, tasks=res["tasks"], **{"pass": res["pass"]})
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
            return L.TECHNICAL
        if isinstance(e, MemoryError):
            raise
        print(f"refusing: {type(e).__name__}: {e.filename}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
