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
from unittest import mock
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

    def test_no_references_fails_and_none_refuses(self):
        """Delta read, BLOCKER 4 (the director's ruling, 2026-12-09): a reproduction with no --code-reference never
        reaches the writer unbound."""
        self.assertFalse(cap.code_guard([], self.dep)["pass"])
        for refs in (None, []):
            with self.assertRaisesRegex(ec.Refused, "no --code-reference"):
                cap.guard_or_refuse(refs, self.dep)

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
        with mock.patch.object(cap, "normalization", lambda npz, mode: tn.tc.NORM):    # nargv's --npz is a string
            self.assertEqual(wn.run(tn.nargv(self.root / "cal2"), mods, [ok], self.dep, definition="135"), 0)
        rec = json.loads(next((self.root / "cal2" / cap.SIDE_DIR).glob("RUN-*.json")).read_text())
        self.assertTrue(rec["code_guard"]["pass"])

    def test_delta_b4_a_reproduction_with_no_binding_stops_before_the_writer(self):
        """Delta read, BLOCKER 4, the reader's reproduction: a (B) run on 139 (or 135) with no --reference-free and no
        --code-reference reached the writer with no roster, C-SAMECODE, C-NOREF or C-INPUT. The director's ruling
        (2026-12-09): it refuses; and a reproduction on 139 refuses even with a reference (no saved 139 product)."""
        for definition, refs, needle in (("139", None, "reproduction mode on 139"),
                                         ("135", None, "no --code-reference"),
                                         ("135", [], "no --code-reference"),
                                         ("139", [self.ref("ok.npz", self.good())], "reproduction mode on 139")):
            calls = []
            mods = tn.nullexp_mods()
            real = mods["writer"].main
            mods["writer"].main = lambda argv, real=real: calls.append(1) or real(argv)
            out = self.root / f"unbound-{definition}-{refs is None}"
            with self.subTest(definition=definition, refs=refs), self.assertRaisesRegex(ec.Refused, needle):
                wn.run(tn.nargv(out), mods, refs, self.dep, definition=definition)
            self.assertEqual(calls, [])
            self.assertFalse(out.exists() and any(out.iterdir()))

    def test_split_run_args(self):
        req = ["--definition", "139", "--producer-repo", "/p"]
        self.assertEqual(cap.split_run_args(req + ["--code-reference", "a", "--code-reference", "b", "--", "x"]),
                         ([Path("a"), Path("b")], ["x"], {"definition": "139", "producer_repo": Path("/p"),
                                                          "reference_free": False}))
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
        git(self.root, "init", "-q", str(self.root / "prod"))          # the producer is a checkout (BLOCKER 3 scan)
        git(self.root / "prod", "add", "-A")
        git(self.root / "prod", "commit", "-q", "-m", "producer")

    def tearDown(self):
        sys.path[:] = self.saved_path
        for k in set(sys.modules) - set(self.saved_mods):
            del sys.modules[k]
        self.tmp.cleanup()

    def test_modules_come_from_the_producer(self):
        dirs = cap.producer_first(self.root / "prod", ("nd-unfolding",))
        self.assertEqual(dirs, [(self.root / "prod" / d).resolve() for d in ("nd-unfolding", "2d-unfolding")])
        import lrprod_beta
        rec = cap.check_module_origins(dirs, {"beta": lrprod_beta}, root=dirs.root)
        self.assertTrue(rec["pass"])
        self.assertEqual(rec["n_modules"], 2)

    def test_a_module_loaded_elsewhere_refused(self):
        sys.path.insert(0, str(self.root / "elsewhere" / "nd-unfolding"))
        import lrprod_alpha  # noqa: F401  (loaded before the producer is put first: the stale-module case)
        with self.assertRaisesRegex(ec.Refused, "loaded before the scan"):    # refused before any producer import
            cap.producer_first(self.root / "prod", ("nd-unfolding",))
        dirs = [(self.root / "prod" / d).resolve() for d in ("nd-unfolding", "2d-unfolding")]
        self.assertFalse(cap.module_origins(dirs)["pass"])

    def test_wrapper_checkout_removed_from_the_path(self):
        own = str(cap._HERE.parent)
        sys.path.insert(0, own)
        cap.producer_first(self.root / "prod", ("nd-unfolding",))
        self.assertNotIn(own, sys.path)

    def commit(self):
        git(self.root / "prod", "add", "-A")
        git(self.root / "prod", "commit", "-q", "-m", "more")

    def test_delta_b3_every_importable_file_is_tracked_before_any_import(self):
        """Delta read, BLOCKER 3, the reader's reproductions: an untracked shadow (here a lazily imported name in the
        earlier directory), a changed tracked module, a package's untracked submodule, a sourceless .pyc and a
        symlinked subdirectory each refuse at producer_first, before any producer import."""
        nd = self.root / "prod" / "nd-unfolding"
        (nd / "pkg").mkdir()
        (nd / "pkg" / "__init__.py").write_text("")
        self.commit()
        cases = [
            ("untracked", lambda: (nd / "lrprod_lazy.py").write_text("RAN = True\n")),
            ("not its tracked blob", lambda: (nd / "lrprod_alpha.py").write_text("X = 'shadow'\n")),
            ("untracked", lambda: (nd / "pkg" / "mod.py").write_text("")),
            ("untracked", lambda: (nd / "lrprod_gamma.pyc").write_bytes(b"\0" * 16)),
            ("a symlinked directory", lambda: (nd / "linked").symlink_to(self.root / "elsewhere" / "nd-unfolding")),
        ]
        for needle, change in cases:
            with self.subTest(needle=needle):
                git(self.root / "prod", "checkout", "-q", "--", ".")
                git(self.root / "prod", "clean", "-q", "-fdx")
                change()
                with self.assertRaisesRegex(ec.Refused, "producer tree"):
                    cap.producer_first(self.root / "prod", ("nd-unfolding",))
                self.assertNotIn("lrprod_lazy", sys.modules)
        git(self.root / "prod", "clean", "-q", "-fdx")
        git(self.root / "prod", "checkout", "-q", "--", ".")
        self.assertTrue(cap.producer_tree_scan(self.root / "prod", [nd])["pass"])

    def test_delta_b3_a_symlinked_or_foreign_producer_dir_refused(self):
        other = self.root / "prod2"
        other.mkdir()
        (other / "nd-unfolding").symlink_to(self.root / "prod" / "nd-unfolding")
        git(self.root, "init", "-q", str(other))
        with self.assertRaisesRegex(ec.Refused, "symlink or resolves outside"):
            cap.producer_tree_scan(other, [other / "nd-unfolding"])
        with self.assertRaisesRegex(ec.Refused, "not its own git top level"):
            cap.producer_tree_scan(self.root / "prod" / "nd-unfolding", [self.root / "prod" / "nd-unfolding"])

    def test_delta_b3_a_file_added_during_the_writer_fails_the_run(self):
        """The writer's own lazy imports: the scan and the module check run again after it (origins_after)."""
        dirs = cap.producer_first(self.root / "prod", ("nd-unfolding",))
        import lrprod_beta  # noqa: F401
        self.assertTrue(cap.origins_after(dirs, root=dirs.root)["pass"])
        (self.root / "prod" / "2d-unfolding" / "lrprod_late.py").write_text("RAN = True\n")
        after = cap.origins_after(dirs, root=dirs.root)
        self.assertFalse(after["pass"])
        self.assertIn("untracked", after["error"])
        self.assertIsNotNone(sys.pycache_prefix)          # no bytecode is read from the checkout's __pycache__

    def test_delta_b3_a_module_from_a_nested_checkout_is_not_the_producers(self):
        """tracked_origins takes THE producer checkout's index, never the checkout found by walking up from the file:
        a module committed in a nested repository under a producer directory is refused (run 1, D-B3-foreign-root-ok
        survived: the scan refuses such a file too, so this is the second guard, tested on its own)."""
        nested = self.root / "prod" / "nd-unfolding" / "nested"
        nested.mkdir()
        (nested / "lrprod_nested.py").write_text("N = 1\n")
        git(self.root, "init", "-q", str(nested))
        git(nested, "add", "-A")
        git(nested, "commit", "-q", "-m", "foreign")
        dirs = [(self.root / "prod" / d).resolve() for d in ("nd-unfolding", "2d-unfolding")]
        rec = {"origins": {"lrprod_nested": str(nested / "lrprod_nested.py")}}
        got = cap.tracked_origins(dirs, rec, root=self.root / "prod")
        self.assertFalse(got["pass"])
        self.assertIn("not the producer's", got["not_tracked_or_pinned"]["lrprod_nested"])

    def test_missing_producer_dir_refused(self):
        with self.assertRaises(ec.Refused):
            cap.producer_first(self.root / "prod", ("nd-unfolding/pv-ladder",))


class ProducerRootTwoDirs(unittest.TestCase):
    """The pilot-c re-smoke (2026-12-10): ens_pvl_unfold's producer directories are ("nd-unfolding/pv-ladder",
    "nd-unfolding"), so a root derived as ``Path(dirs[0]).parent`` is ``<repo>/nd-unfolding``, which is not a git top
    level, and origins_after FAILED m7's run (rc 9) after a clean writer. The root is now the explicit
    --producer-repo, recorded by producer_first as ``dirs.root`` and stored by every wrapper as
    ``mods["_producer_root"]``. These tests call the code at its pre-fix signature where it has no root, so they are
    RED at 5b3316d5 for the bug itself, not for a signature."""

    # Stand-ins for every module the four wrappers' load_modules import, with the module-object links each
    # wrapper's identity checks require (ens_pvl_unfold.py, ens_ll5d_b.py, ens_s5n_pseudo.py, ens_s5p_nullexp.py).
    STUBS = {
        "nd-unfolding/omnifold_nn_core.py": "ONC = 1\n",
        "nd-unfolding/ll5d.py": "LL5D = 1\n",
        "nd-unfolding/s5c_unfold.py": "S5C = 1\n",
        "nd-unfolding/s5n_pseudo.py": "import s5c_unfold\n",
        "nd-unfolding/s5e_trace.py": "import s5n_pseudo\n\n\ndef flat_index(*a):\n    return a\n",
        "nd-unfolding/s5e_candidate.py": "import s5n_pseudo\n",
        "nd-unfolding/s5p_numerics.py": "import s5c_unfold\nimport s5e_trace\n",
        "nd-unfolding/s5p_nullexp.py": "import s5c_unfold\nimport s5n_pseudo\nimport s5p_numerics\n",
        "nd-unfolding/ll5d_b.py": "import s5n_pseudo\n",
        "nd-unfolding/fd_1b_mc.py": "import s5n_pseudo\n",
        "nd-unfolding/pv-ladder/pvl_lib.py": "L = 1\n",
        "nd-unfolding/pv-ladder/pvl_unfold.py": ("import omnifold_nn_core as onc\nimport pvl_lib as L\n"
                                                 "import s5c_unfold\n\n\ndef main(argv):\n    return 0\n"),
    }
    WRAPPERS = {"ens_pvl_unfold": ("nd-unfolding/pv-ladder", "nd-unfolding"), "ens_ll5d_b": ("nd-unfolding",),
                "ens_s5n_pseudo": ("nd-unfolding",), "ens_s5p_nullexp": ("nd-unfolding",)}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.saved_path, self.saved_mods = list(sys.path), dict(sys.modules)
        self.saved_prefix = sys.pycache_prefix
        self.prod = self.root / "prod"
        for rel, body in self.STUBS.items():
            (self.prod / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.prod / rel).write_text(body)
        git(self.root, "init", "-q", str(self.prod))
        git(self.prod, "add", "-A")
        git(self.prod, "commit", "-q", "-m", "producer")
        for name in [m for m in sys.modules if m in {Path(r).stem for r in self.STUBS}]:
            del sys.modules[name]                        # the stubs, never a real module of the same name

    def tearDown(self):
        sys.path[:] = self.saved_path
        for k in set(sys.modules) - set(self.saved_mods):
            del sys.modules[k]
        sys.modules.update(self.saved_mods)
        self.tmp.cleanup()

    @staticmethod
    def after(dirs, root):
        return cap.origins_after(dirs, None, **({"root": root} if root is not None else {}))

    def test_each_wrappers_load_records_the_explicit_root_and_origins_after_passes(self):
        import importlib
        for name, subdirs in self.WRAPPERS.items():
            with self.subTest(wrapper=name):
                mods = importlib.import_module(name).load_modules(self.prod)
                self.assertEqual(list(mods["_producer_dirs"]), [(self.prod / d).resolve() for d in subdirs])
                rec = self.after(mods["_producer_dirs"], mods.get("_producer_root"))
                self.assertNotIn("error", rec)           # pvl at 5b3316d5: "... prod/nd-unfolding is not its own git top level"
                self.assertTrue(rec["pass"], rec)
                self.assertEqual(Path(mods.get("_producer_root", "")).resolve(), self.prod.resolve())

    def test_the_two_dir_shape_still_fails_on_an_untracked_module(self):
        dirs = cap.producer_first(self.prod, ("nd-unfolding/pv-ladder", "nd-unfolding"))
        import pvl_unfold  # noqa: F401
        (self.prod / "nd-unfolding" / "pv-ladder" / "lrprod_late.py").write_text("RAN = True\n")
        rec = self.after(dirs, getattr(dirs, "root", None))
        self.assertFalse(rec["pass"])
        self.assertIn("untracked", rec.get("error", ""))

    def test_origins_after_without_an_explicit_root_fails_and_never_derives_one(self):
        dirs = cap.producer_first(self.prod, ("nd-unfolding",))
        rec = cap.origins_after(list(dirs), None, root=None)
        self.assertFalse(rec["pass"])
        self.assertIn("no explicit producer root", rec["error"])

    def test_check_loaded_refuses_producer_dirs_without_a_root(self):
        dirs = cap.producer_first(self.prod, ("nd-unfolding",))
        fake = mock.Mock(pinned_code=lambda: {})
        with self.assertRaisesRegex(ec.Refused, "no explicit _producer_root"):
            cap.RunMode.check_loaded(fake, {"_producer_dirs": dirs})
        import s5c_unfold
        rec = cap.RunMode.check_loaded(fake, {"_producer_dirs": dirs, "_producer_root": dirs.root, "s": s5c_unfold})
        self.assertTrue(rec["pass"])

    def test_tracked_origins_takes_the_given_root_not_a_parent_of_the_dirs(self):
        dirs = cap.producer_first(self.prod, ("nd-unfolding/pv-ladder", "nd-unfolding"))
        import pvl_lib  # noqa: F401
        rec = cap.module_origins(dirs, {})
        self.assertTrue(cap.tracked_origins(dirs, rec, root=self.prod)["pass"])
        got = cap.tracked_origins(dirs, rec, root=self.prod / "nd-unfolding")
        self.assertFalse(got["pass"])
        self.assertIn("not the producer's", " ".join(got["not_tracked_or_pinned"].values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
