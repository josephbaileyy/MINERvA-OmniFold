#!/usr/bin/env python3
"""Tests of pot_meta_sum.py with a fake PyROOT (no ROOT on the fleet or the laptop). Covered:
- planted Meta trees with known sums;
- the preflight (canonical path, regular file, one link) and the identity check after the read;
- every per-file error class;
- the frozen rule's order (STOP before UNDETERMINED before SUPPORTED/REFUTED) and its two boundaries, written as the
  spec's literals (1e-12 relative, 5e17 absolute around 1.061e21), not read from the module;
- the readset and expected-table refusals;
- main() end to end, including the atomic output pair;
- the committed generated files against their sources.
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
PL = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")    # the spec's 12 playlists
SPEC_PRINTED = 1.061e21          # the spec's printed exposure
SPEC_HALF_UNIT = 5e17            # the spec's half-unit of the printed last digit
SPEC_REL_TOL = 1e-12             # the spec's self-check tolerance


class FakeBranch:
    def __init__(self, tree, name):
        self.tree, self.name = tree, name

    def GetEntry(self, i):
        return 0 if (self.name, i) in self.tree.short else 8

    def GetEntries(self):
        return self.tree.branch_entries.get(self.name, len(self.tree._u))


class FakeTree:
    def __init__(self, used, total, broken_at=None, short=(), used_branch=True, branch_entries=None):
        self._u, self._t, self._broken, self.short = used, total, broken_at, set(short)
        self.branch_entries = branch_entries or {}
        self._has_used = used_branch
        self.POT_Used = self.POT_Total = None

    def GetBranch(self, name):
        if name == "POT_Used" and self._has_used:
            return FakeBranch(self, name)
        if name == "POT_Total" and self._t is not None:
            return FakeBranch(self, name)
        return None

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
            return FakeTree([1.0], [1.0], used_branch=False)
        if isinstance(self.spec, dict):
            return FakeTree(**self.spec)
        return FakeTree(*self.spec)

    def Close(self):
        self.closed = True


class FakeROOT:
    def __init__(self, specs):
        self.specs, self.opened = specs, []
        outer = self

        class T:
            @staticmethod
            def Open(path):
                spec = outer.specs[path]
                if spec == "null":
                    return None
                if spec == "raise":
                    raise OSError("planted")
                f = FakeFile(spec)
                outer.opened.append(f)
                return f
        self.TFile = T


def ok(used, total, n=1):
    return {"bytes": 10, "mtime": 1, "entries": n, "used": used, "total": total}


def rows_one_per_playlist():
    return [(f"/pscratch/sd/j/josephrb/minerva/minerva_large_files/Data/Playlist{p}/f{p}.root", p) for p in PL]


class ReadMeta(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="pms-"))
        self.paths = {}
        for k in "abcdefghijk":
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
        P = self.paths
        root = FakeROOT({P["c"]: "null", P["d"]: "zombie", P["e"]: "nometa", P["f"]: "noused",
                         P["g"]: ([1.0, 2.0], [1.0, 2.0], 1),
                         P["h"]: {"used": [1.0, 2.0], "total": [1.0, 2.0], "short": [("POT_Total", 1)]},
                         P["i"]: {"used": [1.0, 2.0], "total": [1.0, 2.0], "short": [("POT_Used", 0)]},
                         P["j"]: ([1.0, float("nan")], [1.0, 2.0]), P["k"]: "raise",
                         P["b"]: {"used": [1.0, 2.0], "total": [1.0, 2.0], "branch_entries": {"POT_Total": 1}}})
        want = {"c": "open failed", "d": "open failed", "e": "no Meta tree", "f": "Meta has no POT_Used",
                "g": "Meta entry 1 unreadable", "h": "Meta entry 1: POT_Total unreadable",
                "i": "Meta entry 0: POT_Used unreadable", "j": "Meta entry 1: POT_Used not finite",
                "k": "exception OSError", "b": "Meta branch POT_Total has 1 entries, the tree 2"}
        for k, e in want.items():
            self.assertEqual(pms.read_meta(P[k], root), {"error": e}, k)
        self.assertTrue(all(f.closed for f in root.opened))
        self.assertEqual(pms.read_meta(os.path.join(self.d, "absent.root"), root)["error"], "exception FileNotFoundError")

    def test_a_nonfinite_pot_total_is_an_error(self):
        p = self.paths["a"]
        for bad in (float("nan"), float("inf")):
            r = pms.read_meta(p, FakeROOT({p: ([1.0], [bad])}))
            self.assertEqual(r, {"error": "Meta entry 0: POT_Total not finite"})

    def test_preflight(self):
        P = self.paths
        self.assertEqual(set(pms.preflight(P["a"])), {"id"})
        os.symlink(P["a"], os.path.join(self.d, "link.root"))
        os.mkdir(os.path.join(self.d, "real"))
        shutil.copy(P["b"], os.path.join(self.d, "real", "x.root"))
        os.symlink(os.path.join(self.d, "real"), os.path.join(self.d, "ldir"))
        os.link(P["c"], os.path.join(self.d, "hard.root"))
        os.mkfifo(os.path.join(self.d, "fifo.root"))
        for p, e in ((os.path.join(self.d, "link.root"), "preflight: not its own canonical path"),
                     (os.path.join(self.d, "ldir", "x.root"), "preflight: not its own canonical path"),
                     (P["c"], "preflight: 2 links"), (os.path.join(self.d, "fifo.root"), "preflight: not a regular file"),
                     (os.path.join(self.d, "nope.root"), "preflight: FileNotFoundError")):
            self.assertTrue(pms.preflight(p)["error"].startswith(e), (p, pms.preflight(p)))

    def test_a_file_replaced_after_the_preflight_is_an_error(self):
        p = self.paths["a"]
        ident = pms.preflight(p)["id"]
        root = FakeROOT({p: ([1.0], [1.0])})
        self.assertNotIn("error", pms.read_meta(p, root, ident))
        os.rename(p, p + ".old")
        shutil.copy(p + ".old", p)                                    # same name, another inode
        self.assertEqual(pms.read_meta(p, root, ident), {"error": "the file changed between the preflight and the read"})


class Rule(unittest.TestCase):
    def setUp(self):
        self.rows = rows_one_per_playlist()
        self.exp = {p: 1e20 * (i + 1) for i, p in enumerate(PL)}
        self.U = math.fsum(self.exp.values())

    def results(self, ratio=1.0, **over):
        return [over.get(p, ok(self.exp[p], self.exp[p] * ratio)) for _, p in self.rows]

    def test_supported_inside_half_unit(self):
        s, tsv, rc = pms.summarize(self.rows, self.results(SPEC_PRINTED / self.U), self.exp)
        self.assertEqual((s["verdict"], rc), ("SUPPORTED", 0))
        self.assertLessEqual(abs(s["T_total"] - SPEC_PRINTED), SPEC_HALF_UNIT)
        self.assertEqual(s["self_check"], "PASS")
        self.assertIn("T_over_U_per_playlist", s)
        self.assertNotEqual(tsv[0][6], "-")

    def test_refuted_outside_half_unit(self):
        s, _, rc = pms.summarize(self.rows, self.results((SPEC_PRINTED + 6e17) / self.U), self.exp)
        self.assertEqual((s["verdict"], rc), ("REFUTED", 0))
        self.assertGreater(s["T_minus_printed"], SPEC_HALF_UNIT)

    def test_half_unit_boundary_both_sides(self):
        exp = {p: 1.0 for p in PL}
        for t_total, want in ((1.0615e21, "SUPPORTED"), (1.0605e21, "SUPPORTED"), (1.0616e21, "REFUTED"),
                              (1.0604e21, "REFUTED")):
            res = [ok(1.0, t_total if p == "1A" else 0.0) for _, p in self.rows]
            s, _, _ = pms.summarize(self.rows, res, exp)
            self.assertEqual(s["verdict"], want, t_total)

    def test_self_check_tolerance_edge(self):
        e = dict(self.exp)
        e["1C"] = self.exp["1C"] * (1 + 0.9 * SPEC_REL_TOL)
        s, _, _ = pms.summarize(self.rows, self.results(), e)
        self.assertEqual(s["self_check"], "PASS")
        e["1C"] = self.exp["1C"] * (1 + 1.1 * SPEC_REL_TOL)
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

    def test_read_error_is_stop_and_its_row_keeps_the_pot_total_column_dashed(self):
        s, tsv, rc = pms.summarize(self.rows, self.results(**{"1G": {"error": "no Meta tree"}}), self.exp)
        self.assertEqual((s["verdict"], rc), ("STOP", 4))
        self.assertEqual(s["read_errors"][0]["error"], "no Meta tree")
        self.assertEqual((tsv[6][6], tsv[6][7]), ("-", "no Meta tree"))

    def test_an_unreadable_file_stops_even_when_every_u_matches(self):
        # read 1, finding 16: an extra unreadable 1G file while the other 1G file carries all of 1G's U; the U check
        # alone passes, so only the read-error clause can STOP (mutant R6)
        rows = self.rows + [("/pscratch/sd/j/josephrb/minerva/minerva_large_files/Data/Playlist1G/x.root", "1G")]
        res = self.results(SPEC_PRINTED / self.U) + [{"error": "Meta entry 0 unreadable"}]
        s, tsv, rc = pms.summarize(rows, res, self.exp)
        self.assertEqual(s["self_check_mismatch"], [])
        self.assertEqual((s["verdict"], rc, s["self_check"]), ("STOP", 4, "FAIL"))
        self.assertFalse({"T", "T_total", "T_over_U"} & set(s))
        self.assertTrue(all(r[6] == "-" for r in tsv))
        res[7] = ok(self.exp["1L"], None)                              # and a missing POT_Total beside it: still STOP
        s, _, rc = pms.summarize(rows, res, self.exp)
        self.assertEqual((s["verdict"], rc), ("STOP", 4))

    def test_overflowing_sums_stop_and_the_summary_stays_writable(self):
        # read 2, new 1: finite per-file values whose playlist sum overflows; U still matches for T, and U itself
        rows = self.rows + [(self.rows[0][0].replace('f1A', 'g1A'), '1A')]
        for over in ({'T': 1e308}, {'U': 1e308}):
            res = self.results(SPEC_PRINTED / self.U) + [ok(0.0, 0.0)]
            if 'T' in over:
                res[0] = ok(self.exp['1A'], 1e308)
                res[-1] = ok(0.0, 1e308)
            else:
                res[0] = ok(1e308, 1.0)
                res[-1] = ok(1e308, 1.0)
            s, tsv, rc = pms.summarize(rows, res, self.exp)
            self.assertEqual((s['verdict'], rc, s['self_check']), ('STOP', 4, 'FAIL'), over)
            self.assertIn('T[1A]' if 'T' in over else 'U[1A]', s['nonfinite_sums'])
            self.assertFalse({'T', 'T_total', 'T_over_U'} & set(s))
            d = tempfile.mkdtemp(prefix='pmsov-')
            try:
                pms.write_out(os.path.join(d, 'out'), s, tsv)          # allow_nan=False must not raise
                self.assertTrue(os.path.isfile(os.path.join(d, 'out', 'potread-summary.json')))
            finally:
                shutil.rmtree(d)

    def test_undetermined_names_count_and_paths(self):
        s, tsv, rc = pms.summarize(self.rows, self.results(**{"1L": ok(self.exp["1L"], None)}), self.exp)
        self.assertEqual((s["verdict"], rc), ("UNDETERMINED", 3))
        self.assertEqual(s["no_pot_total"], {"count": 1, "paths": [self.rows[7][0]]})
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
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="pmsi-"))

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
        body = lambda paths, mode="plain", nl="\n": "".join(f"{p}\t{mode}{nl}" for p in paths)   # noqa: E731
        cases = {
            "header": "path\tmode\n" + body(g), "mode": "path\tread_mode\n" + body(g, "noatime"),
            "dup": "path\tread_mode\n" + body(g[:-1] + g[:1]), "short": "path\tread_mode\n" + body(g[:-1]),
            "outside": "path\tread_mode\n" + body(g[:-1] + ["/pscratch/sd/j/josephrb/other/x.root"]),
            "mcdir": "path\tread_mode\n" + body(g[:-1] + [g[0].replace("/Data/", "/MC/")]),
            "crlf": "path\tread_mode\r\n" + body(g, nl="\r\n"),
            "tape": "path\tread_mode\n" + body(g[:-1] + [g[0].replace("Playlist1A/", "Playlist1A/.tape/")]),
            "1Z": "path\tread_mode\n" + body(g[:-1] + [g[0].replace("Playlist1A", "Playlist1H")]),
            "fields": "path\tread_mode\n" + body(g[:-1]) + g[-1] + "\tplain\textra\n", "empty": "",
            "nul": "path\tread_mode\n" + body(g[:-1] + [g[-1].replace("r1817", "r18\x0017")]),
        }
        for k, text in cases.items():
            with self.assertRaises(pms.InputError, msg=k):
                pms.load_readset(self.write(k + ".tsv", text))

    def test_expected_refusals(self):
        good = {p: 1e19 for p in PL}
        for k, d in {"missing": {p: 1e19 for p in PL[:-1]}, "int": {**good, "1A": 10}, "zero": {**good, "1C": 0.0},
                     "neg": {**good, "1B": -1.0}, "extra": {**good, "1Z": 1.0}}.items():
            with self.assertRaises(pms.InputError, msg=k):
                pms.load_expected(self.write(k + ".json", json.dumps(d)))
        with self.assertRaises((pms.InputError, ValueError)):
            pms.load_expected(self.write("nan.json", '{"1A": NaN' + "".join(f', "{p}": 1.0' for p in PL[1:]) + "}"))
        dup = "{" + ", ".join(f'"{p}": 1.0' for p in PL) + ', "1A": 2.0}'
        with self.assertRaises(pms.InputError, msg="dup"):
            pms.load_expected(self.write("dup.json", dup))
        with self.assertRaises(pms.InputError, msg="list"):
            pms.load_expected(self.write("list.json", "[1.0]"))

    def test_main_end_to_end_and_refusals(self):
        rs = os.path.join(PKG, "readset-potread.tsv")
        ex = os.path.join(PKG, "expected-u.json")
        e = json.load(open(ex))
        n = {p: 0 for p in PL}
        for ln in open(rs).read().splitlines()[1:]:
            n[ln.split("/Data/Playlist")[1][:2]] += 1
        seen = []

        def reader(jobs, workers):
            seen.append(workers)
            self.assertTrue(all(ident == (1, 1) for _, ident in jobs))      # the preflight's identity reaches the read
            return [ok(e[p.split("/Data/Playlist")[1][:2]] / n[p.split("/Data/Playlist")[1][:2]], None)
                    for p, ident in jobs]
        pre = lambda p: {"id": (1, 1)}                          # noqa: E731  the /pscratch paths are not here
        out = os.path.join(self.d, "out")
        rc = pms.main(["--readset", rs, "--expected", ex, "--out", out, "--workers", "3"], reader=reader, pre=pre)
        self.assertEqual((rc, seen), (3, [3]))                  # U passes (to 1e-12), no POT_Total anywhere
        s = json.load(open(os.path.join(out, "potread-summary.json")))
        self.assertEqual((s["self_check"], s["verdict"], s["no_pot_total"]["count"]), ("PASS", "UNDETERMINED", 1818))
        with open(os.path.join(out, "potread.tsv")) as fh:
            lines = fh.read().splitlines()
        self.assertEqual(lines[0], "playlist\tpath\tbytes\tmtime\tmeta_entries\tPOT_Used\tPOT_Total\terror")
        self.assertEqual(len(lines), 1819)
        self.assertEqual(sorted(os.listdir(self.d)), ["out"])     # no .partial left behind
        for args in (["--out", out], ["--out", out + "2", "--workers", "0"], ["--out", out + "3", "--workers", "65"]):
            self.assertEqual(pms.main(["--readset", rs, "--expected", ex, *args], reader=reader, pre=pre), 2)
        os.mkdir(out + "4.partial")
        self.assertEqual(pms.main(["--readset", rs, "--expected", ex, "--out", out + "4"], reader=reader, pre=pre), 2)
        self.assertEqual(sorted(os.listdir(self.d)), ["out", "out4.partial"])
        self.assertEqual(seen, [3])

    def test_a_preflight_refusal_stops_before_any_read(self):
        rs = os.path.join(PKG, "readset-potread.tsv")
        ex = os.path.join(PKG, "expected-u.json")
        first = open(rs).read().splitlines()[1].split("\t")[0]
        pre = lambda p: {"error": "preflight: 2 links"} if p == first else {"id": (1, 1)}   # noqa: E731

        def reader(jobs, workers):
            raise AssertionError("no file may be opened after a preflight refusal")
        out = os.path.join(self.d, "out")
        self.assertEqual(pms.main(["--readset", rs, "--expected", ex, "--out", out], reader=reader, pre=pre), 4)
        s = json.load(open(os.path.join(out, "potread-summary.json")))
        self.assertEqual((s["verdict"], len(s["read_errors"])), ("STOP", 1818))
        self.assertEqual(s["read_errors"][0], {"path": first, "error": "preflight: 2 links"})

    def test_a_lost_worker_raises_instead_of_a_verdict(self):
        rs = os.path.join(PKG, "readset-potread.tsv")
        ex = os.path.join(PKG, "expected-u.json")

        def reader(jobs, workers):
            raise TimeoutError("planted")
        out = os.path.join(self.d, "out")
        with self.assertRaises(TimeoutError):
            pms.main(["--readset", rs, "--expected", ex, "--out", out], reader=reader, pre=lambda p: {"id": (1, 1)})
        self.assertFalse(os.path.lexists(out))


class Output(unittest.TestCase):
    def setUp(self):
        self.d = os.path.realpath(tempfile.mkdtemp(prefix="pmso-"))

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_a_summary_that_cannot_be_written_leaves_no_out(self):
        # read 1, finding 12: the outputs appear only whole (out.partial, then a rename); NaN is refused, never written
        out = os.path.join(self.d, "out")
        with self.assertRaises(ValueError):
            pms.write_out(out, {"verdict": "STOP", "x": float("nan")}, [])
        self.assertFalse(os.path.lexists(out))
        self.assertTrue(os.path.isdir(out + ".partial"))

    def test_a_hung_worker_raises_at_the_pool_timeout(self):
        sys.modules.setdefault("pot_meta_sum", pms)
        keep = (pms._one, pms.POOL_TIMEOUT_S)
        pms._one, pms.POOL_TIMEOUT_S = _sleeper, 1
        try:
            import multiprocessing as mp
            import time
            t0 = time.monotonic()
            with self.assertRaises(mp.TimeoutError):
                pms.read_all([("/x", (0, 0)), ("/y", (0, 0))], 2)
            self.assertLess(time.monotonic() - t0, 4)
        finally:
            pms._one, pms.POOL_TIMEOUT_S = keep


def _sleeper(job):
    import time
    time.sleep(5)
    return {"error": "slept"}


class Generated(unittest.TestCase):
    def test_fill_check_ok(self):
        r = subprocess.run([sys.executable, "-I", "-B", os.path.join(PKG, "fill_potread_pins.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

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
