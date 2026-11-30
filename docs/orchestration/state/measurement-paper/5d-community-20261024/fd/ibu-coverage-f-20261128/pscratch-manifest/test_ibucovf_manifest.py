"""Tests of the pscratch removal manifest: the job, the local re-check, the config and the driver.

The driver runs under /bin/bash against a fake NERSC: fake ssh (paths rewritten into a temp tree, stdin untouched),
fake sacct/squeue/sbatch (the job runs synchronously, O_NOATIME patched in on macOS) and a fake ssh-keygen.
usage: OMP_NUM_THREADS=1 python3 -I -B test_ibucovf_manifest.py Job Check Config Driver
"""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibucovf_manifest_job as job  # noqa: E402
import ibucovf_manifest_check as chk  # noqa: E402

PKG = ("ibucovf_manifest_job.py", "ibucovf_manifest_check.py", "config.json", "ibucovf_manifest.template.sh",
       "make_driver.py")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def build(root, items, mutate=None):
    """A scratch area and a CFS copy with the PET preservation's manifests. ``items``: {name: {relpath: bytes or
    ('link', target)}}. Returns (src, cfs, config dict). ``mutate(src, cfs)`` runs after the manifests are made."""
    src, cfs = root / "scratch", root / "cfs"
    (cfs / "pet-studies" / "_preserve" / "manifests").mkdir(parents=True)
    src.mkdir()
    cfg_items = []
    mdir = cfs / "pet-studies" / "_preserve" / "manifests"
    for name, files in items.items():
        rows, links = [], []
        for base in (src, cfs / "pet-studies"):
            (base / name).mkdir()
        for rel, v in files.items():
            for base in (src, cfs / "pet-studies"):
                p = base / name / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(v, tuple):
                    os.symlink(v[1], p)
                else:
                    p.write_bytes(v)
            if isinstance(v, tuple):
                links.append("%s/%s\t%s" % (name, rel, v[1]))
            else:
                rows.append((("%s/%s" % (name, rel)), sha(v)))
        rows.sort(key=lambda r: r[0])
        man = "".join("%s  %s\n" % (h, p) for p, h in rows).encode()
        lnk = "".join(x + "\n" for x in sorted(links)).encode()
        for kind, data in (("sha256", man), ("links", lnk)):
            for side in ("src", "dst"):
                (mdir / ("%s.%s.%s" % (name, side, kind))).write_bytes(data)
        cfg_items.append({"name": name, "src_dir": str(src / name), "cfs_dir": str(cfs / "pet-studies" / name),
                          "manifest": str(mdir / (name + ".src.sha256")),
                          "manifest_twin": str(mdir / (name + ".dst.sha256")),
                          "links_list": str(mdir / (name + ".src.links")),
                          "links_twin": str(mdir / (name + ".dst.links")),
                          "prefix": name + "/", "manifest_sha256": sha(man), "files": len(rows), "links": len(links),
                          "unlisted": "problem"})
    if mutate:
        mutate(src, cfs / "pet-studies")
    return src, cfs / "pet-studies", {"src_area": str(src), "cfs_area": str(cfs), "items": cfg_items}


def build_sums(root, cfg, listed, unlisted, name="merged-x"):
    """Add an A-like item to ``cfg``: scratch <src>/deep/<name> holding ``listed`` and ``unlisted`` files, a CFS copy
    of both, and a basename SHA256SUMS (sorted, listed files only) beside the copy, as copy_stageC_inputs.sh made."""
    src = Path(cfg["src_area"]) / "deep" / name
    cfs = Path(cfg["cfs_area"]) / "stagec" / name
    for base in (src, cfs):
        base.mkdir(parents=True)
        for n, b in list(listed.items()) + list(unlisted.items()):
            (base / n).write_bytes(b)
    man = "".join("%s  %s\n" % (sha(b), n) for n, b in sorted(listed.items())).encode()
    (cfs / "SHA256SUMS").write_bytes(man)
    cfg["items"].append({"name": name, "src_dir": str(src), "cfs_dir": str(cfs), "manifest": str(cfs / "SHA256SUMS"),
                         "manifest_twin": None, "links_list": None, "links_twin": None, "prefix": "", "manifest_sha256": sha(man), "files": len(listed),
                         "links": 0, "unlisted": "hash-cfs"})
    return src, cfs


LISTED = {"run_A_0.root": b"A0" * 900, "run_A_1.root": b"A1" * 700, "run_B_0.root": b"B0" * 50}
UNLISTED = {"merge_A.log": b"merged A\n", "merge_B.log": b"merged B\n"}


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

    def run_job(self, mutate=None, items=ITEMS, cfg_edit=None, sums=None):
        src, cfs, cfg = build(self.root, items, mutate)
        if sums:
            s2, c2 = build_sums(self.root, cfg, LISTED, UNLISTED)
            sums(s2, c2)
        if cfg_edit:
            cfg_edit(cfg)
        cp = self.root / "config.json"
        cp.write_text(json.dumps(cfg))
        out = self.root / "out"
        out.mkdir()
        rc = job.main([str(cp), str(out)])
        return rc, out, cfg

    def _tamper(self, out, name, fn):
        p = out / name
        p.chmod(0o644)
        p.write_bytes(fn(p.read_bytes()))
        rows = []
        for n in sorted(os.listdir(out)):
            if n != "SHA256SUMS":
                rows.append("%s  %s\n" % (sha((out / n).read_bytes()), n))
        (out / "SHA256SUMS").chmod(0o644)
        (out / "SHA256SUMS").write_text("".join(rows))

    def summary(self, out):
        return {s["item"]: s for s in json.loads((out / "summary.json").read_text())["items"]}

    def probs(self, out, item):
        return [ln.split("\t")[:2] for ln in (out / (item + ".problems.tsv")).read_text().splitlines()]


class Job(Base):
    def test_identical_copy_is_eligible_with_counts(self):
        rc, out, _ = self.run_job()
        self.assertEqual(rc, 0)
        s = self.summary(out)
        self.assertEqual(s["pet-a"]["verdict"], "ELIGIBLE")
        self.assertEqual((s["pet-a"]["regular"], s["pet-a"]["links"], s["pet-a"]["other"]), (3, 2, 0))
        self.assertEqual(s["pet-a"]["non_dir_entries"], 5)          # the survey's count: regular + links
        self.assertEqual(s["pet-a"]["bytes"], 5004)
        self.assertEqual(s["pet-b"]["verdict"], "ELIGIBLE")

    def test_scratch_manifest_equals_the_cfs_manifest_bytes(self):
        rc, out, _ = self.run_job()
        self.assertEqual((out / "pet-a.scratch.sha256").read_bytes(), (out / "pet-a.cfs.manifest").read_bytes())

    def test_matches_a_real_sha256sum_listing(self):
        def regen(src, cfs):
            m = cfs / "_preserve" / "manifests" / "pet-b.src.sha256"
            r = subprocess.run(["sha256sum", "pet-b/only.dat"], cwd=src, capture_output=True, check=True)
            m.write_bytes(r.stdout)
        rc, out, cfg = self.run_job(mutate=regen, cfg_edit=lambda c: c["items"][1].update(
            manifest_sha256=sha((self.root / "cfs/pet-studies/_preserve/manifests/pet-b.src.sha256").read_bytes())))
        self.assertEqual(self.summary(out)["pet-b"]["verdict"], "ELIGIBLE")

    def test_hash_difference(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: (s / "pet-a/two.txt").write_bytes(b"TWO\n"))
        self.assertEqual(rc, 0)
        self.assertEqual(self.summary(out)["pet-a"]["verdict"], "INELIGIBLE")
        self.assertIn(["HASH_DIFF", "pet-a/two.txt"], self.probs(out, "pet-a"))
        self.assertEqual(self.summary(out)["pet-b"]["verdict"], "ELIGIBLE")

    def test_extra_scratch_file(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: (s / "pet-a/new.txt").write_bytes(b"n"))
        self.assertIn(["SCRATCH_ONLY", "pet-a/new.txt"], self.probs(out, "pet-a"))

    def test_missing_scratch_file(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: (s / "pet-a/two.txt").unlink())
        self.assertIn(["CFS_ONLY", "pet-a/two.txt"], self.probs(out, "pet-a"))

    def test_link_target_differs(self):
        def m(s, c):
            (s / "pet-a/lnk").unlink()
            os.symlink("two.txt", s / "pet-a/lnk")
        rc, out, _ = self.run_job(mutate=m)
        self.assertIn(["LINK_TARGET_DIFF", "pet-a/lnk"], self.probs(out, "pet-a"))

    def test_extra_and_missing_links(self):
        def m(s, c):
            os.symlink("two.txt", s / "pet-a/new-link")
            (s / "pet-a/abs").unlink()
        rc, out, _ = self.run_job(mutate=m)
        p = self.probs(out, "pet-a")
        self.assertIn(["LINK_SCRATCH_ONLY", "pet-a/new-link"], p)
        self.assertIn(["LINK_CFS_ONLY", "pet-a/abs"], p)

    def test_a_link_replacing_a_file(self):
        def m(s, c):
            (s / "pet-a/two.txt").unlink()
            os.symlink("x/one.bin", s / "pet-a/two.txt")
        rc, out, _ = self.run_job(mutate=m)
        p = self.probs(out, "pet-a")
        self.assertIn(["CFS_ONLY", "pet-a/two.txt"], p)          # a manifest file that is a link on scratch

    def test_other_file_type(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: os.mkfifo(s / "pet-a/fifo"))
        self.assertIn(["OTHER_TYPE", "pet-a/fifo"], self.probs(out, "pet-a"))
        self.assertEqual(self.summary(out)["pet-a"]["other"], 1)

    def test_cfs_copy_missing_a_file(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: (c / "pet-a/x/y/three").unlink())
        self.assertIn(["CFS_MISSING", "pet-a/x/y/three"], self.probs(out, "pet-a"))

    def test_cfs_copy_wrong_size(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: (c / "pet-a/two.txt").write_bytes(b"two!!\n"))
        self.assertIn(["CFS_HASH_DIFF", "pet-a/two.txt"], self.probs(out, "pet-a"))

    def test_cfs_copy_not_a_file(self):
        def m(s, c):
            (c / "pet-a/two.txt").unlink()
            (c / "pet-a/two.txt").mkdir()
        rc, out, _ = self.run_job(mutate=m)
        self.assertIn(["CFS_NOT_FILE", "pet-a/two.txt"], self.probs(out, "pet-a"))

    def test_cfs_link_missing_or_retargeted(self):
        def m(s, c):
            (c / "pet-a/lnk").unlink()
            os.symlink("two.txt", c / "pet-a/lnk")
            (c / "pet-a/abs").unlink()
        rc, out, _ = self.run_job(mutate=m)
        p = self.probs(out, "pet-a")
        self.assertIn(["CFS_LINK", "pet-a/lnk"], p)
        self.assertIn(["CFS_LINK", "pet-a/abs"], p)

    def test_cfs_manifest_digest_must_be_committed(self):
        rc, out, _ = self.run_job(cfg_edit=lambda c: c["items"][0].update(manifest_sha256="0" * 64))
        self.assertIn(["CFS_MANIFEST_DIGEST", "pet-a"], self.probs(out, "pet-a"))
        self.assertEqual(self.summary(out)["pet-a"]["verdict"], "INELIGIBLE")

    def test_committed_counts(self):
        rc, out, _ = self.run_job(cfg_edit=lambda c: c["items"][0].update(files=4, links=3))
        p = self.probs(out, "pet-a")
        self.assertIn(["CFS_MANIFEST_COUNT", "pet-a"], p)
        self.assertIn(["CFS_LINKS_COUNT", "pet-a"], p)

    def test_changed_before_the_open(self):
        real, done = job.hash_at, []

        def touchy(dfd, name, st_walk, flags):
            if name == "two.txt" and not done:
                done.append(1)
                fd = os.open(name, os.O_WRONLY | os.O_APPEND, dir_fd=dfd)
                os.write(fd, b"x")
                os.close(fd)
            return real(dfd, name, st_walk, flags)
        with mock.patch.object(job, "hash_at", touchy):
            rc, out, _ = self.run_job()
        self.assertIn(["CHANGED", "pet-a/two.txt"], self.probs(out, "pet-a"))

    def test_changed_during_the_read(self):
        real_read, done = os.read, []

        def r(fd, n):
            b = real_read(fd, n)
            if b == b"two\n" and not done:
                done.append(1)
                with open(self.root / "scratch/pet-a/two.txt", "ab") as f:
                    f.write(b"x")
            return b
        with mock.patch.object(job.os, "read", r):
            rc, out, _ = self.run_job()
        self.assertTrue(done)
        self.assertIn(["CHANGED", "pet-a/two.txt"], self.probs(out, "pet-a"))

    def test_changed_after_open(self):
        real_open, done = os.open, []

        def grow(path, flags, *a, **kw):
            fd = real_open(path, flags, *a, **kw)
            if str(path) == "one.bin" and not flags & os.O_WRONLY and not done:
                done.append(1)
                w = real_open(path, os.O_WRONLY | os.O_APPEND, dir_fd=kw["dir_fd"])
                os.write(w, b"z")
                os.close(w)
            return fd
        with mock.patch.object(job.os, "open", grow):
            rc, out, _ = self.run_job()
        self.assertTrue(done)
        self.assertIn(["CHANGED", "pet-a/x/one.bin"], self.probs(out, "pet-a"))

    def test_unreadable_file_is_a_problem(self):
        def m(s, c):
            (s / "pet-a/two.txt").chmod(0)
        rc, out, _ = self.run_job(mutate=m)
        try:
            self.assertIn(["READ_ERROR", "pet-a/two.txt"], self.probs(out, "pet-a"))
        finally:
            (self.root / "scratch/pet-a/two.txt").chmod(0o644)

    def test_files_are_opened_noatime_nofollow_readonly(self):
        mark = 1 << 30
        seen = []
        real_open = os.open

        def spy(path, flags, *a, **kw):
            seen.append((str(path), flags, kw.get("dir_fd")))
            return real_open(path, flags & ~mark, *a, **kw)
        src, cfs, cfg = build(self.root, ITEMS)
        cp = self.root / "c.json"
        cp.write_text(json.dumps(cfg))
        (self.root / "o").mkdir()
        with mock.patch.object(os, "O_NOATIME", mark, create=True), mock.patch.object(job.os, "open", spy):
            self.assertEqual(job.main([str(cp), str(self.root / "o")]), 0)
        traversal = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        names = set(str(Path(r).name) for its in ITEMS.values() for r in its) | {"pet-a", "pet-b", "x", "y"}
        tree = [(p, f) for p, f, d in seen if p in names or p.endswith((".sha256", ".links"))]
        self.assertTrue(tree)
        for p, f, d in seen:
            if p == "/" or f == traversal:
                self.assertFalse(f & os.O_WRONLY, p)          # an ancestor on the way down: never written, read
                continue
        for p, f in tree:
            if p in names or p.endswith((".src.sha256", ".src.links", ".dst.sha256", ".dst.links")):
                self.assertEqual(f & (mark | os.O_NOFOLLOW), mark | os.O_NOFOLLOW, p)
        dirs = sorted(p for p, f in tree if f & os.O_DIRECTORY and f & mark)
        self.assertEqual(dirs, sorted(["pet-a", "pet-b"] * 4 + ["x", "y"] * 4))     # two sides, two walks each
        self.assertEqual(sum(1 for p, f in tree if p == "two.txt"), 2)    # the scratch file and its CFS copy
        self.assertEqual(sum(1 for p, f in tree if p == "only.dat"), 2)
        self.assertFalse([p for p, f, d in seen if f & os.O_WRONLY and d is None])   # outputs only via out/'s fd

    def test_no_noatime_refuses(self):
        self.p.stop()
        had, saved = hasattr(os, "O_NOATIME"), getattr(os, "O_NOATIME", None)
        try:
            if had:
                delattr(os, "O_NOATIME")
            with self.assertRaises(job.Refuse):
                job.noatime_flags()
            src, cfs, cfg = build(self.root, ITEMS)
            cp = self.root / "c.json"
            cp.write_text(json.dumps(cfg))
            (self.root / "o").mkdir()
            self.assertEqual(job.main([str(cp), str(self.root / "o")]), 7)
        finally:
            if had:
                os.O_NOATIME = saved
            self.p.start()

    def test_nothing_on_scratch_or_cfs_changes(self):
        src, cfs, cfg = build(self.root, ITEMS)

        def snap():
            out = {}
            for base in (src, cfs):
                for dp, dn, fn in os.walk(base):
                    for n in dn + fn:
                        p = os.path.join(dp, n)
                        st = os.lstat(p)
                        out[p] = (st.st_mode, st.st_size, st.st_mtime_ns,
                                  open(p, "rb").read() if stat.S_ISREG(st.st_mode) else os.readlink(p)
                                  if stat.S_ISLNK(st.st_mode) else None)
            return out
        before = snap()
        cp = self.root / "c.json"
        cp.write_text(json.dumps(cfg))
        (self.root / "o").mkdir()
        self.assertEqual(job.main([str(cp), str(self.root / "o")]), 0)
        self.assertEqual(snap(), before)

    def test_out_must_be_empty(self):
        src, cfs, cfg = build(self.root, ITEMS)
        cp = self.root / "c.json"
        cp.write_text(json.dumps(cfg))
        (self.root / "o").mkdir()
        (self.root / "o" / "stale").write_text("x")
        self.assertEqual(job.main([str(cp), str(self.root / "o")]), 7)

    def test_sums_written_last_and_complete(self):
        rc, out, _ = self.run_job()
        names = sorted(os.listdir(out))
        sums = (out / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(sorted(ln[66:] for ln in sums), sorted(set(names) - {"SHA256SUMS"}))
        for ln in sums:
            self.assertEqual(sha((out / ln[66:]).read_bytes()), ln[:64])

    def test_a_refusal_leaves_no_sums(self):
        def bad(src, cfs):
            (cfs / "_preserve/manifests/pet-b.src.sha256").write_bytes(b"\\" + b"0" * 64 + b"  pet-b/x\n")
        rc, out, _ = self.run_job(mutate=bad)
        self.assertEqual(rc, 7)
        self.assertFalse((out / "SHA256SUMS").exists())

    def test_missing_scratch_item_is_a_read_error(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: shutil.rmtree(s / "pet-b"))
        self.assertEqual(rc, 0)
        self.assertIn(["READ_ERROR", "pet-b"], self.probs(out, "pet-b"))
        self.assertEqual(self.summary(out)["pet-b"]["verdict"], "INELIGIBLE")

    def test_symlinked_item_is_a_read_error(self):
        def m(s, c):
            shutil.rmtree(s / "pet-b")
            os.symlink(c / "pet-b", s / "pet-b")
        rc, out, _ = self.run_job(mutate=m)
        self.assertIn(["READ_ERROR", "pet-b"], self.probs(out, "pet-b"))

    def test_cfs_same_length_rewrite(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: (c / "pet-a/two.txt").write_bytes(b"TWO\n"))
        self.assertIn(["CFS_HASH_DIFF", "pet-a/two.txt"], self.probs(out, "pet-a"))
        self.assertEqual(self.summary(out)["pet-a"]["verdict"], "INELIGIBLE")

    def test_cfs_directory_replaced_by_a_symlink(self):
        def m(s, c):
            shutil.copytree(c / "pet-a/x", self.root / "elsewhere", symlinks=True)
            shutil.rmtree(c / "pet-a/x")
            os.symlink(self.root / "elsewhere", c / "pet-a/x")
        rc, out, _ = self.run_job(mutate=m)
        p = self.probs(out, "pet-a")
        self.assertIn(["DIR_SCRATCH_ONLY", "pet-a/x"], p)
        self.assertIn(["CFS_MISSING", "pet-a/x/one.bin"], p)

    def test_empty_directories_on_either_side(self):
        def m(s, c):
            (s / "pet-a/empty-s").mkdir()
            (c / "pet-a/empty-c").mkdir()
        rc, out, _ = self.run_job(mutate=m)
        p = self.probs(out, "pet-a")
        self.assertIn(["DIR_SCRATCH_ONLY", "pet-a/empty-s"], p)
        self.assertIn(["DIR_CFS_ONLY", "pet-a/empty-c"], p)

    def test_directory_replaced_between_listing_and_open(self):
        real_open, done = os.open, []

        def swap(path, flags, *a, **kw):
            if str(path) == "x" and flags & os.O_DIRECTORY and kw.get("dir_fd") is not None and not done:
                done.append(1)
                os.rename("x", "x-old", src_dir_fd=kw["dir_fd"], dst_dir_fd=kw["dir_fd"])
                os.mkdir("x", dir_fd=kw["dir_fd"])
            return real_open(path, flags, *a, **kw)
        with mock.patch.object(job.os, "open", swap):
            rc, out, _ = self.run_job()
        self.assertTrue(done)
        self.assertIn(["CHANGED", "pet-a/x"], self.probs(out, "pet-a"))

    def test_symlinked_ancestor_is_a_read_error(self):
        def edit(c):
            os.symlink(self.root / "scratch", self.root / "alias")
            c["src_area"] = str(self.root)
            c["items"][0]["src_dir"] = str(self.root / "alias" / "pet-a")
        rc, out, _ = self.run_job(cfg_edit=edit)
        self.assertIn(["READ_ERROR", "pet-a"], self.probs(out, "pet-a"))
        self.assertEqual(self.summary(out)["pet-b"]["verdict"], "ELIGIBLE")

    def test_a_manifest_behind_a_symlinked_ancestor_refuses(self):
        def edit(c):
            os.symlink(self.root / "cfs", self.root / "cfs-alias")
            c["cfs_area"] = str(self.root)
            c["items"][1]["manifest"] = c["items"][1]["manifest"].replace(str(self.root / "cfs"), str(self.root / "cfs-alias"))
        rc, out, _ = self.run_job(cfg_edit=edit)
        self.assertEqual(rc, 7)
        self.assertFalse((out / "SHA256SUMS").exists())

    def test_link_list_twin_differs(self):
        def m(s, c):
            (c / "_preserve/manifests/pet-a.dst.links").write_bytes(b"pet-a/lnk\tother\npet-a/abs\t/elsewhere/none\n")
        rc, out, _ = self.run_job(mutate=m)
        self.assertIn(["LINKS_TWIN", "pet-a"], self.probs(out, "pet-a"))

    def test_manifest_twin_differs(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: (c / "_preserve/manifests/pet-b.dst.sha256").write_bytes(b""))
        self.assertIn(["MANIFEST_TWIN", "pet-b"], self.probs(out, "pet-b"))

    def test_a_failed_rewalk_is_walk_changed(self):
        real = job.walk

        def flaky(top, flags, hashing):
            out = real(top, flags, hashing)
            if not hashing and top.endswith("scratch/pet-a"):
                out["x/y"][4] = "READ_ERROR listing: injected"
            return out
        with mock.patch.object(job, "walk", flaky):
            rc, out, _ = self.run_job()
        self.assertIn(["WALK_CHANGED", "pet-a/x/y"], self.probs(out, "pet-a"))

    def test_a_path_in_both_lists(self):
        def m(s, c):
            for side in ("src", "dst"):
                f = c / ("_preserve/manifests/pet-a.%s.links" % side)
                f.write_bytes(f.read_bytes() + b"pet-a/two.txt\tx\n")

        def edit(cfg):
            cfg["items"][0]["links"] = 3
        rc, out, _ = self.run_job(mutate=m, cfg_edit=edit)
        self.assertIn(["LIST_CONFLICT", "pet-a/two.txt"], self.probs(out, "pet-a"))
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 8)

    def test_special_names_refuse_the_job(self):
        for bad in ("ta\tb", "nl\nb", "back\\slash"):
            with tempfile.TemporaryDirectory() as td:
                self.root = Path(os.path.realpath(td))
                rc, out, _ = self.run_job(mutate=lambda s, c, bad=bad: (s / "pet-a/x" / bad).write_bytes(b"t"))
                self.assertEqual(rc, 7, bad)
                self.assertFalse((out / "SHA256SUMS").exists(), bad)

    def test_an_escape_collision_cannot_hide_a_file(self):
        def m(s, c):
            (s / "pet-a/foo\t").write_bytes(b"hidden")
            (s / "pet-a/foo\\t").mkdir()
            (c / "pet-a/foo\\t").mkdir()
        rc, out, _ = self.run_job(mutate=m)
        self.assertEqual(rc, 7)
        self.assertFalse((out / "SHA256SUMS").exists())

    def test_a_link_target_with_a_tab_refuses(self):
        def m(s, c):
            for b in (s, c):
                os.symlink("a\tb", b / "pet-a/tablink")
        rc, out, _ = self.run_job(mutate=m)
        self.assertEqual(rc, 7)

    def test_out_behind_a_symlinked_ancestor_refuses(self):
        src, cfs, cfg = build(self.root, ITEMS)
        cp = self.root / "c.json"
        cp.write_text(json.dumps(cfg))
        (self.root / "real").mkdir()
        (self.root / "real" / "o").mkdir()
        os.symlink(self.root / "real", self.root / "alias")
        self.assertEqual(job.main([str(cp), str(self.root / "alias" / "o")]), 7)
        self.assertEqual(os.listdir(self.root / "real" / "o"), [])

    def test_cfs_extra_file(self):
        rc, out, _ = self.run_job(mutate=lambda s, c: (c / "pet-a/extra").write_bytes(b"e"))
        self.assertIn(["CFS_EXTRA", "pet-a/extra"], self.probs(out, "pet-a"))

    def test_file_created_after_its_directory_was_listed(self):
        real, done = job.hash_at, []

        def late(dfd, name, st_walk, flags):
            if name == "one.bin" and not done:
                done.append(1)
                fd = os.open("late.txt", os.O_WRONLY | os.O_CREAT, 0o644, dir_fd=dfd)
                os.close(fd)
            return real(dfd, name, st_walk, flags)
        with mock.patch.object(job, "hash_at", late):
            rc, out, _ = self.run_job()
        p = self.probs(out, "pet-a")
        self.assertIn(["WALK_CHANGED", "pet-a/x/late.txt"], p)

    def test_python_version_gate(self):
        with mock.patch.object(job, "MIN_PY", (99, 0)):
            self.assertEqual(job.main(["a", "b"]), 3)

    def test_usage(self):
        self.assertEqual(job.main(["only-one"]), 2)

    def test_parse_manifest_refusals(self):
        h = "a" * 64
        for bad in (h + "  x", h + " x\n", "\\" + h + "  x\n", "zz  x\n", h + "  x\n" + h + "  x\n", h + "  \n"):
            with self.assertRaises(job.Refuse, msg=bad):
                job.parse_manifest(bad.encode())
        self.assertEqual(job.parse_manifest(b""), {})
        self.assertEqual(job.parse_manifest((h + "  a b\n").encode()), {"a b": h})

    def test_parse_links_refusals(self):
        for bad in ("a\tb", "nolink\n", "\tt\n", "a\tb\na\tc\n"):
            with self.assertRaises(job.Refuse, msg=bad):
                job.parse_links(bad.encode())
        self.assertEqual(job.parse_links(b"a\t\n"), {"a": ""})


class Config(Base):
    def test_the_bound_config_carries_the_committed_digests(self):
        tsv = REPO_TSV.read_text().splitlines()
        rows = {r.split("\t")[0]: r.split("\t") for r in tsv[1:]}
        cfg = job.load_config(str(HERE / "config.json"))
        self.assertEqual((cfg["src_area"], cfg["cfs_area"]), ("/pscratch/sd/j/josephrb", "/global/cfs/cdirs/m3246/josephrb"))
        names = [i["name"] for i in cfg["items"]]
        self.assertEqual(names, ["pet-final-design-20260925", "pet-improvement-20260922",
                                 "active_universe_5d_standard_merged"])
        links = {"pet-final-design-20260925": 62, "pet-improvement-20260922": 44}      # preserve_59411014.out
        pet = "/global/cfs/cdirs/m3246/josephrb/pet-studies-20261006"
        for it in cfg["items"][:2]:
            n = it["name"]
            self.assertEqual(it, {"name": n, "src_dir": "/pscratch/sd/j/josephrb/" + n, "cfs_dir": pet + "/" + n,
                                  "manifest": pet + "/_preserve/manifests/" + n + ".src.sha256",
                                  "manifest_twin": pet + "/_preserve/manifests/" + n + ".dst.sha256",
                                  "links_list": pet + "/_preserve/manifests/" + n + ".src.links",
                                  "links_twin": pet + "/_preserve/manifests/" + n + ".dst.links", "prefix": n + "/",
                                  "manifest_sha256": rows[n][1], "files": int(rows[n][2]), "links": links[n],
                                  "unlisted": "problem"})
        a = cfg["items"][2]
        src = REPO_SUMS.read_bytes()
        self.assertEqual(REPO_SUMS_DST.read_bytes(), src)               # the copy's destination list equals its source's
        cdir = "/global/cfs/cdirs/m3246/josephrb/2d-closeout-stageC-inputs-20261012/active_universe_5d_standard_merged"
        self.assertEqual(a, {"name": "active_universe_5d_standard_merged",
                             "src_dir": "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/active_universe_5d/standard/merged",
                             "cfs_dir": cdir, "manifest": cdir + "/SHA256SUMS", "manifest_twin": None,
                             "links_list": None, "links_twin": None, "prefix": "",
                             "manifest_sha256": sha(src), "files": len(src.splitlines()), "links": 0,
                             "unlisted": "hash-cfs"})
        self.assertEqual(a["files"], 10)
        self.assertEqual(a["manifest_sha256"], "73775251f377a35b86c5d9433d1db63d65267525b9261f773064a1e9d17764f6")

    def test_config_refusals(self):
        it0 = {"name": "x", "src_dir": "/s/x", "cfs_dir": "/c/x", "manifest": "/c/m.sha256", "manifest_twin": None,
               "links_list": None, "links_twin": None,
               "prefix": "x/", "manifest_sha256": "a" * 64, "files": 1, "links": 0, "unlisted": "problem"}
        good = {"src_area": "/s", "cfs_area": "/c", "items": [it0]}

        def item(**kw):
            return dict(good, items=[dict(it0, **kw)])
        bads = [dict(good, extra=1), dict(good, items=[]), dict(good, src_area="rel"), dict(good, cfs_area="/c/../d"),
                dict(good, src_area="/"), item(name="../x"), item(name="a/b"), item(manifest_sha256="A" * 64),
                item(files=-1), item(links="0"), item(more=1), dict(good, items=[it0, it0]),
                item(src_dir="/s"), item(src_dir="/elsewhere/x"), item(src_dir="/s/x/../y"), item(cfs_dir="/s/x"),
                item(manifest="/s/m"), item(links_list="/s/l"), item(links=2), item(prefix="x"), item(prefix="../"),
                item(prefix="a/b/"), item(unlisted="ignore"), item(links_twin="/c/t"), item(manifest_twin="/s/t"),
                dict(good, items=[it0, dict(it0, name="y", src_dir="/s/x/sub")])]
        for b in bads:
            p = self.root / "c.json"
            p.write_text(json.dumps(b))
            with self.assertRaises(job.Refuse, msg=json.dumps(b)):
                job.load_config(str(p))
        p = self.root / "c.json"
        p.write_text(json.dumps(good))
        job.load_config(str(p))
        p.write_text(json.dumps(item(prefix="", links_list="/c/l", links=3, unlisted="hash-cfs")))
        job.load_config(str(p))


class Sums(Base):
    """The A-like item: a basename SHA256SUMS beside the CFS copy, unlisted logs matched by hashing the CFS copy."""

    def test_eligible_with_unlisted_logs_matched(self):
        rc, out, _ = self.run_job(sums=lambda s, c: None)
        self.assertEqual(rc, 0)
        s = self.summary(out)["merged-x"]
        self.assertEqual((s["verdict"], s["regular"], s["unlisted_matched"], s["links"]), ("ELIGIBLE", 5, 2, 0))
        self.assertEqual(len((out / "merged-x.unlisted.tsv").read_text().splitlines()), 2)
        self.assertEqual((out / "merged-x.cfs.links").read_bytes(), b"")

    def test_unlisted_log_differs_on_cfs(self):
        rc, out, _ = self.run_job(sums=lambda s, c: (c / "merge_A.log").write_bytes(b"merged a\n"))
        self.assertIn(["UNLISTED_DIFF", "merge_A.log"], self.probs(out, "merged-x"))

    def test_unlisted_log_missing_or_not_a_file_on_cfs(self):
        def m(s, c):
            (c / "merge_A.log").unlink()
            (c / "merge_B.log").unlink()
            (c / "merge_B.log").mkdir()
        rc, out, _ = self.run_job(sums=m)
        p = self.probs(out, "merged-x")
        self.assertIn(["CFS_MISSING", "merge_A.log"], p)
        self.assertIn(["CFS_NOT_FILE", "merge_B.log"], p)

    def test_unlisted_log_resized_on_cfs(self):
        rc, out, _ = self.run_job(sums=lambda s, c: (c / "merge_A.log").write_bytes(b"merged A, longer\n"))
        self.assertIn(["UNLISTED_DIFF", "merge_A.log"], self.probs(out, "merged-x"))

    def test_manifest_inside_the_cfs_directory_is_skipped(self):
        rc, out, _ = self.run_job(sums=lambda s, c: None)
        self.assertNotIn("SHA256SUMS", (out / "merged-x.cfs.entries.tsv").read_text())
        self.assertEqual(self.summary(out)["merged-x"]["cfs_regular"], 5)

    def test_problem_policy_makes_unlisted_scratch_only(self):
        def edit(c):
            c["items"][-1]["unlisted"] = "problem"
        rc, out, _ = self.run_job(sums=lambda s, c: None, cfg_edit=edit)
        self.assertIn(["SCRATCH_ONLY", "merge_A.log"], self.probs(out, "merged-x"))
        self.assertEqual((out / "merged-x.unlisted.tsv").read_bytes(), b"")

    def test_listed_file_differs_and_cfs_copy_missing(self):
        def m(s, c):
            (s / "run_B_0.root").write_bytes(b"b0" * 50)
            (c / "run_A_1.root").unlink()
        rc, out, _ = self.run_job(sums=m)
        p = self.probs(out, "merged-x")
        self.assertIn(["HASH_DIFF", "run_B_0.root"], p)
        self.assertIn(["CFS_MISSING", "run_A_1.root"], p)

    def test_a_link_on_scratch_is_a_problem(self):
        rc, out, _ = self.run_job(sums=lambda s, c: os.symlink("run_A_0.root", s / "alias.root"))
        self.assertIn(["LINK_SCRATCH_ONLY", "alias.root"], self.probs(out, "merged-x"))

    def test_manifest_key_outside_the_prefix(self):
        def edit(c):
            c["items"][0]["prefix"] = "pet-b/"
        rc, out, _ = self.run_job(cfg_edit=edit)
        p = self.probs(out, "pet-a")
        self.assertIn("MANIFEST_PATH", [k for k, _ in p])
        self.assertEqual(self.summary(out)["pet-a"]["verdict"], "INELIGIBLE")

    def test_every_cfs_file_is_hashed(self):
        rc, out, _ = self.run_job(sums=lambda s, c: None)
        cfs_sums = (out / "merged-x.cfs.sha256").read_text().splitlines()
        self.assertEqual(sorted(ln[66:] for ln in cfs_sums), sorted(list(LISTED) + list(UNLISTED)))

    def test_check_agrees_and_catches_a_forged_unlisted_row(self):
        rc, out, cfg = self.run_job(sums=lambda s, c: None)
        cp = str(self.root / "config.json")
        self.assertEqual(chk.main([cp, str(out)]), 0)
        self._tamper(out, "merged-x.unlisted.tsv", lambda b: b.replace(b"merge_B.log", b"run_A_0.root"))
        self.assertEqual(chk.main([cp, str(out)]), 7)

    def test_check_agrees_on_an_unlisted_difference(self):
        rc, out, cfg = self.run_job(sums=lambda s, c: (c / "merge_A.log").write_bytes(b"merged a\n"))
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 8)

    def test_check_refuses_an_unlisted_row_with_another_digest(self):
        rc, out, cfg = self.run_job(sums=lambda s, c: None)
        z = "0" * 64

        def swap(b):
            ln = b.decode().splitlines()
            k = ln[0].split("\t")[0]
            return ("\n".join(["%s\t%s\t%s" % (k, z, z)] + ln[1:]) + "\n").encode()
        self._tamper(out, "merged-x.unlisted.tsv", swap)
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_check_refuses_an_unlisted_row_for_a_listed_file(self):
        rc, out, cfg = self.run_job(sums=lambda s, c: None)
        h = sha(LISTED["run_A_0.root"])
        self._tamper(out, "merged-x.unlisted.tsv", lambda b: b + ("run_A_0.root\t%s\t%s\n" % (h, h)).encode())
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_check_refuses_unlisted_rows_under_the_problem_policy(self):
        def edit(c):
            c["items"][-1]["unlisted"] = "problem"
        rc, out, cfg = self.run_job(sums=lambda s, c: None, cfg_edit=edit)
        h = sha(UNLISTED["merge_A.log"])
        self._tamper(out, "merged-x.unlisted.tsv", lambda b: ("merge_A.log\t%s\t%s\n" % (h, h)).encode())
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_a_changed_in_directory_manifest(self):
        real = job.read_small

        def stale(path, flags, limit=1 << 31, anchored=False):
            data = real(path, flags, limit, anchored)
            if str(path).endswith("/merged-x/SHA256SUMS"):
                with open(path, "ab") as f:              # the in-directory manifest changes after it was read
                    f.write(b"0" * 64 + b"  extra\n")
            return data
        with mock.patch.object(job, "read_small", stale):
            rc, out, _ = self.run_job(sums=lambda s, c: None)
        self.assertEqual(rc, 0)
        self.assertIn(["MANIFEST_CHANGED", "merged-x"], self.probs(out, "merged-x"))

    def test_check_binds_the_summary_paths(self):
        rc, out, cfg = self.run_job(sums=lambda s, c: None)
        self._tamper(out, "summary.json", lambda b: json.dumps({"items": [
            dict(x, src_dir="/elsewhere") if x["item"] == "merged-x" else x for x in json.loads(b)["items"]]}).encode())
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_check_refuses_a_dropped_unlisted_row(self):
        rc, out, cfg = self.run_job(sums=lambda s, c: None)
        self._tamper(out, "merged-x.unlisted.tsv", lambda b: b.splitlines(True)[0])
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)


class Check(Base):
    def test_agrees_on_eligible(self):
        rc, out, cfg = self.run_job()
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 0)

    def test_agrees_on_ineligible(self):
        rc, out, cfg = self.run_job(mutate=lambda s, c: (s / "pet-a/two.txt").write_bytes(b"TWO\n"))
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 8)

    def test_agrees_on_a_digest_problem(self):
        rc, out, cfg = self.run_job(cfg_edit=lambda c: c["items"][0].update(manifest_sha256="0" * 64))
        cp = self.root / "config.json"
        self.assertEqual(chk.main([str(cp), str(out)]), 8)

    def test_carries_over_remote_problems(self):
        rc, out, cfg = self.run_job(mutate=lambda s, c: (c / "pet-a/x/y/three").unlink())
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 8)

    def test_hidden_cfs_hash_difference_refuses(self):
        """A job that claims ELIGIBLE while its own cfs.sha256 shows another digest is caught by the re-check."""
        rc, out, cfg = self.run_job()
        z = "0" * 64
        self._tamper(out, "pet-a.cfs.sha256", lambda b: b"".join(
            (z.encode() + ln[64:] + b"\n") if ln.endswith(b"two.txt") else ln + b"\n" for ln in b.splitlines()))
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_hidden_scratch_dir_refuses(self):
        rc, out, cfg = self.run_job()
        self._tamper(out, "pet-a.entries.tsv", lambda b: b + b"d\tpet-a/ghost\t0\t0\t\n")
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_hidden_dir_difference_refuses(self):
        rc, out, cfg = self.run_job()
        self._tamper(out, "pet-a.cfs.entries.tsv", lambda b: b + b"d\tpet-a/ghost\t0\t0\t\n")
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_tampered_file_without_new_sums_refuses(self):
        rc, out, cfg = self.run_job()
        p = out / "pet-a.scratch.sha256"
        p.chmod(0o644)
        p.write_bytes(p.read_bytes() + b"")
        p.write_bytes(p.read_bytes().replace(b"pet-a/two.txt", b"pet-a/twx.txt"))
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_extra_or_missing_file_refuses(self):
        rc, out, cfg = self.run_job()
        (out / "stray").write_text("x")
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)
        (out / "stray").unlink()
        os.unlink(out / "pet-b.entries.tsv")
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_hidden_hash_difference_refuses(self):
        """A job that dropped a HASH_DIFF from problems.tsv (and claimed ELIGIBLE) is caught by the re-check."""
        rc, out, cfg = self.run_job(mutate=lambda s, c: (s / "pet-a/two.txt").write_bytes(b"TWO\n"))
        self._tamper(out, "pet-a.problems.tsv", lambda b: b"")
        self._tamper(out, "summary.json", lambda b: json.dumps({"items": [
            dict(s, verdict="ELIGIBLE", problems=0) if s["item"] == "pet-a" else s
            for s in json.loads(b)["items"]]}).encode())
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_wrong_cfs_manifest_copy_refuses(self):
        rc, out, cfg = self.run_job()
        self._tamper(out, "pet-a.cfs.manifest", lambda b: b.replace(b"two.txt", b"twx.txt"))
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_summary_count_mismatch_refuses(self):
        rc, out, cfg = self.run_job()
        self._tamper(out, "summary.json", lambda b: json.dumps({"items": [
            dict(s, links=s["links"] + 1) for s in json.loads(b)["items"]]}).encode())
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_summary_problem_count_must_match(self):
        rc, out, cfg = self.run_job(mutate=lambda s, c: (s / "pet-a/two.txt").write_bytes(b"TWO\n"))
        self._tamper(out, "summary.json", lambda b: json.dumps({"items": [
            dict(x, problems=x["problems"] + 1) if x["item"] == "pet-a" else x for x in json.loads(b)["items"]]}).encode())
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_unread_files_need_a_problem_row(self):
        rc, out, cfg = self.run_job()
        self._tamper(out, "pet-a.scratch.sha256", lambda b: b"".join(
            ln + b"\n" for ln in b.splitlines() if not ln.endswith(b"two.txt")))
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_items_must_be_the_configs(self):
        rc, out, cfg = self.run_job()
        self._tamper(out, "summary.json", lambda b: json.dumps({"items": json.loads(b)["items"][:1]}).encode())
        self.assertEqual(chk.main([str(self.root / "config.json"), str(out)]), 7)

    def test_usage(self):
        self.assertEqual(chk.main([]), 2)


REPO = HERE.parents[7] if len(HERE.parents) > 7 and (HERE.parents[7] / "nd-unfolding").is_dir() else None
REPO_TSV = (REPO or HERE) / "nd-unfolding/pet/final_design/resources/preservation-cfs-20261006/manifest_digests.tsv"
REPO_SUMS = (REPO or HERE) / "docs/orchestration/state/2d-closeout/stageB/diagnostics/copy/SHA256SUMS.active.src"
REPO_SUMS_DST = (REPO or HERE) / "docs/orchestration/state/2d-closeout/stageB/diagnostics/copy/SHA256SUMS.active.dst"
IBUCOVF = HERE.parent

FAKE_SSH = r"""#!/bin/bash
# fake ssh: the last argument is the remote command; NERSC paths are rewritten into the fake tree (stdin untouched)
while [ $# -gt 1 ]; do shift; done; cmd=$1
echo "$cmd" >> "$FAKE/ssh.log"
[ -n "${FAKE_SSH_FAIL:-}" ] && case "$cmd" in *"$FAKE_SSH_FAIL"*) exit 255 ;; esac
cmd=${cmd//\/pscratch\/sd\/j\/josephrb/$FAKE/pscratch}
cmd=${cmd//\/global\/cfs\/cdirs\/m3246\/josephrb/$FAKE/cfs}
pp="PATH=/usr/bin:/bin"; cmd=${cmd//"$pp"/PATH=$FAKE/bin:/usr/bin:/bin}      # the wrapper's env -i PATH, fakes first
keep=" COPYFILE_DISABLE=1"                  # the fakes' own settings must survive the wrapper's env -i (macOS tar: no ._)
for v in FAKE FAKE_REALPATH_FAIL FAKE_SBATCH_OUT FAKE_TESTONLY_FAIL; do
  eval "x=\${$v-}"; [ -n "$x" ] && keep="$keep $v=$(printf %q "$x")"
done
hh="HOME=/tmp "; cmd=${cmd//"$hh"/HOME=/tmp$keep }
export COPYFILE_DISABLE=1                           # macOS tar: no AppleDouble ._ members (GNU tar has none)
PATH=$FAKE/bin:$PATH exec /bin/bash -c "$cmd"
"""
FAKE_SACCT = r"""#!/bin/bash
for a in "$@"; do [ "$prev" = -j ] && jid=$a; prev=$a; done
if [ -n "$jid" ]; then cat "$FAKE/state/$jid" 2>/dev/null; else cat "$FAKE/sacct.txt" 2>/dev/null; fi
exit 0
"""
FAKE_SQUEUE = "#!/bin/bash\ncat \"$FAKE/squeue.txt\" 2>/dev/null; exit 0\n"
FAKE_SBATCH = r"""#!/bin/bash
# fake sbatch --parsable FILE: runs the job now; production paths and the python line are swapped for the harness
for f in "$@"; do :; done; jid=4242
if [ "$1" = --test-only ]; then
  cat > "$FAKE/test-only.sbatch"
  [ -n "${FAKE_TESTONLY_FAIL:-}" ] && { echo "sbatch: error: Invalid qos specification" >&2; exit 1; }
  echo "sbatch: Job 4241 to start at 2026-11-30T06:00:00 using 1 processors on nodes login" >&2; exit 0
fi
[ -n "${FAKE_SBATCH_OUT:-}" ] && { echo "$FAKE_SBATCH_OUT"; exit 0; }
s=$(cat "$f")
s=${s//\/pscratch\/sd\/j\/josephrb/$FAKE/pscratch}
s=${s//\/global\/cfs\/cdirs\/m3246\/josephrb/$FAKE/cfs}
p1="exec env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 2 -n 7 /usr/bin/python3 -I -B"; r1="exec python3 -I -B $FAKE/harness.py"
p2="/usr/bin/python3 -V"; r2="python3 -V"           # bash 3.2: a pattern holding '/' must come from a variable
p3="export PATH=/usr/bin:/bin"; r3="export PATH=$FAKE/bin:/usr/bin:/bin"
s=${s//"$p3"/$r3}
s=${s//"$p1"/$r1}
s=${s//"$p2"/$r2}
case "$s" in *"$p1"*|*"$p2"*|*/usr/bin/python3*) echo "fake sbatch: the swap failed" >&2; exit 98 ;; esac
o=$(printf '%s\n' "$s" | sed -n 's/^#SBATCH -o //p'); o=${o//%j/$jid}
e=$(printf '%s\n' "$s" | sed -n 's/^#SBATCH -e //p'); e=${e//%j/$jid}
printf '%s\n' "$s" > "$FAKE/run.sh"
PATH=$FAKE/bin:$PATH /bin/bash "$FAKE/run.sh" > "$o" 2> "$e"; rc=$?
if [ "$rc" = 0 ]; then st="COMPLETED|0:0"; else st="FAILED|$rc:0"; fi
echo "$jid|ibucovf_manifest|$st|42|billing=0|xfer|m3246" > "$FAKE/state/$jid"
echo "$jid"
"""
HARNESS = r"""import json, os, sys
os.O_NOATIME = 0                         # macOS has none; the production host's flag is tested in Job
cfg, out = sys.argv[-2], sys.argv[-1]
fake = os.environ.get("FAKE") or os.path.dirname(os.path.abspath(__file__))
text = open(cfg).read().replace("/pscratch/sd/j/josephrb", fake + "/pscratch")
text = text.replace("/global/cfs/cdirs/m3246/josephrb", fake + "/cfs")
tmp = os.path.join(fake, "harness-config.json")
open(tmp, "w").write(text)
sys.path.insert(0, os.path.dirname(cfg))
import ibucovf_manifest_job as j
real_item = j.check_item


def item(it, flags, emit):                   # the summary names the production paths, as on NERSC
    r = real_item(it, flags, emit)
    for k in ("src_dir", "cfs_dir"):
        r[k] = r[k].replace(fake + "/pscratch", "/pscratch/sd/j/josephrb").replace(
            fake + "/cfs", "/global/cfs/cdirs/m3246/josephrb")
    return r
j.check_item = item
sys.exit(j.main([tmp, out]))
"""
FAKE_KEYGEN = "#!/bin/bash\necho '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'\n"
FAKE_REALPATH = r"""#!/usr/bin/env python3
# GNU realpath -e PATH: the canonical path of an existing PATH, else exit 1
import os, sys
if os.environ.get("FAKE_REALPATH_FAIL") or sys.argv[1:2] != ["-e"] or not os.path.exists(sys.argv[2]):
    sys.exit(1)
print(os.path.realpath(sys.argv[2]))
"""
FAKE_SHA256SUM = r"""#!/usr/bin/env python3
# GNU coreutils' sha256sum, as far as the job script uses it: FILE... or -c [--strict] [--quiet] [FILE|-]
import hashlib, sys
a = sys.argv[1:]
h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
if a and a[0] == "-c":
    opts = [x for x in a[1:] if x.startswith("--")]
    if set(opts) - {"--strict", "--quiet"}:
        sys.exit(2)
    rest = [x for x in a[1:] if not x.startswith("--")] or ["-"]
    lines = (sys.stdin if rest[0] == "-" else open(rest[0])).read().splitlines()
    bad = [ln for ln in lines if len(ln) < 67 or ln[64:66] != "  " or h(ln[66:]) != ln[:64]]
    sys.exit(1 if bad or not lines else 0)
for p in a:
    print("%s  %s" % (h(p), p))
"""


@unittest.skipUnless(REPO, "needs the repository layout")
class Driver(unittest.TestCase):
    """The driver under /bin/bash with a fake NERSC. The package sits one level below a copy of IBUCOV-F's decide."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        root = Path(os.path.realpath(self.td.name))
        self.repo = root / "repo"
        self.d = self.repo / "ibu-coverage-f" / "pscratch-manifest"
        self.d.mkdir(parents=True)
        for f in ("ibucov_f_decide.py", "ibucov_f_jobs.py"):
            shutil.copy2(IBUCOVF / f, self.d.parent)
        for f in PKG:
            shutil.copy2(HERE / f, self.d)
        subprocess.run([sys.executable, "-I", "-B", str(self.d / "make_driver.py"), str(self.d)], check=True,
                       capture_output=True)
        g = ["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        (self.repo / ".gitignore").write_text("__pycache__/\n")
        subprocess.run([*g, "add", "-A"], check=True)
        subprocess.run([*g, "commit", "-qm", "x"], check=True)
        self.M = subprocess.run([*g, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        subprocess.run([*g, "remote", "add", "origin", str(self.repo)], check=True)
        subprocess.run([*g, "fetch", "-q", "origin"], check=True)
        self.fake = root / "fake"
        (self.fake / "bin").mkdir(parents=True)
        (self.fake / "state").mkdir()
        for n, t in (("ssh", FAKE_SSH), ("sacct", FAKE_SACCT), ("squeue", FAKE_SQUEUE), ("sbatch", FAKE_SBATCH),
                     ("ssh-keygen", FAKE_KEYGEN), ("sha256sum", FAKE_SHA256SUM), ("realpath", FAKE_REALPATH)):
            (self.fake / "bin" / n).write_text(t)
            (self.fake / "bin" / n).chmod(0o755)
        if not shutil.which("ionice"):
            (self.fake / "bin" / "ionice").write_text("#!/bin/bash\nwhile [ \"${1#-}\" != \"$1\" ]; do shift 2; done; exec \"$@\"\n")
            (self.fake / "bin" / "ionice").chmod(0o755)
        (self.fake / "harness.py").write_text(HARNESS)
        (self.fake / "pscratch").mkdir()
        (self.fake / "cfs").mkdir()
        # the fake pscratch and CFS: every configured item at its own (rewritten) paths, identical on both sides,
        # with a manifest in the item's format; the bound config's paths are kept and only its digests re-pinned
        cfg = json.loads((HERE / "config.json").read_text())
        fk = lambda p: p.replace("/pscratch/sd/j/josephrb", str(self.fake / "pscratch")).replace(
            "/global/cfs/cdirs/m3246/josephrb", str(self.fake / "cfs"))
        items = []
        for it in cfg["items"]:
            src, cfs = Path(fk(it["src_dir"])), Path(fk(it["cfs_dir"]))
            files = {"a.txt": it["name"].encode(), "d/b.bin": b"b" * 300}
            for base in (src, cfs):
                for rel, b in files.items():
                    (base / rel).parent.mkdir(parents=True, exist_ok=True)
                    (base / rel).write_bytes(b)
            rows = sorted((it["prefix"] + rel, sha(b)) for rel, b in files.items())
            man = "".join("%s  %s\n" % (h, p) for p, h in rows).encode()
            Path(fk(it["manifest"])).parent.mkdir(parents=True, exist_ok=True)
            Path(fk(it["manifest"])).write_bytes(man)
            if it["manifest_twin"]:
                Path(fk(it["manifest_twin"])).write_bytes(man)
            nl = 0
            if it["links_list"]:
                for base in (src, cfs):
                    os.symlink("a.txt", base / "l")
                for k in ("links_list", "links_twin"):
                    Path(fk(it[k])).write_bytes(("%sl\ta.txt\n" % it["prefix"]).encode())
                nl = 1
            else:                                   # the hash-cfs item: one unlisted log, matched on CFS
                for base in (src, cfs):
                    (base / "merge_x.log").write_bytes(b"log\n")
            items.append(dict(it, manifest_sha256=sha(man), files=len(rows), links=nl))
        (self.d / "config.json").write_text(json.dumps(dict(cfg, items=items)))
        subprocess.run([sys.executable, "-I", "-B", str(self.d / "make_driver.py"), str(self.d)], check=True,
                       capture_output=True)
        subprocess.run([*g, "add", "-A"], check=True)
        subprocess.run([*g, "commit", "-qm", "fake config"], check=True)
        self.M = subprocess.run([*g, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        subprocess.run([*g, "fetch", "-q", "origin"], check=True)
        subprocess.run([*g, "update-ref", "refs/remotes/origin/main", self.M], check=True)
        self.log = root / "log.txt"
        self.out = root / "out"

    def tearDown(self):
        self.td.cleanup()

    def run_d(self, *args, env_extra=None):
        env = dict(os.environ, IBUCOVF_LOG=str(self.log), FAKE=str(self.fake),
                   PATH="%s:%s" % (self.fake / "bin", os.environ["PATH"]), **(env_extra or {}))
        r = subprocess.run(["/bin/bash", str(self.d / "ibucovf_manifest.sh"), *args], env=env, capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode()

    def submit(self, **kw):
        return self.run_d("submit", str(self.out), self.M, **kw)

    def test_submit_then_fetch_eligible(self):
        rc, out = self.submit()
        self.assertEqual(rc, 0, out)
        self.assertIn("submitted job 4242", out)
        self.assertEqual(self.log.read_text(), "4242 86400 ibucovf_manifest\n")
        sb = (self.out / "ibucovf_manifest.sbatch").read_text()
        for line in ("#SBATCH -q xfer", "#SBATCH -J ibucovf_manifest", "#SBATCH -t 24:00:00",
                     "exec env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 2 -n 7 /usr/bin/python3 -I -B "
                     "/pscratch/sd/j/josephrb/ibucovf-manifest-20261130/ibucovf_manifest_job.py "
                     "/pscratch/sd/j/josephrb/ibucovf-manifest-20261130/config.json "
                     "/pscratch/sd/j/josephrb/ibucovf-manifest-20261130/out", "/usr/bin/python3 -V"):
            self.assertIn(line, sb)
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 0, out)
        self.assertIn("RECHECK AGREES", out)
        self.assertIn("ELIGIBLE", out)
        self.assertNotIn("INELIGIBLE", out)

    def root_out(self, n):
        return self.out.parent / ("out-" + n)

    def test_ineligible_item_is_reported_not_hidden(self):
        (self.fake / "pscratch" / "pet-improvement-20260922" / "a.txt").write_bytes(b"changed!")
        self.assertEqual(self.submit()[0], 0)
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 8, out)
        self.assertIn("pet-improvement-20260922 INELIGIBLE", out)
        self.assertIn("pet-final-design-20260925 ELIGIBLE", out)
        self.assertIn("active_universe_5d_standard_merged ELIGIBLE", out)

    def test_nothing_outside_the_namespace_changes(self):
        def snap():
            out = {}
            for base in (self.fake / "pscratch", self.fake / "cfs"):
                for dp, dn, fn in os.walk(base):
                    for n in dn + fn:
                        p = os.path.join(dp, n)
                        if "/ibucovf-manifest-20261130" in p:
                            continue
                        st = os.lstat(p)
                        out[p] = (st.st_mode, st.st_size, st.st_mtime_ns)
            return out
        before = snap()
        self.assertEqual(self.submit()[0], 0)
        self.assertEqual(self.run_d("fetch", "4242", str(self.root_out("f")), self.M)[0], 0)
        self.assertEqual(snap(), before)

    def test_namespace_must_not_exist(self):
        (self.fake / "pscratch" / "ibucovf-manifest-20261130").mkdir()
        rc, out = self.submit()
        self.assertEqual(rc, 6, out)
        self.assertFalse(self.log.exists() and self.log.read_text())

    def test_fence_refuses(self):
        (self.fake / "sacct.txt").write_text("99|cov2d_x|RUNNING|5|billing=1\n")
        rc, out = self.submit()
        self.assertEqual(rc, 5, out)
        self.assertFalse((self.fake / "pscratch" / "ibucovf-manifest-20261130").exists())

    def test_unlogged_ibucovf_job_refuses(self):
        (self.fake / "squeue.txt").write_text("77|ibucovf_pilot|RUNNING\n")
        self.assertEqual(self.submit()[0], 5)

    def test_tampered_remote_file_refuses_before_sbatch(self):
        real = (self.fake / "bin" / "ssh").read_text()
        hook = 'while [ $# -gt 1 ]; do shift; done; cmd=$1'
        self.assertEqual(real.count(hook), 1)
        (self.fake / "bin" / "ssh").write_text(real.replace(
            hook, hook + '\ncase "$cmd" in *"sha256sum ibucovf"*) echo "0000  x"; exit 0 ;; esac'))
        rc, out = self.submit()
        self.assertEqual(rc, 7, out)
        self.assertNotIn("sbatch --parsable", (self.fake / "ssh.log").read_text())
        self.assertFalse(self.log.exists() and self.log.read_text())

    def test_bad_sbatch_reply_refuses(self):
        rc, out = self.submit(env_extra={"FAKE_SBATCH_OUT": "Submitted batch job 5"})
        self.assertEqual(rc, 6, out)

    def test_each_connect_failure_refuses(self):
        for pat, code in (("sacct", 6), ("squeue", 6), ("sbatch --test-only", 6),
                          ("cat > /pscratch/sd/j/josephrb/ibucovf-manifest-20261130/config", 6), ("sbatch --parsable", 6)):
            shutil.rmtree(self.fake / "pscratch" / "ibucovf-manifest-20261130", ignore_errors=True)
            shutil.rmtree(self.out, ignore_errors=True)
            rc, out = self.submit(env_extra={"FAKE_SSH_FAIL": pat})
            self.assertEqual(rc, code, pat + out)

    def test_test_only_refusal_writes_nothing(self):
        rc, out = self.submit(env_extra={"FAKE_TESTONLY_FAIL": "1"})
        self.assertEqual(rc, 6, out)
        self.assertFalse((self.fake / "pscratch" / "ibucovf-manifest-20261130").exists())
        self.assertFalse(self.log.exists() and self.log.read_text())

    def test_every_remote_command_runs_under_bash(self):
        self.assertEqual(self.submit()[0], 0)
        self.assertEqual(self.run_d("fetch", "4242", str(self.root_out("f")), self.M)[0], 0)
        cmds = (self.fake / "ssh.log").read_text().splitlines()
        self.assertGreaterEqual(len(cmds), 12)
        for cmd in cmds:
            self.assertTrue(cmd.startswith("/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c "),
                            cmd)

    def test_a_noncanonical_path_refuses_before_any_write(self):
        rc, out = self.submit(env_extra={"FAKE_REALPATH_FAIL": "1"})
        self.assertEqual(rc, 7, out)
        self.assertFalse((self.fake / "pscratch" / "ibucovf-manifest-20261130").exists())
        self.assertNotIn("sbatch", (self.fake / "ssh.log").read_text())

    def test_fetch_refuses_a_symlinked_namespace(self):
        self.assertEqual(self.submit()[0], 0)
        ns = self.fake / "pscratch" / "ibucovf-manifest-20261130"
        os.rename(ns, ns.parent / "real-ns")
        os.symlink(ns.parent / "real-ns", ns)
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 6, out)

    def test_tampered_decide_refuses(self):
        p = self.d.parent / "ibucov_f_decide.py"
        saved = p.read_bytes()
        p.write_bytes(saved + b"\n")
        try:
            rc, out = self.run_d("submit", str(self.out), self.M, "--check-only")
        finally:
            p.write_bytes(saved)
        self.assertEqual(rc, 3, out)
        self.assertIn("ibucov_f_decide.py is not", out)

    def test_job_script_directives(self):
        self.assertEqual(self.submit()[0], 0)
        sb = (self.out / "ibucovf_manifest.sbatch").read_text()
        for line in ("#SBATCH -t 24:00:00", "#SBATCH --no-requeue", "#SBATCH -C cron", "#SBATCH --mem=4G",
                     "#SBATCH --licenses=scratch,cfs", "ionice -c 2 -n 7", "#SBATCH --export=NONE",
                     "\nexport PATH=/usr/bin:/bin\n",
                     "test -d /pscratch/sd/j/josephrb/ibucovf-manifest-20261130 && test ! -L "
                     "/pscratch/sd/j/josephrb/ibucovf-manifest-20261130 || exit 3"):
            self.assertIn(line, sb)
        self.assertEqual((self.fake / "test-only.sbatch").read_text(), sb)
        self.assertEqual(self.log.read_text(), "4242 86400 ibucovf_manifest\n")

    def test_fetch_refuses_symlinked_outputs(self):
        self.assertEqual(self.submit()[0], 0)
        ns = self.fake / "pscratch" / "ibucovf-manifest-20261130"
        os.rename(ns / "out", ns / "real-out")
        os.symlink(ns / "real-out", ns / "out")
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 6, out)
        os.unlink(ns / "out")
        os.rename(ns / "real-out", ns / "out")
        os.rename(ns / "job-4242.out", ns / "real.out")
        os.symlink(ns / "real.out", ns / "job-4242.out")
        rc, out = self.run_d("fetch", "4242", str(self.root_out("g")), self.M)
        self.assertEqual(rc, 6, out)

    def test_fetch_requires_xfer_and_the_account(self):
        self.assertEqual(self.submit()[0], 0)
        (self.fake / "state" / "4242").write_text("4242|ibucovf_manifest|COMPLETED|0:0|42|billing=0|regular|m3246\n")
        self.assertEqual(self.run_d("fetch", "4242", str(self.root_out("f")), self.M)[0], 7)

    def test_fetch_requires_the_result_line_to_match(self):
        self.assertEqual(self.submit()[0], 0)
        p = self.fake / "pscratch" / "ibucovf-manifest-20261130" / "job-4242.out"
        p.write_text(p.read_text().replace("pet-final-design-20260925=ELIGIBLE", "pet-final-design-20260925=INELIGIBLE"))
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 7, out)
        self.assertIn("RESULT line does not match", out)

    def test_fetch_requires_completed(self):
        self.assertEqual(self.submit()[0], 0)
        (self.fake / "state" / "4242").write_text("4242|ibucovf_manifest|FAILED|7:0|42|billing=0|xfer|m3246\n")
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 7, out)
        self.assertTrue((self.root_out("f") / "job.out").exists())      # the logs are kept before the verdict

    def test_fetch_needs_the_result_line(self):
        self.assertEqual(self.submit()[0], 0)
        p = self.fake / "pscratch" / "ibucovf-manifest-20261130" / "job-4242.out"
        p.write_text("python 3.6.15\n")
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 7, out)
        self.assertIn("no RESULT line", out)

    def test_fetch_refuses_an_unlogged_job(self):
        self.assertEqual(self.submit()[0], 0)
        rc, out = self.run_d("fetch", "4243", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 3, out)

    def test_fetch_refuses_a_tampered_output(self):
        self.assertEqual(self.submit()[0], 0)
        p = self.fake / "pscratch" / "ibucovf-manifest-20261130" / "out" / "pet-final-design-20260925.problems.tsv"
        p.chmod(0o644)
        p.write_text("CHANGED\tx\ty\n")
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 7, out)

    def test_fetch_refuses_a_bad_tar_member(self):
        self.assertEqual(self.submit()[0], 0)
        o = self.fake / "pscratch" / "ibucovf-manifest-20261130" / "out"
        (o / "sub").mkdir()
        (o / "sub" / "x").write_text("x")
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M)
        self.assertEqual(rc, 7, out)

    def test_check_only_makes_no_connect(self):
        rc, out = self.run_d("submit", str(self.out), self.M, "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertFalse((self.fake / "ssh.log").exists())
        self.assertFalse(self.out.exists())

    def test_tampered_package_file_refuses(self):
        for n in ("ibucovf_manifest_job.py", "ibucovf_manifest_check.py", "config.json"):
            p = self.d / n
            saved = p.read_bytes()
            p.write_bytes(saved + b"\n")
            try:
                rc, out = self.run_d("submit", str(self.out), self.M, "--check-only")
            finally:
                p.write_bytes(saved)
            self.assertEqual(rc, 3, out)
            self.assertIn("%s is not" % n, out)

    def test_tampered_fence_module_refuses(self):
        p = self.d.parent / "ibucov_f_jobs.py"
        saved = p.read_bytes()
        p.write_bytes(saved + b"\n")
        try:
            rc, out = self.run_d("submit", str(self.out), self.M, "--check-only")
        finally:
            p.write_bytes(saved)
        self.assertEqual(rc, 3, out)
        self.assertIn("ibucov_f_jobs.py is not", out)

    def test_dirty_or_wrong_m_refuses(self):
        self.assertEqual(self.run_d("submit", str(self.out), "b" * 40, "--check-only")[0], 3)
        (self.repo / "stray").write_text("x")
        self.assertEqual(self.run_d("submit", str(self.out), self.M, "--check-only")[0], 3)

    def test_cert_gate(self):
        (self.fake / "bin" / "ssh-keygen").write_text("#!/bin/bash\necho '        Valid: from 2026-01-01T00:00:00 to 2026-01-02T00:00:00'\n")
        self.assertEqual(self.run_d("submit", str(self.out), self.M, "--check-only")[0], 4)
        (self.fake / "bin" / "ssh-keygen").write_text("#!/bin/bash\necho '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'; exit 1\n")
        self.assertEqual(self.run_d("submit", str(self.out), self.M, "--check-only")[0], 4)

    def test_submit_needs_two_hours_of_cert_and_fetch_thirty_minutes(self):
        import datetime
        t = (datetime.datetime.utcnow() + datetime.timedelta(minutes=90)).strftime("%Y-%m-%dT%H:%M:%S")
        (self.fake / "bin" / "ssh-keygen").write_text("#!/bin/bash\necho '        Valid: from 2026-01-01T00:00:00 to %s'\n" % t)
        rc, out = self.run_d("submit", str(self.out), self.M, "--check-only")
        self.assertEqual(rc, 4, out)
        self.log.write_text("4242 86400 ibucovf_manifest\n")
        rc, out = self.run_d("fetch", "4242", str(self.root_out("f")), self.M, "--check-only")
        self.assertEqual(rc, 0, out)

    def test_usage(self):
        for a in (("nope",), ("submit", "o"), ("submit", "o", "short"), ("submit", "o", self.M, "--go"),
                  ("fetch", "x1", "o", self.M), ("fetch", "1", "o")):
            self.assertEqual(self.run_d(*a)[0], 2, a)

    def test_existing_out_refuses(self):
        self.out.mkdir()
        self.assertEqual(self.submit()[0], 3)

    def test_symlinked_log_refuses(self):
        os.symlink(self.out.parent / "elsewhere", self.log)
        self.assertEqual(self.run_d("submit", str(self.out), self.M, "--check-only")[0], 3)

    def test_driver_is_current(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "make_driver.py"), str(HERE), "--check"],
                           capture_output=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_make_driver_refuses_a_bad_template(self):
        for bad in ("__JOB_SHA__ __CHECK_SHA__\n", "__JOB_SHA__ __JOB_SHA__ __CHECK_SHA__ __CONFIG_SHA__\n",
                    "__JOB_SHA__ __CHECK_SHA__ __CONFIG_SHA__ __EXTRA__\n"):
            (self.d / "ibucovf_manifest.template.sh").write_text(bad)
            r = subprocess.run([sys.executable, "-I", "-B", str(self.d / "make_driver.py"), str(self.d)],
                               capture_output=True)
            self.assertEqual(r.returncode, 2, bad)


if __name__ == "__main__":
    unittest.main()
