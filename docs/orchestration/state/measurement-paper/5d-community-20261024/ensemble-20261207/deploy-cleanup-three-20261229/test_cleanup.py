"""list_deploy.sh and delete_deploy.sh on a made-up scratch: for each of the three places a real clone with its worktrees in a temp
folder, the files outside them with their real names and sizes (as holes), and each script's literals (the scratch root, the
commits) mapped onto it. Beside them: what stays of the first run, and folders with nearly the same names; all that must stay byte
for byte. Plus the launcher's usage gates. Run: python3 -B test_cleanup.py"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
DEBUG = ENS / "deploy-cleanup-debug-20261226"
ROOT = "/pscratch/sd/j/josephrb"
R2 = "ensemble-ll5d-pilot-part-resmoke2-20261211"
TR = {"resmoke2": R2, "smoke-r": "ensemble-final-smoke-reval-20261220", "submit-r": "ensemble-final-reval-20261220"}
PW = {**TR, "resmoke2": R2 + "/deploy"}
DD = {t: n + "/deploy" for t, n in TR.items()}
FOUR = ["4f5a613f383d3776db0be64eccc05e2d89af4a86", "66cf3129a10742c633842ca5c5ef0840a3039562",
        "abdc88c52b909cfc1eb658ae97bd9defc8f640e7", "ee299e106ca0a79fc5710666a9bcb3a9587f4677"]
WM = {"resmoke2": "e52c0a888c64bb3e2446d03701aeaddfe8a599f5", "smoke-r": "b5ee4f7fde9f60e590c2e6565de74afd3232e956",
      "submit-r": "b5ee4f7fde9f60e590c2e6565de74afd3232e956"}
PC = {"resmoke2": ["a08982dab5109e8f8037c9dd3319235bf46a6f1c", FOUR[2]], "smoke-r": FOUR, "submit-r": FOUR}
COMMITS = sorted({*WM.values(), *sum(PC.values(), [])})
NEAR = "ensemble-final-smoke-20261211"            # KEEP; nearly the name of smoke-r
FETCH = {"smoke-r": ENS / "final-members-20261210/smoke-r-run/fetch-20261226T175635Z/s.out.txt",
         "submit-r": ENS / "final-members-20261210/submit-r-run/fetch-20261227T085234Z/s.out.txt"}
LISTING12 = ENS.parents[2] / "pscratch-listing-20261212/listing-20261212T111213Z/listing.txt"
#: the committed list whose facts the delete pins
LISTING = HERE / "receipts/list-20261231T195424Z/s.out.txt"
LISTING_SHA256 = "72152ece95a5d1ed29dda565aa0bc58405d9e1ed8be0020573fa168805714038"
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def sh(name):
    return (HERE / name).read_text()


def code_of(name):
    """The script without its comments and without the lists of known names."""
    s = re.sub(r"^(EXPECT_\w+)='[^']*'$", r"\1=", sh(name), flags=re.M)
    return "\n".join(re.sub(r" +# .*", "", l) for l in s.split("\n") if not l.lstrip().startswith("#"))


def block(name):
    [b] = re.findall(r"^# >>> facts.*?^# <<< facts$", sh(name), re.M | re.S)
    return b


EXPECT = {t: [l.split("\t") for l in re.search(rf"^EXPECT_{v}='([^']*)'$", sh("list_deploy.sh"), re.M).group(1).split("\n")]
          for t, v in (("smoke-r", "SMOKE"), ("submit-r", "SUBMIT"))}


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
    """The list's facts: everything between its first two lines (host, folders looked into) and its end line."""
    lines = so.splitlines()
    assert lines[0].startswith("host=") and lines[1].startswith("LOOKED-IN ") and lines[-1].startswith("end="), so
    return "\n".join(lines[2:-1])


class Remote(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t, ignore_errors=True)
        self.src = src = self.t / "src"
        (src / "code").mkdir(parents=True)
        (src / "big").mkdir()
        git("init", "-q", "-b", "main", str(src))
        (src / ".gitignore").write_text("*.pyc\n__pycache__/\n*.npz\nbuild/\n")
        (src / "big/x.txt").write_text("x\n")
        self.map = {}
        for k, c in enumerate([*COMMITS, None]):
            (src / "code/m.py").write_text(f"x = {k}\n")
            git("add", ".", cwd=src)
            git("commit", "-q", "-m", str(k), cwd=src)
            if c:
                self.map[c] = git("rev-parse", "HEAD", cwd=src)
        self.ps = self.t / "ps"
        self.map[ROOT] = str(self.ps)
        self.targets = "resmoke2 smoke-r submit-r"
        self.pw = {t: self.ps / p for t, p in PW.items()}
        self.tr = {t: self.ps / p for t, p in TR.items()}
        self.w = {t: self.ps / d / "wrapper" for t, d in DD.items()}
        self.p = {t: [self.ps / d / f"producer-{self.map[c]}" for c in PC[t]] for t, d in DD.items()}
        for t, rows in EXPECT.items():
            for kind, size, path in rows:
                for c in FOUR:                   # some names hold a commit
                    path = path.replace(c, self.map[c])
                p = self.pw[t] / path
                if kind == "d" and not path.startswith("deploy/"):
                    p.mkdir(parents=True, exist_ok=True)
                elif kind == "f":
                    p.parent.mkdir(parents=True, exist_ok=True)
                    with open(p, "wb") as f:
                        f.truncate(int(size))
        for i in range(101):                     # what stays of the first run: 105 entries with the run's folder itself
            q = self.tr["resmoke2"] / ("logs" if i % 2 else "refs/deep") / f"{i}.txt"
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_text(str(i))
        for t in TR:
            git("clone", "-q", "--no-checkout", str(src), str(self.w[t]))
            if t != "resmoke2":                  # as the two later runs made them: a few of the commit's files only
                git("sparse-checkout", "set", "--no-cone", "/code/", "/.gitignore", cwd=self.w[t])
            git("checkout", "-q", "--detach", self.map[WM[t]], cwd=self.w[t])
            for c, p in zip(PC[t], self.p[t]):
                git("worktree", "add", "-q", "--detach", str(p), self.map[c], cwd=self.w[t])
            for c in (self.w[t], *self.p[t]):    # as a Python job leaves it
                (c / "code/__pycache__").mkdir()
                (c / "code/__pycache__/m.cpython-311.pyc").write_bytes(b"pyc")
        self.near = self.ps / NEAR
        for q in (self.near / "main/r.npz", self.near / "deploy/wrapper/code/m.py", self.ps / "other/x", self.ps / f"{R2}.sealed/x"):
            q.parent.mkdir(parents=True)
            q.write_text("keep\n")
        self.facts = None

    def run_s(self, name, mode, transform=None, pinned=True):
        s = sh(name)
        for k, v in self.map.items():            # the scratch root also stands in names below refs/: those stay
            s = re.sub("(?<!refs)" + re.escape(k), v, s)
        s, n = re.subn(r"^TARGETS='[^']*'$", f"TARGETS='{self.targets}'", s, flags=re.M)
        self.assertEqual(n, 1)
        if name == "delete_deploy.sh" and not pinned:        # as before the list
            s = re.sub(r"^FACTS='[^']*'$", "FACTS='PENDING'", s, count=1, flags=re.M)
        if name == "delete_deploy.sh" and pinned:
            if self.facts is None:
                self.facts = facts_of(self.listing())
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

    def rest(self, gone):
        """Everything but the places that go; the first run's folder itself gets a new time when deploy/ goes."""
        rows = [r for r in fingerprint(self.ps) if not any(r[0] == PW[t] or r[0].startswith(PW[t] + "/") for t in gone)]
        return [r[:2] if r[0] == R2 else r for r in rows]

    def deleted(self, transform=None):
        gone = self.targets.split()
        before = self.rest(gone)
        self.assertGreater(len(before), 105)
        rc, so, se = self.run_s("delete_deploy.sh", "delete", transform)
        self.assertEqual(rc, 0, so + se)
        for t in gone:
            self.assertFalse(os.path.lexists(self.pw[t]))
        self.assertEqual(self.rest(gone), before)
        self.assertEqual(re.findall(r"^REMOVED (.*)$", so, re.M), [str(self.pw[t]) for t in gone])
        return so

    def relist(self, *lines):
        """The list shows these lines, and the delete is pinned to that very list: only MUST can stop it then."""
        so = self.listing()
        for l in lines:
            self.assertIn(f"\n{l}\n", so)
        self.facts = facts_of(so)

    def fresh(self, targets):
        self.setUp()
        self.targets = targets

    # --- the list
    def test_the_list_prints_every_fact_and_writes_nothing(self):
        for t in TR:                             # a new time, the same bytes: git would like to rewrite its index
            f = self.w[t] / "code/m.py"
            os.utime(f, (f.stat().st_atime + 100, f.stat().st_mtime + 100))
        before = fingerprint(self.ps)
        so = self.listing()
        self.assertEqual(fingerprint(self.ps), before)
        n = lambda d: 1 + sum(1 for _ in d.rglob("*"))
        want = []
        for t in TR:
            pw, m = self.pw[t], lambda c: self.map[c]
            want += [f"TARGET {t}", f"FOLDER {pw}", "PARENT LOCKED 0"]
            if t == "resmoke2":
                want += ["KEPT 105 " + re.search(r"^KEPT 105 ([0-9a-f]{64})$", so, re.M).group(1)]
                parts = {"wrapper": None, **{f"producer-{m(c)}": None for c in PC[t]}}
            else:
                parts = {"deploy": None, "job": 2, "logs": 5, "main": None, "refs": None, "refs-tar": None, "repeat": None}
            want += [f"KIND {k} {n(pw / k)} LOCKED 0" for k in parts]
            top = 1 + sum(1 for q in pw.iterdir() if not q.is_dir())
            want += [f"KIND top {top} LOCKED 0", f"KIND all {n(pw)} LOCKED 0", "OUTSIDE 0"]
            for name, c in (("wrapper", WM[t]), *((f"producer-{m(c)}", c) for c in PC[t])):
                want += [f"HEAD {name} {m(c)}", f"DIRTY {name} 1", f"OTHER {name} 0", f"UNPUSHED {name} 0"]
            want += sorted(f"WORKTREE {p}/.git" for p in self.p[t]) + ["LINKS-IN 0", "BORROWERS 0", "UNREAD 0"]
        self.assertEqual(facts_of(so).split("\n"), want)
        self.assertEqual(so.split("\n")[1], "LOOKED-IN 5 NOT-LOOKED-IN 1")       # the three runs, two near names; other/

    def test_what_stays_of_the_first_run_is_counted_and_a_change_is_seen(self):
        self.targets = "resmoke2"
        one = re.search(r"^KEPT .*$", self.listing(), re.M).group(0)
        f = self.tr["resmoke2"] / "logs/1.txt"
        for what, do, n in (("grown", lambda: f.write_text("longer"), 105), ("renamed", lambda: f.rename(f.with_name("x")), 105),
                            ("one less", lambda: f.with_name("x").unlink(), 104)):
            do()
            new = re.search(r"^KEPT .*$", self.listing(), re.M).group(0)
            self.assertNotEqual(new, one, what)
            self.assertTrue(new.startswith(f"KEPT {n} "), what)
            one = new
        self.relist()
        self.refused("resmoke2: not among the facts: KEPT 105")

    def test_one_place_that_fails_does_not_hide_the_others(self):
        real = self.t / "real"
        self.pw["smoke-r"].rename(real)
        so = self.listing(1)
        self.assertIn(f"\nTARGET smoke-r\nMISSING-OR-LINK {self.pw['smoke-r']}\nFAILED smoke-r\nTARGET submit-r\n", so)
        self.assertEqual(so.count("\nBORROWERS 0\n"), 2)
        self.pw["smoke-r"].symlink_to(real)
        self.assertIn(f"MISSING-OR-LINK {self.pw['smoke-r']}", self.listing(1))
        self.pw["smoke-r"].unlink()
        real.rename(self.pw["smoke-r"])
        run = self.tr["resmoke2"]                # the first run's folder is a link, deploy/ inside it is not
        run.rename(real)
        run.symlink_to(real)
        self.assertIn(f"MISSING-OR-LINK {self.pw['resmoke2']}\nFAILED resmoke2\n", self.listing(1))
        run.unlink()
        real.rename(run)
        self.pw["resmoke2"].rename(real)         # and the other way round
        self.pw["resmoke2"].symlink_to(real)
        self.assertIn(f"MISSING-OR-LINK {self.pw['resmoke2']}\nFAILED resmoke2\n", self.listing(1))
        self.pw["resmoke2"].unlink()
        real.rename(self.pw["resmoke2"])
        for d, line in ((self.pw["submit-r"] / "main/table", "KIND main unreadable"), (run / "refs/deep", "KEPT unreadable")):
            self.addCleanup(lambda d=d: d.exists() and d.chmod(0o755))
            d.chmod(0)
            self.assertIn(f"\n{line}\nFAILED ", self.listing(1))
            rc, so, _ = self.run_s("delete_deploy.sh", "delete", lambda s: s.replace("FACTS='PENDING'", "FACTS='x'"), pinned=False)
            self.assertEqual(rc, 2, so)
            self.assertIn(f"cannot be checked: {line}", so)
            self.assertNotIn("REMOVED", so)
            d.chmod(0o755)

    # --- the delete
    def test_delete_removes_the_three_and_nothing_else(self):
        so = self.deleted()
        for t in TR:
            self.assertIn(f"PRECHECK OK {self.pw[t]}\n", so)
        self.assertLess(so.rindex("PRECHECK OK"), so.index("REMOVED"))
        self.assertEqual(re.findall(r"^KEPT .*$", so, re.M), re.findall(r"^KEPT .*$", self.facts, re.M))
        self.assertTrue((self.tr["resmoke2"] / "logs/1.txt").exists())
        self.assertRegex(so.splitlines()[-1], r"^end=\S+ rc=0$")
        self.refused("MISSING-OR-LINK")          # a second one stops

    def test_a_place_taken_out_of_the_targets_stays(self):
        for left in ("resmoke2", "smoke-r submit-r", "resmoke2 submit-r"):
            with self.subTest(left=left):
                self.fresh(left)
                self.deleted()
                for t in set(TR) - set(left.split()):
                    self.assertTrue((self.w[t] / "code/m.py").exists())

    def test_a_fault_in_the_last_place_saves_all_three(self):
        (self.w["submit-r"] / "notes.txt").write_text("x\n")
        self.relist("OTHER wrapper 1")
        self.refused("submit-r: not among the facts: OTHER wrapper 0")

    def test_a_removal_that_fails_stops_the_rest(self):
        self.listing()
        rm = '  rm -rf --one-file-system -- "${PW:?}" ||'
        for by, needle in (("  false ||", "rm "), ("  true ||", "still exists")):
            with self.subTest(by=by):
                def t(s):
                    self.assertEqual(s.count(rm), 1)
                    return s.replace(rm, by)
                self.refused(f"STOP {needle}" if needle == "rm " else needle, t)

    def test_a_change_in_what_stays_stops_the_rest(self):
        rm = '  rm -rf --one-file-system -- "${PW:?}" ||'
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", lambda s: s.replace(rm, f'  echo new > "$TR/new"; {rm.strip()}'))
        self.assertEqual(rc, 2, so)
        self.assertIn(f"what stays in {self.tr['resmoke2']} has changed: KEPT 106 ", so)
        self.assertEqual(so.count("REMOVED"), 1)
        self.assertTrue(self.pw["smoke-r"].exists() and self.pw["submit-r"].exists())

    def test_pending_facts_no_target_and_an_unknown_one_refuse(self):
        self.refused("FACTS is PENDING", pinned=False)
        self.targets = "resmoke2"
        self.facts = facts_of(self.listing())
        for t, needle in (("", "no target"), ("resmoke2 nothing", "UNKNOWN TARGET nothing\nSTOP unknown target\n")):
            self.targets = t
            self.refused(needle)

    def test_any_fact_that_differs_from_the_list_refuses(self):
        self.facts = facts_of(self.listing())
        (self.w["resmoke2"] / "code/__pycache__/late.cpython-311.pyc").write_bytes(b"x")     # an allowed kind: only the comparison sees it
        self.refused("the facts differ from the list's: < KIND wrapper")

    def test_something_unknown_outside_the_checkouts_is_named_and_refuses(self):
        def grown(pw):
            with open(pw / "main/pilot-run.json", "ab") as f:
                f.write(b"x")
        size = {p: z for k, z, p in EXPECT["smoke-r"]}
        cases = {
            "a new file": ("smoke-r", lambda d: (d / "main/result.npz").write_bytes(b"x"), 1, "EXTRA f\t1\tmain/result.npz"),
            "a file at the top": ("submit-r", lambda d: (d / "notes.txt").write_bytes(b""), 1, "EXTRA f\t0\tnotes.txt"),
            "an empty folder": ("smoke-r", lambda d: (d / "runs").mkdir(), 1, "EXTRA d\t-\truns"),
            "beside the checkouts": ("submit-r", lambda d: (d / "deploy/wrapper2").mkdir(), 1, "EXTRA d\t-\tdeploy/wrapper2"),
            "beside the checkouts of the first": ("resmoke2", lambda d: (d / "x.log").write_bytes(b"x"), 1, "EXTRA f\t1\tx.log"),
            "another size": ("smoke-r", grown, 2, f"EXTRA f\t{int(size['main/pilot-run.json']) + 1}\tmain/pilot-run.json"),
            "missing": ("smoke-r", lambda d: (d / "main.jobid").unlink(), 1, f"MISSING f\t{size['main.jobid']}\tmain.jobid"),
            "a pipe": ("smoke-r", lambda d: os.mkfifo(d / "logs/pipe"), 1, "EXTRA p\t0\tlogs/pipe"),
        }
        for case, (t, do, n, line) in cases.items():
            with self.subTest(case=case):
                self.fresh(t)
                do(self.pw[t])
                self.relist(f"OUTSIDE {n}", f"OUTSIDE-PATH {line}")
                self.refused("not among the facts: OUTSIDE 0")

    def other_paths(self, t, i, only=None):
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
        for line, do in cases.items():
            if only in (None, line):
                with self.subTest(target=t, checkout=i, line=line):
                    self.fresh(t)
                    c = [self.w[t], *self.p[t]][i]
                    do(c)
                    self.relist(f"OTHER {c.name} 1", f"OTHER-{c.name}-PATH {line}")
                    self.refused(f"not among the facts: OTHER {c.name} 0")

    def test_other_paths_in_a_clone_are_named_and_refuse(self):
        self.other_paths("resmoke2", 0)

    def test_other_paths_in_a_worktree_are_named_and_refuse(self):
        self.other_paths("smoke-r", 4)

    def test_another_path_in_any_of_the_checkouts_refuses(self):
        for t in TR:
            for i in range(1 + len(PC[t])):
                self.other_paths(t, i, "?? notes.txt")

    def test_the_list_names_at_most_200_and_counts_all(self):
        self.targets = "resmoke2"
        for i in range(203):
            (self.w["resmoke2"] / f"n{i:03d}.txt").write_text("")
        so = self.listing()
        self.assertIn("\nOTHER wrapper 203\n", so)
        self.assertEqual(so.count("OTHER-wrapper-PATH "), 200)

    def test_own_commits_and_stashes_refuse(self):
        for t, case in (("resmoke2", "left behind"), ("smoke-r", "branch"), ("submit-r", "stash"), ("smoke-r", "in a worktree"), ("smoke-r", "own ref")):
            with self.subTest(case=case):
                self.fresh(t)
                c = self.p[t][1] if case == "in a worktree" else self.w[t]
                head = git("rev-parse", "HEAD", cwd=c)
                if case == "branch":
                    git("checkout", "-q", "-b", "own", cwd=c)
                (c / "code/m.py").write_text("x = 77\n")
                git(*(("stash", "-q") if case == "stash" else ("commit", "-q", "-a", "-m", "own")), cwd=c)
                if case == "own ref":            # neither a branch nor in the reflog
                    git("update-ref", "refs/keep/work", "HEAD", cwd=c)
                git("checkout", "-q", "--detach", head, cwd=c)
                if case == "own ref":
                    git("reflog", "expire", "--expire=all", "--all", cwd=c)
                so = self.listing()
                self.facts = facts_of(so)
                self.assertRegex(so, rf"\nUNPUSHED {c.name} [1-9]\n")
                self.refused("not among the facts: UNPUSHED ")

    def test_another_commit_refuses(self):
        for t, i in (("resmoke2", 0), ("resmoke2", 2), ("smoke-r", 0), ("submit-r", 3)):
            with self.subTest(t=t, i=i):
                self.fresh(t)
                c = [self.w[t], *self.p[t]][i]
                git("checkout", "-q", "--detach", "origin/main", cwd=c)
                self.relist()
                self.refused(f"not among the facts: HEAD {c.name} {self.map[[WM[t], *PC[t]][i]]}")

    def test_only_the_known_worktrees_are_accepted(self):
        for t in ("resmoke2", "smoke-r"):
            w, p = (self.fresh(t), self.w[t], self.p[t])[1:]
            git("worktree", "add", "-q", "--detach", str(self.ps / "lane"), "HEAD", cwd=w)
            self.relist(f"WORKTREE {self.ps}/lane/.git", f"WORKTREE {p[0]}/.git")
            self.refused("another folder is a worktree of")
            self.fresh(t)
            w, p = self.w[t], self.p[t]
            git("worktree", "move", str(p[1]), str(self.ps / "moved"), cwd=w)
            k = "KIND" if t == "resmoke2" else "NOT-A-WORKTREE"
            self.assertIn(f"\n{k} ", self.listing(1))
            self.refused(f"{t} cannot be checked: {k}", lambda s: s.replace("FACTS='PENDING'", "FACTS='x'"), pinned=False)
            self.fresh(t)
            w, p = self.w[t], self.p[t]
            for d in os.listdir(w / ".git/worktrees"):
                gd = w / ".git/worktrees" / d / "gitdir"
                if gd.read_text().strip() == f"{p[1]}/.git":
                    gd.write_text(f"{self.ps}/elsewhere/.git\n")
            self.relist(f"WORKTREE {self.ps}/elsewhere/.git")
            self.refused(f"not among the facts: WORKTREE {p[1]}/[.]git")

    def links(self, cases):
        for case, (t, at, to, n) in cases.items():
            with self.subTest(case=case):
                self.fresh(t)
                if at.startswith(R2):            # 105 entries again: only the link is wrong
                    (self.tr[t] / "logs/1.txt").unlink()
                if n == 2:
                    (self.ps / "one").symlink_to(self.pw[t])
                (self.ps / at).parent.mkdir(parents=True, exist_ok=True)
                (self.ps / at).symlink_to(to())
                self.relist(f"LINKS-IN {n}", f"LINKS-IN-PATH {self.ps / at}")
                self.refused("not among the facts: LINKS-IN 0")

    def test_a_link_into_a_place_refuses(self):
        cases = {"top level": ("smoke-r", "short", lambda: self.pw["smoke-r"] / "main", 1),
                 "in an ensemble folder": ("submit-r", f"{NEAR}/dbg", lambda: self.pw["submit-r"], 1),
                 "in an undated ensemble folder": ("smoke-r", "ensemble-x/dbg", lambda: self.pw["smoke-r"], 1),
                 "in another deploy": ("submit-r", "ensemble-x/deploy/refs", lambda: self.pw["submit-r"] / "refs", 1),
                 "relative": ("smoke-r", "rel", lambda: Path(PW["smoke-r"]) / "logs", 1),
                 "through another link": ("smoke-r", "two", lambda: self.ps / "one", 2),
                 "from the top of the first run": ("resmoke2", f"{R2}/code", lambda: Path("deploy"), 1),
                 "from deep in the first run": ("resmoke2", f"{R2}/refs/deep/code", lambda: self.w["resmoke2"] / "code/m.py", 1)}
        self.links(cases)

    def test_a_link_in_each_kind_of_run_folder_refuses(self):
        self.links({"in fs4": ("smoke-r", "fs4-x/dbg", lambda: self.pw["smoke-r"], 1),
                 "in eav139": ("resmoke2", "eav139-u1a/code", lambda: self.w["resmoke2"], 1),
                 "in a dated folder": ("submit-r", "loop139-20261211T1/refs", lambda: self.pw["submit-r"] / "refs", 1),
                 "in a later one": ("smoke-r", "x-20261230/a", lambda: self.pw["smoke-r"], 1),
                 "in one of next year": ("smoke-r", "run-20270104/a", lambda: self.pw["smoke-r"], 1)})

    def test_a_link_is_seen_if_the_scratch_path_itself_runs_through_one(self):
        (self.t / "up").symlink_to(self.t)
        (self.near / "dbg").symlink_to(self.pw["smoke-r"])
        self.map[ROOT] = str(self.t / "up/ps")
        so = self.listing()
        self.assertEqual(so.count("\nLINKS-IN 1\n"), 1)
        self.assertIn(f"\nLINKS-IN-PATH {self.t}/up/ps/{NEAR}/dbg\n", so)

    def test_a_link_elsewhere_is_none(self):
        (self.ps / "near").symlink_to(self.ps / (PW["smoke-r"] + "-2"))
        (self.ps / "stays").symlink_to(self.near)
        (self.ps / "kept").symlink_to(self.tr["resmoke2"] / "logs")
        (self.pw["resmoke2"].parent / "refs/deep/0.txt").unlink()
        (self.pw["resmoke2"].parent / "refs/deep/inside").symlink_to("1")
        self.assertEqual(self.listing().count("\nLINKS-IN 0\n"), 3)
        self.deleted()

    def test_a_borrower_of_git_objects_refuses_and_its_list_keeps_its_time(self):
        for t, at in (("smoke-r", "eav139-borrower"), ("resmoke2", f"{NEAR}/deploy/producer"), ("submit-r", "ensemble-x/deploy"),
                      ("smoke-r", "fs4-20261220-deploy/wrapper"), ("submit-r", "loop139-20261228/deploy/wrapper")):
            with self.subTest(at=at):
                self.fresh("resmoke2 smoke-r submit-r")
                git("clone", "-q", "--shared", "--no-checkout", str(self.w[t]), str(self.ps / at))
                a = self.ps / at / ".git/objects/info/alternates"
                os.utime(a, (1, 1))
                self.relist("BORROWERS 1", f"BORROWERS-PATH {self.ps / at}/.git")
                self.assertEqual(self.facts.count("\nBORROWERS 0") , 2)       # only the place it borrows from
                self.assertEqual(a.stat().st_atime, 1)
                self.refused(f"{t}: not among the facts: BORROWERS 0")
        git("clone", "-q", "--shared", "--no-checkout", str(self.src), str(self.ps / "fs4-from-elsewhere"))
        self.assertEqual(self.listing().count("\nBORROWERS 1\n"), 1)

    def test_a_copied_worktree_elsewhere_refuses(self):
        for t, at in (("resmoke2", "fs4-20261220/producer"), ("submit-r", "ensemble-x/deploy/producer")):
            with self.subTest(at=at):
                self.fresh("resmoke2 smoke-r submit-r")
                shutil.copytree(self.p[t][0], self.ps / at)
                a = self.ps / at / ".git"
                os.utime(a, (1, 1))
                self.relist("BORROWERS 1", f"BORROWERS-PATH {a}")
                self.assertEqual(self.facts.count("\nBORROWERS 0"), 2)
                self.assertEqual(a.stat().st_atime, 1)
                self.refused(f"{t}: not among the facts: BORROWERS 0")

    def test_what_cannot_be_read_around_is_counted_and_refuses(self):
        """A folder, a deploy/ or a checkout that the looks can't enter: never passed over, and its name isn't printed."""
        self.targets = "resmoke2"
        at = ("fs4-shut", "eav139-x/shut", "eav139-x/deploy", "eav139-x/deploy/shut", "fs4-y/.git", "fs4-y/deploy/w/.git/objects",
              "fs4-y/w/.git/objects/info", "fs4-y/w/.git/objects/info/alternates")
        for n, a in enumerate(at):
            with self.subTest(at=a):
                q = self.ps / a
                q.parent.mkdir(parents=True, exist_ok=True)
                q.write_text("x\n") if q.name == "alternates" else q.mkdir(parents=True, exist_ok=True)
                self.addCleanup(lambda q=q: q.exists() and q.chmod(0o755))
                q.chmod(0)
                so = self.listing()
                self.assertIn("\nLINKS-IN 0\nBORROWERS 0\nUNREAD 1\n", so)
                self.assertNotIn(a, so)
                if n in (0, len(at) - 1):
                    self.facts = facts_of(so)
                    self.assertEqual(self.run_s("delete_deploy.sh", "delete")[0], 2)
                    self.assertIn("not among the facts: UNREAD 0", self.run_s("delete_deploy.sh", "delete")[1])
                q.chmod(0o755)
                q.unlink() if q.name == "alternates" else None

    def test_a_folder_of_another_name_is_only_counted(self):
        """No date since 11 December and none of our programs' names: not entered, not named, but counted."""
        for d in ("secret", "old-20261210", "run-20251220"):
            (self.ps / d / "deploy").mkdir(parents=True)
            (self.ps / d / "l").symlink_to(self.pw["smoke-r"])
            self.addCleanup((self.ps / d).chmod, 0o755)
            (self.ps / d).chmod(0)
        (self.ps / "fs4-link").symlink_to(self.ps / "secret")
        so = self.listing()
        self.assertEqual(so.split("\n")[1], "LOOKED-IN 5 NOT-LOOKED-IN 4")
        self.assertEqual((so.count("\nLINKS-IN 0\n"), so.count("\nUNREAD 0\n")), (3, 3))
        self.assertNotIn("secret", so)

    def test_a_look_that_breaks_off_refuses(self):
        self.targets = "resmoke2"
        self.facts = facts_of(self.listing())
        for a in ("[ \"${#c[@]}\" -gt 0 ] || return 1", "LINKS=$(find ", "q=$(find \"${c[@]}\"", "q=$(find \"${p[@]}\""):
            with self.subTest(a=a):
                def t(s):
                    self.assertEqual(s.count(a), 1)
                    return s.replace(a, "false || return 1" if a[0] == "[" else a.replace("find ", "false "))
                self.refused("not among the facts: UNREAD 0", t)
                rc, so, _ = self.run_s("list_deploy.sh", "list", t)
                self.assertIn("\nUNREAD 1\n", so)

    def test_what_is_not_writable_is_counted_and_refuses(self):
        for t, d, k in (("smoke-r", "main/logs", "main"), ("resmoke2", "wrapper/code", "wrapper"), ("submit-r", ".", "top")):
            with self.subTest(k=k):
                self.fresh(t)
                q = self.pw[t] / d
                self.addCleanup(lambda q=q: q.exists() and q.chmod(0o755))
                q.chmod(0o555)
                so = self.listing()
                self.assertRegex(so, rf"\nKIND {k} [0-9]+ LOCKED 1\n(.*\n)*KIND all [0-9]+ LOCKED 1\n")
                self.facts = facts_of(so)
                self.refused("not among the facts: KIND all [0-9]+ LOCKED 0")
                q.chmod(0o755)

    def test_a_shut_parent_refuses_before_anything_goes(self):
        self.targets, q = "resmoke2", self.tr["resmoke2"]
        self.addCleanup(lambda: q.exists() and q.chmod(0o755))
        q.chmod(0o555)
        self.relist("PARENT LOCKED 1")
        self.refused("not among the facts: PARENT LOCKED 0")
        q.chmod(0o755)

    def test_another_owner_refuses(self):
        def other(s):
            self.assertEqual(s.count('! -user "$(id -u)"'), 1)
            return s.replace('! -user "$(id -u)"', f'! -user "{os.getuid() + 1}"')
        self.refused("not among the facts: KIND all [0-9]+ LOCKED 0", other)

    # --- THE MIX-UP: folders with nearly the same name, and the rest of the first run
    def retarget(self, new, old="PW=$TR; DD=$PW/deploy; WM=b5ee4f7fde9f60e590c2e6565de74afd3232e956"):
        """smoke-r's folder becomes another one."""
        def t(s):
            a = f"smoke-r)  TR=$SCR/{TR['smoke-r']};"
            self.assertEqual(s.count(a), 1)
            return s.replace(a, f"smoke-r)  TR={new};")
        return t

    def test_a_near_name_refuses_even_if_every_check_would_pass(self):
        self.targets = "smoke-r"
        shutil.rmtree(self.near)
        w = self.near / "deploy/wrapper"
        self.pw["smoke-r"].rename(self.near)
        git("worktree", "repair", *(str(self.near / "deploy" / p.name) for p in self.p["smoke-r"]), cwd=w)
        t = self.retarget(self.near)
        rc, so, se = self.run_s("list_deploy.sh", "list", t)
        self.assertEqual(rc, 0, so + se)
        self.facts = facts_of(so)
        so = self.refused(f"KEEP: {self.near} is or lies inside KEEP {self.near}", t)
        self.assertNotIn("PRECHECK OK", so)
        first, second = ' keep_guard "$PW"; done\n', '\n  keep_guard "${PW:?}"\n'
        so = self.refused("is or lies inside KEEP", lambda s: t(s).replace(first, " done\n"))      # the guard right before the rm alone
        self.assertIn("PRECHECK OK", so)
        rc, so, _ = self.run_s("delete_deploy.sh", "delete", lambda s: t(s).replace(first, " done\n").replace(second, "\n"))
        self.assertEqual(rc, 0, so)              # the fixture is honest: without the guard the folder would go
        self.assertFalse(self.near.exists())

    def test_the_whole_first_run_can_not_go(self):
        self.targets = "resmoke2"
        self.facts = "x"
        (self.tr["resmoke2"] / "main").mkdir()
        for new, needle in (("PW=$TR;", f"KEEP: {self.tr['resmoke2']} contains KEEP {self.tr['resmoke2']}/main"),
                            ("PW=$TR/main;", f"KEEP: {self.tr['resmoke2']}/main is or lies inside KEEP")):
            def t(s):
                self.assertEqual(s.count("PW=$TR/deploy;"), 1)
                return s.replace("PW=$TR/deploy;", new)
            self.refused(needle, t)

    def test_keep_through_links_and_around(self):
        self.targets = "smoke-r"
        self.facts = "x"
        pw = self.pw["smoke-r"]
        self.refused(f"KEEP: {self.ps} contains KEEP", self.retarget(self.ps))
        self.refused("is not a canonical path", self.retarget(f"{self.ps}/x/../{NEAR}"))
        shutil.rmtree(self.near)
        self.near.symlink_to(pw)
        self.refused(f"KEEP: {pw} resolves into KEEP {self.near}")
        self.near.unlink()
        self.near.symlink_to(pw / "main")
        self.refused(f"KEEP: KEEP {self.near} resolves inside {pw}")

    def test_a_repository_helper_never_runs(self):
        ran, helper = self.t / "ran", self.t / "helper.sh"
        helper.write_text(f"#!/bin/sh\necho x >> {ran}\n")
        helper.chmod(0o755)
        for t in TR:
            git("config", "core.fsmonitor", str(helper), cwd=self.w[t])
            git("status", "--porcelain", cwd=self.w[t])
        self.assertTrue(ran.exists(), "the fixture's helper does not run at all")
        ran.unlink()
        self.relist()
        self.deleted()
        self.assertFalse(ran.exists())

    def test_a_filter_of_a_clone_never_runs(self):
        """git status sends a changed file through the clone's own filter: such a clone fails before that."""
        self.targets, ran, helper = "smoke-r", self.t / "ran", self.t / "helper.sh"
        helper.write_text(f"#!/bin/sh\necho x >> {ran}\ncat\n")
        helper.chmod(0o755)
        w = self.w["smoke-r"]
        git("config", "filter.f.clean", str(helper), cwd=w)
        (w / ".git/info/attributes").write_text("*.py filter=f\n")
        os.utime(w / "code/m.py", (5, 5))
        self.facts = "x"
        self.assertIn("\nFILTER wrapper has a filter of its own\nFAILED smoke-r\n", self.listing(1))
        self.refused("smoke-r cannot be checked: FILTER wrapper has")
        self.assertFalse(ran.exists())
        git("status", "--porcelain", cwd=w)
        self.assertTrue(ran.exists(), "the fixture's filter does not run at all")

    def test_wrong_usage_stops(self):
        for name, bad in (("list_deploy.sh", "delete"), ("delete_deploy.sh", "list")):
            rc, so, _ = self.run_s(name, bad, pinned=False)
            self.assertEqual(rc, 2, so)
            self.assertIn("STOP usage", so)


class Static(unittest.TestCase):
    def test_both_scripts_ask_the_same_questions(self):
        self.assertEqual(block("list_deploy.sh"), block("delete_deploy.sh"))

    def test_the_places_and_the_commits(self):
        b = block("delete_deploy.sh")
        rows = re.findall(r"^    (\S+)\) +TR=\$SCR/(\S+); PW=(\S+); DD=(\S+); WM=([0-9a-f]{40})$", b, re.M)
        self.assertEqual({r[0]: r[1:] for r in rows}, {
            "resmoke2": (TR["resmoke2"], "$TR/deploy", "$PW", WM["resmoke2"]),
            "smoke-r": (TR["smoke-r"], "$TR", "$PW/deploy", WM["smoke-r"]), "submit-r": (TR["submit-r"], "$TR", "$PW/deploy", WM["submit-r"])})
        self.assertIn(f"\nFOUR='{' '.join(FOUR)}'\n", b)
        self.assertEqual(b.count("PC=$FOUR; EXPECT=$EXPECT_"), 2)
        self.assertIn(f" PC='{' '.join(PC['resmoke2'])}'\n", b)
        self.assertEqual(b.split("\n").count(f"SCR={ROOT}"), 1)
        for name in ("list_deploy.sh", "delete_deploy.sh"):
            [t] = re.findall(r"^TARGETS='([^']*)'$", sh(name), re.M)
            self.assertEqual(t.split(), [k for k in TR if k in t.split()])
            self.assertTrue(name == "delete_deploy.sh" or t.split() == list(TR))

    def test_the_commits_are_those_the_runs_deployed(self):
        for t, f in FETCH.items():
            so = f.read_text()
            self.assertIn(f"wrapper head={WM[t]} porcelain=[]", so)
            for c in PC[t]:
                self.assertIn(f"{ROOT}/{DD[t]}/producer-{c}", so)
        so = (ENS / "ll5d-pilot-part-run-20261211/smoke-20261211T152229Z/s.out").read_text()
        self.assertIn(f"wrapper porcelain=[] head={WM['resmoke2']}", so)
        for c in PC["resmoke2"]:
            self.assertIn(c, so)

    def test_the_known_files_are_those_of_the_fetches(self):
        for t, f in FETCH.items():
            so = f.read_text()
            rows = [l.split("\t")[1:] for l in so[so.index("== MANIFEST"):].split("\n") if l.count("\t") == 2]
            self.assertEqual(sorted(rows), sorted([z, p] for k, z, p in EXPECT[t] if k == "f"))
            self.assertEqual(len(rows), 84)
            above = {str(q) for _, p in rows for q in Path(p).parents} - {"."}
            above |= {"deploy", "deploy/wrapper", *(f"deploy/producer-{c}" for c in PC[t])}
            self.assertEqual(sorted(above), sorted(p for k, _, p in EXPECT[t] if k == "d"))

    def test_105_entries_of_the_first_run_stay(self):
        """The listing of our scratch of 12 December: entries of the run less those of deploy/; and deploy/ is the three checkouts."""
        n = {}
        for l in LISTING12.read_text().split("\n"):
            c = l.split("\t")
            if c[-1].startswith(f"{ROOT}/{R2}") and ".sealed" not in c[-1]:
                n[c[-1][len(ROOT) + 1:]] = int(c[3] if c[0] in "12" else c[0])
        self.assertEqual(n[R2] - n[R2 + "/deploy"], 105)
        self.assertEqual(n[R2 + "/deploy"], 1 + sum(n[f"{R2}/deploy/{d}"] for d in ("wrapper", *(f"producer-{c}" for c in PC["resmoke2"]))))
        self.assertIn("echo 'KEPT 105 [0-9a-f]{64}'", sh("delete_deploy.sh"))

    def test_the_keep_list(self):
        s, old = sh("delete_deploy.sh"), (DEBUG / "delete_deploy.sh").read_text()
        keep, was = (re.search(r"^KEEP='([^']*)'$", x, re.M).group(1).split("\n") for x in (s, old))
        self.assertEqual(keep[:len(was)], was)
        parts = ["main", "refs", "refs-tar", "refs-s7", "refs-s7-tar", "tables", "logs", "job"]
        runs = [".sealed"] + [f"ensemble-ll5d-pilot-part-{d}" for d in ("20261210", "smoke-20261210", "resmoke-20261211", "resmoke3-20261211", "resmoke4-20261212")]
        final = [f"ensemble-final-{d}" for d in ("20261211", "p-20261211", "ponly-20261211", "smoke-20261211", "smoke-p-20261211")]
        self.assertEqual(keep[len(was):], [f"{ROOT}/{R2}/{d}" for d in parts] + [f"{ROOT}/{R2}.sealed"] + [f"{ROOT}/{d}" for d in runs[1:] + final])
        seen = {p.split("/")[1] for p in re.findall(rf"{ROOT}/({R2}/[^\s/]+)\n", LISTING12.read_text())} - {"deploy"}
        self.assertTrue(seen and seen <= set(parts), seen)
        guard = lambda t: re.findall(r"^resolve\(\) \{.*?^\}\nkeep_guard\(\) \{.*?^\}$", t, re.M | re.S)
        self.assertEqual(guard(s), guard(old))
        self.assertEqual(len(guard(s)), 1)

    def test_the_facts_are_pending_or_those_of_the_committed_list(self):
        facts = re.search(r"^FACTS='([^']*)'$", sh("delete_deploy.sh"), re.M).group(1)
        if LISTING is None:
            self.assertEqual(facts, "PENDING")
            return
        so = LISTING.read_bytes()
        self.assertEqual(hashlib.sha256(so).hexdigest(), LISTING_SHA256)
        targets = re.search(r"^TARGETS='([^']*)'$", sh("delete_deploy.sh"), re.M).group(1).split()
        each = dict((p.split("\n")[0], "TARGET " + p) for p in re.split(r"(?:^|\n)TARGET ", facts_of(so.decode()))[1:])
        self.assertEqual(facts, "\n".join(each[t] for t in targets))

    def test_no_job_no_other_storage_and_one_removal(self):
        for name in ("list_deploy.sh", "delete_deploy.sh"):
            for word in ("sbatch", "hsi", "/global/cfs", "srun", "salloc", "chmod", "chown", "-delete", "-exec", " > ", ">>", "tee ", " mv ", " cp ", "mkdir",
                         "touch"):
                self.assertNotIn(word, code_of(name).replace(">>> facts", ""), (name, word))
        self.assertIsNone(re.search(r"\brm\b", code_of("list_deploy.sh")))
        self.assertEqual([l for l in code_of("delete_deploy.sh").splitlines() if re.search(r"\brm\b", l)],
                         ['  rm -rf --one-file-system -- "${PW:?}" || stop "rm $PW failed"'])

    def test_every_git_call_goes_through_the_safe_one(self):
        code = code_of("delete_deploy.sh")
        self.assertEqual(re.findall(r"(?:^|[ (;&|{])git +(\S.*)", code, re.M), ['-c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$@" < /dev/null; }'])

    def test_the_launcher(self):
        r = subprocess.run(["python3", "-I", "-B", str(HERE / "fill_cleanup_pins.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        a, b = (t.split("\n") for t in ((DEBUG / "connect_cleanup.sh").read_text(), sh("connect_cleanup.sh")))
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
