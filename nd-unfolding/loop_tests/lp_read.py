#!/usr/bin/env python3
"""The one read of the four loop tests: sections 1 to 7 of the declaration (``lp_design.DECLARATION_SHA256``). It unfolds nothing.

    lp_read.py --run-dir RUN --uncertainty FILE --out DIR [--lost ID ...]

Runs after all three jobs have finished. It refuses unless both reading programs are the ones the manifest named before the first
product, every product is the one its job listed, and ``--lost`` names exactly the declared runs that have none. It repeats all
controls; a test that a failed control voids has no result, and neither has one that lacks a run its rule needs. DIR gets
``result.json`` (every number) and ``result.txt`` (the verdicts and the ratios); a second read into the same DIR is refused.

A ratio is (error with the change) / (error it is compared with); below 1 is better.
MEASURES: the declared verdicts, "ruled out" or "not ruled out". CANNOT AUTHORIZE: a full test, a change of the method, note text.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import lp_design as D  # noqa: E402
import lp_probe as L  # noqa: E402
import lp_rules as R  # noqa: E402
import lt_read as LT  # noqa: E402  (the uncertainties and the spectra's projection, as the larger-tree test reads them)

Refused, Task = L.Refused, D.Task
SCHEMA = "loop-tests-read/1"
SPECTRA = ("E_avail,W", "E_avail,q3")
ONE, TWO = D.SPLITS


# ------------------------------------------------------------------------------------------- the files
class Products:
    def __init__(self, run: Path, lost=()):
        self.run = run
        now = {n: L.sha256_path(HERE / n) for n in L.READERS}
        if L.read_json(run / "manifest.json").get("readers") != now:
            raise Refused("the reading programs are not the ones in the manifest: ask the director")
        self.no_d = (run / "prep" / "NO-D").exists()
        self.tasks, self.sums = {}, {}
        for job in D.JOBS:
            tasks = L.todo(run, job)
            self.tasks.update({t.tid: t for t in tasks})
            gone = {t.tid for t in tasks if not L.product_path(run / "runs", t).exists()}
            log = run / f"log-{job}"
            if not (log / "DONE").exists() and not (gone and any((log / x).exists() for x in ("STOP", "FAILED", "KILLED"))):
                raise Refused(f"the {job} job has not finished")
            own = {str(L.product_path(run / "runs", t).relative_to(run)) for t in tasks if t.tid not in gone}
            for ln in (log / "SHA256SUMS").read_text().splitlines():
                m = re.fullmatch(r"([0-9a-f]{64})  (runs/\S+)", ln)
                if not m or m[2] not in own or m[2] in self.sums:
                    raise Refused(f"the {job} job's list has a line that is not one of its products")
                self.sums[m[2]] = m[1]
            if not own <= set(self.sums):
                raise Refused(f"the {job} job's list misses a product")
        self.missing = {i for i, t in self.tasks.items() if not L.product_path(run / "runs", t).exists()}
        if self.missing != set(lost):
            raise Refused(f"{len(self.missing)} declared runs have no product; --lost names {len(set(lost))}, not exactly those")
        self.controls = L.controls(run, D.JOBS)["controls"]
        self.M16, self.cache = L.T._cell_matrix(), {}

    def voided(self, test: str) -> list[str]:
        """The controls that void this test. A lost run by itself voids nothing: the rules say what they need."""
        out = []
        for name, c in self.controls.items():
            own = [f for f in c["failed"] if f not in self.missing and (f not in self.tasks or test in D.parts_of(self.tasks[f]))]
            if name == "same-estimator" and self.missing & {t for t in c["failed"]}:
                own = c["failed"]  # without the untraced run nothing shows that the new code is today's estimator
            if own and test in c["voids"]:
                out.append(name)
        return out

    def load(self, kind: str, truth: str, seed: int) -> tuple[dict, dict] | None:
        t = Task(kind, truth, seed)
        if t.tid not in self.tasks or t.tid in self.missing:
            return None
        if t not in self.cache:
            f = L.product_path(self.run / "runs", t)
            raw = f.read_bytes()
            if hashlib.sha256(raw).hexdigest() != self.sums[str(f.relative_to(self.run))]:
                raise Refused(f"{t.tid}: the file is not the one its job listed")
            with np.load(io.BytesIO(raw), allow_pickle=False) as z:
                keep = {k: z[k] for k in z.files if k in ("xsec_flat", "xtrue_flat", "xs_k5", "xs_k10", "wt_det", "wt_miss", "completeness",
                                                         "flux", "data_pot", "n_nucleons", "cell_of_fine")}
                self.cache[t] = keep, json.loads(str(z["meta"]))
        return self.cache[t]


class Errors:
    """The errors of one run against another at one truth and split, in the three sets."""

    def __init__(self, products: Products, cells: dict, spectra: dict):
        self.P, self.cells, self.spectra = products, cells, spectra

    def sets(self, flat) -> dict:
        h = LT.project(flat)
        return {"cells": self.P.M16 @ flat, **{s: h[s][np.array(self.spectra[s]["cells"])] for s in SPECTRA}}

    def sigma(self, truth: str) -> dict:
        return {"cells": LT.sigma_of(self.cells, truth), **{s: np.array(self.spectra[s]["rel_sigma"], float) for s in SPECTRA}}

    def value(self, kinds, truth, seed, key="xsec_flat"):
        """The unfolded cross section on the fine grid, or the mean of several kinds'; None if a run is lost."""
        got = [self.P.load(k, truth, seed) for k in ([kinds] if isinstance(kinds, str) else kinds)]
        return None if None in got else np.mean([p[key] for p, _ in got], axis=0)

    def pair(self, new, ref, truth, seed, key="xsec_flat") -> dict | None:
        a, b = self.value(new, truth, seed, key), self.value(ref, truth, seed)
        if a is None or b is None:
            return None
        base = self.P.load(ref, truth, seed)[0]
        return R.errors(self.sets(a), self.sets(b), self.sets(base["xtrue_flat"]), self.sigma(truth))

    def table(self, new, ref, truths, splits, key="xsec_flat") -> dict:
        return {s: {t: self.pair(new, ref, t, s, key) for t in truths} for s in splits}

    def percent(self, kinds, truth, seed, key="xsec_flat") -> float | None:
        """As earlier studies print it: the rms over the sixteen cells of (unfolded - true) / starting simulation. The start is
        today's own, also for the average."""
        a, base = self.value(kinds, truth, seed, key), self.P.load(kinds if isinstance(kinds, str) else kinds[0], truth, seed)
        if a is None or base is None:
            return None
        p = base[0]
        return R.rms((self.P.M16 @ (a - p["xtrue_flat"])) / L.MA.to_cells(p, p["wt_det"] + p["wt_miss"]))


STARTS = ("today", "startG", "startW")


# ------------------------------------------------------------------------------------------- the four tests
def ratios(e: Errors, new, ref, truths, splits, key="xsec_flat") -> dict:
    """Printed, without a rule: each truth's ratio, with the lower limit of 0.2; None where a run is lost or a bin has no value."""
    out = {}
    for t in truths:
        d = e.table(new, ref, [t], splits, key)
        ok = not R.missing(d, [t], len(splits)) and not R.bad_bins(d, [t]) and all(x[t][s]["ref"] is not None for x in d.values() for s in R.SETS)
        out[t] = R.gain(d, [t]) if ok else None
    return out


def errors_of(e: Errors, new, truths, splits, key="xsec_flat", ref=None) -> dict:
    """The errors themselves, in units of the uncertainty, and in percent of the starting simulation."""
    ref = ref or (new if isinstance(new, str) else new[0])
    return {str(s): {t: None if (x := e.pair(new, ref, t, s, key)) is None else
                     {**{k: {n: v[n] for n in ("new", "bad_new")} for k, v in x.items()}, "percent_of_start": e.percent(new, t, s, key)}
                     for t in truths} for s in splits}


def test_a(e: Errors) -> dict:
    J = D.JUDGED["A"]
    out = R.judge_a(e.table(STARTS, "today", J, D.SPLITS))
    return {**out, "printed": {"errors": {"average": errors_of(e, STARTS, J, D.SPLITS), "today": errors_of(e, "today", J, D.SPLITS)},
                               "each start alone": {k: ratios(e, k, "today", J, D.SPLITS) for k in STARTS[1:]},
                               "starting simulation": {n: errors_of(e, k, [D.NOMINAL], [ONE]) for n, k in (("average", STARTS), ("today", "today"))}}}


def test_c(e: Errors) -> dict:
    J = D.JUDGED["C"]
    out = R.judge_c({k: e.table("cont", "today", J, D.SPLITS, f"xs_k{k}") for k in (5, 10)})
    return {**out, "printed": {"errors": {"today": errors_of(e, "today", J, D.SPLITS),
                                          **{f"continued, {k}": errors_of(e, "cont", J, D.SPLITS, f"xs_k{k}") for k in (5, 10)}},
                               "starting simulation": {"today": errors_of(e, "today", [D.NOMINAL], [ONE]),
                                                       **{f"continued, {k}": errors_of(e, "cont", [D.NOMINAL], [ONE], f"xs_k{k}") for k in (5, 10)}}}}


def test_d(e: Errors) -> dict:
    J = D.JUDGED["D"]
    out = R.judge_d(e.table("clusters", "plain", J, D.SPLITS))
    undefined = {k: (x[1]["lp"]["undefined_extra"] if (x := e.P.load(k, "gibuu", ONE)) else None) for k in ("clusters", "truecols")}
    return {**out, "printed": {
        "errors": {k: errors_of(e, k, J, D.SPLITS) for k in ("plain", "clusters")},
        "shuffled": {**ratios(e, "shuffled", "plain", ("q3", "gibuu"), [ONE]), **ratios(e, "shuffled", "plain", ("protons",), D.SPLITS)},
        "true q3 and W, with today's trees": ratios(e, "truecols", "plain", ("q3", "gibuu"), [ONE]),
        "starting simulation": {k: errors_of(e, k, [D.NOMINAL], [ONE]) for k in ("plain", "clusters")},
        "detected events with undefined extra values": undefined}}


def test_n(e: Errors) -> dict:
    J = D.JUDGED["N"]
    names = {n: [k for k, v in D.KINDS.items() if D.KINDS[k]["net"] and D.rate_of(k) == n] for n in ("net1", "net2", "netR")}
    asked = {n: [k for k in ks if any(t.kind == k for t in e.P.tasks.values())] for n, ks in names.items()}

    def rows(kinds):
        return {t: [None if (a := e.pair(k, "opL", t, ONE)) is None or (b := e.pair(k, "opS", t, ONE)) is None else {"large": a, "small": b}
                    for k in kinds] for t in J}
    out = R.judge_n({n: rows(ks) for n, ks in asked.items()})
    losses = {k: x[1]["lp"]["evidence"]["models"][0] for ks in asked.values() for k in ks for t in J if (x := e.P.load(k, t, ONE))}
    keep = ("n_epochs", "best_epoch", "train_loss", "validation_loss", "seconds")
    trees = ("opS", "opL", "opR", "opC")
    share = {t: {s: (x[s]["ref"] / y[s]["ref"]) ** 2 if y[s]["ref"] else None for s in R.SETS}
             for t in J if (x := e.pair("opS", "opS", t, ONE)) and (y := e.pair("today", "today", t, ONE))}
    return {**out, "seeds": {n: len(k) for n, k in asked.items()}, "printed": {
        "errors": {k: errors_of(e, k, J, [ONE]) for k in (*trees, *(k for ks in asked.values() for k in ks))},
        "error of the last fit squared, over today's squared": share,
        "training": {k: {n: m.get(n) for n in keep} for k, m in losses.items()},
        "starting simulation": {k: errors_of(e, k, [D.NOMINAL], [ONE]) for k in (*trees, "net2s1")}}}


TESTS = {"N": (test_n, "network in the last fit"), "A": (test_a, "average of three starting simulations"),
         "D": (test_d, "cluster summaries in the first fit"), "C": (test_c, "continued last fit")}


def read(run: Path, cells: dict, spectra: dict, lost=()) -> dict:
    P = Products(run, lost)
    e, out = Errors(P, cells, spectra), {}
    for name, (test, what) in TESTS.items():
        void = P.voided(name)
        if name == "D" and P.no_d:
            out[name] = {"verdict": R.NONE, "why": "the cluster file has other events (control 3): the test didn't run"}
        elif void:  # no number of a voided test is shown
            out[name] = {"verdict": R.NONE, "why": f"failed controls: {', '.join(void)}"}
        else:
            out[name] = test(e)
        out[name]["what"] = what
    return {"schema": SCHEMA, "declaration_sha256": D.DECLARATION_SHA256, "tests": out, "lost": sorted(P.missing), "products": len(P.sums),
            "controls": {k: {n: c[n] for n in ("pass", "checked", "largest_deviation", "failed")} for k, c in P.controls.items()},
            "product_sha256": P.sums, "sigma_sha256": {"cells": LT.UNCERTAINTY_SHA256, "spectra": LT.SPECTRA_SHA256}}


# ------------------------------------------------------------------------------------------- the page
def _r(g) -> str:
    if g is None:
        return "no number"
    sets = ", ".join(f"{s} {x:.2f}" for s, x in g["sets"].items())
    splits = "; splits " + ", ".join(f"{x:.2f}" for x in g["splits"].values()) if len(g.get("splits", {})) > 1 else ""
    worse = f"; more than 5% worse in {', '.join(g['worse_sets'])}" if g.get("worse_sets") else ""
    return f"{g['ratio']:.2f} ({sets}{splits}{worse})"


def _gain_lines(v: dict) -> list[str]:
    return [] if "ratio" not in v else [f"  all judged truths: {_r(v)}", *(f"  {t}: {_r(g)}" for t, g in v["each_truth"].items())]


def text(res: dict) -> str:
    out = ["Four first tests of changes to the unfolding loop. Each can only rule its change out.",
           "A ratio is the error with the change over the error it is compared with: below 1 is better. The rules ask for 0.90 or",
           "less in A, C and D, and for less than 0.50 in N.", ""]
    for name, v in res["tests"].items():
        out.append(f"{name}, {v['what']}: {v['verdict'].upper()}" + (f" ({v['why']})" if v.get("why") else ""))
        if name == "C" and "after" in v:
            for k, x in v["after"].items():
                out += [f"  after {k} iterations: {x['verdict']} ({x['why']})", *("  " + ln for ln in _gain_lines(x))]
        elif name == "N" and "variants" in v:
            for n, x in v["variants"].items():
                out.append(f"  {n}: {x['verdict']}" + (f" ({x['why']})" if x.get("why") else ""))
                for t, r in x.get("ratios", {}).items():
                    out.append(f"    {t}: {r['large']['ratio']:.2f} of the larger trees' error (worst seed {r['large']['largest']:.2f}; with the "
                               f"limit of 0.2: {x['with_floor'][t]:.2f}), {r['small']['ratio']:.2f} of the small trees'")
                if x.get("more_than_small_trees_at_gibuu"):
                    out.append("    at GiBUU it leaves more than small trees")
        else:
            out += _gain_lines(v)
        if name == "D" and "printed" in v:
            for part in ("shuffled", "true q3 and W, with today's trees"):
                out += [f"  {part}, {t}: {_r(g)}" for t, g in v["printed"][part].items()]
        out += [f"  Note: {n}" for n in v.get("notes", [])] + [""]
    bad = [k for k, c in res["controls"].items() if not c["pass"]]
    out.append(f"{res['products']} products; lost runs: {len(res['lost'])}; controls that failed: {', '.join(bad) or 'none'}.")
    out.append("Uncertainties: 135 MeV for the sixteen cells, version 2's preliminary ones for the two spectra. Simulated truths only.")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    for name in ("run-dir", "uncertainty", "out"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    ap.add_argument("--lost", nargs="*", default=[])
    a = ap.parse_args(argv)
    try:
        if a.out.exists():
            raise Refused(f"{a.out} exists: there is one read")
        res = read(a.run_dir, LT.read_uncertainty(a.uncertainty), LT.read_spectra_sigma(), a.lost)
        page = text(res)
        a.out.mkdir(parents=True)
        L.M._write_new(a.out / "result.json", json.dumps(LT.plain(res), indent=1) + "\n")
        L.M._write_new(a.out / "result.txt", page)
    except (Refused, R.RuleError, OSError, KeyError) as e:
        print(f"refusing: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(f"read: {a.out}/result.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
