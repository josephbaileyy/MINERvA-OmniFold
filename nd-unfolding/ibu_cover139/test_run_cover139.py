#!/usr/bin/env python3
"""run_cover139.py: who makes what, the real command lines through the real argument parsers, and whole parts with a stand-in for the unfolding program.

    python3 -B nd-unfolding/ibu_cover139/test_run_cover139.py [Class ...]"""
import contextlib
import io
import json
import sys
import tarfile
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibu_cover139 as C  # noqa: E402
import run_cover139 as D  # noqa: E402

B = C.bind139.modules()["ll5d_b"]
#: does what ibu_cover139.py does around the unfolding: the same arguments, file names and lines. FAULT: run by run, what goes wrong
STAND_IN = '''import json, os, sys
from pathlib import Path
a = sys.argv[1:]
get = lambda k: a[a.index(k) + 1]
out, fault = Path(get("--out")), json.loads(os.environ.get("FAULT", "{}"))
out.mkdir(parents=True, exist_ok=True)
names = [f"ibu_shifted_{get('--name')}.npz"] if a[0] == "shifted" else [f"ll5d_{get('--truth')}_{get('--role')}_{i}.npz" for i in get("--items").split(",")]
for n in names:
    what = fault.get(f"{out.name}/{n}")
    if what == "rc": sys.exit(6)
    if what != "no file": (out / n).write_bytes(n.encode())
    if what == "extra": (out / "extra.npz").write_bytes(b"x")
    if what != "silent": print(json.dumps({"out": n, "seconds_unfold": float(os.environ.get("SECONDS_EACH", 0.01))}), flush=True)
(out / f"atime-{os.getpid()}.json").write_text("{}")
sys.exit(16 if fault.get(f"{out.name}/{names[0]}") == "atime" else 0)
'''


class Layout(unittest.TestCase):
    def test_everything_is_made_once(self):
        r, trial, part = D.roster(), D.trial_runs(), D.part_of()
        self.assertEqual((len(r), len(set(r)), len({x.name for x in r}), len(trial), len(part)), (1431, 1431, 1431, 4, 1427))
        self.assertEqual({*trial, *part}, set(r))
        self.assertFalse(set(trial) & set(part))
        self.assertEqual({x.item for x in r if x.role == "toy" and x.truth == "ar23"}, {f"all_{s}" for s in range(4831000, 4831300)})
        self.assertEqual([x.name for x in trial], [f"main/ll5d_{t}_toy_all_{s}.npz" for t, s in (("g18", 4821000), ("g18", 4821001), ("ar23", 4831000), ("ar23", 4831001))])

    def test_a_repeat_never_meets_its_first_run(self):
        part, seen = D.part_of(), 0
        for r, k in part.items():
            if r.folder == "again" and r.role == "toy":
                self.assertIn(D.Run("main", *r[1:]), D.trial_runs())
                seen += 1
            elif r.folder in ("again", "again-own"):
                self.assertEqual(part[D.Run({"again": "main", "again-own": "own"}[r.folder], *r[1:])], 1 - k)
                seen += 1
        self.assertEqual(seen, 12)

    def test_both_parts_have_the_same_mix(self):
        n = [Counter(r.kind for r, k in D.part_of().items() if k == p) for p in (0, 1)]
        self.assertEqual(set(n[0]) | set(n[1]), {"toy", "stat", "central", "clipmean", "control", "block", "detector", "own weights", "shifted"})
        self.assertTrue(all(abs(n[0][x] - n[1][x]) <= 8 for x in n[0] | n[1]), n)
        self.assertLessEqual(abs(n[0]["toy"] - n[1]["toy"]), 1)

    def test_own_weights_where_the_reader_wants_them(self):
        own = Counter(r.folder for r in D.roster() if r.own)
        self.assertEqual(own, {"own": 350, "again-own": 2, "control": 2})

    def test_a_process_gets_members_of_one_kind(self):
        runs = [r for r, k in D.part_of().items() if k == 0]
        out = D.chunks(runs)
        self.assertEqual(sorted(r for x in out for r in x), sorted(runs))
        self.assertTrue(all(len(x) <= (1 if x[0].folder == "shifted" else 8) and len({(*r[:3], r.own) for r in x}) == 1 for x in out))
        self.assertEqual(out[0][0].role, "toy")


class Commands(unittest.TestCase):
    """Every command of the whole test, through ibu_cover139.py's and ll5d_b.py's own parsers."""

    def test_every_command_says_what_the_run_is(self):
        w, seen = D.world(), []
        for runs in D.chunks(D.roster()):
            cmd = D.command(runs, w, Path("/node"))
            self.assertEqual(cmd[1:4], ["-I", "-B", str(HERE / "ibu_cover139.py")])
            got = {}
            with mock.patch.object(C, "unfold", lambda a, rest: got.update(a=a, rest=rest) or 0), mock.patch.object(C, "shifted", lambda a: got.update(a=a) or 0):
                self.assertEqual(C.main(cmd[4:]), 0)
            a, r = got["a"], runs[0]
            if r.folder == "shifted":
                row = dict(x.split("\t", 1) for x in (HERE / "shifted-muons.tsv").read_text().splitlines())[r.item].split("\t")
                self.assertEqual((a.name, str(a.npz[0]), a.npz[1], str(a.bkg[0]), a.bkg[1], str(a.out)), (r.item, *row, "/node/shifted"))
                seen += runs
                continue
            self.assertEqual((a.own is not None, a.expect_pins_sha256), (r.own, C.bind139.read_pins()["sha256"]))
            if r.own:
                self.assertEqual(C.own139.read_list(C.own139.bytes_of(D.REPO / a.own), a.expect_own_sha256)["map"]["path"], str(a.map))
            with mock.patch.object(B, "run_unfold", lambda x: got.update(b=x) or 0):
                B.main(got["rest"])
            b = got["b"]
            self.assertEqual((b.truth, b.role, str(b.out), b.threads), (r.truth, r.role, f"/node/{r.folder}", 4))
            self.assertEqual((str(b.npz), str(b.bkg)), (w["files"]["--npz"]["path"], w["files"]["--bkg"]["path"]))
            self.assertEqual(b.clip_prep and (str(b.clip_prep), b.expect_clip_prep_sha256), tuple(w["clip_prep"][r.truth].values()) if r.role == "clipmean" else None)
            for k in ("pins", "manifest"):
                self.assertTrue((D.REPO / getattr(b, k)).is_file())
            seen += [D.Run(r.folder, b.truth, b.role, i) for i in b.items.split(",")]
        self.assertEqual(sorted(seen), sorted(D.roster()))

    def test_mixed_shares_are_refused(self):
        a = D.trial_runs()
        with self.assertRaises(C.Stop):
            D.command([a[0], a[2]], D.world(), Path("/node"))


class Parts(unittest.TestCase):
    """Whole parts with the stand-in program."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="run-cover-"))
        self.addCleanup(__import__("shutil").rmtree, self.tmp)
        prog = self.tmp / "stand_in.py"
        prog.write_text(STAND_IN)
        for p in (mock.patch.object(D, "PROGRAM", prog), mock.patch.object(D, "free_memory", lambda: 500e9)):
            p.start()
            self.addCleanup(p.stop)

    def part(self, step="trial", k=0, fault=None, seconds=0.01, **patches):
        root = Path(tempfile.mkdtemp(dir=self.tmp))
        (root / "node").mkdir()
        (root / "out").mkdir()
        with mock.patch.dict("os.environ", {"FAULT": json.dumps(fault or {}), "SECONDS_EACH": str(seconds)}), mock.patch.multiple(D, **{"MARGIN": D.MARGIN, **patches}), \
                mock.patch.object(D.Pool.__init__, "__defaults__", (0.02,)), mock.patch.object(D.work, "__defaults__", (0.02,)), contextlib.redirect_stdout(io.StringIO()) as text:
            rc = D.main([step, "--part", str(k), "--node", str(root / "node"), "--out", str(root / "out")])
        with tarfile.open(root / "out" / f"part-{k}.tar") as t:
            files = {m.name: t.extractfile(m).read() for m in t}
        rows = [x.split("\t") for x in files.pop(f"part-{k}.tsv").decode().splitlines()]
        self.assertTrue(files.pop(f"node-{k}.txt").strip())
        self.assertEqual({n: (h, int(b)) for n, h, b in rows}, {n: (__import__("hashlib").sha256(b).hexdigest(), len(b)) for n, b in files.items()})
        self.assertTrue(all(b.decode() == Path(n).name for n, b in files.items()))
        self.assertEqual(rc == 0, f"DONE {step} part {k}" in text.getvalue())
        return rc, text.getvalue(), set(files)

    def test_the_trial(self):
        rc, text, files = self.part()
        self.assertEqual((rc, files), (0, {r.name for r in D.trial_runs()}), text)
        self.assertEqual(text.count("PASS "), 2)
        self.assertRegex(text, r"PREDICTED \d+\.\d\d node-hours for all 1431 unfoldings")

    def test_the_main_job(self):
        got = [self.part("main", k, CHUNK=40) for k in (0, 1)]
        for k, (rc, text, files) in enumerate(got):
            self.assertEqual((rc, files), (0, {r.name for r, p in D.part_of().items() if p == k}), text[-800:])
            self.assertIn("PROCESSES 24 of 24", text)
        self.assertEqual(len(got[0][2] | got[1][2]), 1427)

    def test_a_prediction_above_the_limit_stops_the_trial(self):
        rc, text, files = self.part(seconds=400)                       # 2 * 1431 * 400 s / 24 processes = 13 h
        self.assertEqual((rc, len(files)), (7, 4), text)
        self.assertIn("the director is asked", text)
        rc, text, _ = self.part(seconds=200)
        self.assertEqual(rc, 0, text)

    def test_what_a_failed_process_does(self):
        toy = D.trial_runs()[0].name
        for fault, files in (("rc", 2), ("no file", 3), ("silent", 4), ("atime", 4)):
            rc, text, got = self.part(fault={toy: fault})
            self.assertEqual((rc, len(got), text.count("FAIL ")), (3, files, 1), fault)
        rc, text, got = self.part(fault={toy: "extra"})
        self.assertEqual((rc, len(got)), (5, 4), text)
        self.assertIn("extra", text)

    def test_after_a_failure_nothing_new_starts(self):
        rc, text, got = self.part("main", 0, fault={next(r for r, k in D.part_of().items() if k == 0 and r.role == "toy").name: "rc"})
        self.assertEqual((rc, text.count("FAIL "), text.count("PASS ")), (3, 1, 8), text)
        self.assertEqual(len(got), 8)

        (self.tmp / "logs").mkdir()
        runs = D.trial_runs()
        with mock.patch.dict("os.environ", {"FAULT": json.dumps({runs[1].name: "rc"})}), contextlib.redirect_stdout(io.StringIO()):
            pool = D.Pool(D.world(), self.tmp / "node", self.tmp / "logs", D.time.time(), 60, 0.02)
            pool.run([[r] for r in runs], 1)                       # one at a time: the second fails, the last two never start
        self.assertEqual((len(pool.rows), len(pool.failed), pool.late), (2, 1, 0))

    def test_no_time_and_no_memory(self):
        rc, text, _ = self.part("main", 1, seconds=300)
        self.assertEqual(rc, 7, text)
        self.assertIn("doesn't fit into this job's time", text)
        rc, text, got = self.part(LAST_START={"trial": -1.0})
        self.assertEqual((rc, got), (4, set()), text)
        rc, text, _ = self.part(free_memory=lambda: 1e6)
        self.assertEqual(rc, 7, text)
        self.assertIn("not even one process fits", text)

    def test_the_number_of_processes_follows_the_memory(self):
        self.assertEqual([D.fitting(20e9, 500e9), D.fitting(10e9, 500e9), D.fitting(100e9, 121e9)], [20, 24, 1])
        with self.assertRaises(D.Stop):
            D.fitting(100e9, 119e9)

    def test_the_hours(self):
        toy, block = D.trial_runs()[0], D.Run("main", "g18", "block", "MaRES_0")
        rows = [{"runs": [toy], "seconds": [90.0, 100.0], "load": 60.0}, {"runs": [block], "seconds": [20.0], "load": 30.0}]
        self.assertAlmostEqual(D.hours(rows, Counter(toy=600, block=100, stat=10), 90, 20), 2 * ((600 * 100 + 100 * 20 + 10 * 100 + 90 * 60) / 20 + 800) / 3600)


if __name__ == "__main__":
    unittest.main()
