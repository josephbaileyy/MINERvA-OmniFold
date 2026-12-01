"""Tests of the pscratch removal: the list builder, the job, the log checker and the driver.

The job's inputs are made the way production makes them: a fake scratch tree and its CFS copy, the bound manifest job
(../pscratch-manifest) run over them, its out/ turned into the list by build_removal_list.py. The driver runs under
/bin/bash against a fake NERSC (fake ssh, sacct, squeue, sbatch, ssh-keygen; the job runs synchronously).
usage: OMP_NUM_THREADS=1 python3 -I -B test_ibucovf_remove.py Builder Job Check Driver
"""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
MANIFEST = HERE.parent / "pscratch-manifest"
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(MANIFEST))
import build_removal_list as bld  # noqa: E402
import ibucovf_remove_check as chk  # noqa: E402
import ibucovf_remove_job as job  # noqa: E402
import ibucovf_manifest_job as mjob  # noqa: E402
import test_ibucovf_manifest as mt  # noqa: E402  (its build(): the fake trees with the PET preservation's manifests)

PKG = ("ibucovf_remove_job.py", "ibucovf_remove_check.py", "build_removal_list.py", "ibucovf_remove.template.sh",
       "make_driver.py")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def many(n, prefix="d"):
    """n small files spread over a few directories (for the 1 % stop)."""
    return {"%s%d/f%03d.bin" % (prefix, i % 4, i): ("file %d\n" % i).encode() for i in range(n)}


ITEMS = {"pet-a": {"x/one.bin": b"1" * 5000, "two.txt": b"two\n", "x/y/three": b"",
                   "lnk": ("link", "x/one.bin"), "abs": ("link", "/elsewhere/none")},
         "pet-b": {"only.dat": b"\x00\x01" * 100}}


class Base(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(os.path.realpath(self.td.name))
        self.p = mock.patch.object(os, "O_NOATIME", 0, create=True)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.td.cleanup()

    def manifest(self, items, sums=None):
        """Run the bound manifest job over fake trees; returns (src, cfs, manifest config path, out/)."""
        src, cfs, cfg = mt.build(self.root, items)
        if sums:
            mt.build_sums(self.root, cfg, *sums)
        cp = self.root / "manifest-config.json"
        cp.write_text(json.dumps(cfg))
        out = self.root / "mout"
        out.mkdir()
        with mock.patch("sys.stdout"):
            rc = mjob.main([str(cp), str(out)])
        self.assertEqual(rc, 0)
        return src, cfs, cp, out

    def prepare(self, items, sums=None):
        """The manifest, then the list: returns (src, cfs, config path, list path, summary path)."""
        src, cfs, cp, out = self.manifest(items, sums)
        dest = self.root / "removal"
        dest.mkdir()
        with mock.patch("sys.stdout"):
            rc = bld.main([str(out), str(cp), sha((out / "SHA256SUMS").read_bytes()), str(dest)])
        self.assertEqual(rc, 0)
        return src, cfs, dest / "removal-config.json", dest / "removal-list.tsv", out / "summary.json"

    def remove(self, cfg, lst, summ, name="rout"):
        out = self.root / name
        out.mkdir()
        with mock.patch("sys.stdout") as so:
            rc = job.main([str(cfg), str(lst), str(summ), str(out)])
        return rc, out, "".join(str(c.args[0]) for c in so.write.call_args_list if c.args)

    def log(self, out):
        return [ln.split("\t") for ln in (out / "removal.log").read_text().splitlines()]

    def tree(self, top):
        """{rel: bytes or ('link', target)} of everything below top (lstat; links not followed)."""
        res = {}
        for dp, dn, fn in os.walk(top):
            for n in dn + fn:
                p = Path(dp) / n
                r = str(p.relative_to(top))
                res[r] = ("link", os.readlink(p)) if p.is_symlink() else (None if p.is_dir() else p.read_bytes())
        return res


# ---------------------------------------------------------------- the builder


class Builder(Base):
    def test_lists_every_scratch_entry_of_each_eligible_item(self):
        src, cfs, cp, out = self.manifest(ITEMS, sums=({"r0.root": b"r0"}, {"m.log": b"m\n"}))
        lb, gz, cb = bld.build(out, cp, sha((out / "SHA256SUMS").read_bytes()))
        cfg = json.loads(cb)
        self.assertEqual([i["name"] for i in cfg["items"]], ["pet-a", "pet-b", "merged-x"])
        rows = [ln.split("\t") for ln in lb.decode().splitlines()]
        a = {r[2]: r for r in rows if r[0] == "pet-a"}
        self.assertEqual(sorted(a), ["abs", "lnk", "two.txt", "x", "x/one.bin", "x/y", "x/y/three"])
        self.assertEqual(a["x/one.bin"][1:], ["f", "x/one.bin", "5000", a["x/one.bin"][4], sha(b"1" * 5000)])
        self.assertEqual(a["lnk"][5], "x/one.bin")
        self.assertEqual(a["x"][1], "d")
        self.assertEqual(a["x"][5], "-")
        m = {r[2]: r for r in rows if r[0] == "merged-x"}
        self.assertEqual(sorted(m), ["m.log", "r0.root"])   # the unlisted log is matched on CFS, so listed
        self.assertEqual(cfg["list_sha256"], sha(lb))
        self.assertEqual(cfg["list_gz_sha256"], sha(gz))
        self.assertEqual(gzip.decompress(gz), lb)
        self.assertEqual(cfg["summary_sha256"], sha((out / "summary.json").read_bytes()))

    def test_the_gzip_is_deterministic(self):
        b = b"a\tb\n" * 1000
        self.assertEqual(bld.gzip_bytes(b), bld.gzip_bytes(b))
        self.assertEqual(bld.gzip_bytes(b)[4:8], b"\x00\x00\x00\x00")      # mtime 0

    def test_an_ineligible_item_is_excluded_with_its_verdict(self):
        def mutate(src, cfs):
            (src / "pet-b" / "only.dat").write_bytes(b"changed")
        src, cfs, cfg = mt.build(self.root, ITEMS, mutate=mutate)
        cp = self.root / "c.json"
        cp.write_text(json.dumps(cfg))
        out = self.root / "mout"
        out.mkdir()
        with mock.patch("sys.stdout"):
            mjob.main([str(cp), str(out)])
        self.assertEqual([i["verdict"] for i in json.loads((out / "summary.json").read_text())["items"]],
                         ["ELIGIBLE", "INELIGIBLE"])
        lb, gz, cb = bld.build(out, cp, sha((out / "SHA256SUMS").read_bytes()))
        c = json.loads(cb)
        self.assertEqual([i["name"] for i in c["items"]], ["pet-a"])
        self.assertEqual(c["excluded"][0]["name"], "pet-b")
        self.assertEqual(c["excluded"][0]["verdict"], "INELIGIBLE")
        self.assertNotIn(b"pet-b\t", lb)

    def _tamper(self, out, name, fn):
        p = out / name
        p.chmod(0o644)
        p.write_bytes(fn(p.read_bytes()))
        sums = out / "SHA256SUMS"
        sums.chmod(0o644)
        sums.write_text("".join("%s  %s\n" % (sha((out / n).read_bytes()), n)
                                for n in sorted(x.name for x in out.iterdir() if x.name != "SHA256SUMS")))

    def test_the_receipts_sums_must_be_the_committed_ones(self):
        src, cfs, cp, out = self.manifest(ITEMS)
        with self.assertRaises(bld.Refuse):
            bld.build(out, cp, "0" * 64)

    def test_a_file_not_matching_sha256sums_refuses(self):
        src, cfs, cp, out = self.manifest(ITEMS)
        s = sha((out / "SHA256SUMS").read_bytes())
        p = out / "pet-a.entries.tsv"
        p.chmod(0o644)
        b = p.read_bytes()
        self.assertEqual(b.count(b"f\tpet-a/two.txt\t4\t"), 1)
        p.write_bytes(b.replace(b"f\tpet-a/two.txt\t4\t", b"f\tpet-a/two.txt\t5\t"))   # still well formed
        with self.assertRaises(bld.Refuse):
            bld.build(out, cp, s)

    def test_a_file_whose_cfs_digest_differs_refuses(self):
        src, cfs, cp, out = self.manifest(ITEMS)
        self._tamper(out, "pet-a.cfs.sha256", lambda b: b.replace(sha(b"two\n").encode(), b"f" * 64))
        with self.assertRaises(bld.Refuse):
            bld.build(out, cp, sha((out / "SHA256SUMS").read_bytes()))

    def test_a_link_whose_cfs_target_differs_refuses(self):
        src, cfs, cp, out = self.manifest(ITEMS)
        self._tamper(out, "pet-a.cfs.entries.tsv", lambda b: b.replace(b"\tx/one.bin\n", b"\tx/other\n"))
        with self.assertRaises(bld.Refuse):
            bld.build(out, cp, sha((out / "SHA256SUMS").read_bytes()))

    def test_counts_must_equal_the_summary(self):
        src, cfs, cp, out = self.manifest(ITEMS)
        self._tamper(out, "pet-a.entries.tsv", lambda b: b"".join(
            ln + b"\n" for ln in b.splitlines() if not ln.split(b"\t")[1].endswith(b"two.txt")))
        with self.assertRaises(bld.Refuse):
            bld.build(out, cp, sha((out / "SHA256SUMS").read_bytes()))

    def test_an_other_kind_entry_refuses(self):
        src, cfs, cp, out = self.manifest(ITEMS)
        self._tamper(out, "pet-a.entries.tsv", lambda b: b.replace(b"d\tpet-a/x\t", b"o\tpet-a/x\t"))
        with self.assertRaises(bld.Refuse):
            bld.build(out, cp, sha((out / "SHA256SUMS").read_bytes()))

    def test_outputs_are_never_overwritten(self):
        src, cfs, cp, out = self.manifest(ITEMS)
        dest = self.root / "d"
        dest.mkdir()
        (dest / "removal-list.tsv").write_text("old")
        with mock.patch("sys.stdout"):
            self.assertEqual(bld.main([str(out), str(cp), sha((out / "SHA256SUMS").read_bytes()), str(dest)]), 7)
        self.assertEqual((dest / "removal-list.tsv").read_text(), "old")

    def test_usage(self):
        with mock.patch("sys.stdout"):
            self.assertEqual(bld.main([]), 2)
            self.assertEqual(bld.main(["a", "b", "notahex", "d"]), 2)


# ---------------------------------------------------------------- the job


class Job(Base):
    def test_removes_every_listed_entry_and_the_roots_and_leaves_cfs_alone(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS, sums=({"r0.root": b"r0"}, {"m.log": b"m\n"}))
        before = {k: self.tree(cfs / k) for k in ITEMS}
        cfs_a = Path(json.loads(cfg.read_text())["items"][2]["cfs_dir"])
        before_a = self.tree(cfs_a)
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 0, so)
        self.assertIn("RESULT pet-a=COMPLETE pet-b=COMPLETE merged-x=COMPLETE", so)
        for k in ITEMS:
            self.assertFalse((src / k).exists() or (src / k).is_symlink())
            self.assertEqual(self.tree(cfs / k), before[k])
        self.assertEqual(self.tree(cfs_a), before_a)
        self.assertTrue((src.parent / "scratch").is_dir())               # only the items' own roots went
        acts = [r[0] for r in self.log(out)]
        self.assertEqual(acts.count("UNLINK"), 8)               # pet-a 3 files + 2 links, pet-b 1, merged-x 2
        self.assertEqual(acts.count("ROOT"), 3)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 0)

    def test_an_unlisted_entry_is_kept_with_its_parents(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        (src / "pet-a" / "x" / "y" / "new.txt").write_bytes(b"new")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8, so)
        self.assertIn("pet-a=INCOMPLETE pet-b=COMPLETE", so)
        self.assertEqual((src / "pet-a" / "x" / "y" / "new.txt").read_bytes(), b"new")
        self.assertFalse((src / "pet-a" / "x" / "one.bin").exists())
        rows = {(r[0], r[3]) for r in self.log(out) if r[1] == "pet-a"}
        for want in (("UNLISTED", "x/y/new.txt"), ("KEEPDIR", "x/y"), ("KEEPDIR", "x")):
            self.assertIn(want, rows)
        self.assertIn(["ROOT", "pet-a", "d", ".", "KEEPDIR rmdir: Directory not empty"], self.log(out))
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_an_unlisted_entry_at_the_items_top_is_kept(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        (src / "pet-b" / "late.txt").write_bytes(b"late")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8)
        self.assertIn(("UNLISTED", "late.txt"), {(r[0], r[3]) for r in self.log(out) if r[1] == "pet-b"})
        self.assertEqual((src / "pet-b" / "late.txt").read_bytes(), b"late")

    def _same_size_change(self, p, new):
        st = os.lstat(p)
        p.write_bytes(new)
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))

    def test_a_scratch_file_whose_content_changed_is_kept(self):
        items = {"pet-a": many(300)}
        src, cfs, cfg, lst, summ = self.prepare(items)
        victim = src / "pet-a" / "d1" / "f001.bin"
        self._same_size_change(victim, b"FILE 1\n")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8)
        self.assertEqual(victim.read_bytes(), b"FILE 1\n")
        keep = [r for r in self.log(out) if r[0] == "KEEP"]
        self.assertEqual([(r[3], r[4][:15]) for r in keep], [("d1/f001.bin", "scratch digest ")])
        self.assertEqual(sum(1 for r in self.log(out) if r[0] == "UNLINK"), 299)

    def test_a_cfs_copy_that_differs_keeps_the_scratch_file(self):
        items = {"pet-a": many(300)}
        src, cfs, cfg, lst, summ = self.prepare(items)
        self._same_size_change(cfs / "pet-a" / "d2" / "f002.bin", b"FILE 2\n")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8)
        self.assertTrue((src / "pet-a" / "d2" / "f002.bin").exists())
        self.assertEqual([r[4][:11] for r in self.log(out) if r[0] == "KEEP"], ["CFS digest "])

    def test_a_missing_cfs_copy_keeps_the_scratch_file(self):
        items = {"pet-a": many(300)}
        src, cfs, cfg, lst, summ = self.prepare(items)
        (cfs / "pet-a" / "d3" / "f003.bin").unlink()
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8)
        self.assertTrue((src / "pet-a" / "d3" / "f003.bin").exists())

    def test_a_size_or_mtime_change_is_kept_before_any_read(self):
        items = {"pet-a": many(300)}
        src, cfs, cfg, lst, summ = self.prepare(items)
        p = src / "pet-a" / "d0" / "f000.bin"
        os.utime(p, ns=(0, 10 ** 18))
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual([r[4] for r in self.log(out) if r[0] == "KEEP"], ["size or mtime differs from the list"])
        self.assertTrue(p.exists())

    def test_a_file_replaced_by_a_link_is_kept_and_its_target_untouched(self):
        items = {"pet-a": many(300)}
        src, cfs, cfg, lst, summ = self.prepare(items)
        outside = self.root / "precious"
        outside.write_bytes(b"keep me")
        p = src / "pet-a" / "d1" / "f005.bin"
        p.unlink()
        os.symlink(outside, p)
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual([r[4] for r in self.log(out) if r[0] == "KEEP"], ["not a regular file"])
        self.assertTrue(p.is_symlink())
        self.assertEqual(outside.read_bytes(), b"keep me")

    def test_a_directory_replaced_by_a_link_is_never_followed(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        elsewhere = self.root / "elsewhere"
        shutil.move(str(src / "pet-a" / "x"), str(elsewhere))
        os.symlink(elsewhere, src / "pet-a" / "x")
        before = self.tree(elsewhere)
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(self.tree(elsewhere), before)
        self.assertIn("pet-a=STOPPED", so)                     # 1 KEEP of 5 files and links is over 1 %
        self.assertTrue((src / "pet-a" / "x").is_symlink())

    def test_a_link_with_another_target_is_kept(self):
        items = {"pet-a": dict(many(300), lnk=("link", "d0/f000.bin"))}
        src, cfs, cfg, lst, summ = self.prepare(items)
        (src / "pet-a" / "lnk").unlink()
        os.symlink("d1/f001.bin", src / "pet-a" / "lnk")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual([r[3] for r in self.log(out) if r[0] == "KEEP"], ["lnk"])
        self.assertTrue((src / "pet-a" / "lnk").is_symlink())

    def test_a_cfs_link_with_another_target_keeps_the_scratch_link(self):
        items = {"pet-a": dict(many(300), lnk=("link", "d0/f000.bin"))}
        src, cfs, cfg, lst, summ = self.prepare(items)
        (cfs / "pet-a" / "lnk").unlink()
        os.symlink("d1/f001.bin", cfs / "pet-a" / "lnk")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual([r[3] for r in self.log(out) if r[0] == "KEEP"], ["lnk"])
        self.assertTrue((src / "pet-a" / "lnk").is_symlink())

    def _race(self, when):
        if when == "cfs":
            return self._race_cfs()
        return self._race_scratch(when)

    def _race_cfs(self):
        """Change the scratch file's mtime while its CFS copy is being opened (after the scratch hash)."""
        items = {"pet-a": many(300)}
        src, cfs, cfg, lst, summ = self.prepare(items)
        victim = src / "pet-a" / "d1" / "f001.bin"
        real_open = os.open
        opens = []

        def spy(path, flags, *a, **k):
            if path == "f001.bin" and k.get("dir_fd") is not None:
                opens.append(1)
                if len(opens) == 2:                         # the second open of that name is the CFS copy
                    os.utime(victim, ns=(0, 10 ** 18))
            return real_open(path, flags, *a, **k)
        with mock.patch.object(job.os, "open", spy):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertTrue(victim.exists())
        return [r[4] for r in self.log(out) if r[0] == "KEEP"]

    def _race_scratch(self, when):
        """Change d1/f001.bin's mtime just before (when='open') or just after (when='read') the job opens it on
        scratch; the identity check must keep it."""
        items = {"pet-a": many(300)}
        src, cfs, cfg, lst, summ = self.prepare(items)
        victim = src / "pet-a" / "d1" / "f001.bin"
        real_open, real_read = os.open, os.read
        done, fds = [], []

        def spy(path, flags, *a, **k):
            hit = path == "f001.bin" and not done and not fds and k.get("dir_fd") is not None
            if hit and when == "open":
                done.append(1)
                os.utime(victim, ns=(0, 10 ** 18))
            fd = real_open(path, flags, *a, **k)
            if hit and when == "read":
                fds.append(fd)
            return fd

        def rspy(fd, n):                                      # after the open's fstat, during the read
            if fds and fd == fds[0] and not done:
                done.append(1)
                os.utime(victim, ns=(0, 10 ** 18))
            return real_read(fd, n)
        with mock.patch.object(job.os, "open", spy), mock.patch.object(job.os, "read", rspy):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertTrue(victim.exists())
        return [r[4] for r in self.log(out) if r[0] == "KEEP"]

    def test_a_file_changed_between_the_lstat_and_the_open_is_kept(self):
        self.assertEqual(self._race("open"), ["scratch changed between the lstat and the open"])

    def test_a_file_changed_during_the_read_is_kept(self):
        self.assertEqual(self._race("read"), ["scratch changed during the read"])

    def test_a_file_changed_during_the_cfs_read_is_kept(self):
        self.assertEqual(self._race("cfs"), ["scratch changed before the unlink"])

    def test_a_name_holding_a_newline_stops_the_item_before_its_directory_is_touched(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        (src / "pet-a" / "x" / "bad\nUNLINK\tpet-a\tf\ttwo.txt").write_bytes(b"z")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8, so)
        self.assertIn("pet-a=STOPPED pet-b=COMPLETE", so)
        self.assertTrue((src / "pet-a" / "x" / "one.bin").exists())
        self.assertTrue((src / "pet-a" / "x" / "y" / "three").exists())
        stop = [r for r in self.log(out) if r[0] == "STOP"]
        self.assertEqual(stop, [["STOP", "pet-a", "-", ".", "a name holding a tab, newline, carriage return or "
                                 "backslash in x"]])
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_an_io_error_mid_walk_stops_the_item_and_the_outputs_are_still_sealed(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": many(40), "pet-b": {"only.dat": b"b"}})
        real = os.listdir
        calls = []

        def flaky(p):
            calls.append(1)
            if len(calls) == 4:
                raise OSError(116, "Stale file handle")
            return real(p)
        with mock.patch.object(job.os, "listdir", flaky):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8, so)
        self.assertIn("pet-a=STOPPED pet-b=COMPLETE", so)
        stop = [r for r in self.log(out) if r[0] == "STOP"]
        self.assertEqual(stop[0][4], "error: OSError Stale file handle")
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["SHA256SUMS", "removal.log", "summary.json"])
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_an_io_error_whose_root_fstat_also_fails_still_logs_every_key(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": many(40), "pet-b": {"only.dat": b"b"}})
        real_ls, real_fstat = os.listdir, os.fstat
        state = {"n": 0, "stale": False}

        def flaky_ls(p):
            state["n"] += 1
            if state["n"] == 4:
                state["stale"] = True
                raise OSError(116, "Stale file handle")
            return real_ls(p)

        def flaky_fstat(fd):
            if state["stale"]:
                state["stale"] = False                       # the root's fstat, right after the walk failed
                raise OSError(116, "Stale file handle")
            return real_fstat(fd)
        with mock.patch.object(job.os, "listdir", flaky_ls), mock.patch.object(job.os, "fstat", flaky_fstat):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertIn("pet-a=STOPPED pet-b=COMPLETE", so)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_an_fsync_error_never_gives_a_key_a_second_line(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": many(1100)})
        real = os.fsync
        calls = []

        def flaky(fd):
            calls.append(1)
            if len(calls) == 1:                              # the fsync after the 1000th line
                raise OSError(5, "Input/output error")
            return real(fd)
        with mock.patch.object(job.os, "fsync", flaky):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertIn("pet-a=STOPPED", so)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_a_missing_parent_is_not_a_removed_item(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        moved = self.root / "scratch-moved"
        shutil.move(str(src), str(moved))
        before = self.tree(moved)
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8, so)
        self.assertIn("pet-a=STOPPED pet-b=STOPPED", so)
        self.assertEqual(self.tree(moved), before)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_a_directory_replaced_during_the_walk_is_kept(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        real = os.listdir
        done = []

        def spy(p):
            names = real(p)
            if names == ["three"]:
                done.append("seen")                          # x/y's own listing, before its walk
            elif names == [] and done == ["seen"]:           # x/y, emptied by the walk, listed before its rmdir
                done.append(1)
                os.rename(src / "pet-a" / "x" / "y", src / "pet-a" / "y-moved")
                os.mkdir(src / "pet-a" / "x" / "y")
            return names
        with mock.patch.object(job.os, "listdir", spy):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertIn(["KEEPDIR", "pet-a", "d", "x/y", "replaced during the walk"], self.log(out))
        self.assertTrue((src / "pet-a" / "x" / "y").is_dir())

    def test_a_link_replaced_after_its_readlink_is_kept(self):
        items = {"pet-a": dict(many(300), lnk=("link", "d0/f000.bin"))}
        src, cfs, cfg, lst, summ = self.prepare(items)
        real = os.readlink
        done = []

        def spy(path, *a, **k):
            t = real(path, *a, **k)
            if path == "lnk" and not done:
                done.append(1)
                (src / "pet-a" / "lnk").unlink()
                (src / "pet-a" / "lnk").write_bytes(b"a regular file now")
            return t
        with mock.patch.object(job.os, "readlink", spy):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual([r[4] for r in self.log(out) if r[0] == "KEEP"], ["scratch link changed before the unlink"])
        self.assertEqual((src / "pet-a" / "lnk").read_bytes(), b"a regular file now")

    def test_a_failed_log_close_never_exits_0(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        with mock.patch.object(job.os, "fsync", side_effect=OSError(5, "Input/output error")):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8, so)

    def test_an_fsync_error_while_logging_a_missing_root_stops_the_item(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": many(1100), "pet-b": {"only.dat": b"b"}})
        shutil.rmtree(src / "pet-a")
        real = os.fsync
        calls = []

        def flaky(fd):
            calls.append(1)
            if len(calls) == 1:
                raise OSError(5, "Input/output error")
            return real(fd)
        with mock.patch.object(job.os, "fsync", flaky):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertIn("pet-a=STOPPED pet-b=COMPLETE", so)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_an_fsync_error_inside_the_stop_still_logs_every_key(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": many(1100), "pet-b": {"only.dat": b"b"}})
        shutil.move(str(src), str(self.root / "scratch-moved"))        # the parent is gone: all NOTREACHED
        real = os.fsync
        calls = []

        def flaky(fd):
            calls.append(1)
            if len(calls) == 1:                              # the fsync after NOTREACHED line 1000
                raise OSError(5, "Input/output error")
            return real(fd)
        with mock.patch.object(job.os, "fsync", flaky):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertIn("pet-a=STOPPED pet-b=STOPPED", so)
        self.assertEqual(len(calls) >= 1, True)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_a_failed_root_line_stops_the_item_with_every_key_logged(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        real = os.write
        done = []

        def spy(fd, b):
            if bytes(b).startswith(b"ROOT\tpet-a\t") and not done:
                done.append(1)
                raise OSError(5, "Input/output error")
            return real(fd, b)
        with mock.patch.object(job.os, "write", spy):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertIn("pet-a=STOPPED pet-b=COMPLETE", so)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_a_torn_log_line_is_never_followed_by_another(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        real = os.write
        state = []

        def spy(fd, b):
            b = bytes(b)
            if b.startswith(b"UNLINK\tpet-a\tf\ttwo.txt") and not state:
                state.append(1)
                return real(fd, b[:5])                      # a short write ...
            if state == [1]:
                state.append(2)
                raise OSError(5, "Input/output error")      # ... then the rest fails
            return real(fd, b)
        with mock.patch.object(job.os, "write", spy):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8, so)
        log = (out / "removal.log").read_bytes()
        self.assertTrue(log.endswith(b"\nUNLIN"), log[-80:])        # the torn line is the last thing in the log
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_failed_summary_write_still_exits_8_with_the_log_kept(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        real = os.open

        def spy(path, flags, *a, **k):
            if path == "summary.json" and flags & os.O_WRONLY:      # the output, not the manifest's input
                raise OSError(122, "Disk quota exceeded")
            return real(path, flags, *a, **k)
        with mock.patch.object(job.os, "open", spy):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8, so)
        self.assertIn("ERROR: the summary, SHA256SUMS or OUT could not be written or closed", so)
        self.assertTrue((out / "removal.log").read_bytes().endswith(b"\n"))

    def test_open_anchored_never_follows_a_symlinked_ancestor(self):
        real = self.root / "real" / "a"
        real.mkdir(parents=True)
        (real / "b" / "c").mkdir(parents=True)                 # the whole path exists past the link
        os.symlink(real, self.root / "lnk")
        with self.assertRaises(OSError):
            job.open_anchored(str(self.root / "lnk" / "b" / "c"), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)

    def test_short_log_writes_still_give_whole_lines(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        real = os.write

        def one_byte(fd, b):
            return real(fd, bytes(b[:1]))
        with mock.patch.object(job.os, "write", one_byte):
            rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 0, so)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 0)

    def test_without_a_cfs_directory_an_absent_directory_is_absent(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": dict(many(300), **{"z/q/f.bin": b"q"})})
        shutil.rmtree(cfs / "pet-a" / "z")
        shutil.rmtree(src / "pet-a" / "z" / "q")
        rc, out, so = self.remove(cfg, lst, summ)
        rows = {(r[0], r[3]) for r in self.log(out)}
        self.assertIn(("ABSENT", "z/q"), rows)
        self.assertIn(("ABSENT", "z/q/f.bin"), rows)

    def test_without_a_cfs_directory_unlisted_names_below_are_logged(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": dict(many(300), **{"z/q/f.bin": b"q"})})
        shutil.rmtree(cfs / "pet-a" / "z")
        (src / "pet-a" / "z" / "q" / "late").write_bytes(b"late")
        rc, out, so = self.remove(cfg, lst, summ)
        rows = {(r[0], r[3]) for r in self.log(out)}
        self.assertIn(("UNLISTED", "z/q/late"), rows)
        self.assertIn(("KEEP", "z/q/f.bin"), rows)

    def test_a_removed_link_does_not_touch_its_target(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": {"t.bin": b"t", "l": ("link", "/etc/hosts")}})
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 0, so)
        self.assertTrue(Path("/etc/hosts").exists())

    def test_over_one_percent_keep_stops_the_item_and_touches_nothing_more(self):
        items = {"pet-a": many(200), "pet-b": {"only.dat": b"b"}}
        src, cfs, cfg, lst, summ = self.prepare(items)
        for i in (0, 1, 2):                                   # d0/f000, d1/f001, d2/f002: 3 > 1 % of 200
            self._same_size_change(src / "pet-a" / ("d%d" % i) / ("f%03d.bin" % i), ("FILE %d\n" % i).encode())
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8)
        self.assertIn("pet-a=STOPPED pet-b=COMPLETE", so)
        rows = [r for r in self.log(out) if r[1] == "pet-a"]
        self.assertEqual(rows[-1][0], "STOP")
        self.assertIn("3 KEEP of 200", rows[-1][4])
        reached = {r[3] for r in rows if r[0] not in ("NOTREACHED", "STOP")}
        nr = {r[3] for r in rows if r[0] == "NOTREACHED"}
        self.assertEqual(len(reached) + len(nr), 204)
        for r in nr:                                          # not reached means not removed
            self.assertTrue((src / "pet-a" / r).exists(), r)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)

    def test_two_keeps_in_two_hundred_do_not_stop(self):
        items = {"pet-a": many(200)}
        src, cfs, cfg, lst, summ = self.prepare(items)
        for i in (0, 1):
            self._same_size_change(src / "pet-a" / ("d%d" % i) / ("f%03d.bin" % i), ("FILE %d\n" % i).encode())
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertIn("pet-a=INCOMPLETE", so)

    def test_a_rerun_finds_everything_absent_and_completes(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        rc, out1, so = self.remove(cfg, lst, summ, "r1")
        self.assertEqual(rc, 0)
        rc, out2, so = self.remove(cfg, lst, summ, "r2")
        self.assertEqual(rc, 0, so)
        acts = {r[0] for r in self.log(out2)}
        self.assertEqual(acts, {"ABSENT", "ROOT"})
        self.assertEqual(chk.main([str(cfg), str(lst), str(out1), str(out2)]), 0)

    def test_a_second_run_finishes_an_incomplete_item(self):
        items = {"pet-a": many(300)}
        src, cfs, cfg, lst, summ = self.prepare(items)
        victim = src / "pet-a" / "d1" / "f001.bin"
        good = victim.read_bytes()
        st = os.lstat(victim)
        self._same_size_change(victim, b"FILE 1\n")
        rc, out1, so = self.remove(cfg, lst, summ, "r1")
        self.assertEqual(rc, 8)
        victim.write_bytes(good)
        os.utime(victim, ns=(st.st_atime_ns, st.st_mtime_ns))
        rc, out2, so = self.remove(cfg, lst, summ, "r2")
        self.assertEqual(rc, 0, so)
        self.assertFalse((src / "pet-a").exists())
        self.assertEqual(chk.main([str(cfg), str(lst), str(out1), str(out2)]), 0)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out1)]), 8)

    def test_a_missing_cfs_root_stops_the_item_untouched(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        shutil.move(str(cfs / "pet-a"), str(self.root / "moved"))
        before = self.tree(src / "pet-a")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertIn("pet-a=STOPPED pet-b=COMPLETE", so)
        self.assertEqual(self.tree(src / "pet-a"), before)

    def test_a_symlinked_ancestor_stops_the_item_untouched(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        real = self.root / "real-scratch"
        shutil.move(str(src), str(real))
        os.symlink(real, src)
        before = self.tree(real)
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertIn("pet-a=STOPPED pet-b=STOPPED", so)
        self.assertEqual(self.tree(real), before)

    def test_a_missing_root_is_absent(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        shutil.rmtree(src / "pet-b")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 0, so)
        self.assertIn(["ROOT", "pet-b", "d", ".", "ABSENT"], self.log(out))
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 0)

    def test_every_listed_key_has_exactly_one_line(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": many(50)})
        rc, out, so = self.remove(cfg, lst, summ)
        keys = [ln.split("\t")[2] for ln in lst.read_text().splitlines()]
        logged = [r[3] for r in self.log(out) if r[0] != "ROOT"]
        self.assertEqual(sorted(keys), sorted(logged))

    def test_outputs_are_sealed(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(sorted(p.name for p in out.iterdir()), ["SHA256SUMS", "removal.log", "summary.json"])
        for ln in (out / "SHA256SUMS").read_text().splitlines():
            self.assertEqual(sha((out / ln[66:]).read_bytes()), ln[:64])

    # refusals: nothing is removed

    def _refused(self, cfg, lst, summ, src):
        before = self.tree(src)
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 7, so)
        self.assertIn("REFUSED", so)
        self.assertEqual(self.tree(src), before)
        self.assertEqual(list(out.iterdir()), [])

    def _edit_cfg(self, cfg, fn):
        c = json.loads(cfg.read_text())
        fn(c)
        cfg.write_text(json.dumps(c))

    def test_a_list_not_at_the_configs_digest_refuses(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        lst.write_bytes(lst.read_bytes().replace(b"two.txt", b"twx.txt"))
        self._refused(cfg, lst, summ, src)

    def test_a_summary_not_at_the_configs_digest_refuses(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        self._edit_cfg(cfg, lambda c: c.update(summary_sha256="0" * 64))
        self._refused(cfg, lst, summ, src)

    def test_an_item_not_eligible_in_the_summary_refuses(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        s = json.loads(summ.read_text())
        s["items"][1]["verdict"] = "INELIGIBLE"
        summ.chmod(0o644)
        summ.write_text(json.dumps(s))
        self._edit_cfg(cfg, lambda c: c.update(summary_sha256=sha(summ.read_bytes())))
        self._refused(cfg, lst, summ, src)

    def test_an_item_missing_from_the_summary_refuses(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        s = json.loads(summ.read_text())
        s["items"] = s["items"][:1]
        summ.chmod(0o644)
        summ.write_text(json.dumps(s))
        self._edit_cfg(cfg, lambda c: c.update(summary_sha256=sha(summ.read_bytes())))
        self._refused(cfg, lst, summ, src)

    def test_a_src_dir_other_than_the_summarys_refuses(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        self._edit_cfg(cfg, lambda c: c["items"][0].update(src_dir=str(self.root / "elsewhere")))
        self._refused(cfg, lst, summ, src)

    def test_counts_other_than_the_summarys_refuse(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        b = b"".join(ln + b"\n" for ln in lst.read_bytes().splitlines() if b"\ttwo.txt\t" not in ln)
        lst.write_bytes(b)
        self._edit_cfg(cfg, lambda c: c.update(list_sha256=sha(b)))
        self._refused(cfg, lst, summ, src)

    def test_a_path_escaping_the_item_refuses(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        b = lst.read_bytes().replace(b"\ttwo.txt\t", b"\t.\t")              # top level, so its parent is fine
        lst.write_bytes(b)
        self._edit_cfg(cfg, lambda c: c.update(list_sha256=sha(b)))
        self._refused(cfg, lst, summ, src)

    def test_an_entry_whose_parent_is_not_listed_refuses(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        b = lst.read_bytes()
        self.assertEqual(b.count(b"\td\tx/y\t"), 1)
        b = b.replace(b"\td\tx/y\t", b"\td\tzz\t")             # the counts are kept; x/y/three's parent is gone
        lst.write_bytes(b)
        self._edit_cfg(cfg, lambda c: c.update(list_sha256=sha(b)))
        self._refused(cfg, lst, summ, src)

    def test_no_o_noatime_refuses(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        self.p.stop()
        had = hasattr(os, "O_NOATIME")
        saved = getattr(os, "O_NOATIME", None)
        try:
            if had:
                delattr(os, "O_NOATIME")
            self._refused(cfg, lst, summ, src)
        finally:
            if had:
                os.O_NOATIME = saved
            self.p.start()

    def test_files_are_opened_with_o_noatime_and_o_nofollow(self):
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": {"f": b"x"}})
        mark = 0x40000000                                     # a bit macOS's open() does not use
        seen = []
        real_open = os.open

        def spy(path, flags, *a, **k):
            if path == "f":
                seen.append(flags)
            return real_open(path, flags & ~mark, *a, **k)
        self.p.stop()
        try:
            with mock.patch.object(os, "O_NOATIME", mark, create=True), mock.patch.object(job.os, "open", spy):
                rc, out, so = self.remove(cfg, lst, summ)
        finally:
            self.p.start()
        self.assertEqual(rc, 0, so)
        self.assertEqual(len(seen), 2)                        # the scratch file, then its CFS copy
        for fl in seen:
            self.assertTrue(fl & mark and fl & os.O_NOFOLLOW)

    def test_out_must_be_empty(self):
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        out = self.root / "rout"
        out.mkdir()
        (out / "x").write_text("x")
        with mock.patch("sys.stdout"):
            self.assertEqual(job.main([str(cfg), str(lst), str(summ), str(out)]), 7)
        self.assertTrue((src / "pet-a").exists())


# ---------------------------------------------------------------- the checker


class Check(Base):
    def run_once(self, items=ITEMS):
        src, cfs, cfg, lst, summ = self.prepare(items)
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 0, so)
        return cfg, lst, out

    def _tamper(self, out, name, fn):
        p = out / name
        p.chmod(0o644)
        p.write_bytes(fn(p.read_bytes()))
        sums = out / "SHA256SUMS"
        sums.chmod(0o644)
        sums.write_text("".join("%s  %s\n" % (sha((out / n).read_bytes()), n) for n in ("removal.log", "summary.json")))

    def test_a_clean_run_passes(self):
        cfg, lst, out = self.run_once()
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 0)

    def _tamper_run(self, out, logfn, item="pet-a", **delta):
        """Change the log, then make summary.json's counts (and result, if given) agree, and re-seal: only the check
        under test can see it."""
        p = out / "removal.log"
        p.chmod(0o644)
        p.write_bytes(logfn(p.read_bytes()))
        sp = out / "summary.json"
        sp.chmod(0o644)
        sm = json.loads(sp.read_text())
        it = [x for x in sm["items"] if x["item"] == item][0]
        result = delta.pop("result", None)
        for k, v in delta.items():
            it["counts"][k] += v
        if result:
            it["result"] = result
        sp.write_text(json.dumps(sm, indent=1, sort_keys=True) + "\n")
        sums = out / "SHA256SUMS"
        sums.chmod(0o644)
        sums.write_text("".join("%s  %s\n" % (sha((out / n).read_bytes()), n) for n in ("removal.log", "summary.json")))

    TWO = b"UNLINK\tpet-a\tf\ttwo.txt\t\n"

    def test_a_dropped_line_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b.replace(self.TWO, b""), UNLINK=-1, result="INCOMPLETE")
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_repeated_line_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b.replace(self.TWO, self.TWO * 2), UNLINK=1, result="INCOMPLETE")
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_an_action_wrong_for_its_kind_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b.replace(self.TWO, b"RMDIR\tpet-a\tf\ttwo.txt\t\n"), UNLINK=-1, RMDIR=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_unlisted_naming_a_listed_key_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b.replace(self.TWO, self.TWO + b"UNLISTED\tpet-a\t-\ttwo.txt\tkept\n"),
                         UNLISTED=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_summary_count_that_disagrees_fails(self):
        cfg, lst, out = self.run_once()

        def f(b):
            s = json.loads(b)
            s["items"][0]["counts"]["UNLINK"] += 1
            return json.dumps(s).encode()
        self._tamper(out, "summary.json", f)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_result_the_log_does_not_imply_fails(self):
        cfg, lst, out = self.run_once()

        def f(b):
            s = json.loads(b)
            s["items"][0]["result"] = "INCOMPLETE"
            return json.dumps(s).encode()
        self._tamper(out, "summary.json", f)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_file_not_matching_sha256sums_fails(self):
        cfg, lst, out = self.run_once()
        p = out / "summary.json"
        p.chmod(0o644)
        p.write_text(json.dumps(json.loads(p.read_text())))      # the same content, other bytes, not re-sealed
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_truncated_log_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b[:-1])
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def run_kept_root(self):
        """A run whose pet-a root is legitimately kept (an unlisted late.txt at its top): x and x/y are removed."""
        src, cfs, cfg, lst, summ = self.prepare(ITEMS)
        (src / "pet-a" / "late.txt").write_bytes(b"late")
        rc, out, so = self.remove(cfg, lst, summ)
        self.assertEqual(rc, 8, so)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 8)
        return cfg, lst, out

    LATE = b"UNLISTED\tpet-a\t-\tlate.txt\tkept\n"

    def test_a_repeated_unlisted_path_fails(self):
        cfg, lst, out = self.run_kept_root()
        self._tamper_run(out, lambda b: b.replace(self.LATE, self.LATE * 2), UNLISTED=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_an_rmdir_of_a_directory_holding_a_kept_path_fails(self):
        cfg, lst, out = self.run_kept_root()
        self._tamper_run(out, lambda b: b.replace(self.LATE, b"UNLISTED\tpet-a\t-\tx/ghost\tkept\n" + self.LATE),
                         UNLISTED=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_root_removed_while_a_path_was_kept_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b.replace(self.TWO, self.TWO + b"UNLISTED\tpet-a\t-\tghost\tkept\n"),
                         UNLISTED=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_root_absent_in_a_run_that_removed_things_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b.replace(b"ROOT\tpet-b\td\t.\tRMDIR", b"ROOT\tpet-b\td\t.\tABSENT"), item="pet-b")
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_an_absent_directory_with_a_removal_below_it_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b.replace(b"RMDIR\tpet-a\td\tx\t", b"ABSENT\tpet-a\td\tx\t"), RMDIR=-1, ABSENT=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_unlisted_naming_a_listed_key_fails_with_the_root_kept(self):
        cfg, lst, out = self.run_kept_root()
        self._tamper_run(out, lambda b: b.replace(self.LATE, b"UNLISTED\tpet-a\t-\ttwo.txt\tkept\n" + self.LATE),
                         UNLISTED=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_line_after_the_closing_line_fails_with_the_root_kept(self):
        cfg, lst, out = self.run_kept_root()
        self._tamper_run(out, lambda b: b.replace(b"ROOT\tpet-a\td\t.\tKEEPDIR rmdir: Directory not empty\n",
                                                  b"ROOT\tpet-a\td\t.\tKEEPDIR rmdir: Directory not empty\n"
                                                  b"UNLISTED\tpet-a\t-\tghost\tkept\n"), UNLISTED=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_key_removed_twice_with_the_root_kept_both_times_fails(self):
        cfg, lst, out = self.run_kept_root()
        out2 = self.root / "copy"
        shutil.copytree(str(out), str(out2))
        # run 2 finds pet-b already gone (consistent), and repeats pet-a's removals: only the twice-removed rule sees it
        self._tamper_run(out2, lambda b: b.replace(b"UNLINK\tpet-b\tf\tonly.dat\t\n", b"ABSENT\tpet-b\tf\tonly.dat\t\n")
                         .replace(b"ROOT\tpet-b\td\t.\tRMDIR\n", b"ROOT\tpet-b\td\t.\tABSENT\n"),
                         item="pet-b", UNLINK=-1, ABSENT=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out2)]), 8)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out), str(out2)]), 7)

    def test_a_torn_line_after_a_complete_log_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b + b"UNLISTED\tpet-b")       # only the trailing-newline check sees it
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_stop_line_cannot_count_as_the_roots_removal(self):
        """Run 1 STOPs (its STOP line's detail edited to read RMDIR); run 2 finishes and removes the root. Only a ROOT
        line may count as the root's removal, so run 2's ROOT RMDIR is the first, and the runs are COMPLETE."""
        src, cfs, cfg, lst, summ = self.prepare({"pet-a": many(200)})
        saved = {}
        for i in (0, 1, 2):
            p = src / "pet-a" / ("d%d" % i) / ("f%03d.bin" % i)
            st = os.lstat(p)
            saved[p] = (p.read_bytes(), st.st_atime_ns, st.st_mtime_ns)
            p.write_bytes(("FILE %d\n" % i).encode())
            os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        rc, out1, so = self.remove(cfg, lst, summ, "r1")
        self.assertIn("pet-a=STOPPED", so)

        def f(b):
            head, last, tail = b.rsplit(b"\n", 2)
            self.assertTrue(last.startswith(b"STOP\tpet-a\t"))
            return head + b"\n" + last.rsplit(b"\t", 1)[0] + b"\tRMDIR\n"
        self._tamper_run(out1, f)
        for p, (b, a, m) in saved.items():
            p.write_bytes(b)
            os.utime(p, ns=(a, m))
        rc, out2, so = self.remove(cfg, lst, summ, "r2")
        self.assertEqual(rc, 0, so)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out1), str(out2)]), 0)

    def test_a_line_after_the_closing_line_fails(self):
        cfg, lst, out = self.run_once()
        self._tamper_run(out, lambda b: b + b"UNLISTED\tpet-b\t-\tlate\tkept\n", item="pet-b", UNLISTED=1)
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_a_key_removed_twice_over_the_runs_fails(self):
        cfg, lst, out = self.run_once()
        out2 = self.root / "copy"
        shutil.copytree(str(out), str(out2))
        self.assertEqual(chk.main([str(cfg), str(lst), str(out), str(out2)]), 7)

    def test_a_list_not_at_the_configs_digest_fails(self):
        cfg, lst, out = self.run_once()
        b = lst.read_bytes()
        d = sha(b"two\n").encode()
        self.assertEqual(b.count(d), 1)
        lst.write_bytes(b.replace(d, b"f" * 64))                 # the keys and kinds are kept
        self.assertEqual(chk.main([str(cfg), str(lst), str(out)]), 7)

    def test_usage(self):
        with mock.patch("sys.stdout"):
            self.assertEqual(chk.main([]), 2)


# ---------------------------------------------------------------- the driver


REPO = HERE.parents[7] if len(HERE.parents) > 7 and (HERE.parents[7] / "nd-unfolding").is_dir() else None
IBUCOVF = HERE.parent
FAKE_SACCT = mt.FAKE_SACCT
FAKE_SQUEUE = mt.FAKE_SQUEUE
FAKE_KEYGEN = mt.FAKE_KEYGEN
FAKE_REALPATH = mt.FAKE_REALPATH
FAKE_SHA256SUM = mt.FAKE_SHA256SUM
FAKE_SSH = mt.FAKE_SSH
FAKE_SBATCH = mt.FAKE_SBATCH.replace("ibucovf_manifest|", "ibucovf_remove|").replace(
    'p1="exec env -i', 'p1="env -i').replace('r1="exec python3', 'r1="python3')
assert FAKE_SBATCH.count('p1="env -i') == 1 and FAKE_SBATCH.count('r1="python3') == 1
HARNESS = r"""import hashlib, json, os, sys
os.O_NOATIME = 0                         # macOS has none; the production host's flag is tested in Job
cfg, lst, summ, out = sys.argv[-4:]
fake = os.environ.get("FAKE") or os.path.dirname(os.path.abspath(__file__))
rw = lambda t: t.replace("/pscratch/sd/j/josephrb", fake + "/pscratch").replace("/global/cfs/cdirs/m3246/josephrb", fake + "/cfs")
s = rw(open(summ).read())
open(os.path.join(fake, "harness-summary.json"), "w").write(s)
c = json.loads(rw(open(cfg).read()))
c["summary_sha256"] = hashlib.sha256(s.encode()).hexdigest()   # the summary's paths were rewritten with the config's
open(os.path.join(fake, "harness-config.json"), "w").write(json.dumps(c))
sys.path.insert(0, os.path.dirname(cfg))
import ibucovf_remove_job as j
sys.exit(j.main([os.path.join(fake, "harness-config.json"), lst, os.path.join(fake, "harness-summary.json"), out]))
"""


@unittest.skipUnless(REPO, "needs the repository layout")
class Driver(unittest.TestCase):
    """The driver under /bin/bash with a fake NERSC. The package sits one level below a copy of IBUCOV-F's decide,
    beside a pscratch-manifest/ holding the fetch receipt's summary.json, all built from fake trees."""

    ITEMS = {"pet-x": {"a.txt": b"a", "d/b.bin": b"b" * 300, "l": ("link", "a.txt")}}

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        root = Path(os.path.realpath(self.td.name))
        self.fake = root / "fake"
        (self.fake / "bin").mkdir(parents=True)
        (self.fake / "state").mkdir()
        # fake trees at production-shaped paths, the manifest over them, its summary naming production paths
        with mock.patch.object(os, "O_NOATIME", 0, create=True):
            src, cfs, mcfg = mt.build(self.fake, self.ITEMS)
            (self.fake / "pscratch").mkdir()
            (self.fake / "cfs").mkdir(exist_ok=True)
            mcp = root / "mcfg.json"
            mcp.write_text(json.dumps(mcfg))
            mout = root / "mout"
            mout.mkdir()
            with mock.patch("sys.stdout"):
                assert mjob.main([str(mcp), str(mout)]) == 0
        prod = lambda t: t.replace(str(self.fake / "scratch"), "/pscratch/sd/j/josephrb").replace(
            str(self.fake / "cfs"), "/global/cfs/cdirs/m3246/josephrb")
        # move the trees under fake/pscratch and fake/cfs, where the fake ssh and harness map production paths
        shutil.move(str(src / "pet-x"), str(self.fake / "pscratch" / "pet-x"))
        for p in mout.iterdir():
            p.chmod(0o644)
        s = json.loads((mout / "summary.json").read_text())
        for it in s["items"]:
            it["src_dir"] = "/pscratch/sd/j/josephrb/pet-x"
            it["cfs_dir"] = "/global/cfs/cdirs/m3246/josephrb/pet-studies/pet-x"
        (mout / "summary.json").write_text(json.dumps(s))
        (mout / "SHA256SUMS").write_text("".join("%s  %s\n" % (sha((mout / n).read_bytes()), n) for n in
                                                 sorted(x.name for x in mout.iterdir() if x.name != "SHA256SUMS")))
        mc = json.loads(mcp.read_text())
        mc["items"][0]["src_dir"] = "/pscratch/sd/j/josephrb/pet-x"
        mc["items"][0]["cfs_dir"] = "/global/cfs/cdirs/m3246/josephrb/pet-studies/pet-x"
        mcp.write_text(json.dumps(mc))
        self.repo = root / "repo"
        self.d = self.repo / "ibu-coverage-f" / "pscratch-removal"
        self.d.mkdir(parents=True)
        rcpt = self.repo / "ibu-coverage-f" / "pscratch-manifest" / "receipts" / "fetch-20261130T200328Z" / "out"
        rcpt.mkdir(parents=True)
        shutil.copy2(mout / "summary.json", rcpt / "summary.json")
        for f in ("ibucov_f_decide.py", "ibucov_f_jobs.py"):
            shutil.copy2(IBUCOVF / f, self.d.parent)
        for f in PKG:
            shutil.copy2(HERE / f, self.d)
        with mock.patch("sys.stdout"):
            assert bld.main([str(mout), str(mcp), sha((mout / "SHA256SUMS").read_bytes()), str(self.d)]) == 0
        (self.d / "removal-list.tsv").unlink()                 # only the .gz is committed
        subprocess.run([sys.executable, "-I", "-B", str(self.d / "make_driver.py"), str(self.d)], check=True,
                       capture_output=True)
        g = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True)
        (self.repo / ".gitignore").write_text("__pycache__/\n")
        subprocess.run([*g, "add", "-A"], check=True)
        subprocess.run([*g, "commit", "-qm", "x"], check=True)
        self.M = subprocess.run([*g, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        subprocess.run([*g, "remote", "add", "origin", str(self.repo)], check=True)
        subprocess.run([*g, "fetch", "-q", "origin"], check=True)
        for n, t in (("ssh", FAKE_SSH), ("sacct", FAKE_SACCT), ("squeue", FAKE_SQUEUE), ("sbatch", FAKE_SBATCH),
                     ("ssh-keygen", FAKE_KEYGEN), ("sha256sum", FAKE_SHA256SUM), ("realpath", FAKE_REALPATH)):
            (self.fake / "bin" / n).write_text(t)
            (self.fake / "bin" / n).chmod(0o755)
        if not shutil.which("ionice"):
            (self.fake / "bin" / "ionice").write_text("#!/bin/bash\nwhile [ \"${1#-}\" != \"$1\" ]; do shift 2; done; exec \"$@\"\n")
            (self.fake / "bin" / "ionice").chmod(0o755)
        (self.fake / "harness.py").write_text(HARNESS)
        self.log = root / "log.txt"
        self.root = root

    def tearDown(self):
        self.td.cleanup()

    def run_d(self, *args, env_extra=None):
        env = dict(os.environ, IBUCOVF_LOG=str(self.log), FAKE=str(self.fake), IBUCOVF_REMOVE_RUN="1",
                   PATH="%s:%s" % (self.fake / "bin", os.environ["PATH"]))
        env.update(env_extra or {})
        r = subprocess.run(["/bin/bash", str(self.d / "ibucovf_remove.sh"), *args], env=env, capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode()

    def test_submit_then_fetch_removes_the_item(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 0, out)
        self.assertIn("submitted job 4242", out)
        self.assertEqual(self.log.read_text(), "4242 86400 ibucovf_remove\n")
        sb = (self.root / "s" / "ibucovf_remove.sbatch").read_text()
        for line in ("#SBATCH -q xfer", "#SBATCH -J ibucovf_remove", "#SBATCH -t 24:00:00", "#SBATCH --no-requeue",
                     "/pscratch/sd/j/josephrb/ibucovf-removal-r1/removal-list.tsv"):
            self.assertIn(line, sb)
        self.assertFalse((self.fake / "pscratch" / "pet-x").exists())
        self.assertTrue((self.fake / "cfs" / "pet-studies" / "pet-x" / "a.txt").exists())
        rc, out = self.run_d("fetch", "4242", str(self.root / "f"), self.M)
        self.assertEqual(rc, 0, out)
        self.assertIn("OVER THE RUNS pet-x: COMPLETE", out)

    def test_an_incomplete_run_is_still_fetched_and_checked(self):
        (self.fake / "pscratch" / "pet-x" / "d" / "late.txt").write_bytes(b"late")
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.fake / "state" / "4242").read_text().split("|")[2:4], ["COMPLETED", "0:0"])
        rc, out = self.run_d("fetch", "4242", str(self.root / "f"), self.M)
        self.assertEqual(rc, 8, out)
        self.assertIn("UNLISTED\tpet-x\t-\td/late.txt\tkept", out)
        self.assertIn("JOB-RC 8", (self.root / "f" / "job.out").read_text())
        self.assertTrue((self.fake / "pscratch" / "pet-x" / "d" / "late.txt").exists())

    def test_a_job_stdout_without_its_jobrc_line_refuses(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 0, out)
        p = self.fake / "pscratch" / "ibucovf-removal-r1" / "job-4242.out"
        p.write_text("".join(ln + "\n" for ln in p.read_text().splitlines() if not ln.startswith("JOB-RC")))
        rc, out = self.run_d("fetch", "4242", str(self.root / "f"), self.M)
        self.assertEqual(rc, 7, out)
        self.assertIn("JOB-RC", out)

    def test_a_live_removal_job_refuses_another_submit(self):
        self.log.write_text("99 86400 ibucovf_remove\n")         # logged, so the fence itself lets it through
        (self.fake / "squeue.txt").write_text("99|ibucovf_remove|RUNNING\n")
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 5, out)
        self.assertIn("already queued or running", out)
        self.assertTrue((self.fake / "pscratch" / "pet-x").exists())

    def test_a_held_submit_lock_refuses_before_any_connect(self):
        (self.root / "ibucovf-remove-submit.lock").mkdir()
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 3, out)
        self.assertIn("holds", out)
        self.assertFalse((self.fake / "ssh.log").exists())
        self.assertTrue((self.root / "ibucovf-remove-submit.lock").is_dir())     # not ours to remove

    def test_the_submit_lock_is_released_after_a_logged_submit(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 0, out)
        self.assertFalse((self.root / "ibucovf-remove-submit.lock").exists())

    def test_a_refusal_before_sbatch_releases_the_lock(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M, env_extra={"FAKE_TESTONLY_FAIL": "1"})
        self.assertEqual(rc, 6, out)
        self.assertFalse((self.root / "ibucovf-remove-submit.lock").exists())

    def test_a_refusal_after_sbatch_keeps_the_lock(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M, env_extra={"FAKE_SBATCH_OUT": "garbled"})
        self.assertEqual(rc, 6, out)
        self.assertIn("do not resubmit", out)
        self.assertTrue((self.root / "ibucovf-remove-submit.lock").is_dir())

    def test_check_only_makes_no_connect(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("no connect made", out)
        self.assertFalse((self.fake / "ssh.log").exists())
        self.assertFalse((self.root / "s").exists())

    def _commit(self):
        g = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run([*g, "add", "-A"], check=True)
        subprocess.run([*g, "commit", "-qm", "y"], check=True)
        self.M = subprocess.run([*g, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        subprocess.run([*g, "update-ref", "refs/remotes/origin/main", self.M], check=True)

    def test_a_changed_list_gz_refuses_before_any_connect(self):
        p = self.d / "removal-list.tsv.gz"
        p.write_bytes(bld.gzip_bytes(gzip.decompress(p.read_bytes()) + b"pet-x\tf\tz\t1\t1\t" + b"0" * 64 + b"\n"))
        self._commit()
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 3, out)
        self.assertFalse((self.fake / "ssh.log").exists())

    def test_a_changed_summary_refuses_before_any_connect(self):
        p = self.repo / "ibu-coverage-f" / "pscratch-manifest" / "receipts" / "fetch-20261130T200328Z" / "out" / "summary.json"
        p.write_text(p.read_text() + " ")
        self._commit()
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 3, out)
        self.assertFalse((self.fake / "ssh.log").exists())

    def test_a_dirty_checkout_refuses(self):
        (self.d / "stray").write_text("x")
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 3, out)
        self.assertIn("dirty", out)

    def test_the_run_number_is_required(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M, env_extra={"IBUCOVF_REMOVE_RUN": ""})
        self.assertEqual(rc, 2, out)

    def test_an_existing_namespace_refuses_the_submit(self):
        (self.fake / "pscratch" / "ibucovf-removal-r1").mkdir()
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 6, out)
        self.assertTrue((self.fake / "pscratch" / "pet-x").exists())
        self.assertEqual(self.log.read_text() if self.log.exists() else "", "")

    def test_a_live_fenced_job_refuses_the_submit(self):
        (self.fake / "squeue.txt").write_text("99|ibuchi_x|RUNNING\n")
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 5, out)
        self.assertTrue((self.fake / "pscratch" / "pet-x").exists())

    def test_a_non_canonical_path_refuses_the_submit(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M, env_extra={"FAKE_REALPATH_FAIL": "1"})
        self.assertEqual(rc, 7, out)
        self.assertTrue((self.fake / "pscratch" / "pet-x").exists())

    def test_a_refused_test_only_writes_nothing(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M, env_extra={"FAKE_TESTONLY_FAIL": "1"})
        self.assertEqual(rc, 6, out)
        self.assertFalse((self.fake / "pscratch" / "ibucovf-removal-r1").exists())

    def test_fetch_of_an_unlogged_job_refuses(self):
        self.log.write_text("1 86400 ibucovf_remove\n")           # a log exists; this job is not in it
        rc, out = self.run_d("fetch", "4242", str(self.root / "f"), self.M)
        self.assertEqual(rc, 3, out)
        self.assertIn("not a logged ibucovf_remove submission", out)

    def test_fetch_of_a_failed_job_refuses(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 0, out)
        for st in ("FAILED|1:0", "CANCELLED|0:0", "COMPLETED|1:0"):
            (self.fake / "state" / "4242").write_text("4242|ibucovf_remove|%s|42|billing=0|xfer|m3246\n" % st)
            rc, out = self.run_d("fetch", "4242", str(self.root / ("f-" + st[:4])), self.M)
            self.assertEqual(rc, 7, st + out)

    def test_run_two_needs_run_ones_out(self):
        rc, out = self.run_d("submit", str(self.root / "s"), self.M)
        self.assertEqual(rc, 0, out)
        rc, out = self.run_d("fetch", "4242", str(self.root / "f"), self.M, env_extra={"IBUCOVF_REMOVE_RUN": "2"})
        self.assertEqual(rc, 3, out)
        self.assertIn("run 2 needs 1 earlier runs", out)

    def test_usage(self):
        rc, out = self.run_d("other")
        self.assertEqual(rc, 2)
        rc, out = self.run_d("submit", str(self.root / "s"), "abc")
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
