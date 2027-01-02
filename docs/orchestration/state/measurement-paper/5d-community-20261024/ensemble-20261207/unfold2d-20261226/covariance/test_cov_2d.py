#!/usr/bin/env python3
"""Tests of cov_2d.py and mk_inputs.py on made-up runs: the real list runs.tsv, records with its arguments and checksums, and invented cross sections.
    python3 -B test_cov_2d.py"""
import contextlib
import csv
import hashlib
import io
import json
import re
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cov_2d as c  # noqa: E402
import mk_inputs  # noqa: E402

N = 230                                      # replicas; more than 205, or the made-up covariance has no inverse
PT, PZ = c.SIDE_PT, c.PZ
GRID = (PT.size - 1, PZ.size - 1)
RUNS = list(csv.DictReader(open(Path(__file__).resolve().parents[1] / "runs.tsv"), delimiter="\t"))
LISTED = [r for r in RUNS if r["class"] in c.USED]
PATTERN, = (r for r in RUNS if r["class"] == "replica")
FLUX_W = np.linspace(.5, 1.5, 100)
X01 = np.array([1 + .002 * np.arange(14), 1 - .003 * np.arange(14)])
SHARES = {"PA": .5, "PB": .3, "PC": .2}
EVENTS = {"PA": 50_000_000, "PB": 30_000_000, "PC": 20_000_000}                   # simulated events of the periods
ADDED = np.zeros((17, 16), int)                                                 # all periods' events without a true q3 or W: many at pT < 0.075, p-parallel 20 to 40,
ADDED[0, 13], ADDED[1, 13] = 60_000, 20_000                                     # and a quarter of them between our own edge, 0.07, and MINERvA's, 0.075
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
REAL_LACKING, c.LACKING = c.LACKING, {"PA": 40_000, "PB": 24_000, "PC": 16_000}       # the made-up world has more of them
SIMULATED = {"PA": 2.4e21, "PB": 1.6e21, "PC": .9e21}                             # simulated exposures: another ratio in each period


def npz(**a) -> bytes:
    b = io.BytesIO()
    np.savez(b, **a)
    return b.getvalue()


def rng_of(name):
    return np.random.default_rng(int(sha(name.encode())[:12], 16))


BASE = np.outer(np.exp(-np.arange(GRID[0]) / 9), 1 + np.arange(GRID[1]) / 7) * 1e-39


def cross_section(name, cls):
    if name == "ms139_tune_v1":
        return BASE
    if cls == "response":                    # they only move E_avail
        return BASE * 1.01
    size = {"weight": .01, "detector-weight": .02, "shifted": .03, "period": .05, "generator": .04, "replica": .01}[cls]
    return BASE * (1 + size * rng_of(name).standard_normal(GRID))


def member(row, b=None):
    """(name, table row, record, side arrays) of one made-up run with the arguments and files of runs.tsv."""
    name = row["run"] if b is None else f"data_b{b}_j{100 + b}"
    argv = [a.replace("{B}", str(b)).replace("{J}", str(100 + (b or 0))) for a in json.loads(row["argv"])]
    for flag, path, digest in json.loads(row["shared"]):
        argv += [flag, f"/dev/shm/x/run-{name}" if flag == "--bank" else f"/dev/shm/x/{digest}/{path.rsplit('/', 1)[1]}"]
    d = {k: sha(f"{name} {k}".encode()) for k in ("w", "xsec", "weights", "product", "own")}
    bank = {re.fullmatch(r"\w+?_\d+_(\w+)\.npy", f)[1]: h for f, _, h in json.loads(row["own"])} or None
    if row["swap"] == "1":
        bank["wt"] = d["own"]
    rec = {"verdict": "PASS", "controls": {"side": {"pass": True}, "rows": {"pass": True}}, "w_sha256": d["w"], "xsec_sha256": d["xsec"], "weights": {"sha256": d["weights"]},
           "product": {"sha256": d["product"]}, "writer": row["writer"], "writer_argv": argv, "bank_weight_sha256": bank, "replica": None if b is None else {"replica": b}}
    if row["class"] == "period":
        rec["n_rows"] = EVENTS[name.split("_")[1]]
    t = {"run": name, "class": row["class"], "state": "PASS", "w_sha256": d["w"], "xsec_sha256": d["xsec"], "weights_sha256": d["weights"], "own_wt_sha256": d["own"] if row["swap"] == "1" else "-"}
    side = {"xsec": cross_section(name, row["class"]), "edges_pt": PT, "edges_pz": PZ, "meta": {"w_sha256": d["w"], "product_sha256": d["product"]}}
    return name, t, rec, side


def finish(rec, side):
    raw = npz(**{**side, "meta": np.array(json.dumps(side["meta"]))})
    rec["side"] = {"sha256": sha(raw)}
    return raw


def archive(members) -> tuple[bytes, bytes]:
    b, rows = io.BytesIO(), []
    with tarfile.open(fileobj=b, mode="w") as t:
        for name, row, rec, side, raw in members:
            rows.append(row)
            for f, x in (("record.json", json.dumps(rec).encode()), ("record.side.npz", raw)):
                i = tarfile.TarInfo(f"{name}/{f}")
                i.size = len(x)
                t.addfile(i, io.BytesIO(x))
    head = list(rows[0])
    return ("\n".join("\t".join(r) for r in [head, *([row[k] for k in head] for row in rows)]) + "\n").encode(), b.getvalue()


ALL = [member(r) for r in LISTED] + [member(PATTERN, b) for b in range(1, N + 1)]
ALL = [(n, t, r, s, finish(r, s)) for n, t, r, s in ALL]
PARTS = [archive(ALL[k::2]) for k in range(2)]
AT = {m[0]: k for k, m in enumerate(ALL)}
UNION = c.uc.UNION_EDGES


LEVEL = {"PA": 1.0, "PB": 1.01, "PC": 0.99}        # each period has its own flux, so that the exposures alone don't give the shares


def truths(P, extra=0.0, share=None):
    """What read_look.py and version 2's truth hold for one period. The second lacks ``extra`` of the events. The shares are those of exposure times mean flux."""
    r = rng_of("truth" + P)
    fine = BASE * (1 + .05 * r.standard_normal(GRID)) * np.outer(np.diff(PT), np.diff(PZ))                        # integrals on the side grid
    own = np.zeros((14, 16))
    np.add.at(own, c.own_parent(), fine)
    share = SHARES[P] if share is None else share
    flux, pot, nuc = 1e-8 * (1 + .01 * np.arange(14)) * LEVEL[P], 1e21 * share / LEVEL[P], 3e30
    extra = np.zeros((14, 16)) + extra
    look = dict(denom_nd=own * flux[:, None] * pot * nuc / 1e4 * (1 + extra), edges_0=c.OWN_PT, edges_1=PZ, nedges=np.array(2), flux=flux, data_pot=np.array(pot), n_nucleons=np.array(nuc))
    vol = [np.diff(e) for e in UNION[2:]]
    in5 = fine[..., None, None, None] / vol[0].sum() / vol[1].sum() / vol[2].sum() * np.ones([v.size for v in vol])
    split = {**{f"union_edges_{k}": e for k, e in enumerate(UNION)}, "union_xsec": in5 / np.outer(np.diff(PT), np.diff(PZ))[..., None, None, None], "meta": np.array(json.dumps({"period": P}))}
    return fine, look, split


def playlists(got, change=()):
    """The exposures of the twelve playlists, each period's shared equally, as in potcheck.json (which also has the files of the variations)."""
    d = {}
    for P, names in c.PLAYLISTS.items():
        for p in names:
            for tail in ("", "_universes_full"):
                d[f"/x/runEventLoopOmniFold_{p}{tail}.root"] = {"dataPOTUsed": float(got[P][1]["data_pot"]) / len(names) * (1 if not tail else 9), "mcPOTUsed": SIMULATED[P] / len(names)}
    return {**d, **dict(change)}


def event_sums(got, heavy=1.0, off=None, spread=0.0):
    """What truth_sums.py writes, from the periods' own counts: each period's weights times all data over all simulated exposure, instead of its own ratio. Such an event weighs
    ``heavy`` times the average; within a bin these weights scatter by ``spread``. ``off`` = {(array, own pT bin, p-parallel bin): change over the bin's total}."""
    data = sum(float(got[P][1]["data_pot"]) for P in SHARES)
    whole, lack = np.zeros((14, 16)), np.zeros((14, 16))
    for P in SHARES:
        a, s = got[P][1], got[P][2]
        k = data / sum(SIMULATED.values()) / (float(a["data_pot"]) / SIMULATED[P])
        fine = (s["union_xsec"].ravel() * c.uc.union_volume()).reshape(s["union_xsec"].shape).sum((2, 3, 4))
        old = np.zeros((14, 16))
        np.add.at(old, c.own_parent(), fine)
        old = old * a["flux"][:, None] * float(a["data_pot"]) * float(a["n_nucleons"]) / 1e4
        whole, lack = whole + k * a["denom_nd"], lack + k * (a["denom_nd"] - old)
    up = c.own_parent()
    first, sides = [int(np.flatnonzero(up == i)[0]) for i in range(14)], np.bincount(up)[up][:, None]                 # an own bin's weight, shared equally among its side bins
    there = np.zeros((14, 16))
    np.add.at(there, up, ADDED)
    w, wl = whole[up] / sides, lack[up] * ADDED / np.maximum(there, 1)[up]                                            # these events' weight lies where they are
    for (name, i, k), v in (off or {}).items():
        for x in {"both": (w, wl), "weights": (w,), "weights_lacking": (wl,)}[name]:
            x[first[i], k] += v * whole[i, k]
    few = (lack * (there > 0)).sum()
    n = heavy * whole.sum() * ADDED.sum() / few if few > 1e-9 * whole.sum() else 1e8
    events = np.maximum(np.rint(w * (n / whole.sum())), ADDED)
    return dict(events=events, weights=w, events_lacking=ADDED, weights_lacking=wl, squares_lacking=wl ** 2 / np.maximum(ADDED, 1) * (1 + spread ** 2), outside=np.zeros(2), edges_0=PT, edges_1=PZ)


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d, self.n = Path(t.name), 0

    def pin(self, raw: bytes) -> dict:
        self.n += 1
        (self.d / f"f{self.n}").write_bytes(raw)
        return {"path": f"f{self.n}", "sha256": sha(raw)}

    def inputs(self, change=None, drop=(), add=(), parts=None, **more) -> dict:
        """The whole set of inputs; ``change`` = {run: function(table row, record, side arrays)} alters single runs before they are packed."""
        if change or drop or add:
            some = []
            for name, t, r, s, raw in ALL:
                if name in drop:
                    continue
                if name in (change or {}):
                    t, r, s = json.loads(json.dumps(t)), json.loads(json.dumps(r)), {**s, "meta": dict(s["meta"])}
                    raw = finish(r, s) if change[name](t, r, s) is None else raw
                some.append((name, t, r, s, raw))
            parts = [archive(some), *([archive(list(add))] if add else [])]
        central = {"verdict": "PASS", "controls": {"side": {"pass": True}}, "w_sha256": "w", "product": {"sha256": "p"}}
        side = finish(central, {"xsec": BASE, "edges_pt": PT, "edges_pz": PZ, "meta": {"w_sha256": "w", "product_sha256": "p"}})
        return {"schema": "cov2d-inputs/1", "status": "TRIAL", "replicas": N, "runs": self.pin((Path(__file__).resolve().parents[1] / "runs.tsv").read_bytes()),
                "central": {"record": self.pin(json.dumps(central).encode()), "side": self.pin(side)}, "parts": [{"tsv": self.pin(a), "tar": self.pin(b)} for a, b in parts or PARTS],
                "flux_constraint": self.pin("".join(f"Flux {i} {w:.17g}\n" for i, w in enumerate([*FLUX_W, 9, 9])).encode()), "x01": self.pin(npz(phi_cv=np.ones(14), scale=X01)),
                "periods": None, "scale": None, "noise": {"matrices": 3, "vectors": 20, "seed": 1}, **more}

    def periods(self, change=None, sums=None, pots=(), **kw):
        got = {P: truths(P, **kw.get(P, {})) for P in SHARES}
        if change:
            change(got)
        e = {"schema": "fd-ct-5b-periods/1", "constants": {"exposure_share": SHARES}}
        v2 = dict(run=np.array("ms139_tune_v1"), events=ADDED, edges_pt=PT, edges_pz=PZ)
        made = event_sums(got, **(sums or {}))
        return {"event_sums": self.pin(npz(**made)), "playlists": self.pin(json.dumps(playlists(got, pots)).encode()), "rule": self.pin(b"rule"), "exposure": self.pin(json.dumps(e).encode()), "added": self.pin(npz(**v2)), "truths": {P: self.pin(npz(**got[P][1])) for P in SHARES},
                "split": {P: self.pin(npz(**got[P][2])) for P in SHARES}}

    def refused(self, words, d):
        with self.assertRaises(SystemExit) as e:
            c.build(d, self.d)
        self.assertRegex(str(e.exception), words)


def integral(density):
    """The 205 integrals, bin by bin and by hand."""
    out = []
    for i, first in enumerate(c.uc.FIRST_REPORTED_PZ):
        lo, hi = c.uc.PUBLISHED_PT[i:i + 2]
        rows = [j for j in range(GRID[0]) if lo <= PT[j] and PT[j + 1] <= hi]
        out += [sum(density[j, k] * (PT[j + 1] - PT[j]) for j in rows) * (PZ[k + 1] - PZ[k]) for k in range(first, 16)]
    return np.array(out)


class Numbers(Case):
    def close(self, a, b, rtol=1e-10):
        self.assertLess(np.max(np.abs(a - b)), rtol * np.max(np.abs(b)))

    def test_every_block_by_hand(self):
        out, r = c.build(self.inputs(), self.d)
        x = {m[0]: integral(m[3]["xsec"]) for m in ALL}
        f = integral(BASE)
        self.close(out["f"], f)
        for band in ("MaRES", "GEANT_Pion", "MinosEfficiency", "NormDISCC"):          # two variations: half the difference, once
            h = (x[f"S1_{band}_0"] - x[f"S1_{band}_1"]) / 2
            self.close(out[f"block/C_band_{band}"], np.outer(h, h))
        p = np.array([x[f"S1_2p2h_{i}"] for i in range(3)])
        self.close(out["block/C_band_2p2h"], sum(np.outer(v - p.mean(0), v - p.mean(0)) for v in p) / 3)
        p = np.array([x[f"S1_Flux_{i}"] for i in range(100)])
        m = sum(w * v for w, v in zip(FLUX_W, p)) / FLUX_W.sum()
        self.close(out["block/C_band_Flux"], sum(w * np.outer(v - m, v - m) for w, v in zip(FLUX_W, p)) / FLUX_W.sum())
        h = (x["lat_BeamAngleX_0_b-_j-"] - x["lat_BeamAngleX_1_b-_j-"]) / 2
        self.close(out["block/C_lat_BeamAngleX"], np.outer(h, h))
        up = [int(np.flatnonzero(c.OWN_PT <= lo)[-1]) for lo in PT[:-1]]              # our pT bin of each side bin
        a, b = (integral(ALL[AT[f"lat_Muon_Energy_MINOS_{i}_b-_j-"]][3]["xsec"] * np.array([X01[i][u] for u in up])[:, None]) for i in (0, 1))
        self.close(out["block/C_lat_Muon_Energy_MINOS"], np.outer(a - b, a - b) / 4)
        X = np.array([x[f"data_b{b}_j{100 + b}"] for b in range(1, N + 1)])
        d = X - X.mean(0)
        self.close(out["block/C_stat"], d.T @ d / (N - 1))
        self.close(out["block/C_normalization"], .014 ** 2 * np.outer(f, f))
        s = [x[f"ms139_{g}"] / f - 1 for g in ("genie_mec", "nuwro", "gibuu")]
        self.close(out["part/choice of generator"], sum(np.outer(v * f, v * f) for v in s))
        self.assertEqual(sum(k.startswith("block/C_band_") for k in out), 38)
        self.assertEqual(sum(k.startswith("block/C_lat_") for k in out), 5)
        self.close(out["V_without"], sum(v for k, v in out.items() if k.startswith("part/")))
        self.close(out["V_without"], sum(v for k, v in out.items() if k.startswith("block/")) + out["part/choice of generator"])
        self.assertTrue(np.array_equal(out["V_with"], out["V_without"]))
        self.assertEqual(r["status"], "TRIAL, NOT A RESULT")
        # the bins where GiBUU's weight is 1 by construction, and the generator part with and without them
        low = np.array([PZ[k] for i, first in enumerate(c.uc.FIRST_REPORTED_PZ) for k in range(first, 16)])
        self.assertTrue(np.array_equal(out["generator_too_small"], low >= 10))
        g = r["generator_part"]
        self.assertEqual((g["bins_too_small"], g["of"]), (56, 205))
        sig = 100 * np.sqrt(sum(v ** 2 for v in s))
        self.assertAlmostEqual(g["without_these_bins"]["median"], np.median(sig[low < 10]), 9)
        self.assertAlmostEqual(g["these_bins_alone"]["largest"], sig[low >= 10].max(), 9)
        self.assertAlmostEqual(g["all_bins"]["median"], np.median(sig), 9)
        for name, v in zip(("genie_mec", "nuwro", "gibuu"), s):
            self.assertAlmostEqual(g["each_generator"][name]["these_bins_alone"]["median"], 100 * np.median(abs(v[low >= 10])), 9)
            self.assertAlmostEqual(g["each_generator"][name]["without_these_bins"]["median"], 100 * np.median(abs(v[low < 10])), 9)
        # sums over bins
        one = np.ones(205)
        self.assertAlmostEqual(out["TOT/V_without"][0, 0] / (one @ out["V_without"] @ one), 1, 12)
        self.assertAlmostEqual(out["P-pT/f"].sum() / f.sum(), 1, 12)
        self.assertAlmostEqual(out["P-pz/f"][0] / f[low == 1.5].sum(), 1, 12)
        self.assertEqual((out["P-pT/f"].size, out["P-pz/f"].size), (14, 16))
        self.assertAlmostEqual(out["P-pz/V_without"].sum() / out["TOT/V_without"][0, 0], 1, 12)
        self.assertEqual(r["eigenvalues"]["without"]["rank_above_1e-12"], 205)
        self.assertIn("too small in 56 of the 205 bins", c.table(r))

    def test_run_periods(self):
        got = {}
        up = [int(np.flatnonzero(c.OWN_PT <= lo)[-1]) for lo in PT[:-1]]
        more = {P: 4e-4 * rng_of("more" + P).uniform(size=(14, 16)) for P in SHARES}                          # the events that version 2's truth lacks, against its own bin
        more["PB"][1, 13] = more["PB"][0, 13] = .001
        out, r = c.build(self.inputs(periods=self.periods(got.update, **{P: {"extra": more[P]} for P in SHARES})), self.d)

        def truth(P):                                                                                          # own bins with such events share them by their places, the others by the cross section
            t, lack = got[P][0].copy(), np.zeros(GRID)
            for k in range(14):
                rows = [i for i in range(17) if up[i] == k]
                for z in range(16):
                    e = ADDED[rows, z]
                    lack[rows, z] = more[P][k, z] * t[rows, z].sum() * (e / e.sum() if e.any() else t[rows, z] / t[rows, z].sum())
            return t + lack
        ratio = {P: integral(cross_section(f"5b_{P}_b-_j-", "period")) / integral(truth(P) / np.outer(np.diff(PT), np.diff(PZ))) for P in SHARES}
        m = sum(SHARES[P] * ratio[P] for P in SHARES)
        two = sum(e ** 2 for e in SHARES.values())
        C = two / (1 - two) * sum(SHARES[P] * np.outer(ratio[P] / m - 1, ratio[P] / m - 1) for P in SHARES)
        f = integral(BASE)
        self.close(out["part/run periods"], C * np.outer(f, f), 1e-9)
        self.close(out["V_without"], sum(v for k, v in out.items() if k.startswith("part/")))
        self.assertEqual(r["run_periods"], "in both covariances")
        self.assertEqual(r["checks"]["runs"]["simulated events of the periods"], EVENTS)

    def test_the_limit_by_hand(self):
        """Each bin's limit, in our own pT bins and in MINERvA's, from the places of the events that one truth lacks."""
        fine, look, split = truths("PB", one := np.where(np.arange(224).reshape(14, 16) == 13, .03, 0.))
        lack = ADDED * .3
        _, said = c.period_truth("PB", look, split, lack, 30_000_000, lack, lack, 1.0)
        whole = fine.sum() + .03 * fine[0, 13]
        n = 30_000_000 * 1.03 * fine[0, 13] / whole
        limit = lambda n, m: .001 + (m + 4 * m ** .5 + 4) / n  # noqa: E731
        own = .03 / 1.03 / limit(n, 18_000)
        more = .03 * fine[0, 13]                                                                              # all of it lies below 0.07; MINERvA's first bin also has the strip up to 0.075
        n = 30_000_000 * (fine[0, 13] + fine[1, 13] + more) / whole
        theirs = more / (fine[0, 13] + fine[1, 13] + more) / limit(n, 24_000)
        self.assertAlmostEqual(said["part_of_limit"], max(own, theirs), 9)
        self.assertAlmostEqual(said["max_rel"], .03 / 1.03, 9)
        self.assertEqual(one[0, 13], .03)

    def test_the_excess_stays_where_such_events_are(self):
        """All events that version 2's truth lacks in our bin 0.07 to 0.15 lie below 0.075: MINERvA's bin 0.075 to 0.15 gets none of the excess."""
        fine, look, split = truths("PB", np.where(np.arange(224).reshape(14, 16) == 16 + 5, .005, 0.))
        lack = np.zeros(GRID)
        lack[1, 5] = 1500
        t, said = c.period_truth("PB", look, split, lack, 30_000_000, lack, lack, 1.0)
        self.assertLess(said["part_of_limit"], 1)                                                                 # they count for MINERvA's bin 0 to 0.075 too
        old = integral(fine / np.outer(np.diff(PT), np.diff(PZ)))
        self.assertAlmostEqual(t[16 + 5] / old[16 + 5], 1, 12)
        self.assertAlmostEqual((t[5] - old[5]) / (.005 * (fine[1, 5] + fine[2, 5])), 1, 9)
        for gone in (-.0005, 0.):                                                                              # fewer events than version 2's truth has: all side bins alike
            _, look, split = truths("PB", np.where(np.arange(224).reshape(14, 16) == 16 + 5, gone, 0.))
            t, _ = c.period_truth("PB", look, split, lack, 30_000_000, lack, lack, 1.0)
            self.assertAlmostEqual(t[16 + 5] / old[16 + 5], 1 + gone, 12)

    def test_two_own_bins_within_their_limits(self):
        """MINERvA's bin 0.4 to 0.475 takes our bin 0.4 to 0.47 and a strip of the next. Each of ours is just within its limit; the sum is not. (After a case by Codex.)"""
        events, extra = 300_000, np.zeros((14, 16))
        fine, *_ = truths("PB")
        up = c.own_parent()
        for k in (5, 6):
            n = events * fine[up == k, 5].sum() / fine.sum()
            extra[k, 5] = .98 * (.001 + 4 / n)
        _, look, split = truths("PB", extra)
        self.assertGreater(c.period_truth("PB", look, split, np.zeros(GRID), events, *np.zeros((2, *GRID)), 1.0)[1]["part_of_limit"], 1)
        extra[6, 5] = 0
        _, look, split = truths("PB", extra)
        self.assertLess(c.period_truth("PB", look, split, np.zeros(GRID), events, *np.zeros((2, *GRID)), 1.0)[1]["part_of_limit"], 1)

    def test_few_events_scatter(self):
        """The same difference in a bin where no event without a true q3 or W is expected: too much for many events, one event's scatter for few."""
        x = {f"5b_{P}_b-_j-": integral(cross_section(f"5b_{P}_b-_j-", "period")) for P in SHARES}
        extra = np.zeros((14, 16))
        extra[4, 5] = 2e-3
        _, look, split = truths("PB", extra)
        for events, good in ((30_000_000, False), (300_000, True)):
            self.assertEqual(c.period_truth("PB", look, split, ADDED * .3, events, ADDED * .3, ADDED * .3, 1.0)[1]["part_of_limit"] < 1, good)
        d = self.periods(PB={"extra": extra})
        with self.assertRaisesRegex(SystemExit, "two truths"):                                                 # in one period only, so the sum of the three (2b) is still within 1e-3
            c.periods(d, self.d, x, EVENTS)
        with mock.patch.object(c, "period_truth", wraps=c.period_truth) as f:
            c.periods(self.periods(), self.d, x, EVENTS)
        for call in f.call_args_list:                                                                          # each period has its part of the 2,801 events
            self.close(call.args[3], ADDED * EVENTS[call.args[0]] / sum(EVENTS.values()))
        for bad in (0, 3e7, None):
            with self.assertRaisesRegex(SystemExit, "PB: .* simulated events"):
                c.periods(d, self.d, x, {**EVENTS, "PB": bad})

    def test_the_two_event_loops(self):
        """2a and 2b: what passes, what stops, in this order; the pair of bins; the exposures; the weight w."""
        x = {f"5b_{P}_b-_j-": integral(cross_section(f"5b_{P}_b-_j-", "period")) for P in SHARES}
        more = np.where(np.arange(224).reshape(14, 16) == 13, 1e-3, 0.)                                       # where such events are
        kw = {P: {"extra": more * k} for P, k in zip(SHARES, (1, .7, 1.2))}                                    # not spread over the periods as the exposure is
        run = lambda **k: c.periods(self.periods(**kw, **k), self.d, x, EVENTS)[1]  # noqa: E731
        said = run()
        loops = said["two_event_loops"]
        a, b = (loops[k]["part_of_limit"] for k in ("2a, events with a true q3 and W", "2b, events without"))
        self.assertLess(max(a, b), 1e-6)
        ratio = {P: SHARES[P] / LEVEL[P] / SIMULATED[P] for P in SHARES}
        mean = sum(SHARES[P] / LEVEL[P] for P in SHARES) / sum(SIMULATED.values())
        for P in SHARES:
            self.assertAlmostEqual(said["exposure_factors"][P], ratio[P] / mean, 12)
        name = "weight_of_the_events_without_a_true_q3_or_W"
        self.assertAlmostEqual(said[name]["mean"], 1, 5)
        self.assertAlmostEqual(run(sums={"heavy": 1.3})[name]["mean"], 1.3, 5)
        with self.assertRaisesRegex(SystemExit, "mean relative weight of 5.10, above 5"):                       # before 2a, which would stop too
            run(sums={"heavy": 5.1, "off": {("weights", 5, 5): .01}})
        run(sums={"heavy": 4.9})
        for good, off in ((True, {("weights", 5, 5): 9e-4}), (False, {("weights", 5, 5): 1.1e-3}), (False, {("weights", 5, 5): -1.1e-3}), (True, {("both", 0, 13): 9e-4}), (False, {("both", 0, 13): 1.1e-3}),
                          (True, {("weights", 1, 3): 5e-3, ("weights", 1, 4): -5e-3 * self.over(1, 3, 4)}), (False, {("weights", 2, 3): 5e-3, ("weights", 2, 4): -5e-3 * self.over(2, 3, 4)}),
                          (False, {("weights", 1, 3): 5e-3})):
            with self.subTest(off=off):
                if good:
                    run(sums={"off": off})
                    continue
                with self.assertRaisesRegex(SystemExit, "comparison 2b" if "both" in next(iter(off)) else "comparison 2a"):
                    run(sums={"off": off})
        both = {("weights", 5, 5): .01, ("both", 0, 13): .002}
        with self.assertRaisesRegex(SystemExit, "comparison 2a"):                                              # 2a first
            run(sums={"off": both})
        with self.assertRaisesRegex(SystemExit, "comparison 2a"):                                              # the exposure factors are needed
            with mock.patch.object(c, "exposure_factors", return_value=dict.fromkeys(SHARES, 1.0)):
                run()
        one = "/x/runEventLoopOmniFold_1L.root"
        for words, pots in (("data exposures", {one: {"dataPOTUsed": 1e20, "mcPOTUsed": 1e20}}), ("each playlist once", {"/y/runEventLoopOmniFold_1L.root": {"dataPOTUsed": 1e20, "mcPOTUsed": 1e20}}),
                            ("data exposures", {one: {"dataPOTUsed": .3e21 / LEVEL["PB"] / 3, "mcPOTUsed": 0}} | {f"/x/runEventLoopOmniFold_{p}.root": {"dataPOTUsed": .3e21 / LEVEL["PB"] / 3, "mcPOTUsed": 0} for p in ("1G", "1M")})):
            with self.assertRaisesRegex(SystemExit, words):
                run(pots=pots)

    def over(self, i, k, m):
        """The total of own bin (i, k) over that of (i, m), as the event file has them."""
        w = event_sums({P: truths(P) for P in SHARES})["weights"]
        up = c.own_parent()
        return w[up == i, k].sum() / w[up == i, m].sum()

    def test_the_floor_and_the_few_events(self):
        """A bin below 1e-5 of the total is compared only if such an event lies in it. In a bin with few events one event may be on the other side of an edge."""
        up, places = c.own_parent(), ADDED
        w = np.ones(GRID)
        first = [int(np.flatnonzero(up == i)[0]) for i in range(14)]
        w[up == 4, 2] = w[up == 0, 13] = 1e-6
        z = dict(events=w * 1000, weights=w, events_lacking=places, weights_lacking=np.zeros(GRID), squares_lacking=np.zeros(GRID), outside=np.zeros(2), edges_0=PT, edges_1=PZ)
        whole, F = c.muon_sum(w, up), dict.fromkeys(SHARES, 1.0)

        def run(at, by):
            t = whole.copy()
            t[at] += by
            old = {P: t * SHARES[P] for P in SHARES}
            return c.two_loops(z, old, old, F)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            said = run((4, 2), .5)                                                                           # below the floor, no such event: not compared
            self.assertEqual(said["reported bins below the floor, our own pT edges"], ["pT 0-0.07, p-parallel 15-20", "pT 0.33-0.4, p-parallel 2.5-3"])
            run((6, 5), .0009)
            with self.assertRaisesRegex(SystemExit, "comparison 2a"):
                run((0, 13), .5)                                                                             # below the floor, with such events
            one = w.sum() / (w * 1000).sum()
            self.assertAlmostEqual(one, .001, 12)
            run((0, 13), .9 * one)
            with self.assertRaisesRegex(SystemExit, "comparison 2a"):
                run((0, 13), 1.1 * one)
            for by in (.0009, .0011):                                                                        # 2b where version 2 has no such event
                old = {P: whole * SHARES[P] for P in SHARES}
                own = {P: v + np.where(np.arange(224).reshape(14, 16) == 6 * 16 + 5, by * whole[6, 5] / 3, 0) for P, v in old.items()}
                with self.assertRaisesRegex(SystemExit, "comparison 2b") if by > .001 else contextlib.nullcontext():
                    c.two_loops(z, own, old, F)
        self.assertRegex(out.getvalue(), "of the 205 reported bins, .* are below 1e-05 of the total")
        for words, change in (("other edges", {"edges_0": PT * 1.001}), ("other edges", {"edges_1": PZ * 1.001}), ("other edges", {"events_lacking": np.roll(ADDED, 1, 1)})):
            with self.assertRaisesRegex(SystemExit, words):
                c.few_events({**z, **change}, places)
        with self.assertRaisesRegex(SystemExit, "80001 events"):
            c.few_events({**z, "events_lacking": (p := ADDED + (np.arange(272).reshape(GRID) == 0))}, p)

    def test_the_committed_numbers(self):
        """The events without a true q3 or W in each period, against the record of the period files, and the playlists of the periods."""
        text = (Path(__file__).resolve().parents[2] / "inputs2d-20261226/receipts/fetch-20261227T135552Z/s.out.txt").read_text()
        got = {}
        for line in text.splitlines():
            if line.startswith('{"schema": "two-variable-inputs/1", "kind": "events"') and "_zero.root" in line:
                r = json.loads(line)
                got[r["root"].split("_5D_")[1][:2]] = (r["on_top"], r["on_top_true"])
        self.assertEqual(got.pop("ME"), (2801, 2801))                                                        # all twelve playlists together
        self.assertEqual(got, {P: (n, n) for P, n in REAL_LACKING.items()})
        self.assertEqual(sum(REAL_LACKING.values()), 2801)
        import fd_ct_period_inputs as fp
        self.assertEqual(c.PLAYLISTS, {P: tuple(fp.PERIODS[P]) for P in c.PLAYLISTS})

    def test_the_weights_in_the_limit(self):
        """1e-3 + (e S + 4 sqrt(e Q) + 4 w) / n, by hand for the one bin with an excess, in our own pT edges and in MINERvA's."""
        _, look, split = truths("PB", np.where(np.arange(224).reshape(14, 16) == 13, .03, 0.))
        rng, e, events, w = np.random.default_rng(3), .3, 30_000_000, 1.25
        S = ADDED * rng.uniform(.8, 1.7, GRID)
        Q = S ** 2 / np.maximum(ADDED, 1) * rng.uniform(1, 3, GRID)
        got = c.period_truth("PB", look, split, ADDED * e, events, S * e, Q * e, w)[1]["part_of_limit"]
        fine = truths("PB")[0]
        whole, own = fine.sum() + .03 * fine[0, 13], 1.03 * fine[0, 13]
        theirs = own + fine[1, 13]
        want = []
        for total, rows in ((own, [0]), (theirs, [0, 1])):
            s, q = S[rows, 13].sum(), Q[rows, 13].sum()
            want.append(.03 * fine[0, 13] / total / (.001 + (e * s + 4 * (e * q) ** .5 + 4 * w) / (events * total / whole)))
        self.assertAlmostEqual(got, max(want), 9)

    def test_how_heavy_the_few_events_are(self):
        places, one = ADDED, .4
        u = np.random.default_rng(4).uniform(.5, 3, GRID) * (places > 0)
        z = dict(events=np.full(GRID, 5000.), weights=np.full(GRID, 2000.) + 7, events_lacking=places, weights_lacking=u * places * one, squares_lacking=u ** 2 * places * one ** 2 * 1.5,
                 outside=np.array([1000., (272 * 5000 + 1000) * one - 272 * 2007]), edges_0=PT, edges_1=PZ)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            S, Q, w, said = c.few_events(z, places)
        self.close(S, u * places), self.close(Q, u ** 2 * places * 1.5)
        self.assertAlmostEqual(w, (u * places).sum() / places.sum(), 12)
        for name, to in (("our own", c.own_parent()), ("MINERvA's", np.searchsorted(c.PT, PT[:-1], side="right") - 1)):
            r = [(u * places)[to == i, k].sum() / places[to == i, k].sum() for i in range(14) for k in range(16) if places[to == i, k].sum()]
            np.testing.assert_allclose(said["smallest and largest mean of a bin"][f"{name} pT edges"], [min(r), max(r)], rtol=1e-12)
        self.assertIn(f"mean {w:.4f}", out.getvalue())

    def test_the_weights_are_said_before_a_comparison_stops(self):
        x = {f"5b_{P}_b-_j-": integral(cross_section(f"5b_{P}_b-_j-", "period")) for P in SHARES}
        with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaisesRegex(SystemExit, "comparison 2a"):
            c.periods(self.periods(sums={"off": {("weights", 5, 5): .01}}), self.d, x, EVENTS)
        self.assertIn("relative weight of the events without a true q3 or W: mean", out.getvalue())

    def test_the_weights_reach_the_limit(self):
        """The period's part of S and Q, and w, are what period_truth gets."""
        x = {f"5b_{P}_b-_j-": integral(cross_section(f"5b_{P}_b-_j-", "period")) for P in SHARES}
        more = np.where(np.arange(224).reshape(14, 16) == 13, 1e-3, 0.)
        d = self.periods(sums={"heavy": 1.3, "spread": .5}, **{P: {"extra": more} for P in SHARES})
        with mock.patch.object(c, "period_truth", wraps=c.period_truth) as spy, contextlib.redirect_stdout(io.StringIO()):
            c.periods(d, self.d, x, EVENTS)
        with np.load(self.d / d["event_sums"]["path"]) as z:
            one = z["weights"].sum() / z["events"].sum()
            for call in spy.call_args_list[-3:]:
                e = EVENTS[call.args[0]] / sum(EVENTS.values())
                self.close(call.args[5], e * z["weights_lacking"] / one), self.close(call.args[6], e * z["squares_lacking"] / one ** 2)
                self.assertAlmostEqual(call.args[7], 1.3, 5)

    def test_scale_factors(self):
        plain = c.build(self.inputs(), self.d)[0]
        f = plain["f"]
        L = np.diag(1 + .1 * np.arange(205) / 205)
        L[3, 7] = .05
        rule = self.pin(b"rule")
        out, r = c.build(self.inputs(scale={"rule": rule, "kind": "L", "matrix": self.pin(npz(matrix=L))}), self.d)
        Ce = sum(v for k, v in plain.items() if k.startswith("block/")) / np.outer(f, f)
        self.close(out["V_with"], (L @ Ce @ L.T) * np.outer(f, f) + plain["part/choice of generator"])
        self.assertTrue(np.array_equal(out["V_without"], plain["V_without"]))
        self.assertNotEqual(r["joint_test_205_bins"]["with"], r["joint_test_205_bins"]["without"])
        D = np.outer(np.linspace(.01, .02, 205), np.linspace(.01, .02, 205))
        out, r = c.build(self.inputs(scale={"rule": rule, "kind": "added", "matrix": self.pin(npz(matrix=D))}), self.d)
        self.close(out["V_with"], plain["V_without"] + D * np.outer(f, f))
        out, r = c.build(self.inputs(scale={"rule": rule, "kind": "none", "matrix": None}), self.d)
        self.assertTrue(np.array_equal(out["V_with"], plain["V_without"]))
        self.assertIn("the two covariances are the same", r["scale_factors"])

    def test_noise_study(self):
        """Statistics alone: the mean is (n-1)/(n-p-2). A part known exactly makes it smaller, and more replicas bring it to 1."""
        p, n, z = 12, 40, np.zeros((12, 12))
        q = np.random.default_rng(5).standard_normal((p, p))
        S = q @ q.T + np.eye(p)
        run = lambda *a: c.noise_study(*a, 400, 250, 3)["replicas' covariance"]  # noqa: E731
        r = run(S, z, lambda C: C, z, n)
        self.assertLess(abs(r["mean_chi2_over_bins"] - (n - 1) / (n - p - 2)), 5 * r["mean_error"])
        self.assertAlmostEqual(r["usual_limit"]["5%"], 21.03, delta=.05)                                  # chi2 with 12 degrees of freedom
        self.assertAlmostEqual(r["usual_limit"]["1%"], 26.22, delta=.08)
        self.assertGreater(r["corrected_limit"]["5%"], r["usual_limit"]["5%"])
        self.assertGreater(r["rejected_at_the_usual_limit"]["5%"], .2)
        big = run(S, z, lambda C: C, z, 20000)
        self.assertLess(abs(big["mean_chi2_over_bins"] - 1), .02)
        self.assertLess(abs(big["rejected_at_the_usual_limit"]["5%"] - .05), .01)
        for known in (run(S, 1e4 * np.eye(p), lambda C: C, z, n), run(S, z, lambda C: C, 1e4 * np.eye(p), n)):
            self.assertLess(abs(known["mean_chi2_over_bins"] - 1), .03)
        four = run(S, z, lambda C: 4 * C, z, n)                                                           # a common factor cancels
        self.assertAlmostEqual(four["mean_chi2_over_bins"], r["mean_chi2_over_bins"], 9)


class Refusals(Case):
    def one(self, words, name, change):
        with self.subTest(words):
            self.refused(words, self.inputs({name: change}))

    def test_a_run_that_is_not_what_it_says(self):
        def put(*path_and_value):
            *path, last, value = path_and_value

            def f(t, r, s):
                d = {"t": t, "r": r, "s": s}
                for k in path:
                    d = d[k]
                d[last] = value
            return f
        self.one("verdict FAIL", "S1_MaRES_0", put("r", "verdict", "FAIL"))
        self.one(r"failed \['rows'\]", "S1_MaRES_0", put("r", "controls", "rows", {"pass": False}))
        self.one("no|verdict", "S1_MaRES_0", put("r", "controls", {}))
        self.one("table and the record differ", "S1_MaRES_0", put("t", "state", "FAIL"))
        self.one("table and the record differ", "S1_MaRES_0", put("t", "xsec_sha256", "0"))
        self.one("table and the record differ", "S1_MaRES_0", put("t", "weights_sha256", "0"))
        self.one("table and the record differ", "S1_MaRES_0", put("t", "class", "detector-weight"))
        self.one("MaRES_0_wt.npy is not the file", "S1_MaRES_0", put("t", "own_wt_sha256", "0"))
        self.one("MaRES_0_wr.npy is not the file", "S1_MaRES_0", put("r", "bank_weight_sha256", "wr", "0"))
        self.one("GEANT_Pion_1_wt.npy is not the file", "S1_GEANT_Pion_1", put("r", "bank_weight_sha256", "wt", "0"))
        self.one("arguments", "S1_MaRES_0", put("r", "writer", "other"))
        self.one("other weights or another product", "S1_MaRES_0", put("s", "meta", "w_sha256", "0"))
        self.one("other weights or another product", "S1_MaRES_0", put("s", "meta", "product_sha256", "0"))
        self.one("other edges", "S1_MaRES_0", put("s", "edges_pt", PT * 1.0001))
        self.one("not finite", "S1_MaRES_0", put("s", "xsec", BASE * np.nan))
        self.one("replica 8 and not 7", "data_b7_j107", put("r", "replica", "replica", 8))

        def side(t, r, s):
            r["side"]["sha256"] = "0"
            return True
        self.one("not the record's", "S1_MaRES_0", side)

        def universe(t, r, s):
            r["writer_argv"][r["writer_argv"].index("Flux:7")] = "Flux:8"
        self.one("arguments", "S1_Flux_7", universe)

        def file(t, r, s):
            r["writer_argv"][r["writer_argv"].index("--npz") + 1] = "/dev/shm/x/other/file.npz"
        self.one("--npz is not the file", "lat_BeamAngleX_1_b-_j-", file)

        def bank(t, r, s):
            r["writer_argv"][r["writer_argv"].index("--bank") + 1] = "/dev/shm/x/run-S1_MaRES_1"
        self.one("--bank is not the file", "S1_MaRES_0", bank)

        def double(t, r, s):
            r["product"]["sha256"] = s["meta"]["product_sha256"] = ALL[AT["S1_MaRES_1"]][2]["product"]["sha256"]
        self.one("same product", "S1_MaRES_0", double)

    def test_the_known_answers(self):
        def shift(t, r, s):
            s["xsec"] = s["xsec"] * (1 + 1e-12)
        self.one("Tune v1 is not", "ms139_tune_v1", shift)
        self.one("detector response", "mp1s1_meson_p1_b-_j-", shift)
        self.one("detector response", "mp1s1_zero_b-_j-", shift)
        self.one("detector response", "mp1s1_xtalk_m1_b-_j-", shift)

        def equal(t, r, s):
            s["xsec"] = ALL[AT["data_b8_j108"]][3]["xsec"]
        self.one("two replicas are equal", "data_b7_j107", equal)

    def test_what_is_missing_or_too_much(self):
        self.refused("replicas are not 1 to 230: 229", self.inputs(drop=("data_b9_j109",)))
        self.refused("missing: .*S1_CV1uBY_1", self.inputs(drop=("S1_CV1uBY_1",)))
        self.refused("there twice", self.inputs(add=(ALL[AT["S1_MaRES_0"]],)))
        # twice in one part: a damaged first copy must not hide behind a good second one
        tsv, tar = PARTS[0]
        head, first, *rest = tsv.decode().splitlines()
        self.refused("part 0 has a run or a file twice", self.inputs(parts=[("\n".join([head, first.replace("PASS", "FAIL"), first, *rest, ""]).encode(), tar), PARTS[1]]))
        b = io.BytesIO(tar)
        with tarfile.open(fileobj=b, mode="a") as t:
            i = tarfile.TarInfo(first.split("\t")[0] + "/record.json")
            i.size = 1
            t.addfile(i, io.BytesIO(b"x"))
        self.refused("part 0 has a run or a file twice", self.inputs(parts=[(tsv, b.getvalue()), PARTS[1]]))
        with mock.patch.object(c, "problem", lambda *a: None):
            few = {f"data_b{b}_j{100 + b}" for b in range(206, N + 1)}
            self.refused("205 replicas are too few", {**self.inputs(drop=few), "replicas": 205})
        n, t, r, s = member(PATTERN, N + 1)
        self.refused("replicas are not 1 to 230: 231", self.inputs(add=((n, t, r, s, finish(r, s)),)))
        n, t, r, s, raw = ALL[AT["S1_MaRES_0"]]
        self.refused("not in runs.tsv", self.inputs(add=(("S1_MaRES_2", {**t, "run": "S1_MaRES_2"}, r, s, raw),)))
        n, t, r, s, raw = ALL[AT["data_b1_j101"]]
        self.refused("not in runs.tsv", self.inputs(add=(("data_b1_j102", {**t, "run": "data_b1_j102"}, r, s, raw),)))
        tsv, tar = PARTS[1]
        lone = tsv + b"\t".join([b"S1_X_0"] + [b"-"] * 6) + b"\n"
        self.refused("not in runs.tsv", self.inputs(parts=[PARTS[0], (lone, tar)]))
        cut = archive([m for m in ALL[1::2]][1:])[1]
        self.refused("a file is missing in the archive", self.inputs(parts=[PARTS[0], (tsv, cut)]))

    def test_runs_that_are_not_used_are_left_alone(self):
        extra = {k: "-" for k in ALL[0][1]} | {"run": "five_b1_j101", "class": "five-check", "state": "PASS"}
        tsv, tar = PARTS[1]
        head = tsv.decode().splitlines()[0].split("\t")
        out, r = c.build(self.inputs(parts=[PARTS[0], (tsv + "\t".join(extra[k] for k in head).encode() + b"\n", tar)]), self.d)
        self.assertEqual(r["checks"]["runs"]["not used"], 1)

    def test_the_inputs_file(self):
        d = self.inputs()
        for key, value, words in (("schema", "x", "cov2d-inputs/1"), ("status", "real", "REAL or TRIAL"), ("replicas", 2000.0, "number of replicas"), ("status", "REAL", "a REAL run needs"),
                                  ("noise", {"matrices": 3}, "noise has keys"), ("scale", {"rule": d["runs"], "kind": "none", "matrix": d["runs"]}, "none without a matrix"),
                                  ("scale", {"rule": d["runs"], "kind": "L", "matrix": None}, "none without a matrix"),
                                  ("scale", {"rule": d["runs"], "kind": "L", "matrix": self.pin(npz(matrix=np.eye(16)))}, r"matrix is \(16, 16\)"),
                                  ("scale", {"rule": d["runs"], "kind": "added", "matrix": self.pin(npz(matrix=-np.eye(205)))}, "negative eigenvalue"),
                                  ("scale", {"rule": {**d["runs"], "sha256": "0" * 64}, "kind": "none", "matrix": None}, "scale factors' rule")):
            with self.subTest(words):
                self.refused(words, {**d, key: value})
        full = {**d, "status": "REAL", "replicas": 2000, "scale": {"rule": d["runs"], "kind": "none", "matrix": None}, "periods": self.periods()}
        self.refused("replicas are not 1 to 2000", full)                       # complete, so it gets as far as the runs
        for key, value in (("periods", None), ("scale", None), ("replicas", N)):
            self.refused("a REAL run needs", {**full, key: value})
        (self.d / d["parts"][0]["tar"]["path"]).write_bytes(PARTS[0][1] + b"\0")
        self.refused("archive 0", d)

    def test_the_periods_truths(self):
        d = self.inputs()

        def look(P, key, f):
            return lambda got: got[P][1].__setitem__(key, f(got[P][1][key]))
        one = lambda i, k, v: np.where((np.arange(14)[:, None] == i) & (np.arange(16) == k), v, 0.)  # noqa: E731
        places = lambda **kw: {**self.periods(), "added": self.pin(npz(**{**dict(run=np.array("ms139_tune_v1"), events=ADDED, edges_pt=PT, edges_pz=PZ), **kw}))}  # noqa: E731

        def exposed(got, P, pot, flux):
            """Another exposure and flux for P, with counts that give the same cross section, so that only the shares can be wrong."""
            a = got[P][1]
            a.update(denom_nd=a["denom_nd"] * np.outer(flux / a["flux"], np.ones(16)) * pot / a["data_pot"], data_pot=pot, flux=flux)

        def alone(got):                                         # the exposures without the flux give version 2's shares
            for P in SHARES:
                exposed(got, P, np.array(1e21 * SHARES[P]), got[P][1]["flux"])

        def swapped(got):
            a, b = ((got[P][1]["data_pot"], got[P][1]["flux"]) for P in ("PA", "PB"))
            exposed(got, "PA", *b), exposed(got, "PB", *a)
        for words, p in (("two truths", self.periods(PB={"extra": one(4, 5, 2e-3)})), ("comparison 2a", self.periods(PB={"extra": one(4, 5, 5e-3)})), ("two truths", self.periods(PB={"extra": one(0, 13, .2)})), ("two truths", self.periods(PC={"extra": 8e-4})), ("two truths", self.periods(**{P: {"extra": one(0, 13, .3)} for P in SHARES})),
                         ("not counts of", places(run=np.array("S1_Flux_0"))), ("not counts of", places(events=ADDED * 1.)), ("not counts of", places(events=-ADDED)),
                         ("not counts of", places(edges_pt=PT * 1.001)), ("not counts of", places(edges_pz=PZ * 1.001)), ("not counts of", places(events=ADDED[:14])), ("exposure shares", self.periods(PC={"share": .21})), ("exposure shares", self.periods(alone)), ("exposure shares", self.periods(swapped)),
                         ("other edges", self.periods(look("PA", "edges_0", lambda e: e * 1.001))), ("in one truth only", self.periods(look("PA", "denom_nd", lambda e: e * (np.arange(14) > 0)[:, None]))),
                         ("in one truth only", self.periods(look("PA", "denom_nd", lambda e: e * (np.arange(224) > 0).reshape(14, 16)))),
                         ("comparison 2a", self.periods(look("PA", "denom_nd", lambda e: e * np.where(np.arange(224) > 0, 1, 1e-6).reshape(14, 16)))),
                         ("in one truth only", self.periods(lambda g: g["PA"][2].update(union_xsec=g["PA"][2]["union_xsec"] * (np.arange(17) > 0)[:, None, None, None, None]))),
                         ("another period", self.periods(lambda g: g["PA"][2].update(meta=np.array('{"period": "PB"}')))),
                         ("below zero", self.periods(look("PA", "denom_nd", lambda e: -e)))):
            with self.subTest(words):
                self.refused(words, {**d, "periods": p})


class Again(Case):
    """One run made again with another ratio file takes the old one's place."""
    BY, NEW = "ms139_gibuu_corrected", "8" * 64

    def again(self, row=(), change=None, twice="", old=False, **more) -> dict:
        """``row`` changes the list's line, ``change`` the run itself."""
        want, = (r for r in LISTED if r["run"] == "ms139_gibuu")
        shared = [[f, p, self.NEW if f == "--ratio" and not old else h] for f, p, h in json.loads(want["shared"])]
        listed = {**want, "run": self.BY, "first": "1", "shared": json.dumps(shared), **dict(row)}
        n, t, r, s = member(listed)
        if change:
            change(t, r, s)
        one = (n, t, r, s, finish(r, s))
        (tsv, tar), two = archive([one]), archive([one, one])
        tsv, tar = (two[0] if twice == "table" else tsv), (two[1] if twice == "archive" else tar)
        lines = "\n".join("\t".join(x) for x in (listed, listed.values())) + "\n"
        return {"run": "ms139_gibuu", "by": self.BY, "runs": self.pin(lines.encode()), "tsv": self.pin(tsv), "tar": self.pin(tar), **more}

    def test_only_its_part_changes(self):
        d = self.inputs()
        a, ra = c.build(d, self.d)
        b, rb = c.build({**d, "again": self.again()}, self.d)
        f, new, old = integral(BASE), integral(cross_section(self.BY, "generator")), integral(cross_section("ms139_gibuu", "generator"))
        self.assertLess(np.abs(b["S_generators"][2] - (new / f - 1)).max(), 1e-12)
        want = a["V_without"] - np.outer(old - f, old - f) + np.outer(new - f, new - f)
        for k in ("V_without", "V_with"):
            self.assertLess(np.abs(b[k] - want).max(), 1e-12 * np.abs(want).max())
        self.assertGreater(np.abs(b["V_without"] - a["V_without"]).max(), 1e-3 * np.abs(want).max())
        moved = {k for k in a if not np.array_equal(a[k], b[k])}
        self.assertEqual(moved, {"S_generators", "part/choice of generator", "V_without", "V_with", *(f"{v}/V_{k}" for v in ("P-pT", "P-pz", "TOT") for k in ("without", "with"))})
        self.assertTrue(np.array_equal(a["S_generators"][:2], b["S_generators"][:2]))
        said = rb["checks"]["runs"].pop("made again")
        self.assertEqual((said["run"], said["by"], said["ratio"]["now"]), ("ms139_gibuu", self.BY, self.NEW))
        self.assertEqual(ra["checks"], rb["checks"])

    def test_another_run_is_refused(self):
        d, old = self.inputs(), LISTED[[r["run"] for r in LISTED].index("ms139_gibuu")]
        other = json.loads(old["shared"])
        other[0][2] = "7" * 64
        other = json.dumps([[f, p, self.NEW if f == "--ratio" else h] for f, p, h in other])
        put = lambda *at, v: lambda t, r, s: {"t": t, "r": r, "s": s}[at[0]].__setitem__(at[1], v)  # noqa: E731
        for words, kw in (("something else than the ratio", {"row": {"shared": other}}), ("something else than the ratio", {"old": True}), ("something else than the ratio", {"row": {"limit": "9"}}),
                          ("something else than the ratio", {"row": {"argv": json.dumps(json.loads(old["argv"]) + ["--x"])}}), ("isn't a generator's run", {"run": "S1_MaRES_0"}),
                          ("isn't a generator's run", {"run": "ms139_x"}), ("isn't there once", {"by": "ms139_nuwro"}), ("isn't there once in both", {"twice": "table"}), ("record.json isn't there once", {"twice": "archive"}), ("keys", {"more": 1}),
                          ("verdict FAIL", {"change": put("r", "verdict", v="FAIL")}), ("table and the record differ", {"change": put("t", "state", v="FAIL")}),
                          ("arguments", {"change": put("r", "writer", v="other")}), ("other edges", {"change": put("s", "edges_pt", v=PT * 1.0001)})):
            with self.subTest(words, **{k: str(v)[:30] for k, v in kw.items()}):
                self.refused(words, {**d, "again": self.again(**kw)})

        def ratio(t, r, s):
            r["writer_argv"] = [a.replace(self.NEW, "6" * 64) for a in r["writer_argv"]]
        self.refused("--ratio is not the file", {**d, "again": self.again(change=ratio)})

        def product(t, r, s):
            r["product"]["sha256"] = s["meta"]["product_sha256"] = ALL[AT["ms139_gibuu"]][2]["product"]["sha256"]
        self.refused("same product as another run", {**d, "again": self.again(change=product)})
        a = self.again()
        self.refused("again: tar", {**d, "again": {**a, "tar": {**a["tar"], "sha256": "0" * 64}}})

    def test_the_old_run_is_still_checked(self):
        self.refused("verdict FAIL", self.inputs({"ms139_gibuu": lambda t, r, s: r.__setitem__("verdict", "FAIL")}, again=self.again()))
        self.refused("missing: .*ms139_gibuu", self.inputs(drop=("ms139_gibuu",), again=self.again()))


class Whole(Case):
    def test_from_the_receipts_to_the_files(self):
        """mk_inputs.py and the program from the command line: it prints checksums and checks, and no number of the result."""
        d = self.inputs()
        at = {k: str(self.d / v["path"]) for k, v in (("fc", d["flux_constraint"]), ("x01", d["x01"]), ("rec", d["central"]["record"]), ("side", d["central"]["side"]))}
        for form, names in (("== base64 run/part-{k}.{x} sha256={s} bytes=1", "a"), ("{s} 12 run/part-{k}.{x}", "b")):
            step = self.d / f"step-{names}"
            step.mkdir()
            text = "s.out stays local\n"
            for k, two in enumerate(PARTS):
                for x, raw in zip(("tsv", "tar"), two):
                    (step / f"part-{k}.{x}").write_bytes(raw)
                    text += form.format(k=k, x=x, s=sha(raw)) + "\n"
            (self.d / names).write_text(text)
        base = ["--status", "TRIAL", "--replicas", str(N), "--central", at["rec"], at["side"], "--flux-constraint", at["fc"], "--x01", at["x01"]]
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            for k in "ab":
                self.assertEqual(mk_inputs.main(["--out", str(self.d / f"in-{k}.json"), "--step", f"{self.d}/step-{k}={self.d}/{k}", *base]), 0)
        digest = said.getvalue().split()[0]
        a, b = (json.loads((self.d / f"in-{k}.json").read_text()) for k in "ab")
        self.assertEqual([p["tar"]["sha256"] for p in a["parts"]], [p["tar"]["sha256"] for p in b["parts"]])
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(c.main(["--inputs", str(self.d / "in-a.json"), "--expect-inputs-sha256", digest, "--out", str(self.d / "out")]), 0)
        lines = said.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        for line, name in zip(lines, ("cov2d.npz", "readout.json", "SUMMARY.md")):
            self.assertEqual(line, f"{sha((self.d / 'out' / name).read_bytes())} {self.d / 'out' / name}")
        self.assertNotRegex(lines[3], r"\d\.\d")
        r = json.loads((self.d / "out/readout.json").read_text())
        self.assertEqual((r["inputs_sha256"], r["replicas"]), (digest, N))
        with self.assertRaisesRegex(SystemExit, "exists"):
            c.main(["--inputs", str(self.d / "in-a.json"), "--expect-inputs-sha256", digest, "--out", str(self.d / "out")])
        with self.assertRaisesRegex(SystemExit, "sha256"):
            c.main(["--inputs", str(self.d / "in-a.json"), "--expect-inputs-sha256", "0" * 64, "--out", str(self.d / "out2")])
        # a file that isn't what the receipt says, and a receipt without one of the files
        (self.d / "step-a/part-1.tar").write_bytes(b"x")
        with self.assertRaisesRegex(SystemExit, r"part-1\.tar"):
            mk_inputs.main(["--out", str(self.d / "in-c.json"), "--step", f"{self.d}/step-a={self.d}/a", *base])
        (self.d / "a").write_text("\n".join((self.d / "a").read_text().splitlines()[:-1]))
        with self.assertRaisesRegex(SystemExit, "every part"):
            mk_inputs.main(["--out", str(self.d / "in-c.json"), "--step", f"{self.d}/step-a={self.d}/a", *base])
        with self.assertRaisesRegex(SystemExit, "all seven files"):
            mk_inputs.main(["--out", str(self.d / "in-c.json"), "--step", f"{self.d}/step-b={self.d}/b", *base, "--truths", "x"])
        self.assertFalse((self.d / "in-c.json").exists())


if __name__ == "__main__":
    unittest.main()
