"""list_deploy.sh and delete_deploy.sh on a fake pscratch: real git clones and worktrees in a temp dir, each script's
literals (the pscratch root, the three deploy Ms, the four producer commits) mapped onto it. Plus the launcher's
usage gates and the committed diff. Run: python3 -B test_cleanup.py"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = "/pscratch/sd/j/josephrb"
PWS = ["ensemble-ms139-smoke-20261218", "ensemble-debug-arraysa-laterals139-20261218T111937Z",
       "ensemble-debug-arraysa-seeds139-20261219T215058Z"]
MS = ["a6acb7ac1ac7bd92d3ce366b986edd267eb50d5c", "68273e627981993d03c901b6ed918719edbe2532",
      "543495adca7bd27f5c187d9b810fcba5a470e872"]
PRODS = [["abdc88c52b909cfc1eb658ae97bd9defc8f640e7", "ee299e106ca0a79fc5710666a9bcb3a9587f4677"],
         ["c1cba7bfb214a82abde5580c72c9ef3c4704e73f"], ["a4fde1d9cae498d39161dd0478de95258db36c69"]]
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


COUNTS_LINE = re.compile(r"\nCOUNTS='[^']*'\n")
LISTING = HERE / "receipts" / "list-20261220T113914Z" / "s.out.txt"
#: sha256 of cov2d's count-check rows file (counts-rows-49aec002.txt), whose bytes are the pinned COUNTS plus "\n"
COV2D_ROWS_SHA = "093b9c198a8fef1c01ec94b5ac0ba77a3083c4e3ade3e2d0610c137d55322ddc"


def rows_from_listing(so: str) -> list[str]:
    """<PW>/deploy/<child>|files|dirs|dirty, one per DIRTY line, from a listing's DD, COUNT and DIRTY lines."""
    rows, dd, cnt = [], None, {}
    for l in so.splitlines():
        f = l.split()
        if not f:
            continue
        if f[0] == "DD":
            dd = f[1]
        elif f[0] == "COUNT":
            cnt[(dd, f[1])] = (f[2], f[3])
        elif f[0] == "DIRTY":
            rows.append(f"{dd}/{f[1]}|{cnt[(dd, f[1])][0]}|{cnt[(dd, f[1])][1]}|{f[2]}")
    return rows


class PinnedCounts(unittest.TestCase):
    """The committed delete_deploy.sh pins exactly the committed listing's rows, as cov2d's check file has them."""

    def test_the_pinned_counts_are_the_committed_listings_rows(self):
        s = (HERE / "delete_deploy.sh").read_text()
        [m] = COUNTS_LINE.findall(s)
        pinned = m.strip("\n")[len("COUNTS='"):-1]
        self.assertNotEqual(pinned, "PENDING")
        listing = LISTING.read_text()
        self.assertTrue(listing.rstrip("\n").endswith("rc=0"), "the listing did not end rc=0")
        rows = rows_from_listing(listing)
        self.assertEqual(len(rows), 7)
        self.assertEqual(sorted(pinned.split("\n")), sorted(rows))
        self.assertEqual(hashlib.sha256((pinned + "\n").encode()).hexdigest(), COV2D_ROWS_SHA)
        pws = {r.split("|")[0].rsplit("/deploy/", 1)[0] for r in rows}
        self.assertEqual(pws, {f"{ROOT}/{p}" for p in PWS})


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def fingerprint(d: Path):
    rows = []
    for p in sorted(d.rglob("*")):
        st = p.lstat()
        rows.append((str(p.relative_to(d)), st.st_mode, st.st_size,
                     hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() and not p.is_symlink() else ""))
    return rows


class Remote(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, ignore_errors=True)
        src = self.t / "src"
        src.mkdir()
        git("init", "-q", str(src))
        commits = []
        for k in range(7):
            (src / "f.txt").write_text(f"{k}\n")
            git("add", "f.txt", cwd=src)
            git("commit", "-q", "-m", str(k), cwd=src)
            commits.append(git("rev-parse", "HEAD", cwd=src))
        self.map = {ROOT: str(self.t / "ps")}
        it = iter(commits)
        for pw, m, prods in zip(PWS, MS, PRODS):
            dd = self.t / "ps" / pw / "deploy"
            dd.mkdir(parents=True)
            (self.t / "ps" / pw / "logs").mkdir()
            (self.t / "ps" / pw / "logs" / "keep.txt").write_text("keep\n")
            w = dd / "wrapper"
            git("clone", "-q", str(src), str(w))
            mm = next(it)
            git("checkout", "-q", "--detach", mm, cwd=w)
            self.map[m] = mm
            for c in prods:
                cc = next(it)
                git("worktree", "add", "-q", "--detach", str(dd / f"producer-{cc}"), cc, cwd=w)
                self.map[c] = cc
        self.ps = self.t / "ps"
        self.counts = self.pin_counts()

    def pin_counts(self):
        """COUNTS rows as the real flow makes them: from a listing's COUNT and DIRTY lines."""
        rc, so, se = self.run_s("list_deploy.sh", "list", self.map)
        assert rc == 0, so + se
        return "\n".join(rows_from_listing(so))

    def script(self, name, mapping=None, counts=True):
        s = (HERE / name).read_text()
        for k, v in (mapping or self.map).items():
            s = s.replace(k, v)
        if name == "delete_deploy.sh":
            assert len(COUNTS_LINE.findall(s)) == 1
            s = COUNTS_LINE.sub(lambda m: f"\nCOUNTS='{self.counts if counts else 'PENDING'}'\n", s)
        p = self.t / name
        p.write_text(s)
        return p

    def run_s(self, name, mode, mapping=None, counts=True):
        with open(self.script(name, mapping, counts)) as fh:
            r = subprocess.run(["env", "-i", "PATH=/usr/bin:/bin", "HOME=/tmp", "bash", "--noprofile", "--norc", "-s",
                                mode], stdin=fh, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout, r.stderr

    def dd(self, i):
        return self.ps / PWS[i] / "deploy"

    def test_list_reads_and_writes_nothing(self):
        before = fingerprint(self.ps)
        rc, so, se = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 0, so + se)
        self.assertEqual(fingerprint(self.ps), before)
        for i in range(3):
            self.assertIn(f"DD {self.dd(i)}\n", so)
            self.assertIn(f"HEAD {self.map[MS[i]]}\n", so)
        self.assertIn("CHILD wrapper dir dir-with-.git\n", so)
        self.assertEqual(len(re.findall(r"^CHILD producer-[0-9a-f]{40} dir file-\.git$", so, re.M)), 4)
        self.assertEqual(len(re.findall(r"^COUNT \S+ [0-9]+ [0-9]+$", so, re.M)), 7)
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=0$")

    def test_every_child_gets_one_dirty_line_after_its_count(self):
        (self.dd(1) / "plan.json").write_text("{}\n")
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        lines = so.splitlines()
        kids = [l.split()[1] for l in lines if l.startswith("CHILD ")]
        dirty = [l.split()[1] for l in lines if l.startswith("DIRTY ")]
        self.assertEqual(kids, dirty)
        self.assertIn("DIRTY plan.json nogit", so)
        for i, l in enumerate(lines):
            if l.startswith("DIRTY ") and not l.endswith("nogit"):
                self.assertEqual(lines[i - 1].split()[:2], ["COUNT", l.split()[1]])

    def test_list_flags_a_missing_deploy(self):
        shutil.rmtree(self.dd(1))
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 1)
        self.assertIn(f"MISSING-OR-LINK {self.dd(1)}", so)

    def test_delete_removes_exactly_the_pinned_children(self):
        rc, so, se = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 0, so + se)
        for i in range(3):
            self.assertTrue(self.dd(i).is_dir())
            self.assertEqual(list(self.dd(i).iterdir()), [])
            self.assertIn(f"REMAINING 0 {self.ps / PWS[i]}/deploy", so)
            self.assertEqual((self.ps / PWS[i] / "logs" / "keep.txt").read_text(), "keep\n")
        self.assertEqual(so.count("REMOVED "), 7)

    def refused_untouched(self, needle, mapping=None):
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", mapping)
        self.assertEqual(rc, 2, so)
        self.assertIn(needle, so)
        self.assertNotIn("REMOVED", so)
        self.assertEqual(fingerprint(self.ps), before)

    def test_an_extra_child_in_the_last_pw_refuses_before_any_removal(self):
        (self.dd(2) / "plan.json").write_text("{}\n")
        self.refused_untouched("not exactly")

    def test_a_missing_producer_refuses(self):
        p = next(self.dd(0).glob("producer-*"))
        shutil.rmtree(p)
        self.refused_untouched("not exactly")

    def test_a_wrapper_at_another_commit_refuses(self):
        git("checkout", "-q", "--detach", "HEAD~1", cwd=self.dd(1) / "wrapper")
        self.refused_untouched("HEAD is not")

    def test_a_producer_that_is_a_clone_not_a_worktree_refuses(self):
        p = next(self.dd(2).glob("producer-*"))
        c = p.name[len("producer-"):]
        shutil.rmtree(p)
        git("clone", "-q", str(self.dd(2) / "wrapper"), str(p))
        git("checkout", "-q", "--detach", c, cwd=p)
        self.refused_untouched("is not a worktree")

    def test_a_worktree_of_another_clone_refuses(self):
        p = next(self.dd(1).glob("producer-*"))
        p.joinpath(".git").write_text("gitdir: /elsewhere/.git/worktrees/x\n")
        self.refused_untouched("does not name a worktree of")

    def test_a_linked_deploy_refuses(self):
        real = self.t / "real-deploy"
        self.dd(0).rename(real)
        self.dd(0).symlink_to(real)
        self.refused_untouched("missing or a link")

    def test_list_counts_dirty_lines_and_writes_no_index(self):
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(len(re.findall(r"^DIRTY \S+ 0$", so, re.M)), 7)
        (self.dd(0) / "wrapper" / "job-output.npz").write_bytes(b"x")
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 0, so)
        self.assertIn("DIRTY wrapper 1\n", so)
        self.assertEqual(fingerprint(self.ps), before)

    def test_list_never_refreshes_a_stale_index(self):
        """GIT_OPTIONAL_LOCKS=0: a tracked file with a new mtime (same bytes) makes the index stale; a status that
        may write would refresh .git/index. The listing must leave every byte (the index included) as it was."""
        for i in range(3):
            f = self.dd(i) / "wrapper" / "f.txt"
            st = f.stat()
            os.utime(f, (st.st_atime + 100, st.st_mtime + 100))
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, 0, so)
        self.assertEqual(fingerprint(self.ps), before)

    def test_unpinned_counts_refuse(self):
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", counts=False)
        self.assertEqual(rc, 2, so)
        self.assertIn("COUNTS is PENDING", so)
        self.assertEqual(fingerprint(self.ps), before)

    def test_a_job_output_written_inside_a_tree_refuses(self):
        """Director S1: an untracked file inside a producer worktree changes its counts and its DIRTY."""
        p = next(self.dd(2).glob("producer-*"))
        (p / "out.npz").write_bytes(b"x")
        self.refused_untouched("files/dirs/dirty are")

    def test_a_tracked_file_changed_in_place_refuses_by_dirty(self):
        (self.dd(1) / "wrapper" / "f.txt").write_text("changed\n")
        self.refused_untouched("files/dirs/dirty are")

    def test_wrong_usage_stops(self):
        for name, bad in (("list_deploy.sh", "delete"), ("delete_deploy.sh", "list")):
            rc, so, _ = self.run_s(name, bad)
            self.assertEqual(rc, 2, so)
            self.assertIn("STOP usage", so)


class Static(unittest.TestCase):
    def test_every_nersc_path_is_a_pw_literal_plus_deploy(self):
        for name in ("list_deploy.sh", "delete_deploy.sh"):
            s = (HERE / name).read_text()
            paths = set(re.findall(r"/pscratch/[^\s|'\";]*", s))
            allowed = {f"{ROOT}/{pw}" for pw in PWS} | {f"{ROOT}/{pw}/deploy" for pw in PWS}
            if name == "delete_deploy.sh":   # the COUNTS rows: exactly each PW's pinned children, nothing deeper
                allowed |= {f"{ROOT}/{pw}/deploy/{c}" for pw, prods in zip(PWS, PRODS)
                            for c in ("wrapper", *(f"producer-{x}" for x in prods))}
            self.assertTrue(paths and paths <= allowed, (name, paths - allowed))
            for word in ("sbatch", "hsi", "/global/cfs", "srun", "salloc"):
                self.assertNotIn(word, s, (name, word))

    def test_list_has_no_write_word(self):
        s = (HERE / "list_deploy.sh").read_text()
        code = "\n".join(l for l in s.splitlines() if not l.lstrip().startswith("#"))
        for word in (" rm ", "rmdir", " mv ", " cp ", "mkdir", "touch", " > ", ">>", "truncate", "chmod", "ln ",
                     "worktree", "checkout", "clean", "-delete", "tee "):
            self.assertNotIn(word, code, word)

    def test_delete_removes_only_by_a_pinned_pw_and_name(self):
        s = (HERE / "delete_deploy.sh").read_text()
        rms = [l.strip() for l in s.splitlines() if re.search(r"\brm\b", l) and not l.lstrip().startswith("#")]
        self.assertEqual(rms, ['rm -rf --one-file-system -- "${PW:?}/deploy/${NAME:?}" || stop "rm ${PW}/deploy/${NAME} failed"'])
        self.assertNotIn("*", s.split("ROWS='")[1].split("'")[0])

    def test_the_pins_and_the_diff(self):
        r = subprocess.run(["python3", "-I", "-B", str(HERE / "fill_cleanup_pins.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        p = subprocess.run(["diff", "-u", "--label", "connect_arrays_a.sh", "--label", "connect_cleanup.sh",
                            str(HERE.parent / "arrays-a-20261210/connect_arrays_a.sh"), str(HERE / "connect_cleanup.sh")],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout, (HERE / "connect-vs-arrays-a.diff").read_text())

    def test_the_launcher_refuses_bad_usage_before_any_gate(self):
        for args in ([], ["a" * 64, "ACK-COV2D-X"], ["a" * 64, "ACK-COV2D-X", "fetch", "x"],
                     ["a" * 64, "ACK-COV2D-X", "list", "--force"], ["a" * 64, "ACK-COV2D-X", "delete", "x", "y"]):
            r = subprocess.run(["bash", str(HERE / "connect_cleanup.sh"), *args], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=60)
            self.assertEqual(r.returncode, 2, (args, r.stdout, r.stderr))
            self.assertIn("REFUSED: usage", r.stdout)


if __name__ == "__main__":
    unittest.main()
