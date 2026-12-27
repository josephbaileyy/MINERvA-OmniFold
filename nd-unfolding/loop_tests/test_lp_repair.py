"""Tests of lp_repair.py: the rule on made-up clusters, and the job loop_trees after a first job that stopped test D.

Run: python3 -B nd-unfolding/loop_tests/test_lp_repair.py
What is expected is typed here. The job runs in the made-up deploy of test_lp_probe.py, whose cloud file gets bad energies.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

import numpy as np

import test_lp_prep as TP
import test_sbatch_lp as TS
import lp_repair as R

TL, P, HERE = TS.TL, TP.P, Path(__file__).resolve().parent
NAN = float("nan")


def one(*energies):
    """An event with these energies in its first places."""
    e = np.zeros((12, 3), np.float32)
    e[:len(energies), 0], e[:, 1] = energies, 7
    return e


class Rule(unittest.TestCase):
    def test_what_is_bad_goes_and_what_is_behind_moves_up(self):
        count = {"negative": 0, "undefined": 0, "events": []}
        last = one(5, 4)
        last[11, 0] = -1
        block = np.stack([one(5, NAN, 3), one(-2, 4), one(float("inf"), float("-inf"), NAN), last, one(6, 2, 1)])
        got = R.without_bad(block, count)
        self.assertEqual([[float(x) for x in e if x] for e in got], [[5, 3], [4], [], [5, 4], [6, 2, 1]])
        self.assertTrue(np.all(np.isfinite(got)))
        self.assertEqual((count["negative"], count["undefined"], count["events"][0].tolist()), (2, 4, [True] * 4 + [False]))
        np.testing.assert_array_equal(P.clusters(got[:, :, None]), [[8, 2], [4, 1], [0, 0], [9, 2], [9, 3]])

    def test_a_block_without_bad_values_stays(self):
        block = np.stack([one(3, 2), one()])
        np.testing.assert_array_equal(R.without_bad(block, {"negative": 0, "undefined": 0, "events": []}), block[:, :, 0])

    def test_the_rule_is_the_bound_one(self):
        self.assertEqual((R.NOTE, R.ONE_IN), ("6ca13244ac1d683ef37d9219751c074fba1b0847961e2a6ba6149711d02a2f4e", 1000))


class Summaries(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.ev, self.pc = TP.files(self.d)
        (self.d / "prep").mkdir()
        self.det = np.flatnonzero(self.ev["pass_reco"])
        self.assertTrue(3000 > len(self.det) > 2900)  # so two detected events are within 1 in 1,000, and three are not

    def go(self, bad, **change):
        """``bad``: event -> (place, energy). Returns the record, or why test D stays stopped."""
        reco = np.array(self.pc["part_reco"], copy=True)
        for i, (j, e) in bad.items():
            reco[i, j, 0] = e
        TP.files(self.d, part_reco=reco, **change)
        pc, ev = self.d / "pc.npz", self.d / "ev.npz"
        self.L = types.SimpleNamespace(EXTRAS="prep/extras.npz", CLOUDS=str(pc), CLOUDS_SHA256=P.sha256_of(pc), sha256_path=P.sha256_of,
                                       check_stage=lambda rec: {"of_inputs_5d": ev}, M=types.SimpleNamespace(pin_of=lambda role: P.sha256_of(ev)),
                                       read_json=lambda f: json.loads(f.read_text()) if f.name != "stage.json" else {})
        return self.again()

    def again(self):
        with TL.contextlib.redirect_stdout(TL.io.StringIO()) as said:
            try:
                got = R.summaries(self.L, self.d, self.d / "log")
            except R.Stays as e:
                got = str(e)
        self.said = said.getvalue()
        return got

    def test_at_the_limit_and_just_over_it(self):
        a, b, c = (int(i) for i in self.det[:3])
        missed = {int(i): (0, NAN) for i in np.flatnonzero(~self.ev["pass_reco"])[:40]}  # these don't count for the limit
        got = self.go({a: (0, NAN), b: (11, -1.0), **missed})
        self.assertEqual({k: got[k] for k in ("pass", "why", "negative", "undefined", "events_with_one", "detected_with_one", "detected")},
                         {"pass": True, "why": None, "negative": 1, "undefined": 41, "events_with_one": 42, "detected_with_one": 2, "detected": len(self.det)})
        self.assertIn('"negative": 1, "undefined": 41, ', self.said)
        f = self.d / "prep/extras.npz"
        self.assertEqual(f.with_name("extras.npz.sha256").read_text(), f"{P.sha256_of(f)}  extras.npz\n")
        with np.load(f) as z:
            for i in (a, b, c):  # by hand
                e = [float(x) for k, x in enumerate(self.pc["part_reco"][i, :, 0]) if x > 0 and (i, k) not in ((a, 0), (b, 11))]
                np.testing.assert_allclose(z["clusters"][i], [sum(e), len(e)], rtol=1e-6)
            self.assertEqual(json.loads(str(z["record"]))["bad_clusters"], got)
        (self.d / "pc.npz").unlink()
        self.assertEqual(self.again(), got)  # it isn't counted twice
        for x in list((self.d / "prep").iterdir()):
            x.unlink()
        self.assertEqual(self.go({a: (0, NAN), b: (11, -1.0), c: (0, NAN)}), "more than 1 in 1000 detected events has a bad cluster")
        self.assertIn('"detected_with_one": 3, ', self.said)
        self.assertEqual([x.name for x in (self.d / "prep").iterdir()], ["repair.json"])
        (self.d / "pc.npz").unlink()
        self.assertIn("more than 1 in 1000", self.again())

    def test_everything_else_is_as_strict_as_before(self):
        i = int(next(i for i in self.det if self.pc["part_reco"][i, 2, 0] > 0))
        rise = self.pc["part_reco"].copy()
        rise[i, 1:3, 0] = rise[i, 2:0:-1, 0]
        for bad, change, why in (({i: (0, NAN)}, {"part_reco": rise}, "order of falling energy"), ({}, {"w_reco": self.ev["w_reco"] + 1}, "not the same events: w_reco"),
                                 ({}, {"part_reco": self.pc["part_reco"][:, :11]}, "has the shape")):
            with self.subTest(why):
                self.pc["part_reco"] = change.pop("part_reco", self.pc["part_reco"])
                self.assertIn(why, self.go(bad, **change))
                self.assertFalse((self.d / "prep/extras.npz").exists())
                (self.d / "prep/repair.json").unlink()
                self.setUp()
        self.go({})
        self.L.CLOUDS_SHA256 = "0" * 64
        (self.d / "prep/repair.json").unlink()
        self.assertIn("not the recorded one", self.again())

    def test_what_a_killed_job_left_is_set_aside(self):
        for x in ("extras.npz.partial", "extras.npz"):
            (self.d / "prep" / x).write_text("half")
        self.assertTrue(self.go({})["pass"])
        self.assertEqual(sorted(x.name for x in (self.d / "log/leftovers").iterdir()), ["extras.npz", "extras.npz.partial"])


class Job(TS.Base):
    def setUp(self):
        super().setUp()
        (self.out.parent / "lp_repair.py").write_bytes((HERE / "lp_repair.py").read_bytes())
        self.log, self.runs = self.out / "log-first", self.out / "runs"
        self.tool("seen", f'id=$(basename "$3" .time); [ ! -e {self.out}/prep/NO-D ] || echo "$id" >> {self.bin}/while-stopped\nexec {self.bin}/time "$@"')

    def stopped_first_job(self, bad):
        """A cloud file with this many (undefined, negative) energies, each in a detected event of its own, and the first job on it."""
        f, probe, old = self.d.clouds, "nd-unfolding/loop_tests/lp_probe.py", self.d.clouds.read_bytes()
        with np.load(f) as z:
            a = {k: z[k] for k in z.files}
        reco, det = a["part_reco"], a["pass_reco"].astype(bool)
        self.hit = np.flatnonzero(det & (reco[:, 1, 0] > 0))[:sum(bad)]
        reco[self.hit[:bad[0]], 0, 0], reco[self.hit[bad[0]:], 0, 0] = NAN, -1
        self.behind = [[float(x) for x in reco[i, 1:, 0] if x > 0] for i in self.hit]
        np.savez_compressed(f, **a)
        was, new = hashlib.sha256(old).hexdigest(), hashlib.sha256(f.read_bytes()).hexdigest()

        def back():
            f.write_bytes(old)
            self.d.replace(probe, {new: was})
            self.d.M.CLOUDS_SHA256 = was
            self.d.commit()
        self.addCleanup(back)
        self.d.replace(probe, {was: new})
        self.d.M.CLOUDS_SHA256 = new
        self.pin = self.d.commit()
        self.ready()
        self.d.call("tasks", "--run-dir", self.out, "--job", "trees")
        p = self.sh("first")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("a cluster's energy is negative or not finite", (self.out / "prep/NO-D").read_text())
        self.old_list = (self.log / "SHA256SUMS").read_text()
        self.assertEqual(len(self.old_list.splitlines()), 8)
        return int(det.sum())

    def trees(self):
        p = self.sh("trees", LP_LANES="4", LP_TIME_BIN=str(self.bin / "seen"))
        self.assertEqual((p.returncode, p.stderr), (0, ""), p.stdout)
        self.assertIn(" limit=2:00:00 ", p.stdout)
        return p.stdout, json.loads((self.out / "log-trees/DONE").read_text())

    def test_one_negative_and_one_undefined_energy(self):
        detected = self.stopped_first_job((1, 1))
        self.assertGreater(detected, 2000)
        (self.out.parent / "lp_repair.py").rename(self.out.parent / "x")
        self.refused("trees", "lp_repair.py is not the reviewed one")
        (self.out.parent / "x").rename(self.out.parent / "lp_repair.py")
        said, done = self.trees()
        self.assertIn(f'"negative": 1, "undefined": 1, "events_with_one": 2, "detected_with_one": 2, "detected": {detected}}}\n', said)
        self.assertIn("\n[lp] test D goes on\n", said)
        self.assertEqual((done["tasks"], done["ended"], done["controls_pass"], done["tests_stopped"]), (61, 61, True, []))
        self.assertEqual((self.bin / "while-stopped").read_text().split(), [R.LEFT_OUT])  # alone, before the mark went
        with np.load(self.out / "prep/extras.npz") as z:
            for i, e in zip(self.hit, self.behind):
                np.testing.assert_allclose(z["clusters"][i], [sum(e), len(e)], rtol=1e-6)
        rows = (self.log / "SHA256SUMS").read_text()
        name = "runs/clusters/gibuu/lp_clusters_gibuu_s997000.npz"
        self.assertEqual(rows, self.old_list + f"{hashlib.sha256((self.out / name).read_bytes()).hexdigest()}  {name}\n")
        self.assertIn(f"rows=9 sha256={hashlib.sha256(rows.encode()).hexdigest()}\n", said)
        self.assertEqual((self.log / "SHA256SUMS.first").read_text(), self.old_list)
        self.assertEqual(sorted(x.name for x in (self.out / "prep").iterdir()), ["NO-D.first", "extras.npz", "extras.npz.sha256", "repair.json"])
        got = json.loads((self.out / "log-trees/controls.json").read_text())
        self.assertEqual((got["tasks"], got["pass"], got["controls"]["same-events"]["pass"], got["stopped"]), (70, True, True, {}))
        self.the_reader_takes_it(70)

    def the_reader_takes_it(self, n):
        """lp_read.py, unchanged, finds every product in the jobs' lists; the networks' are missing here, as after a failed job."""
        nets = [t.tid for t in TL.D.tasks_of("nets")]
        (self.out / "log-nets").mkdir()
        (self.out / "log-nets/FAILED").write_text("made up\n")
        (self.out / "log-nets/SHA256SUMS").write_text("")
        code = f"import lp_read as Q, pathlib; p = Q.Products(pathlib.Path({str(self.out)!r}), {nets}); print(len(p.sums), p.no_d is None)"
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=self.d.deploy / "nd-unfolding/loop_tests", capture_output=True, text=True, timeout=100,
                           env={**os.environ, "PYTHONPATH": str(TL.SMOKE)})
        self.assertEqual((r.returncode, r.stdout), (0, f"{n} {n == 70}\n"), r.stderr[-1500:])

    def test_just_over_the_limit_the_other_tests_run_on(self):
        with np.load(self.d.clouds) as z:
            allowed = int(z["pass_reco"].sum()) // 1000
        self.stopped_first_job((allowed, 1))
        said, done = self.trees()
        self.assertIn(f'"negative": 1, "undefined": {allowed}, "events_with_one": {allowed + 1}, "detected_with_one": {allowed + 1}, ', said)
        self.assertIn("[lp] test D stays stopped: more than 1 in 1000 detected events has a bad cluster\n[lp] test D doesn't run (rc=3), the other tests go on\n", said)
        self.assertEqual((done["tasks"], done["ended"], done["controls_pass"], done["tests_stopped"]), (38, 38, True, ["D"]))
        self.assertEqual((self.log / "SHA256SUMS").read_text(), self.old_list)
        self.assertEqual(sorted(x.name for x in (self.out / "prep").iterdir()), ["NO-D", "repair.json"])
        self.assertFalse((self.runs / "clusters").exists())
        self.the_reader_takes_it(46)

    def repair(self, limit="2"):
        e = {**os.environ, "PYTHONPATH": str(TL.SMOKE), "PATH": f"{self.bin}:{os.environ['PATH']}"}
        p = subprocess.run([sys.executable, "-B", str(HERE / "lp_repair.py"), "--run-dir", str(self.out), "--code", str(self.d.deploy), "--log",
                            str(self.out / "log-trees"), "--t0", str(time.time()), "--limit-h", limit, "--time-bin", str(self.bin / "time")],
                           capture_output=True, text=True, env=e, timeout=100)
        return p.returncode, p.stdout, p.stderr

    def test_each_step_can_fail_and_be_taken_up_again(self):
        self.stopped_first_job((1, 0))
        product = self.runs / "clusters/gibuu/lp_clusters_gibuu_s997000.npz"

        def stays(why, got):
            self.assertEqual(got[0], 3, got)
            self.assertIn(f"[lp] test D stays stopped: {why}", got[1])
            self.assertTrue((self.out / "prep/NO-D").exists())
            self.assertEqual([x for x in self.runs.rglob("lp_clusters*")], [])  # nothing that no list names
            self.assertEqual((self.log / "SHA256SUMS").read_text(), self.old_list)
        self.failing.write_text(R.LEFT_OUT)
        stays(f"the left-out run {R.LEFT_OUT} failed (rc=137)", self.repair())
        made = (self.out / "prep/extras.npz").stat().st_mtime_ns
        stays("no time is left for test D's runs", self.repair(limit="1e-6"))
        product.parent.mkdir(parents=True, exist_ok=True)
        product.with_name(product.name + ".partial-7").write_text("x")  # of a job that was killed in this run
        rc, said, err = self.repair()
        self.assertEqual((rc, err), (0, ""), said)
        rows = (self.log / "SHA256SUMS").read_text()
        self.assertEqual(len(rows.splitlines()), 9)
        self.assertEqual((self.out / "prep/extras.npz").stat().st_mtime_ns, made)
        (self.out / "prep/NO-D.first").rename(self.out / "prep/NO-D")  # as if the job had been killed before its last step
        self.assertEqual(self.repair()[0], 0)
        self.assertEqual((self.log / "SHA256SUMS").read_text(), rows)
        self.assertEqual(self.repair()[0], 3)  # without the mark it has nothing to do


if __name__ == "__main__":
    unittest.main()
