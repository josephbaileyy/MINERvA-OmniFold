#!/usr/bin/env python3
"""Binned IBU in pT and p-parallel on MINERvA's own bins, for each run of the unfolding with OmniFold in the same two variables.

    ibu2.py run      <the options of few_vars/fv_member.py run>                      one variation; few_vars/fv_batch.py starts it with --member ibu2.py
    ibu2.py replicas --runs runs.tsv --numbers A-B --workers N --out FOLDER          the central value and the replicas A to B, both included

The plan is hub/ibu-2d-uncertainty-20261230/PLAN.md (b9ffef4c...), part 1: the background is what the event files call background.

**The same events.** ``run`` starts the writer that made OmniFold's run, with that run's own arguments, and stops it where the training would begin: at its call of
``s5e_trace.measured_side``. By then the variation's weights are in place, ``chosen_variables.py`` has kept pT and p-parallel, and for another generator
``generator_ratio.py`` has given the events without a true q3 or W their ratio. IBU gets exactly these arrays. ``replicas`` reads the event file once and draws each
replica with ``paired_replica.py``, so every event has the number that it has in OmniFold's replica. OmniFold also shifts the coordinates of a replica by a rounding
step; IBU uses them as they are stored, and the record says so.

**The unfolding.** D'Agostini's iteration (did.ibu) in the 14 x 16 published bins, for measured and true values. It starts from the simulation's truth with the run's
weights. Ten iterations and the background subtracted decide; a bin below zero is then set to zero. Five iterations, and the background added to the folded prediction
instead, are written beside it. A reconstructed event whose true value lies outside the bins is a known part of the prediction. A bin with no efficiency keeps its prior.

**The cross section.** Within a published bin the unfolded events are shared among the 17 x 16 bins of both pT grids together, like the simulated truth of the run. Each
then gets the factor of our own bin for completeness, flux, nucleons and exposure (xsec_nd). A replica's completeness comes from the weights before the draw.

Every run writes the files that ``covariance/cov_2d.py`` and ``vectors205/vectors_205.py`` read: record.json and record.side.npz (ten iterations, subtracted). They work
on IBU's runs unchanged. RUN.w.npz holds the rest: both ways and numbers of iterations and, except
for the replicas, the unfolded events and what went into them; the central one has the response, too. It prints names, checks and sums, and no cross section. Exit 0: every check passed."""
import argparse
import csv
import hashlib
import importlib
import importlib.util
import json
import multiprocessing
import os
import shutil
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
sys.path[:0] = [str(HERE), str(ND), str(ND / "ensemble"), str(ND / "pv-ladder"), str(ND / "one_program"), str(ND / "few_vars")]
import ensemble_common as common  # noqa: E402
import fv_batch  # noqa: E402
import fv_member as fv  # noqa: E402

DID = ND.parent / "docs/orchestration/state/next-preparation-20261009/d-id/did.py"
SCHEMA = "ibu-2d/1"
KS, WAYS = (5, 10), ("subtracted", "added")                         # the last of KS and the first of WAYS decide
CLOSES, SAME = 1e-10, 1e-12
PUB, SIDE, OWN = (np.asarray(x, float) for x in (common.PUB_PT, common.UNION_PT, common.OUR_PT))
Stop, need, sha = fv.Stop, fv.need, fv.sha


def _did():
    spec = importlib.util.spec_from_file_location("ibu2_did", DID)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m                                       # dataclasses look the module up by name
    spec.loader.exec_module(m)
    return m


did = _did()


class Bins:
    """The bins of every event, from the arrays that the unfolding receives (s5n_pseudo.build_data's)."""

    def __init__(self, exp):
        flat, window = importlib.import_module("s5e_trace").flat_index, importlib.import_module("s5n_pseudo").fid_mask
        need(len(exp["edges"]) == 2 and np.array_equal(exp["edges"][0], OWN), "the events are not in our pT bins and p-parallel alone")
        self.own_edges = [np.asarray(e, float) for e in exp["edges"]]
        self.nz = len(self.own_edges[1]) - 1
        pub, side = [PUB, self.own_edges[1]], [SIDE, self.own_edges[1]]
        self.n_pub, self.n_side = (PUB.size - 1) * self.nz, (SIDE.size - 1) * self.nz
        up = np.arange(self.n_side)
        i, k = up // self.nz, up % self.nz
        self.pub_of_side = (np.searchsorted(PUB, SIDE[:-1], side="right") - 1)[i] * self.nz + k
        self.own_of_side = (np.searchsorted(OWN, SIDE[:-1], side="right") - 1)[i] * self.nz + k
        self.area = np.outer(np.diff(SIDE), np.diff(self.own_edges[1])).ravel()

        def measured(x, ok=None):
            b = flat(x, pub)
            b[~window(np.asarray(x, float), pub)] = -1               # the driver's rule for measured values: the last edge is outside
            if ok is not None:
                b[~ok] = -1
            return b
        self.true = flat(exp["MCgen"], side)
        self.true[~np.asarray(exp["pass_truth"], bool)] = -1
        reco = measured(exp["MCreco"], np.asarray(exp["pass_reco"], bool))
        both = np.flatnonzero((reco >= 0) & (self.true >= 0))
        self.both, self.pair = both, reco[both] * self.n_pub + self.pub_of_side[self.true[both]]
        self.known = np.flatnonzero((reco >= 0) & (self.true < 0))
        self.known_bin = reco[self.known]
        self.seen = np.flatnonzero(self.true >= 0)
        self.seen_bin = self.true[self.seen]
        self.data, self.background = measured(exp["obs"]), measured(exp["tmpl"])
        need(np.all(self.data >= 0) and np.all(self.background >= 0), "a measured event in the range has no bin")


def total(bins, w, n):
    return np.bincount(bins, weights=np.asarray(w, np.float64), minlength=n)


def iterate(R, y, known, prior):
    """{iterations: the unfolded events in the published bins}"""
    return dict(zip(KS, did.ibu(R, y, known, prior, max(KS), maps=np.eye(prior.size), record=KS).trajectory))


def unfold(exp, b):
    """The unfolded events, the cross sections and the checks of one run. ``b`` holds the bins of its events."""
    driver, extract = importlib.import_module("s5c_unfold"), importlib.import_module("xsec_nd").extract_cross_section_nd
    side = total(b.seen_bin, np.asarray(exp["w_truth"])[b.seen], b.n_side)
    prior = np.bincount(b.pub_of_side, weights=side, minlength=b.n_pub)
    N = total(b.pair, np.asarray(exp["w_reco"])[b.both], b.n_pub ** 2).reshape(b.n_pub, b.n_pub)
    known = total(b.known_bin, np.asarray(exp["w_reco"])[b.known], b.n_pub)
    need(all(np.isfinite(x).all() for x in (side, N, known)) and np.all(prior >= 0) and not np.any(N[:, prior <= 0]), "a reconstructed event lies in a true bin without truth weight")
    R = did.sparse.csr_matrix(np.divide(N, prior, out=np.zeros_like(N), where=prior > 0))
    data, background = total(b.data, exp["obs_counts"], b.n_pub), total(b.background, exp["tmpl_w"], b.n_pub)
    below = data - background < 0
    given = {"subtracted": (np.maximum(0.0, data - background), known), "added": (data, known + background)}
    T = np.array([[t[k] for k in KS] for t in (iterate(R, *given[w], prior) for w in WAYS)])

    # events -> cross section
    m = exp["denom_nd"]
    own = np.bincount(b.own_of_side, weights=total(b.seen_bin, np.asarray(driver.completeness_weights(exp))[b.seen], b.n_side), minlength=m.size).reshape(m.shape)
    c = np.divide(own, m, out=np.zeros_like(own), where=m > 0)
    volume = common.volume(b.own_edges)
    factor = extract(np.ones(m.shape), c, exp["flux"], float(exp["data_pot"]), float(exp["n_nucleons"]), b.own_edges)[0] * volume
    share = np.divide(side, prior[b.pub_of_side], out=np.zeros_like(side), where=prior[b.pub_of_side] > 0)
    events = T[..., b.pub_of_side] * share
    need(not np.any((events > 0).any((0, 1)) & (factor.ravel()[b.own_of_side] == 0)), "unfolded events in a bin without a cross section factor")
    xsec = (events * factor.ravel()[b.own_of_side] / b.area).reshape(*T.shape[:2], SIDE.size - 1, b.nz)

    itself = iterate(R, R @ prior + known, known, prior)
    off = max(float(np.max(np.abs(itself[k] - prior)[prior > 0] / prior[prior > 0])) for k in KS)
    back = np.zeros_like(T)
    np.add.at(np.moveaxis(back, -1, 0), b.pub_of_side, np.moveaxis(events, -1, 0))
    lost = float(np.max(np.abs(back - T)[..., prior > 0] / np.maximum(T[..., prior > 0], 1e-300)))
    checks = {"the simulation gives itself back": {"max_rel": off, "limit": CLOSES, "pass": off <= CLOSES},
              "shared events add up": {"max_rel": lost, "limit": SAME, "pass": lost <= SAME and bool(np.all(T[..., prior <= 0] == 0))},
              "finite": {"pass": bool(np.isfinite(xsec).all() and np.all(xsec >= 0))}}
    facts = {"published bins below zero after the subtraction": np.flatnonzero(below).tolist(), "their events, set to zero": float((data - background)[below].sum()),
             "bins without efficiency": int(np.sum((N.sum(0) <= 0) & (prior > 0))), "bins without simulated truth": int(np.sum(prior <= 0)),
             "reconstructed events with a true value outside the bins": int(b.known.size), "events": {"data": int(b.data.size), "background": int(b.background.size)}}
    return {"xsec": xsec, "unfolded": T, "prior": prior, "prior_side": side, "data": data, "background": background, "known": known, "response": N}, checks, facts


# ---------------------------------------------------------------------------------------------------------------- the files

def write(name, folder, store, exp, b, record):
    """record.json and record.side.npz in ``folder``, NAME.w.npz in ``store``; the record."""
    out, checks, facts = unfold(exp, b)
    record["controls"].update(checks)
    if not all(c["pass"] for c in record["controls"].values()):
        record.update(verdict="FAIL", weights=None)
        common.write_json_atomic(folder / "record.json", record)
        return record
    x, digest = out["xsec"][0, -1], sha(out["unfolded"])
    meta = {"schema": SCHEMA, "run": name, "ways": WAYS, "iterations": KS, "w_sha256": digest, "content": "[way, iterations, ...]; xsec in cm^2 per nucleon and (GeV/c)^2 on the side grid"}
    small = ("xsec", "data", "background") if record.get("replica") is not None else [k for k in out if k != "response" or name == "central"]
    kept = {k: out[k] for k in small}
    stored = fv.write_checked(store, f"{name}.w.npz", {**kept, "edges_pt": PUB, "edges_side": SIDE, "edges_pz": b.own_edges[1], "meta": np.array(json.dumps(meta))})
    side = folder / "record.side.npz"
    side_sha = common.write_npz_x(side, {"xsec": x, "edges_pt": SIDE, "edges_pz": b.own_edges[1],
                                         "meta": np.array(json.dumps({"schema": SCHEMA, "w_sha256": digest, "product_sha256": stored["sha256"]}))})
    record.update(verdict="PASS", w_sha256=digest, xsec_sha256=sha(x), product={"path": stored["path"], "sha256": stored["sha256"]}, weights=stored,
                  side={"path": str(side), "sha256": side_sha}, facts=facts)
    common.write_json_atomic(folder / "record.json", record)
    return record


def released_rows(header, n, npz_sha):
    return {"n": n, "pass": header["n_rows"] == n and header["input_npz_sha256"] == npz_sha}


def head(name, writer, argv, controls, bank=None, replica=None, ratio_rule=None):
    r = {"schema": SCHEMA, "method": "binned IBU", "run": name, "variables": fv.MUON, "writer": writer, "writer_argv": argv, "controls": controls, "bank_weight_sha256": bank}
    if replica is not None:
        r["replica"] = replica
    if ratio_rule is not None:
        r["ratio_rule"] = ratio_rule
    return r


# ---------------------------------------------------------------------------------------------------------------- one variation

class Reached(BaseException):
    """The writer has come to its training. Not an Exception, so that no handler of the writer's can swallow it."""


def experiment(writer, argv):
    """What the writer hands to its training, the counts of the rule for generators or None, and the file's variables."""
    driver, pseudo, trace = (importlib.import_module(m) for m in ("s5c_unfold", "s5n_pseudo", "s5e_trace"))
    main, chosen, got = importlib.import_module(writer), importlib.import_module("chosen_variables"), []
    names = chosen.file_variables(Path(fv.one_option(argv, "--npz")))
    build, measured, train, draw = pseudo.build_data, trace.measured_side, driver.onc.omnifold_loop, pseudo.bootstrap_replica
    rule = importlib.import_module("generator_ratio").filled(main.L, fv.MUON) if writer == "pvl_unfold" else fv.contextlib.nullcontext([None])

    def reached(exp, *a, **k):
        got.append(exp)
        raise Reached

    def refuse(*a, **k):
        raise Stop("a replica or a training in a run that has neither")
    pseudo.build_data = lambda inputs, bkg: build(*chosen.select_variables(inputs, bkg, fv.MUON, names))
    trace.measured_side, driver.onc.omnifold_loop, pseudo.bootstrap_replica = reached, refuse, refuse
    try:
        with rule as facts:
            try:
                rc = main.main(argv)
            except Reached:
                rc = None
    finally:
        pseudo.build_data, trace.measured_side, driver.onc.omnifold_loop, pseudo.bootstrap_replica = build, measured, train, draw
    need(rc is None and len(got) == 1, f"{writer} returned {rc} and never came to its training")
    return got[0], facts[0], names


def bank_sums(argv):
    """The sha256 of the weight files that s5p_universe reads for this run."""
    if "--universes" not in argv:
        return None
    universe, d = importlib.import_module("s5p_universe"), Path(fv.one_option(argv, "--weights-dir"))
    tag = fv.one_option(argv, "--universes").replace(":", "_")
    return {k: common.sha256_file(d / f"{tag}_{k}.npy") for k in universe.weight_keys(d, tag)}


def run(a, argv):
    need(tuple(a.variables.split(",")) == fv.MUON, "only pT and p-parallel")
    need((a.released is None) != (a.rows is None), "give --released or --rows")
    need(not a.record.exists(), f"{a.record} exists")
    exp, ratio_rule, names = experiment(a.writer, argv)
    n, npz_sha = int(np.count_nonzero(exp["pass_truth"])) if a.rows is None else len(exp["MCgen"]), common.sha256_file(Path(fv.one_option(argv, "--npz")))
    if a.rows is None:
        rows = released_rows(fv.released_header(a.released, a.expect_released_sha256)[0], n, npz_sha)
    else:
        rows = {"n": n, "pass": n == a.rows and names == fv.MUON}
    record = {**head(a.run, a.writer, argv, {"rows": rows}, bank_sums(argv), None, ratio_rule), "n_rows": int(np.count_nonzero(exp["pass_truth"])), "input_npz_sha256": npz_sha}
    record = write(a.run, a.record.parent, a.weights_dir, exp, Bins(exp), record)
    print(json.dumps({"run": a.run, "verdict": record["verdict"], "controls": record["controls"], "facts": record.get("facts")}))
    return int(record["verdict"] != "PASS")


# ---------------------------------------------------------------------------------------------------------------- central value and replicas

SHARED = {}                                                          # the central arrays, for the worker processes (fork)


def one(b):
    """The central value (b = 0) or replica b, in a folder of its own."""
    s, t = SHARED, time.monotonic()
    name = f"data_b{b}_j{100 + b}" if b else "central"
    folder = s["work"] / name
    folder.mkdir()
    try:
        exp, facts = (s["exp"], None) if not b else s["paired"].replica(s["exp"], b, s["rows"])
        if b:
            facts = {"paired_with_five_variables": True, **facts, "rounding_shift": "not used: the coordinates are the stored ones"}
        argv = [x.replace("{B}", str(b)).replace("{J}", str(100 + b)) for x in s["argv"]] if b else [x.replace("{B}:{J}", "-:-") for x in s["argv"]]
        record = {**head(name, s["writer"], argv, {"rows": s["same_rows"]}, None, facts), "n_rows": s["n_rows"], "input_npz_sha256": s["npz_sha"]}
        r = write(name, folder, folder, exp, s["bins"], record)
        return name, r["verdict"], time.monotonic() - t, r
    except Exception as exc:                                         # noqa: BLE001: one replica's fault must be in the table, not end the others
        return name, f"{type(exc).__name__}: {exc}", time.monotonic() - t, {}


def pattern_of(path):
    rows = [r for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t") if r["class"] == "replica"]
    need(len(rows) == 1 and rows[0]["run"] == "data_b{B}_j{J}" and rows[0]["variables"] == "pt,pz", f"{path} has no row for the replicas in pT and p-parallel")
    return {**rows[0], **{k: json.loads(rows[0][k]) for k in ("shared", "own", "released", "argv", "swap")}}


def replicas(a):
    first, last = (int(x) for x in a.numbers.split("-"))
    need(1 <= first <= last <= 2000, f"replicas {a.numbers}")
    todo = ([0] if first == 1 else []) + list(range(first, last + 1))   # the central value belongs to replica 1's call
    label = f"replicas-{first}-{last}"
    table, archive = a.out / f"part-{label}.tsv", a.out / f"part-{label}.tar"
    need(not archive.exists(), f"{archive} exists")
    with open(table, "x") as t:
        t.write(fv_batch.HEAD)
    row, base = pattern_of(a.runs), Path(tempfile.mkdtemp(prefix="ibu2d.", dir=a.memory))
    try:
        s = load(row, base)
        s["work"] = base / "work"
        s["work"].mkdir()
        SHARED.update(s)
        good = 0
        with multiprocessing.get_context("fork").Pool(a.workers) as pool, tarfile.open(archive, "x") as tar, open(table, "a") as t:
            for name, state, seconds, r in pool.imap_unordered(one, todo):
                w = r.get("weights") or {}
                good += state == "PASS"
                tar.add(s["work"] / name, arcname=name)
                shutil.rmtree(s["work"] / name)
                if name != "central":
                    t.write("\t".join([name, "replica", state, f"{seconds:.1f}", r.get("w_sha256", "-"), r.get("xsec_sha256", "-"), w.get("path", "-"), str(w.get("bytes", "-")), w.get("sha256", "-"), "-"]) + "\n")
                    t.flush()
                print(f"{time.strftime('%FT%TZ', time.gmtime())} {name} {state} {seconds:.1f} s", flush=True)
        for f in (table, archive):
            with open(f, "rb") as h:
                os.fsync(h.fileno())
    finally:
        SHARED.clear()
        shutil.rmtree(base)
    print(f"{label}: {good} of {len(todo)} passed", flush=True)
    return int(good != len(todo))


def load(row, base):
    """The central experiment of the replicas' row, once: read, checked and cut down as the writer does it."""
    memory = fv_batch.Memory(base, [row])
    d, opts = memory.prepare(row)
    at = {name: (path, digest) for name, path, digest in opts}
    need(row["writer"] == "s5p_numerics" and set(at) == {"--npz", "--bkg", "--released"} and not row["own"], "the replicas' row has other inputs")
    flags = [x for name in ("--npz", "--bkg") for x in (name, str(at[name][0]), f"--expect-{name[2:]}-sha256", at[name][1])]
    argv, npz_sha = [*row["argv"], *flags], at["--npz"][1]
    exp, _, names = experiment("s5p_numerics", [x.replace("{B}:{J}", "-:-") for x in argv] + ["--out", str(base / "none")])
    need(names == fv.FIVE, f"the event file has {names}: its replicas can't be paired")
    paired, driver = importlib.import_module("paired_replica"), importlib.import_module("s5c_unfold")
    with np.load(at["--bkg"][0], allow_pickle=True) as z:
        rows = paired.used_rows(driver.load_inputs(at["--npz"][0]), {"bkg_reco": z["bkg_reco"]}, [names.index(v) for v in fv.MUON])
    n = int(np.count_nonzero(exp["pass_truth"]))
    same = released_rows(fv.released_header(*at["--released"])[0], n, npz_sha)
    memory.release(row)
    return {"exp": exp, "bins": Bins(exp), "rows": rows, "paired": paired, "writer": row["writer"], "argv": argv, "same_rows": same, "n_rows": n, "npz_sha": npz_sha}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", allow_abbrev=False)
    r.add_argument("--variables", required=True)
    r.add_argument("--writer", choices=fv.WRITERS, required=True)
    r.add_argument("--record", type=Path, required=True)
    r.add_argument("--run", required=True)
    r.add_argument("--released", type=Path)
    r.add_argument("--expect-released-sha256")
    r.add_argument("--rows", type=int)
    r.add_argument("--weights-dir", type=Path, required=True)
    p = sub.add_parser("replicas", allow_abbrev=False)
    p.add_argument("--runs", type=Path, required=True)
    p.add_argument("--numbers", required=True)
    p.add_argument("--workers", type=int, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--memory", type=Path, default=Path("/dev/shm"))
    own, rest = (argv[:argv.index("--")], argv[argv.index("--") + 1:]) if "--" in argv else (argv, [])
    a = ap.parse_args(own)
    try:
        need(bool(rest) == (a.cmd == "run"), "only run takes the writer's arguments, after --")
        return run(a, rest) if a.cmd == "run" else replicas(a)
    except (Stop, common.Refused, fv_batch.Bad) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
