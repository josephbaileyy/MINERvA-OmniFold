#!/usr/bin/env python3
"""Tests of pot_meta_sum.py with a fake PyROOT (no ROOT on the fleet or the laptop): planted Meta trees with known
sums, every error class, the frozen rule's order (STOP before UNDETERMINED before SUPPORTED/REFUTED), its two
boundaries (1e-12 relative, 5e17 absolute), the readset and expected-table refusals, main() end to end, and the
committed generated files against their sources.
Run: python3 -I -B tests/test_pot_meta_sum.py
"""
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
_spec = importlib.util.spec_from_file_location("pot_meta_sum", os.path.join(PKG, "pot_meta_sum.py"))
pms = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pms)
REPO = os.path.abspath(os.path.join(PKG, *[".."] * 6))
PL = pms.PLAYLISTS


class FakeTree:
    def __init__(self, used, total, broken_at=None):
        self._u, self._t, self._broken = used, total, broken_at
        self.POT_Used = self.POT_Total = None

    def GetBranch(self, name):
        return {"POT_Used": True, "POT_Total": self._t is not None}.get(name, False)

    def GetEntries(self):
        return len(self._u)

    def GetEntry(self, i):
        if i == self._broken:
            return -1
        self.POT_Used = self._u[i]
        if self._t is not None:
            self.POT_Total = self._t[i]
        return 64


class FakeFile:
    def __init__(self, spec):
        self.spec, self.closed = spec, False

    def IsZombie(self):
        return self.spec == "zombie"

    def Get(self, name):
        if name != "Meta" or self.spec in ("nometa", "zombie"):
            return None
        if self.spec == "noused":
            t = FakeTree([1.0], [1.0])
            t.GetBranch = lambda n: n == "POT_Total"
            return t
        return FakeTree(*self.spec)

    def Close(self):
        self.closed = True


class FakeROOT:
    def __init__(self, specs):
        self.specs, self.opened = specs, []

    class _TFile:
        pass

    @property
    def TFile(self):
        outer = self

        class T:
            @staticmethod
            def Open(path):
                spec = outer.specs[path]
                if spec == "null":
                    return None
                f = FakeFile(spec)
                outer.opened.append(f)
                return f
        return T


def ok(used, total, n=1):
    return {"bytes": 10, "mtime": 1, "entries": n, "used": used, "total": total}


def rows_one_per_playlist():
    return [(f"/pscratch/sd/j/josephrb/minerva/minerva_large_files/Data/Playlist{p}/f{p}.root", p) for p in PL]


class ReadMeta(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="pms-")
        self.paths = {}
        for k in ("a", "b", "c", "d", "e", "f", "g"):
            p = os.path.join(self.d, k + ".root")
            with open(p, "wb") as fh:
                fh.write(b"x" * 7)
            self.paths[k] = p

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_planted_sums_over_many_entries(self):
        used = [1.5e15 + i for i in range(300)]
        total = [u * 1.0123 for u in used]
        root = FakeROOT({self.paths["a"]: (used, total)})
        r = pms.read_meta(self.paths["a"], root)
        self.assertEqual(r["entries"], 300)
        self.assertEqual(r["bytes"], 7)
        s_u = 0.0
        for u in used:
            s_u += u
        s_t = 0.0
        for t in total:
            s_t += t
        self.assertEqual(r["used"], s_u)            # the probe.py loop: sequential double sums, entry order
        self.assertEqual(r["total"], s_t)
        self.assertTrue(root.opened[0].closed)

    def test_missing_pot_total_is_none_not_zero(self):
        r = pms.read_meta(self.paths["b"], FakeROOT({self.paths["b"]: ([2.0, 3.0], None)}))
        self.assertIsNone(r["total"])
        self.assertEqual(r["used"], 5.0)

    def test_error_classes(self):
        root = FakeROOT({self.paths["c"]: "null", self.paths["d"]: "zombie", self.paths["e"]: "nometa",
                         self.paths["f"]: "noused", self.paths["g"]: ([1.0, 2.0], [1.0, 2.0], 1)})
        self.assertEqual(pms.read_meta(self.paths["c"], root), {"error": "open failed"})
        self.assertEqual(pms.read_meta(self.paths["d"], root), {"error": "open failed"})
        self.assertEqual(pms.read_meta(self.paths["e"], root), {"error": "no Meta tree"})
        self.assertEqual(pms.read_meta(self.paths["f"], root), {"error": "Meta has no POT_Used"})
        self.assertEqual(pms.read_meta(self.paths["g"], root), {"error": "Meta entry 1 unreadable"})
        self.assertTrue(all(f.closed for f in root.opened))
        self.assertEqual(pms.read_meta(os.path.join(self.d, "absent.root"), root)["error"], "stat: FileNotFoundError")


class Rule(unittest.TestCase):
    def setUp(self):
        self.rows = rows_one_per_playlist()
        self.exp = {p: 1e20 * (i + 1) for i, p in enumerate(PL)}
        self.U = math.fsum(self.exp.values())

    def results(self, ratio=1.0, **over):
        out = []
        for _, p in self.rows:
            out.append(over.get(p, ok(self.exp[p], self.exp[p] * ratio)))
        return out

    def test_supported_inside_half_unit(self):
        r = pms.PRINTED / self.U                   # T lands on 1.061e21 exactly (to rounding)
        s, tsv, rc = pms.summarize(self.rows, self.results(r), self.exp)
        self.assertEqual((s["verdict"], rc), ("SUPPORTED", 0))
        self.assertLessEqual(abs(s["T_total"] - pms.PRINTED), pms.HALF_UNIT)
        self.assertEqual(s["self_check"], "PASS")
        self.assertIn("T_over_U_per_playlist", s)
        self.assertNotEqual(tsv[0][6], "-")

    def test_refuted_outside_half_unit(self):
        r = (pms.PRINTED + 6e17) / self.U
        s, _, rc = pms.summarize(self.rows, self.results(r), self.exp)
        self.assertEqual((s["verdict"], rc), ("REFUTED", 0))
        self.assertGreater(s["T_minus_printed"], pms.HALF_UNIT)

    def test_half_unit_boundary_both_sides(self):
        base = {p: 0.0 for p in PL}
        exp = {p: 1.0 for p in PL}
        for t_total, want in ((pms.PRINTED + pms.HALF_UNIT, "SUPPORTED"), (pms.PRINTED - pms.HALF_UNIT, "SUPPORTED"),
                              (pms.PRINTED + 2 * pms.HALF_UNIT, "REFUTED")):
            res = [ok(1.0, t_total if p == "1A" else base[p]) for _, p in self.rows]
            s, _, _ = pms.summarize(self.rows, res, exp)
            self.assertEqual(s["verdict"], want, t_total)

    def test_self_check_tolerance_edge(self):
        e = dict(self.exp)
        e["1C"] = self.exp["1C"] * (1 + 0.9e-12)
        s, _, _ = pms.summarize(self.rows, self.results(), e)
        self.assertEqual(s["self_check"], "PASS")
        e["1C"] = self.exp["1C"] * (1 + 1.1e-12)
        s, _, rc = pms.summarize(self.rows, self.results(), e)
        self.assertEqual((s["verdict"], rc, s["self_check_mismatch"]), ("STOP", 4, ["1C"]))

    def test_stop_reports_no_t_anywhere(self):
        e = dict(self.exp)
        e["1P"] *= 1.001
        s, tsv, rc = pms.summarize(self.rows, self.results(1.0123), e)
        self.assertEqual((s["verdict"], rc), ("STOP", 4))
        self.assertEqual(s["reason"], "file set or reader differs from production")
        self.assertFalse({"T", "T_total", "T_over_U", "T_over_U_per_playlist", "T_minus_printed"} & set(s))
        self.assertTrue(all(r[6] == "-" for r in tsv))

    def test_read_error_is_stop(self):
        s, tsv, rc = pms.summarize(self.rows, self.results(**{"1G": {"error": "no Meta tree"}}), self.exp)
        self.assertEqual((s["verdict"], rc), ("STOP", 4))
        self.assertEqual(s["read_errors"][0]["error"], "no Meta tree")
        self.assertTrue(tsv[6][6].startswith("ERROR"))

    def test_undetermined_names_count_and_paths(self):
        s, tsv, rc = pms.summarize(self.rows, self.results(**{"1L": ok(self.exp["1L"], None)}), self.exp)
        self.assertEqual((s["verdict"], rc), ("UNDETERMINED", 3))
        self.assertEqual(s["no_pot_total"]["count"], 1)
        self.assertEqual(s["no_pot_total"]["paths"], [self.rows[7][0]])
        self.assertNotIn("T_total", s)

    def test_stop_takes_precedence_over_undetermined(self):
        e = dict(self.exp)
        e["1A"] *= 2
        s, _, rc = pms.summarize(self.rows, self.results(**{"1L": ok(self.exp["1L"], None)}), e)
        self.assertEqual((s["verdict"], rc), ("STOP", 4))

    def test_one_result_per_row(self):
        with self.assertRaises(pms.InputError):
            pms.summarize(self.rows, self.results()[:-1], self.exp)


class Inputs(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="pmsi-")

    def tearDown(self):
        shutil.rmtree(self.d)

    def write(self, name, text):
        p = os.path.join(self.d, name)
        with open(p, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        return p

    def good_rows(self):
        return [f"/pscratch/sd/j/josephrb/minerva/minerva_large_files/Data/Playlist1A/r{i}.root" for i in range(1818)]

    def test_committed_readset_loads(self):
        rows = pms.load_readset(os.path.join(PKG, "readset-potread.tsv"))
        self.assertEqual(len(rows), 1818)
        counts = {p: sum(1 for _, q in rows if q == p) for p in PL}
        self.assertEqual(counts, {"1A": 253, "1B": 47, "1C": 102, "1D": 283, "1E": 219, "1F": 260, "1G": 233,
                                  "1L": 15, "1M": 202, "1N": 138, "1O": 26, "1P": 40})   # the spec's counts

    def test_readset_refusals(self):
        g = self.good_rows()
        cases = {
            "header": "path\tmode\n" + "".join(f"{p}\tplain\n" for p in g),
            "mode": "path\tread_mode\n" + "".join(f"{p}\tnoatime\n" for p in g),
            "dup": "path\tread_mode\n" + "".join(f"{p}\tplain\n" for p in g[:-1] + g[:1]),
            "short": "path\tread_mode\n" + "".join(f"{p}\tplain\n" for p in g[:-1]),
            "outside": "path\tread_mode\n" + "".join(f"{p}\tplain\n" for p in g[:-1] + ["/pscratch/sd/j/josephrb/other/x.root"]),
            "mcdir": "path\tread_mode\n" + "".join(f"{p}\tplain\n" for p in g[:-1] + [g[0].replace("/Data/", "/MC/")]),
            "crlf": "path\tread_mode\r\n" + "".join(f"{p}\tplain\r\n" for p in g),
            "tape": "path\tread_mode\n" + "".join(f"{p}\tplain\n" for p in g[:-1] + [g[0].replace("Playlist1A/", "Playlist1A/.tape/")]),
        }
        for k, text in cases.items():
            with self.assertRaises(pms.InputError, msg=k):
                pms.load_readset(self.write(k + ".tsv", text))

    def test_expected_refusals(self):
        good = {p: 1e19 for p in PL}
        for k, d in {"missing": {p: 1e19 for p in PL[:-1]}, "int": {**good, "1A": 10},
                     "neg": {**good, "1B": -1.0}, "extra": {**good, "1Z": 1.0}}.items():
            with self.assertRaises(pms.InputError, msg=k):
                pms.load_expected(self.write(k + ".json", json.dumps(d)))
        with self.assertRaises((pms.InputError, ValueError)):
            pms.load_expected(self.write("nan.json", '{"1A": NaN' + "".join(f', "{p}": 1.0' for p in PL[1:]) + "}"))

    def test_main_end_to_end_and_refusals(self):
        rs = os.path.join(PKG, "readset-potread.tsv")
        ex = os.path.join(PKG, "expected-u.json")
        e = pms.load_expected(ex)
        rows = pms.load_readset(rs)
        n = {p: sum(1 for _, q in rows if q == p) for p in PL}

        def reader(paths, workers):
            self.assertEqual(workers, 3)
            return [ok(e[pms.PATH_RE.match(p).group(1)] / n[pms.PATH_RE.match(p).group(1)], None) for p in paths]
        out = os.path.join(self.d, "out")
        rc = pms.main(["--readset", rs, "--expected", ex, "--out", out, "--workers", "3"], reader=reader)
        self.assertEqual(rc, 3)                                       # U passes (to 1e-12), no POT_Total anywhere
        s = json.load(open(os.path.join(out, "potread-summary.json")))
        self.assertEqual((s["self_check"], s["verdict"], s["no_pot_total"]["count"]), ("PASS", "UNDETERMINED", 1818))
        with open(os.path.join(out, "potread.tsv")) as fh:
            lines = fh.read().splitlines()
        self.assertEqual(lines[0], "playlist\tpath\tbytes\tmtime\tmeta_entries\tPOT_Used\tPOT_Total")
        self.assertEqual(len(lines), 1819)
        self.assertEqual(pms.main(["--readset", rs, "--expected", ex, "--out", out], reader=reader), 2)  # out exists
        self.assertEqual(pms.main(["--readset", rs, "--expected", ex, "--out", out + "2", "--workers", "0"],
                                  reader=reader), 2)
        self.assertFalse(os.path.exists(out + "2"))


class Generated(unittest.TestCase):
    def test_fill_check_ok(self):
        r = subprocess.run([sys.executable, "-I", "-B", os.path.join(PKG, "fill_potread_pins.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "fill_potread_pins --check: OK"), r.stderr)

    def test_expected_equals_potcheck(self):
        with open(os.path.join(REPO, "docs/orchestration/state/2d-closeout/playlist-spread-20261014/outputs/"
                                     "potcheck.json")) as fh:
            pc = json.load(fh)
        e = pms.load_expected(os.path.join(PKG, "expected-u.json"))
        for p in PL:
            k = f"/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/runEventLoopOmniFold_{p}.root"
            self.assertEqual(e[p], pc[k]["dataPOTUsed"])
        self.assertEqual(repr(math.fsum(e.values())), "1.057394261158926e+21")   # the spec's self-check sum


if __name__ == "__main__":
    unittest.main(verbosity=2)
