#!/usr/bin/env python3
"""Tests of split_read.py on made-up numbers: no real input, no unfold.

    python3 -I -B test_split_read.py"""
import contextlib
import hashlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import split_read as S  # noqa: E402

uc, common = S.uc, S.uc.common
sha = lambda b: hashlib.sha256(b).hexdigest()


def npz(**arrays):
    b = io.BytesIO()
    np.savez(b, **arrays)
    return b.getvalue()


class Sums(unittest.TestCase):
    """The page's numbers and its outcome, from rows made up here."""
    def rows(self, share, n=S.N, extra=0.0, seed=1):
        rng, out = np.random.default_rng(seed), {}
        for g, size in (("cells", 16), ("bins", 205)):
            c = np.full(size, 10.0)
            d, s, e = (rng.normal(size=(n, size)) * w for w in (np.sqrt(1 - share), np.sqrt(share), extra))
            out[g] = S.compare(c + d + s + e, c + d, c + s, c)
        return out

    def test_the_numbers_are_those_of_a_plain_calculation(self):
        rng = np.random.default_rng(3)
        full, d, s = (rng.normal(size=(7, 2)) + 5 for _ in range(3))
        c, got = np.array([5.0, 6.0]), None
        got = S.compare(full, d, s, c)
        for i in range(2):
            v = [sum((x - sum(y[:, i]) / 7) ** 2 for x in y[:, i]) / 6 for y in (full, d, s, full - d - s + c)]
            for k, want in (("V", v[0]), ("R", (v[1] + v[2]) / v[0]), ("share_data", v[1] / v[0]), ("share_simulation", v[2] / v[0]), ("share_remainder", v[3] / v[0])):
                self.assertAlmostEqual(got[k][i], want, places=12)

    def test_the_outcomes(self):
        for share, word in ((0.7, "recommend a larger"), (0.1, "would help little"), (0.375, "without a recommendation")):
            r = self.rows(share, n=20000)                                            # many replicas: chance plays no part
            v = S.verdict(r["cells"], r["bins"])
            self.assertTrue(v["they_add_up"])
            self.assertIn(word, v["outcome"])
            self.assertAlmostEqual(v["median_share_of_the_simulation_in_the_sixteen_cells"], share, delta=0.02)
            self.assertLess(r["cells"]["share_remainder"].max(), 1e-20)              # sources that simply add leave nothing over
        r = self.rows(0.7, n=20000, extra=0.7)
        v = S.verdict(r["cells"], r["bins"])                                         # a part that belongs to neither side: no share and no recommendation
        self.assertEqual((v["they_add_up"], v["median_share_of_the_simulation_in_the_sixteen_cells"]), (False, None))
        self.assertIn("no recommendation", v["outcome"])
        self.assertAlmostEqual(float(np.median(r["cells"]["share_remainder"])), 0.49 / 1.49, delta=0.02)

    def test_each_limit_alone(self):
        flat = lambda n, r=1.0: {"R": np.full(n, r), "share_simulation": np.full(n, 0.6)}
        self.assertTrue(S.verdict(flat(16), flat(205))["they_add_up"])
        for case in range(4):
            c, b = flat(16), flat(205)
            if case == 0:
                c["R"][3] = 1.31
            elif case == 1:
                c["R"][:] = 1.08
            elif case == 2:
                b["R"][:] = 0.96
            else:
                b["R"][:21] = 1.16
            v = S.verdict(c, b)
            self.assertEqual([x["holds"] for x in v["limits"].values()], [i != case for i in range(4)], case)
            self.assertFalse(v["they_add_up"])
        b = flat(205)
        b["R"][:20] = 1.16                                                           # twenty are allowed
        self.assertTrue(S.verdict(flat(16), b)["they_add_up"])


class Files(unittest.TestCase):
    """The whole program on four archives with made-up cross sections in version 2's own formats, few replicas."""
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.addCleanup(setattr, S, "N", S.N)
        S.N = 8
        rng = np.random.default_rng(5)
        self.grids = S.binnings()
        self.base = rng.random(uc.UNION_SHAPE) + 1
        self.dev = {(h, b): rng.normal(size=uc.UNION_SHAPE) * 0.05 for h in S.HALVES for b in range(1, 9)}
        x = {k: np.array([g.project(self.base + self.dev["data", b] + self.dev["simulation", b]) for b in range(1, 9)]) for k, g in self.grids.items()}
        c = {k: g.project(self.base) for k, g in self.grids.items()}
        self.scale = 1 + 0.01 * rng.random(205)
        full = {k: np.concatenate([v, np.ones((1992, v.shape[1]))]) for k, v in x.items()}
        self.inputs = {"projection": npz(**{"M205/X_stat": full["bins"] * self.scale, "M205/f": c["bins"] * self.scale, "M205/g": c["bins"]}), "assembly": npz(X_stat=full["cells"], f=c["cells"])}
        self.runs = [[f"{h}_b{b}_j{b + 100}" for b in range(2 * k + 1, 2 * k + 3) for h in S.HALVES] for k in range(4)]

    def files(self, name, u, varied, b):
        """One run's folder: the product on the fine grid and the side file on version 2's union grid, linked as version 2's are."""
        vol = common.volume(uc.UNION_EDGES)
        fine = np.zeros(uc.FINE_SHAPE)
        np.add.at(fine, common.union_to_fine_pt(uc.UNION_EDGES, uc.FINE_EDGES), u * vol)
        product = {"xsec_flat": (fine / common.volume(uc.FINE_EDGES)).ravel(), "meta": np.array("{}")}
        side = {**{f"union_edges_{i}": e for i, e in enumerate(uc.UNION_EDGES)}, "union_xsec": u, "meta": np.array(json.dumps(
            {"schema": common.SCHEMA_UNION, "definition": "139", "product_identity_sha256": common.product_identity_sha256(product)}))}
        p, s = npz(**product), npz(**side)
        r = {"verdict": "PASS", "variables": list(uc.AXES), "product": {"sha256": sha(p)}, "union": {"sha256": sha(s)}, "w_sha256": "w" + name, "code_sha256": {"a.py": "1"},
             "replica": {"replica": b, **({"varied": varied} if varied else {})}, "controls": {"released": {"pass": True}, "xsec": {"pass": True}}}
        return r, {f"product/{name}.npz": p, "record.union.npz": s, "log.txt": b"x"}

    def home(self, change=None):
        home = self.d / f"home-{len(list(self.d.iterdir()))}"
        home.mkdir()
        for k, names in enumerate(self.runs):
            with open(home / f"part-{k}.tsv", "w") as t, tarfile.open(home / f"part-{k}.tar", "w") as tar:
                t.write("head\n")
                for n in [*names, S.CHECK]:
                    h, b = (n.split("_")[0], int(n.split("_")[1][1:])) if n != S.CHECK else (None, 1)
                    u = self.base + (self.dev[h, b] if h else self.dev["data", 1] + self.dev["simulation", 1])
                    r, more = self.files(n, u, S.HALVES.get(h), b)
                    state = "PASS"
                    if change:
                        state = change(n, r, more) or state
                    if h:
                        t.write("\t".join([n, h, state, "9", "w" + n]) + "\n")
                    for f, raw in {"record.json": json.dumps(r).encode(), **more}.items():
                        m = tarfile.TarInfo(f"{n}/{f}")
                        m.size = len(raw)
                        tar.addfile(m, io.BytesIO(raw))
        return home

    def read(self, home, **other):
        args = []
        for k, raw in {**self.inputs, **other}.items():
            f = self.d / f"{k}.npz"
            f.write_bytes(raw)
            args += [f"--{k}", str(f), sha(self.inputs[k] if k not in other else raw)]
        out = home / "out.json"
        with contextlib.redirect_stdout(io.StringIO()) as text:
            rc = S.main(["--home", str(home), *args, "--out", str(out)])
        return rc, json.loads(out.read_text()), text.getvalue()

    def test_from_the_archives_to_the_table(self):
        rc, doc, text = self.read(self.home())
        self.assertEqual((rc, doc["status"], doc["replicas"], doc["page_sha256"]), (0, "PRELIMINARY", 8, S.PAGE))
        for g, scale in (("cells", 1.0), ("bins", self.scale)):
            grid = self.grids[g]
            for h, key in (("data", "V_data"), ("simulation", "V_simulation")):
                want = np.var([grid.project(self.base + self.dev[h, b]) * scale for b in range(1, 9)], axis=0, ddof=1)
                np.testing.assert_allclose(doc[g][key], want, rtol=1e-9)
            self.assertLess(max(doc[g]["share_remainder"]), 1e-18)
        self.assertEqual(text.count("\nR"), 16)
        self.assertIn("outcome: " + doc["outcome"], text)

    def test_it_stops(self):
        def on(name, f):
            return lambda n, r, more: f(r, more) if n == name else None
        x = "simulation_b3_j103"
        other = self.files(x, self.base * 1.5, None, 3)[1]
        for why, change in (("a run didn't pass", on(x, lambda r, m: "exit 1")), ("other streams", on(x, lambda r, m: r["replica"].update(varied=["data"]))),
                            ("another replica", on(x, lambda r, m: r["replica"].update(replica=4))), ("not the run in the table", on(x, lambda r, m: r.update(w_sha256="z"))),
                            ("no passed run", on(x, lambda r, m: r.update(verdict="FAIL"))), ("different programs", on(x, lambda r, m: r.update(code_sha256={"a.py": "2"}))),
                            ("sha256", on(x, lambda r, m: m.update({"record.union.npz": other["record.union.npz"]}))), ("isn't version 2's", on(S.CHECK, lambda r, m: r["controls"]["xsec"].update({"pass": False})))):
            with self.assertRaises(SystemExit) as e:
                self.read(self.home(change))
            self.assertIn(why, str(e.exception))
        moved = dict(np.load(io.BytesIO(self.inputs["assembly"])))
        moved["X_stat"][0, 5] *= 1 + 1e-6
        with self.assertRaises(SystemExit) as e:
            self.read(self.home(), assembly=npz(**moved))
        self.assertIn("replica 1 differs from version 2's first row in the cells", str(e.exception))
        self.runs[3].pop()
        with self.assertRaises(SystemExit) as e:
            self.read(self.home())
        self.assertIn("not 8 runs of each half", str(e.exception))


if __name__ == "__main__":
    unittest.main()
