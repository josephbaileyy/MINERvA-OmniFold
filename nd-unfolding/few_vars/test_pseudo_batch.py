#!/usr/bin/env python3
"""Tests of pseudo_batch.py. A stand-in for pseudo_2d.py (this file, called as a program) writes made-up products in no time.
    python3 -B test_pseudo_batch.py"""
import contextlib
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pseudo_batch as p  # noqa: E402

WORLD = p.t139.load_world(p.HERE.parent / "ensemble/ll5d139/world139.json", p.bind139.read_pins(), clip_prep=True)
GOOD = {}
SECRET = 123.456                                                   # every made-up cross section holds it: nothing may print it


def product(m, fault=None):
    """The arrays and the header of a made-up product, right in every way but for ``fault``."""
    small, g = m["variables"] == "pt,pz", np.random.default_rng(sum(map(ord, m["product"])))
    shapes = {"xsec_flat": (224,), "side_xsec": (17, 16), "xtrue_flat": (224,), "side_xtrue": (17, 16)} if small else {"xsec_flat": (1000,), "xtrue_flat": (1000,)}
    a = {k: SECRET + g.random(s) for k, s in shapes.items() if m["role"] in p.TRUE or "true" not in k}
    meta = p.header(m, WORLD) | {"slurm_job": str(os.getpid()), "seconds_unfold": 1.5, "peak_rss_kib": 7}
    if small:
        drawn = p.seeds_of(m) and {"seeds": p.seeds_of(m)} | ({"compared_with_five_variables": {"same": list("abcdef")}} if m["compare"] else {})
        meta["two_variables"] = {"variables": ["pt", "pz"], "w_sha256": "w", "drawn": drawn, "pseudo_2d_sha256": p.ec.sha256_file(p.HERE / "pseudo_2d.py"),
                                 "detector_weights": "version 2" if m["version2"] else "five-variable test", "universes_loaded": [m["item"]] if m["role"] == "block" else ["Flux_1", "MaRES_0"] if m["role"] == "toy" else []}
    if fault:
        FAULTS[fault][0](a, meta)
    return a, meta


def put(d, *keys, value):
    for k in keys[:-1]:
        d = d[k]
    d[keys[-1]] = value


FAULTS = {                                                         # what is changed, and the words of the refusal
    "seed": (lambda a, m: put(m, "estimator_seed", value=45), "estimator_seed"), "input": (lambda a, m: put(m, "input_npz_sha256", value="0"), "input_npz_sha256"),
    "item": (lambda a, m: put(m, "item", value="x"), "item"), "schema": (lambda a, m: put(m, "schema", value="ll5d-b/1"), "schema"),
    "threads": (lambda a, m: put(m, "threads", value=1), "threads"), "no field": (lambda a, m: m.pop("iters"), "iters"),
    "program": (lambda a, m: put(m, "two_variables", "pseudo_2d_sha256", value="0"), "another program"), "variables": (lambda a, m: put(m, "two_variables", "variables", value=["pt"]), "another program"),
    "draws": (lambda a, m: put(m, "two_variables", "drawn", "seeds", "others", value=1), "other seeds"), "no draws": (lambda a, m: put(m, "two_variables", "drawn", value=None), "other seeds"),
    "variation": (lambda a, m: put(m, "two_variables", "universes_loaded", value=["Flux_1", "x"]), "variation"), "no variation": (lambda a, m: put(m, "two_variables", "universes_loaded", value=[]), "variation"),
    "detector": (lambda a, m: put(m, "two_variables", "detector_weights", value="x"), "the other set"),
    "nan": (lambda a, m: put(a["side_xsec"], (3, 4), value=np.nan), "isn't finite"), "negative": (lambda a, m: put(a["side_xsec"], (3, 4), value=-1e-9), "negative"),
    "float32": (lambda a, m: put(a, "xsec_flat", value=a["xsec_flat"].astype(np.float32)), "another type"), "shape": (lambda a, m: put(a, "side_xsec", value=a["side_xsec"].T), "other shapes"),
    "no side": (lambda a, m: a.pop("side_xsec"), "other shapes"), "extra truth": (lambda a, m: put(a, "xtrue_flat", value=np.ones(224)), "other shapes"), "no truth": (lambda a, m: a.pop("xtrue_flat"), "other shapes"),
    "compared": (lambda a, m: put(m, "two_variables", "drawn", "compared_with_five_variables", value={"same": list("abcdef")}), "wasn't asked for"),
}


def raw_of(m, fault=None):
    a, meta = product(m, fault)
    b = io.BytesIO()
    np.savez_compressed(b, **a, meta=json.dumps(meta))
    return b.getvalue()


def stand_in(argv):
    """Called as pseudo_2d.py would be. PLAN, a JSON file, says for each run's name what goes wrong."""
    k = argv.index("--")
    head, opt = argv[:k], lambda n: argv[argv.index(n) + 1]
    m = p.member(opt("--truth"), opt("--role"), opt("--items"), opt("--variables"), "--compare-draws" in head, "--detector-2d" in head)
    assert not m["version2"] or (opt("--detector-2d"), opt("--detector-2d-list"), opt("--expect-detector-2d-list-sha256")) == ("d", "l", "2")
    assert argv[k + 1] == "unfold" and opt("--threads") == "32" and ("--clip-prep" in argv) == (m["role"] == "clipmean") and ("--own" in head) == (m["variables"] == "pt,pz")
    out = Path(opt("--out"))
    assert not out.exists() and Path("nd-unfolding/ll5d_b.py").is_file() and Path(opt("--pins")).is_file()        # it runs in the repository's folder
    what = json.loads(Path(os.environ["PLAN"]).read_text()).get(out.parent.name)
    if what == "dies":
        sys.exit(3)
    out.mkdir()
    (out / (m["product"] if what != "name" else "x.npz")).write_bytes(raw_of(m, what if what in FAULTS else None))
    if what == "two":
        (out / "y.npz").write_bytes(b"")
    sys.exit(134 if what == "crash" else 0)


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        central = p.first()[0]
        x = mock.patch.object(p, "CENTRAL", {"w_sha256": "w", "xsec_sha256": p.p2d.digest(product(central)[0]["xsec_flat"])})
        x.start()
        self.addCleanup(x.stop)

    def go(self, *argv, plan=None, lanes=4, out="out", reference=None):
        (self.d / "plan.json").write_text(json.dumps(plan or {}))
        ref = self.d / "reference.npz"
        ref.write_bytes(raw_of(p.first()[1]))
        (self.d / out).mkdir(exist_ok=True)
        (self.d / "program.py").write_text(f"import sys\nsys.path.insert(0, {str(p.HERE)!r})\nimport {Path(__file__).stem} as t\nt.stand_in(sys.argv[1:])\n")
        said = io.StringIO()
        with mock.patch.dict(os.environ, PLAN=str(self.d / "plan.json")), contextlib.redirect_stdout(said):
            rc = p.main(["run", "--out", str(self.d / out), "--map", "m", "--detector-2d", "d", "--own", "o:1", "--detector-2d-list", "l:2", "--memory", str(self.d), "--lanes", str(lanes), "--last-start", "1000",
                         "--program", str(self.d / "program.py"), "--launcher-json", "[]", "--poll", "0.01", "--reference", f"{ref}:{reference or p.hashlib.sha256(ref.read_bytes()).hexdigest()}", *argv])
        self.assertNotIn("123.", said.getvalue())
        f = self.d / out / f"part-{argv[argv.index('--part') + 1].split('/')[0]}.tsv"
        rows = [dict(zip(p.HEAD, x.split("\t"))) for x in f.read_text().splitlines()[1:]] if f.exists() else []
        self.assertNotIn("123.", f.read_text() if rows else "")
        self.assertEqual(list(self.d.glob("p2d-batch.*")), [])
        return rc, {r["name"]: r for r in rows}, said.getvalue()


class Plan(unittest.TestCase):
    def test_the_runs(self):
        want = {m["name"] for m in p.members()}
        self.assertEqual(len(want), 1072)
        new = {f"p2dv2_{t}_block_{b}_{i}" for t in ("g18", "ar23") for b in ("MinosEfficiency", "GEANT_Neutron", "GEANT_Pion", "GEANT_Proton") for i in (0, 1)}
        self.assertEqual({x for x in want if x.startswith("p2dv2")}, new)
        self.assertLessEqual({x.replace("p2dv2", "p2d") for x in new}, want)                         # beside those with the coverage test's weights, not instead of them
        self.assertEqual({m["name"] for m in p.members() if m["version2"]}, new)
        self.assertLessEqual({"p2d_g18_toy_all_4821000", "p2d_ar23_toy_all_4831299", "p2d_g18_stat_50", "p2d_ar23_clipmean_all", "p2d_g18_seed_T"}, want)
        for n in (2, 3, 8, 10, 12):
            s = p.shares(n)
            names = [m["name"] for x in s for m in x]
            again = [x for x in names if x.endswith(".again")]
            self.assertEqual((len(names), len(set(names)), len(again), want <= set(names)), (1206, 1206, 134, True))
            at = {m["name"]: k for k, x in enumerate(s) for m in x}
            self.assertTrue(all(at[x] != at[x.removesuffix(".again")] for x in again))
            self.assertTrue(n % 8 == 0 or n < 9 or max(map(len, s)) - min(map(len, s)) <= 1)
        roles = {x.split("_")[1] + x.split("_")[2] for x in again}
        self.assertLessEqual({"g18toy", "g18block", "g18stat", "ar23toy", "ar23block", "ar23stat"}, roles)
        self.assertEqual(sum(x.startswith("p2dv2") for x in again), 2)
        with self.assertRaises(p.p2d.Stop):
            p.shares(1)
        with mock.patch.object(p.p2d, "DETECTOR", ("Other_0",)), self.assertRaisesRegex(p.p2d.Stop, "isn't one of the coverage test's"):
            p.members()

    def test_other_seeds_are_noticed(self):
        with mock.patch.dict(p.TOYS, g18=4_821_001), self.assertRaisesRegex(p.p2d.Stop, "aren't the declaration's"):
            p.members()
        real = p.lb.items
        with mock.patch.object(p.lb, "items", lambda t: [*real(t), ("other", "x")]), self.assertRaisesRegex(p.p2d.Stop, "aren't the declaration's"):
            p.members()

    def test_the_first_step(self):
        f = p.first()
        known = {m["name"] for m in p.members()}
        self.assertEqual([m["name"] in known for m in f], [False, False] + [True] * 6)
        self.assertEqual([m["name"] for m in f if m["compare"]], ["p2d_g18_toy_all_4821000", "p2d_ar23_toy_all_4831000", "p2d_g18_stat_1"])
        self.assertIn(f[1]["name"], p.FIVE[0])
        self.assertEqual([m["name"] for m in f if m["version2"]], ["p2dv2_ar23_block_GEANT_Pion_0"])


class Node(Case):
    def test_the_first_step_passes(self):
        rc, rows, said = self.go("--step", "first", "--part", "0/1")
        self.assertEqual((rc, {r["state"] for r in rows.values()}, len(rows)), (0, {"PASS"}, 8), said)
        with tarfile.open(self.d / "out/part-0.tar") as t:
            names = t.getnames()
            raw = t.extractfile("p2d_g18_stat_1/out/p2d_g18_stat_1.npz").read()
        self.assertEqual(p.hashlib.sha256(raw).hexdigest(), rows["p2d_g18_stat_1"]["product_sha256"])
        self.assertEqual(sum(x.endswith("log.txt") for x in names), 8)
        rc, _, said = self.go("--step", "first", "--part", "0/1")
        self.assertEqual(rc, 2)                                    # a part is never started twice
        self.assertIn("exist", said)

    def test_a_bad_run_stops_the_node(self):
        names = [m["name"] for m in p.first()]
        for what, words in (("dies", "0 products"), ("name", "1 products"), ("two", "2 products"), ("nan", "isn't finite")):
            rc, rows, _ = self.go("--step", "first", "--part", "0/1", plan={names[2]: what}, lanes=1, out=what)
            self.assertEqual((rc, [r["state"] == "PASS" for r in rows.values()]), (1, [True, True] + [False] * 6), what)
            self.assertRegex(rows[names[2]]["state"], words)
            self.assertEqual({rows[n]["state"] for n in names[3:]}, {"not started"})

    def test_a_crash_after_a_good_run(self):
        names = [m["name"] for m in p.first()]
        rc, rows, _ = self.go("--step", "first", "--part", "0/1", plan={names[2]: "crash"}, lanes=1)
        self.assertEqual((rc, [n for n in names if rows[n]["state"] != "PASS"]), (1, [names[2]]))
        self.assertIn(p.CRASHED, rows[names[2]]["state"])
        rc, rows, _ = self.go("--step", "again", "--part", "0/1", "--only", f"{names[2]},p2d_g18_central_T.again", out="more")
        self.assertEqual((rc, sorted(rows)), (0, ["p2d_g18_central_T.again", names[2]]))

    def test_the_two_controls(self):
        n0, n1 = (m["name"] for m in p.first()[:2])
        for k in ("w_sha256", "xsec_sha256"):
            with mock.patch.dict(p.CENTRAL, {k: "other"}), self.assertRaisesRegex(p.p2d.Stop, "central value didn't come out again"):
                p.judge(raw_of(p.first()[0]), p.first()[0], WORLD)
        with mock.patch.dict(p.CENTRAL, w_sha256="other"):
            rc, rows, _ = self.go("--step", "first", "--part", "0/1", lanes=1)
        self.assertRegex(rows[n0]["state"], "central value didn't come out again")
        rc, rows, _ = self.go("--step", "first", "--part", "0/1", lanes=1, out="b", reference="0" * 64)
        self.assertRegex(rows[n1]["state"], "recorded sha256")
        five = p.first()[1]
        for k in ("xsec_flat", "xtrue_flat"):
            a, meta = product(five)
            a[k][5] = np.nextafter(a[k][5], 1e9)
            (self.d / "r.npz").write_bytes(b"")
            np.savez_compressed(self.d / "r.npz", **a, meta=json.dumps(meta))
            with self.assertRaisesRegex(p.p2d.Stop, "didn't come out again"):
                p.same_as_reference(raw_of(five), self.d / "r.npz", p.ec.sha256_file(self.d / "r.npz"))

    def test_no_time_left(self):
        with mock.patch.object(p, "first", lambda: p.members()[:3]):
            rc, rows, _ = self.go("--step", "first", "--part", "0/1", "--last-start", "-1")
        self.assertEqual((rc, {r["state"] for r in rows.values()}), (1, {"not started"}))

    def test_the_command_line(self):
        for argv in (("main", "0/1"), ("first", "0/2"), ("main", "2/2"), ("again", "0/1"), ("main", "0/2", "--only", "x"), ("again", "0/1", "--only", "x"), ("again", "0/1", "--only", "p2d_g18_seed_T,p2d_g18_seed_T")):
            rc, rows, said = self.go("--step", argv[0], "--part", argv[1], *argv[2:])
            self.assertEqual((rc, rows), (2, {}), said)
            self.assertIn("--only", said)

    def test_the_main_step(self):
        few = [p.members()[i] for i in (0, 8, 300)]
        with mock.patch.object(p, "shares", lambda n: [few, [p.second(few[0])]]):
            for k in (0, 1):
                rc, rows, _ = self.go("--step", "main", "--part", f"{k}/2")
                self.assertEqual((rc, len(rows)), (0, (3, 1)[k]))
        self.assertEqual(list(rows), ["p2d_g18_central_T.again"])


class Judge(Case):
    def test_every_fault(self):
        t = p.member("g18", "toy", "all_4821005")
        s, b = p.member("ar23", "stat", "9"), p.member("ar23", "block", "MaRES_0")
        two = p.member("g18", "block", "GEANT_Pion_1", version2=True)
        for m in (t, s, b, two, *p.first()):
            self.assertEqual(set(p.judge(raw_of(m), m, WORLD)), set(p.HEAD[-3:]))
        self.assertEqual({f for f in FAULTS} - {"extra truth", "variation"}, {f for f in FAULTS if self.refused(t, f)})
        for m, faults in ((s, ("extra truth", "variation", "draws", "compared")), (b, ("variation", "no variation", "seed", "detector")), (two, ("variation", "detector")), (p.member("g18", "central", "T"), ("variation", "seed", "no truth")), (p.first()[2], ("no draws",))):
            for f in faults:
                self.assertTrue(self.refused(m, f), (m["name"], f))
        self.assertTrue(self.refused(p.member("g18", "seed", "T"), None, estimator_seed=42))
        self.assertTrue(self.refused(s, None, stat_seed=1))
        self.assertTrue(self.refused(p.member("ar23", "clipmean", "all"), None, clip_prep_sha256=WORLD["clip_prep"]["g18"]["sha256"]))
        self.assertTrue(self.refused(p.first()[1], None, two_variables={}))
        self.assertTrue(self.refused({**p.first()[2]}, "none asked"))

    def refused(self, m, fault, **header):
        if fault == "none asked":
            raw = raw_of({**m, "compare": False})
            words = "is missing"
        elif fault:
            raw, words = raw_of(m, fault), FAULTS[fault][1]
        else:
            a, meta = product(m)
            b = io.BytesIO()
            np.savez_compressed(b, **a, meta=json.dumps(meta | header))
            raw, words = b.getvalue(), next(iter(header)) if "two_variables" not in header else "replaced functions"
        try:
            p.judge(raw, m, WORLD)
        except p.p2d.Stop as exc:
            self.assertRegex(str(exc), words)
            self.assertNotIn("123.", str(exc))
            return True
        return False


class Home(Case):
    """The check of all 1,206, from three nodes."""

    def parts(self, change=lambda m, r, raw: (r, raw), nodes=("n0", "n1", "n2"), folder="main"):
        d = self.d / folder
        d.mkdir()
        if not GOOD:                                               # the same for every test
            GOOD.update({m["product"]: (raw := raw_of(m), p.judge(raw, m, WORLD)) for m in p.members()})
        for k, share in enumerate(p.shares(3)):
            lines = ["\t".join(p.HEAD)]
            with tarfile.open(d / f"part-{k}.tar", "w") as t:
                for m in share:
                    raw, sums = GOOD[m["product"]]
                    r = {"name": m["name"], "truth": m["truth"], "role": m["role"], "item": m["item"], "state": "PASS", "seconds": "1", "node": nodes[k], **sums}
                    got = change(m, r, raw)
                    if got is None:
                        continue
                    r, raw = got
                    lines.append("\t".join(r[x] for x in p.HEAD))
                    info = tarfile.TarInfo(f"{m['name']}/out/{m['product']}")
                    info.size = len(raw)
                    t.addfile(info, io.BytesIO(raw))
            (d / f"part-{k}.tsv").write_text("\n".join(lines) + "\n")
        return d

    def check(self, *folders):
        out = self.d / f"check-{len(list(self.d.glob('check-*')))}.json"
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            rc = p.main(["check", "--out", str(out), *map(str, folders)])
        self.assertNotIn("123.", said.getvalue() + (out.read_text() if out.exists() else ""))
        return rc, json.loads(out.read_text()) if out.exists() else said.getvalue()

    def test_all_good(self):
        d = self.parts()
        rc, got = self.check(d)
        self.assertEqual((rc, got["verdict"], got["products"], len(got["product_sha256"]), got["wrong"]), (0, "PASS", 1206, 1206, []))
        rc, got = self.check(d, d)                                 # everything twice
        self.assertEqual((rc, len(got["wrong"])), (1, 1206))
        (self.d / "main/part-1.tsv").write_text("x\n")
        self.assertEqual(self.check(d)[0], 2)

    def test_what_is_wrong(self):
        x = "p2d_g18_block_MaRES_0"
        first, again = "p2d_g18_central_T", "p2d_g18_central_T.again"
        other = p.member("g18", "central", "T")

        def one(name, new):
            return lambda m, r, raw: new(m, r, raw) if m["name"] == name else (r, raw)

        def differs(m, r, raw):
            a, meta = product(other)
            a["side_xsec"][0, 0] += 1
            b = io.BytesIO()
            np.savez_compressed(b, **a, meta=json.dumps(meta))
            return {**r, **p.judge(b.getvalue(), other, WORLD)}, b.getvalue()
        cases = {"missing": (one(x, lambda m, r, raw: None), f"{x} is missing"), "failed": (one(x, lambda m, r, raw: ({**r, "state": "exit 1: x"}, raw)), "didn't pass"),
                 "renamed": (one(x, lambda m, r, raw: ({**r, "name": "p2d_g18_block_Other_0", "product_sha256": "-"}, raw)), "isn't one of"), "sum": (one(x, lambda m, r, raw: ({**r, "arrays_sha256": "0"}, raw)), "isn't the one in the table"),
                 "bad": (one(x, lambda m, r, raw: (r, raw_of(m, "nan"))), "isn't finite"), "repeat": (one(again, differs), "differs from its first run")}
        for name, (change, words) in cases.items():
            rc, got = self.check(self.parts(change, folder=name))
            self.assertEqual(rc, 1, name)
            self.assertRegex("\n".join(got["wrong"]), words)
            self.assertLessEqual(len(got["wrong"]), 2)

    def test_two_parts_on_one_node(self):
        again = sorted(m["name"] for s in p.shares(3) for m in s if m["name"].endswith(".again"))
        first = {m["name"]: f"n{k}" for k, s in enumerate(p.shares(3)) for m in s}
        self.assertEqual(len(again), 134)
        for same, rc in ((0, 0), (34, 0), (35, 1)):
            moved = again[:same]
            d = self.parts(lambda m, r, raw, moved=moved: ({**r, "node": first[m["name"].removesuffix(".again")]} if m["name"] in moved else r, raw), folder=f"same-{same}")
            code, got = self.check(d)
            self.assertEqual((code, got["repeats_from_another_node"], got["repeats_on_the_same_node"]), (rc, 134 - same, moved))
            self.assertEqual(len(got["wrong"]), rc)
        self.assertRegex(got["wrong"][0], "^only 99 repeats .* 100 are needed")
        bad, other = "p2d_g18_central_T.again", p.member("g18", "central", "T")

        def differs(m, r, raw):                                    # on its first run's node, and not the same: wrong, and in neither count
            if m["name"] != bad:
                return r, raw
            a, meta = product(other)
            a["side_xsec"][0, 0] += 1
            b = io.BytesIO()
            np.savez_compressed(b, **a, meta=json.dumps(meta))
            return {**r, **p.judge(b.getvalue(), other, WORLD), "node": first[bad.removesuffix(".again")]}, b.getvalue()
        code, got = self.check(self.parts(differs, folder="differs"))
        self.assertEqual((code, got["wrong"], got["repeats_from_another_node"], got["repeats_on_the_same_node"]), (1, [f"{bad} differs from its first run"], 133, []))
        rc, got = self.check(self.parts(nodes=("n0", "n0", "n2"), folder="nodes"))
        self.assertEqual(rc == 0, got["repeats_from_another_node"] >= 100)
        self.assertEqual(got["repeats_from_another_node"] + len(got["repeats_on_the_same_node"]), 134)
        self.assertTrue(got["repeats_on_the_same_node"])

    def test_a_repeat_run_again(self):
        """35 repeats on their first runs' node: 99 count. One more run of one of them on another node makes 100. Every version is compared, and a repeat that counts isn't run again."""
        first = {m["name"]: f"n{k}" for k, s in enumerate(p.shares(3)) for m in s}
        again = sorted(n for n in first if n.endswith(".again"))
        moved, x = again[:35], again[0]
        there = lambda m, r: {**r, "node": first[m["name"].removesuffix(".again")]} if m["name"] in moved else r  # noqa: E731
        main = self.parts(lambda m, r, raw: (there(m, r), raw))

        def more(folder, name, node, new=lambda m, r, raw: (r, raw)):
            def change(m, r, raw):
                if m["name"] != name:
                    return None
                r, raw = new(m, r, raw)
                return {**r, "node": node}, raw
            return self.parts(change, folder=folder)

        def differs(m, r, raw):
            a, meta = product(m)
            a["side_xsec"][0, 0] += 1
            b = io.BytesIO()
            np.savez_compressed(b, **a, meta=json.dumps(meta))
            return {**r, **p.judge(b.getvalue(), m, WORLD)}, b.getvalue()

        def packed(m, r, raw):                                     # the same content in another file
            b = io.BytesIO()
            with np.load(io.BytesIO(raw)) as z:
                np.savez(b, **z)
            return {**r, **p.judge(b.getvalue(), m, WORLD)}, b.getvalue()
        self.assertEqual(self.check(main)[0], 1)
        good = more("good", x, "n9", packed)
        rc, got = self.check(main, good)
        self.assertEqual((rc, got["wrong"], got["repeats_from_another_node"], got["repeats_run_again"], got["products"]), (0, [], 100, [x], 1206))
        self.assertEqual(got["repeats_on_the_same_node"], moved[1:])
        sums = [next(y.split("\t")[7] for f in d.glob("*.tsv") for y in f.read_text().splitlines() if y.startswith(x + "\t")) for d in (main, good)]
        self.assertNotEqual(*sums)
        self.assertEqual(got["product_sha256"][x], sums[1])        # the one from another node counts, whichever folder comes first
        self.assertEqual(self.check(good, main)[1]["product_sha256"][x], sums[1])
        rc, got = self.check(main, more("same node", x, first[x.removesuffix(".again")]))
        self.assertEqual((rc, got["repeats_from_another_node"], len(got["wrong"])), (1, 99, 1))
        bad = more("bad", x, "n9", differs)
        rc, got = self.check(main, bad)
        self.assertEqual((rc, got["wrong"][0], got["repeats_from_another_node"]), (1, f"{x} differs from its first run", 99))
        rc, got = self.check(good, main)                           # the order of the folders changes nothing
        self.assertEqual((rc, got["repeats_from_another_node"]), (0, 100))
        rc, got = self.check(main, good, more("third", x, "n8"))
        self.assertEqual((rc, got["wrong"]), (1, [f"{x} is there twice, each time from another node than its first run"]))
        one = "p2d_g18_central_T"                                  # a first run is never made again
        rc, got = self.check(main, good, more("first", one, "n8"))
        self.assertEqual((rc, len(got["wrong"])), (1, 1))
        self.assertRegex(got["wrong"][0], f"{one} is there twice")
        # the first version wrong, the new one right: still wrong
        odd = self.parts(lambda m, r, raw: (there(m, r), raw) if m["name"] != x else (there(m, differs(m, r, raw)[0]), differs(m, r, raw)[1]), folder="odd")
        rc, got = self.check(odd, good)
        self.assertEqual((rc, got["wrong"][0]), (1, f"{x} differs from its first run"))

    def test_after_a_crash(self):
        x = "p2d_g18_block_MaRES_0"
        d = self.parts(lambda m, r, raw: ({**r, "state": f"exit 134: {p.CRASHED}"}, raw) if m["name"] == x else (r, raw))
        rc, got = self.check(d)
        self.assertEqual((rc, got["wrong"], got["made_again_after_a_crash"]), (1, [f"{x} is missing"], [x]))
        self.go("--step", "again", "--part", "0/1", "--only", x, out="again")
        rc, got = self.check(d, self.d / "again")
        self.assertEqual((rc, got["products"]), (0, 1206))


if __name__ == "__main__":
    unittest.main()
