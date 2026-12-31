#!/usr/bin/env python3
"""ibu2.py with rule R: signal events outside the phase space whose true muon is in the reported range count as signal (part 2 of the plan, section 3).

    IBU2R_ROWS=moved-rows.npz IBU2R_ROWS_SHA256=H ibu2r.py run      ...      as ibu2.py; few_vars/fv_batch.py starts it with --member ibu2r.py
    IBU2R_ROWS=moved-rows.npz IBU2R_ROWS_SHA256=H ibu2r.py replicas ... [--vary data | --vary simulation,background]

ibu2.py does everything; this program changes what it is given:

**The moved events.** moved_rows.py says for the background file of a run (by its sha256) which rows are signal and where their true muon is. They leave the background and
join the reconstructed simulated events, with the weight that this run gives them as background: a variation's own weight, and in a replica their own Poisson number. They
aren't added to the simulation's truth. So the efficiency of a bin is every selected signal event over the truth inside the phase space, as in Ref. [7].

**Another generator** says nothing about these events, because its ratio needs a true q3 and W inside the phase space. ASSUMPTION (director, 30 December 2026): they get the average
ratio of their bin of true pT and p-parallel, by generator_ratio.py's own rule. The same result with ratio 1 is stored beside it (xsec_ratio_1) and decides nothing.

**--vary** varies only the named streams of a replica; each has the numbers that it has in the full replica. ``data``: only the measured events.
``simulation,background``: only the simulated ones. The record names them.

A run whose background file has no table stops. The record says which table was used, how many events moved and their weight, and how many background events have no positive weight."""
import argparse
import contextlib
import functools
import importlib
import json
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ibu2  # noqa: E402

common, need = ibu2.common, ibu2.need
SCHEMA = "moved-rows/1"
COUNTING = "rule R: numu CC events outside the phase space with a true muon in the reported range are signal"


class Table:
    """moved_rows.py's output, at its pinned sum."""

    def __init__(self, path, digest):
        need(path and digest, "IBU2R_ROWS and IBU2R_ROWS_SHA256 must name the table of the moved rows")
        self.path, self.sha256 = Path(path), common.sha256_file(Path(path))
        need(self.sha256 == digest, f"{path} isn't the table with the sum {digest}")
        with np.load(self.path, allow_pickle=False) as z:
            meta = json.loads(str(z["meta"]))
            need(meta["schema"] == SCHEMA, f"{path} is {meta['schema']}")
            self.targets, self.arrays = meta["targets"], {k: z[k] for k in z.files if k != "meta"}

    def true(self, bkg_sha, n):
        """The true muon of each of the ``n`` rows of a background file, NaN where the row stays background."""
        need(bkg_sha in self.targets, f"no table for the background file {bkg_sha}")
        need(self.targets[bkg_sha]["rows"] == n, f"the background file has {n} rows, its table is for {self.targets[bkg_sha]['rows']}")
        out = np.full((n, 2), np.nan)
        out[self.arrays[f"{bkg_sha}/rows"]] = self.arrays[f"{bkg_sha}/true"]
        return out


class Bins(ibu2.Bins):
    """The bins of every event, with the moved ones among the reconstructed simulated events, behind the file's own rows."""

    def __init__(self, exp):
        super().__init__(exp)
        flat, true = importlib.import_module("s5e_trace").flat_index, exp["tmpl_true"]
        need(len(true) == len(self.background), "the background and its true values don't belong together")
        self.moved = np.flatnonzero(np.isfinite(true).all(1))
        self.stays = np.flatnonzero(~np.isfinite(true).all(1))
        at = flat(true[self.moved].astype(np.float32), [ibu2.SIDE, self.own_edges[1]])      # float32, as every other true value
        need(np.all(at >= 0), "a moved event has no true bin")
        self.moved_own = self.own_of_side[at]
        self.both = np.concatenate([self.both, len(exp["MCreco"]) + np.arange(self.moved.size)])
        self.pair = np.concatenate([self.pair, self.background[self.moved] * self.n_pub + self.pub_of_side[at]])
        self.background = self.background[self.stays]


def given(exp, b, ratio=1.0):
    """The experiment with the moved events behind the simulated ones, and without them in the background."""
    w = np.asarray(exp["tmpl_w"], np.float64)
    return {**exp, "w_reco": np.concatenate([np.asarray(exp["w_reco"], np.float64), w[b.moved] * ratio]), "tmpl_w": w[b.stays]}


def unfold(exp, b, plain=ibu2.unfold):
    ratio = exp.get("tmpl_ratio")
    out, checks, facts = plain(given(exp, b, 1.0 if ratio is None else ratio[b.moved]), b)
    w = np.asarray(exp["tmpl_w"], np.float64)
    low = w <= 0
    facts["moved events"] = {"number": int(b.moved.size), "weight": float(w[b.moved].sum()), "background that stays": float(w[b.stays].sum())}
    facts["background events without a positive weight"] = {"number": int(low.sum()), "weight": float(w[low].sum())}
    if ratio is not None:
        one = plain(given(exp, b), b)
        checks |= {f"ratio 1 for the moved events: {k}": v for k, v in one[1].items()}
        out["xsec_ratio_1"] = one[0]["xsec"]
        facts["moved events"]["mean ratio"] = float(np.average(ratio[b.moved], weights=w[b.moved]))
    return out, checks, facts


@contextlib.contextmanager
def generator_ratios(muon, found):
    """While generator_ratio.py fills in its averages, ask it for the average at each of ``muon``'s bins as well: they are given to it as events without a true
    q3 or W, and without truth weight, so that they change no average."""
    rule = importlib.import_module("generator_ratio")
    fill = rule.fill

    def both(inputs, r):
        gen, m = np.asarray(inputs["MCgen"]), len(muon)
        more = np.full((m, gen.shape[1]), -9999.0, gen.dtype)
        more[:, :2] = muon
        extra = {**inputs, "MCgen": np.concatenate([gen, more]), "pass_truth": np.concatenate([np.asarray(inputs["pass_truth"], bool), np.ones(m, bool)]),
                 "w_truth": np.concatenate([np.asarray(inputs["w_truth"], float), np.zeros(m)])}
        filled, facts = fill(extra, np.concatenate([np.asarray(r, float), np.ones(m)]))
        alone, own = fill(inputs, r)
        need(np.array_equal(alone, filled[:len(gen)]), "the moved events changed the generator's average")
        found.append(filled[len(gen):])
        found.append(facts["no other event in the bin, ratio 1"] - own["no other event in the bin, ratio 1"])
        return alone, own
    rule.fill = both
    try:
        yield
    finally:
        rule.fill = fill


def experiment(table, writer, argv, plain=ibu2.experiment):
    """ibu2.py's experiment, with the true muon of each background event that moves, and for another generator its ratio."""
    pseudo = importlib.import_module("s5n_pseudo")
    path, build, found = Path(ibu2.fv.one_option(argv, "--bkg")), pseudo.build_data, []
    with np.load(path, allow_pickle=True) as z:
        true = table.true(common.sha256_file(path), len(z["bkg_reco"]))
    moved = np.isfinite(true).all(1)

    def with_truth(inputs, bkg):
        need(len(bkg["bkg_reco"]) == len(true), "the writer changed the background's rows")
        inside, out = pseudo.fid_mask(bkg["bkg_reco"], inputs["edges"]), build(inputs, bkg)
        out["tmpl_true"] = true[inside]
        if found:
            ratio = np.ones(len(true))
            ratio[moved] = found[0]
            out["tmpl_ratio"] = ratio[inside]
        return out
    pseudo.build_data = with_truth
    try:
        with generator_ratios(true[moved], found) if writer == "pvl_unfold" else contextlib.nullcontext():
            exp, facts, names = plain(writer, argv)
    finally:
        pseudo.build_data = build
    need("tmpl_true" in exp and ("tmpl_ratio" in exp) == (writer == "pvl_unfold"), "the background's true values got lost on the way")
    return exp, facts if facts is None else {**facts, "moved events without another event in their bin, ratio 1": found[1]}, names


class Vary:
    """paired_replica.py with only the named streams varied, as part_replica.py does it."""

    def __init__(self, paired, streams):
        self.paired, self.part = paired, importlib.import_module("part_replica")
        self.vary = self.part.names(streams)

    def __getattr__(self, name):
        return getattr(self.paired, name)

    def replica(self, exp, b, rows):
        rep, facts = self.paired.replica(exp, b, rows)
        for stream, keys in self.part.KEYS.items():
            if stream not in self.vary:
                rep.update({k: exp[k] for k in keys})
        return rep, {**facts, "varied": self.vary}


@contextlib.contextmanager
def rule_r(table, vary=None):
    """ibu2.py with rule R, for the time of one call."""
    names = ("Bins", "unfold", "experiment", "head", "load")
    old = {n: getattr(ibu2, n) for n in names}

    def head(*a, **k):
        return {**old["head"](*a, **k), "counting": COUNTING, "moved_rows_sha256": table.sha256}

    def load(row, base):
        s = old["load"](row, base)
        return s if vary is None else {**s, "paired": Vary(s["paired"], vary)}
    try:
        for n, new in zip(names, (Bins, unfold, functools.partial(experiment, table), head, load)):
            setattr(ibu2, n, new)
        yield
    finally:
        for n in names:
            setattr(ibu2, n, old[n])


def main(argv):
    ap = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    ap.add_argument("--vary")
    cut = argv.index("--") if "--" in argv else len(argv)
    a, rest = ap.parse_known_args(argv[:cut])
    try:
        need(a.vary is None or rest[:1] == ["replicas"], "--vary is for the replicas")
        table = Table(os.environ.get("IBU2R_ROWS"), os.environ.get("IBU2R_ROWS_SHA256"))
        if a.vary is not None:
            importlib.import_module("part_replica").names(a.vary.split(","))
    except (ibu2.Stop, ValueError, OSError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    with rule_r(table, a.vary and a.vary.split(",")):
        return ibu2.main([*rest, *argv[cut:]])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
