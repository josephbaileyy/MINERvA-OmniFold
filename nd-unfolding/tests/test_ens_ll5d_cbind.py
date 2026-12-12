#!/usr/bin/env python3
"""C-BIND across the KNOWN_ISSUES 113 code delta for ll5d_b (ensemble/fixval/ens_ll5d_cbind.py).

The code-delta checks run on synthetic two-commit producer repositories (M'^1, then M' with three files changed),
with ``CODE_DELTA`` and ``MPRIME_1`` patched to that repository's blobs, including a blob-less, sparse clone whose
origin is gone (the NERSC deploy's shape: ens-build, 2026-12-12). ``RealConstant`` checks the shipped constant
against the git history of ENS_HISTORY_REPO (the mutant runner's real checkout; default: this checkout), never
skipped.
Run: python3 -B test_ens_ll5d_cbind.py (its own process)."""
from __future__ import annotations

import contextlib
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


def two_commit_repo(root: Path, old=None, new=None) -> tuple[Path, str]:
    root.mkdir(parents=True)
    git(root, "init", "-q")
    m1 = commit_all(root, dict(OLD if old is None else old), "M'^1")
    commit_all(root, dict(NEW if new is None else new), "M'")
    return root, m1


def release_with(test, saved: dict, klass: str = KLASS) -> None:
    rel = test.root / f"release-{len(list(test.root.glob('release-*')))}.tsv"
    rel.write_text("ensemble\tset\treplica_id\tcontent\tfile_name\tsha256\n"
                   + "".join(f"{klass}\tA\t0\tfine-grid unfold\t{n}\t{h}\n" for n, h in saved.items()))
    for name, value in (("RELEASE", rel), ("RELEASE_SHA", ec.sha256_file(rel))):
        p = mock.patch.object(cap, name, value)
        p.start()
        test.addCleanup(p.stop)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo, m1 = two_commit_repo(self.root / "producer")
        for name, value in (("CODE_DELTA", DELTA), ("MPRIME_1", m1)):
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
    MPRIME = "a4fde1d9cae498d39161dd0478de95258db36c69"

    def test_the_allowance_is_exactly_the_ruled_triples(self):
        self.assertEqual(tuple(t[:3] for t in lc.CODE_DELTA), self.RULED)

    def test_the_blob_ids_are_the_ruled_blobs_in_this_checkouts_history(self):
        repo = Path(os.environ.get("ENS_HISTORY_REPO") or _ND.parent)
        self.assertEqual(git(repo, "rev-parse", f"{self.MPRIME}^1").strip(), lc.MPRIME_1)
        for path, old_sha, new_sha, old_blob, new_blob in lc.CODE_DELTA:
            for commit, sha, blob in ((lc.MPRIME_1, old_sha, old_blob), (self.MPRIME, new_sha, new_blob)):
                with self.subTest(path=path, commit=commit):
                    self.assertEqual(git(repo, "rev-parse", f"{commit}:{path}").strip(), blob)
                    raw = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", blob], check=True,
                                         capture_output=True).stdout
                    self.assertEqual(hashlib.sha256(raw).hexdigest(), sha)


# ------------------------------------------------------------------------------------------------- the code delta

class DeployDelta(Base):
    def test_the_deploy_passes(self):
        d = lc.deploy_delta(self.repo)
        self.assertTrue(d["pass"])
        self.assertEqual([f["path"] for f in d["files"]], [t[0] for t in DELTA])

    def test_refusals(self):
        cases = {
            "not the allowance's old blob": two_commit_repo(self.root / "p-old", old=dict(OLD, **{"s5n_pseudo.py":
                                                                                                  "s5n v0\n"})),
            "not the allowance's new blob": two_commit_repo(self.root / "p-new", new=dict(NEW, **{"s5c_pseudo.py":
                                                                                                  "s5cp v3\n"})),
        }
        for needle, (repo, m1) in cases.items():
            with self.subTest(needle), mock.patch.object(lc, "MPRIME_1", m1), \
                    self.assertRaisesRegex(ec.Refused, needle):
                lc.deploy_delta(repo)
        with mock.patch.object(lc, "MPRIME_1", "f" * 40), self.assertRaisesRegex(ec.Refused, "cat-file"):
            lc.deploy_delta(self.repo)
        (self.repo / ND / "s5c_unfold.py").write_text("s5c edited, uncommitted\n")
        with self.assertRaisesRegex(ec.Refused, "is not the allowance's new blob"):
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
            ("not the allowance's old", dict(REF_CODE, **{"ll5d:s5c_unfold.py": H(NEW["s5c_unfold.py"])})),
            ("records none of the delta's files", {k: v for k, v in REF_CODE.items() if k != "s5n_pseudo.py"}),
            ("records no code digest", {}),
            ("0 tracked files named", dict(REF_CODE, **{"nowhere.py": H("x\n")})),
        ]
        dup, m1 = two_commit_repo(self.root / "p-dup", new=dict(NEW, **{"sub/ll5d_b.py": OLD["ll5d_b.py"]}))
        with mock.patch.object(lc, "MPRIME_1", m1), self.assertRaisesRegex(ec.Refused, "2 tracked files named"):
            lc.cbind_code_guard([self.ref()], dup)
        for needle, code in cases:
            with self.subTest(needle), self.assertRaisesRegex(ec.Refused, needle):
                lc.cbind_code_guard([self.ref(code)], self.repo)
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
        git(clone, "checkout", "-q", "HEAD")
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
        release_with(self, {NAME: "d" * 64, "ll5d_g18_clipmean_all.npz": "e" * 64}, KLASS)
        cases = [("on 139", dict(definition="139"), [NAME]),
                 ("one the fix reaches", dict(role="toy"), [NAME]),
                 ("one the fix reaches", dict(role="stat"), [NAME]),
                 ("one the fix reaches", dict(role="control"), [NAME]),
                 ("no --code-reference", dict(refs=[]), [NAME]),
                 ("needs --class", dict(klass=None), [NAME]),
                 ("not a 'LL5D extras' product", dict(klass="LL5D extras"), [NAME]),
                 ("ll5d_g18_central_U.npz is not a", {}, ["ll5d_g18_central_U.npz"]),
                 ("ll5d_g18_central_V.npz is not a", dict(refs=[self.ref(name="ll5d_g18_central_V.npz")]), [NAME])]
        called = []
        with mock.patch.object(lc, "cbind_code_guard", lambda *a: called.append(a) or {"pass": True, "rows": []}):
            for needle, kw, expected in cases:
                with self.subTest(needle), self.assertRaisesRegex(ec.Refused, needle):
                    self.mode(**kw).guard(self.repo, {}, ["unfold"], expected)
            self.assertEqual(called, [])
            self.mode().guard(self.repo, {}, ["unfold"], [NAME])
            self.assertEqual(len(called), 1)
        with self.assertRaisesRegex(ec.Refused, "is a reproduction"):
            self.mode(free=True)

    def test_pinned_code_is_m_prime(self):
        release_with(self, {NAME: "d" * 64})
        m = self.mode()
        m.guard(self.repo, {}, ["unfold"], [NAME])
        self.assertEqual(m.pinned_code()["s5n_pseudo.py"], H(NEW["s5n_pseudo.py"]))
        rec = m.record()
        self.assertEqual((rec["mode"], rec["mprime_1"]), (lc.MODE, lc.MPRIME_1))
        self.assertEqual([r["path"] for r in rec["code_delta"]], [t[0] for t in DELTA])


class EndToEnd(Base):
    """ens_ll5d_b.run, unchanged, under CBindMode with test_ens_ll5d_b's stand-in writer."""

    def test_a_cbind_run_records_the_delta(self):
        import test_ens_capture as tc
        import test_ens_ll5d_b as tl
        release_with(self, {NAME: "d" * 64})
        mode = Mode.mode(self)
        mods, _ = tl.make_mods()
        out = self.root / "out"
        argv = ["unfold", "--npz", "/x/of_inputs_5d.npz", "--truth", "g18", "--role", "central", "--items", "T",
                "--out", str(out), "--threads", "32"]
        with mock.patch.object(cap, "normalization", lambda npz, m: tc.NORM), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = eb.run(argv, None, mods, [self.ref()], self.repo, definition="135", mode=mode)
        self.assertEqual(rc, 0)
        done = next(out.glob("RUN-*.done"))
        _, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
        self.assertEqual((run["mode"], run["class"], run["verdict"]), (lc.MODE, KLASS, "PASS"))
        self.assertEqual(run["code_guard"]["rows"][0]["files"], NEW_CODE)
        self.assertEqual(run["fixval_code_sha256"], fv.fixval_code_digests())


class RunMain(Base):
    """run_main's loaded-module checks, before the writer and after it, with load_modules and eb.run stood in."""

    def setUp(self):
        super().setUp()
        release_with(self, {NAME: "d" * 64})
        self.out = self.root / "out"
        self.argv = ["--definition", "135", "--producer-repo", str(self.repo), "--class", KLASS, "--code-reference",
                     str(self.ref()), "--", "unfold", "--npz", "/x/n.npz", "--truth", "g18", "--role", "central",
                     "--items", "T", "--out", str(self.out)]

    def go(self, before, after):
        mods = {"_producer_root": self.repo, "_producer_dirs": [self.repo / ND],
                "_module_origins": {"origins": self.origins(*before)}}
        ran = []
        buf = io.StringIO()
        with mock.patch.object(eb, "load_modules", lambda repo, pinned: mods), \
                mock.patch.object(eb, "run", lambda *a, **k: ran.append(k["mode"]) or 0), \
                mock.patch.object(cap, "module_origins", lambda dirs, m: {"origins": self.origins(*after)}), \
                contextlib.redirect_stdout(buf):
            rc = lc.run_main(self.argv)
        return rc, ran, buf.getvalue()

    def test_clean_loads_run_the_writer(self):
        rc, ran, _ = self.go(("ll5d_b.py", "s5n_pseudo.py"), ("ll5d_b.py", "s5c_pseudo.py"))
        self.assertEqual(rc, 0)
        self.assertEqual(ran[0].loaded["differ"], [ND + "s5n_pseudo.py"])

    def test_a_changed_module_before_the_writer_refuses_it(self):
        rc, ran, out = self.go(("ll5d_b.py", "fd_xcov.py"), ("ll5d_b.py",))
        self.assertEqual((rc, ran), (lc.RC_STOP, []))
        self.assertIn("loaded modules", out)

    def test_a_changed_module_after_the_writer_stops(self):
        rc, ran, out = self.go(("ll5d_b.py",), ("ll5d_b.py", "fd_xcov.py"))
        self.assertEqual((rc, len(ran)), (lc.RC_STOP, 1))
        self.assertIn("loaded_delta_after", out)

    def test_usage(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(lc.run_main(["--definition", "135"]), 2)
            self.assertEqual(lc.main(["nope"]), 2)


# ---------------------------------------------------------------------------------------------------- cbind-check

def first(doc: dict) -> dict:
    """The row of Check.NAMES[0] (the one ``build`` mutates); rows come sorted by product name."""
    return next(r for r in doc["rows"] if r["product"] == Check.NAMES[0])


def save(path: Path, meta: dict, **arrays) -> str:
    np.savez(path, meta=np.array(json.dumps(meta)), **arrays)
    return ec.sha256_file(path)


class Check(Base):
    NAMES = ("ll5d_g18_central_T.npz", "ll5d_ar23_clipmean_all.npz")

    def arrays(self, i):
        rng = np.random.default_rng(7 + i)
        return {"xsec_flat": rng.random(40), "xtrue_flat": rng.random(40).astype(np.float32),
                "edges": np.arange(5, dtype=np.int64)}

    def build(self, mutate=None, names=NAMES, extra_remade=()):
        for d in ("saved", "remade"):
            (self.root / d).mkdir(exist_ok=True)
        lines = []
        for i, name in enumerate(names):
            base = {"truth": "g18", "role": "central", "threads": 32, "numpy_version": "2"}
            arr = self.arrays(i)
            sha = save(self.root / "saved" / name, dict(base, code_sha256=REF_CODE, pins_sha256=PINS_OLD,
                                                         slurm_job="1"), **arr)
            rmeta = dict(base, code_sha256=dict(NEW_CODE), pins_sha256=PINS_NEW, slurm_job="9")
            rarr = {k: v.copy() for k, v in arr.items()}
            if mutate and i == 0:
                mutate(rmeta, rarr)
            save(self.root / "remade" / name, rmeta, **rarr)
            lines.append(f"{name}\t{sha}\n")
        for name in extra_remade:
            save(self.root / "remade" / name, {}, x=np.zeros(1))
        (self.root / "manifest.tsv").write_text("".join(lines))

    def check(self, verdict="PASS"):
        return lc.cbind_check_dir(self.root / "remade", self.root / "saved", self.root / "manifest.tsv",
                                  (PINS_OLD, PINS_NEW), verdict)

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

    def failing(self, mutate, **kw):
        self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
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

    def test_a_missing_or_extra_member_fails(self):
        doc = self.failing(lambda meta, arr: arr.pop("edges"))
        self.assertFalse(first(doc)["members_equal"])
        self.assertFalse(first(self.failing(lambda meta, arr: arr.update(added=np.zeros(2))))["members_equal"])
        self.assertFalse(self.failing(lambda meta, arr: arr.update(edges=arr["edges"].astype(np.int32)))["pass"])

    def test_a_missing_or_extra_product_fails(self):
        self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
        self.build()
        (self.root / "remade" / self.NAMES[1]).unlink()
        doc = self.check()
        self.assertFalse(doc["pass"])
        self.assertEqual(doc["member_set"]["missing"], [self.NAMES[1]])
        doc = self.failing(None, extra_remade=("ll5d_g18_central_X.npz",))
        self.assertEqual(doc["member_set"]["extra"], ["ll5d_g18_central_X.npz"])
        self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
        self.build(names=())
        self.assertFalse(self.check()["pass"])

    def test_the_meta_code_delta(self):
        cases = {
            "a 4th file": lambda m, a: m["code_sha256"].update({"ll5d:fd_1b_mc.py": H("mc other\n")}),
            "remade not the new blob": lambda m, a: m["code_sha256"].update({"s5n_pseudo.py": H("s5n v3\n")}),
            "remade still the old blob": lambda m, a: m["code_sha256"].update({"s5n_pseudo.py": H(OLD["s5n_pseudo.py"])}),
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

    def test_the_saved_side(self):
        def old_saved():
            self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
            self.build()
            name = self.NAMES[0]
            meta = dict(json.loads(str(np.load(self.root / "saved" / name)["meta"])))
            meta["code_sha256"] = dict(REF_CODE, **{"s5n_pseudo.py": H("s5n v0\n")})
            sha = save(self.root / "saved" / name, meta, **self.arrays(0))
            text = (self.root / "manifest.tsv").read_text().splitlines()
            (self.root / "manifest.tsv").write_text("\n".join([f"{name}\t{sha}", *text[1:]]) + "\n")
        old_saved()
        self.assertFalse(first(self.check())["code_delta"]["pass"])
        self.assertFalse(lc.code_delta_meta(REF_CODE, REF_CODE)["pass"])          # no delta ran
        self.assertTrue(lc.code_delta_meta(REF_CODE, NEW_CODE)["pass"])

    def test_refusals_and_the_relocation_verdict(self):
        self.build()
        self.assertFalse(self.check("FAIL")["pass"])
        with self.assertRaisesRegex(ec.Refused, "two distinct"):
            lc.cbind_check_dir(self.root / "remade", self.root / "saved", self.root / "manifest.tsv",
                               (PINS_OLD, PINS_OLD), "PASS")
        self.assertFalse(lc.cbind_check_dir(self.root / "remade", self.root / "saved", self.root / "manifest.tsv",
                                            ("c" * 64, PINS_NEW), "PASS")["pass"])     # the saved pins unchecked
        (self.root / "manifest.tsv").write_text(f"{self.NAMES[0]}\t{'0' * 64}\n")
        with self.assertRaisesRegex(ec.Refused, "is not the manifest's"):
            self.check()
        self.root = Path(tempfile.mkdtemp(dir=self.tmp.name))
        self.build(names=("ll5d_ar23_toy_all_1.npz",))
        with self.assertRaisesRegex(ec.Refused, "fixval-check, never C-BIND"):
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
    """The plain wrapper and #2118's fix mode are imported, never edited: their bytes are main's at 76477805."""
    SHA = {"ensemble/ens_ll5d_b.py": "5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f",
           "ensemble/ens_capture.py": "5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f",
           "ensemble/fixval/ens_ll5d_fix.py": "bd6a2f4dfacbdc8fd04b6d528f655351ee048ed961e2f6b37ab749778f2ae7e8",
           "ensemble/fixval/fixval_core.py": "7325819c4b8f71f6faddd613cb242750f096fc28067bb649cf532d803af58070"}

    def test_bytes(self):
        for rel, sha in self.SHA.items():
            with self.subTest(rel):
                self.assertEqual(hashlib.sha256((_ND / rel).read_bytes()).hexdigest(), sha)


if __name__ == "__main__":
    unittest.main()
