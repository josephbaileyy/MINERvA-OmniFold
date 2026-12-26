"""list_deploy.sh and delete_deploy.sh on a fake pscratch: a real git clone in a temp dir, each script's literals (the
pscratch root, the commit) mapped onto it. Beside it in every fixture: T0's results, whose name is the beginning of the
clone's, and one more near name; both must stay byte for byte. Plus the launcher's usage gates and the difference to
deploy-cleanup-20261220's rev 10, from which the three scripts are made.
Run: python3 -B test_cleanup.py"""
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
CLONE = "fs4-20261210b-deploy"
RESULTS = "fs4-20261210b"            # T0's results: KEEP
NEAR = "fs4-20261210-deploy"         # another near name: in no script
M = "c235a9d139955c2219603e7d44bb41c2f09b901a"
#: rev 10's six KEEP folders, unchanged, and T0's results
KEEP_WANT = [f"{ROOT}/{n}" for n in (
    "ensemble-refree-leg-20261211",
    "ensemble-arraysa-universes139-20261221T031354Z",
    "ensemble-arraysa-seeds-20261219T135543Z",
    "ensemble-arraysa-seeds139-20261219T223544Z",
    "ensemble-arraysa-laterals139-20261218T142603Z",
    "ensemble-arraysa-periods139-20261219T061733Z",
    RESULTS)]
#: the scripts this package was made from (deploy-cleanup-20261220, rev 10, 82daf1a1); vs-rev10.diff leads back to them
REV10 = {"connect_cleanup.sh": "ba9ee257a504722fab7373d20f2adf70f4c99305067aa632ebd0aa54e4153603",
         "delete_deploy.sh": "ca8b6f1aea5c34a977d841ab2de0f2f8daabe92a702ba1a1117e965e79e25ea7",
         "list_deploy.sh": "ec13bd78caab817b66f84fe95fa414cb897f71b14fafe081ef88ad38a8fcb7e4"}
#: the committed LIST whose COUNT and DIRTY lines COUNTS pins
LISTING = HERE / "receipts/list-20261226T022024Z/s.out.txt"
LISTING_SHA256 = "0eac66048a757a0321e07cf276ada39de6c012bf13e3c8b83179d8d9eff50130"
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
COUNTS_LINE = re.compile(r"\nCOUNTS='([^']*)'\n")
ROWS_LINE = re.compile(r"\nROWS='([^']*)'\n")
KEEP_LINE = re.compile(r"\nKEEP='([^']*)'\n")
GUARD_LINE = """while IFS='|' read -r DD M; do keep_guard "$DD"; done <<< "$ROWS"\n"""
GUARD_RM = '  keep_guard "${DD:?}"\n'


def row_from_listing(so: str) -> str:
    """<clone>|files|dirs|dirty from a listing's one DD, COUNT and DIRTY line."""
    one = {k: re.findall(rf"^{k} (.*)$", so, re.M) for k in ("DD", "COUNT", "DIRTY")}
    assert all(len(v) == 1 for v in one.values()), one
    f, d = one["COUNT"][0].split()
    return f"{one['DD'][0]}|{f}|{d}|{one['DIRTY'][0]}"


def sh(name):
    return (HERE / name).read_text()


def code_of(name):
    return "\n".join(l for l in sh(name).split("\n") if not l.lstrip().startswith("#"))


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def fingerprint(d: Path):
    rows = []
    for p in sorted(d.rglob("*")):
        st = p.lstat()
        rows.append((str(p.relative_to(d)), st.st_mode, st.st_size,
                     hashlib.sha256(p.read_bytes()).hexdigest() if not p.is_symlink() and p.is_file() else ""))
    return rows


class Remote(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, ignore_errors=True)
        self.src = src = self.t / "src"
        (src / "code").mkdir(parents=True)
        git("init", "-q", "-b", "main", str(src))
        (src / ".gitignore").write_text("*.pyc\n__pycache__/\n*.npz\nbuild/\n")
        commits = []
        for k in range(3):
            (src / "code" / "m.py").write_text(f"x = {k}\n")
            git("add", ".", cwd=src)
            git("commit", "-q", "-m", str(k), cwd=src)
            commits.append(git("rev-parse", "HEAD", cwd=src))
        self.m = commits[1]                      # M is on main, not its tip
        self.ps = self.t / "ps"
        self.map = {ROOT: str(self.ps), M: self.m}
        self.c = self.ps / CLONE
        self.ps.mkdir()
        git("clone", "-q", str(src), str(self.c))
        git("checkout", "-q", "--detach", self.m, cwd=self.c)
        self.cache(self.c / "code")              # as a Python job leaves it
        self.results = self.ps / RESULTS
        for p in (self.results / "runs/T0B0/r.npz", self.results / "log-full/env.log", self.ps / NEAR / "code/m.py"):
            p.parent.mkdir(parents=True)
            p.write_text("keep\n")
        self.counts = self.pin_counts()

    @staticmethod
    def cache(d: Path, name="m.cpython-312.pyc"):
        (d / "__pycache__").mkdir(exist_ok=True)
        (d / "__pycache__" / name).write_bytes(b"pyc")

    def pin_counts(self):
        """The COUNTS row as the real flow makes it: from a listing's COUNT and DIRTY lines."""
        rc, so, se = self.run_s("list_deploy.sh", "list")
        assert rc == 0, so + se
        return row_from_listing(so)

    def run_s(self, name, mode, counts=True, transform=None):
        s = sh(name)
        for k, v in self.map.items():
            s = s.replace(k, v)
        if name == "delete_deploy.sh":
            assert len(COUNTS_LINE.findall(s)) == 1
            s = COUNTS_LINE.sub(lambda m: f"\nCOUNTS='{self.counts if counts else 'PENDING'}'\n", s)
        if transform:
            s = transform(s)
        p = self.t / name
        p.write_text(s)
        with open(p) as fh:
            r = subprocess.run(["env", "-i", "PATH=/usr/bin:/bin", "HOME=/tmp", "bash", "--noprofile", "--norc", "-s", mode],
                               stdin=fh, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout, r.stderr

    def refused_untouched(self, needle, transform=None, counts=True):
        before = fingerprint(self.ps)
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", counts, transform)
        self.assertEqual(rc, 2, so)
        self.assertIn(needle, so)
        self.assertNotIn("REMOVED", so)
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=2$")
        self.assertEqual(fingerprint(self.ps), before)
        return so

    def deleted(self, transform=None):
        """The clone is gone; everything beside it is as it was."""
        rest = lambda: [r for r in fingerprint(self.ps) if r[0].split("/")[0] != CLONE]
        before = rest()
        self.assertGreater(len(before), 6)
        rc, so, se = self.run_s("delete_deploy.sh", "delete", transform=transform)
        self.assertEqual(rc, 0, so + se)
        self.assertFalse(os.path.lexists(self.c))
        self.assertEqual(rest(), before)
        self.assertEqual(re.findall(r"^REMOVED (.*)$", so, re.M), [str(self.c)])
        return so

    def listing(self, rc_want=0):
        rc, so, se = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, rc_want, so + se)
        return so

    # --- the list
    def test_list_reads_and_writes_nothing(self):
        before = fingerprint(self.ps)
        so = self.listing()
        self.assertEqual(fingerprint(self.ps), before)
        f = sum(1 for p in self.c.rglob("*") if p.is_symlink() or not p.is_dir())
        d = 1 + sum(1 for p in self.c.rglob("*") if p.is_dir() and not p.is_symlink())
        gf = sum(1 for p in (self.c / ".git").rglob("*") if not p.is_dir())
        gd = 1 + sum(1 for p in (self.c / ".git").rglob("*") if p.is_dir())
        self.assertEqual(so.splitlines()[1:-1], [f"DD {self.c}", "CLONE dir-with-.git", "LOCKED 0", f"COUNT {f} {d}", f"GITDIR {gf} {gd}",
                                                 f"HEAD {self.m}", "DIRTY 1", "OTHER 0", "UNPUSHED 0", "WORKTREES no"])
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=0$")
        self.assertNotIn(f"{self.results}\n", so)

    def test_list_never_refreshes_a_stale_index(self):
        """GIT_OPTIONAL_LOCKS=0: a tracked file with a new mtime (same bytes) makes the index stale; the list must not rewrite it."""
        f = self.c / "code" / "m.py"
        st = f.stat()
        os.utime(f, (st.st_atime + 100, st.st_mtime + 100))
        before = fingerprint(self.ps)
        self.assertIn("\nDIRTY 1\n", self.listing())
        self.assertEqual(fingerprint(self.ps), before)

    OTHERS = ("changed", "deleted", "untracked", "ignored", "in a cache folder", "cache-like name", "odd name", "nested clone", "empty folder",
              "pipe", "staged")

    def plant(self, case):
        """One path that isn't the commit's: returns the line the list must print for it."""
        c = self.c
        if case == "changed":
            (c / "code/m.py").write_text("x = 9\n")
            return " M code/m.py"
        if case == "deleted":
            (c / "code/m.py").unlink()
            return " D code/m.py"
        if case == "untracked":
            (c / "notes.txt").write_text("x\n")
            return "?? notes.txt"
        if case == "ignored":
            (c / "code/result.npz").write_bytes(b"x")
            return "!! code/result.npz"
        if case == "in a cache folder":
            (c / "code/__pycache__/result.npz").write_bytes(b"x")
            return "!! code/__pycache__/result.npz"
        if case == "cache-like name":
            (c / "code/m.pyc").write_bytes(b"x")          # not in __pycache__
            return "!! code/m.pyc"
        if case == "odd name":
            (c / "a b\nc.npz").write_bytes(b"x")
            return r'!! "a b\nc.npz"'
        if case == "nested clone":
            git("clone", "-q", str(self.src), str(c / "build/other"))
            return "!! build/other/"
        if case == "empty folder":
            (c / "runs/empty").mkdir(parents=True)
            return "-- runs/empty"
        if case == "pipe":
            os.mkfifo(c / "code/pipe")
            return "-- code/pipe"
        (c / "code/new.py").write_text("x\n")
        git("add", "code/new.py", cwd=c)
        return "A  code/new.py"

    def test_every_other_path_is_named_by_the_list_and_stops_the_delete(self):
        """Even with counts pinned from that very list, the delete stops and names the first."""
        for case in self.OTHERS:
            with self.subTest(case=case):
                self.setUp()
                line = self.plant(case)
                so = self.listing()
                n = 1 + (len(re.findall("^OTHER-PATH -- build/other/[.]git/", so, re.M)) if case == "nested clone" else 0)   # its empty folders
                self.assertIn(f"\nOTHER {n}\nOTHER-PATH {line}\n", so)
                self.assertEqual(so.count("OTHER-PATH "), n)
                self.counts = row_from_listing(so)
                self.refused_untouched(f"holds {n} paths that are neither the commit's nor Python cache files; the first: {line}\n")

    def test_the_other_paths_would_go_without_the_check(self):
        """The fixture is honest: only the OTHER line stops the delete once the counts agree."""
        self.plant("ignored")
        self.counts = self.pin_counts()
        self.deleted(lambda s: "\n".join(l for l in s.split("\n") if not l.startswith('  [ -z "$o" ]')))

    def test_list_prints_at_most_2000_other_paths_and_the_full_count(self):
        for i in range(2003):
            (self.c / f"n{i:04d}.txt").write_text("")
        so = self.listing()
        self.assertIn("\nOTHER 2003\n", so)
        self.assertEqual(so.count("OTHER-PATH "), 2000)

    def test_cache_files_alone_are_no_other_path(self):
        for name in ("a.cpython-312.pyc", "b.cpython-311.opt-1.pyc"):
            self.cache(self.c, name)
        so = self.listing()
        self.assertIn("\nDIRTY 3\nOTHER 0\n", so)
        self.counts = row_from_listing(so)
        self.deleted()

    def test_a_commit_or_stash_of_its_own_is_counted_and_stops(self):
        for case in ("detached", "branch", "left behind", "stash"):
            with self.subTest(case=case):
                self.setUp()
                if case == "branch":
                    git("checkout", "-q", "-b", "own", cwd=self.c)
                (self.c / "code/m.py").write_text("x = 7\n")
                if case == "stash":
                    git("stash", "-q", cwd=self.c)
                else:
                    git("commit", "-q", "-a", "-m", "own", cwd=self.c)
                    git("checkout", "-q", "--detach", self.m, cwd=self.c)
                    if case == "left behind":
                        self.assertEqual(git("branch", "--contains", "HEAD@{1}", cwd=self.c), "")   # only the reflog knows it
                so = self.listing()
                n = int(re.search(r"^UNPUSHED ([0-9]+)$", so, re.M).group(1))
                self.assertGreater(n, 0)
                self.counts = row_from_listing(so)
                self.refused_untouched(f"holds {n} commits that its remote doesn't")

    def test_a_tag_of_the_remote_is_no_commit_of_its_own(self):
        """main's evidence tags hold commits that are on no branch: a plain clone has them, and they are on the remote."""
        git("checkout", "-q", "--detach", cwd=self.src)
        git("commit", "-q", "--allow-empty", "-m", "evidence", cwd=self.src)
        git("tag", "evidence", cwd=self.src)
        git("checkout", "-q", "main", cwd=self.src)
        git("fetch", "-q", "--tags", cwd=self.c)
        self.assertIn("\nUNPUSHED 0\n", self.listing())

    def test_a_worktree_of_the_clone_elsewhere_stops(self):
        git("worktree", "add", "-q", "--detach", str(self.ps / "lane"), "HEAD", cwd=self.c)
        so = self.listing()
        self.assertIn("\nWORKTREES yes\n", so)
        self.counts = row_from_listing(so)
        self.refused_untouched("another folder is a worktree of")

    def test_list_flags_a_missing_or_linked_clone_and_a_folder_that_is_none(self):
        real = self.t / "real"
        self.c.rename(real)
        self.assertIn(f"MISSING-OR-LINK {self.c}", self.listing(1))
        self.c.symlink_to(real)
        self.assertIn(f"MISSING-OR-LINK {self.c}", self.listing(1))
        self.c.unlink()
        self.c.mkdir()
        self.assertIn(f"NOT-A-CLONE {self.c}", self.listing(1))

    # --- the delete
    def test_delete_removes_the_clone_and_nothing_else(self):
        so = self.deleted()
        self.assertIn(f"PRECHECK OK {self.c}\n", so)
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=0$")

    def test_unpinned_counts_refuse(self):
        self.refused_untouched("COUNTS is PENDING", counts=False)

    def test_a_count_that_differs_from_the_list_refuses(self):
        self.cache(self.c, "late.cpython-312.pyc")     # a kind that is allowed: only the count can see it
        self.refused_untouched("files/dirs/dirty are")

    def test_a_file_changed_after_the_list_refuses(self):
        (self.c / "code/m.py").write_text("x = 8\n")
        self.refused_untouched("files/dirs/dirty are")

    def test_another_commit_refuses(self):
        git("checkout", "-q", "--detach", "origin/main", cwd=self.c)
        self.refused_untouched("HEAD is not")

    def test_a_worktree_instead_of_a_clone_refuses(self):
        other = self.t / "other"
        git("clone", "-q", str(self.src), str(other))
        shutil.rmtree(self.c)
        git("worktree", "add", "-q", "--detach", str(self.c), self.m, cwd=other)
        self.refused_untouched("is not a clone")

    def test_a_linked_clone_refuses(self):
        real = self.t / "real"
        self.c.rename(real)
        self.c.symlink_to(real)
        self.refused_untouched("missing or a link")

    # --- THE MIX-UP: T0's results have the clone's name without "-deploy"
    def retarget(self, new):
        """The script with the clone's literal in ROWS and COUNTS replaced by new; KEEP stays."""
        def t(s):
            for line in (ROWS_LINE, COUNTS_LINE):
                self.assertEqual(len(line.findall(s)), 1)
                s = line.sub(lambda m: m.group(0).replace(str(self.c) + "|", str(new) + "|"), s)
            return s
        return t

    def results_as_clone(self, dest=None):
        """The worst case: where the results lie there is a clone at M whose counts agree, so only KEEP can tell."""
        dest = dest or self.results
        if dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.c.rename(dest)
        return dest

    def test_the_results_in_place_of_the_clone_refuse(self):
        so = self.refused_untouched(f"KEEP: {self.results} is or lies inside KEEP {self.results}", self.retarget(self.results))
        self.assertNotIn("PRECHECK OK", so)

    def test_the_results_refuse_even_if_every_check_would_pass(self):
        self.results_as_clone()
        so = self.refused_untouched(f"KEEP: {self.results} is or lies inside KEEP {self.results}", self.retarget(self.results))
        self.assertNotIn("PRECHECK OK", so)

    def test_the_mix_up_fixture_would_delete_without_the_guard(self):
        """The fixture is honest: without KEEP's guard the results' folder would go."""
        self.results_as_clone()
        rc, so, _ = self.run_s("delete_deploy.sh", "delete",
                               transform=lambda s: self.retarget(self.results)(s).replace(GUARD_LINE, "").replace(GUARD_RM, ""))
        self.assertEqual(rc, 0, so)
        self.assertFalse(self.results.exists())

    def test_the_guard_before_the_rm_alone_refuses(self):
        self.results_as_clone()
        so = self.refused_untouched("is or lies inside KEEP", lambda s: self.retarget(self.results)(s).replace(GUARD_LINE, ""))
        self.assertIn("PRECHECK OK", so)

    def test_a_second_delete_stops_and_the_results_stay(self):
        self.deleted()
        self.refused_untouched("missing or a link")

    def test_the_clone_as_a_link_to_the_results_refuses(self):
        self.results_as_clone()
        self.c.symlink_to(self.results)
        self.refused_untouched(f"KEEP: {self.c} is or lies inside KEEP {self.results}")

    def test_the_results_as_a_link_into_the_clone_refuse(self):
        shutil.rmtree(self.results)
        self.results.symlink_to(self.c / ".git")
        self.refused_untouched(f"KEEP: KEEP {self.results} resolves inside {self.c}")

    def test_the_results_as_a_link_to_the_clone_refuse(self):
        shutil.rmtree(self.results)
        self.results.symlink_to(self.c)
        self.refused_untouched(f"KEEP: {self.c} resolves into KEEP {self.results}")

    # --- KEEP, the other cases of rev 4 and rev 5
    def test_every_keep_folder_refuses(self):
        for k in KEEP_WANT:
            with self.subTest(keep=k):
                self.setUp()
                dest = self.results_as_clone(self.ps / k.rsplit("/", 1)[1])
                self.refused_untouched(f"KEEP: {dest} is or lies inside KEEP {dest}", self.retarget(dest))

    def test_inside_around_and_beside_the_canonical_path_refuse(self):
        self.refused_untouched(f"KEEP: {self.ps} contains KEEP", self.retarget(self.ps))
        dest = self.results_as_clone(self.results / "sub")
        self.refused_untouched("is or lies inside KEEP", self.retarget(dest))
        for bad in (f"{self.ps}//{RESULTS}/sub", f"{self.ps}/x/../{RESULTS}/sub", f"{self.ps}/./{RESULTS}/sub", f"{dest}/"):
            with self.subTest(bad=bad):
                self.refused_untouched(f"KEEP: {bad} is not a canonical path", self.retarget(bad))

    def test_a_keep_that_cannot_be_resolved_refuses(self):
        locked = self.t / "locked"
        (locked / "x").mkdir(parents=True)
        self.addCleanup(lambda: locked.exists() and locked.chmod(0o700))
        shutil.rmtree(self.results)
        for case, target in (("dangling", self.t / "gone"), ("loop", self.results), ("denied", locked / "x")):
            with self.subTest(case=case):
                self.results.symlink_to(target)
                locked.chmod(0o000 if case == "denied" else 0o700)
                self.refused_untouched(f"KEEP: KEEP {self.results} cannot be resolved")
                self.results.unlink()

    def test_a_keep_behind_an_unsearchable_directory_refuses(self):
        locked = self.t / "locked"
        (locked / "x").mkdir(parents=True)
        self.addCleanup(lambda: locked.exists() and locked.chmod(0o700))
        locked.chmod(0)
        def move(s):
            self.assertEqual(s.count(f"\n{self.results}'\n"), 1)
            return s.replace(f"\n{self.results}'\n", f"\n{locked}/x'\n")
        self.refused_untouched(f"KEEP: KEEP {locked}/x cannot be resolved", move)

    def test_a_clone_path_that_cannot_be_resolved_refuses_in_the_guard(self):
        (self.ps / "dangling").symlink_to(self.t / "gone")
        self.refused_untouched(f"KEEP: {self.ps}/dangling cannot be resolved", self.retarget(self.ps / "dangling"))

    # --- ours and writable
    def lock(self, d: Path, mode=0o555):
        self.addCleanup(lambda: d.exists() and d.chmod(0o755))
        d.chmod(mode)

    def test_a_write_protected_folder_is_listed_and_refuses(self):
        for d in (self.c, self.c / "code", self.c / ".git" / "refs"):
            with self.subTest(d=d.name):
                self.lock(d)
                self.assertIn("\nLOCKED 1\n", self.listing())
                self.refused_untouched(f"{self.c} is LOCKED: 1 of its directories")
                d.chmod(0o755)

    def test_an_unreadable_folder_is_listed_and_refuses(self):
        d = self.c / ".git" / "hooks"             # git never opens it (hooksPath), so only the checks see it
        self.lock(d, 0)
        self.assertIn("\nLOCKED unreadable\n", self.listing(1))
        rc, so, _ = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 2, so)
        self.assertIn("cannot be checked for write permission", so)
        self.assertTrue((self.c / "code/m.py").exists())

    def test_a_folder_of_another_user_refuses(self):
        def other(s):
            self.assertEqual(s.count('-user "$(id -u)"'), 1)
            return s.replace('-user "$(id -u)"', f'-user "{os.getuid() + 1}"')
        self.refused_untouched("is LOCKED:", other)

    def test_a_repository_fsmonitor_never_runs(self):
        """A core.fsmonitor helper named in the clone's own config writes a file if any git call runs it."""
        ran, helper = self.t / "fsmonitor-ran", self.t / "helper.sh"
        helper.write_text(f"#!/bin/sh\necho x >> {ran}\n")
        helper.chmod(0o755)
        git("config", "core.fsmonitor", str(helper), cwd=self.c)
        git("status", "--porcelain", cwd=self.c)
        self.assertTrue(ran.exists(), "the fixture's helper does not run at all")
        ran.unlink()
        self.listing()
        self.deleted()
        self.assertFalse(ran.exists())

    def test_wrong_usage_stops(self):
        for name, bad in (("list_deploy.sh", "delete"), ("delete_deploy.sh", "list")):
            rc, so, _ = self.run_s(name, bad)
            self.assertEqual(rc, 2, so)
            self.assertIn("STOP usage", so)


class Static(unittest.TestCase):
    def test_the_rows_the_keep_list_and_the_counts(self):
        s = sh("delete_deploy.sh")
        self.assertEqual(ROWS_LINE.findall(s), [f"{ROOT}/{CLONE}|{M}"])
        [keep] = KEEP_LINE.findall(s)
        self.assertEqual(keep.split("\n"), KEEP_WANT)
        self.assertEqual((s.count(GUARD_LINE), s.count(GUARD_RM + "  rm -rf")), (1, 1))
        self.assertLess(s.index(GUARD_LINE), s.index('[ "$COUNTS" != PENDING ]'))
        self.assertEqual(re.findall(r"^for DD in (.*); do$", sh("list_deploy.sh"), re.M), [f"{ROOT}/{CLONE}"])
        [counts] = COUNTS_LINE.findall(s)
        if LISTING is None:
            self.assertEqual(counts, "PENDING")
            return
        so = LISTING.read_bytes()
        self.assertEqual(hashlib.sha256(so).hexdigest(), LISTING_SHA256)
        so = so.decode()
        self.assertEqual(counts, row_from_listing(so))
        for line in (f"DD {ROOT}/{CLONE}", "CLONE dir-with-.git", f"HEAD {M}", "LOCKED 0", "OTHER 0", "UNPUSHED 0", "WORKTREES no"):
            self.assertEqual(so.splitlines().count(line), 1, line)

    def test_every_nersc_path_is_the_clone_or_a_keep_folder(self):
        for name, allowed in (("list_deploy.sh", {f"{ROOT}/{CLONE}"}), ("delete_deploy.sh", {f"{ROOT}/{CLONE}", *KEEP_WANT})):
            self.assertEqual(set(re.findall(r"/pscratch/[^\s|'\";]*", sh(name))), allowed)
            for word in ("sbatch", "hsi", "/global/cfs", "srun", "salloc", "chmod", "chown"):
                self.assertNotIn(word, sh(name), (name, word))

    def test_list_has_no_write_word(self):
        code = code_of("list_deploy.sh")
        for word in (" rm ", "rmdir", " mv ", " cp ", "mkdir", "touch", " > ", ">>", "truncate", "ln ",
                     "checkout", "clean", "-delete", "tee ", "-exec"):
            self.assertNotIn(word, code, word)

    def test_the_only_removal_is_by_the_pinned_literal(self):
        rms = [l.strip() for l in code_of("delete_deploy.sh").splitlines() if re.search(r"\brm\b|-delete|-exec", l)]
        self.assertEqual(rms, ['rm -rf --one-file-system -- "${DD:?}" || stop "rm $DD failed"'])

    def test_both_scripts_ask_the_same_questions(self):
        for f in ("locked", "others", "unpushed"):
            a, b = (re.findall(rf"^{f}\(\) \{{.*?^\}}$", sh(n), re.M | re.S) for n in ("list_deploy.sh", "delete_deploy.sh"))
            self.assertEqual(len(a), 1, f)
            self.assertEqual(a, b, f)

    def test_every_git_call_disables_hooks_and_fsmonitor(self):
        for name, n in (("list_deploy.sh", 4), ("delete_deploy.sh", 4)):
            calls = re.findall(r"(?:^|[ (;&|])git +(-\S.*)", code_of(name), re.M)
            self.assertEqual(len(calls), n, calls)
            for c in calls:
                self.assertTrue(c.startswith("-c core.hooksPath=/dev/null -c core.fsmonitor=false -C "), c)

    def test_the_pins(self):
        r = subprocess.run(["python3", "-I", "-B", str(HERE / "fill_cleanup_pins.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_difference_to_rev_10_is_the_whole_difference(self):
        """Taken back with vs-rev10.diff, the three scripts are rev 10's bytes."""
        t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, t, ignore_errors=True)
        for f in REV10:
            shutil.copy(HERE / f, t)
        r = subprocess.run(["patch", "-R", "-p1", "--fuzz=0", "-i", str(HERE / "vs-rev10.diff")], cwd=t, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual({f: hashlib.sha256((t / f).read_bytes()).hexdigest() for f in REV10}, REV10)

    def test_the_launcher_differs_from_rev_10_only_in_comments_and_the_two_pins(self):
        d = (HERE / "vs-rev10.diff").read_text().split("\n--- ")
        [c] = [x for x in d if "rev10/connect_cleanup.sh" in x.split("\n")[0]]
        changed = [l for l in c.split("\n")[2:] if l[:1] in "+-" and l]
        self.assertTrue(changed)
        for l in changed:
            self.assertRegex(l, r"^[+-](#|S[LF]_SHA=[0-9a-f]{64}$)")

    def test_the_launcher_refuses_bad_usage_before_any_gate(self):
        """On a copy whose snapshot folder (a constant the launcher lets a test rewrite) is a temp path: the fleet's own
        folder doesn't exist on every computer that runs this test."""
        t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, t, ignore_errors=True)
        text, n = re.subn(r"(?m)^SNAPROOT=/private/var/folders/\S+$", lambda m: f"SNAPROOT={t}/snap", sh("connect_cleanup.sh"))
        self.assertEqual(n, 1)
        launcher = t / "connect_cleanup.sh"
        launcher.write_text(text)
        for args in ([], ["a" * 64, "ACK-COV2D-X"], ["a" * 64, "ACK-COV2D-X", "fetch", "x"],
                     ["a" * 64, "ACK-COV2D-X", "list", "--force"], ["a" * 64, "ACK-COV2D-X", "delete", "x", "y"]):
            r = subprocess.run(["bash", str(launcher), *args], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=60)
            self.assertEqual(r.returncode, 2, (args, r.stdout, r.stderr))
            self.assertIn("REFUSED: usage", r.stdout)
        self.assertEqual([x.name for x in t.iterdir()], ["connect_cleanup.sh"])


if __name__ == "__main__":
    unittest.main()
