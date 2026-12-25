#!/usr/bin/env python3
"""Tests of lp_design and lp_prep on made-up files, through the command line. Run: python test_lp_prep.py"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lp_design as D  # noqa: E402
import lp_prep as P  # noqa: E402

N = 5000


def files(folder, **change):
    """A made-up pair of files. ``change``: arrays of the cloud file to replace."""
    rng = np.random.default_rng(5)
    ev = {"w_truth": rng.random(N), "w_reco": rng.random(N), "pass_reco": rng.random(N) < 0.6, "pass_truth": rng.random(N) < 0.9,
          "MCreco": rng.random((N, 5)).astype(np.float32)}
    reco, gen = np.zeros((N, 12, 3), np.float32), np.zeros((N, 12, 5), np.float32)
    k, m = rng.integers(0, 13, N), rng.integers(0, 13, N)
    for i in range(N):
        reco[i, :k[i], 0] = np.sort(rng.random(k[i]) + 0.01)[::-1]
        gen[i, :m[i], 0] = 1
        gen[i, :m[i], 4] = rng.choice([2212, -2212, 2112, 211, 111, 22], m[i])
    pc = {**{x: ev[x] for x in P.PER_EVENT}, "reco_scalars": ev["MCreco"][:, :4].copy(), "part_reco": reco, "part_gen": gen, **change}
    np.savez(folder / "ev.npz", **ev)
    np.savez_compressed(folder / "pc.npz", **pc)
    return ev, pc


class Prep(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)

    def run_it(self, clouds=None, sha=None):
        pc, ev = self.d / "pc.npz", self.d / "ev.npz"
        more = ["--clouds-sha256", clouds or P.sha256_of(pc), "--events-sha256", sha or P.sha256_of(ev)]
        return subprocess.run([sys.executable, "-B", str(HERE / "lp_prep.py"), "--clouds", str(self.d / "pc.npz"), "--events",
                               str(self.d / "ev.npz"), "--out", str(self.d / "x.npz"), *more], capture_output=True, text=True, timeout=60)

    def stopped(self, r, why):
        """Test D stops: exit code 3, no summaries, and the reason in the output and in NO-D."""
        self.assertEqual((r.returncode, r.stderr), (3, ""), why)
        got, f = json.loads(r.stdout), self.d / "NO-D"
        self.assertEqual((got["control"], got["pass"], got["why"] + "\n"), ("same-events", False, f.read_text()))
        self.assertIn(why, got["why"])
        self.assertFalse((self.d / "x.npz").exists())
        f.unlink()

    def test_from_the_command_line_to_the_file(self):
        ev, pc = files(self.d)
        r = self.run_it()
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        self.assertEqual(json.loads(r.stdout), {"control": "same-events", "pass": True, "events": N})
        with np.load(self.d / "x.npz") as z:
            for i in (0, 17, N - 1):  # by hand, event by event
                e = [float(x) for x in pc["part_reco"][i, :, 0] if x > 0]
                np.testing.assert_allclose(z["clusters"][i], [sum(e), len(e)], rtol=1e-6)
                self.assertEqual(int(z["n_protons"][i]), sum(abs(int(c)) == 2212 for c in pc["part_gen"][i, :, 4]))
            rec = json.loads(str(z["record"]))
        self.assertEqual((rec["events"], rec["detected"]), (N, int(ev["pass_reco"].sum())))
        self.assertEqual(rec["compared"]["every event, bit for bit"], list(P.PER_EVENT))
        missed = ev["pass_truth"] & ~ev["pass_reco"]
        self.assertEqual(rec["missed_with_a_particle"], np.mean(pc["part_gen"][missed, 0, 0] > 0))
        self.assertEqual(sorted(x.name for x in self.d.iterdir()), ["ev.npz", "pc.npz", "x.npz"])
        self.assertEqual(self.run_it().returncode, 2)  # never over an existing file

    def test_access_times_stay_and_the_record_names_the_file(self):
        files(self.d)
        pc, old = self.d / "pc.npz", 1_000_000_000
        want = hashlib.sha256(pc.read_bytes()).hexdigest()
        for f in (pc, self.d / "ev.npz"):
            os.utime(f, (old, old + 5))  # an access time before the last change moves at any ordinary read
        r = subprocess.run([sys.executable, "-B", "-c", "import sys; open(sys.argv[1], 'rb').read(1)", str(self.d / "ev.npz")])
        moves = (self.d / "ev.npz").stat().st_atime != old
        os.utime(self.d / "ev.npz", (old, old + 5))
        sha = "x"
        self.assertEqual(self.run_it(sha=sha).returncode, 2)
        os.utime(self.d / "ev.npz", (old, old + 5))
        sha = P.sha256_of(self.d / "ev.npz")
        self.assertEqual(self.run_it(sha=sha).returncode, 0)
        self.assertEqual([f.stat().st_atime for f in (pc, self.d / "ev.npz")], [old, old])
        self.assertTrue(moves, "this file system never moves an access time: the test shows nothing here")
        with np.load(self.d / "x.npz") as z:
            rec = json.loads(str(z["record"]))
        self.assertEqual((rec["clouds"]["sha256"], rec["clouds"]["bytes"], rec["events_sha256"]), (want, pc.stat().st_size, sha))

    def test_another_checksum_stops_test_d_before_anything_is_read(self):
        files(self.d)
        self.stopped(self.run_it(clouds="0" * 64), P.sha256_of(self.d / "pc.npz"))
        (self.d / "pc.npz").write_bytes(b"not an archive")  # unreadable, but the checksum comes first
        self.stopped(self.run_it(clouds="0" * 64), "not the recorded one")
        self.stopped(self.run_it(), "not what we expect")
        (self.d / "pc.npz").unlink()
        self.stopped(self.run_it(clouds="0" * 64), "not there")

    def test_a_cluster_file_that_cannot_be_opened(self):
        files(self.d)
        pc = self.d / "pc.npz"
        sha = P.sha256_of(pc)
        pc.chmod(0)
        self.assertRaises(PermissionError, pc.open, "rb")  # otherwise this test shows nothing
        self.stopped(self.run_it(clouds=sha), "can't be read: PermissionError")
        pc.unlink()
        pc.mkdir()
        self.stopped(self.run_it(clouds=sha), "can't be read: IsADirectoryError")

    def test_a_cluster_file_that_changes_while_it_is_read(self):
        files(self.d)
        pc, ev, clusters = self.d / "pc.npz", self.d / "ev.npz", P.clusters
        args = (pc, P.sha256_of(pc), ev, P.sha256_of(ev))

        def touched(block):  # another program changes the file's time while the last array is read
            os.utime(pc, (1_000_000_000,) * 2)
            return clusters(block)
        P.prepare(*args)
        with mock.patch.object(P, "clusters", touched), self.assertRaisesRegex(P.NoD, "moved while it was read"):
            P.prepare(*args)

    def test_another_event_file_stops_the_job(self):
        files(self.d)
        self.assertEqual(self.run_it(sha="0" * 64).returncode, 2)
        self.assertFalse((self.d / "NO-D").exists())

    def test_missed_events_without_their_particles(self):
        ev, pc = files(self.d)
        gen = np.array(pc["part_gen"], copy=True)
        missed = np.flatnonzero(ev["pass_truth"] & ~ev["pass_reco"])
        gen[missed[: len(missed) // 5]] = 0
        files(self.d, part_gen=gen)
        self.stopped(self.run_it(), "of the missed events have a stored true particle")

    def test_blocks_of_rows_give_the_same(self):
        _, pc = files(self.d)
        for chunk in (1, 999, N, N + 1):
            it = P.rows(self.d / "pc.npz", "part_gen", chunk) if chunk > 1 else P.rows(self.d / "pc.npz", "w_truth", 1)
            shape, _ = next(it)
            np.testing.assert_array_equal(np.concatenate(list(it)), pc["part_gen" if chunk > 1 else "w_truth"])

    def test_other_events_stop_test_d(self):
        ev, _ = files(self.d)
        i = int(np.flatnonzero(ev["pass_reco"])[3])
        for name in P.PER_EVENT + ("reco_scalars",):
            x = np.array(ev["MCreco"][:, :4] if name == "reco_scalars" else ev[name], copy=True)
            if x.dtype == bool:
                x[i] = ~x[i]
            elif x.ndim == 2:
                x[i, 1] = np.nextafter(x[i, 1], np.float32(2))
            else:
                x[i] = np.nextafter(x[i], 2)
            files(self.d, **{name: x})
            r = self.run_it()
            self.stopped(r, "reconstructed pT" if name == "reco_scalars" else name)

    def test_an_undetected_events_scalars_may_differ(self):
        ev, _ = files(self.d)
        x = np.array(ev["MCreco"][:, :4], copy=True)
        x[~ev["pass_reco"]] = -9999
        files(self.d, reco_scalars=x)
        self.assertEqual(self.run_it().returncode, 0)

    def test_columns_that_are_not_what_we_expect(self):
        _, pc = files(self.d)
        up, neg, code = (np.array(pc[k], copy=True) for k in ("part_reco", "part_reco", "part_gen"))
        up[:, :, 0] = up[:, ::-1, 0]
        neg[0, 11, 0] = -1
        code[:, :, 4] += 0.5
        for change in ({"part_reco": up}, {"part_reco": neg}, {"part_gen": code}, {"part_reco": pc["part_reco"][:, :11]},
                       {"part_gen": np.zeros_like(pc["part_gen"])}, {"part_reco": np.zeros_like(pc["part_reco"])}):
            files(self.d, **change)
            self.stopped(self.run_it(), "")


class Design(unittest.TestCase):
    def test_the_declared_numbers(self):
        got = D.declared()
        self.assertEqual({k: len(v) for k, v in got.items()}, D.N_RUNS)
        jobs = [t for j in D.JOBS for t in D.tasks_of(j)]
        self.assertEqual(sorted(jobs), sorted(t for v in got.values() for t in v))
        self.assertEqual((len(jobs), len({t.tid for t in jobs})), (86, 86))
        self.assertEqual({t.seed for t in jobs}, set(D.SPLITS))

    def test_the_numbers_per_test(self):
        """Section 8: A 12 + 9, C 4 + 3, D 15 + 9, the reference at NuWro 1 + 1, control 2 1; N 12 + 19."""
        jobs = [t for j in D.JOBS for t in D.tasks_of(j)]
        n = Counter(t.kind for t in jobs)
        self.assertEqual(n["startG"] + n["startW"] + n["today"], 21 + 2)
        self.assertEqual((n["cont"], n["untraced"]), (7, 1))
        self.assertEqual(n["plain"] + n["clusters"] + n["shuffled"] + n["truecols"], 24)
        self.assertEqual(sum(v for k, v in n.items() if k.startswith("op")), 12)
        self.assertEqual(sum(v for k, v in n.items() if k.startswith("net")), 19)

    def test_every_judged_pair_has_its_reference(self):
        have = {t for j in D.JOBS for t in D.tasks_of(j)}
        for test, kinds in {"A": ("today", "startG", "startW"), "C": ("today", "cont"), "D": ("plain", "clusters")}.items():
            for k in kinds:
                for t in D.JUDGED[test]:
                    for s in D.SPLITS:
                        self.assertIn(D.Task(k, t, s), have)
        for k in D.KINDS:
            if k.startswith(("op", "net")):
                for t in D.JUDGED["N"]:
                    self.assertIn(D.Task(k, t, D.SPLITS[0]), have)

    def test_no_new_shape_and_no_other_test_of_a_run(self):
        self.assertFalse({"D1", "D2", "D3", "D4"} & set(D.TRUTHS))
        self.assertEqual(D.parts_of(D.Task("untraced", "gibuu", 997000)), set("ACDN"))
        self.assertEqual(D.parts_of(D.Task("today", "gibuu", 997000)), {"A", "C"})
        self.assertEqual(D.parts_of(D.Task("today", "nuwro", 997000)), {"C"})
        self.assertEqual(D.parts_of(D.Task("today", "gibuu_old", 997000)), {"A"})
        self.assertEqual(D.parts_of(D.Task("clusters", "q3", 997000)), {"D"})
        self.assertEqual(D.parts_of(D.Task("net2s1", "q3", 997000)), {"N"})


if __name__ == "__main__":
    unittest.main()
