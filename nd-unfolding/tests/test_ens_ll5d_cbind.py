#!/usr/bin/env python3
"""C-BIND across the KNOWN_ISSUES 113 code delta for ll5d_b (ensemble/fixval/ens_ll5d_cbind.py).

The code-delta checks run on synthetic two-commit producer repositories (M'^1, then M' with three files changed and
one unloaded file changed, as #2116 changed fd_xcov), with ``CODE_DELTA``, ``MPRIME_1`` and ``MPRIME`` patched to that
repository's commits and blobs, including a blob-less, sparse clone whose origin is gone (the NERSC deploy's shape:
ens-build, 2026-12-12). ``RealConstant`` checks the shipped constants against the git history of ENS_HISTORY_REPO
(the mutant runner's real checkout; default: this checkout), never skipped.
Run: python3 -B test_ens_ll5d_cbind.py (its own process)."""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_T = Path(__file__).resolve().parent
_ND = _T.parent
sys.path.insert(0, str(_T))
sys.path.insert(0, str(_ND / "ensemble" / "fixval"))
sys.path.insert(0, str(_ND / "ensemble"))
import ens_capture as cap  # noqa: E402
import ens_ll5d_b as eb  # noqa: E402
import ens_ll5d_cbind as lc  # noqa: E402
import ensemble_common as ec  # noqa: E402
import fixval_core as fv  # noqa: E402

H = lambda s: hashlib.sha256(s.encode()).hexdigest()      # noqa: E731
GB = lambda s: cap._git_blob(s.encode())                    # noqa: E731
ND = "nd-unfolding/"
OLD = {"s5c_unfold.py": "s5c v1\n", "s5n_pseudo.py": "s5n v1\n", "s5c_pseudo.py": "s5cp v1\n", "ll5d_b.py": "ll5d_b\n",
       "fd_1b_mc.py": "mc\n", "s5e_trace.py": "trace\n", "fd_xcov.py": "xcov v1\n"}
#: M': the three allowance files and one file no ll5d_b run loads (fd_xcov, as #2116)
NEW = dict(OLD, **{"s5c_unfold.py": "s5c fixed\n", "s5n_pseudo.py": "s5n fixed\n", "s5c_pseudo.py": "s5cp fixed\n",
                   "fd_xcov.py": "xcov fixed\n"})
DELTA = tuple((ND + b, H(OLD[b]), H(NEW[b]), GB(OLD[b]), GB(NEW[b])) for b in ("s5c_unfold.py", "s5n_pseudo.py",
                                                                              "s5c_pseudo.py"))
#: what an ll5d_b product's meta records (ll5d_b.code_digests): s5n_pseudo.py, never s5c_unfold or s5c_pseudo
REF_CODE = {"ll5d_b.py": H(OLD["ll5d_b.py"]), "s5n_pseudo.py": H(OLD["s5n_pseudo.py"]),
            "ll5d:fd_1b_mc.py": H(OLD["fd_1b_mc.py"])}
NEW_CODE = dict(REF_CODE, **{"s5n_pseudo.py": H(NEW["s5n_pseudo.py"])})
NAME = "ll5d_g18_central_T.npz"
KLASS = "LL5D null roles"
PINS_OLD, PINS_NEW = "a" * 64, "b" * 64


def git(root, *args, **kw):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True, **kw).stdout


def commit_all(root: Path, files: dict, msg: str) -> str:
    for base, text in files.items():
        (root / ND / base).parent.mkdir(parents=True, exist_ok=True)
        (root / ND / base).write_text(text)
    git(root, "add", "-A")
    git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", msg)
    return git(root, "rev-parse", "HEAD").strip()


def two_commit_repo(root: Path, old=None, new=None) -> tuple[Path, str, str]:
    """(root, M'^1, M')."""
    root.mkdir(parents=True)
    git(root, "init", "-q")
    m1 = commit_all(root, dict(OLD if old is None else old), "M'^1")
    m = commit_all(root, dict(NEW if new is None else new), "M'")
    return root, m1, m


def release_with(test, saved: dict, klass: str = KLASS) -> None:
    rel = test.root / f"release-{len(list(test.root.glob('release-*')))}.tsv"
    rel.write_text("ensemble\tset\treplica_id\tcontent\tfile_name\tsha256\n"
                   + "".join(f"{klass}\tA\t0\tfine-grid unfold\t{n}\t{h}\n" for n, h in saved.items()))
    for name, value in (("RELEASE", rel), ("RELEASE_SHA", ec.sha256_file(rel))):
        p = mock.patch.object(cap, name, value)
        p.start()
        test.addCleanup(p.stop)


#: the controls on route cbind (ll5d-repin-fixed-20261212/member-sets.tsv; ens-build's read r2, BLOCKER 1)
UNREACHED_CONTROLS = ("Flux_0", "GEANT_Pion_0", "MaRES_0")
REACHED_PRODUCTS = ("ll5d_ar23_toy_all_1.npz", "ll5d_ar23_stat_1.npz", "ll5d_data_control_setA_b1.npz")


def writer_argv(role="central", out="/x/out", items="T", truth="g18"):
    return ["unfold", "--npz", "/x/n.npz", "--truth", truth, "--role", role, "--items", items, "--out", str(out)]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo, m1, m = two_commit_repo(self.root / "producer")
        for name, value in (("MPRIME_1", m1), ("MPRIME", m), ("CODE_DELTA", DELTA)):
            p = mock.patch.object(lc, name, value)
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def ref(self, code=None, name=NAME):
        p = self.root / "refs" / name
        p.parent.mkdir(exist_ok=True)
        np.savez(p, meta=np.array(json.dumps({"code_sha256": dict(REF_CODE if code is None else code)})))
        return p

    def origins(self, *bases):
        return {Path(b).stem: str(self.repo / ND / b) for b in bases}


# ------------------------------------------------------------------------------------------- the shipped constant

class RealConstant(unittest.TestCase):
    #: the director's ruling, 2026-12-12 (option A): (path, sha256 at M'^1 e58e6db7, sha256 at M' a4fde1d9)
    RULED = (("nd-unfolding/s5c_unfold.py", "510d749a2e82fa448de6172753ae2adc9ebd81a89d4f18bf76beb5faa8bb3968",
              "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de"),
             ("nd-unfolding/s5n_pseudo.py", "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c",
              "c25b7534fb4044ca6f72e933763e46d0670639878effdeef1980f09ef48e5af1"),
             ("nd-unfolding/s5c_pseudo.py", "d81d4f46fb55f25fdf7ce2e4b9a9a63bf876beaf754bdc250eee974579e11f5d",
              "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c"))

    def test_the_allowance_is_exactly_the_ruled_triples(self):
        self.assertEqual(tuple(t[:3] for t in lc.CODE_DELTA), self.RULED)
        self.assertEqual(lc.MPRIME, "a4fde1d9cae498d39161dd0478de95258db36c69")

    def test_the_blob_ids_are_the_ruled_blobs_in_this_checkouts_history(self):
        repo = Path(os.environ.get("ENS_HISTORY_REPO") or _ND.parent)
        self.assertEqual(git(repo, "rev-parse", f"{lc.MPRIME}^1").strip(), lc.MPRIME_1)
        for path, old_sha, new_sha, old_blob, new_blob in lc.CODE_DELTA:
            for commit, sha, blob in ((lc.MPRIME_1, old_sha, old_blob), (lc.MPRIME, new_sha, new_blob)):
                with self.subTest(path=path, commit=commit):
                    self.assertEqual(git(repo, "rev-parse", f"{commit}:{path}").strip(), blob)
                    raw = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", blob], check=True,
                                         capture_output=True).stdout
                    self.assertEqual(hashlib.sha256(raw).hexdigest(), sha)


class FixReaches(unittest.TestCase):
    """The (role, item)s the fix reaches (ens-build's read r2, BLOCKER 1): the committed split, row by row."""
    SETS = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
            "ll5d-repin-fixed-20261212/member-sets.tsv")

    def test_the_predicate(self):
        self.assertEqual(set(lc.FIX_ITEMS), set(lc.lf.FIX_ROLES))
        for role, item, want in (("toy", "all_1", True), ("stat", "1", True), ("control", "setA_b1", True),
                                 *(("control", it, False) for it in UNREACHED_CONTROLS),
                                 ("central", "T", False), ("seed", "1", False), ("block", "2p2h_0", False),
                                 ("clipmean", "all", False)):
            with self.subTest(role=role, item=item):
                self.assertIs(lc.fix_reaches(role, item), want)

    def test_cbind_is_exactly_the_split_sets_cbind_set(self):
        repo = Path(os.environ.get("ENS_HISTORY_REPO") or _ND.parent)
        body = [ln for ln in (repo / self.SETS).read_text().splitlines() if not ln.startswith("#")]
        rows = list(csv.DictReader(body, delimiter="\t"))
        self.assertEqual(len(rows), 1662 + 3900)
        controls = []
        for r in rows:
            m = lc.PRODUCT.fullmatch(r["product"])
            self.assertIsNotNone(m, r["product"])
            self.assertEqual(m.group(2), r["role"], r["product"])
            if lc.fix_reaches(m.group(2), m.group(3)) != (r["set"] != "cbind"):
                self.fail(f"{r['product']}: set {r['set']}, fix_reaches {lc.fix_reaches(m.group(2), m.group(3))}")
            if r["role"] == "control" and r["set"] == "cbind":
                controls.append(m.group(3))
        self.assertEqual(sum(r["set"] == "cbind" for r in rows), 361)
        self.assertEqual(sorted(controls), list(UNREACHED_CONTROLS))


# ------------------------------------------------------------------------------------------------- the code delta

class DeployDelta(Base):
    def test_the_deploy_passes(self):
        d = lc.deploy_delta(self.repo)
        self.assertTrue(d["pass"])
        self.assertEqual([f["path"] for f in d["files"]], [t[0] for t in DELTA])
        self.assertEqual(d["mprime"], lc.MPRIME)

    def test_refusals(self):
        repos = {
            "not the allowance's old blob": two_commit_repo(self.root / "p-old",
                                                            old=dict(OLD, **{"s5n_pseudo.py": "s5n v0\n"})),
            "the deploy tracks .*s5c_pseudo.py at blob": two_commit_repo(
                self.root / "p-new", new=dict(NEW, **{"s5c_pseudo.py": "s5cp v3\n"})),
            "not exactly nd-unfolding/s5n_pseudo.py": two_commit_repo(
                self.root / "p-dup", new=dict(NEW, **{"sub/s5n_pseudo.py": "s5n fixed\n"})),
        }
        for needle, (repo, m1, m) in repos.items():
            with self.subTest(needle), mock.patch.object(lc, "MPRIME_1", m1), mock.patch.object(lc, "MPRIME", m), \
                    self.assertRaisesRegex(ec.Refused, needle):
                lc.deploy_delta(repo)
        with mock.patch.object(lc, "MPRIME", "f" * 40), self.assertRaisesRegex(ec.Refused, "is not M'"):
            lc.deploy_delta(self.repo)
        with mock.patch.object(lc, "MPRIME_1", "f" * 40), self.assertRaisesRegex(ec.Refused, "M'\\^1 is"):
            lc.deploy_delta(self.repo)

    def test_the_deploy_must_be_clean(self):
        target = self.repo / ND / "s5c_unfold.py"
        target.write_text("s5c edited, uncommitted\n")
        with self.assertRaisesRegex(ec.Refused, "uncommitted changes"):
            lc.deploy_delta(self.repo)
        target.unlink()
        copy = self.root / "copy.py"
        copy.write_text(NEW["s5c_unfold.py"])
        target.symlink_to(copy)                               # the right bytes behind a symlink (read 1, MAJOR 5)
        with self.assertRaisesRegex(ec.Refused, "uncommitted changes"):
            lc.deploy_delta(self.repo)
        target.unlink()
        target.write_text(NEW["s5c_unfold.py"])
        (self.repo / ND / "fd_1b_mc.py").write_text("mc staged\n")
        git(self.repo, "add", ND + "fd_1b_mc.py")
        with self.assertRaisesRegex(ec.Refused, "uncommitted changes"):
            lc.deploy_delta(self.repo)

    def test_m_prime_1_names_a_commit_not_a_tree(self):
        """ls-tree reads a bare tree id as readily as a commit's (cbind-r2 survivor D-commit-unchecked)."""
        tree = git(self.repo, "rev-parse", f"{lc.MPRIME_1}^{{tree}}").strip()
        with mock.patch.object(lc, "MPRIME_1", tree), self.assertRaisesRegex(ec.Refused, "cat-file"):
            lc.mprime_1_tree(self.repo)
        self.assertIn(ND + "s5n_pseudo.py", lc.mprime_1_tree(self.repo))

    def test_git_status_cannot_be_told_to_look_away(self):
        """delta read, BLOCKER 1 / MAJOR (:131): an assume-unchanged edit keeps git status clean; a skip-worktree
        allowance file is not the checkout's."""
        target = self.repo / ND / "fd_1b_mc.py"
        git(self.repo, "update-index", "--assume-unchanged", ND + "fd_1b_mc.py")
        target.write_text("mc edited, hidden\n")
        self.assertEqual(git(self.repo, "status", "--porcelain", "--untracked-files=no"), "")
        with self.assertRaisesRegex(ec.Refused, "assume-unchanged"):
            lc.deploy_delta(self.repo)
        git(self.repo, "update-index", "--no-assume-unchanged", ND + "fd_1b_mc.py")
        git(self.repo, "checkout", "--", ND + "fd_1b_mc.py")
        lc.deploy_delta(self.repo)
        git(self.repo, "update-index", "--skip-worktree", ND + "s5n_pseudo.py")
        with self.assertRaisesRegex(ec.Refused, "are not checked out"):
            lc.deploy_delta(self.repo)


class CodeGuard(Base):
    def test_the_delta_basenames_move_and_pin_m_prime(self):
        g = lc.cbind_code_guard([self.ref()], self.repo)
        row = g["rows"][0]
        self.assertEqual((g["pass"], g["mode"]), (True, lc.MODE))
        self.assertEqual(row["files"], NEW_CODE)
        self.assertEqual(row["code_delta"], {"s5n_pseudo.py": {"reference": H(OLD["s5n_pseudo.py"]),
                                                               "deploy": H(NEW["s5n_pseudo.py"])}})

    def test_refusals(self):
        cases = [
            ("outside the code delta", dict(REF_CODE, **{"ll5d:fd_1b_mc.py": H("mc other\n")})),   # a 4th file
            ("not the allowance's old", dict(REF_CODE, **{"s5n_pseudo.py": H("s5n v0\n")})),     # old-blob mismatch
            ("the keys naming s5c_unfold.py", {**REF_CODE, "s5c_unfold.py": H(OLD["s5c_unfold.py"]),
                                               "ll5d:s5c_unfold.py": H(NEW["s5c_unfold.py"])}),
            ("not the allowance's old", dict(REF_CODE, **{"ll5d:s5c_unfold.py": H(NEW["s5c_unfold.py"])})),
            ("records none of the delta's files", {k: v for k, v in REF_CODE.items() if k != "s5n_pseudo.py"}),
            ("records no code digest", {}),
            ("0 tracked files named", dict(REF_CODE, **{"nowhere.py": H("x\n")})),
            ("is not a sha256", dict(REF_CODE, **{"ll5d:s5n_pseudo.py": "bad"})),                 # read 1, MAJOR 4
            ("the keys naming s5n_pseudo.py disagree", dict(REF_CODE, **{"ll5d:s5n_pseudo.py": H("s5n v0\n")})),
        ]
        for needle, code in cases:
            with self.subTest(needle), self.assertRaisesRegex(ec.Refused, needle):
                lc.cbind_code_guard([self.ref(code)], self.repo)
        dup, m1, m = two_commit_repo(self.root / "p-dup", new=dict(NEW, **{"sub/ll5d_b.py": OLD["ll5d_b.py"]}))
        with mock.patch.object(lc, "MPRIME_1", m1), mock.patch.object(lc, "MPRIME", m), \
                self.assertRaisesRegex(ec.Refused, "2 tracked files named"):
            lc.cbind_code_guard([self.ref()], dup)
        with mock.patch.object(lc, "MPRIME", "f" * 40), self.assertRaisesRegex(ec.Refused, "is not M'"):
            lc.cbind_code_guard([self.ref()], self.repo)                    # the guard runs deploy_delta
        with self.assertRaisesRegex(ec.Refused, "no --code-reference"):
            lc.cbind_code_guard([], self.repo)
        with self.assertRaisesRegex(ec.Refused, "no producer checkout"):
            lc.cbind_code_guard([self.ref()], None)

    def test_the_plain_reproduction_still_refuses_at_m_prime(self):
        """The allowance lives in CBindMode only: ens_ll5d_b's own guard at the same deploy refuses."""
        with self.assertRaisesRegex(ec.Refused, "code guard"):
            cap.guard_or_refuse([self.ref()], self.repo)


class LoadedDelta(Base):
    def test_unchanged_and_allowance_files_pass(self):
        rec = lc.loaded_delta(self.repo, self.origins("ll5d_b.py", "s5n_pseudo.py", "s5c_unfold.py", "s5e_trace.py"))
        self.assertTrue(rec["pass"], rec)
        self.assertEqual(rec["differ"], [ND + "s5c_unfold.py", ND + "s5n_pseudo.py"])
        self.assertEqual(rec["n_files"], 4)

    def test_failures(self):
        rec = lc.loaded_delta(self.repo, self.origins("ll5d_b.py", "fd_xcov.py"))          # a 4th changed file
        self.assertFalse(rec["pass"])
        self.assertEqual(list(rec["outside_allowance"]), ["fd_xcov"])
        (self.repo / ND / "alias.py").symlink_to(self.repo / ND / "ll5d_b.py")         # read 1, MAJOR 5
        rec = lc.loaded_delta(self.repo, {"alias": str(self.repo / ND / "alias.py")})
        self.assertIn("is a symlink", rec["outside_allowance"]["alias"])
        commit_all(self.repo, {"new_mod.py": "new\n"}, "a file M'^1 lacks")
        self.assertFalse(lc.loaded_delta(self.repo, self.origins("new_mod.py"))["pass"])
        (self.repo / ND / "s5c_pseudo.py").write_text("s5cp edited\n")
        self.assertFalse(lc.loaded_delta(self.repo, self.origins("s5c_pseudo.py"))["pass"])
        outside = self.root / "elsewhere.py"
        outside.write_text("x\n")
        rec = lc.loaded_delta(self.repo, {"elsewhere": str(outside)})
        self.assertIn("is not under the producer checkout", rec["outside_allowance"]["elsewhere"])
        self.assertFalse(lc.loaded_delta(self.repo, {})["pass"])
        with mock.patch.object(lc, "MPRIME_1", "f" * 40):
            self.assertIn("error", lc.loaded_delta(self.repo, self.origins("ll5d_b.py")))


class BlobLess(Base):
    """The NERSC deploy: a worktree of a blob-less (--filter=blob:none) clone with a non-cone sparse set; every
    commit and tree present, no blob outside the sparse set, and here the origin is gone, so any blob read at
    M'^1 would fail."""

    def test_the_checks_read_no_blob_at_m_prime_1(self):
        git(self.repo, "config", "uploadpack.allowFilter", "true")
        clone = self.root / "clone"
        subprocess.run(["git", "clone", "-q", "--filter=blob:none", "--no-checkout", f"file://{self.repo}",
                        str(clone)], check=True, capture_output=True)
        git(clone, "sparse-checkout", "set", "--no-cone", "/nd-unfolding/s5*.py", "/nd-unfolding/ll5d_b.py")
        git(clone, "checkout", "-q", lc.MPRIME)
        shutil.rmtree(self.repo)                               # the origin is unreachable from here on
        self.assertFalse((clone / ND / "fd_xcov.py").exists())
        missing = subprocess.run(["git", "-C", str(clone), "cat-file", "-e", f"{lc.MPRIME_1}:{ND}s5c_unfold.py"],
                                 capture_output=True)
        self.assertNotEqual(missing.returncode, 0, "the M'^1 blob must not be local for this test to mean anything")
        self.assertTrue(lc.deploy_delta(clone)["pass"])
        rec = lc.loaded_delta(clone, {Path(b).stem: str(clone / ND / b) for b in
                                      ("s5n_pseudo.py", "s5c_unfold.py", "s5c_pseudo.py", "ll5d_b.py", "s5e_trace.py")})
        self.assertTrue(rec["pass"], rec)
        g = lc.cbind_code_guard([self.ref({"ll5d_b.py": H(OLD["ll5d_b.py"]), "s5n_pseudo.py": H(OLD["s5n_pseudo.py"])})],
                                clone)
        self.assertTrue(g["pass"])


# ------------------------------------------------------------------------------------------------------ the mode

class Mode(Base):
    def mode(self, role="central", klass=KLASS, refs=None, definition="135", free=False):
        return lc.CBindMode({"definition": definition, "producer_repo": self.repo, "reference_free": free,
                             **({"class": klass} if klass else {})},
                            [self.ref()] if refs is None else refs, writer="ll5d_b", role=role)

    def test_the_guard_refuses_outside_route_cbind(self):
        ref = self.ref()
        other = self.ref(name="ll5d_g18_central_V.npz")
        release_with(self, {NAME: ec.sha256_file(ref), "ll5d_g18_clipmean_all.npz": "e" * 64})
        cases = [("on 139", dict(definition="139"), [NAME], writer_argv()),
                 ("one the fix reaches", dict(role="toy"), [NAME], writer_argv("toy")),
                 ("one the fix reaches", dict(role="stat"), [NAME], writer_argv("stat")),
                 ("one the fix reaches", dict(role="control"), [NAME], writer_argv("control", items="setA_b1")),
                 ("no --code-reference", dict(refs=[]), [NAME], writer_argv()),
                 ("needs --class", dict(klass=None), [NAME], writer_argv()),
                 ("the writer's --role is not the mode's", {}, [NAME], writer_argv("seed")),       # read 1, MAJOR 7
                 ("not a 'LL5D extras' product", dict(klass="LL5D extras"), [NAME], writer_argv()),
                 ("ll5d_g18_central_U.npz is not a", {}, ["ll5d_g18_central_U.npz"], writer_argv(items="U")),
                 ("ll5d_g18_central_V.npz is not a", dict(refs=[other]), [NAME], writer_argv())]
        called = []
        with mock.patch.object(lc, "cbind_code_guard", lambda *a: called.append(a) or {"pass": True, "rows": []}):
            for needle, kw, expected, argv in cases:
                with self.subTest(needle), self.assertRaisesRegex(ec.Refused, needle):
                    self.mode(**kw).guard(self.repo, {}, argv, expected)
            self.assertEqual(called, [])
            self.mode().guard(self.repo, {}, writer_argv(), [NAME])
            self.assertEqual(len(called), 1)
        with self.assertRaisesRegex(ec.Refused, "is a reproduction"):
            self.mode(free=True)

    def test_the_controls_the_fix_does_not_reach_take_cbind(self):
        """ens-build's read r2, BLOCKER 1: the fix reaches control on setA_b1 only; the other controls run here."""
        ref = self.ref()
        names = [f"ll5d_data_control_{it}.npz" for it in UNREACHED_CONTROLS]
        release_with(self, {NAME: ec.sha256_file(ref), **{n: "e" * 64 for n in names}})
        called = []
        with mock.patch.object(lc, "cbind_code_guard", lambda *a: called.append(a) or {"pass": True, "rows": []}):
            for it, n in zip(UNREACHED_CONTROLS, names):
                self.mode(role="control").guard(self.repo, {}, writer_argv("control", items=it, truth="data"), [n])
            self.assertEqual(len(called), 3)
            for items, expected in (("setA_b1", ["ll5d_data_control_setA_b1.npz"]),
                                    ("MaRES_0,setA_b1", names[:1]),                  # an item the fix reaches
                                    ("MaRES_0", ["ll5d_data_control_setA_b1.npz"])):  # an expected product it reaches
                with self.subTest(items=items, expected=expected), \
                        self.assertRaisesRegex(ec.Refused, "one the fix reaches"):
                    self.mode(role="control").guard(self.repo, {}, writer_argv("control", items=items, truth="data"),
                                                    expected)
            with self.assertRaisesRegex(ec.Refused, "one the fix reaches"):
                self.mode().guard(self.repo, {}, writer_argv(), ["ll5d_ar23_stat_1.npz"])
            self.assertEqual(len(called), 3)

    def test_a_code_reference_that_is_not_the_releases_bytes(self):
        self.ref()
        release_with(self, {NAME: "d" * 64})
        with self.assertRaisesRegex(ec.Refused, "is not the release's bytes"):
            self.mode().guard(self.repo, {}, writer_argv(), [NAME])

    def test_pinned_code_is_m_prime(self):
        release_with(self, {NAME: ec.sha256_file(self.ref())})
        m = self.mode()
        m.guard(self.repo, {}, writer_argv(), [NAME])
        self.assertEqual(m.pinned_code()["s5n_pseudo.py"], H(NEW["s5n_pseudo.py"]))
        rec = m.record()
        self.assertEqual((rec["mode"], rec["mprime"], rec["mprime_1"]), (lc.MODE, lc.MPRIME, lc.MPRIME_1))
        self.assertEqual([r["path"] for r in rec["code_delta"]], [t[0] for t in DELTA])


class EndToEnd(Base):
    """ens_ll5d_b.run, unchanged, under CBindMode with test_ens_ll5d_b's stand-in writer."""

    def test_a_cbind_run_records_the_delta(self):
        import test_ens_capture as tc
        import test_ens_ll5d_b as tl
        release_with(self, {NAME: ec.sha256_file(self.ref())})
        mode = Mode.mode(self)
        mods, _ = tl.make_mods()
        out = self.root / "out"
        argv = writer_argv(out=out) + ["--threads", "32"]
        with mock.patch.object(cap, "normalization", lambda npz, m: tc.NORM), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = eb.run(argv, None, mods, [self.ref()], self.repo, definition="135", mode=mode)
        self.assertEqual(rc, 0)
        done = next(out.glob("RUN-*.done"))
        _, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
        self.assertEqual((run["mode"], run["class"], run["verdict"]), (lc.MODE, KLASS, "PASS"))
        self.assertEqual(run["code_guard"]["rows"][0]["files"], NEW_CODE)
        self.assertEqual(run["fixval_code_sha256"], fv.fixval_code_digests())
        with self.assertRaisesRegex(ec.Refused, "not a passing cbind run"):    # eb.run alone: no loaded_delta
            lc.run_evidence(out)


class RunMain(Base):
    """run_main's loaded-module checks, before the writer and after it, with load_modules and eb.run stood in."""

    def setUp(self):
        super().setUp()
        release_with(self, {NAME: ec.sha256_file(self.ref())})
        self.out = self.root / "out"
        self.argv = ["--definition", "135", "--producer-repo", str(self.repo), "--class", KLASS, "--code-reference",
                     str(self.ref()), "--", *writer_argv(out=self.out)]
        self.done = self.out / f"RUN-g18-central-local-{os.getpid()}.done"

    def go(self, before, after, load=None):
        mods = {"_producer_root": self.repo, "_producer_dirs": [self.repo / ND],
                "_module_origins": {"origins": self.origins(*before)}}
        ran = []

        def run(*a, **k):
            ran.append(k["mode"])
            self.out.mkdir(exist_ok=True)
            self.done.write_text("{}")
            return 0
        buf = io.StringIO()
        with mock.patch.object(eb, "load_modules", load or (lambda repo, pinned: mods)), \
                mock.patch.object(eb, "run", run), \
                mock.patch.object(cap, "module_origins", lambda dirs, m: {"origins": self.origins(*after)}), \
                contextlib.redirect_stdout(buf):
            rc = lc.run_main(self.argv)
        return rc, ran, buf.getvalue()

    def after(self):
        return json.loads(lc.after_path(self.done).read_text())

    def test_clean_loads_run_the_writer(self):
        rc, ran, _ = self.go(("ll5d_b.py", "s5n_pseudo.py"), ("ll5d_b.py", "s5c_pseudo.py"))
        self.assertEqual(rc, 0)
        self.assertEqual(ran[0].loaded["differ"], [ND + "s5n_pseudo.py"])
        after = self.after()
        self.assertEqual((after["schema"], after["pass"]), (lc.AFTER_SCHEMA, True))
        self.assertEqual(after["done_sha256"], ec.sha256_file(self.done))

    def test_a_changed_module_before_the_writer_refuses_it(self):
        rc, ran, out = self.go(("ll5d_b.py", "fd_xcov.py"), ("ll5d_b.py",))
        self.assertEqual((rc, ran), (lc.RC_STOP, []))
        self.assertIn("loaded modules", out)

    def test_a_changed_module_after_the_writer_stops_and_records_it(self):
        rc, ran, out = self.go(("ll5d_b.py",), ("ll5d_b.py", "fd_xcov.py"))
        self.assertEqual((rc, len(ran)), (lc.RC_STOP, 1))
        self.assertIn("loaded_delta_after", out)
        self.assertFalse(self.after()["pass"])

    def test_a_producer_import_that_exits_is_a_stop(self):
        def load(repo, pinned):
            raise SystemExit(0)
        rc, ran, out = self.go((), (), load=load)
        self.assertEqual((rc, ran), (lc.RC_STOP, []))
        self.assertIn("SystemExit(0)", out)

    def test_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lc.run_main(["--definition", "135"]), 2)
            self.assertEqual(lc.main(["nope"]), 2)


# ---------------------------------------------------------------------------------------------------- cbind-check

def save(path: Path, meta: dict, **arrays) -> str:
    np.savez(path, meta=np.array(json.dumps(meta)), **arrays)
    return ec.sha256_file(path)


def first(doc: dict) -> dict:
    """The row of Check.NAMES[0] (the one ``build`` mutates); rows come sorted by product name."""
    return next(r for r in doc["rows"] if r["product"] == Check.NAMES[0])


class Check(Base):
    NAMES = ("ll5d_g18_central_T.npz", "ll5d_ar23_clipmean_all.npz")

    def arrays(self, i):
        rng = np.random.default_rng(7 + i)
        return {"xsec_flat": rng.random(40), "xtrue_flat": rng.random(40).astype(np.float32),
                "edges": np.arange(5, dtype=np.int64)}

    def build(self, mutate=None, names=NAMES, extra_remade=(), run_edit=None, after=True, release=True):
        """Saved and remade products, the manifest, the release, and per (truth, role) one cbind run's done chain
        (its writer argv naming exactly its products; ``run_edit`` edits the run of names[0]) and post-writer record
        in the remade directory (as run_main leaves them)."""
        for d in ("saved", "remade"):
            (self.root / d).mkdir(exist_ok=True)
        lines, saved_sha, sides = [], {}, []
        for i, name in enumerate(names):
            truth, role = lc.PRODUCT.fullmatch(name).groups()[:2]
            base = {"truth": truth, "role": role, "threads": 32, "numpy_version": "2"}
            arr = self.arrays(i)
            sha = save(self.root / "saved" / name, dict(base, code_sha256=REF_CODE, pins_sha256=PINS_OLD,
                                                         slurm_job="1"), **arr)
            rmeta = dict(base, code_sha256=dict(NEW_CODE), pins_sha256=PINS_NEW, slurm_job="9")
            rarr = {k: v.copy() for k, v in arr.items()}
            if mutate and i == 0:
                mutate(rmeta, rarr)
            rsha = save(self.root / "remade" / name, rmeta, **rarr)
            saved_sha[name] = sha
            sides.append({"product": name, "product_sha256": rsha, "side": name + ".union.npz",
                          "side_sha256": "f" * 64})
            lines.append(f"{name}\t{sha}\n")
        for name in extra_remade:
            save(self.root / "remade" / name, {}, x=np.zeros(1))
        (self.root / "manifest.tsv").write_text("".join(lines))
        if release:
            release_with(self, saved_sha)
        groups = {}
        for name, side in zip(names, sides):
            truth, role, item = lc.PRODUCT.fullmatch(name).groups()
            groups.setdefault((truth, role), []).append((name, item, side))
        for k, ((truth, role), rows) in enumerate(groups.items()):
            run = {"schema": "ensemble-run/1", "writer": "ll5d_b", "definition": "135", "mode": lc.MODE,
                   "role": role, "class": KLASS, "code_delta": lc.delta_record(), "mprime": lc.MPRIME,
                   "mprime_1": lc.MPRIME_1, "loaded_delta": {"pass": True},
                   "code_guard": {"pass": True, "mode": lc.MODE}, "side_files": [r[2] for r in rows],
                   "writer_argv": writer_argv(role, items=",".join(r[1] for r in rows), truth=truth),
                   "complete": {"pass": True}}
            if run_edit and k == 0:
                run_edit(run)
            cap.finish_run(self.root / "remade", f"RUN-{truth}-{role}-local-{os.getpid()}.json", run, True,
                           [r[0] for r in rows])
        if names and after:
            lc.write_after(self.root / "remade", {"pass": after is True})

    def check(self, verdict="PASS"):
        return lc.cbind_check_dir(self.root / "remade", self.root / "saved", self.root / "manifest.tsv",
                                  (PINS_OLD, PINS_NEW), verdict)

    def fresh(self):
        self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))

    def test_identical_arrays_across_the_delta_pass(self):
        self.build()
        doc = self.check()
        self.assertTrue(doc["pass"], json.dumps(doc, default=str)[:2000])
        self.assertEqual((doc["schema"], doc["n_checked"], doc["member_set"]),
                         (lc.SCHEMA, 2, {"missing": [], "extra": []}))
        row = first(doc)
        self.assertEqual(row["code_delta"]["rows"], {"s5n_pseudo.py": {"saved": H(OLD["s5n_pseudo.py"]),
                                                                       "remade": H(NEW["s5n_pseudo.py"]),
                                                                       "pass": True}})
        self.assertEqual(row["remade_sha256"], ec.sha256_file(self.root / "remade" / self.NAMES[0]))
        self.assertEqual(row["run"], {"recorded_sha256": row["remade_sha256"], "class": KLASS, "pass": True})
        self.assertEqual(len(doc["runs"]), 2)            # one per (truth, role)

    def failing(self, mutate, **kw):
        self.fresh()
        self.build(mutate, **kw)
        doc = self.check()
        self.assertFalse(doc["pass"])
        return doc

    def test_one_ulp_in_one_array_fails(self):
        def ulp(meta, arr):
            arr["xsec_flat"][17] = np.nextafter(arr["xsec_flat"][17], np.inf)
        doc = self.failing(ulp)
        self.assertEqual([r["product"] for r in doc["rows"] if not r["pass"]], [self.NAMES[0]])
        self.assertFalse(first(doc)["arrays"]["xsec_flat"])

        def ulp32(meta, arr):
            arr["xtrue_flat"][3] = np.nextafter(arr["xtrue_flat"][3], np.float32(np.inf))
        self.assertFalse(first(self.failing(ulp32))["arrays"]["xtrue_flat"])

    def test_every_role_one_ulp(self):
        """The three controls on route cbind pass identical and fail one ULP; toy, stat and control setA_b1 refuse
        with or without it (ens-build's read r2, BLOCKER 1; the director, 2026-12-12)."""
        def ulp(meta, arr):
            arr["xsec_flat"][17] = np.nextafter(arr["xsec_flat"][17], np.inf)
        for it in UNREACHED_CONTROLS:
            name = f"ll5d_data_control_{it}.npz"
            with self.subTest(name):
                self.fresh()
                self.build(names=(name,))
                doc = self.check()
                self.assertTrue(doc["pass"], json.dumps(doc, default=str)[:1500])
                self.assertEqual(doc["runs"][0]["role"], "control")
                bad = self.failing(ulp, names=(name,))
                self.assertEqual([(r["product"], r["pass"], r["arrays"]["xsec_flat"]) for r in bad["rows"]],
                                 [(name, False, False)])
        for name in REACHED_PRODUCTS:
            for mutate in (None, ulp):
                with self.subTest(name, ulp=mutate is not None):
                    self.fresh()
                    self.build(mutate, names=(name,))
                    with self.assertRaisesRegex(ec.Refused, "not a cbind role's product"):
                        self.check()

    def test_a_reached_pair_is_not_a_cbind_row_or_run(self):
        """cbind_row and run_evidence on their own: control setA_b1 is the fix's; MaRES_0 is cbind's."""
        for name, ok in (("ll5d_data_control_MaRES_0.npz", True), ("ll5d_data_control_setA_b1.npz", False)):
            with self.subTest(name):
                self.fresh()
                self.build(names=(name,))
                sha = ec.sha256_file(self.root / "saved" / name)
                args = (self.root / "remade" / name, self.root / "saved" / name, sha, (PINS_OLD, PINS_NEW), "PASS")
                if ok:
                    self.assertTrue(lc.cbind_row(*args)["pass"])
                else:
                    with self.assertRaisesRegex(ec.Refused, "is not a cbind role named by its file name"):
                        lc.cbind_row(*args)
        # a remade setA_b1 checked against a saved MaRES_0 (the cbind-control delta read, MAJOR)
        self.fresh()
        self.build(names=("ll5d_data_control_MaRES_0.npz",))
        moved = self.root / "remade" / "ll5d_data_control_setA_b1.npz"
        (self.root / "remade" / "ll5d_data_control_MaRES_0.npz").rename(moved)
        saved = self.root / "saved" / "ll5d_data_control_MaRES_0.npz"
        with self.assertRaisesRegex(ec.Refused, "the remade product is not the saved"):
            lc.cbind_row(moved, saved, ec.sha256_file(saved), (PINS_OLD, PINS_NEW), "PASS")
        for edit in (lambda r: r.update(writer_argv=writer_argv("control", items="MaRES_0,setA_b1", truth="data")),
                     lambda r: r.update(role="central")):
            self.fresh()
            self.build(names=("ll5d_data_control_MaRES_0.npz",), run_edit=edit)
            with self.assertRaisesRegex(ec.Refused, "not a passing cbind run"):
                lc.run_evidence(self.root / "remade")

    def test_a_missing_or_extra_member_fails(self):
        doc = self.failing(lambda meta, arr: arr.pop("edges"))
        self.assertFalse(first(doc)["members_equal"])
        self.assertFalse(first(self.failing(lambda meta, arr: arr.update(added=np.zeros(2))))["members_equal"])
        self.assertFalse(self.failing(lambda meta, arr: arr.update(edges=arr["edges"].astype(np.int32)))["pass"])

    def test_a_missing_or_extra_product_fails(self):
        self.fresh()
        self.build()
        (self.root / "remade" / self.NAMES[1]).unlink()
        doc = self.check()
        self.assertFalse(doc["pass"])
        self.assertEqual(doc["member_set"]["missing"], [self.NAMES[1]])
        doc = self.failing(None, extra_remade=("ll5d_g18_central_X.npz",))
        self.assertEqual(doc["member_set"]["extra"], ["ll5d_g18_central_X.npz"])
        self.fresh()
        self.build(names=())
        self.assertFalse(self.check()["pass"])

    def test_the_meta_code_delta(self):
        cases = {
            "a 4th file": lambda m, a: m["code_sha256"].update({"ll5d:fd_1b_mc.py": H("mc other\n")}),
            "remade not the new blob": lambda m, a: m["code_sha256"].update({"s5n_pseudo.py": H("s5n v3\n")}),
            "remade still the old blob": lambda m, a: m["code_sha256"].update(
                {"s5n_pseudo.py": H(OLD["s5n_pseudo.py"])}),
            "a key added": lambda m, a: m["code_sha256"].update({"other.py": H("o\n")}),
            "a key dropped": lambda m, a: m["code_sha256"].pop("ll5d_b.py"),
            "no code record": lambda m, a: m.pop("code_sha256"),
            "another meta field": lambda m, a: m.update(threads=8),
            "per-run one-sided": lambda m, a: m.pop("slurm_job"),
            "pins not the new": lambda m, a: m.update(pins_sha256=PINS_OLD),
        }
        for why, mutate in cases.items():
            with self.subTest(why):
                self.failing(mutate)

    def test_code_delta_meta(self):
        self.assertTrue(lc.code_delta_meta(REF_CODE, NEW_CODE)["pass"])
        self.assertFalse(lc.code_delta_meta(REF_CODE, REF_CODE)["pass"])          # the remade still the old
        plain = {"ll5d_b.py": H("x\n")}
        self.assertFalse(lc.code_delta_meta(plain, dict(plain))["pass"])          # no allowance key: no delta ran
        alias = {"ll5d_b.py": H("x\n"), "ll5d:ll5d_b.py": H("y\n")}               # read 1, MAJOR 4
        # saved at the old allowance, remade at the new: only the alias check can fail it (delta read, MAJOR)
        self.assertFalse(lc.code_delta_meta(dict(REF_CODE, **alias), dict(NEW_CODE, **alias))["pass"])

    def rewrite_saved(self, edit):
        """Replace NAMES[0]'s saved product by an edited one, and its manifest and release rows to match."""
        name = self.NAMES[0]
        meta = dict(json.loads(str(np.load(self.root / "saved" / name)["meta"])))
        edit(meta)
        sha = save(self.root / "saved" / name, meta, **self.arrays(0))
        text = (self.root / "manifest.tsv").read_text().splitlines()
        (self.root / "manifest.tsv").write_text("\n".join([f"{name}\t{sha}", *text[1:]]) + "\n")
        release_with(self, {name: sha, self.NAMES[1]: text[1].split("\t")[1]})

    def test_the_saved_side(self):
        self.fresh()
        self.build()
        self.rewrite_saved(lambda m: m.update(code_sha256=dict(REF_CODE, **{"s5n_pseudo.py": H("s5n v0\n")})))
        self.assertFalse(first(self.check())["code_delta"]["pass"])

    def test_the_release_binds_the_manifest(self):
        """read 1, BLOCKER 3: the caller's manifest is the release's own rows, of cbind roles only."""
        self.fresh()
        self.build(release=False)
        release_with(self, {self.NAMES[0]: "0" * 64, self.NAMES[1]: "1" * 64})
        with self.assertRaisesRegex(ec.Refused, "not the pinned 135 release manifest's product"):
            self.check()
        release_with(self, {self.NAMES[1]: "1" * 64})
        with self.assertRaisesRegex(ec.Refused, "not the pinned 135 release manifest's product"):
            self.check()
        self.fresh()
        self.build(names=("ll5d_ar23_toy_all_1.npz",))
        with self.assertRaisesRegex(ec.Refused, "not a cbind role's product"):
            self.check()

    def test_a_meta_role_that_is_not_the_file_names(self):
        """A toy pair renamed to a central name, with role toy in both metas (read 1, BLOCKER 3)."""
        self.fresh()
        self.build(lambda meta, arr: meta.update(role="toy"))
        self.rewrite_saved(lambda m: m.update(role="toy"))
        with self.assertRaisesRegex(ec.Refused, "is not a cbind role named by its file name"):
            self.check()

    def test_the_run_evidence(self):
        """read 1, BLOCKERs 2-3 and MAJOR 6: each product made by a passing cbind run of its class, with a passing
        post-writer record beside the done marker."""
        refusals = [
            ("not a passing cbind run", dict(run_edit=lambda r: r.update(mode="reproduction"))),
            ("not a passing cbind run", dict(run_edit=lambda r: r.update(definition="139"))),
            ("not a passing cbind run", dict(run_edit=lambda r: r.update(role="toy"))),
            ("not a passing cbind run", dict(run_edit=lambda r: r.update(loaded_delta={"pass": False}))),
            ("not a passing cbind run", dict(run_edit=lambda r: r.update(mprime="f" * 40))),
            ("not a passing cbind run", dict(run_edit=lambda r: r.update(mprime_1="f" * 40))),
            ("not a passing cbind run", dict(run_edit=lambda r: r.update(code_delta=[]))),
            ("not a passing cbind run", dict(run_edit=lambda r: r.update(code_guard={"mode": "reproduction"}))),
            ("no passing post-writer record", dict(after=False)),
            ("no passing post-writer record", dict(after="failed")),
        ]
        for needle, kw in refusals:
            with self.subTest(needle=needle, kw=sorted(kw)):
                self.fresh()
                self.build(**kw)
                with self.assertRaisesRegex(ec.Refused, needle):
                    self.check()
        self.fresh()
        self.build()
        for done in (self.root / "remade").glob("RUN-*.done"):
            done.unlink()
        with self.assertRaisesRegex(ec.Refused, "no cbind run's done marker"):
            self.check()
        self.fresh()
        self.build(run_edit=lambda r: r["side_files"][0].update(product_sha256="0" * 64))
        doc = self.check()
        self.assertFalse(doc["pass"])
        self.assertFalse(first(doc)["run"]["pass"])
        self.fresh()
        self.build(run_edit=lambda r: r.update(**{"class": "LL5D extras"}))
        self.assertFalse(self.check()["pass"])

    def test_a_run_credited_with_a_product_its_argv_does_not_name(self):
        """delta read, BLOCKER (:413): a self-consistent run (marker, SUMS, record) of g18 central listing an ar23
        clipmean product; and a side record off its marker's digest; and a run record with no writer argv."""
        def steal(r):
            r["side_files"].append({"product": self.NAMES[1], "product_sha256": ec.sha256_file(
                self.root / "remade" / self.NAMES[1]), "side": "s.union.npz", "side_sha256": "f" * 64})
        def marker_lacks(r):                  # argv names V; the side record lists V; the marker does not
            r["writer_argv"][-3] = "T,V"
            r["side_files"].append({"product": "ll5d_g18_central_V.npz", "product_sha256": "0" * 64,
                                    "side": "v.union.npz", "side_sha256": "f" * 64})
        cases = [("is not a product its writer argv names", steal),
                 ("is not a product its writer argv names", lambda r: r["writer_argv"].__setitem__(-3, "U")),
                 ("has no ll5d_b writer argv", lambda r: r.pop("writer_argv")),
                 ("is not a product its writer argv names", marker_lacks)]
        for needle, edit in cases:
            with self.subTest(needle=needle):
                self.fresh()
                self.build(run_edit=edit)
                with self.assertRaisesRegex(ec.Refused, needle):
                    self.check()
        # the post-writer record: its top-level pass is not enough (delta read, BLOCKER :423)
        self.fresh()
        self.build()
        ap = next((self.root / "remade").glob("RUN-*.cbind-after.json"))
        doc = json.loads(ap.read_text())
        doc["loaded_delta_after"]["pass"] = False
        ap.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ec.Refused, "no passing post-writer record"):
            self.check()
        doc["loaded_delta_after"]["pass"], doc["pass"] = True, False     # and the top-level pass alone (cbind-r3)
        ap.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ec.Refused, "no passing post-writer record"):
            self.check()

    def test_write_after_marks_only_this_process_run(self):
        """delta read, MAJOR (:337): a concurrent invocation's done marker in the same directory gets nothing."""
        self.build()
        other = self.root / "remade" / "RUN-g18-central-local-1.done"
        other.write_text("{}")
        for ap in (self.root / "remade").glob("*.cbind-after.json"):
            ap.unlink()
        lc.write_after(self.root / "remade", {"pass": True})
        self.assertFalse(lc.after_path(other).exists())
        self.assertEqual(len(list((self.root / "remade").glob("*.cbind-after.json"))), 2)

    def test_refusals_and_the_relocation_verdict(self):
        self.build()
        self.assertFalse(self.check("FAIL")["pass"])
        self.assertFalse(lc.cbind_check_dir(self.root / "remade", self.root / "saved", self.root / "manifest.tsv",
                                            ("c" * 64, PINS_NEW), "PASS")["pass"])     # the saved pins unchecked
        with self.assertRaisesRegex(ec.Refused, "two distinct"):
            lc.cbind_check_dir(self.root / "remade", self.root / "saved", self.root / "manifest.tsv",
                               (PINS_OLD, PINS_OLD), "PASS")
        name = self.NAMES[0]
        release_with(self, {name: "0" * 64})
        (self.root / "manifest.tsv").write_text(f"{name}\t{'0' * 64}\n")
        with self.assertRaisesRegex(ec.Refused, "is not the manifest's"):
            self.check()

    def test_main(self):
        self.build()
        args = ["cbind-check", "--remade", str(self.root / "remade"), "--saved", str(self.root / "saved"),
                "--manifest", str(self.root / "manifest.tsv"), "--pins-old", PINS_OLD, "--pins-new", PINS_NEW,
                "--relocation-verdict", "PASS"]
        out = self.root / "cbind.json"
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            self.assertEqual(lc.main([*args, "--out", str(out)]), 0)
        self.assertEqual(json.loads(out.read_text())["schema"], lc.SCHEMA)
        self.assertEqual(json.loads(buf.getvalue())["cbind"], "PASS")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lc.main([*args, "--out", str(out)]), 3)
        bad = self.root / "bad.json"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(lc.main([*args[:-1], "FAIL", "--out", str(bad)]), lc.RC_STOP)
        self.assertFalse(json.loads(bad.read_text())["pass"])


class Untouched(unittest.TestCase):
    """The plain wrapper and the fix mode are imported, never edited. ens_ll5d_b.py and ens_capture.py are main's at
    76477805; ens_ll5d_fix.py and fixval_core.py are the forwarding move's (the director's split ruling, 2026-12-12),
    the bytes ll5d-launch's RS5 binds."""
    SHA = {"ensemble/ens_ll5d_b.py": "5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f",
           "ensemble/ens_capture.py": "5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f",
           "ensemble/fixval/ens_ll5d_fix.py": "f2613c3f069dccfc36353a69a2bf7f3de4c41468d6265445215a92f3f5766074",
           "ensemble/fixval/fixval_core.py": "0d787a85a56aced284f0dcbf96ee2e5e598ec04f605b7068ddea42063c73f5a8"}

    def test_bytes(self):
        for rel, sha in self.SHA.items():
            with self.subTest(rel):
                self.assertEqual(hashlib.sha256((_ND / rel).read_bytes()).hexdigest(), sha)


if __name__ == "__main__":
    unittest.main()
