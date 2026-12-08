#!/usr/bin/env python3
"""Tests of ens_capture.code_guard (per-reference code identity before any unfold) on a throwaway git deploy.
Run: python3 -B test_code_guard.py"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

_T = Path(__file__).resolve().parent
sys.path.insert(0, str(_T))
sys.path.insert(0, str(_T.parent / "ensemble"))
import ens_capture as cap  # noqa: E402
import ens_s5p_nullexp as wn  # noqa: E402
import ensemble_common as ec  # noqa: E402
import test_ens_s5p_nullexp_pvl as tn  # noqa: E402


def git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t.invalid", *args],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class Guard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.dep = self.root / "deploy"
        self.files = {"nd-unfolding/s5n_pseudo.py": b"A = 1\n", "2d-unfolding/unfold_2d_omnifold_unbinned.py": b"B = 2\n",
                      "nd-unfolding/fd_1b_c2.py": b"C = 3\n"}
        for rel, b in self.files.items():
            (self.dep / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.dep / rel).write_bytes(b)
        git(self.root, "init", "-q", str(self.dep))
        git(self.dep, "add", "-A")
        git(self.dep, "commit", "-q", "-m", "pin")

    def tearDown(self):
        self.tmp.cleanup()

    def ref(self, name, record):
        p = self.root / name
        np.savez(p, xsec_flat=np.zeros(3), meta=json.dumps({"code_sha256": record}))
        return p

    def good(self):
        return {"s5n_pseudo.py": sha(b"A = 1\n"), "unfold_2d_omnifold_unbinned.py": sha(b"B = 2\n"),
                "ll5d:fd_1b_c2.py": sha(b"C = 3\n"), "candidate": "R", "versions": {"numpy": "1.26.4"}}

    def test_pass_with_prefixed_and_non_file_entries(self):
        g = cap.code_guard([self.ref("r.npz", self.good())], self.dep)
        self.assertTrue(g["pass"], g)
        self.assertEqual(g["rows"][0]["n_files"], 3)

    def test_old_unfold_2d_fails(self):
        rec = dict(self.good(), **{"unfold_2d_omnifold_unbinned.py": sha(b"old\n")})
        g = cap.code_guard([self.ref("r.npz", rec)], self.dep)
        self.assertFalse(g["pass"])
        self.assertIn("unfold_2d_omnifold_unbinned.py", g["rows"][0]["differ"])

    def test_one_bad_reference_of_two_fails(self):
        bad = dict(self.good(), **{"s5n_pseudo.py": "0" * 64})
        g = cap.code_guard([self.ref("a.npz", self.good()), self.ref("b.npz", bad)], self.dep)
        self.assertFalse(g["pass"])
        self.assertEqual([r["pass"] for r in g["rows"]], [True, False])

    def test_ambiguous_basename_fails(self):
        (self.dep / "docs").mkdir()
        (self.dep / "docs/s5n_pseudo.py").write_bytes(b"A = 1\n")
        git(self.dep, "add", "-A")
        git(self.dep, "commit", "-q", "-m", "dup")
        g = cap.code_guard([self.ref("r.npz", self.good())], self.dep)
        self.assertFalse(g["pass"])

    def test_missing_file_fails(self):
        rec = dict(self.good(), **{"absent.py": sha(b"x")})
        self.assertFalse(cap.code_guard([self.ref("r.npz", rec)], self.dep)["pass"])

    def test_untracked_copy_does_not_count(self):
        rec = dict(self.good(), **{"stray.py": sha(b"S\n")})
        (self.dep / "nd-unfolding/stray.py").write_bytes(b"S\n")          # on disk, not tracked at the pin
        self.assertFalse(cap.code_guard([self.ref("r.npz", rec)], self.dep)["pass"])

    def test_no_file_entries_fails(self):
        self.assertFalse(cap.code_guard([self.ref("r.npz", {"candidate": "R"})], self.dep)["pass"])

    def test_no_references_fails_and_none_skips(self):
        self.assertFalse(cap.code_guard([], self.dep)["pass"])
        self.assertIsNone(cap.guard_or_refuse(None, self.dep))

    def test_wrapper_refuses_before_the_writer_runs(self):
        calls = []
        mods = tn.nullexp_mods()
        real = mods["writer"].main
        mods["writer"].main = lambda argv: calls.append(1) or real(argv)
        bad = self.ref("r.npz", dict(self.good(), **{"s5n_pseudo.py": "0" * 64}))
        with self.assertRaises(ec.Refused):
            wn.run(tn.nargv(self.root / "cal"), mods, [bad], self.dep, definition="135")
        self.assertEqual(calls, [])
        ok = self.ref("ok.npz", self.good())
        self.assertEqual(wn.run(tn.nargv(self.root / "cal2"), mods, [ok], self.dep, definition="135"), 0)
        rec = json.loads(next((self.root / "cal2" / cap.SIDE_DIR).glob("RUN-*.json")).read_text())
        self.assertTrue(rec["code_guard"]["pass"])

    def test_split_run_args(self):
        req = ["--definition", "139", "--producer-repo", "/p"]
        self.assertEqual(cap.split_run_args(req + ["--code-reference", "a", "--code-reference", "b", "--", "x"]),
                         ([Path("a"), Path("b")], ["x"], {"definition": "139", "producer_repo": Path("/p")}))
        self.assertEqual(cap.split_run_args(req + ["--stat-reference-argv", "s", "--", "x"],
                                            extra=("--stat-reference-argv",))[2]["stat_reference_argv"], "s")
        for bad in (["x"], req + ["--bogus", "--", "x"], req + ["--code-reference", "--"],
                    ["--producer-repo", "/p", "--", "x"], ["--definition", "135", "--", "x"],
                    ["--definition", "136", "--producer-repo", "/p", "--", "x"],
                    req + ["--definition", "135", "--", "x"], req + ["--stat-reference-argv", "s", "--", "x"]):
            with self.assertRaises(ValueError, msg=bad):
                cap.split_run_args(bad)

    def test_guard_needs_a_producer_checkout(self):
        with self.assertRaises(ec.Refused):
            cap.guard_or_refuse([self.root / "any.npz"], None)


class ProducerRepo(unittest.TestCase):
    """The rev 4 deploy rule: writer modules are imported from --producer-repo, never the wrapper's own checkout."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.saved_path, self.saved_mods = list(sys.path), dict(sys.modules)
        for name, body in (("lrprod_alpha", "X = 'producer'\n"), ("lrprod_beta", "import lrprod_alpha\n")):
            for repo in ("prod", "elsewhere"):
                d = self.root / repo / "nd-unfolding"
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{name}.py").write_text(body)
        (self.root / "prod" / "2d-unfolding").mkdir()

    def tearDown(self):
        sys.path[:] = self.saved_path
        for k in set(sys.modules) - set(self.saved_mods):
            del sys.modules[k]
        self.tmp.cleanup()

    def test_modules_come_from_the_producer(self):
        dirs = cap.producer_first(self.root / "prod", ("nd-unfolding",))
        self.assertEqual(dirs, [(self.root / "prod" / d).resolve() for d in ("nd-unfolding", "2d-unfolding")])
        import lrprod_beta
        rec = cap.check_module_origins(dirs, {"beta": lrprod_beta})
        self.assertTrue(rec["pass"])
        self.assertEqual(rec["n_modules"], 2)

    def test_a_module_loaded_elsewhere_refused(self):
        sys.path.insert(0, str(self.root / "elsewhere" / "nd-unfolding"))
        import lrprod_alpha  # noqa: F401  (loaded before the producer is put first: the stale-module case)
        dirs = cap.producer_first(self.root / "prod", ("nd-unfolding",))
        import lrprod_beta
        with self.assertRaises(ec.Refused):
            cap.check_module_origins(dirs, {"beta": lrprod_beta})
        self.assertFalse(cap.module_origins(dirs)["pass"])

    def test_wrapper_checkout_removed_from_the_path(self):
        own = str(cap._HERE.parent)
        sys.path.insert(0, own)
        cap.producer_first(self.root / "prod", ("nd-unfolding",))
        self.assertNotIn(own, sys.path)

    def test_missing_producer_dir_refused(self):
        with self.assertRaises(ec.Refused):
            cap.producer_first(self.root / "prod", ("nd-unfolding/pv-ladder",))


if __name__ == "__main__":
    unittest.main(verbosity=2)
