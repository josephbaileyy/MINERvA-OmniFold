"""task_tar.py on made-up members: what goes in, what is removed, and that nothing goes when anything is wrong.
    python3 -B tests/test_task_tar.py"""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import task_tar as T  # noqa: E402

A, B = "cal_X_s1", "cal_X_s2"
OTHER = "cal_X_s10"                                   # another task's member: its name starts with A's


def rerun(m, npz, ref="r" * 64, **row):
    """The wrapper's record of one passing product (ens_s5p_nullexp.rerun_check_dir), with row's fields changed."""
    row = {"product": f"{m}.npz", "pass": True, "saved_sha256": ref, "remade_sha256": hashlib.sha256(npz).hexdigest()} | row
    return {"schema": "ensemble-rerun/1", "pass": True, "n_checked": 1, "rows": [row]}


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.pw = Path(t.name).resolve() / "pw"
        for d in ("logs", "status"):
            (self.pw / d).mkdir(parents=True)
        for m in (A, B, OTHER):
            self.member(m)
        (self.pw / "census.json").write_text("{}")
        self.before = self.tree()

    def member(self, m):
        s, o = f"RUN-s5p_nullexp-77-{sum(map(ord, m))}", f"out-gpu-{m}"
        (self.pw / o / "ensemble-union").mkdir(parents=True)
        npz = os.urandom(3000)
        body = {f"{o}/{m}.npz": npz, f"{o}/{s}.done": b"{}", f"{o}/{s}.SHA256SUMS": b"x\n", f"{o}/ensemble-union/{s}.json": b"{}",
                f"{o}/ensemble-union/{m}.union.npz": os.urandom(5000), f"manifest-gpu-{m}.tsv": b"m\n", f"logs/member-gpu-{m}.log": b"",
                f"rerun-gpu-{m}.json": json.dumps(rerun(m, npz)).encode(),
                f"status/member-gpu-{m}.rc": b"rc=0 end=2026-12-22T17:00:00Z\n"}
        for p, b in body.items():
            (self.pw / p).write_bytes(b)

    def tree(self):
        return {str(p.relative_to(self.pw)): (p.read_bytes() if p.is_file() and not p.is_symlink() else "dir") for p in self.pw.rglob("*")}

    def run_pack(self, *members, task="007"):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = T.main(["pack", "--pw", str(self.pw), "--task", task, *(members or (A, B))])
        return rc, out.getvalue()

    def refused(self, why, *members, before=None, **kw):
        """rc 3, the reason, no tar under its final name, and every loose file as it was."""
        before = before or self.tree()
        rc, log = self.run_pack(*members, **kw)
        self.assertEqual(rc, 3, log)
        self.assertIn(why, log)
        now = self.tree()
        self.assertEqual({p: b for p, b in now.items() if not p.startswith("tars")}, {p: b for p, b in before.items() if not p.startswith("tars")})
        self.assertFalse([p for p in set(now) - set(before) if p.startswith("tars/task-007.tar")])


class Good(Case):
    def test_the_tar_holds_every_byte_and_only_the_listed_files_go(self):
        rc, log = self.run_pack()
        self.assertEqual(rc, 0, log)
        now = self.tree()
        mine = {p for p, b in self.before.items() if b != "dir" and any(f"-{m}/" in p or f"-{m}." in p for m in (A, B))}
        self.assertEqual(len(mine), 18)
        got = T.check(f"{self.pw}/tars/task-007.tar", f"{self.pw}/tars/task-007.list")
        self.assertEqual(got, {p: self.before[p] for p in mine})
        folders = {f"out-gpu-{m}{x}" for m in (A, B) for x in ("", "/ensemble-union")}
        self.assertEqual({p: b for p, b in now.items() if not p.startswith("tars")}, {p: b for p, b in self.before.items() if p not in mine | folders})
        self.assertEqual({p for p in now if p.startswith("tars")}, {"tars", "tars/task-007.tar", "tars/task-007.list"})

    def test_two_tasks_share_the_folder_and_a_second_run_refuses(self):
        self.assertEqual(self.run_pack()[0], 0)
        self.assertEqual(self.run_pack(OTHER, task="008")[0], 0)
        self.assertEqual(sorted(p.name for p in (self.pw / "tars").iterdir()), ["task-007.list", "task-007.tar", "task-008.list", "task-008.tar"])
        self.assertEqual(self.run_pack()[0], 3)

    def test_the_order(self):
        seen = []

        def spy(name, real, key):
            def f(*a, **k):
                seen.append((name, key(*a)))
                return real(*a, **k)
            return f
        base = lambda p, *a: os.path.basename(str(p))  # noqa: E731
        with mock.patch.object(T, "write_new", spy("write", T.write_new, base)), mock.patch.object(T, "sync_dir", spy("sync", T.sync_dir, base)), \
                mock.patch.object(T, "check", spy("check", T.check, base)), mock.patch.object(T.os, "rename", spy("rename", os.rename, lambda a, b: base(b))), \
                mock.patch.object(T.os, "unlink", spy("unlink", os.unlink, base)), mock.patch.object(T.os, "rmdir", spy("rmdir", os.rmdir, base)):
            self.assertEqual(self.run_pack()[0], 0)
        self.assertEqual(seen[:7], [("write", ".task-007.tar.tmp"), ("write", ".task-007.list.tmp"), ("sync", "tars"), ("check", ".task-007.tar.tmp"),
                                    ("rename", "task-007.list"), ("rename", "task-007.tar"), ("sync", "tars")])
        self.assertEqual([k for k, _ in seen[7:]], ["unlink"] * 18 + ["rmdir"] * 4)

    def test_every_write_is_synced(self):
        n, real = [], os.fsync
        with mock.patch.object(T.os, "fsync", lambda fd: (n.append(fd), real(fd))):
            self.assertEqual(self.run_pack()[0], 0)
        self.assertEqual(len(n), 4)                   # tar, list, the folder before the check and after the renames


class Nothing(Case):
    def test_a_member_that_did_not_pass(self):
        st, rr = self.pw / f"status/member-gpu-{B}.rc", self.pw / f"rerun-gpu-{B}.json"
        good = st.read_bytes(), rr.read_bytes()
        for body in (b"rc=1 end=2026-12-22T17:00:00Z\n", b"", b"rc=0", b"rc=01 end=2026-12-22T17:00:00Z\n"):
            st.write_bytes(body)
            self.refused("status is not rc=0")
        st.unlink()
        self.refused("is missing")
        st.write_bytes(good[0])
        for body in ({"schema": "ensemble-rerun/1", "pass": False, "n_checked": 1}, {"schema": "ensemble-rerun/1", "pass": True, "n_checked": 0},
                     {"schema": "ensemble-rerun/1", "pass": True, "n_checked": True}, {"schema": "other/1", "pass": True, "n_checked": 1}, []):
            rr.write_text(json.dumps(body))
            self.refused("rerun-check is not a pass")
        rr.write_text("{")
        self.refused("rerun-check is not a pass")
        npz = (self.pw / f"out-gpu-{B}/{B}.npz").read_bytes()
        good = rerun(B, npz)
        for body in ({k: v for k, v in good.items() if k != "rows"}, good | {"rows": []}, good | {"rows": good["rows"] * 2}, good | {"rows": ["x"]}, rerun(B, npz, **{"pass": False})):
            rr.write_text(json.dumps(body))
            self.refused("has not one passing row")
        for body in (rerun(B, npz, product=f"{A}.npz"), rerun(B, npz + b"x"), rerun(B, npz, remade_sha256=None), rerun(A, (self.pw / f"out-gpu-{A}/{A}.npz").read_bytes())):
            rr.write_text(json.dumps(body))
            self.refused("is of another product")
        rr.write_text(json.dumps(good))
        (self.pw / f"out-gpu-{B}/{B}.npz").write_bytes(b"")
        self.refused("is of another product")

    def test_an_unexpected_or_missing_file(self):
        o = self.pw / f"out-gpu-{B}"
        for p in (o / "extra.txt", o / "ensemble-union/extra.txt"):
            p.write_text("x")
            self.refused("holds other names")
            p.unlink()
        (o / "RUN-s5p_nullexp-78-1.done").write_text("{}")
        self.refused("not exactly one")
        (o / "RUN-s5p_nullexp-78-1.done").unlink()
        (o / f"{B}.npz").unlink()
        self.refused("holds other names")
        self.refused("is not a plain folder", A, "cal_X_s3")

    def test_links(self):
        npz, log = self.pw / f"out-gpu-{B}/{B}.npz", self.pw / f"logs/member-gpu-{B}.log"
        os.link(npz, self.pw / "second-name")
        self.refused("one link")
        (self.pw / "second-name").unlink()
        log.unlink()
        log.symlink_to(self.pw / "census.json")
        self.refused("one link")
        log.unlink()
        log.write_bytes(b"")
        real = self.pw / f"out-gpu-{B}"
        real.rename(self.pw / "moved")
        real.symlink_to(self.pw / "moved")
        self.refused("not a plain folder")

    def test_names_and_usage(self):
        for bad in (("../x",), ("a/b",), (A, A), ("*",), ("-rf",), tuple(f"m{i}" for i in range(17))):
            self.refused("distinct plain member names", *bad)
        self.refused("three digits", task="7")
        with contextlib.redirect_stdout(io.StringIO()):
            for a in ([], ["pack"], ["pack", "--pw", str(self.pw), "--task", "007"], ["check", "x"], ["remove", "--pw", "x", "--task", "007", A]):
                self.assertEqual(T.main(a), 2)
            self.assertEqual(T.main(["pack", "--pw", str(self.pw) + "/../pw", "--task", "007", A]), 3)
        self.assertEqual(self.tree(), self.before)

    def test_an_existing_tar_list_or_temporary_file(self):
        (self.pw / "tars").mkdir()
        for n in ("task-007.tar", "task-007.list", ".task-007.tar.tmp", ".task-007.list.tmp"):
            p = self.pw / "tars" / n
            p.write_text("old")
            self.refused("exists already", before=self.tree())
            self.assertEqual(p.read_text(), "old")
            p.unlink()

    def test_a_tar_that_reads_back_wrong(self):
        real = T.write_new
        for flip in (600, -1):                        # inside the first file, and in the padding at the end
            def bad(path, data, flip=flip):
                if path.endswith(".tar.tmp"):
                    data = bytearray(data)
                    data[flip] ^= 1
                real(path, bytes(data))
            with self.subTest(flip), mock.patch.object(T, "write_new", bad):
                self.refused("is not the tar its list names")
            for p in (self.pw / "tars").iterdir():
                p.unlink()

    def test_a_loose_file_that_changes_after_it_was_read(self):
        real, f = T.sync_dir, self.pw / f"out-gpu-{A}/{A}.npz"

        def touch(path):
            real(path)
            os.utime(f, ns=(1, 1))
        with mock.patch.object(T, "sync_dir", touch):
            self.refused("changed since it was read")

    def test_a_file_that_appears_after_the_first_look(self):
        real, f, before = T.sync_dir, self.pw / f"out-gpu-{A}/late.txt", self.tree()

        def add(path):
            real(path)
            f.write_text("x")
        with mock.patch.object(T, "sync_dir", add):
            rc, log = self.run_pack()
        self.assertEqual(rc, 3)
        self.assertIn("holds other names", log)
        self.assertEqual({p for p in before if p not in self.tree()}, set())

    def test_a_full_disk(self):
        with mock.patch.object(T.os, "fsync", side_effect=OSError(28, "No space left on device")):
            self.refused("No space left")


    def test_a_file_that_changes_while_it_is_read(self):
        f, real = self.pw / f"logs/member-gpu-{B}.log", os.fdopen

        def grow(fd, *a, **k):
            if os.readlink(f"/proc/self/fd/{fd}") == str(f):
                with f.open("a") as fh:
                    fh.write("late line")
            return real(fd, *a, **k)
        with mock.patch.object(T.os, "fdopen", grow):
            rc, log = self.run_pack()
        self.assertEqual(rc, 3)
        self.assertIn("changed while it was read", log)
        self.assertEqual(set(self.tree()), set(self.before))

    def test_another_writers_record_and_a_status_with_more_lines(self):
        o = self.pw / f"out-gpu-{B}"
        done = next(o.glob("*.done"))
        for p in (done, done.with_suffix(".SHA256SUMS"), o / "ensemble-union" / (done.stem + ".json")):
            p.rename(p.with_name(p.name.replace("s5p_nullexp", "s5n_pseudo")))
        self.refused("not exactly one RUN-s5p_nullexp")
        (self.pw / f"status/member-gpu-{A}.rc").write_bytes(b"rc=0 end=2026-12-22T17:00:00Z\nrc=1 end=2026-12-22T17:00:01Z\n")
        self.refused("status is not rc=0", A)

    def test_a_final_name_that_appears_during_the_run(self):
        for n in ("task-007.tar", "task-007.list"):
            real, p = T.sync_dir, self.pw / "tars" / n

            def make(path, real=real, p=p):
                real(path)
                p.write_text("old")
            with self.subTest(n), mock.patch.object(T, "sync_dir", make):
                rc, log = self.run_pack()
                self.assertEqual((rc, p.read_text()), (3, "old"), log)
                self.assertIn("appeared during the run", log)
                self.assertEqual({q: b for q, b in self.tree().items() if not q.startswith("tars")}, self.before)
                self.assertEqual({q.name for q in p.parent.iterdir()}, {n, ".task-007.tar.tmp", ".task-007.list.tmp"})
            for q in p.parent.iterdir():
                q.unlink()

    def test_write_new_never_overwrites(self):
        p = self.pw / "census.json"
        with self.assertRaises(FileExistsError):
            T.write_new(str(p), b"new")
        self.assertEqual(p.read_text(), "{}")


class Partly(Case):
    def test_a_file_added_during_the_removal_keeps_its_folder(self):
        real, late = os.unlink, self.pw / f"out-gpu-{A}/late.txt"

        def add(p, *a, **k):
            late.write_text("x")
            real(p, *a, **k)
        with mock.patch.object(T.os, "unlink", add):
            rc, log = self.run_pack(A)
        self.assertEqual((rc, late.read_text()), (4, "x"), log)
        self.assertIn(f"out-gpu-{A}/: ", log)

    def test_a_file_that_cannot_be_removed_is_reported_and_the_tar_stands(self):
        real = os.unlink

        def stuck(p, *a, **k):
            if str(p).endswith(f"{A}.npz"):
                raise OSError(16, "Device or resource busy")
            real(p, *a, **k)
        with mock.patch.object(T.os, "unlink", stuck):
            rc, log = self.run_pack()
        self.assertEqual(rc, 4, log)
        self.assertIn(f"out-gpu-{A}/{A}.npz: Device or resource busy", log)
        self.assertEqual(len(T.check(f"{self.pw}/tars/task-007.tar", f"{self.pw}/tars/task-007.list")), 18)
        self.assertTrue((self.pw / f"out-gpu-{A}/{A}.npz").is_file())


class Reader(Case):
    def test_check_refuses_a_changed_pair(self):
        self.assertEqual(self.run_pack()[0], 0)
        tar, lst = self.pw / "tars/task-007.tar", self.pw / "tars/task-007.list"
        text, raw = lst.read_bytes(), tar.read_bytes()
        for p in (tar, lst):
            p.chmod(0o640)
        lines = text.split(b"\n")
        head = lines[0].replace(b"files=18", b"files=17")
        import hashlib
        other = T.make_tar({"a": b"1"})
        cases = {"a row less": b"\n".join([head] + lines[2:]), "a row twice": b"\n".join([lines[0]] + lines[1:2] + lines[1:]),
                 "count": b"\n".join([head] + lines[1:]), "no header": b"\n".join(lines[1:]), "empty": b"",
                 "a digest": text.replace(lines[1][:8], b"00000000"), "up": text.replace(b"\tout-gpu", b"\t../out-gpu", 1)}
        for k, t in cases.items():
            with self.subTest(k):
                lst.write_bytes(t)
                with contextlib.redirect_stdout(io.StringIO()) as o:
                    self.assertEqual(T.main(["check", str(tar), str(lst)]), 3, k)
                self.assertIn("REFUSED", o.getvalue())
        lst.write_bytes(f"# {T.SCHEMA} tar_sha256={hashlib.sha256(other).hexdigest()} tar_bytes={len(other)} files=1\n{hashlib.sha256(b'2').hexdigest()}\t1\ta\n".encode())
        tar.write_bytes(other)
        with self.assertRaisesRegex(T.Refused, "not the listed ones"):
            T.check(str(tar), str(lst))
        import tarfile
        one = hashlib.sha256(b"1").hexdigest()
        for kind, rows in (("twice", ["a"]), ("link", ["a", "b"])):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w") as t:
                for name in ("a", "a" if kind == "twice" else "b"):
                    i = tarfile.TarInfo(name)
                    if name == "b":
                        i.type, i.linkname = tarfile.LNKTYPE, "a"
                        t.addfile(i)
                    else:
                        i.size = 1
                        t.addfile(i, io.BytesIO(b"1"))
            b = buf.getvalue()
            tar.write_bytes(b)
            lst.write_bytes((f"# {T.SCHEMA} tar_sha256={hashlib.sha256(b).hexdigest()} tar_bytes={len(b)} files={len(rows)}\n"
                             + "".join(f"{one}\t1\t{r}\n" for r in rows)).encode())
            with self.subTest(kind), self.assertRaisesRegex(T.Refused, "not a plain file, or is there twice"):
                T.check(str(tar), str(lst))
        for path in ("../a", "a/../b", "/a"):
            with self.assertRaisesRegex(T.Refused, "bad row"):
                T.parse_list(f"# {T.SCHEMA} tar_sha256={one} tar_bytes=1 files=1\n{one}\t1\t{path}\n".encode())
        tar.write_bytes(raw)
        lst.write_bytes(text)
        self.assertEqual(len(T.check(str(tar), str(lst))), 18)


if __name__ == "__main__":
    unittest.main()
