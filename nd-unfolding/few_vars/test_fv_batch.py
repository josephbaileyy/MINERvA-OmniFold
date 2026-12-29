#!/usr/bin/env python3
"""Tests of fv_batch.py with a stand-in for the member program. test_fv_five.py runs it with the real one.

    python3 -I -B test_fv_batch.py"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fv_batch as FB  # noqa: E402
import numpy as np  # noqa: E402

MEMBER = '''import hashlib, json, os, sys
from pathlib import Path
a = sys.argv[1:]
get = lambda n: a[a.index(n) + 1]
run, store, work = Path(get("--record")).parent.name, Path(get("--weights-dir")), Path(get("--record")).parent
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(get("--npz")) == get("--expect-npz-sha256") and sha(get("--bkg")) == get("--expect-bkg-sha256")
assert sha(get("--released")) == get("--expect-released-sha256")
if "--bank" in a:
    assert sorted(os.listdir(get("--bank"))) == ["B_0_tdw.npy", "B_0_wt.npy", "cv.npz"], os.listdir(get("--bank"))
base = Path(get("--npz")).parents[1]
print("side by side", len([x for x in os.listdir(base / "work")]))
if run in os.environ.get("FAIL", "").split(): sys.exit("why it failed")
if "--ratio" in a:
    assert sha(get("--ratio")) == get("--expect-ratio-sha256") and Path(get("--out")).name == run + ".npz"
    Path(get("--out")).write_text(run)
else:
    Path(get("--out")).mkdir(); (Path(get("--out")) / "p.npz").write_text(run)
f = store / f"{run}.w.npz"; f.write_text("w" + run)
own = sha(Path(get("--bank")) / "B_0_wt.npy") if "--bank" in a and run not in os.environ.get("OTHERWT", "").split() else "0"
bad = run in os.environ.get("NOWEIGHTS", "").split()
Path(get("--record")).write_text(json.dumps({"verdict": "PASS", "w_sha256": "1", "xsec_sha256": "2", "options": [x for x in a[:a.index("--")] if x.startswith("--must") or x.startswith("--comp") or x.startswith("--expect-x")], "variables": get("--variables"),
     "bank_weight_sha256": {"wt": own}, "weights": None if bad else {"path": str(f), "bytes": 9, "sha256": "3"}}))
'''


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class Batch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        for x in ("in", "out", "store", "mem"):
            (self.d / x).mkdir()
        (self.d / "member.py").write_text(MEMBER)
        self.missed = np.array([False, True, False, True])
        self.where = np.array([2, 0, 3, 1])
        np.savez(self.d / "map.npz", truth_row=self.where, missed=self.missed)
        rows = [self.row("w1", "weight", 1, "a", bank=True, swap=1), self.row("w2", "weight", 0, "a", bank=True), *[self.row(f"s{i}", "shifted", i == 1, f"s{i}") for i in (1, 2, 3)],
                self.row("p1", "period-replica", 1, "a"), self.row("p2", "period-replica", 0, "a"), self.row("g1", "generator", 1, "a", ratio=True), self.row("data_b{B}_j{J}", "replica", 1, "a")]
        self.write(rows)

    def file(self, name, values=None):
        p = self.d / "in" / name
        if not p.exists() and values is not None:
            np.save(p, np.asarray(values, np.float32))
        elif not p.exists():
            p.write_text(name)
        got = str(p), sha(p)
        os.utime(p, (1e9, 1.1e9))                          # last read before the last change: a normal read would move it
        return got

    def row(self, run, kind, first, event, bank=False, ratio=False, swap=0, limit=None, known=None):
        shared = [["--npz", *self.file(f"{event}.npz")], ["--bkg", *self.file("bkg.npz")]]
        shared += [["--bank", *self.file("cv.npz")], ["--flux-universe-file", *self.file("flux.root")]] if bank else []
        shared += [["--ratio", *self.file("ratio.json")]] if ratio else []
        own = [["B_0_wt.npy", *self.file(f"{run}-wt.npy", [1, 2, 3, 4])], ["B_0_tdw.npy", *self.file(f"{run}-tdw.npy", [10, 20, 30, 40])]] if bank else []
        return [run, kind, str(int(first)), "pvl_unfold" if ratio else "s5p_numerics", "pt,pz,eavail,q3,W", *map(json.dumps, (swap, limit, known or {"weights": False, "xsec": None})), json.dumps(shared), json.dumps(own), json.dumps(self.file(f"{event}.w.npz")), json.dumps(["--iters", "5"])]

    def write(self, rows):
        (self.d / "runs.tsv").write_text("\n".join("\t".join(r) for r in [FB.COLUMNS, *rows]) + "\n")

    def go(self, select, part="0/1", last=100, lanes=2, member=None, **env):
        os.environ.update(env)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rc = FB.main(["--runs", str(self.d / "runs.tsv"), "--select", select, "--part", part, "--out", str(self.d / "out"), "--store", str(self.d / "store"), "--lanes", str(lanes),
                              "--last-start", str(last), "--memory", str(self.d / "mem"), "--member", str(member or self.d / "member.py"), "--launcher-json", "[]", "--poll", "0.02", "--map", str(self.d / "map.npz"), "--map-sha256", sha(self.d / "map.npz")])
        finally:
            for k in env:
                del os.environ[k]
        self.assertEqual(list((self.d / "mem").iterdir()), [])
        k = part.split("/")[0]
        got = {x.split("\t")[0]: x.split("\t")[1:] for x in (self.d / f"out/part-{k}.tsv").read_text().splitlines()[1:]}
        return rc, got

    def test_the_selections_and_the_parts(self):
        for what, want in (("first", {"w1", "s1", "p1", "g1", "data_b1_j101"}), ("rest", {"w2", "s2", "s3"}), ("periods", {"p2"}), ("replicas:2-4", {"data_b2_j102", "data_b3_j103", "data_b4_j104"})):
            rows = FB.select(self.d / "runs.tsv", what)
            self.assertEqual({r["run"] for r in rows}, want)
        rc, a = self.go("rest", "0/2")
        rc2, b = self.go("rest", "1/2")
        self.assertEqual((rc, rc2, sorted([*a, *b])), (0, 0, ["s2", "s3", "w2"]))
        for bad in ("replicas:1-3", "replicas:3-2", "replicas:2-2001", "all"):
            with self.assertRaises(SystemExit):
                FB.select(self.d / "runs.tsv", bad)

    def test_what_it_leaves(self):
        rc, got = self.go("first")
        self.assertEqual((rc, {v[1] for v in got.values()}), (0, {"PASS"}))
        np.save(self.d / "want.npy", np.array([1, 10, 3, 20], np.float32))          # the missed events 1 and 3 take the rows 0 and 1 of the other list
        self.assertEqual(got["w1"][3:], ["1", "2", str(self.d / "store/weight/w1.w.npz"), "9", "3", sha(self.d / "want.npy")])
        self.assertEqual(got["g1"][-1], "-")
        self.assertEqual(sorted(str(p.relative_to(self.d / "store")) for p in (self.d / "store").rglob("*.npz")), ["generator/g1.w.npz", "period-replica/p1.w.npz", "replica/data_b1_j101.w.npz", "shifted/s1.w.npz", "weight/w1.w.npz"])
        self.assertEqual(sorted(p.name for p in (self.d / "out").iterdir()), ["part-0.tar", "part-0.tsv"])
        with tarfile.open(self.d / "out/part-0.tar") as t:         # readable to its end, with every run
            names = t.getnames()
            self.assertEqual(sorted(n for n in names if n.endswith(".npz")), sorted(f"{r}/product/{'g1' if r == 'g1' else 'p'}.npz" for r in got))
            logs = [t.extractfile(n).read().decode() for n in names if n.endswith("log.txt")]
        self.assertIn("side by side 2\n", logs)
        with self.assertRaises(FileExistsError):                   # the same part again
            self.go("first")

    def test_the_inputs_keep_their_access_times(self):
        self.go("first")
        self.assertEqual({p.stat().st_atime for p in (self.d / "in").iterdir()}, {1e9})

    def test_a_failed_run_stops_its_class_only(self):
        rc, got = self.go("rest", lanes=1, FAIL="s2")
        self.assertEqual(rc, 1)
        self.assertEqual((got["s2"][1], got["s3"][1], got["w2"][1]), ("exit 1", "not started: a run of class shifted failed", "PASS"))
        with tarfile.open(self.d / "out/part-0.tar") as t:
            self.assertIn("why it failed", t.extractfile("s2/log.txt").read().decode())
            self.assertEqual({n.split("/")[0] for n in t.getnames()}, {"s2", "w2"})

    def test_a_pass_without_weights_and_a_changed_input(self):
        rc, got = self.go("replicas:2-5", lanes=1, NOWEIGHTS="data_b2_j102", FAIL="data_b4_j104")      # the replicas stop after the second failure
        self.assertEqual((rc, got["data_b2_j102"][1]), (1, "no record of a passed run with weights"))
        self.assertEqual([got[f"data_b{b}_j{100 + b}"][1] for b in (3, 4, 5)], ["PASS", "exit 1", "not started: a run of class replica failed"])
        (self.d / "in/s3.npz").write_text("changed")
        (self.d / "out/part-0.tsv").unlink()
        rc, got = self.go("rest", lanes=1)
        self.assertEqual((rc, got["s2"][1], got["w2"][1]), (1, "PASS", "PASS"))
        self.assertRegex(got["s3"][1], r"^input: .*s3\.npz has sha256 ")
        (self.d / "in/s2.npz").write_text("changed")                              # a bad input stops its class like a failed run
        (self.d / "out/part-0.tsv").unlink()
        shutil.rmtree(self.d / "store")
        (self.d / "store").mkdir()
        rc, got = self.go("rest", lanes=1)
        self.assertRegex(got["s2"][1], r"^input: .*s2\.npz has sha256 ")
        self.assertEqual((rc, got["s3"][1], got["w2"][1]), (1, "not started: a run of class shifted failed", "PASS"))
        with self.assertRaises(OSError):                                          # a read that breaks off leaves no cut-off copy
            FB.copy_checked(self.d / "in", self.d / "cut", "0" * 64)
        self.assertFalse((self.d / "cut").exists())

    def test_no_time_left(self):
        rc, got = self.go("replicas:2-6", last=-1)
        self.assertEqual((rc, {v[1] for v in got.values()}, len(got)), (1, {"not started: no time left"}, 5))
        self.assertEqual(list((self.d / "store").rglob("*.npz")), [])

    def test_a_remade_file_has_a_number_of_rows_and_no_released_weights(self):
        rows = FB.select(self.d / "runs.tsv", "rest")
        r = next(x for x in rows if x["run"] == "s2") | {"released": {"rows": 7}}
        self.assertNotIn("--released", [x[0] for x in FB.Memory.shared(r)])
        a = argparse.Namespace(launcher=[], member="m.py", store=self.d)
        got = FB.command(a, r, self.d, [("--npz", "n", "1"), ("--bkg", "b", "2")], self.d)
        self.assertEqual((got[got.index("--rows") + 1], "--released" in got), ("7", False))

    def test_the_known_answers_reach_the_program(self):
        self.write([self.row("a", "weight", 1, "a"), self.row("b", "weight", 1, "a", limit=1e-3, known={"weights": True, "xsec": "f" * 64})])
        self.assertEqual(self.go("first")[0], 0)
        with tarfile.open(self.d / "out/part-0.tar") as t:
            a, b = (json.loads(t.extractfile(f"{x}/record.json").read()) for x in "ab")
        self.assertEqual((a["options"], b["options"], a["variables"]), ([], ["--must-equal-released", "--expect-xsec-sha256", "--completeness-limit"], "pt,pz,eavail,q3,W"))

    def test_a_run_that_read_other_weights_than_the_swapped_ones(self):
        rc, got = self.go("first", OTHERWT="w1")
        self.assertEqual((rc, got["w1"][1], got["g1"][1]), (1, "the run read other truth weights than the ones made for it", "PASS"))

    def test_maps_that_are_refused(self):
        (self.d / "a").mkdir()
        good = {"truth_row": self.where, "missed": self.missed}
        for i, bad in enumerate(({"missed": self.missed}, good | {"extra": self.where}, good | {"missed": self.missed.astype(int)}, good | {"missed": self.missed & False}, good | {"truth_row": self.where[:3]})):
            p = self.d / f"map{i}.npz"
            np.savez(p, **bad)
            with self.assertRaises(FB.Bad):
                FB.read_map(p, sha(p), self.d / "a")
            for x in (self.d / "a").iterdir():
                x.unlink()
        with self.assertRaises(FB.Bad):
            FB.read_map(self.d / "map.npz", "0" * 64, self.d / "a")
        self.assertEqual(list((self.d / "a").iterdir()), [])
        n, at, row = FB.read_map(self.d / "map.npz", sha(self.d / "map.npz"), self.d / "a")
        self.assertEqual((n, at.tolist(), row.tolist()), (4, [1, 3], [0, 1]))
        with open(self.d / "a/X_wt.npy", "wb") as f:                  # an older header: only a file that stays untouched keeps its sum
            np.lib.format.write_array(f, np.array([1, 10, 3, 20], np.float32), version=(2, 0))
        np.save(self.d / "a/X_tdw.npy", np.array([10, 20, 30, 40], np.float32))
        before = sha(self.d / "a/X_wt.npy")
        self.assertEqual((FB.swap(self.d / "a", "X", (n, at, row)), sha(self.d / "a/X_wt.npy")), (before, before))
        for wt, tdw in ((np.ones(4, np.float32), np.ones(5, np.float32)), (np.ones(4, np.float32), np.ones(4))):
            np.save(self.d / "a/X_wt.npy", wt), np.save(self.d / "a/X_tdw.npy", tdw)
            with self.assertRaises(FB.Bad):
                FB.swap(self.d / "a", "X", (n, at, row))


if __name__ == "__main__":
    unittest.main(warnings="ignore")
