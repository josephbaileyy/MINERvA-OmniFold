#!/usr/bin/env python3
"""Tests of pseudo_ibu_batch.py. A stand-in for pseudo_ibu.py (this file, called as a program) writes made-up products in no time.
    python3 -B test_pseudo_ibu_batch.py"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "few_vars")]
import pseudo_ibu_batch as p  # noqa: E402
import test_pseudo_batch as tb  # noqa: E402

pb, p2d, put = p.pb, p.p2d, tb.put
WORLD, GOOD, SECRET = tb.WORLD, {}, tb.SECRET                       # every made-up cross section holds SECRET: nothing may print it


def drawn_of(m):
    """The same for both methods' products."""
    s = pb.seeds_of(m)
    name = f"{m['truth']}{m['role']}{m['item']}"
    return s and {"seeds": s, "numbers_sha256": {"simulation": name}, "observed_five_sha256": name + "x", "observed_rows": {"five_variables": len(name)}}


def product(m, fault=None):
    """The arrays and the header of a made-up product, right in every way but for ``fault``."""
    name, truth = f"{m['truth']}_{m['role']}_{m['item']}", m["role"] in pb.TRUE
    g, h = np.random.default_rng(sum(map(ord, m["product"]))), np.random.default_rng(sum(map(ord, name)))
    a = {"side_xsec": SECRET + g.random((17, 16)), **({"xtrue_flat": SECRET + h.random(224), "side_xtrue": SECRET + h.random((17, 16))} if truth else {})}
    meta = p.header(m, WORLD) | {"slurm_job": str(os.getpid()), "seconds_unfold": 1.5, "peak_rss_kib": 7} | ({"draw": {"name": name}} if m["role"] == "toy" else {})
    meta["two_variables"] = {"variables": ["pt", "pz"], "drawn": drawn_of(m), "pseudo_2d_sha256": pb.ec.sha256_file(Path(p2d.__file__)), "detector_weights": "version 2" if m["version2"] else "five-variable test",
                             "universes_loaded": [m["item"]] if m["role"] == "block" else ["Flux_1", "MaRES_0"] if m["role"] == "toy" else []}
    meta["ibu"] = {"checks": {k: {"pass": True} for k in "abc"}, "way": "subtracted", "programs": p.pi.programs(), "unfolded_sha256": "w" * 64, "xsec_sha256": p2d.digest(a["side_xsec"])} | ({"rounding": {}} if m["role"] == "stat" else {})
    if fault:
        FAULTS[fault][0](a, meta)
    return a, meta


FAULTS = {k: tb.FAULTS[k] for k in ("input", "item", "schema", "threads", "no field", "draws", "no draws", "variation", "no variation", "detector", "extra truth")} | {
    "seed": (lambda a, m: put(m, "estimator_seed", value=42), "estimator_seed"), "iterations": (lambda a, m: put(m, "iters", value=5), "iters"), "other method": (lambda a, m: put(m, "config", value=p2d.toys.CONFIG), "config"),
    "program": (lambda a, m: put(m, "two_variables", "pseudo_2d_sha256", value="0"), "another program"), "ibu2": (lambda a, m: put(m, "ibu", "programs", "ibu2.py", value="0"), "another program"),
    "variables": (lambda a, m: put(m, "two_variables", "variables", value=["pt"]), "another program"), "failed": (lambda a, m: put(m, "ibu", "checks", "b", "pass", value=False), "checks"),
    "no check": (lambda a, m: m["ibu"]["checks"].pop("b"), "checks"), "added": (lambda a, m: put(m, "ibu", "way", value="added"), "way"), "rounding": (lambda a, m: put(m, "ibu", "rounding", value={}), "rounding step"),
    "sum": (lambda a, m: put(a["side_xsec"], (0, 0), value=1.), "another result"), "nan": (lambda a, m: put(a["side_xsec"], (3, 4), value=np.nan), "isn't finite"),
    "negative": (lambda a, m: put(a["side_xsec"], (3, 4), value=-1e-9), "negative"), "float32": (lambda a, m: put(a, "side_xsec", value=a["side_xsec"].astype(np.float32)), "types"),
    "shape": (lambda a, m: put(a, "side_xsec", value=a["side_xsec"].T), "shapes"), "no side": (lambda a, m: a.pop("side_xsec"), "shapes"), "no truth": (lambda a, m: a.pop("side_xtrue"), "shapes"),
    "own bins": (lambda a, m: put(a, "xsec_flat", value=np.ones(224)), "shapes")}


def pack(a, meta):
    b = io.BytesIO()
    np.savez_compressed(b, **a, meta=json.dumps(meta))
    return b.getvalue()


def raw_of(m, fault=None):
    return pack(*product(m, fault))


CENTRAL = {}


def central():
    if not CENTRAL:
        CENTRAL.update(w_sha256="w" * 64, xsec_sha256=p2d.digest(product(p.first()[0])[0]["side_xsec"]))
    return dict(CENTRAL)


def stand_in(argv):
    """Called as pseudo_ibu.py would be. PLAN, a JSON file, says for each run's name what goes wrong."""
    k = argv.index("--")
    head, opt = argv[:k], lambda n: argv[argv.index(n) + 1]
    with p.ours():
        m = pb.member(opt("--truth"), opt("--role"), opt("--items"), opt("--variables"), "--compare-draws" in head, "--detector-2d" in head)
        assert not m["compare"] and (opt("--own"), opt("--map")) == ("o", "m") and argv[k + 1] == "unfold" and opt("--threads") == "32"
        out = Path(opt("--out"))
        what = json.loads(Path(os.environ["PLAN"]).read_text()).get(out.parent.name)
        out.mkdir()
        (out / m["product"]).write_bytes(raw_of(m, what if what in FAULTS else None))
    sys.exit(134 if what == "crash" else 0)


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        with p.ours():
            raw = json.dumps(central() | {"more": 1}).encode()
        (self.d / "central.json").write_bytes(raw)
        self.pin = f"{self.d / 'central.json'}:{hashlib.sha256(raw).hexdigest()}"

    def main(self, *argv):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = p.main([str(x) for x in argv])
        self.assertNotIn("123.", said.getvalue())
        return rc, said.getvalue()

    def go(self, *argv, plan=None, lanes=4, out="out", pin=None):
        (self.d / "plan.json").write_text(json.dumps(plan or {}))
        (self.d / out).mkdir(exist_ok=True)
        (self.d / "program.py").write_text(f"import sys\nsys.path.insert(0, {str(p.HERE)!r})\nimport {Path(__file__).stem} as t\nt.stand_in(sys.argv[1:])\n")
        with mock.patch.dict(os.environ, PLAN=str(self.d / "plan.json")):
            rc, said = self.main("run", "--central", pin or self.pin, "--out", self.d / out, "--map", "m", "--detector-2d", "d", "--own", "o:1", "--detector-2d-list", "l:2", "--memory", self.d, "--lanes", lanes,
                                 "--last-start", "1000", "--program", self.d / "program.py", "--launcher-json", "[]", "--poll", "0.01", *argv)
        f = self.d / out / "part-0.tsv"
        rows = [dict(zip(pb.HEAD, x.split("\t"))) for x in f.read_text().splitlines()[1:]] if f.exists() else []
        return rc, {r["name"]: r for r in rows}, said


class Plan(unittest.TestCase):
    def test_the_runs(self):
        two = {m["name"] for m in pb.members()}
        with p.ours():
            want = {m["name"] for m in pb.members()}
            self.assertEqual((len(want), len(p.first())), (1070, 8))
            self.assertEqual(want, {n.replace("p2d", "pibu", 1) for n in two if "_seed_" not in n})
            for n in (2, 3, 4):
                s = pb.shares(n)
                at = {m["name"]: k for k, x in enumerate(s) for m in x}
                again = [x for x in at if x.endswith(".again")]
                self.assertEqual((len(at), sum(map(len, s)), len(again), want <= set(at)), (1204, 1204, 134, True))
                self.assertTrue(all(at[x] != at[x.removesuffix(".again")] for x in again))
            with self.assertRaises(p2d.Stop):
                pb.shares(1)
            self.assertEqual([m["name"] for m in p.first() if m["name"] not in want], ["pibu_data_control_central2d"])
        self.assertEqual({m["name"] for m in pb.members()}, two)                               # everything is put back
        with mock.patch.object(p, "the_members", lambda: pb.members()[:-1]), self.assertRaisesRegex(p2d.Stop, "1,070"):
            p.members()


class Node(Case):
    def test_the_first_step(self):
        rc, rows, said = self.go("--step", "first", "--part", "0/1")
        self.assertEqual((rc, {r["state"] for r in rows.values()}, len(rows)), (0, {"PASS"}, 8), said)
        self.assertIn("pibuv2_ar23_block_GEANT_Pion_0", rows)
        with tarfile.open(self.d / "out/part-0.tar") as t:
            self.assertEqual(hashlib.sha256(t.extractfile("pibu_g18_stat_1/out/pibu_g18_stat_1.npz").read()).hexdigest(), rows["pibu_g18_stat_1"]["product_sha256"])
        self.assertEqual(self.go("--step", "main", "--part", "0/1", out="b")[0], 2)            # main has at least two parts

    def test_another_central_value_stops_the_node(self):
        for k in ("w_sha256", "xsec_sha256"):
            raw = json.dumps(CENTRAL | {k: "0" * 64}).encode()
            (self.d / "c.json").write_bytes(raw)
            rc, rows, _ = self.go("--step", "first", "--part", "0/1", lanes=1, out=k, pin=f"{self.d / 'c.json'}:{hashlib.sha256(raw).hexdigest()}")
            self.assertEqual((rc, [r["state"] for r in rows.values()][1:]), (1, ["not started"] * 7))
            self.assertRegex(rows["pibu_data_control_central2d"]["state"], "Task K didn't come out again")

    def test_the_record(self):
        rc, _, said = self.go("--step", "first", "--part", "0/1", pin=f"{self.d / 'central.json'}:{'0' * 64}")
        self.assertEqual(rc, 2)
        self.assertIn("isn't at its sha256", said)
        for bad in ({"w_sha256": "w"}, {"w_sha256": "w", "xsec_sha256": 1}):
            raw = json.dumps(bad).encode()
            (self.d / "c.json").write_bytes(raw)
            self.assertEqual(self.go("--step", "first", "--part", "0/1", pin=f"{self.d / 'c.json'}:{hashlib.sha256(raw).hexdigest()}")[0], 2)
        self.assertFalse((self.d / "out/part-0.tsv").exists())

    def test_a_bad_run(self):
        with p.ours():
            names = [m["name"] for m in p.first()]
        rc, rows, _ = self.go("--step", "first", "--part", "0/1", plan={names[1]: "nan"}, lanes=1)
        self.assertEqual((rc, [r["state"] for r in rows.values()][2:]), (1, ["not started"] * 6))
        self.assertRegex(rows[names[1]]["state"], "isn't finite")

    def test_the_node_s_settings(self):
        seen = []
        with mock.patch.object(pb, "main", lambda argv: seen.append(argv) or 0):
            self.assertEqual(self.main("run", "--central", self.pin, "--step", "first")[0], 0)
            self.assertEqual(self.main("check", "--central", self.pin, "--out", "x", "y")[0], 0)
        self.assertEqual(seen, [["run", "--step", "first", "--program", str(p.HERE / "pseudo_ibu.py"), "--lanes", "20", "--launcher-json", json.dumps(p.SRUN)], ["check", "--out", "x", "y"]])
        self.assertLessEqual((p.LANES * int(p.SRUN[4]), p.LANES * int(p.SRUN[6][:-1])), (256, 480))


class Judge(Case):
    def refused(self, m, fault, **kw):
        try:
            p.judge(raw_of(m, fault), m, WORLD, central(), **kw)
        except p2d.Stop as exc:
            self.assertRegex(str(exc), FAULTS[fault][1] if fault else "Task K")
            self.assertNotIn("123.", str(exc))
            return True
        return False

    def test_every_fault(self):
        self.enterContext(p.ours())
        t, s, b, two = pb.member("g18", "toy", "all_4821005"), pb.member("ar23", "stat", "9"), pb.member("ar23", "block", "MaRES_0"), pb.member("g18", "block", "GEANT_Pion_1", version2=True)
        for m in (t, s, b, two, *p.first()):
            self.assertEqual(set(p.judge(raw_of(m), m, WORLD, central())), set(pb.HEAD[-3:]))
        self.assertEqual({f for f in FAULTS if self.refused(t, f)}, set(FAULTS) - {"extra truth", "variation"})
        for m, faults in ((s, ("extra truth", "variation", "draws")), (b, ("variation", "no variation", "detector")), (two, ("variation", "detector"))):
            for f in faults:
                self.assertTrue(self.refused(m, f), (m["name"], f))
        a, meta = product(s)
        meta["ibu"].pop("rounding")
        with self.assertRaisesRegex(p2d.Stop, "rounding step"):
            p.judge(pack(a, meta), s, WORLD)
        c = p.first()[0]
        for bad in (None, central() | {"w_sha256": "0"}, central() | {"xsec_sha256": "0"}):
            with self.assertRaisesRegex(p2d.Stop, "Task K"):
                p.judge(raw_of(c), c, WORLD, bad)


class Home(Case):
    """All 1,204 from three nodes, and the 2D test's 1,206."""

    def parts(self, folder, change=lambda m, r, raw: (r, raw), ibu=True):
        d = self.d / folder
        d.mkdir()
        with p.ours() if ibu else contextlib.nullcontext():
            shares = pb.shares(3)
            for m in (m for s in shares for m in s):
                if m["product"] not in GOOD:
                    raw = raw_of(m) if ibu else pack(*product(m))
                    GOOD[m["product"]] = raw, p.judge(raw, m, WORLD) if ibu else dict(zip(pb.HEAD[-3:], (hashlib.sha256(raw).hexdigest(), "-", "-")))
        for k, share in enumerate(shares):
            lines = ["\t".join(pb.HEAD)]
            with tarfile.open(d / f"part-{k}.tar", "w") as t:
                for m in share:
                    raw, sums = GOOD[m["product"]]
                    got = change(m, {"name": m["name"], "truth": m["truth"], "role": m["role"], "item": m["item"], "state": "PASS", "seconds": "1", "node": f"n{k}", **sums}, raw)
                    if got is None:
                        continue
                    r, raw = got
                    lines.append("\t".join(r[x] for x in pb.HEAD))
                    info = tarfile.TarInfo(f"{m['name']}/out/{m['product']}")
                    info.size = len(raw)
                    t.addfile(info, io.BytesIO(raw))
            (d / f"part-{k}.tsv").write_text("\n".join(lines) + "\n")
        return d

    def result(self, *argv):
        out = self.d / f"result-{len(list(self.d.glob('result-*')))}.json"
        rc, said = self.main(argv[0], "--out", out, *argv[1:])
        self.assertNotIn("123.", out.read_text() if out.exists() else "")
        return rc, json.loads(out.read_text()) if out.exists() else said

    def test_the_check(self):
        rc, got = self.result("check", "--central", self.pin, self.parts("main"))
        self.assertEqual((rc, got["verdict"], got["products"], got["wrong"], got["repeats_from_another_node"], got["schema"]), (0, "PASS", 1204, [], 134, "pibu-check/1"))
        self.assertEqual((got["pseudo_ibu_sha256"], got["pseudo_2d_sha256"]), (p.pi.programs(), pb.ec.sha256_file(Path(p2d.__file__))))
        x, again = "pibu_g18_block_MaRES_0", "pibu_g18_central_T.again"

        def differs(m, r, raw):
            with p.ours():
                a, meta = product(m)
                a["side_xsec"][0, 0] += 1
                meta["ibu"]["xsec_sha256"] = p2d.digest(a["side_xsec"])
                raw = pack(a, meta)
                return {**r, **p.judge(raw, m, WORLD)}, raw
        def failed(m, r, raw):
            with p.ours():
                return r, raw_of(m, "failed")
        cases = {"missing": (x, lambda m, r, raw: None, f"^{x} is missing"), "renamed": (x, lambda m, r, raw: ({**r, "name": "pibu_g18_seed_T", "product_sha256": "-"}, raw), "isn't one of the 1,204"),
                 "bad": (x, failed, "ibu2.py's checks"), "repeat": (again, differs, "differs from its first run")}
        for name, (which, new, words) in cases.items():
            rc, got = self.result("check", "--central", self.pin, self.parts(name, lambda m, r, raw, which=which, new=new: new(m, r, raw) if m["name"] == which else (r, raw)))
            self.assertEqual((rc, got["verdict"]), (1, "FAIL"))
            self.assertRegex("\n".join(got["wrong"]), words)
            self.assertLessEqual(len(got["wrong"]), 2)

    def test_the_same_draws(self):
        mine, two = self.parts("main"), self.parts("two", ibu=False)
        read = []
        real = np.lib.npyio.NpzFile.__getitem__

        def get(z, k):
            read.append(k)
            return real(z, k)
        with mock.patch.object(np.lib.npyio.NpzFile, "__getitem__", get):
            rc, got = self.result("same", "--ibu", mine, "--two", two)
        self.assertEqual((rc, got["verdict"], got["compared"], got["differ"], got["missing"]), (0, "PASS", {"g18": 350, "ar23": 350}, {}, []))
        self.assertEqual(set(read), {"meta", "xtrue_flat", "side_xtrue"})                       # no unfolded value was read
        self.assertEqual(self.result("same", "--ibu", mine, "--two", two, two)[0], 2)          # twice there
        x, s = "p2d_ar23_toy_all_4831007", "p2d_g18_stat_9"

        def other(new, name=x):
            def change(m, r, raw):
                if m["name"] != name:
                    return r, raw
                a, meta = product(m)
                new(a, meta)
                raw = pack(a, meta)
                return {**r, "product_sha256": hashlib.sha256(raw).hexdigest()}, raw
            return change
        cases = [(x, lambda a, m: put(a["side_xtrue"], (0, 0), value=np.nextafter(a["side_xtrue"][0, 0], 999)), "truth"), (x, lambda a, m: put(a["xtrue_flat"], 5, value=1.), "truth"),
                 (x, lambda a, m: put(m, "two_variables", "drawn", "numbers_sha256", "simulation", value="0"), "drawn"), (s, lambda a, m: put(m, "two_variables", "drawn", "observed_five_sha256", value="0"), "drawn"),
                 (s, lambda a, m: put(m, "two_variables", "drawn", "seeds", "others", value=1), "drawn"), (x, lambda a, m: put(m, "two_variables", "universes_loaded", value=["Flux_2"]), "variations"),
                 (x, lambda a, m: put(m, "draw", "name", value="y"), "numbers"), (s, lambda a, m: put(m, "bkg_dump_sha256", value="0"), "inputs")]
        for i, (name, new, what) in enumerate(cases):
            rc, got = self.result("same", "--ibu", mine, "--two", self.parts(f"other{i}", other(new, name), ibu=False))
            self.assertEqual((rc, got["verdict"], got["differ"]), (1, "FAIL", {name.replace("p2d", "pibu"): [what]}))
        rc, got = self.result("same", "--ibu", mine, "--two", self.parts("compared", other(lambda a, m: put(m, "two_variables", "drawn", "compared_with_five_variables", value={})), ibu=False))
        self.assertEqual(rc, 0)                                    # what only the 2D test's first job has
        self.assertEqual(self.result("same", "--ibu", mine, "--two", self.parts("silent", other(lambda a, m: m["two_variables"]["drawn"].pop("numbers_sha256")), ibu=False))[0], 1)

        def few(n):
            left = {t: n for t in p.TUNES}

            def change(m, r, raw):
                if m["role"] not in ("toy", "stat") or m["name"].endswith(".again"):
                    return r, raw
                left[m["truth"]] -= 1
                return (r, raw) if left[m["truth"]] >= 0 else ({**r, "state": "exit 1: x"}, raw)
            return change
        for n, rc in ((100, 0), (99, 1)):
            d = self.parts(f"few{n}", few(n), ibu=False)
            code, got = self.result("same", "--some", "--ibu", mine, "--two", d)
            self.assertEqual((code, got["compared"], len(got["missing"]), got["differ"]), (rc, {"g18": n, "ar23": n}, 700 - 2 * n, {}))
            self.assertEqual(self.result("same", "--ibu", mine, "--two", d)[0], 1)


if __name__ == "__main__":
    unittest.main()
