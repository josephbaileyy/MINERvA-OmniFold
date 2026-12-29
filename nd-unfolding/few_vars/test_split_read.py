#!/usr/bin/env python3
"""Tests of split_read.py on made-up numbers: no real input, no unfold.

    python3 -I -B test_split_read.py"""
import contextlib
import hashlib
import io
import json
import re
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
    """The numbers and the outcome, from rows made up here."""
    def rows(self, share, shift=0.26, scatter=False, n=20000, extra=0.0, seed=1):
        """``share``: the simulation's part of what isn't the shift's. ``scatter``: the trees' scatter is in every run once, new each time, instead of a shift that adds."""
        rng, out = np.random.default_rng(seed), {}
        for g, size in (("cells", 16), ("bins", 205)):
            c = np.full(size, 10.0)
            draw = lambda w: rng.normal(size=(n, size)) * np.sqrt(w)  # noqa: E731
            d, s, j, e = draw((1 - shift) * (1 - share)), draw((1 - shift) * share), draw(shift), draw(extra)
            out[g] = S.compare(c + d + s + j + e, *((c + d + draw(shift), c + s + draw(shift), c + draw(shift)) if scatter else (c + d, c + s, c + j)), c)
        return out["cells"], out["bins"]

    def test_the_numbers_are_those_of_a_plain_calculation(self):
        rng = np.random.default_rng(3)
        full, d, s, j = (rng.normal(size=(n, 2)) + 5 for n in (7, 7, 7, 4))
        c = np.array([5.0, 6.0])
        got = S.compare(full, d, s, j, c)
        for i in range(2):
            v = [sum((x - sum(y[:, i]) / len(y)) ** 2 for x in y[:, i]) / (len(y) - 1) for y in (full, d, s, j, full[:4] - d[:4] - s[:4] - j + 2 * c)]
            flat = {k: x[i] for k, x in got.items() if not isinstance(x, dict)} | {f"{k}/{n}": x[i] for k, y in got.items() if isinstance(y, dict) for n, x in y.items()}
            for k, want in (("V", v[0]), ("V_data", v[1]), ("V_simulation", v[2]), ("V_shift", v[3]), ("R", (v[1] + v[2] + v[3]) / v[0]), ("R2", (v[1] + v[2] - v[3]) / v[0]),
                            ("share_data/R", v[1] / v[0]), ("share_simulation/R", v[2] / v[0]), ("share_shift/R", v[3] / v[0]), ("share_remainder", v[4] / v[0]),
                            ("share_data/R2", (v[1] - v[3]) / v[0]), ("share_simulation/R2", (v[2] - v[3]) / v[0]), ("share_shift/R2", v[3] / v[0])):
                self.assertAlmostEqual(flat[k], want, places=12)

    def test_the_outcomes_of_each_reading(self):
        """Many replicas, so that chance plays no part."""
        for scatter, name in ((False, "R"), (True, "R2")):
            for share, word in ((0.8, "recommend a larger"), (0.1, "would help little"), (0.5, "without a recommendation")):
                r = self.rows(share, scatter=scatter)
                v = S.verdict(*r)
                self.assertEqual(v["readings_that_hold"], [name])
                self.assertIn(word, v["outcome"])
                self.assertEqual("the trees' scatter is in every run once" in v["outcome"], scatter)
                self.assertAlmostEqual(v["median_share_of_the_simulation_in_the_sixteen_cells"][name], share * 0.74, delta=0.02)
                if not scatter:
                    self.assertLess(r[0]["share_remainder"].max(), 1e-20)            # parts that simply add leave nothing over
        v = S.verdict(*self.rows(0.8, extra=0.9))                                    # a part that belongs to none of the three
        self.assertEqual((v["readings_that_hold"], v["median_share_of_the_simulation_in_the_sixteen_cells"]), ([], {}))
        self.assertIn("neither reading holds", v["outcome"])
        self.assertIn("no recommendation", v["outcome"])

    def test_both_readings(self):
        """With a tiny shift both hold: one answer if both give the same, none if they don't."""
        v = S.verdict(*self.rows(0.8, shift=0.01))
        self.assertEqual((v["readings_that_hold"], v["outcome"]), (["R", "R2"], S.advice(0.8)))
        v = S.verdict(*self.rows(0.512, shift=0.016))                                # 0.504 by the one and 0.488 by the other
        self.assertEqual((v["readings_that_hold"], "different answers" in v["outcome"], "without a recommendation" in v["outcome"]), (["R", "R2"], True, True))

    def test_the_edges_of_the_advice(self):
        for share, word in ((0.5, "we recommend"), (0.4999, "both numbers"), (0.2501, "both numbers"), (0.25, "a larger simulated sample would help little"), (-0.1, "a larger simulated sample would help little")):
            self.assertTrue(S.advice(share).startswith(word), share)

    def test_each_limit_alone(self):
        def flat(n, **other):
            return {"R": np.full(n, 3.0), "R2": np.full(n, 3.0), "share_simulation": {"R": np.full(n, 0.6), "R2": np.full(n, 0.6)}} | {k: np.full(n, v) for k, v in other.items()}
        for name, inside, outside in (("R", (0.37, 0.085, 0.034, 38), (0.39, 0.095, 0.036, 39)), ("R2", (0.60, 0.135, 0.054, 88), (0.62, 0.145, 0.056, 89))):
            for at in (inside, outside):
                for case in range(4):
                    c, b = flat(16, **{name: 1.0}), flat(205, **{name: 1.0})
                    if case == 0:
                        c[name][3] = 1 + at[0]
                    elif case == 1:
                        c[name][:] = 1 + at[1]
                    elif case == 2:
                        b[name][:] = 1 - at[2]
                    else:
                        b[name][:at[3]] = 1.16
                    v = S.verdict(c, b)
                    ok = [x["holds"] for k, x in v["limits"].items() if f"{name} - 1" in k]
                    self.assertEqual(ok, [at is inside or i != case for i in range(4)], (name, case))
                    self.assertEqual(v["readings_that_hold"], [name] if at is inside else [])


class Files(unittest.TestCase):
    """The whole program on four archives with made-up cross sections in version 2's own formats, few replicas."""
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.addCleanup(setattr, S, "N", S.N)
        self.addCleanup(setattr, S, "N_SHIFT", S.N_SHIFT)
        S.N, S.N_SHIFT = 8, 4
        rng = np.random.default_rng(5)
        self.grids = S.binnings()
        self.base = rng.random(uc.UNION_SHAPE) + 1
        self.dev = {(h, b): rng.normal(size=uc.UNION_SHAPE) * (0.02 if h == "shift" else 0.05) for h in S.KINDS for b in range(1, 9)}
        x = {k: np.array([g.project(self.base + sum(self.dev[h, b] for h in S.KINDS)) for b in range(1, 9)]) for k, g in self.grids.items()}
        c = {k: g.project(self.base) for k, g in self.grids.items()}
        self.scale = 1 + 0.01 * rng.random(205)
        full = {k: np.concatenate([v, np.ones((1992, v.shape[1]))]) for k, v in x.items()}
        self.inputs = {"projection": npz(**{"M205/X_stat": full["bins"] * self.scale, "M205/f": c["bins"] * self.scale, "M205/g": c["bins"]}), "assembly": npz(X_stat=full["cells"], f=c["cells"])}
        self.runs = [[f"{h}_b{b}_j-" for b in range(2 * k + 1, 2 * k + 3) for h in ("data", "simulation")] + [f"shift_b-_j{k + 101}"] for k in range(4)]

    def files(self, name, u, kind, b):
        """One run's folder: the product on the fine grid and the side file on version 2's union grid, linked as version 2's are."""
        vol = common.volume(uc.UNION_EDGES)
        fine = np.zeros(uc.FINE_SHAPE)
        np.add.at(fine, common.union_to_fine_pt(uc.UNION_EDGES, uc.FINE_EDGES), u * vol)
        product = {"xsec_flat": (fine / common.volume(uc.FINE_EDGES)).ravel(), "meta": np.array("{}")}
        side = {**{f"union_edges_{i}": e for i, e in enumerate(uc.UNION_EDGES)}, "union_xsec": u, "meta": np.array(json.dumps(
            {"schema": common.SCHEMA_UNION, "definition": "139", "product_identity_sha256": common.product_identity_sha256(product)}))}
        p, s = npz(**product), npz(**side)
        r = {"verdict": "PASS", "variables": list(uc.AXES), "product": {"sha256": sha(p)}, "union": {"sha256": sha(s)}, "w_sha256": "w" + name, "code_sha256": {"a.py": "1"},
             "replica": {"replica": None, "varied": [], "shift": b + 100} if kind == "shift" else {"replica": b, **({"varied": S.KINDS[kind], "shift": "none"} if kind else {})},
             "controls": {"released": {"pass": True}, "xsec": {"pass": True}, "streams": {"pass": True}, "seeds": {"pass": True}}}
        return r, {f"product/{name}.npz": p, "record.union.npz": s, "log.txt": b"x"}

    def home(self, change=None):
        home = self.d / f"home-{len(list(self.d.iterdir()))}"
        home.mkdir()
        for k, names in enumerate(self.runs):
            with open(home / f"part-{k}.tsv", "w") as t, tarfile.open(home / f"part-{k}.tar", "w") as tar:
                t.write("head\n")
                for n in [*names, S.CHECK]:
                    h, b = (None, 1) if n == S.CHECK else ("shift", int(n[-3:]) - 100) if n.startswith("shift") else (n.split("_")[0], int(n.split("_")[1][1:]))
                    u = self.base + (self.dev[h, b] if h else sum(self.dev[x, 1] for x in S.KINDS))
                    r, more = self.files(n, u, h, b)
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
        self.assertEqual((rc, doc["status"], doc["replicas"], doc["shifts"], doc["page_sha256"], doc["addendum_1_sha256"]), (0, "PRELIMINARY", 8, 4, S.PAGE, S.ADDENDUM))
        for g, scale in (("cells", 1.0), ("bins", self.scale)):
            grid = self.grids[g]
            for h, key in (("data", "V_data"), ("simulation", "V_simulation"), ("shift", "V_shift")):
                want = np.var([grid.project(self.base + self.dev[h, b]) * scale for b in range(1, 5 if h == "shift" else 9)], axis=0, ddof=1)
                np.testing.assert_allclose(doc[g][key], want, rtol=1e-9)
            self.assertLess(max(doc[g]["share_remainder"]), 1e-18)
            self.assertLess(max(map(abs, doc[g]["remainder_mean_over_sigma"])), 1e-9)      # these made-up sources simply add
        self.assertEqual(len(re.findall(r"^R\d\d .* 0\.000 +-?0\.000$", text, re.M)), 16)    # the page wants the remainder printed for each cell
        self.assertRegex(text, r"\n205 bins, medians: R \S+  R2 \S+  remainder's variance/V 0\.000  remainder's \|mean\|/sigma 0\.000\n")
        self.assertEqual(text.count("\nR"), 16 * (1 + len(doc["readings_that_hold"])))
        for g in ("cells", "bins"):
            for k in ("share_data", "share_simulation", "share_shift"):
                self.assertEqual(list(doc[g][k]), doc["readings_that_hold"])
        self.assertIn("outcome: " + doc["outcome"], text)

    def test_it_stops(self):
        def on(name, f):
            return lambda n, r, more: f(r, more) if n == name else None
        x, j = "simulation_b3_j-", "shift_b-_j102"
        other = self.files(x, self.base * 1.5, "simulation", 3)[1]
        joint = {n: self.files(n, self.base + self.dev["data", 3] + self.dev["simulation", 3], n.split("_")[0], 3) for n in (x, "data_b3_j-")}

        def same(n, r, more):                                                        # both are silently the joint replica
            if n in joint:
                r.update(joint[n][0])
                more.update(joint[n][1])
        for why, change in (("a run didn't pass", on(x, lambda r, m: "exit 1")), ("other streams", on(x, lambda r, m: r["replica"].update(varied=["data"]))),
                            ("another replica", on(x, lambda r, m: r["replica"].update(replica=4))), ("another shift", on(x, lambda r, m: r["replica"].update(shift=103))),
                            ("another shift", on(j, lambda r, m: r["replica"].update(shift=103))), ("other streams", on(j, lambda r, m: r["replica"].update(varied=["data"]))), ("are equal for b = [3]", same),
                            ("wasn't compared", on(x, lambda r, m: r["controls"]["streams"].update({"pass": False}))), ("wasn't compared", on(j, lambda r, m: r["controls"]["seeds"].update({"pass": False}))), ("not the run in the table", on(x, lambda r, m: r.update(w_sha256="z"))),
                            ("no passed run", on(x, lambda r, m: r.update(verdict="FAIL"))), ("different programs", on(x, lambda r, m: r.update(code_sha256={"a.py": "2"}))),
                            ("sha256", on(x, lambda r, m: m.update({"record.union.npz": other["record.union.npz"]}))), ("isn't version 2's", on(S.CHECK, lambda r, m: r["controls"]["xsec"].update({"pass": False})))):
            with self.assertRaises(SystemExit) as e:
                self.read(self.home(change))
            self.assertIn(why, str(e.exception))
        twice = self.home()
        with tarfile.open(twice / "part-1.tar", "a") as tar:
            m = tarfile.TarInfo(f"{x}/record.json")
            m.size = 2
            tar.addfile(m, io.BytesIO(b"{}"))
        with self.assertRaises(SystemExit) as e:
            self.read(twice)
        self.assertIn("is in the archive twice", str(e.exception))
        moved = dict(np.load(io.BytesIO(self.inputs["assembly"])))
        moved["X_stat"][0, 5] *= 1 + 1e-6
        with self.assertRaises(SystemExit) as e:
            self.read(self.home(), assembly=npz(**moved))
        self.assertIn("replica 1 differs from version 2's first row in the cells", str(e.exception))
        whole = [list(x) for x in self.runs]
        for lost in (-1, 0):                                                         # a shift-only run, a data-only run
            self.runs = [list(x) for x in whole]
            self.runs[3].pop(lost)
            with self.assertRaises(SystemExit) as e:
                self.read(self.home())
            self.assertIn("not 8 runs with the data, 8 with the simulation and 4 with the shift alone", str(e.exception))


if __name__ == "__main__":
    unittest.main()
