#!/usr/bin/env python3
"""The read of the larger-tree test: section 4 of the declaration, section 5, the hadronic spectra; after a pass also the
rounding repeats. It runs no unfolding.

    lt_read.py grade    --run-dir RUN --uncertainty FILE --stability C1=SHA C3P=SHA C4=SHA --out grade.json
                        [--lost ID ...]
    lt_read.py section5 --run-dir RUN --grade grade.json --grade-sha256 SHA --out section5.json
    lt_read.py spectra  --run-dir RUN --grade grade.json --grade-sha256 SHA --section5 section5.json
                        --section5-sha256 SHA --out spectra.json
    lt_read.py rounding --run-dir RUN --grade grade.json --grade-sha256 SHA --uncertainty FILE --out rounding.json
                        [--lost ID ...]

Declaration: ``lt_probe.DECLARATION_SHA256``. ``grade`` may run only after the dry job and main A have finished and after the
stability grades of C1, C3' and C4 are written and logged: each SHA is the commit or the sha256 of that record, or of the
record that the candidate stopped earlier. Both reading programs refuse if they are not the
ones the manifest named before the first product. ``--lost`` names every declared run that has no product; an unnamed one
refuses. ``section5`` needs the sha256 of the finished grade, so the grade is fixed first. ``spectra``
needs both, prints the errors in the hadronic spectra (section 4, no rule) and changes nothing. The annex comes last and
has its own reader, ``lt_read_annex.py``. ``rounding`` is a later read of main B, which runs only after a pass; it changes no grade.

For a truth, a split and each of the sixteen cells (all from the same split):
  true   the fake-data half's own cross section (``xtrue_flat``)
  start  the unfolded half's cross section before any reweighting; the completeness of each half cancels its own fluctuation, so
         at truth = starting simulation it equals ``true`` exactly
  bias   (unfolded - true) / start;   z = |unfolded / true - 1| / sigma, sigma the 135 MeV total uncertainty with the
         detector-response term, without the truth's own generator for GiBUU and NuWro
``rms`` is over the cells. The pooled bias is the root mean square of the four development truths' rms.

A refusal (exit 2) writes nothing and prints one line without a result.
MEASURES: the declared grade. CANNOT AUTHORIZE: a change of the method, step 2, or any note text.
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
import lt_probe as L  # noqa: E402
import s5p_stage1_inspect as s1  # noqa: E402  (the fine grid: its edges and volumes)

Refused = L.Refused
SCHEMA = L.GRADE_SCHEMA
UNCERTAINTY_SHA256 = "5f542830561731b567f2b97d78e5e9677a9802a35ef9c21855828bf184e6f3d6"
SIGMA_KEY = "relative_sigma_plus_C_resp + C_PL5D"
SIGMA_ROW = {"gibuu": "minus_gibuu", "nuwro": "minus_nuwro"}  # every other truth: C_total
STABILITY = ("C1", "C3P", "C4")  # the candidates whose stability records must exist before the read
CELLS = [f"R{c:02d}" for c in range(16)]
# ------------------------------------------------------------------------------------------- section 4's rules
MIN_GAIN = 0.25
MAX_RMS_RISE = 0.005  # half a percentage point
MAX_RMS_NOMINAL = 0.005
MAX_Z_RISE = 0.3
SAME_GAIN = 0.05  # both pass and their gains differ by no more: L5
CANDIDATES = ("L5", "L10")
RESULTS = ("S5", "S10", "L5", "L10")
STOP = "On four new shape changes, larger trees did not lower the bias by the 25% we asked for."
CHOSEN = ("Two of the six shapes, prod_pt_eavail and prod_pz_w, were chosen because larger trees should help there, so the "
          "gain could be larger here than at other shapes. Number of these two among the four development truths: {n}.")
SIGMA_NOTE = "The uncertainties are the 135 MeV ones."
# ------------------------------------------------------------------------------------------- the hadronic spectra, no rule
SPECTRA = HERE / "spectra_sigma.json"  # tier3-design's file: version 2's relative total uncertainty, without central values
SPECTRA_SHA256 = "8e342eaf3c55ab8ada46a752564a2f229f848b963e4a81ff958fb5390a89fd9e"
SPECTRA_AXES = {"E_avail": "eavail", "q3": "q3", "W": "W"}  # its names -> the fine grid's
SPECTRA_RESULTS = ("S5", "L5", "L10")
SPECTRA_NOTE = ("No rule rests on these numbers. The uncertainties are version 2's at 139.57 MeV, preliminary until it is "
                "released. With 96 bins and eight truths, some bins look better or worse by chance.")
MIN_LOWERED = 0.25  # section 5: larger trees must lower the known tilt's remaining rms by a quarter


def rms(x) -> float:
    return float(np.sqrt(np.mean(np.asarray(x, float) ** 2)))


def pooled(v: dict, dev, result: str) -> float:
    return rms([v[t]["rms"][result] for t in dev])


def values(true, start, unfolded: dict, sigma) -> dict:
    """One truth and split: bias, its rms and z for each result."""
    true, start, sigma = (np.asarray(x, float) for x in (true, start, sigma))
    if not (np.all(true > 0) and np.all(start > 0) and np.all(sigma > 0)):
        raise Refused("a cell's true or starting cross section, or its uncertainty, is not positive")
    b = {k: (np.asarray(x, float) - true) / start for k, x in unfolded.items()}
    z = {k: np.abs(np.asarray(x, float) / true - 1) / sigma for k, x in unfolded.items()}
    if not all(np.all(np.isfinite(x)) for x in (*b.values(), *z.values())):
        raise Refused("a bias is not finite")
    return {"bias": b, "z": z, "rms": {k: rms(x) for k, x in b.items()}, "size": rms(true / start - 1)}


def judge(v: dict, dev) -> dict:
    """Section 4 on the eight judged pairs: ``v`` maps each truth to ``values``; ``dev`` are D1 to D4's names."""
    ref, out = pooled(v, dev, "S5"), {}
    for c in CANDIDATES:
        gain = 1 - pooled(v, dev, c) / ref
        rise = {t: x["rms"][c] - x["rms"]["S5"] for t, x in v.items()}
        z_rise = {t: float(np.max(x["z"][c] - x["z"]["S5"])) for t, x in v.items()}
        harm = [f"{t}: the rms bias grows by more than 0.5 points" for t in v if not rise[t] <= MAX_RMS_RISE]
        if not v[L.NOMINAL]["rms"][c] <= MAX_RMS_NOMINAL:
            harm.append("the rms bias at the starting simulation is above 0.5%")
        harm += [f"{t}: bias over uncertainty rises by more than 0.3 in a cell" for t in v if not z_rise[t] <= MAX_Z_RISE]
        out[c] = {"gain": gain, "better": bool(gain >= MIN_GAIN), "harm": harm, "passes": bool(gain >= MIN_GAIN and not harm),
                  "rms_rise": rise, "largest_z_rise": z_rise}
    a, b = (out[c] for c in CANDIDATES)
    if a["passes"] and b["passes"]:
        pick = "L5" if abs(a["gain"] - b["gain"]) <= SAME_GAIN or a["gain"] > b["gain"] else "L10"
    else:
        pick = next((c for c in CANDIDATES if out[c]["passes"]), None)
    text = f"{pick} goes to step 2, under its own declaration."
    if pick is None:
        text = "The larger-tree line stops. The average of several starting simulations is next, under its own declaration."
        if not (a["better"] or b["better"]):
            text += " " + STOP
        else:
            text += " A candidate had the gain we asked for but did harm."
    return {"candidates": out, "goes_on": pick, "outcome": text}


def extras(v: dict, dev) -> dict:
    """Printed without a rule."""
    def gain(new, old, truths):
        return 1 - pooled(v, truths, new) / pooled(v, truths, old)
    return {"gain_at_each": {t: {c: gain(c, "S5", [t]) for c in CANDIDATES} for t in dev},
            "gain_without": {t: {c: gain(c, "S5", [x for x in dev if x != t]) for c in CANDIDATES} for t in dev},
            "gain_L10_over_S10": gain("L10", "S10", dev), "gain_S10_over_S5": gain("S10", "S5", dev)}


def spreads(rows: dict) -> dict:
    """``rows``: a split or shift -> ``values``. The mean and sample standard deviation of the rms bias and of L5's and
    L10's gain, and each cell's largest standard deviation of z."""
    out = {"n": len(rows), "rms": {k: [x["rms"][k] for x in rows.values()] for k in RESULTS}}
    out["gain"] = {c: [1 - x["rms"][c] / x["rms"]["S5"] for x in rows.values()] for c in CANDIDATES}
    out["labels"] = list(rows)
    if len(rows) > 1:
        out["rms_mean_sd"] = {k: [float(np.mean(x)), float(np.std(x, ddof=1))] for k, x in out["rms"].items()}
        out["gain_mean_sd"] = {k: [float(np.mean(x)), float(np.std(x, ddof=1))] for k, x in out["gain"].items()}
        out["largest_cell_sd_of_z"] = {k: float(np.max(np.std([x["z"][k] for x in rows.values()], axis=0, ddof=1)))
                                       for k in RESULTS}
    return out


# ------------------------------------------------------------------------------------------- the files
def read_uncertainty(path: Path) -> dict[str, np.ndarray]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != UNCERTAINTY_SHA256:
        raise Refused(f"the uncertainty file is not the pinned one: {path}")
    return sigma_rows(json.loads(raw))


def sigma_rows(d: dict) -> dict[str, np.ndarray]:
    if d["cells"] != CELLS:
        raise Refused("the uncertainty file's cells are not R00 to R15")
    out = {k: np.array(d[SIGMA_KEY][k], float) for k in ("C_total", *SIGMA_ROW.values())}
    if any(x.shape != (16,) or not np.all(np.isfinite(x)) or not np.all(x > 0) for x in out.values()):
        raise Refused("the uncertainties are not sixteen positive numbers")
    return out


def check_finished(run: Path, dev: dict, lost: set, jobs) -> None:
    """Every job has its DONE. Only a job with a named lost run may have ended without one, and then says so: STOP or
    FAILED from the job script, or KILLED, written by hand from Slurm's record when the job was killed from outside."""
    for job in jobs:
        tasks = L.tasks_of(job, dev)
        log = run / f"log-{job}"
        if lost & {t.tid for t in tasks}:
            if not any((log / x).exists() for x in ("STOP", "FAILED", "KILLED")):
                raise Refused(f"the {job} job has lost runs but no STOP, FAILED or KILLED: it may still be running")
            continue
        try:
            done = L.read_json(log / "DONE")
        except (OSError, Refused):
            raise Refused(f"the {job} job has no DONE") from None
        want = {"job": job, "tasks": len(tasks), "ended": len(tasks), "declaration_sha256": L.DECLARATION_SHA256}
        if {k: done.get(k) for k in want} != want:
            raise Refused(f"the {job} job's DONE is not a finished job's")


def check_readers(run: Path) -> None:
    now = {n: L.sha256_path(HERE / n) for n in L.READERS}
    if L.read_json(run / "manifest.json").get("readers") != now:
        raise Refused("the reading programs are not the ones in the manifest: ask the director")


class Products:
    """The finished products of ``jobs``, each opened from the bytes that carry its listed sha256."""

    def __init__(self, run: Path, lost=(), jobs=L.FIRST):
        check_readers(run)
        self.run, self.des = run, L.design()
        self.tasks = L.all_tasks(self.des["dev"], jobs)
        missing = {t.tid for t in self.tasks if not L.product_path(run / "runs", t).exists()}
        if missing != set(lost):
            raise Refused(f"{len(missing)} declared runs have no product; --lost names {len(set(lost))}, not exactly those")
        check_finished(run, self.des["dev"], missing, jobs)
        self.sums = L.listed(run, self.des["dev"], jobs)
        if len(self.sums) != len(self.tasks) - len(missing):
            raise Refused("the jobs' lists do not name exactly the products that exist")
        self.missing, self.M16 = missing, L.T._cell_matrix()
        self.voids = L.controls(run, jobs)

    def voided(self, part: str) -> list[str]:
        return sorted(k for k, c in self.voids["controls"].items() if part in c["voids"])

    def load(self, t: L.Task) -> dict | None:
        if t.tid in self.missing:
            return None
        f = L.product_path(self.run / "runs", t)
        raw = f.read_bytes()
        if hashlib.sha256(raw).hexdigest() != self.sums.get(str(f.relative_to(self.run))):
            raise Refused(f"{t.tid}: the file is not the one its job listed")
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            return {k: z[k] for k in z.files if k != "meta"}

    def pair(self, truth: str, seed: int, shift: int, sigma) -> dict | None:
        """``values`` of one pair, or None if a run of it is lost."""
        s, big = (self.load(L.Task("B0", x, truth, seed, shift)) for x in ("S", "L"))
        if s is None or big is None:
            return None
        unf = {f"{n}{k}": self.M16 @ p[f"xs_k{k}"] for n, p in (("S", s), ("L", big)) for k in (5, 10)}
        return values(self.M16 @ s["xtrue_flat"], L.MA.to_cells(s, s["wt_det"] + s["wt_miss"]), unf, sigma)


def plain(x):
    """For JSON: arrays as lists."""
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    return x.tolist() if isinstance(x, (np.ndarray, np.generic)) else x


def sigma_of(sigma: dict, t: str):
    return sigma[SIGMA_ROW.get(t, "C_total")]


def grade(run: Path, sigma: dict, stability: dict, lost=()) -> dict:
    if (run / "log-mainB").exists():
        raise Refused("the rounding repeats have started before the grade: ask the director")
    P = Products(run, lost)
    dev = P.des["dev"]
    names = [*dev.values(), *L.USED, L.NOMINAL]
    out = {"schema": SCHEMA, "declaration_sha256": L.DECLARATION_SHA256, "stability_records": stability,
           "development": dev, "lost": sorted(P.missing), "code_sha256": {**L.code_digests(), "lt_read.py": L.sha256_path(Path(__file__).resolve())},
           "uncertainty_sha256": UNCERTAINTY_SHA256, "product_sha256": P.sums,
           "voids": {k: P.voided(k) for k in ("grade", "section 5", "annex")}}
    judged = [L.Task("B0", x, t, L.PRIMARY).tid for t in names for x in L.TREES]
    if out["voids"]["grade"]:  # a missing judged or untraced run is a failed "product"
        gone = sorted(P.missing & {*judged, *(t.tid for t in P.tasks if t.arm == "B0u")})
        why = f"controls failed: {out['voids']['grade']}" + (f"; missing: {gone}" if gone else "")
        return {**out, "graded": False, "goes_on": None, "outcome": f"No grade: {why}. Ask the director."}
    v = {t: P.pair(t, L.PRIMARY, 0, sigma_of(sigma, t)) for t in names}
    shapes = P.des["shapes"]
    chosen = sum(shapes[t]["kind"] == "product" for t in dev.values())
    splits = {}
    for t in (dev["D1"], "gibuu"):
        rows = {L.PRIMARY: v[t], **{s: P.pair(t, s, 0, sigma_of(sigma, t)) for s in L.SPLITS}}
        splits[t] = spreads({k: x for k, x in rows.items() if x is not None})
    target = P.des["record"]["target_size"]
    return {**out, "graded": True, **judge(v, list(dev.values())), "no_rule": extras(v, list(dev.values())), "splits": splits,
            "sizes": {t: {"measured_before": shapes[t]["size"], "of_intended": shapes[t]["size"] / target} for t in dev.values()},
            "values": v, "notes": [CHOSEN.format(n=chosen), SIGMA_NOTE]}


def rounding(run: Path, graded: dict, sigma: dict, grade_sha256: str, lost=()) -> dict:
    """Main B: the spread over the eight shifts at D1 and GiBUU. Only after a pass, on the graded products, and with the logged
    grade as the one the job started from. If one of its controls fails, the record says so and holds no number."""
    if not graded.get("goes_on"):
        raise Refused("no candidate goes on: the rounding repeats are not read")
    if L.sha256_path(run / "grade.json") != grade_sha256:
        raise Refused("main B did not start from the logged grade")
    P = Products(run, [*graded["lost"], *lost], L.JOBS)
    if L.listed(run, P.des["dev"]) != graded["product_sha256"]:
        raise Refused("the products are not the graded ones")
    head = {"schema": SCHEMA, "declaration_sha256": L.DECLARATION_SHA256, "grade_sha256": grade_sha256, "goes_on": graded["goes_on"],
            "uncertainty_sha256": UNCERTAINTY_SHA256, "product_sha256": P.sums, "lost": sorted(set(P.missing) - set(graded["lost"])),
            "void": sorted({*P.voided("main B"), *P.voided("grade")})}
    if head["void"]:
        return head
    out = {}
    for t in (P.des["dev"]["D1"], "gibuu"):
        rows = {j: P.pair(t, L.PRIMARY, j, sigma_of(sigma, t)) for j in L.SHIFTS}
        out[t] = spreads({k: x for k, x in rows.items() if x is not None})
    return {**head, "rounding": out}


def tilt_rule(small: float, large: float) -> dict:
    lowered = 1 - large / small
    return {"lowered_by": lowered, "route_c_dies": bool(lowered < MIN_LOWERED)}


def section5(run: Path, graded: dict, grade_sha256: str = "") -> dict:
    """True weights for all events: what the last fit alone leaves, rms of unfolded / true - 1. If a control voids this
    part, the record says so and holds no number."""
    P = Products(run, graded["lost"])
    if P.sums != graded["product_sha256"]:
        raise Refused("the products are not the graded ones")
    head = {"schema": SCHEMA, "declaration_sha256": L.DECLARATION_SHA256, "grade_sha256": grade_sha256,
            "void": P.voided("section 5")}
    if head["void"]:
        return head
    left = {}
    for t in ("q3", "gibuu"):
        left[t] = {}
        for x in L.TREES:
            p = P.load(L.Task("OP", x, t, L.PRIMARY))
            left[t][x] = rms(P.M16 @ p["xsec_flat"] / (P.M16 @ p["xtrue_flat"]) - 1)
    return {**head, "remaining_rms": left, **tilt_rule(left["q3"]["S"], left["q3"]["L"])}


def read_spectra_sigma(path: Path = SPECTRA) -> dict:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SPECTRA_SHA256:
        raise Refused(f"the spectra's uncertainty file is not the pinned one: {path}")
    d = json.loads(raw)
    if d["edges"] != {k: s1.FINE[a] for k, a in SPECTRA_AXES.items()}:
        raise Refused("the spectra's bins are not the fine grid's")
    return d["spectra"]


def project(flat) -> dict[str, np.ndarray]:
    """A cross section per unit volume on the fine grid -> its bin sums in the five spectra, E_avail first."""
    h = (np.asarray(flat, float) * s1.fine_volume()).reshape(s1.fine_shape()).sum((0, 1))
    return {"E_avail": h.sum((1, 2)), "q3": h.sum((0, 2)), "W": h.sum((0, 1)), "E_avail,W": h.sum(1).ravel(),
            "E_avail,q3": h.sum(2).ravel()}


def summary(error, sigma, labels) -> dict:
    z = np.abs(error) / sigma
    i = int(np.argmax(z))
    return {"bins": len(z), "rms": rms(error), "largest_in_sigma": float(z[i]), "largest_bin": labels[i],
            "beyond_1": int(np.sum(z > 1)), "beyond_2": int(np.sum(z > 2))}


def spectra_errors(sets: dict, pairs: list) -> dict:
    """``pairs``: (unfolded, true) of one truth, each from ``project``, one per split; the error is averaged over them."""
    out = {}
    for name, v in sets.items():
        cells, sigma, labels = np.array(v["cells"]), np.array(v["rel_sigma"], float), v["labels"]
        u, t = (np.array([p[i][name][cells] for p in pairs]) for i in (0, 1))
        few = np.isin(cells, v["hatched_cells"])
        good = np.all((u > 0) & (t > 0), 0)
        out[name] = {}
        if not good.all():
            out[name]["not_positive"] = [{"bin": x, "few_events": bool(f)} for x, f, g in zip(labels, few, good) if not g]
        for part, use in (("all_bins", np.full(len(few), True)), ("without_bins_of_few_events", ~few)):
            if part != "all_bins" and not few.any():
                continue
            if not good[use].all():
                out[name][part] = "a bin is not positive: no numbers"
                continue
            uu, tt, names = u[:, use], t[:, use], [x for x, k in zip(labels, use) if k]
            out[name][part] = {way: {**summary(e, sigma[use], names), "error": e}
                               for way, e in (("by_truth", np.mean(uu / tt - 1, 0)), ("by_unfolded", np.mean(1 - tt / uu, 0)))}
    return out


def spectra(run: Path, graded: dict, grade_sha256: str = "", section5_sha256: str = "") -> dict:
    """The errors of S5, L5 and L10 at the eight truths; at D1 and GiBUU also averaged over the splits that exist. If a
    control voids the grade, the record says so and holds no number."""
    P, sets = Products(run, graded["lost"]), read_spectra_sigma()
    if P.sums != graded["product_sha256"]:
        raise Refused("the products are not the graded ones")
    head = {"schema": SCHEMA, "declaration_sha256": L.DECLARATION_SHA256, "grade_sha256": grade_sha256,
            "section5_sha256": section5_sha256, "sigma_sha256": SPECTRA_SHA256, "void": P.voided("grade"), "note": SPECTRA_NOTE}
    if head["void"]:
        return head

    def pairs(truth, seeds):
        """result -> its (unfolded, true) at every split whose two runs exist."""
        out = {r: [] for r in SPECTRA_RESULTS}
        for s in seeds:
            got = {x: P.load(L.Task("B0", x, truth, s)) for x in L.TREES}
            if None not in got.values():
                for r in out:
                    p = got[r[0]]
                    out[r].append((project(p[f"xs_k{r[1:]}"]), project(p["xtrue_flat"])))
        return out
    dev = P.des["dev"]
    judged = {t: pairs(t, [L.PRIMARY]) for t in (*dev.values(), *L.USED, L.NOMINAL)}
    more = {t: pairs(t, [L.PRIMARY, *L.SPLITS]) for t in (dev["D1"], "gibuu")}
    return {**head, "judged_split": {t: {r: spectra_errors(sets, x) for r, x in v.items()} for t, v in judged.items()},
            "mean_of_splits": {t: {"splits": len(v["S5"]), **{r: spectra_errors(sets, x) for r, x in v.items()}} for t, v in more.items()}}


def check_order(path: Path, sha: str, grade_sha: str, what: str) -> None:
    """The part that is read before this one: its bytes, and that it rests on the same grade."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha or json.loads(raw).get("grade_sha256") != grade_sha:
        raise Refused(f"{what} is read first, on the same grade")


def read_graded(path: Path, sha: str) -> dict:
    """The finished grade, which section 5 and the annex need first."""
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise Refused("the grade is not the one with this sha256")
    d = json.loads(raw)
    if d.get("schema") != SCHEMA or "graded" not in d or d.get("declaration_sha256") != L.DECLARATION_SHA256:
        raise Refused("not this study's grade")
    return d


def put(out: Path, res: dict, line: str) -> None:
    text = json.dumps(plain(res), indent=1, allow_nan=False) + "\n"
    L.M._write_new(out, text)
    print(f"{out}\n{hashlib.sha256(text.encode()).hexdigest()}\n{line}")


def _main(argv) -> int:
    ap = argparse.ArgumentParser(description="The read of the larger-tree test.", allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g, c, s, o = (sub.add_parser(x, allow_abbrev=False) for x in ("grade", "section5", "spectra", "rounding"))
    for p in (g, c, s, o):
        p.add_argument("--run-dir", type=Path, required=True)
        p.add_argument("--out", type=Path, required=True)
    for p in (g, o):
        p.add_argument("--uncertainty", type=Path, required=True)
        p.add_argument("--lost", nargs="*", default=[])
    g.add_argument("--stability", nargs=len(STABILITY), required=True)
    for p in (c, s, o):
        p.add_argument("--grade", type=Path, required=True)
        p.add_argument("--grade-sha256", required=True)
    s.add_argument("--section5", type=Path, required=True)
    s.add_argument("--section5-sha256", required=True)
    a = ap.parse_args(argv)
    if a.out.exists():
        raise Refused(f"{a.out} exists: there is one read")
    if a.cmd == "grade":
        records = dict(x.partition("=")[::2] for x in a.stability)
        if tuple(records) != STABILITY or not all(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", v) for v in records.values()):
            raise Refused("--stability is C1=, C3P= and C4=, each with the full commit or sha256 of its record")
        res = grade(a.run_dir, read_uncertainty(a.uncertainty), records, a.lost)
        put(a.out, res, res["outcome"])
    elif a.cmd == "rounding":
        res = rounding(a.run_dir, read_graded(a.grade, a.grade_sha256), read_uncertainty(a.uncertainty), a.grade_sha256, a.lost)
        put(a.out, res, f"The rounding repeats are void, controls {res['void']}: ask the director." if res["void"] else
            "The rounding repeats are written. The grade doesn't change.")
    elif a.cmd == "spectra":
        graded = read_graded(a.grade, a.grade_sha256)
        check_order(a.section5, a.section5_sha256, a.grade_sha256, "section 5")
        res = spectra(a.run_dir, graded, a.grade_sha256, a.section5_sha256)
        put(a.out, res, f"The spectra are void, controls {res['void']}: ask the director." if res["void"] else "The spectra are written.")
    else:
        res = section5(a.run_dir, read_graded(a.grade, a.grade_sha256), a.grade_sha256)
        dies = res.get("route_c_dies")
        put(a.out, res, f"Section 5 is void, controls {res['void']}: ask the director." if dies is None else
            "Route (c) dies." if dies else "Route (c) stays.")
    return 0


def main(argv=None, run=_main) -> int:
    try:
        return run(sys.argv[1:] if argv is None else argv)
    except Refused as e:
        print(f"refusing: {e}", file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"refusing: {type(e).__name__}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
