#!/usr/bin/env python3
"""open_tars.py on made-up tars, and the F0 class verifier's own reader on what it writes: python3 -I tests/test_open_tars.py

Each test runs on 5 tasks of 2 to 4 members: tasks() is replaced by a short list, and nothing else of the gates is."""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import open_tars as O  # noqa: E402
import rows56_fixture as X  # noqa: E402

G, T, sha = X.G, O.T, X.sha
A, B = (f"eav139-f0r56-submit-202612{d}T000000Z" for d in (30, 31))
with tempfile.TemporaryDirectory() as _d:
    TABLE = G.load(_d, X.tables(_d))
FULL = G.tasks(TABLE)
SHORT = [FULL[0][:4], FULL[1][:3], FULL[2][:2], FULL[449][:4], FULL[520][:3]]


def rerun(m, npz, **row):
    row = {"product": f"{m}.npz", "pass": True, "saved_sha256": TABLE["by_name"][m]["reference"]["sha256"], "remade_sha256": sha(npz)} | row
    return json.dumps({"schema": "ensemble-rerun/1", "pass": True, "n_checked": 1, "rows": [row]}).encode()


def make_member(pw, m):
    s, o, npz = f"RUN-s5p_nullexp-77-{sha(m)[:8]}", f"out-gpu-{m}", os.urandom(300)
    (pw / o / "ensemble-union").mkdir(parents=True)
    for p, b in {f"{o}/{m}.npz": npz, f"{o}/{s}.done": b"{}", f"{o}/{s}.SHA256SUMS": b"x\n", f"{o}/ensemble-union/{s}.json": b"{}",
                 f"{o}/ensemble-union/{m}.union.npz": os.urandom(500), f"manifest-gpu-{m}.tsv": b"m\n", f"logs/member-gpu-{m}.log": m.encode(),
                 f"rerun-gpu-{m}.json": rerun(m, npz),
                 f"status/member-gpu-{m}.rc": b"rc=0 end=2026-12-30T17:00:00Z\n"}.items():
        (pw / p).write_bytes(b)


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name).resolve()
        self.made = {}
        p = mock.patch.object(G, "tasks", lambda table: SHORT)
        p.start()
        self.addCleanup(p.stop)
        for pw in (A, B):
            for x in ("logs", "status"):
                (self.d / pw / x).mkdir(parents=True)
        self.pack(A, 0, 1, 2)
        self.pack(B, 3, 4)
        self.runs = [self.run_of(A), self.run_of(B)]

    def pack(self, pw, *tasks, members=None):
        pw = self.d / pw
        for k in tasks:
            ms = members or SHORT[k]
            for m in ms:
                make_member(pw, m)
            self.made |= {str(p.relative_to(pw)): p.read_bytes() for p in pw.rglob("*") if p.is_file() and any(m in str(p) for m in ms)}
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(T.main(["pack", "--pw", str(pw), "--task", f"{k:03d}", *ms]), 0)

    def run_of(self, pw, edit=lambda t: t):
        """[PW, fetch, sha256], the fetch as fetch_rows56.sh ends it."""
        p = self.d / pw
        rows = "".join(f"{sha(f.read_bytes())}\t{f.stat().st_size}\t{f.relative_to(p)}\n" for f in sorted(p.rglob("*")) if f.is_file())
        text = edit(f"host=login01 start=x PW={p}\njob 1 x\n== MANIFEST of an earlier kind\n== MANIFEST (every file)\n{rows}end=2026-12-31T00:00:00Z rc=0\n")
        f = self.d / f"{pw}.fetch"
        f.write_text(text)
        return [str(p), str(f), sha(text)]

    def refused(self, why, runs=None):
        out = self.d / f"out{len(list(self.d.iterdir()))}"
        with self.assertRaisesRegex(T.Refused, why):
            O.open_all(TABLE, runs or self.runs, str(out))

    def retar(self, pw, k, edit):
        """Task k's tar and list made again from edited files, with a fetch to match: only the rules on content can refuse."""
        t, li = (self.d / pw / f"tars/task-{k:03d}.{x}" for x in ("tar", "list"))
        files = T.check(str(t), str(li))
        edit(files)
        t.unlink()
        li.unlink()
        raw = T.make_tar(files)
        t.write_bytes(raw)
        li.write_text(f"# {T.SCHEMA} tar_sha256={sha(raw)} tar_bytes={len(raw)} files={len(files)}\n" + "".join(f"{sha(b)}\t{len(b)}\t{p}\n" for p, b in files.items()))
        self.runs = [self.run_of(A), self.run_of(B)]

    def test_every_byte_comes_back(self):
        before = {str(p): p.read_bytes() for p in self.d.rglob("*") if p.is_file()}
        r = O.open_all(TABLE, self.runs, str(self.d / "out"))
        got = {str(p.relative_to(self.d / "out")): p.read_bytes() for p in (self.d / "out").rglob("*") if p.is_file()}
        self.assertEqual(got, self.made)
        self.assertEqual((r["tasks"], r["members"], r["files"], r["bytes"]), (5, 16, 144, sum(map(len, got.values()))))
        self.assertEqual(r["files_sha256"], sha("".join(sorted(f"{sha(b)}\t{len(b)}\t{p}\n" for p, b in got.items()))))
        self.assertEqual(r["runs"], [{"pw": A, "fetch_sha256": self.runs[0][2]}, {"pw": B, "fetch_sha256": self.runs[1][2]}])
        self.assertEqual({p: b for p, b in before.items()}, {str(p): p.read_bytes() for p in self.d.rglob("*") if p.is_file() and "/out/" not in str(p)})

    def test_the_class_verifiers_own_reader_takes_the_result(self):
        s = importlib.util.spec_from_file_location("verify_f0_class", X.PKG.parent / "f0-class-verify-20261219/verify_f0_class.py")
        V = importlib.util.module_from_spec(s)
        s.loader.exec_module(V)
        out = self.d / "out"
        O.open_all(TABLE, self.runs, str(out))
        for m in (SHORT[0][0], SHORT[4][2]):
            row = V.member_row(out, m, "r" * 64)
            self.assertEqual(row["product_sha256"], sha(self.made[f"out-gpu-{m}/{m}.npz"]))
            self.assertEqual(row["side_sha256"], sha(self.made[f"out-gpu-{m}/ensemble-union/{m}.union.npz"]))
            self.assertEqual(row["rerun_sha256"], sha(self.made[f"rerun-gpu-{m}.json"]))

    def test_the_fetch(self):
        a, b = self.runs
        self.refused("is not the fetch at", [a, [*b[:2], "0" * 64]])
        self.refused("not one of", [a, [b[0], a[1], a[2]]])
        for old, new, why in (("rc=0\n", "rc=3\n", "did not end"), ("== MANIFEST ", "== MANIFES ", "no MANIFEST"), ("\ttars/task-003.tar", "\ttars/task-3.tar", "not a tar or list"),
                              ("\ttars/task-003.list\n", "\tlogs/x\n", "without its list"), ("\ttars/task-004.tar\n", "\ttars/task-003.tar\n", "twice"),
                              ("end=2026", "FETCH-ERROR x\nend=2026", "another form")):
            self.assertIn(old, Path(b[1]).read_text())
            self.refused(why, [a, self.run_of(B, lambda t: t.replace(old, new))])
        row = sha((self.d / B / "tars/task-003.tar").read_bytes())
        self.refused("with its sha256", [a, self.run_of(B, lambda t: t.replace(row, "size-only"))])

    def test_the_tasks(self):
        self.refused("3 tasks have a tar", self.runs[:1])
        self.refused("in two runs", [*self.runs, self.runs[1]])
        (self.d / B / "tars/task-009.tar").write_text("x")
        self.refused("does not hold what its MANIFEST")
        (self.d / B / "tars/task-009.tar").rename(self.d / B / "tars/.task-009.tar.tmp")     # left by a tar step that failed: not used
        self.runs[1] = self.run_of(B)
        self.assertEqual(O.open_all(TABLE, self.runs, str(self.d / "out"))["tasks"], 5)
        (self.d / "empty").mkdir()
        for x in ("out", "empty"):
            with self.assertRaises(FileExistsError):
                O.open_all(TABLE, self.runs, str(self.d / x))
        link = self.d / B.replace("31T", "29T")
        link.symlink_to(self.d / B)
        self.refused("by its plain path", [self.runs[0], self.run_of(link.name)])

    def test_a_tar_or_list_that_changed_after_the_fetch(self):
        for x in ("tar", "list"):
            p = self.d / A / f"tars/task-001.{x}"
            old = p.read_bytes()
            p.unlink()
            p.write_bytes(old[:-1] + bytes([old[-1] ^ 1]))
            self.refused("not the file that was fetched")
            p.unlink()
            p.write_bytes(old)
        O.open_all(TABLE, self.runs, str(self.d / "out"))

    def test_the_members_of_a_task(self):
        m, other = SHORT[1][0], FULL[1][3]
        npz = f"out-gpu-{m}/{m}.npz"
        self.retar(A, 1, lambda f: f.pop(npz))
        self.refused("holds other names")
        self.retar(A, 1, lambda f: f.update({npz: b"x", f"out-gpu-{other}/{other}.npz": b"x"}))
        self.refused("no file of its members")
        self.retar(A, 1, lambda f: (f.pop(f"out-gpu-{other}/{other}.npz"), f.update({f"logs/member-gpu-{other}.log": b"x"})))
        self.refused("nine each")
        self.retar(A, 1, lambda f: (f.pop(f"logs/member-gpu-{other}.log"), f.update({f"rerun-gpu-{m}.json": b'{"schema": "ensemble-rerun/1", "pass": false, "n_checked": 1}'})))
        self.refused("rerun-check is not a pass")

    def test_the_rerun_check_is_of_this_product_and_this_reference(self):
        m, other = SHORT[1][:2]
        npz, rec = f"out-gpu-{m}/{m}.npz", f"rerun-gpu-{m}.json"
        b = self.made[npz]
        for new, why in (({npz: b[:-1] + bytes([b[-1] ^ 1])}, "another product"), ({npz: b""}, "another product"), ({rec: self.made[f"rerun-gpu-{other}.json"]}, "another product"),
                         ({rec: rerun(m, b, saved_sha256=TABLE["by_name"][other]["reference"]["sha256"])}, "another reference"), ({rec: rerun(m, b, saved_sha256=None)}, "another reference")):
            self.retar(A, 1, lambda f: f.update({npz: b, rec: self.made[rec]} | new))
            self.refused(why)
        self.retar(A, 1, lambda f: f.update({npz: b, rec: self.made[rec]}))
        O.open_all(TABLE, self.runs, str(self.d / "out"))

    def test_never_on_pscratch(self):
        for out in ("/pscratch/sd/j/x", "/tmp/../pscratch/x"):
            with self.assertRaisesRegex(T.Refused, "is on pscratch"):
                O.open_all(TABLE, self.runs, out)

    def test_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            args = ["--tables", d, "--expect-sums-sha256", X.tables(d), "--out", str(self.d / "out")]
            for a in self.runs:
                args += ["--run", *a]
            o, e = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
                self.assertEqual(O.main(args), 0)
                self.assertEqual(O.main(args), 2)
            self.assertEqual(json.loads(o.getvalue())["opened"], "OK")
            self.assertIn("REFUSED", e.getvalue())


class Sizes(unittest.TestCase):
    def test_the_real_list_has_521_tasks(self):
        self.assertEqual((len(FULL), sum(map(len, FULL))), (521, 8323))


if __name__ == "__main__":
    unittest.main()
