#!/usr/bin/env python3
"""Tests of verify_guard.py --mode second-reader (local; no NERSC).  Run: python3 -B tests/test_verify_guard_second_reader.py

Each case runs the guard in a subprocess (its audit hook cannot be removed). The SANDBOX copies the guard's own bytes
into a tree of the repository's depth, so the guard finds the H2 definition at ENS.parents[5], beside a STUB
second_reader.py at the path the guard loads. A JSON plan (env VG_PLAN) tells the stub what to return and which write to
attempt. The fixture PW looks like one an earlier verification already ran on:
- every entry outside that run's VDIR (verify-20261211T071438Z) is write-locked, the root included;
- the earlier VDIR is writable, with out/class-manifest.tsv, a deploy/wrapper clone stand-in and login.log.
"""
from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
GUARD = PKG / "verify_guard.py"
REL_ENS = ("docs", "orchestration", "state", "measurement-paper", "5d-community-20261024", "ensemble-20261207")
CLS = "universes"
PY = sys.executable
OLD = "verify-20261211T071438Z"
NEW = "verify-20261211T090000Z"

STUB_SR = r'''
import json, os, sys, time
import numpy  # noqa: F401 - imported at load, as the real reader does
from pathlib import Path
PLAN = json.loads(Path(os.environ["VG_PLAN"]).read_text())

def main(argv=None):
    out = Path(argv[argv.index("--out") + 1])
    with open(out.parent / "reader-called", "x") as fh:
        fh.write(json.dumps(argv))
    if PLAN.get("sleep"):
        Path(out.parent / "reader-sleeping").write_text("1")
        time.sleep(PLAN["sleep"])
    if PLAN.get("ctypes"):
        try:
            import ctypes
            ctypes.CDLL(None)                         # the event numpy's import makes; refused after the load
        except OSError:
            pass
    w = PLAN.get("write")
    if w:
        try:
            with open(w, "a") as fh:
                fh.write("x")
        except OSError:
            pass
    if PLAN.get("raise"):
        raise RuntimeError("stub reader failure")
    if not PLAN.get("no_report"):
        with open(out, "x") as fh:
            fh.write("{}\n")
    rc = PLAN.get("rc", 0)
    return True if rc == "bool" else rc
'''


def sha(p):
    import hashlib
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def lock_tree(root, skip):
    """What the earlier verification left: write bits cleared everywhere under root except skip (and root last)."""
    for top, dirs, files in os.walk(root, topdown=True):
        dirs[:] = [d for d in dirs if Path(top, d) != skip]
        for n in files + dirs:
            q = Path(top, n)
            if not q.is_symlink():
                os.chmod(q, stat.S_IMODE(os.lstat(q).st_mode) & ~0o222)
    os.chmod(root, stat.S_IMODE(os.lstat(root).st_mode) & ~0o222)


def unlock(root):
    root = Path(root)
    if not root.exists():
        return
    os.chmod(root, stat.S_IMODE(os.lstat(root).st_mode) | 0o700)
    for top, dirs, files in os.walk(root):
        for n in dirs + files:
            q = os.path.join(top, n)
            if not os.path.islink(q):
                os.chmod(q, stat.S_IMODE(os.lstat(q).st_mode) | (0o700 if os.path.isdir(q) else 0o200))


class SecondReader(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        ens = self.t.joinpath("repo", *REL_ENS)
        (ens / "verify-arrays-20261211").mkdir(parents=True)
        (ens / "second-reader-20261211").mkdir()
        self.guard = ens / "verify-arrays-20261211" / "verify_guard.py"
        self.guard.write_bytes(GUARD.read_bytes())
        (ens / "second-reader-20261211" / "second_reader.py").write_text(STUB_SR)
        self.definition = self.t / "repo" / "nd-unfolding" / "pv-ladder" / "readouts" / "h2_definition.json"
        self.definition.parent.mkdir(parents=True)
        self.definition.write_text('{"stub": true}\n')
        self.pw = self.t / f"ensemble-arraysa-{CLS}-20261211T033148Z"
        (self.pw / "main" / "task-0" / "S1_Flux_0").mkdir(parents=True)
        (self.pw / "first" / "table").mkdir(parents=True)
        self.product = self.pw / "main" / "task-0" / "S1_Flux_0" / "unfold.npz"
        self.product.write_bytes(b"PRODUCT")
        self.table = self.pw / "first" / "table" / "of_inputs_5d.table.npz"
        self.table.write_bytes(b"TABLE-BYTES")
        self.old = self.pw / OLD
        (self.old / "out").mkdir(parents=True)
        (self.old / "deploy" / "wrapper").mkdir(parents=True)
        (self.old / "deploy" / "wrapper" / "f.py").write_text("clone\n")
        (self.old / "login.log").write_text("log\n")
        self.manifest = self.old / "out" / "class-manifest.tsv"
        self.manifest.write_text("# ensemble-class-manifest/2\nmember\n")
        self.n_old = 1 + sum(1 for _ in self.old.rglob("*"))    # the earlier VDIR and everything in it
        lock_tree(self.pw, self.old)
        os.chmod(self.pw, 0o755)                     # the login reopens the root for the mkdir ...
        self.vdir = self.pw / NEW
        self.vdir.mkdir(mode=0o700)
        os.chmod(self.pw, 0o555)                     # ... and relocks it at once
        self.out = self.vdir / "out"
        self.plan_path = self.t / "plan.json"

    def tearDown(self):
        unlock(self.t)
        self.tmp.cleanup()

    def argv(self, **over):
        d = {"--pw": str(self.pw), "--class": CLS, "--vdir": str(self.vdir), "--mode": "second-reader",
             "--manifest": str(self.manifest), "--table": str(self.table)}
        for k, p in (("--expect-manifest-sha256", self.manifest), ("--expect-table-sha256", self.table)):
            if k not in over:
                d[k] = sha(p)
        d.update(over)
        out = []
        for k, v in d.items():
            if v is not None:
                out += [k, v]
        return out

    def go(self, plan=None, argv=None, during=None):
        self.plan_path.write_text(json.dumps(plan or {}))
        env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "VG_PLAN": str(self.plan_path)}
        p = subprocess.Popen([PY, "-I", "-B", str(self.guard)] + (argv if argv is not None else self.argv()),
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env, cwd=str(self.t))
        th = threading.Thread(target=during, daemon=True) if during else None
        if th:
            th.start()
        self.so, self.se = p.communicate(timeout=120)
        if th:
            th.join(timeout=30)
        self.rc = p.returncode
        gj = self.out / "guard.json"
        try:
            self.rec = json.loads(gj.read_text()) if gj.is_file() else None
        except ValueError:                            # a planted guard.json is not the guard's
            self.rec = None
        return self.rc

    def reader_called(self):
        f = self.out / "reader-called"
        return json.loads(f.read_text()) if f.is_file() else None

    def assertRefusedBeforeReader(self, needle):
        self.assertEqual(self.rc, 2, f"{self.so}\n{self.se}")
        self.assertFalse(self.out.exists(), "out/ was made before a refusal")
        self.assertIn(needle, self.se)

    # ------------------------------------------------------------------------------------------ the clean path
    def test_a_clean_run_passes_with_the_exact_reader_argv(self):
        self.assertEqual(self.go(), 0, f"{self.so}\n{self.se}")
        want = ["--manifest", str(self.manifest), "--expect-manifest-sha256", sha(self.manifest),
                "--root", str(self.pw), "--kind", "A", "--definition", str(self.definition),
                "--tables", str(self.table), "--out", str(self.out / "second-reader.json"), "--verdicts-only"]
        self.assertEqual(self.reader_called(), want)
        r = self.rec
        self.assertEqual((r["schema"], r["mode"], r["verdict"], r["exit"], r["reader_rc"]),
                         ("verify-arrays-guard-second-reader/1", "second-reader", "PASS", 0, 0))
        self.assertEqual(r["reader_argv"], want)
        self.assertEqual(r["write_lock_changed_outside_prior_vdirs"], [])
        self.assertEqual(r["write_lock_changed_by_prior_vdir"], {OLD: self.n_old})
        self.assertEqual(r["write_lock_changed"], self.n_old)
        self.assertEqual(r["manifest"], {"path": str(self.manifest), "sha256": sha(self.manifest)})
        self.assertEqual(r["table"], {"path": str(self.table), "sha256": sha(self.table)})
        self.assertTrue(r["census_unchanged"])
        self.assertNotIn("verifier_rc", r)
        self.assertEqual(json.loads(self.so.strip().splitlines()[-1])["mode"], "second-reader")

    def test_the_earlier_vdir_is_locked_after_the_run(self):
        self.go()
        for q in (self.manifest, self.old / "login.log", self.old / "deploy" / "wrapper" / "f.py", self.old):
            self.assertEqual(os.lstat(q).st_mode & 0o222, 0, q)

    def test_a_second_run_changes_nothing_outside_and_passes(self):
        self.go()
        unlock(self.vdir)
        os.chmod(self.pw, 0o755)
        self.vdir = self.pw / "verify-20261211T100000Z"
        self.vdir.mkdir(mode=0o700)
        os.chmod(self.pw, 0o555)
        self.out = self.vdir / "out"
        self.assertEqual(self.go(), 0, self.se)
        self.assertEqual(self.rec["write_lock_changed_outside_prior_vdirs"], [])
        self.assertIn(NEW, self.rec["write_lock_changed_by_prior_vdir"])   # the first second-reader VDIR, now locked

    # ------------------------------------------------------------------------------------------ the lock scope
    def test_an_unlocked_product_refuses_before_the_reader(self):
        os.chmod(self.product.parent, 0o755)
        os.chmod(self.product, 0o644)
        self.go()
        self.assertRefusedBeforeReader("the PW was unlocked")
        self.assertIn("main/task-0/S1_Flux_0/unfold.npz", self.se)

    def test_an_unlocked_pw_root_refuses(self):
        os.chmod(self.pw, 0o755)
        self.go()
        self.assertRefusedBeforeReader("the PW was unlocked")
        self.assertIn("['.']", self.se)

    def test_a_writable_entry_in_a_non_vdir_named_dir_refuses(self):
        os.chmod(self.pw, 0o755)
        d = self.pw / "verify-notutc"
        d.mkdir()
        os.chmod(self.pw, 0o555)
        self.go()
        self.assertRefusedBeforeReader("the PW was unlocked")

    # ------------------------------------------------------------------------------------------ pinned inputs
    def test_a_wrong_manifest_sha_refuses(self):
        self.go(argv=self.argv(**{"--expect-manifest-sha256": "0" * 64}))
        self.assertRefusedBeforeReader("not the GO's")

    def test_a_wrong_table_sha_refuses(self):
        self.go(argv=self.argv(**{"--expect-table-sha256": "f" * 64}))
        self.assertRefusedBeforeReader("not the GO's")

    def test_a_non_hex_sha_refuses(self):
        self.go(argv=self.argv(**{"--expect-table-sha256": "XYZ"}))
        self.assertRefusedBeforeReader("not 64 hex")

    def test_a_symlinked_manifest_refuses(self):
        real = self.old / "out" / "real.tsv"
        real.write_bytes(self.manifest.read_bytes())
        s = sha(self.manifest)
        self.manifest.unlink()
        self.manifest.symlink_to(real)
        self.go(argv=self.argv(**{"--expect-manifest-sha256": s}))
        self.assertRefusedBeforeReader("symlink")

    def test_a_symlinked_earlier_out_dir_refuses(self):
        s = sha(self.manifest)
        os.rename(self.old / "out", self.old / "out-real")
        (self.old / "out").symlink_to(self.old / "out-real")
        self.go(argv=self.argv(**{"--expect-manifest-sha256": s}))
        self.assertRefusedBeforeReader("symlink")

    def test_a_manifest_in_the_current_vdir_refuses(self):
        self.go(argv=self.argv(**{"--manifest": str(self.vdir / "out" / "class-manifest.tsv")}))
        self.assertRefusedBeforeReader("allowed shape")

    def test_manifest_and_table_shapes_are_fixed(self):
        cases = [("--manifest", str(self.pw / "first" / "table" / "of_inputs_5d.table.npz")),
                 ("--manifest", str(self.old / "class-manifest.tsv")),
                 ("--manifest", str(self.pw / "verify-notutc" / "out" / "class-manifest.tsv")),
                 ("--table", str(self.manifest)),
                 ("--table", str(self.pw / "first" / "of_inputs_5d.table.npz")),
                 ("--table", str(self.pw / "first" / "table" / "x.npz")),
                 ("--manifest", str(self.t / "elsewhere" / OLD / "out" / "class-manifest.tsv")),
                 ("--table", "first/table/of_inputs_5d.table.npz"),
                 ("--table", str(self.pw / "first" / "table" / ".." / "table" / "of_inputs_5d.table.npz"))]
        for flag, val in cases:
            with self.subTest(flag=flag, val=val):
                self.go(argv=self.argv(**{flag: val}))
                self.assertEqual(self.rc, 2, f"{flag} {val}: {self.se}")
                self.assertFalse(self.out.exists())
                self.assertTrue(any(s in self.se for s in ("allowed shape", "is not inside", "not absolute")),
                                f"{flag} {val}: refused for another reason: {self.se}")

    def test_real_files_of_the_wrong_shape_refuse_on_shape_alone(self):
        """Each path exists, is plain and has the given sha, so only the shape rule can refuse it."""
        os.chmod(self.old / "out", 0o755)
        wrong_tail = self.old / "out" / "class-repeats.tsv"
        wrong_tail.write_bytes(self.manifest.read_bytes())
        os.chmod(self.old / "out", 0o555)
        os.chmod(self.pw, 0o755)
        os.chmod(self.pw / "main", 0o755)
        os.chmod(self.pw / "main" / "task-0", 0o755)
        wrong_dir = self.pw / "main" / "task-0" / "of_inputs_5d.table.npz"
        wrong_dir.write_bytes(self.table.read_bytes())
        for q, m in ((wrong_dir, 0o444), (wrong_tail, 0o644), (self.pw / "main" / "task-0", 0o555),
                     (self.pw / "main", 0o555), (self.pw, 0o555)):   # relock what was opened; the earlier VDIR stays writable
            os.chmod(q, m)
        for flag, path, shaflag in (("--manifest", wrong_tail, "--expect-manifest-sha256"),
                                    ("--table", wrong_dir, "--expect-table-sha256")):
            with self.subTest(flag=flag):
                self.go(argv=self.argv(**{flag: str(path), shaflag: sha(path)}))
                self.assertRefusedBeforeReader("allowed shape")

    def test_verify_mode_refuses_any_single_second_reader_argument(self):
        for k in ("--manifest", "--expect-manifest-sha256", "--table", "--expect-table-sha256"):
            with self.subTest(k=k):
                argv = ["--pw", str(self.pw), "--class", CLS, "--vdir", str(self.vdir), k,
                        str(self.manifest) if k in ("--manifest", "--table") else "a" * 64]
                self.go(argv=argv)
                self.assertRefusedBeforeReader("takes none of them")

    def test_a_manifest_that_is_not_a_regular_file_refuses(self):
        os.chmod(self.old / "out", 0o755)
        self.manifest.unlink()
        self.manifest.mkdir()
        self.go(argv=self.argv(**{"--expect-manifest-sha256": "a" * 64}))
        self.assertRefusedBeforeReader("not a regular file with one link")

    def test_a_missing_definition_refuses(self):
        self.definition.unlink()
        self.go()
        self.assertRefusedBeforeReader("H2 definition")

    def test_a_symlinked_definition_dir_refuses(self):
        rd = self.definition.parent
        os.rename(rd, rd.with_name("readouts-real"))
        rd.symlink_to(rd.with_name("readouts-real"))
        self.go()
        self.assertRefusedBeforeReader("H2 definition path has a symlink")

    def test_a_definition_that_is_not_a_regular_file_refuses(self):
        self.definition.unlink()
        self.definition.mkdir()
        self.go()
        self.assertRefusedBeforeReader("is not a regular file in the clone")

    def test_mode_argument_sets_are_exact(self):
        self.go(argv=self.argv(**{"--table": None}))
        self.assertRefusedBeforeReader("takes exactly")
        self.go(argv=self.argv(**{"--mode": "verify"}))
        self.assertRefusedBeforeReader("takes none of them")

    # ------------------------------------------------------------------------------------------ the reader's outcome
    def test_a_reader_failure_is_exit_3(self):
        self.assertEqual(self.go({"rc": 1}), 3)
        self.assertEqual((self.rec["exit"], self.rec["verdict"], self.rec["reader_rc"]), (3, "NOT PASS", 1))

    def test_odd_reader_returns_are_exit_2(self):
        for plan in ({"rc": 2}, {"rc": "bool"}, {"raise": True}, {"no_report": True}):
            with self.subTest(plan=plan):
                unlock(self.vdir)
                if self.out.exists():
                    for f in self.out.iterdir():
                        f.unlink()
                    self.out.rmdir()
                self.assertEqual(self.go(plan), 2, f"{plan}: {self.se}")
                self.assertEqual(self.rec["exit"], 2)

    def test_a_reader_write_to_the_earlier_manifest_is_blocked(self):
        self.assertEqual(self.go({"write": str(self.manifest)}), 4)
        self.assertTrue(any("class-manifest.tsv" in b for b in self.rec["blocked"]), self.rec["blocked"])

    def test_ctypes_after_the_reader_is_loaded_is_blocked(self):
        self.assertEqual(self.go({"ctypes": True}), 4, self.se)
        self.assertTrue(any(b.startswith("ctypes.dlopen") for b in self.rec["blocked"]), self.rec["blocked"])

    def test_a_planted_guard_json_makes_the_exit_2(self):
        self.assertEqual(self.go({"write": str(self.out / "guard.json")}), 2, self.so + self.se)
        self.assertIn("guard.json not written", self.se)

    def test_a_reader_write_to_a_product_is_blocked(self):
        self.assertEqual(self.go({"write": str(self.product)}), 4)
        self.assertEqual(self.product.read_bytes(), b"PRODUCT")

    def test_an_out_of_process_change_to_the_earlier_manifest_is_a_census_stop(self):
        def touch():
            deadline = time.time() + 30
            while not (self.out / "reader-sleeping").exists() and time.time() < deadline:
                time.sleep(0.05)
            m = stat.S_IMODE(os.lstat(self.manifest).st_mode)
            os.chmod(self.manifest, m | 0o200)       # ctime moves; the mode is put back as locked
            os.chmod(self.manifest, m)
        self.assertEqual(self.go({"sleep": 2}, during=touch), 5, self.se)
        self.assertFalse(self.rec["census_unchanged"])
        self.assertTrue(any("class-manifest.tsv" in row for row in self.rec["census_changed_rows"]))


class RealReader(unittest.TestCase):
    """The REAL second_reader.py and H2 definition, unmodified, under the guard on a fixture production PW whose two
    (A) members are written by the second reader's own test helper (test_second_reader.Member). It passes on clean
    members, and a member whose product was changed after the manifest was written fails (exit 3)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(PKG.parent / "second-reader-20261211"))
        import test_second_reader as tsr               # noqa: E402 - the reader's own fixture writer
        cls.tsr = tsr
        cls.repo_def = tsr.DEFINITION

    def setUp(self):
        tsr = self.tsr
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        ens = self.t.joinpath("repo", *REL_ENS)
        (ens / "verify-arrays-20261211").mkdir(parents=True)
        (ens / "second-reader-20261211").mkdir()
        self.guard = ens / "verify-arrays-20261211" / "verify_guard.py"
        self.guard.write_bytes(GUARD.read_bytes())
        (ens / "second-reader-20261211" / "second_reader.py").write_bytes(
            (PKG.parent / "second-reader-20261211" / "second_reader.py").read_bytes())
        d = self.t / "repo" / "nd-unfolding" / "pv-ladder" / "readouts" / "h2_definition.json"
        d.parent.mkdir(parents=True)
        d.write_bytes(self.repo_def.read_bytes())
        self.pw = self.t / f"ensemble-arraysa-{CLS}-20261211T033148Z"
        a = self.pw / "main" / "task-0" / "S1_A_0" / "product"
        b = self.pw / "main" / "task-0" / "S1_B_0" / "product"
        a.mkdir(parents=True)
        b.mkdir(parents=True)
        ma = tsr.Member(a, n=6_000)
        mb = tsr.Member(b, n=6_000, xseed=99)
        (self.pw / "first" / "table").mkdir(parents=True)
        self.table = self.pw / "first" / "table" / "of_inputs_5d.table.npz"
        os.rename(ma.paths["table"], self.table)       # the table's content sha is unchanged by the move
        ma.paths["table"] = self.table
        mb.column_meta["table_sha256"] = sha(self.table)
        mb.paths["table"].unlink()
        mb.paths["table"] = self.table
        mb.write()
        self.mb = mb
        self.old = self.pw / OLD
        (self.old / "out").mkdir(parents=True)
        self.manifest = self.old / "out" / "class-manifest.tsv"
        tsr.write_manifest(self.manifest, [ma.manifest_row("m-a", self.pw), mb.manifest_row("m-b", self.pw)])
        lock_tree(self.pw, self.old)
        os.chmod(self.pw, 0o755)
        self.vdir = self.pw / NEW
        self.vdir.mkdir(mode=0o700)
        os.chmod(self.pw, 0o555)
        self.out = self.vdir / "out"

    def tearDown(self):
        unlock(self.t)
        self.tmp.cleanup()

    def go(self):
        env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp")}
        argv = ["--pw", str(self.pw), "--class", CLS, "--vdir", str(self.vdir), "--mode", "second-reader",
                "--manifest", str(self.manifest), "--expect-manifest-sha256", sha(self.manifest),
                "--table", str(self.table), "--expect-table-sha256", sha(self.table)]
        p = subprocess.run([PY, "-I", "-B", str(self.guard)] + argv, capture_output=True, text=True, env=env,
                           cwd=str(self.t), timeout=300)
        gj = self.out / "guard.json"
        return p, (json.loads(gj.read_text()) if gj.is_file() else None)

    def test_the_real_reader_passes_confined_and_changes_nothing(self):
        p, rec = self.go()
        self.assertEqual(p.returncode, 0, f"{p.stdout}\n{p.stderr}")
        self.assertEqual((rec["verdict"], rec["blocked"], rec["census_unchanged"], rec["reader_rc"]),
                         ("PASS", [], True, 0))
        sr = json.loads((self.out / "second-reader.json").read_text())
        self.assertEqual(sorted(sr["members"]), ["m-a", "m-b"])
        self.assertEqual(len(sr["tables"]), 1)
        self.assertEqual(sr["tables"][0]["sha256"], sha(self.table))
        self.assertIn("second reader: PASS 2 of 2 members", p.stdout)

    def test_a_product_changed_after_the_manifest_fails_the_member(self):
        unlock(self.mb.paths["product"].parent)
        self.mb.product["xsec_flat"] = self.mb.product["xsec_flat"] * 1.001
        self.mb.write()                                # the product's bytes no longer match the manifest's sha
        lock_tree(self.mb.paths["product"].parent, None)
        p, rec = self.go()
        self.assertEqual(p.returncode, 3, f"{p.stdout}\n{p.stderr}")
        self.assertEqual((rec["verdict"], rec["reader_rc"], rec["blocked"]), ("NOT PASS", 1, []))


if __name__ == "__main__":
    unittest.main()
