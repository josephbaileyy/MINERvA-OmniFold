"""list_deploy.sh and delete_deploy.sh on a made-up scratch: a real clone with a worktree in a temp folder, the files outside
them with their real names and sizes (as holes), and each script's literals (the scratch root, the two commits) mapped onto it.
Beside it: the production folder, whose name is nearly the same; it must stay byte for byte. Plus the launcher's usage gates.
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
NAME = "ensemble-debug-arraysa-universes-20261211T022921Z"
PRODUCTION = "ensemble-arraysa-universes-20261211T033148Z"      # KEEP
MW = "87277f098637c26f3431ec92467e1909e93faef1"
MP = "4231b14de5ea693e92cb31b1358a816b5c2f6625"
FS4 = HERE.parent / "deploy-cleanup-fs4-20261225"
#: the committed list whose facts the delete pins
LISTING = HERE / "receipts/list-20261226T134151Z/s.out.txt"
LISTING_SHA256 = "472195b06475468f1a15de648152698f0944f7175532f6f2c6b00728d31580aa"
FACTS_LINE = "\nFACTS='PENDING'\n"
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def sh(name):
    return (HERE / name).read_text()


def code_of(name):
    """The script without its comments and without the list of known names."""
    s = re.sub(r"^EXPECT='[^']*'$", "EXPECT=", sh(name), flags=re.M)
    return "\n".join(re.sub(r" +# .*", "", l) for l in s.split("\n") if not l.lstrip().startswith("#"))


def block(name):
    [b] = re.findall(r"^# >>> facts.*?^# <<< facts$", sh(name), re.M | re.S)
    return b


EXPECT = [l.split("\t") for l in re.search(r"^EXPECT='([^']*)'$", sh("list_deploy.sh"), re.M).group(1).split("\n")]


def git(*a, cwd=None):
    return subprocess.run(["git", *a], cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def fingerprint(d: Path):
    rows = []
    for p in sorted(d.rglob("*")):
        st = p.lstat()
        small = p.is_file() and not p.is_symlink() and st.st_size < 1 << 20
        rows.append((str(p.relative_to(d)), st.st_mode, st.st_size, st.st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest() if small else ""))
    return rows


def facts_of(so: str) -> str:
    """The list's facts: everything between its host line and its end line."""
    lines = so.splitlines()
    assert lines[0].startswith("host=") and lines[-1].startswith("end="), so
    return "\n".join(lines[1:-1])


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
        self.ps = self.t / "ps"
        self.map = {ROOT: str(self.ps), MW: commits[1], MP: commits[0]}
        self.pw = self.ps / NAME
        for kind, size, path in EXPECT:
            p = self.pw / path
            if kind == "d":
                p.mkdir(parents=True, exist_ok=True)
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                with open(p, "wb") as f:
                    f.truncate(int(size))
        self.w = self.pw / "deploy/wrapper"
        self.p = self.pw / f"deploy/producer-{commits[0]}"
        (self.pw / f"deploy/producer-{MP}").rmdir()
        git("clone", "-q", str(src), str(self.w))
        git("checkout", "-q", "--detach", commits[1], cwd=self.w)
        git("worktree", "add", "-q", "--detach", str(self.p), commits[0], cwd=self.w)
        for c in (self.w, self.p):               # as a Python job leaves it
            (c / "code/__pycache__").mkdir()
            (c / "code/__pycache__/m.cpython-311.pyc").write_bytes(b"pyc")
        self.prod = self.ps / PRODUCTION
        for q in (self.prod / "attempts/a/r.npz", self.prod / "deploy/wrapper/code/m.py", self.ps / "other/x"):
            q.parent.mkdir(parents=True)
            q.write_text("keep\n")
        self.facts = facts_of(self.listing())

    def run_s(self, name, mode, transform=None, pinned=True):
        s = sh(name)
        for k, v in self.map.items():
            s = s.replace(k, v)
        if name == "delete_deploy.sh" and pinned:
            s = re.sub(r"^FACTS='[^']*'$", lambda m: f"FACTS='{self.facts}'", s, count=1, flags=re.M)
        if transform:
            s = transform(s)
        q = self.t / name
        q.write_text(s)
        with open(q) as fh:
            r = subprocess.run(["env", "-i", "PATH=/usr/bin:/bin", "HOME=/tmp", "bash", "--noprofile", "--norc", "-s", mode],
                               stdin=fh, capture_output=True, text=True, timeout=120)
        return r.returncode, r.stdout, r.stderr

    def listing(self, rc_want=0):
        rc, so, se = self.run_s("list_deploy.sh", "list")
        self.assertEqual(rc, rc_want, so + se)
        self.assertRegex(so.splitlines()[-1], rf"^end=\S+ rc={rc_want}$")
        return so

    def refused(self, needle, transform=None, pinned=True):
        before = fingerprint(self.ps)
        rc, so, se = self.run_s("delete_deploy.sh", "delete", transform, pinned)
        self.assertEqual(rc, 2, so + se)
        self.assertIn(needle, so)
        self.assertNotIn("REMOVED", so)
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=2$")
        self.assertEqual(fingerprint(self.ps), before)
        return so

    def deleted(self, transform=None):
        rest = lambda: [r for r in fingerprint(self.ps) if r[0].split("/")[0] != NAME]
        before = rest()
        self.assertGreater(len(before), 5)
        rc, so, se = self.run_s("delete_deploy.sh", "delete", transform)
        self.assertEqual(rc, 0, so + se)
        self.assertFalse(os.path.lexists(self.pw))
        self.assertEqual(rest(), before)
        self.assertEqual(re.findall(r"^REMOVED (.*)$", so, re.M), [str(self.pw)])
        return so

    def relist(self, *lines):
        """The list shows these lines, and the delete is pinned to that very list: only MUST can stop it then."""
        so = self.listing()
        for l in lines:
            self.assertIn(f"\n{l}\n", so)
        self.facts = facts_of(so)

    # --- the list
    def test_the_known_list_agrees_with_the_listing_of_12_december(self):
        """Another record: entries and bytes per part, with 4,096 for each directory."""
        for part, size, n in (("debug", 1744152675, 56), ("tables", 1201198, 2), ("logs", 15101, 5), ("job", 13389, 2)):
            rows = [z for k, z, p in EXPECT if p.split("/")[0] == part]
            self.assertEqual((len(rows), sum(4096 if z == "-" else int(z) for z in rows)), (n, size), part)

    def test_the_list_prints_every_fact_and_writes_nothing(self):
        f = self.w / "code/m.py"                 # a new time, the same bytes: git would like to rewrite its index
        os.utime(f, (f.stat().st_atime + 100, f.stat().st_mtime + 100))
        before = fingerprint(self.ps)
        so = self.listing()
        self.assertEqual(fingerprint(self.ps), before)
        n = lambda d: 1 + sum(1 for _ in d.rglob("*"))
        self.assertEqual(facts_of(so).split("\n"), [
            f"FOLDER {self.pw}", f"KIND deploy {n(self.pw / 'deploy')} LOCKED 0", "KIND debug 56 LOCKED 0", "KIND logs 5 LOCKED 0",
            "KIND job 2 LOCKED 0", "KIND tables 2 LOCKED 0", "KIND top 4 LOCKED 0", f"KIND all {n(self.pw)} LOCKED 0", "OUTSIDE 0",
            f"HEAD wrapper {self.map[MW]}", "DIRTY wrapper 1", "OTHER wrapper 0", "UNPUSHED wrapper 0",
            f"HEAD producer {self.map[MP]}", "DIRTY producer 1", "OTHER producer 0", "UNPUSHED producer 0",
            f"WORKTREE {self.p}/.git", "LINKS-IN 0", "BORROWERS 0"])

    def test_missing_linked_or_unreadable_ends_1(self):
        real = self.t / "real"
        self.pw.rename(real)
        self.assertIn(f"MISSING-OR-LINK {self.pw}", self.listing(1))
        self.pw.symlink_to(real)
        self.assertIn(f"MISSING-OR-LINK {self.pw}", self.listing(1))
        self.pw.unlink()
        real.rename(self.pw)
        d = self.pw / "debug/table"
        self.addCleanup(lambda: d.exists() and d.chmod(0o755))
        d.chmod(0)
        self.assertIn("KIND debug unreadable", self.listing(1))
        self.refused_unread("the folder cannot be checked: KIND debug unreadable")

    def refused_unread(self, needle):
        rc, so, _ = self.run_s("delete_deploy.sh", "delete")
        self.assertEqual(rc, 2, so)
        self.assertIn(needle, so)
        self.assertTrue((self.pw / "debug.jobid").exists())

    # --- the delete
    def test_delete_removes_the_folder_and_nothing_else(self):
        so = self.deleted()
        self.assertIn(f"PRECHECK OK {self.pw}\n", so)
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=0$")
        self.refused("MISSING-OR-LINK")          # a second one stops

    def test_pending_facts_refuse(self):
        self.refused("FACTS is PENDING", lambda s: re.sub(r"^FACTS='[^']*'$", "FACTS='PENDING'", s, count=1, flags=re.M))

    def test_any_fact_that_differs_from_the_list_refuses(self):
        (self.w / "code/__pycache__/late.cpython-311.pyc").write_bytes(b"x")     # an allowed kind: only the comparison sees it
        self.refused("the facts differ from the list's: < KIND deploy")

    def test_something_unknown_outside_the_checkouts_is_named_and_refuses(self):
        def grown():
            with open(self.pw / "debug/debug-run.json", "ab") as f:
                f.write(b"x")
        cases = {
            "a new file": (lambda: (self.pw / "debug/result.npz").write_bytes(b"x"), 1, "EXTRA f\t1\tdebug/result.npz"),
            "a file at the top": (lambda: (self.pw / "notes.txt").write_bytes(b""), 1, "EXTRA f\t0\tnotes.txt"),
            "an empty folder": (lambda: (self.pw / "runs").mkdir(), 1, "EXTRA d\t-\truns"),
            "beside the checkouts": (lambda: (self.pw / "deploy/wrapper2").mkdir(), 1, "EXTRA d\t-\tdeploy/wrapper2"),
            "another size": (grown, 2, "EXTRA f\t15701\tdebug/debug-run.json"),
            "missing": (lambda: (self.pw / "tables/arrays-a-universes.json").unlink(), 1, "MISSING f\t1197102\ttables/arrays-a-universes.json"),
            "a pipe": (lambda: os.mkfifo(self.pw / "logs/pipe"), 1, "EXTRA p\t0\tlogs/pipe"),
        }
        for case, (do, n, line) in cases.items():
            with self.subTest(case=case):
                self.setUp()
                do()
                self.relist(f"OUTSIDE {n}", f"OUTSIDE-PATH {line}")
                self.refused("not among the facts: OUTSIDE 0")

    def test_other_paths_in_either_checkout_are_named_and_refuse(self):
        def staged(c):
            (c / "code/new.py").write_text("x\n")
            git("add", "code/new.py", cwd=c)
        cases = {
            " M code/m.py": lambda c: (c / "code/m.py").write_text("x = 9\n"),
            " D code/m.py": lambda c: (c / "code/m.py").unlink(),
            "?? notes.txt": lambda c: (c / "notes.txt").write_text("x\n"),
            "!! code/result.npz": lambda c: (c / "code/result.npz").write_bytes(b"x"),
            "!! code/__pycache__/r.npz": lambda c: (c / "code/__pycache__/r.npz").write_bytes(b"x"),
            "!! code/m.pyc": lambda c: (c / "code/m.pyc").write_bytes(b"x"),
            "-- runs": lambda c: (c / "runs").mkdir(),
            "-- code/pipe": lambda c: os.mkfifo(c / "code/pipe"),
            "A  code/new.py": staged,
        }
        for k in ("wrapper", "producer"):
            for line, do in cases.items():
                with self.subTest(checkout=k, line=line):
                    self.setUp()
                    do(self.w if k == "wrapper" else self.p)
                    self.relist(f"OTHER {k} 1", f"OTHER-{k}-PATH {line}")
                    self.refused(f"not among the facts: OTHER {k} 0")

    def test_the_list_names_at_most_200_and_counts_all(self):
        for i in range(203):
            (self.w / f"n{i:03d}.txt").write_text("")
        so = self.listing()
        self.assertIn("\nOTHER wrapper 203\n", so)
        self.assertEqual(so.count("OTHER-wrapper-PATH "), 200)

    def test_own_commits_and_stashes_refuse(self):
        for case in ("left behind", "branch", "stash", "in the worktree"):
            with self.subTest(case=case):
                self.setUp()
                c = self.p if case == "in the worktree" else self.w
                head = git("rev-parse", "HEAD", cwd=c)
                if case == "branch":
                    git("checkout", "-q", "-b", "own", cwd=c)
                (c / "code/m.py").write_text("x = 7\n")
                git(*(("stash", "-q") if case == "stash" else ("commit", "-q", "-a", "-m", "own")), cwd=c)
                git("checkout", "-q", "--detach", head, cwd=c)
                so = self.listing()
                self.facts = facts_of(so)
                self.assertRegex(so, rf"\nUNPUSHED {'producer' if case == 'in the worktree' else 'wrapper'} [1-9]\n")
                self.refused("not among the facts: UNPUSHED wrapper 0" if "UNPUSHED wrapper 0" not in so else "not among the facts: UNPUSHED producer 0")

    def test_another_commit_refuses(self):
        for k, m in (("wrapper", MW), ("producer", MP)):
            with self.subTest(k=k):
                self.setUp()
                git("checkout", "-q", "--detach", "origin/main", cwd=self.w if k == "wrapper" else self.p)
                self.relist()
                self.refused(f"not among the facts: HEAD {k} {self.map[m]}")

    def test_only_the_one_worktree_is_accepted(self):
        git("worktree", "add", "-q", "--detach", str(self.ps / "lane"), "HEAD", cwd=self.w)
        self.relist(f"WORKTREE {self.ps}/lane/.git", f"WORKTREE {self.p}/.git")
        self.refused("another folder is a worktree of")
        self.setUp()
        git("worktree", "move", str(self.p), str(self.ps / "moved"), cwd=self.w)
        self.assertIn("OUTSIDE 1\n", self.listing(1))
        self.refused("the folder cannot be checked: NOT-THE-CLONE-AND-ITS-WORKTREE")
        self.setUp()
        gd = self.w / ".git/worktrees" / os.listdir(self.w / ".git/worktrees")[0] / "gitdir"
        gd.write_text(f"{self.ps}/elsewhere/.git\n")
        self.relist(f"WORKTREE {self.ps}/elsewhere/.git")
        self.refused(f"not among the facts: WORKTREE {self.p}/[.]git")

    def test_a_link_into_the_folder_refuses(self):
        cases = {"top level": ("short", lambda: self.pw / "debug", 1), "in an ensemble folder": (f"{PRODUCTION}/dbg", lambda: self.pw, 1),
                 "relative": ("rel", lambda: Path(NAME) / "logs", 1), "through another link": ("two", lambda: self.ps / "one", 2)}
        for case, (at, to, n) in cases.items():
            with self.subTest(case=case):
                self.setUp()
                if n == 2:
                    (self.ps / "one").symlink_to(self.pw)
                (self.ps / at).symlink_to(to())
                self.relist(f"LINKS-IN {n}", f"LINKS-IN-PATH {self.ps / at}")
                self.refused("not among the facts: LINKS-IN 0")

    def test_a_link_elsewhere_is_none(self):
        (self.ps / "near").symlink_to(self.ps / (NAME + "-2"))
        (self.ps / "prod").symlink_to(self.prod)
        self.assertIn("\nLINKS-IN 0\n", self.listing())
        self.deleted()

    def test_a_borrower_of_git_objects_refuses_and_its_list_keeps_its_time(self):
        for at in ("borrower", f"{PRODUCTION}/deploy/producer", "ensemble-x/deploy"):
            with self.subTest(at=at):
                self.setUp()
                git("clone", "-q", "--shared", "--no-checkout", str(self.w), str(self.ps / at))
                a = self.ps / at / ".git/objects/info/alternates"
                os.utime(a, (1, 1))
                self.relist("BORROWERS 1", f"BORROWERS-PATH {self.ps / at}/.git")
                self.assertEqual(a.stat().st_atime, 1)
                self.refused("not among the facts: BORROWERS 0")
        git("clone", "-q", "--shared", "--no-checkout", str(self.src), str(self.ps / "from-elsewhere"))
        self.assertIn("\nBORROWERS 1\n", self.listing())

    def test_what_is_not_writable_is_counted_and_refuses(self):
        for d, k in ((self.pw / "debug/logs", "debug"), (self.w / "code", "deploy"), (self.pw, "top")):
            with self.subTest(k=k):
                self.addCleanup(lambda d=d: d.exists() and d.chmod(0o755))
                d.chmod(0o555)
                so = self.listing()
                self.assertRegex(so, rf"\nKIND {k} [0-9]+ LOCKED 1\n(.*\n)*KIND all [0-9]+ LOCKED 1\n")
                self.facts = facts_of(so)
                self.refused("not among the facts: KIND all [0-9]+ LOCKED 0")
                d.chmod(0o755)

    def test_another_owner_refuses(self):
        def other(s):
            self.assertEqual(s.count('! -user "$(id -u)"'), 1)
            return s.replace('! -user "$(id -u)"', f'! -user "{os.getuid() + 1}"')
        self.refused("not among the facts: KIND all [0-9]+ LOCKED 0", other)

    # --- THE MIX-UP: the production folder has nearly the same name
    def retarget(self, new):
        def t(s):
            self.assertEqual(s.count(f"\nPW=$SCR/{NAME}\n"), 1)
            return s.replace(f"\nPW=$SCR/{NAME}\n", f"\nPW={new}\n")
        return t

    def test_the_production_folder_refuses_even_if_every_check_would_pass(self):
        shutil.rmtree(self.prod)
        git("worktree", "move", str(self.p), str(self.t / "p"), cwd=self.w)
        self.pw.rename(self.prod)
        w = self.prod / "deploy/wrapper"
        git("worktree", "repair", str(self.t / "p"), cwd=w)
        git("worktree", "move", str(self.t / "p"), str(self.prod / "deploy" / self.p.name), cwd=w)
        t = self.retarget(self.prod)
        rc, so, se = self.run_s("list_deploy.sh", "list", t)
        self.assertEqual(rc, 0, so + se)
        self.facts = facts_of(so)
        so = self.refused(f"KEEP: {self.prod} is or lies inside KEEP {self.prod}", t)
        self.assertNotIn("PRECHECK OK", so)
        first, second = '\nkeep_guard "$PW"\n', '\nkeep_guard "${PW:?}"\n'
        so = self.refused("is or lies inside KEEP", lambda s: t(s).replace(first, "\n"))      # the guard right before the rm alone
        self.assertIn("PRECHECK OK", so)
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", lambda s: t(s).replace(first, "\n").replace(second, "\n"))
        self.assertEqual(rc, 0, so)              # the fixture is honest: without the guard the folder would go
        self.assertFalse(self.prod.exists())

    def test_keep_through_links_and_around(self):
        self.refused(f"KEEP: {self.ps} contains KEEP", self.retarget(self.ps))
        self.refused("is not a canonical path", self.retarget(f"{self.ps}/x/../{PRODUCTION}"))
        shutil.rmtree(self.prod)
        self.prod.symlink_to(self.pw)
        self.refused(f"KEEP: {self.pw} resolves into KEEP {self.prod}")
        self.prod.unlink()
        self.prod.symlink_to(self.pw / "debug")
        self.refused(f"KEEP: KEEP {self.prod} resolves inside {self.pw}")

    def test_a_repository_helper_never_runs(self):
        ran, helper = self.t / "ran", self.t / "helper.sh"
        helper.write_text(f"#!/bin/sh\necho x >> {ran}\n")
        helper.chmod(0o755)
        git("config", "core.fsmonitor", str(helper), cwd=self.w)
        git("status", "--porcelain", cwd=self.w)
        self.assertTrue(ran.exists(), "the fixture's helper does not run at all")
        ran.unlink()
        self.relist()
        self.deleted()
        self.assertFalse(ran.exists())

    def test_wrong_usage_stops(self):
        for name, bad in (("list_deploy.sh", "delete"), ("delete_deploy.sh", "list")):
            rc, so, _ = self.run_s(name, bad)
            self.assertEqual(rc, 2, so)
            self.assertIn("STOP usage", so)


class Static(unittest.TestCase):
    def test_both_scripts_ask_the_same_questions(self):
        self.assertEqual(block("list_deploy.sh"), block("delete_deploy.sh"))

    def test_the_folder_the_commits_and_the_known_files(self):
        for line in (f"SCR={ROOT}", f"PW=$SCR/{NAME}"):
            self.assertEqual(block("delete_deploy.sh").split("\n").count(line), 1)
        s = sh("delete_deploy.sh")
        self.assertIn(f"\nHEAD wrapper {MW}\n", s)
        self.assertIn(f"\nHEAD producer {MP}\n", s)
        self.assertEqual((len(EXPECT), sum(int(z) for k, z, _ in EXPECT if k == "f")), (71, 1745291221))
        keep = re.search(r"^KEEP='([^']*)'$", s, re.M).group(1).split("\n")
        old = re.search(r"^KEEP='([^']*)'$", (FS4 / "delete_deploy.sh").read_text(), re.M).group(1).split("\n")
        self.assertEqual(keep, old + [f"{ROOT}/{PRODUCTION}"])
        guard = lambda t: re.findall(r"^resolve\(\) \{.*?^\}\nkeep_guard\(\) \{.*?^\}$", t, re.M | re.S)
        self.assertEqual(guard(s), guard((FS4 / "delete_deploy.sh").read_text()))
        self.assertEqual(len(guard(s)), 1)

    def test_the_known_files_are_those_of_the_fetch(self):
        so = (HERE.parent / "arrays-a-run-20261211/fetch-20261211T024754Z/s.out").read_text()
        rows = [l.split("\t")[1:] for l in so[so.index("== MANIFEST"):].split("\n") if l.count("\t") == 2]
        self.assertEqual(sorted(rows), sorted([z, p] for k, z, p in EXPECT if k == "f"))

    def test_the_facts_are_pending_or_those_of_the_committed_list(self):
        facts = re.search(r"^FACTS='([^']*)'$", sh("delete_deploy.sh"), re.M).group(1)
        if LISTING is None:
            self.assertEqual(facts, "PENDING")
            return
        so = LISTING.read_bytes()
        self.assertEqual(hashlib.sha256(so).hexdigest(), LISTING_SHA256)
        self.assertEqual(facts, facts_of(so.decode()))

    def test_no_job_no_other_storage_and_one_removal(self):
        for name in ("list_deploy.sh", "delete_deploy.sh"):
            for word in ("sbatch", "hsi", "/global/cfs", "srun", "salloc", "chmod", "chown", "-delete", "-exec", " > ", ">>", "tee ", " mv ", " cp ", "mkdir",
                         "touch"):
                self.assertNotIn(word, code_of(name), (name, word))
        self.assertIsNone(re.search(r"\brm\b", code_of("list_deploy.sh")))
        self.assertEqual([l for l in code_of("delete_deploy.sh").splitlines() if re.search(r"\brm\b", l)],
                         ['rm -rf --one-file-system -- "${PW:?}" || stop "rm $PW failed"'])

    def test_every_git_call_goes_through_the_safe_one(self):
        code = code_of("delete_deploy.sh")
        self.assertEqual(re.findall(r"(?:^|[ (;&|{])git +(\S.*)", code, re.M), ['-c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$@" < /dev/null; }'])

    def test_the_launcher(self):
        r = subprocess.run(["python3", "-I", "-B", str(HERE / "fill_cleanup_pins.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        a, b = (t.split("\n") for t in ((FS4 / "connect_cleanup.sh").read_text(), sh("connect_cleanup.sh")))
        self.assertEqual(len(a), len(b))
        for x, y in zip(a, b):
            if x != y:
                self.assertRegex(y, r"^(#|S[LF]_SHA=[0-9a-f]{64}$)")
        t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, t, ignore_errors=True)
        text, n = re.subn(r"(?m)^SNAPROOT=/private/var/folders/\S+$", lambda m: f"SNAPROOT={t}/snap", sh("connect_cleanup.sh"))
        self.assertEqual(n, 1)
        (t / "c.sh").write_text(text)
        for args in ([], ["0" * 64, "ACK-COV2D-X"], ["0" * 64, "ACK-COV2D-X", "submit"], ["x", "ACK-COV2D-X", "list"], ["0" * 64, "x", "list"],
                     ["0" * 64, "ACK-COV2D-X", "delete", "--force"], ["0" * 64, "ACK-COV2D-X", "list", "--check-only"]):
            r = subprocess.run(["bash", str(t / "c.sh"), *args], capture_output=True, text=True, env={"PATH": os.environ["PATH"], "HOME": str(t)})
            self.assertIn(r.returncode, (2, 3), (args, r.stdout + r.stderr))
            self.assertIn("REFUSED", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
