#!/usr/bin/env python3
"""Runs that explain the coverage test at 139.57 MeV. They change one thing each in LL5D's own unfoldings, and are no part of the test.

    why139.py list --table F:SHA --out NEW_DIR                                      (writes why139.json and its roster; prints both sums)
    why139.py --kind KIND run <ens_ll5d_139's arguments>                            (one call: one tune's noise-free unfolding, or pseudo-experiments in a row)

KIND, the one thing that differs from the main run's member of the same name:
  same    nothing. A control: the product must equal the main run's bit for bit
  10, 20  the noise-free unfolding with that many iterations instead of five
  self    the noise-free unfolding with a simulation that has the tune's weights already. Its true values and its efficiency in each fine cell stay the same
  A       a pseudo-experiment without systematic variations: the same true values and random numbers, the unvaried simulation as nature
  C       a pseudo-experiment with its systematic variations only: every count at its mean, and the simulated events without their random weights

HOW. LL5D's writer runs unchanged, through ens_ll5d_139.py with all its checks. For the one call, this program replaces the function that makes one product
(ll5d_b.run_item), or the number of iterations (fd_1b_toys.ITERS), and puts both back. The product's header says what was changed, so that it can't pass for the main run's.

ACCESS TIMES. Other jobs of this test stop if the access time of an input file moves. ``guard`` makes every plain open of an input raise, in this process: an open
passes only with O_NOATIME. It holds whatever code asks for the file.

CANNOT AUTHORIZE: a job, a reading, a statement about coverage. It prints no value of a product.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import class139 as c139  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import ensemble_common as ec  # noqa: E402
import table139 as t139  # noqa: E402

SCHEMA, SCHEMA_RUN = "ll5d139-why/1", "ll5d139-why-run/1"
TUNES = ("g18", "ar23")
KINDS = {"same": ("central", "toy"), "10": ("central",), "20": ("central",), "self": ("central",), "A": ("toy",), "C": ("toy",)}
ITERATIONS = 5                                                      # the main run's
FIRST, MORE, ITEMS, LANES = 100, 100, 5, 8                          # pseudo-experiments per tune; those of a second round; per call; calls side by side on a node
ROSTER = "roster139.tsv"
USAGE = "--kind KIND run <ens_ll5d_139's arguments> | list --table F:SHA --out NEW_DIR"
need = t139.need


# ------------------------------------------------------------------------------------------------------------ the inputs' access times

_GUARDED: set[str] = set()
_HOOKED = False


def _hook(event: str, args) -> None:
    if event != "open" or not _GUARDED or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    if args[2] & getattr(os, "O_NOATIME", 0):
        return
    path = os.path.realpath(os.fsdecode(args[0]))
    if any(path == g or path.startswith(g + "/") for g in _GUARDED):
        raise bind139.Refusal(f"an input file would be opened in a way that moves its access time: {os.path.basename(path)}")


def guard(paths) -> None:
    """From now on, this process can open these files, and those under these folders, only with O_NOATIME."""
    global _HOOKED
    need(getattr(os, "O_NOATIME", 0), "this Python has no O_NOATIME")
    _GUARDED.update(os.path.realpath(p) for p in paths)
    if not _HOOKED:
        sys.addaudithook(_hook)
        _HOOKED = True


def inputs_of(w: dict) -> list[str]:
    """Every input file and folder of the world file."""
    return [*(f["path"] for f in w["files"].values()), *(w[k] for k in t139.DIRS), *(f["path"] for f in w["clip_prep"].values() if f and f.get("path"))]


def inputs_in(wargv: list[str]) -> list[str]:
    """The same, from a call's own arguments."""
    return [wargv[wargv.index(o) + 1] for o in (*t139.FILE_FLAGS, *(f"--{x}" for x in t139.DIRS.values()))]


# ------------------------------------------------------------------------------------------------------------------------ the list


def call(kind: str, tune: str, role: str, items) -> dict:
    items = list(items)
    tag = f"-{items[0].rpartition('_')[2]}" if role == "toy" else ""
    return {"name": f"{kind}-{tune}{tag}", "kind": kind, "truth": tune, "role": role, "route": "fix" if role == "toy" else "plain", "items": items}


def as_member(c: dict) -> dict:
    """The call in the form that table139's command builder takes."""
    return {**c, "item": ",".join(c["items"])}


def members(c: dict) -> list[dict]:
    """The call's products, each as the main run's table has the member of that name."""
    return [{"name": f"ll5d_{c['truth']}_{c['role']}_{i}", "product": f"ll5d_{c['truth']}_{c['role']}_{i}.npz", "truth": c["truth"], "role": c["role"], "item": i,
             "route": c["route"], "class": t139.CLASS[c["role"]]} for i in c["items"]]


def rounds(calls: list[dict]) -> list[list[dict]]:
    """The calls of each node: at most as many as run side by side."""
    n = -(-len(calls) // LANES)
    return [calls[k::n] for k in range(n)]


def build(t: dict, t_sha: str) -> tuple[dict, bytes]:
    """The list and its roster, from the main run's table alone. D holds the four controls. The second rounds run only if the rules ask for them."""
    toys = {x: [m["item"] for m in t["members"] if (m["truth"], m["role"]) == (x, "toy")] for x in TUNES}
    need(all(len(v) == 300 for v in toys.values()), "the table has not 300 pseudo-experiments per tune")
    rows = lambda k, x, a, b: [call(k, x, "toy", toys[x][i:i + ITEMS]) for i in range(a, b, ITEMS)]  # noqa: E731
    runs = {"D": [[call(k, x, "central", ["T"]) for k in ("20", "10", "self", "same") for x in TUNES] + [call("same", x, "toy", toys[x][-1:]) for x in TUNES]]}
    for k in ("A", "C"):
        both = [c for pair in zip(*(rows(k, x, 0, FIRST) for x in TUNES)) for c in pair]
        runs[k] = rounds(both)
        runs.update({f"{k}-{x}-more": rounds(rows(k, x, FIRST, FIRST + MORE)) for x in TUNES})
    calls = [c for parts in runs.values() for p in parts for c in p]
    need(len({c["name"] for c in calls}) == len(calls), "two calls have the same name")
    lines = {("139", m["class"], "ll5d_b", m["name"], e139.cap.argv_sha256(t139.writer_argv(t["world"], as_member(c), "/out"))) for c in calls for m in members(c)}
    roster = ("\n".join([f"# {ec.SCHEMA_ROSTER}", "\t".join(ec.ROSTER_COLUMNS), *("\t".join(r) for r in sorted(lines))]) + "\n").encode()
    return {"schema": SCHEMA, "table_sha256": t_sha, "roster_sha256": ec.sha256_bytes(roster), "runs": runs}, roster


def read_list(path: Path, want: str, t: dict, t_sha: str) -> dict:
    """The list at its sum, and exactly the one that ``build`` makes from this table."""
    raw = Path(path).read_bytes()
    s = json.loads(raw)
    need(ec.sha256_bytes(raw) == want and s == build(t, t_sha)[0], f"{path} is not the list given, or not this table's")
    return s


def table_for(t: dict, s: dict) -> dict:
    """The main run's table with this list's roster in place of its own: what a call's command and its check are made from."""
    return {**t, "roster_sha256": s["roster_sha256"]}


# ---------------------------------------------------------------------------------------------------------------------- the changes


def tuned(inputs: dict, r: np.ndarray) -> dict:
    """The simulation with the tune's weights: every signal event's two weights times its r. The efficiency in each fine cell stays the unvaried simulation's,
    because the denominator is scaled with the numerator; so the unfolding's own formula gives the tune's true values if it changes no weight."""
    wt, m = np.asarray(inputs["w_truth"], float), np.asarray(inputs["pass_truth"], bool)
    gen = np.asarray(inputs["MCgen"])[m]
    old, new = (np.histogramdd(gen, bins=inputs["edges"], weights=w[m])[0] for w in (wt, wt * r))
    dn = np.asarray(inputs["denom_nd"], float)
    scale = np.divide(new, old, out=np.ones_like(dn), where=old > 0)
    return dict(inputs, w_truth=wt * r, w_reco=np.asarray(inputs["w_reco"], float) * r, denom_nd=dn * scale)


def product(b, kind: str, a, world: dict, role: str, item: str, unfold_fn=None) -> tuple[dict, dict]:
    """One product of kind self, A or C: ll5d_b.run_item's own steps for a central or a toy, with the one change."""
    mc, toys, ll5d = b.mc, b.toys, b.ll5d
    inputs, bkg, t = world["inputs"], world["bkg"], a.truth
    r, ctl = ll5d.truths_r(world, a.prep, [t])
    need(ctl[t]["passes"], f"r > 0 fails at {t}")
    r, more, meta = r[t], {}, {}
    if kind == "self":
        exp, x_true = mc.mean_experiment(inputs, bkg, r)
        exp = mc.with_mc(exp, tuned(inputs, r), bkg)
        xs, ev = (unfold_fn or mc._unfold_s1)(exp, a.threads, toys.ESTIMATOR_SEED)
    else:
        reading, seed = b.parse_toy(item, t)
        meta["reading"] = reading
        if kind == "A":
            exp, x_true = mc.toy_experiment(inputs, bkg, inputs, bkg, r, seed)
            meta["universes"] = []                                  # the capture takes the flux from this list, and refuses a pseudo-experiment without one
        else:
            d = toys.draw_for_seed(seed, mc.via_noatime(toys.flux_probabilities, a.flux_constraint), world["groups"])
            tags = ll5d.reading_draws([mc.draw_universes(d)], reading)[0]
            need(sum(x.rpartition("_")[0] == b.sa.FLUX for x in tags) == 1, f"toy {item}: its draw does not hold exactly one Flux universe")
            ui, ub, _, nature = b.nature_inputs(world, lambda tag: ll5d.verified_weights(world, a, tag), tags, r)
            exp, x_true = mc.mean_experiment(ui, ub, r)
            exp = mc.with_mc(exp, inputs, bkg)
            more = nature["arrays"]
            meta.update(draw=d, universes=tags, nature=nature["record"])
        xs, ev = (unfold_fn or mc._unfold)(exp, a.threads)
    x_true = np.asarray(x_true, float)
    need(np.all(np.isfinite(x_true)), "a non-finite truth")
    return b.check_finite({"xsec_flat": np.asarray(xs, float).ravel(order="C"), "xtrue_flat": x_true.ravel(order="C"), **more}), {**meta, **ev}


@contextmanager
def changed(mods: dict, kind: str):
    """The writer's modules with this kind's one change, for the block only."""
    b, real = mods["ll5d_b"], mods["ll5d_b"].run_item
    need(b.toys is mods["mc"].toys and b.toys.ITERS == ITERATIONS, "the writer's modules are not the ones expected, or don't make five iterations")

    def run_item(a, world, role, item, unfold_fn=None):
        need(role in KINDS[kind], f"{kind} takes no {role}")
        f = real if kind in ("same", "10", "20") else lambda *x: product(b, kind, *x)
        arrays, meta = f(a, world, role, item, unfold_fn)
        return arrays, meta if kind == "same" else {**meta, "why139": kind}
    b.run_item, b.toys.ITERS = run_item, int(kind) if kind.isdigit() else ITERATIONS
    try:
        yield
    finally:
        b.run_item, b.toys.ITERS = real, ITERATIONS


def run(argv: list[str]) -> int:
    real, used = e139.eb.run, []
    try:
        need(len(argv) > 3 and argv[0] == "--kind" and argv[1] in KINDS and argv[2] == "run", f"usage: {USAGE}")
        kind, rest = argv[1], argv[3:]
        wargv = e139.split_args(rest)[1]
        w = e139.eb.parse_writer_argv(wargv)
        need(w.truth in TUNES and w.role in KINDS[kind], f"{kind} is not made from a {w.role} at {w.truth}")
        guard(inputs_in(wargv))

        def with_change(argv_, ref, mods, *a, **k):
            need(argv_ == wargv and not used, "the writer is called twice, or with other arguments")
            used.append(kind)
            with changed(mods, kind):
                return real(argv_, ref, mods, *a, **k)
    except (*e139.STOPS, ValueError) as exc:
        print(json.dumps({"why139": "STOP", "refused": f"{type(exc).__name__}: {exc}"[:1500]}), flush=True)
        return e139.RC_STOP
    e139.eb.run = with_change
    try:
        rc = e139.run_main(rest)
    finally:
        e139.eb.run = real
    for done in sorted(Path(w.out).glob(f"RUN-*-{os.getpid()}.done")) if rc == 0 else ():
        ec.write_json_atomic(done.with_name(done.name[:-len(".done")] + ".why139.json"), {
            "schema": SCHEMA_RUN, "done": done.name, "done_sha256": ec.sha256_file(done), "kind": kind, "items": w.item_list, "why139_sha256": ec.sha256_file(Path(__file__).resolve())})
    print(json.dumps({"why139": "PASS" if rc == 0 else "FAIL", "kind": kind, "truth": w.truth, "products": len(w.item_list)}), flush=True)
    return rc


def write_list(argv: list[str]) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--table", required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    path, _, want = a.table.rpartition(":")
    try:
        s, roster = build(c139.load_table(Path(path), want), want)
        raw = (json.dumps(s, indent=1, sort_keys=True) + "\n").encode()
        a.out.mkdir(parents=True)                                   # fails if it is there
        (a.out / "why139.json").write_bytes(raw)
        (a.out / ROSTER).write_bytes(roster)
    except c139.BROKEN as exc:
        print(json.dumps({"why139": "STOP", "refused": f"{type(exc).__name__}: {exc}"[:1500]}))
        return 2
    print(json.dumps({"why139": "PASS", "list_sha256": ec.sha256_bytes(raw), "roster_sha256": s["roster_sha256"],
                      "nodes": {k: len(v) for k, v in s["runs"].items()}, "products": {k: sum(len(c["items"]) for x in v for c in x) for k, v in s["runs"].items()}}))
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    return write_list(argv[1:]) if argv[:1] == ["list"] else run(argv)


if __name__ == "__main__":
    sys.exit(main())
