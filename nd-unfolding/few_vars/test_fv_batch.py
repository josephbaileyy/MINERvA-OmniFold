#!/usr/bin/env python3
"""Tests of fv_batch.py with a stand-in for the member program, and one with the real one (needs lightgbm, like test_fv_member.py).

    python3 -I -B test_fv_batch.py"""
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

MEMBER = '''import hashlib, json, os, sys
from pathlib import Path
a = sys.argv[1:]
get = lambda n: a[a.index(n) + 1]
run, store, work = Path(get("--record")).parent.name, Path(get("--weights-dir")), Path(get("--record")).parent
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(get("--npz")) == get("--expect-npz-sha256") and sha(get("--bkg")) == get("--expect-bkg-sha256")
assert sha(get("--released")) == get("--expect-released-sha256")
if "--bank" in a:
    assert sorted(os.listdir(get("--bank"))) == ["B_0_wt.npy", "cv.npz"], os.listdir(get("--bank"))
base = Path(get("--npz")).parents[1]
print("side by side", len([x for x in os.listdir(base / "work")]))
if run in os.environ.get("FAIL", "").split(): sys.exit("why it failed")
if "--ratio" in a:
    assert sha(get("--ratio")) == get("--expect-ratio-sha256") and Path(get("--out")).name == run + ".npz"
    Path(get("--out")).write_text(run)
else:
    Path(get("--out")).mkdir(); (Path(get("--out")) / "p.npz").write_text(run)
f = store / f"{run}.w.npz"; f.write_text("w" + run)
bad = run in os.environ.get("NOWEIGHTS", "").split()
Path(get("--record")).write_text(json.dumps({"verdict": "PASS", "w_sha256": "1", "xsec_sha256": "2", "weights": None if bad else {"path": str(f), "bytes": 9, "sha256": "3"}}))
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
        rows = [self.row("w1", "weight", 1, "a", bank=True), self.row("w2", "weight", 0, "a", bank=True), *[self.row(f"s{i}", "shifted", i == 1, f"s{i}") for i in (1, 2, 3)],
                self.row("g1", "generator", 1, "a", ratio=True), self.row("data_b{B}_j{J}", "replica", 1, "a")]
        self.write(rows)

    def file(self, name):
        p = self.d / "in" / name
        p.parent.mkdir(exist_ok=True)
        if not p.exists():
            p.write_text(name)
        got = str(p), sha(p)
        os.utime(p, (1e9, 1.1e9))                          # last read before the last change: a normal read would move it
        return got

    def row(self, run, kind, first, event, bank=False, ratio=False):
        shared = [["--npz", *self.file(f"{event}.npz")], ["--bkg", *self.file("bkg.npz")]]
        shared += [["--bank", *self.file("cv.npz")], ["--flux-universe-file", *self.file("flux.root")]] if bank else []
        shared += [["--ratio", *self.file("ratio.json")]] if ratio else []
        own = [["B_0_wt.npy", *self.file(f"{run}-wt.npy")]] if bank else []
        return [run, kind, str(int(first)), "pvl_unfold" if ratio else "s5p_numerics", json.dumps(shared), json.dumps(own), json.dumps(self.file(f"{event}.w.npz")), json.dumps(["--iters", "5"])]

    def write(self, rows):
        (self.d / "runs.tsv").write_text("\n".join("\t".join(r) for r in [FB.COLUMNS, *rows]) + "\n")

    def go(self, select, part="0/1", last=100, lanes=2, member=None, **env):
        os.environ.update(env)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rc = FB.main(["--runs", str(self.d / "runs.tsv"), "--select", select, "--part", part, "--out", str(self.d / "out"), "--store", str(self.d / "store"), "--lanes", str(lanes),
                              "--last-start", str(last), "--memory", str(self.d / "mem"), "--member", str(member or self.d / "member.py"), "--launcher-json", "[]", "--poll", "0.02"])
        finally:
            for k in env:
                del os.environ[k]
        self.assertEqual(list((self.d / "mem").iterdir()), [])
        k = part.split("/")[0]
        got = {x.split("\t")[0]: x.split("\t")[1:] for x in (self.d / f"out/part-{k}.tsv").read_text().splitlines()[1:]}
        return rc, got

    def test_the_selections_and_the_parts(self):
        for what, want in (("first", {"w1", "s1", "g1", "data_b1_j101"}), ("rest", {"w2", "s2", "s3"}), ("replicas:2-4", {"data_b2_j102", "data_b3_j103", "data_b4_j104"})):
            rows = FB.select(self.d / "runs.tsv", what)
            self.assertEqual({r["run"] for r in rows}, want)
        rc, a = self.go("rest", "0/2")
        rc2, b = self.go("rest", "1/2")
        self.assertEqual((rc, rc2, sorted([*a, *b])), (0, 0, ["s2", "s3", "w2"]))
        for bad in ("replicas:1-3", "replicas:3-2", "replicas:2-2001", "all"):
            with self.assertRaises(SystemExit):
                FB.select(self.d / "runs.tsv", bad)

    def test_the_list_in_the_repository(self):
        first, rest = FB.select(HERE / "runs.tsv", "first"), FB.select(HERE / "runs.tsv", "rest")
        self.assertEqual((len(first), len({r["class"] for r in first}), len(rest)), (8, 8, 226))
        r, = FB.select(HERE / "runs.tsv", "replicas:2000-2000")
        self.assertEqual((r["run"], [x for x in r["argv"] if "pairs" in x]), ("data_b2000_j2100", ["--pairs=2000:2100"]))
        for r in first + rest:
            name, want = ("--arm", "e") if r["class"] == "generator" else ("--config", "R")
            self.assertEqual((r["argv"][r["argv"].index(name) + 1], r["argv"][r["argv"].index("--iters") + 1]), (want, "5"))
            self.assertTrue(all(len(sha) == 64 and path.startswith("/pscratch/sd/j/josephrb/") for _, path, sha in r["shared"] + r["own"]))

    def test_what_it_leaves(self):
        rc, got = self.go("first")
        self.assertEqual((rc, {v[1] for v in got.values()}), (0, {"PASS"}))
        self.assertEqual(got["w1"][3:], ["1", "2", str(self.d / "store/weight/w1.w.npz"), "9", "3"])
        self.assertEqual(sorted(str(p.relative_to(self.d / "store")) for p in (self.d / "store").rglob("*.npz")), ["generator/g1.w.npz", "replica/data_b1_j101.w.npz", "shifted/s1.w.npz", "weight/w1.w.npz"])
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
        rc, got = self.go("replicas:2-3", lanes=1, NOWEIGHTS="data_b2_j102")
        self.assertEqual((rc, got["data_b2_j102"][1]), (1, "no record of a passed run with weights"))
        self.assertIn("not started", got["data_b3_j103"][1])
        (self.d / "in/s3.npz").write_text("changed")
        (self.d / "out/part-0.tsv").unlink()
        rc, got = self.go("rest", lanes=1)
        self.assertEqual((rc, got["s2"][1], got["w2"][1]), (1, "PASS", "PASS"))
        self.assertRegex(got["s3"][1], r"^input: .*s3\.npz has sha256 ")

    def test_no_time_left(self):
        rc, got = self.go("replicas:2-6", last=-1)
        self.assertEqual((rc, {v[1] for v in got.values()}, len(got)), (1, {"not started: no time left"}, 5))
        self.assertEqual(list((self.d / "store").rglob("*.npz")), [])

    def test_with_the_real_program(self):
        import test_fv_member as TM
        if not TM.READY:
            self.skipTest("no lightgbm, or s5c_unfold.py has no select_variables")
        m = TM.Member
        m.setUpClass()
        try:
            f, b, fs, bs = m.five
            row = ["data_b{B}_j{J}", "replica", "1", "s5p_numerics", json.dumps([["--npz", str(f), fs], ["--bkg", str(b), bs]]), "[]", json.dumps([str(m.released), sha(m.released)]),
                   json.dumps(["--config", "R", "--iters", "2", "--construction", "data", "--pairs={B}:{J}", "--tag", "data", "--threads", "1"])]
            self.write([row])
            rc, got = self.go("replicas:3-3", member=HERE / "fv_member.py")
            self.assertEqual((rc, got["data_b3_j103"][1]), (0, "PASS"))
            w = self.d / "store/replica/data_b3_j103.w.npz"
            self.assertEqual(got["data_b3_j103"][5:], [str(w), str(w.stat().st_size), sha(w)])
        finally:
            m.doClassCleanups()


if __name__ == "__main__":
    unittest.main(warnings="ignore")
