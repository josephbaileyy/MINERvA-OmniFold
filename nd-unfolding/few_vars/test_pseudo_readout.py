#!/usr/bin/env python3
"""Tests of pseudo_readout.py on made-up products in the real files' form: what it reads, what it refuses, and the declaration's three rows on experiments made for them.
    python3 -B test_pseudo_readout.py"""
import contextlib
import hashlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pseudo_readout as q  # noqa: E402

pr, pb, c2, sa = q.pr, q.pb, q.c2, q.pb.lb.sa
SETS = 200
N = 205


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def npz(**a):
    f = io.BytesIO()
    np.savez(f, **a)
    return f.getvalue()


def side(v):
    """205 integrals -> a density on the side grid that gives them back."""
    return ((c2.MAP > 0).T @ (v / c2.AREA)).reshape(17, 16)


def smooth(g, n, a):
    i, k = np.divmod(c2.KEEP, 16)
    return a * np.array([np.cos(g.uniform(0, .5) * i + g.uniform(0, .4) * k + g.uniform(0, 6)) * g.normal() for _ in range(n)])


class World:
    """All 1,206 products of two made-up tunes, and the other inputs."""

    def __init__(self, scatter=1.0, offset=0.0):
        g = np.random.default_rng(5)
        self.F, self.S, self.G = 1e-39 * (1 + .5 * np.cos(np.arange(N) / 9)), smooth(g, 5, .01), smooth(g, 3, .02)
        self.w = g.uniform(.2, 1, 100)
        self.tunes, self.toys, self.raw, self.newer = {}, {}, {}, {}
        h = np.random.default_rng(6)
        for t in pb.TUNES:
            f = self.F * (1 + .1 * g.random())
            bands = {b: f * (1 + smooth(g, n, .03 if b == "Flux" else .012)) for b, n in sa.EXPECT.items()}
            self.newer[t] = {b: bands[b] * (1 + smooth(h, 2, .01)) for b in ("MinosEfficiency", "GEANT_Neutron", "GEANT_Pion", "GEANT_Proton")}
            for b, v in self.newer[t].items():                     # and smaller than the older set in a half of the cells
                v[:, :N // 2] = (f + .1 * (bands[b] - f))[:, :N // 2]
            x = self.tunes[t] = pr.Tune(f, bands, self.w / self.w.sum(), f * (1 + .03 * g.normal(size=(50, N))), self.S, self.G, q.views())
            e = g.normal(size=(300, 50)) @ x.R / 7
            for b, z in x.Z.items():
                e += z[g.choice(len(z), size=300, p=x.p[b])]
            true = f * (1 + .02 * g.normal(size=(300, 1)))
            self.toys[t] = true + scatter * e + offset * x.mod.sum(0), true, 2 * g.integers(0, 2, (300, 5)) - 1, g.normal(size=300)
        for m in (m for s in pb.shares(2) for m in s):
            self.raw[m["name"]] = self.product(m)

    @staticmethod
    def beside():
        near = np.exp(-np.abs(np.subtract.outer(np.arange(N), np.arange(N))) / 20)
        return {"run periods": .02 ** 2 * near, "scale factors": .03 ** 2 * near}

    def product(self, m):
        x, role, item = self.tunes[m["truth"]], m["role"], m["item"]
        meta = {"draw": None}
        if role == "toy":
            i = int(item.rpartition("_")[2]) - pb.TOYS[m["truth"]]
            got, true, signs, z = self.toys[m["truth"]]
            meta["draw"] = {"lateral_s": dict(zip(sa.LATERAL_BANDS, map(int, signs[i]))), "normalization_z": float(z[i])}
            return npz(side_xsec=side(got[i]), side_xtrue=side(true[i]), meta=json.dumps(meta))
        v = {"central": x.centre, "seed": x.centre, "clipmean": x.centre * 1.001}.get(role)
        if role == "stat":
            v = x.stat[int(item) - 1]
        if role == "block":
            b, _, i = item.rpartition("_")
            v = (self.newer[m["truth"]] if m["version2"] else x.bands)[b][int(i)]
        return npz(side_xsec=side(v), meta=json.dumps(meta))

    def write(self, d, **change):
        """The files in d; the path and sha256 of the inputs file. ``change``: other values of the inputs file, "raw" for products, "checked" for the check, "clip" for the clipping draws."""
        d = Path(d)

        def put(name, raw):
            (d / name).write_bytes(raw)
            return {"path": name, "sha256": sha(raw)}
        raw = self.raw | change.pop("raw", {})
        checked = {"schema": "p2d-check/1", "verdict": "PASS", "products": 1206, "repeats_run_again": [], "product_sha256": {n: sha(r) for n, r in self.raw.items()}, "pseudo_2d_sha256": c2.sha((q.HERE / "pseudo_2d.py").read_bytes())} | change.pop("checked", {})
        names, parts = sorted(raw), []
        for k in range(2):
            rows, f = ["\t".join(pb.HEAD)], io.BytesIO()
            with tarfile.open(fileobj=f, mode="w") as tar:
                for n in names[k::2]:
                    i = tarfile.TarInfo(f"{n}/out/{n.removesuffix('.again')}.npz")
                    i.size = len(raw[n])
                    tar.addfile(i, io.BytesIO(raw[n]))
                    rows.append("\t".join([n, "t", "r", "i", "PASS", "1", "nid", sha(raw[n]), "-", "-"]))
                rows.append("\t".join([f"other{k}", "t", "r", "i", "STOP " + pb.CRASHED, "1", "nid", "-", "-", "-"]))
            parts.append({"tsv": put(f"part-{k}.tsv", "\n".join(rows).encode()), "tar": put(f"part-{k}.tar", f.getvalue())})
        ends = {b: self.F * v for b, v in zip(sa.LATERAL_BANDS, self.S)}
        cov = npz(f=self.F, bins=c2.KEEP, S_generators=self.G, **{f"part/{n}": np.outer(self.F, self.F) * C for n, C in self.beside().items()}, **{f"block/C_lat_{b}": np.outer(v, v) for b, v in ends.items()}, **change.pop("cov", {}))
        clip = {"ratio": np.full(pr.ALL, 1.01), "truth_shift": np.zeros(pr.ALL), "limit": .05} | change.pop("clip", {})
        inputs = {"schema": "p2d-inputs/1", "status": "TRIAL", "declaration": None, "sets": SETS, "check": put("check.json", json.dumps(checked).encode()), "parts": parts, "covariance": put("cov.npz", cov),
                  "flux_constraint": put("flux.txt", "\n".join(f"Flux {i} {x!r}" for i, x in enumerate(map(float, self.w))).encode()),
                  "clipping": {t: put(f"clip-{t}.npz", npz(ratio=clip["ratio"], truth_shift=clip["truth_shift"], truth_clipped=self.toys[t][1] * np.ones((1, N)) * clip.get("other", 1.), meta=json.dumps(
                      {"schema": "p2d-clip/1", "truth": t, "first_seed": pb.TOYS[t], "mean_log_limit": {"spectra": clip["limit"], "single bins": clip["limit"]}}))) for t in pb.TUNES}} | change
        return d / "inputs.json", put("inputs.json", json.dumps(inputs).encode())["sha256"]


def run(*a):
    """main()'s exit status and what it printed."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        try:
            rc = q.main([str(x) for x in a])
        except SystemExit as e:
            rc = e.code or 0
            out.write(str(e))
    return rc, out.getvalue()


def limits(d, i, h, name="lim.json"):
    rc, said = run("limits", "--inputs", i, "--expect-inputs-sha256", h, "--out", Path(d) / name, "--workers", 1)
    return rc, said


def both(world, d, **change):
    """limits, then read. The reading and the limits."""
    d = Path(d)
    i, h = world.write(d, **change)
    rc, said = limits(d, i, h)
    assert rc == 0, said
    rc, said = run("read", "--inputs", i, "--expect-inputs-sha256", h, "--limits", d / "lim.json", "--expect-limits-sha256", sha((d / "lim.json").read_bytes()), "--out", d / "read.json", "--workers", 1)
    assert rc == 0, said
    return json.loads((d / "read.json").read_text()), json.loads((d / "lim.json").read_text()), said


def as_read(w, t):
    """The made-up tune with the shifts' signs that the program chooses: positive where a shift is largest."""
    x = w.tunes[t]
    up = np.sign([v[np.argmax(np.abs(v * w.F))] for v in w.S])
    return pr.Tune(x.centre, x.bands, x.flux_p, x.stat, up[:, None] * x.lateral, x.models, x.sums)


GOOD = World()
CHANCE = pr.ChanceOfCount()                                        # 3 seconds: once is enough
pr.ChanceOfCount = lambda: CHANCE


class Temp(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)


class Reads(Temp):
    def test_the_same_numbers_as_in_memory(self):
        got, lim, said = both(GOOD, self.d)
        self.assertEqual((got["verdict"], got["status"], got["outcome"]["row"]), ("READ", "TRIAL", "A"))
        self.assertEqual({np.sign(v[np.argmax(np.abs(v * GOOD.F))]) for v in GOOD.S}, {-1, 1})                         # so the choice of the shifts' signs is seen here
        for t in pb.TUNES:
            x = as_read(GOOD, t)
            r, count, g, h = pr.summary(x, *GOOD.toys[t], x.stat)
            np.testing.assert_allclose(got["tunes"][t]["ratio"], r, rtol=1e-9)
            self.assertEqual(got["tunes"][t]["count"], count.tolist())
            v = {n: np.diag(x.M @ (C * np.outer(x.centre, x.centre)) @ x.M.T) for n, C in World.beside().items()}
            un, true, signs, z = GOOD.toys[t]
            miss = np.abs(((un + signs @ x.lat) * (1 + .014 * z[:, None]) - true) @ x.M.T)
            sigma2 = x.variances(x.stat)[2] + x.v_mod + v["run periods"]
            self.assertEqual(got["tunes"][t]["count_beside"], {"with C_A": (miss ** 2 <= sigma2).sum(0).tolist(), "with C_B": (miss ** 2 <= sigma2 + v["scale factors"]).sum(0).tolist()})
            self.assertGreater(np.sum(got["tunes"][t]["count_beside"]["with C_B"]), np.sum(got["tunes"][t]["count_beside"]["with C_A"]))
            np.testing.assert_allclose(got["tunes"][t]["share_of_generators"], h, rtol=1e-9)
            want = pr.limits(pr.simulate(x, pr.SEEDS[t], SETS), pr.ChanceOfCount())
            for n in pr.NAMES:
                self.assertAlmostEqual(lim["tunes"][t]["limits"][n] / want["limits"][n], 1, 8)
            np.testing.assert_allclose(lim["clipping"][t]["shift_over_C_e"], 1e-3 * (x.M @ x.centre) / np.sqrt(x.variances(x.stat)[2]), rtol=1e-6)
            off = (GOOD.toys[t][0] - GOOD.toys[t][1]).mean(0) @ x.M.T
            np.testing.assert_allclose(got["tunes"][t]["mean_offset_over_C_e"], off / np.sqrt(x.variances(x.stat)[2]), rtol=1e-6)
            np.testing.assert_allclose(got["tunes"][t]["mean_offset_over_all"], off / np.sqrt(x.variances(x.stat)[2] + x.v_mod), rtol=1e-6)
            y = pr.Tune(x.centre, x.bands | GOOD.newer[t], x.flux_p, x.stat, x.lateral, x.models, x.sums)
            more = y.variances(y.stat)[2] / x.variances(x.stat)[2]
            np.testing.assert_allclose(got["tunes"][t]["C_e_with_version_2_detector_weights_over_C_e"], more, rtol=1e-9)
            names = got["tunes"][t]["differs_by_more_than_5_percent"]
            self.assertEqual(names, [b for b, v in zip(got["bins"], more) if v > 1.05 or v < .95])
            self.assertTrue(more.max() > 1.05 and more.min() < .95)
            self.assertTrue(0 < len(names) < 235)
            self.assertAlmostEqual(got["tunes"][t]["error_of_k"], pr.error_of_k(x, *GOOD.toys[t][:2], want["mean_r"]), 8)
        self.assertEqual((len(got["bins"]), got["bins"][13:15], got["bins"][30]), (235, ["pT 13", "p-parallel 0"], f"pT {c2.KEEP[0] // 16}, p-parallel {c2.KEEP[0] % 16}"))
        self.assertNotIn("row", said)                              # what it prints holds no result
        self.assertRegex(said, r"^read: written, \d+ products opened, sha256 [0-9a-f]{64}\n$")

    def test_too_much_scatter(self):
        w = World(scatter=1.35)
        got, _, _ = both(w, self.d)
        self.assertEqual(got["outcome"]["row"], "B")
        k = {t: got["tunes"][t]["k"] for t in pb.TUNES}
        self.assertTrue(all(1.25 < x < 1.45 for x in k.values()), k)
        e = got["enlargement"]
        self.assertEqual([e["checks"][t]["with"] for t in pb.TUNES], [k["ar23"], k["g18"]])
        self.assertEqual(e["for_C_A"], max(k.values()))
        self.assertTrue(all(abs(e["checks"][t]["k"] - k[t] / e["checks"][t]["with"]) < .02 for t in pb.TUNES))
        self.assertEqual(e["holds_at_both"], not any(any(c["beyond"].values()) for c in e["checks"].values()))
        self.assertTrue(e["holds_at_both"])
        x, (un, true, signs, z), c = as_read(w, "ar23"), w.toys["ar23"], e["checks"]["ar23"]
        lim = pr.limits(pr.simulate(x, pr.SEEDS["ar23"], SETS, k=c["with"]), CHANCE)
        want = pr.tests(pr.summary(x, un, true, signs, z, x.stat, k=c["with"], scale=c["with"]), lim, CHANCE)
        for n in pr.NAMES:                                         # limits and real set both with everything in C_e larger by k
            self.assertAlmostEqual(c["values"][n] / want["values"][n], 1, 8)
            self.assertAlmostEqual(c["limits"][n] / lim["limits"][n], 1, 8)

    def test_an_enlargement_that_does_not_hold(self):
        """One tune needs a much larger k than the other: checked with the other's, it fails."""
        w = World(scatter=1.35)
        x, (got, true, signs, z) = w.tunes["g18"], w.toys["g18"]
        w.toys["g18"] = true + (got - true) * 1.5, true, signs, z
        for m in (m for s in pb.shares(2) for m in s if m["role"] == "toy" and m["truth"] == "g18"):
            w.raw[m["name"]] = w.product(m)
        got, _, _ = both(w, self.d)
        self.assertFalse(got["enlargement"]["holds_at_both"])

    def test_an_offset(self):
        got, _, _ = both(World(offset=6), self.d)
        self.assertEqual(got["outcome"]["row"], "C")
        self.assertNotIn("enlargement", got)

    def test_clipping_stops_it(self):
        ratio = np.full(pr.ALL, 1.0)
        ratio[0] = 1.3
        got, lim, _ = both(GOOD, self.d, clip={"ratio": ratio})
        self.assertEqual((got["verdict"], lim["verdict"]), ("NOT EVALUATED: clipping",) * 2)
        self.assertEqual(lim["why"], ["g18: a bin of a spectrum is over a limit", "ar23: a bin of a spectrum is over a limit"])
        self.assertNotIn("outcome", got)

    def test_the_clipping_s_mean(self):
        for x, stops in ((1.04, False), (1.06, True)):             # both beyond the noise limit
            (self.d / str(x)).mkdir()
            got, lim, _ = both(GOOD, self.d / str(x), clip={"ratio": np.full(pr.ALL, x), "limit": .02})
            self.assertEqual(lim["verdict"], "NOT EVALUATED: clipping" if stops else "LIMITS")
            self.assertEqual(lim["why"], [f"{t}: the mean over the {n} is over its limit" for t in pb.TUNES for n in ("spectra", "single bins")] if stops else [])
            for t in pb.TUNES:
                self.assertEqual({(round(e["e^m"], 9), e["beyond_noise"], e["stops"]) for e in lim["clipping"][t]["mean"].values()}, {(x, True, stops)})
            self.assertEqual(got["verdict"], "NOT EVALUATED: clipping" if stops else "READ")

    def test_clipping_leaves_a_bin_out(self):
        ratio = np.full(pr.ALL, 1.0)
        ratio[100] = 1.3
        got, lim, _ = both(GOOD, self.d, clip={"ratio": ratio})
        self.assertEqual([lim["clipping"][t]["left_out"] for t in pb.TUNES], [[100], [100]])
        self.assertFalse(got["tunes"]["g18"]["used"][100])
        for t in pb.TUNES:
            self.assertEqual(lim["clipping"][t]["ratio"], ratio.tolist())
            self.assertEqual(got["tunes"][t]["limits"], lim["tunes"][t]["limits"])
        x, used = as_read(GOOD, "g18"), np.arange(pr.ALL) != 100
        r = pr.summary(x, *GOOD.toys["g18"], x.stat)[0]
        want = pr.limits(pr.simulate(x, pr.SEEDS["g18"], SETS), CHANCE, used)
        for n in pr.NAMES:
            self.assertAlmostEqual(lim["tunes"]["g18"]["limits"][n] / want["limits"][n], 1, 8)
        self.assertAlmostEqual(lim["tunes"]["g18"]["mean_r"], want["mean_r"], 10)
        self.assertAlmostEqual(got["tunes"]["g18"]["k"], np.sqrt(r[30:][used[30:]].mean() / lim["tunes"]["g18"]["mean_r"]), 8)

    def test_the_truth_s_own_shift_is_taken_off(self):
        x = GOOD.tunes["g18"]
        _, lim, _ = both(GOOD, self.d, clip={"truth_shift": 1e-3 * x.M @ x.centre})
        self.assertLess(np.abs(lim["clipping"]["g18"]["shift_over_C_e"]).max(), 1e-9)


class Refuses(Temp):
    def stops(self, why, **change):
        i, h = GOOD.write(self.d, **change)
        rc, said = limits(self.d, i, h)
        self.assertNotEqual(rc, 0)
        self.assertIn(why, said)
        self.assertFalse((self.d / "lim.json").exists())

    def test_inputs(self):
        self.stops("a REAL reading needs", status="REAL")
        self.stops("a REAL reading needs", status="REAL", sets=pr.SETS)
        self.stops("a REAL reading needs", status="REAL", declaration=self.put("d.md", b"bound"))
        self.stops("not p2d-inputs/1", status="OTHER")
        self.stops("not p2d-inputs/1", sets=199)
        self.stops("has keys", more=1)
        self.stops("the declaration", declaration={"path": "check.json", "sha256": "0" * 64})
        i, h = GOOD.write(self.d)
        self.assertIn("isn't at its sha256", limits(self.d, i, "0" * 64)[1])

    def test_the_check_of_the_products(self):
        self.stops("isn't a PASS", checked={"verdict": "FAIL"})
        self.stops("isn't a PASS", checked={"products": 1205})
        self.stops("isn't a PASS", checked={"products": 1205, "product_sha256": dict(list({n: sha(r) for n, r in GOOD.raw.items()}.items())[1:])})
        self.stops("made by another program", checked={"pseudo_2d_sha256": "0" * 64})

    def test_products(self):
        self.stops("isn't the checked product", raw={"p2d_g18_stat_7": GOOD.raw["p2d_g18_stat_8"]})
        self.stops("exactly the checked products", raw={"p2d_g18_stat_51": GOOD.raw["p2d_g18_stat_8"]})
        same = {"p2d_g18_stat_7": GOOD.raw["p2d_g18_stat_8"]}
        self.stops("two replicas are equal", raw=same, checked={"product_sha256": {n: sha(r) for n, r in (GOOD.raw | same).items()}})

    def test_a_real_reading_needs_the_run_periods(self):
        with mock.patch.object(pr, "SETS", SETS):
            real = dict(status="REAL", declaration=self.put("d.md", b"bound"))
            self.stops("a REAL reading needs the bound declaration", **real)                 # another text than the bound one
            self.enterContext(mock.patch.object(q, "DECLARATION", sha(b"bound")))
            with mock.patch.object(World, "beside", staticmethod(lambda: {"run periods": np.zeros((N, N)), "scale factors": np.eye(N)})):
                self.stops("the run periods and the carried-over", **real)
            i, h = GOOD.write(self.d, **real)
            self.assertEqual(limits(self.d, i, h)[0], 0)
            self.assertEqual(json.loads((self.d / "lim.json").read_text())["status"], "REAL")

    def test_the_seed_check(self):
        other = {"p2d_ar23_seed_T": GOOD.raw["p2d_ar23_stat_1"]}
        self.stops("ar23: the seed check failed", raw=other, checked={"product_sha256": {n: sha(r) for n, r in (GOOD.raw | other).items()}})

    def test_other_truths_than_the_clipping_draws(self):
        i, h = GOOD.write(self.d, clip={"other": 1.00001})
        self.assertEqual(limits(self.d, i, h)[0], 0)
        rc, said = run("read", "--inputs", i, "--expect-inputs-sha256", h, "--limits", self.d / "lim.json", "--expect-limits-sha256", sha((self.d / "lim.json").read_bytes()), "--out", self.d / "r.json", "--workers", 1)
        self.assertEqual((rc, (self.d / "r.json").exists()), (2, False))
        self.assertIn("aren't the ones of the clipping draws", said)

    def test_a_product_twice(self):
        i, _ = GOOD.write(self.d)
        d = json.loads(i.read_text())
        d["parts"].append(d["parts"][0])
        i.write_text(json.dumps(d))
        self.assertIn("is there twice", limits(self.d, i, sha(i.read_bytes()))[1])

    def test_a_repeat_run_again(self):
        """On its first run's node in one part, and once more in another part: only if the check names it, and then the one that the check names."""
        n = "p2d_g18_central_T.again"
        old = npz(x=np.arange(3))
        for named, more, at in (([n], None, 0), ([n], None, 9), ([], "is there twice", 0), (["p2d_g18_central_T"], "isn't a repeat", 0)):
            i, _ = GOOD.write(self.d, checked={"repeats_run_again": named})
            d, f = json.loads(i.read_text()), io.BytesIO()
            with tarfile.open(fileobj=f, mode="w") as tar:
                info = tarfile.TarInfo(f"{n}/out/{n.removesuffix('.again')}.npz")
                info.size = len(old)
                tar.addfile(info, io.BytesIO(old))
            row = "\t".join([n, "t", "r", "i", "PASS", "1", "nid", sha(old), "-", "-"])
            d["parts"].insert(at, {"tsv": self.put("more.tsv", ("\t".join(pb.HEAD) + "\n" + row).encode()), "tar": self.put("more.tar", f.getvalue())})
            i.write_text(json.dumps(d))
            if more:
                self.assertIn(more, limits(self.d, i, sha(i.read_bytes()))[1])
            else:
                files = q.Files(i, sha(i.read_bytes()))
                self.assertEqual(files.where[n].extractfile(f"{n}/out/{n.removesuffix('.again')}.npz").read(), GOOD.raw[n])                 # the counted one, not ``old``

    def test_a_shift_with_more_than_one_direction(self):
        i, _ = GOOD.write(self.d)
        a = c2.arrays((self.d / "cov.npz").read_bytes())
        a["block/C_lat_BeamAngleX"] = a["block/C_lat_BeamAngleX"] + 1e-6 * np.diag(GOOD.F ** 2)
        raw = npz(**a)
        self.stops("isn't one pair of ends", covariance=self.put("cov2.npz", raw))
        a = c2.arrays((self.d / "cov.npz").read_bytes()) | {"bins": np.arange(N)}
        self.stops("other bins", covariance=self.put("cov3.npz", npz(**a)))

    def put(self, name, raw):
        (self.d / name).write_bytes(raw)
        return {"path": name, "sha256": sha(raw)}

    def test_clipping_draws_of_the_other_tune(self):
        i, _ = GOOD.write(self.d)
        d = json.loads(i.read_text())
        self.stops("another form", clipping=dict(zip(pb.TUNES, reversed(d["clipping"].values()))))
        a = c2.arrays((self.d / "clip-g18.npz").read_bytes())
        for change in ({"truth": "ar23"}, {"first_seed": 1}, {"schema": "x"}):
            raw = npz(**a | {"meta": json.dumps(json.loads(str(a["meta"])) | change)})
            self.stops("g18: the clipping draws have another form", clipping=d["clipping"] | {"g18": self.put("other.npz", raw)})

    def test_limits_open_no_experiment(self):
        i, h = GOOD.write(self.d)
        with mock.patch.object(q.Files, "product", autospec=True, side_effect=q.Files.product) as f:
            self.assertEqual(limits(self.d, i, h)[0], 0)
        names = {c.args[1] for c in f.call_args_list}
        self.assertEqual(len(names), 2 * (1 + 1 + 175 + 50 + 1))
        self.assertFalse([n for n in names if "_toy_" in n])
        with mock.patch.object(q.Files, "clipping", lambda self, t, x: self.product("p2d_g18_toy_all_4821000") and {"stop": ["x"]}):
            self.assertIn("opened before the limits exist", limits(self.d, i, h, "other.json")[1])

    def test_the_reading_needs_its_own_limits(self):
        i, h = GOOD.write(self.d)
        limits(self.d, i, h)
        lim = json.loads((self.d / "lim.json").read_text())

        def read(change, pin=None):
            raw = json.dumps(lim | change).encode()
            (self.d / "l2.json").write_bytes(raw)
            rc, said = run("read", "--inputs", i, "--expect-inputs-sha256", h, "--limits", self.d / "l2.json", "--expect-limits-sha256", pin or sha(raw), "--out", self.d / "r.json", "--workers", 1)
            self.assertNotEqual(rc, 0)
            self.assertFalse((self.d / "r.json").exists())
            return said
        self.assertIn("isn't at its sha256", read({}, "0" * 64))
        for change in ({"inputs_sha256": "0" * 64}, {"code_sha256": {}}, {"sets": 1}, {"schema": "x"}):
            self.assertIn("other inputs or by another program", read(change))
        other = json.loads(json.dumps(lim["tunes"]))
        other["ar23"]["first_sets_sha256"] = "0" * 64
        self.assertIn("ar23: the simulated sets don't come out again", read({"tunes": other}))

    def test_nothing_is_overwritten(self):
        i, h = GOOD.write(self.d)
        (self.d / "lim.json").write_text("old")
        self.assertIn("STOP Refused", limits(self.d, i, h)[1])       # before the work, not after it
        self.assertEqual((self.d / "lim.json").read_text(), "old")

    def test_drawn_steps(self):
        i, h = GOOD.write(self.d)
        files = q.Files(i, h)
        files.truths = {t: x[1] for t, x in GOOD.toys.items()}
        real = files.product
        for part, value in (("lateral_s", {b: 0 for b in sa.LATERAL_BANDS}), ("normalization_z", 0.5)):
            files.product = lambda n, part=part, value=value: (lambda a, m: (a, {"draw": m["draw"] | {part: value}}))(*real(n))
            with self.assertRaisesRegex(q.Refused, "drawn steps"):
                files.experiments("g18")


class Seeds(unittest.TestCase):
    def test_new_and_all_different(self):
        self.assertEqual(len(set(pr.SEEDS.values())), 4)
        self.assertFalse(set(pr.SEEDS.values()) & {s + k for t in pb.TUNES for s in range(pb.TOYS[t], pb.TOYS[t] + 300) for k in (0, 10_000_000, 20_000_000, 30_000_000)})


if __name__ == "__main__":
    unittest.main()
