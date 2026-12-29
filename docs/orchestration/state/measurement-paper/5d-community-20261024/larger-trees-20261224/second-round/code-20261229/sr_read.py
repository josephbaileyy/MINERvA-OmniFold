#!/usr/bin/env python3
"""The one read of a job of the second round: rules b1b7b75b, sections 3 and 4, with ADDENDUM-1. It unfolds nothing.

    sr_read.py {test0, methods} --run-dir RUN --test-d RUN_OF_TEST_D --uncertainty FILE --out DIR

Runs after the job has finished. It refuses unless this program is the one that the manifest named before the first product, and every product is
the one that its job listed. It repeats all controls; one that fails, or a run that is missing, leaves no result. DIR gets ``result.json``
(every number) and ``result.txt``; a second read into the same DIR is refused.

METHODS. The reference is today's method without background: test D's nine stored runs, at their pinned sums, and the two new ones at harder
neutrons. A method is ruled out if G is above 1.00 on the common set; if at more protons or at harder neutrons its error grows by more than
10% in any set; or if one of the five truths has a bin without a value. Not ruled out means that it stays in the round, and nothing more.
Whether G is at most 0.90 is said without a rule.

MEASURES: the verdicts and words of the rules. CANNOT AUTHORIZE: a second round of anything, a change of the method, or note text.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parents[7] / "nd-unfolding/loop_tests", HERE.parents[7] / "nd-unfolding/larger_trees"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import lp_rules as R  # noqa: E402
import lt_read as LT  # noqa: E402  (the uncertainties and the spectra's projection, as test D was read)
import sr_design as D  # noqa: E402
import sr_probe as Q  # noqa: E402
import sr_test0 as Z  # noqa: E402

Refused = Q.Refused
SCHEMA = "second-round-read/1"
SPECTRA = ("E_avail,W", "E_avail,q3")
MAX_G, ALSO_SAID, MAX_LOSS = 1.00, 0.90, 1.10
ALONE = ("protons", "neutrons")  # each has its own limit, set by set
JUDGED = (*D.COMMON, "neutrons")


class Products:
    """The files of one job, each at the sum that the job listed."""

    def __init__(self, run: Path, job: str):
        self.run, self.job = run, job
        Q.check_manifest(run)
        log = run / f"log-{job}"
        try:
            done = json.loads((log / "DONE").read_text())
        except (OSError, ValueError):
            raise Refused(f"the {job} job has not finished") from None
        if done.get("controls_pass") is not True or done.get("rules_sha256") != D.RULES_SHA256:
            raise Refused(f"the {job} job's controls did not pass")
        self.tasks = Q.todo(run, job)
        names, self.sums = {str(Q.product_path(run / "runs", t).relative_to(run)) for t in self.tasks}, {}
        for ln in (log / "SHA256SUMS").read_text().splitlines():
            m = re.fullmatch(r"([0-9a-f]{64})  (runs/\S+)", ln)
            if not m or m[2] not in names or m[2] in self.sums:
                raise Refused("the job's list has a line that is not one of its products")
            self.sums[m[2]] = m[1]
        if set(self.sums) != names:
            raise Refused(f"{len(names - set(self.sums))} products are missing from the job's list")
        for t in self.tasks:  # all of them, also those that only a control looks at
            if Q.sha256_path(Q.product_path(run / "runs", t)) != self.sums[str(Q.product_path(run / "runs", t).relative_to(run))]:
                raise Refused(f"{t.tid}: the file is not the one that its job listed")

    def load(self, t) -> dict:
        with np.load(Q.product_path(self.run / "runs", t), allow_pickle=False) as z:
            return {k: z[k] for k in z.files}


def controls(run: Path, job: str, test_d: Path) -> dict:
    c = Q.controls(run, job, test_d)
    bad = [k for k, v in c["controls"].items() if not v["pass"]]
    if bad:
        raise Refused(f"no result: failed controls {', '.join(bad)}")
    return {k: v["checked"] for k, v in c["controls"].items()}


def sigma(cells: dict, spectra: dict, truth: str) -> dict:
    return {"cells": LT.sigma_of(cells, truth), **{s: np.array(spectra[s]["rel_sigma"], float) for s in SPECTRA}}


# ------------------------------------------------------------------------------------------- test 0
def read_test0(P: Products, cells: dict, spectra: dict) -> dict:
    fm, shape = Q.T._fine_map(), LT.s1.fine_shape()
    got, trees, use = {}, {}, {}
    for t in P.tasks:
        p = P.load(t)
        if t.inputs == Z.FIRST:
            got[t] = Q.first_sums(p)
            continue
        got[t] = {k: p[k] for k in Q.FIT_ARRAYS}
        ev = json.loads(str(p["meta"]))["sr"]["evidence"]
        trees[t.tid] = ev["trees"]
        if t.inputs == "five15":
            g = np.array(ev["gain_by_column"])
            use[f"{t.truth}, {t.seed}"] = dict(sorted(((n, float(x)) for n, x in zip(Z.C.FIFTEEN, g[5:] / max(g.sum(), 1e-300))), key=lambda v: -v[1]))
    return {**Z.judge(got, lambda t: sigma(cells, spectra, t), fm, shape, spectra), "trees": trees, "share_of_the_gain": use, "stopped": Q.stopped(P.run), "note": Z.SAID}


# ------------------------------------------------------------------------------------------- the methods
class Errors:
    def __init__(self, P: Products, cells: dict, spectra: dict, test_d: Path):
        self.P, self.cells, self.spectra, self.test_d, self.M16, self.cache = P, cells, spectra, test_d, Q.T._cell_matrix(), {}

    def flat(self, kind: str, truth: str, seed: int) -> tuple[np.ndarray, np.ndarray]:
        key = kind, truth, seed
        if key not in self.cache:
            if kind == "plain" and truth != "neutrons":
                p, _ = Q.stored(truth, seed, self.test_d)
            else:
                p = self.P.load(D.Task(kind, truth, seed))
            self.cache[key] = p["xsec_flat"], p["xtrue_flat"]
        return self.cache[key]

    def sets(self, flat) -> dict:
        h = LT.project(flat)
        return {"cells": self.M16 @ flat, **{s: h[s][np.array(self.spectra[s]["cells"])] for s in SPECTRA}}

    def pair(self, new: str, ref: str, truth: str, seed: int) -> dict:
        (a, true), (b, true_b) = self.flat(new, truth, seed), self.flat(ref, truth, seed)
        if true.tobytes() != true_b.tobytes():
            raise Refused(f"{new} and {ref} have different truths at {truth}, split {seed}")
        return R.errors(self.sets(a), self.sets(b), self.sets(true), sigma(self.cells, self.spectra, truth))

    def table(self, new, ref, truths, seeds=D.SPLITS) -> dict:
        return {s: {t: self.pair(new, ref, t, s) for t in truths} for s in seeds}


def judge(data: dict) -> dict:
    """``data[split][truth]`` from ``lp_rules.errors``, for the five truths."""
    bad = {t: n for t in JUDGED if (n := R.bad_bins(data, [t]))}
    if bad:
        return {"verdict": "ruled out", "why": [f"bins without a value at {', '.join(bad)}"], "bins_without_a_value": bad}
    g, why = R.gain(data, D.COMMON), []
    each = {t: R.gain(data, [t]) for t in JUDGED}
    if g["ratio"] > MAX_G:
        why.append("G is above 1.00")
    for t in ALONE:
        lost = [s for s, x in each[t]["sets"].items() if x > MAX_LOSS]
        if lost:
            why.append(f"at {'more protons' if t == 'protons' else 'harder neutrons'} the error grows by more than 10% in {', '.join(lost)}")
    return {"verdict": "ruled out" if why else "stays in", "why": why, "G": g["ratio"], "at_most_0.90": g["ratio"] <= ALSO_SAID, **g, "each_truth": each,
            "reference_bins_without_a_value": {t: n for t in JUDGED if (n := sum(rows[t][s]["bad_ref"] for rows in data.values() for s in R.SETS))}}


def printed_ratio(data: dict, truths) -> dict | None:
    if R.bad_bins(data, truths) or any(rows[t][s]["ref"] is None for rows in data.values() for t in truths for s in R.SETS):
        return None
    return R.gain(data, truths)


def read_methods(P: Products, cells: dict, spectra: dict, test_d: Path) -> dict:
    e, ran = Errors(P, cells, spectra, test_d), {t.kind for t in P.tasks}
    out = {"case": Q.case_of(P.run), "methods": {}, "printed": {}, "stopped": Q.stopped(P.run)}
    for m in D.CASES[out["case"]]:
        kind = D.METHODS[m]
        if kind not in ran:
            out["methods"][m] = {"verdict": "not run", "why": sorted(out["stopped"].values())}
            continue
        data = e.table(kind, "plain", JUDGED)
        out["methods"][m] = {**judge(data), "errors": {str(s): v for s, v in data.items()}, "starting_simulation": e.pair(kind, "plain", D.NOMINAL, D.SPLITS[0])}
    for x in sorted(ran & set(D.SHUFFLED.values())):
        out["printed"][f"{x}: the fifteen shuffled, against today"] = {t: printed_ratio(e.table(x, "plain", [t]), [t]) for t in ("q3", "gibuu", "protons")}
    if {"m1", "m13"} <= ran:
        d = e.table("m13", "m1", JUDGED)
        out["printed"]["1 + 3 against 1"] = {"common set": printed_ratio(d, D.COMMON), **{t: printed_ratio(d, [t]) for t in JUDGED}}
    rec = Q.columns_record(P.run)
    out["share_of_events_with_twelve_particles"] = rec["events_with_twelve_particles"] / rec["events"]
    return out


# ------------------------------------------------------------------------------------------- the page
def _r(g) -> str:
    if g is None:
        return "no number"
    return f"{g['ratio']:.3f} ({', '.join(f'{s} {x:.3f}' for s, x in g['sets'].items())}" + (f"; splits {', '.join(f'{x:.3f}' for x in g['splits'].values())}" if g.get("splits") else "") + ")"


def text(job: str, v: dict) -> str:
    out = ["Second round of first tests. Simulated truths only, all used before. A ratio is one error over another: below 1 is better.", ""]
    if job == "test0":
        if v["result"] is None:
            return "\n".join([*out, f"TEST 0: NO RESULT ({v['why']})"]) + "\n"
        out.append(f"TEST 0: how much of a change do the detector quantities show? The learner is {'strong enough' if v['learner']['strong'] else 'TOO WEAK for any word but clearly more'}.")
        for k, c in v["compared"].items():
            out.append(f"  {k}: {(c['word'] or 'no word').upper()}, {_r(c)}; {c['for']}" + (f"; it rests on {', '.join(c['rests_on'])}" if c["rests_on"] else ""))
        out += ["  Printed, without a rule:", *(f"    {k}: {_r(c)}" for k, c in v["printed"].items()), f"  {v['note']}"]
    else:
        out.append(f"METHODS, case: {v['case']}. The rules ask for G of at most 1.00, and at most 1.10 in every set at more protons and at harder neutrons.")
        for m, c in v["methods"].items():
            out.append(f"  method {m}: {c['verdict'].upper()}" + (f" ({'; '.join(c['why'])})" if c["why"] else ""))
            if "G" in c:
                out += [f"    G {_r(c)}; at most 0.90: {'yes' if c['at_most_0.90'] else 'no'}", *(f"    {t}: {_r(g)}" for t, g in c["each_truth"].items())]
        out += ["  Printed, without a rule:", *(f"    {k}, {t}: {_r(g)}" for k, x in v["printed"].items() for t, g in x.items()),
                "  \"Stays in\" means that the method stays in the round. Nothing more; the truths have been used before."]
    out += [f"  Not run: {why}" for why in v["stopped"].values()]
    out.append("Uncertainties: 135 MeV for the sixteen cells, version 2's preliminary ones for the two spectra.")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("job", choices=Q.JOBS)
    for name in ("run-dir", "test-d", "uncertainty", "out"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.out.exists():
            raise Refused(f"{a.out} exists: there is one read")
        cells, spectra = LT.read_uncertainty(a.uncertainty), LT.read_spectra_sigma()
        P = Products(a.run_dir, a.job)
        checked = controls(a.run_dir, a.job, a.test_d)
        res = read_test0(P, cells, spectra) if a.job == "test0" else read_methods(P, cells, spectra, a.test_d)
        page = text(a.job, res)
        res = {"schema": SCHEMA, "rules_sha256": D.RULES_SHA256, "addendum_sha256": D.ADDENDUM_SHA256, "job": a.job, **res, "controls_checked": checked, "product_sha256": P.sums}
        a.out.mkdir(parents=True)
        Q.M._write_new(a.out / "result.json", json.dumps(LT.plain(res), indent=1) + "\n")
        Q.M._write_new(a.out / "result.txt", page)
    except (Refused, R.RuleError, Z.TraceError, OSError, KeyError) as e:
        print(f"refusing: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    print(f"read: {a.out}/result.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
