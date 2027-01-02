"""v2_closed.py on a made-up repository. No version 2 value is read."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND)]
import v2_closed as C  # noqa: E402
import v2_profile as M  # noqa: E402

SAYS = "import sys, os\nprint('the value is 0.123')\nprint('STOP 0.456', file=sys.stderr)\nprint(os.environ['TMPDIR'], file=sys.stderr)\nsys.exit(int(sys.argv[1]))\n"
ZEN = "import runpy, sys\nsys.argv = sys.argv[1:]\nrunpy.run_path(sys.argv[0], run_name='__main__')\n"


def git(root, *a, ok=True):
    r = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t.invalid", *map(str, a)], capture_output=True, text=True)
    if ok and r.returncode:
        raise AssertionError(r.stderr)
    return r if not ok else r.stdout.strip()


class Closed(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.addCleanup(os.umask, os.umask(0o022))
        self.t = Path(t.name).resolve()
        self.src = self.t / "shared"
        self.src.mkdir()
        git(self.src, "init", "-q", "-b", "main")
        for f, text in {"nd-unfolding/says.py": SAYS, "nd-unfolding/v2_run_zen.py": ZEN, "left-out/x": "x", ".gitignore": "*.npz\n"}.items():
            (self.src / f).parent.mkdir(exist_ok=True)
            (self.src / f).write_text(text)
        git(self.src, "add", "-A", "-f")
        git(self.src, "commit", "-q", "-m", "x")
        self.commit = git(self.src, "rev-parse", "HEAD")
        (self.t / "sparse").write_text("/nd-unfolding/\n/.gitignore\n")
        self.d = self.t / "closed"
        self.root = self.d / "repo"

    def go(self, *a, rc=0) -> str:
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(C.main([*map(str, a)], self.root), rc)
        return out.getvalue()

    def make(self, d=None):
        return self.go("make", d or self.d, self.commit, "--source", self.src, "--sparse", self.t / "sparse")

    def stops(self, why, *a):
        with self.assertRaisesRegex(SystemExit, why):
            self.go(*a)

    def test_what_make_makes(self):
        self.make()
        self.assertEqual(self.d.stat().st_mode & 0o777, 0o700)
        self.assertEqual(git(self.root, "rev-parse", "HEAD"), self.commit)
        self.assertFalse((self.root / "left-out").exists())
        self.assertIn("PASS", self.go("check"))
        self.assertEqual(git(self.root, "for-each-ref", "--format=%(refname)"), f"refs/heads/{C.BRANCH}")

    def test_no_push_leaves_it(self):
        self.make()
        bare = self.t / "bare.git"
        git(self.src, "clone", "-q", "--bare", self.src, bare)
        (self.root / C.V2).mkdir(parents=True)
        (self.root / C.V2 / "a.json").write_text("1")
        self.go("commit", "one")
        for to in (bare, f"file://{bare}", "../../bare.git", "https://github.com/x/y", "git@github.com:x/y", "origin", "bare.git", "gh:x/y", str(bare)[1:]):
            for more in ([], ["--no-verify"]):
                with self.subTest(to=to, more=more):
                    self.assertNotEqual(git(self.root, "push", *more, to, "HEAD:refs/heads/out", ok=False).returncode, 0)
        self.assertEqual(git(bare, "for-each-ref", "--format=%(refname)"), "refs/heads/main")
        git(self.root, "config", "--unset", f"url.{C.NOWHERE}.pushInsteadOf")          # the hook alone holds too
        r = git(self.root, "push", bare, "HEAD:refs/heads/out", ok=False)
        self.assertIn("V2-OPEN", r.stderr)
        self.assertEqual(git(bare, "for-each-ref", "--format=%(refname)"), "refs/heads/main")

    def test_a_fetch_sees_no_branch(self):
        self.make()
        self.assertEqual(git(self.src, "ls-remote", self.root), "")
        for ref in ("HEAD", C.BRANCH, "refs/heads/*:refs/x/*"):
            git(self.src, "fetch", self.root, ref, ok=False)
        self.assertEqual(git(self.src, "for-each-ref", "--format=%(refname)"), "refs/heads/main")

    def test_the_screen_names_no_commit(self):
        """git gives a commit to whoever asks for it by its full number, so that number isn't shown."""
        self.make()
        (self.root / C.V2).mkdir(parents=True)
        (self.root / C.V2 / "a.json").write_text("1")
        said, h = self.go("commit", "one"), git(self.root, "rev-parse", "HEAD")
        self.assertNotIn(h[:7], said)
        self.assertIn(h, (self.d / "out/steps.tsv").read_text())
        self.assertEqual(git(self.src, "fetch", self.root, h, ok=False).returncode, 0)               # so a rule must forbid it, not git

    def test_make_refuses_a_place_that_isn_t_closed(self):
        self.stops("is in a git checkout", "make", self.src / "in", self.commit, "--source", self.src, "--sparse", self.t / "sparse")
        with mock.patch.object(C, "HUB", self.t):
            self.stops("is under the hub", "make", self.d, self.commit, "--source", self.src, "--sparse", self.t / "sparse")
        self.d.mkdir()
        self.stops("is there already", "make", self.d, self.commit, "--source", self.src, "--sparse", self.t / "sparse")
        self.stops("give the full commit", "make", self.t / "other", "main", "--source", self.src, "--sparse", self.t / "sparse")

    def test_each_thing_that_opens_it_is_seen(self):
        self.make()
        hook = self.root / ".git/closed-hooks/pre-push"
        said = {"mode 700": (lambda: self.d.chmod(0o750), lambda: self.d.chmod(0o700)),
                "has a remote": (lambda: git(self.root, "remote", "add", "o", self.src), lambda: git(self.root, "remote", "remove", "o")),
                "refuses a push": (lambda: hook.write_text("exit 0\n"), lambda: hook.write_text(C.HOOK)),
                "refuses a push isn't": (lambda: hook.chmod(0o644), lambda: hook.chmod(0o755)),
                "hooks are elsewhere": (lambda: git(self.root, "config", "core.hooksPath", self.t), lambda: git(self.root, "config", "core.hooksPath", hook.parent)),
                "isn't on": (lambda: git(self.root, "checkout", "-q", "--detach"), lambda: git(self.root, "checkout", "-q", C.BRANCH)),
                "another worktree": (lambda: git(self.root, "worktree", "add", "-q", "--detach", self.t / "wt"), lambda: git(self.root, "worktree", "remove", "--force", self.t / "wt")),
                "tmp isn't a folder": (lambda: (self.d / "tmp").rmdir(), lambda: (self.d / "tmp").mkdir()),
                "pushInsteadOf isn't": (lambda: git(self.root, "config", "--unset", f"url.{C.NOWHERE}.pushInsteadOf"), lambda: git(self.root, "config", f"url.{C.NOWHERE}.pushInsteadOf", "")),
                "2 settings change addresses": (lambda: git(self.root, "config", "url.https://github.com/.pushInsteadOf", "x"), None)}
        git(self.root, "config", "url.https://a-block.invalid/.insteadOf", "https://github.com/some/one")          # a block from elsewhere is no opening
        C.closed(self.root)
        for other in ("https://a-block.invalid.example.org/", "https://a-block.invalid/x/"):
            git(self.root, "config", f"url.{other}.insteadOf", "https://github.com/some/one")
            self.stops("2 settings change addresses", "check")
            git(self.root, "config", "--unset", f"url.{other}.insteadOf")
        for why, (do, undo) in said.items():
            with self.subTest(why):
                do()
                self.stops(why, "check")
                self.stops(why, "run", "x", "--", self.root / "nd-unfolding/says.py", 0)
                self.stops(why, "commit", "x")
                if undo:
                    undo()
                    self.go("check")
        with self.assertRaisesRegex(SystemExit, "isn't a closed folder's own clone"):
            C.closed(self.src)

    def test_nothing_a_program_says_reaches_the_screen(self):
        self.make()
        p = self.root / "nd-unfolding/says.py"
        for rc in (0, 3):
            said = self.go("run", "says", "--", p, rc, rc=rc)
            self.assertIn(f"rc {rc}", said)
            self.assertNotIn("0.123", said)
            self.assertNotIn("0.456", said)
        text = (self.d / "out/002-says.txt").read_text()
        self.assertIn("0.123", text)
        self.assertIn("STOP 0.456", text)
        self.assertIn(str(self.d / "tmp"), text)
        self.go("run", "says", "--stdout", self.d / "runs/v", "--", p, 0)
        self.assertEqual((self.d / "runs/v").read_text(), "the value is 0.123\n")
        self.assertNotIn("0.123", (self.d / "out/003-says.txt").read_text())
        rows = [x.split("\t") for x in (self.d / "out/steps.tsv").read_text().splitlines()]
        self.assertEqual([(x[1], x[2]) for x in rows], [(f"{i:03d}", w) for i in (1, 2, 3) for w in ("START", "END")])
        self.assertTrue(rows[3][4].startswith("rc 3, "))
        self.assertIn("$C/repo/nd-unfolding/says.py", rows[0][4])
        self.assertIn(C.sha(self.d / "out/002-says.txt"), rows[3][4])

    def test_only_its_own_programs_and_only_into_it(self):
        self.make()
        p = self.root / "nd-unfolding/says.py"
        self.stops("isn't one of this clone's", "run", "x", "--", self.src / "nd-unfolding/says.py", 0)
        self.stops("isn't one of this clone's", "run", "x")
        self.stops("isn't in the closed folder", "run", "x", "--stdout", self.t / "v", "--", p, 0)
        (self.d / "runs/v").write_text("")
        self.stops("is there already", "run", "x", "--stdout", self.d / "runs/v", "--", p, 0)
        self.stops("a name has", "run", "x/y", "--", p, 0)
        for a in (self.t / "new", f"--out={self.t / 'new'}", "../../new"):
            self.stops("made outside the closed folder", "run", "x", "--", p, 0, a)
        self.go("run", "x", "--", p, 0, self.d / "runs/new", self.src, "runs/new", f"--out={self.d / 'runs/new'}", "a word")

    def test_only_committed_programs_and_from_anywhere(self):
        self.make()
        p = self.root / "nd-unfolding/says.py"
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root / "nd-unfolding")
        self.go("run", "x", "--", "says.py", 0)
        (self.root / C.PROFILE).parent.mkdir()
        (self.root / C.PROFILE).write_text("the profile changes from step to step")
        self.go("run", "x", "--", "says.py", 0)
        p.with_name("new.py").write_text("")
        self.stops("1 programs aren't as committed", "run", "x", "--", p, 0)
        p.with_name("new.py").unlink()
        p.write_text(SAYS + "# changed")
        self.stops("1 programs aren't as committed", "run", "x", "--", p, 0)

    def test_a_commit_holds_every_file_or_it_stops(self):
        self.make()
        self.stops("nothing of version 2's", "commit", "x")
        v2 = self.root / C.V2
        v2.mkdir(parents=True)
        (v2 / "a.json").write_text("1")
        (self.root / C.PROFILE).parent.mkdir()
        (self.root / C.PROFILE).write_text("{}")
        (self.root / "nd-unfolding/other.py").write_text("")
        self.go("commit", "first-without in its place")
        self.assertEqual(set(git(self.root, "show", "--name-only", "--format=", "HEAD").splitlines()), {f"{C.V2}/a.json", C.PROFILE})
        said = git(self.root, "log", "-1", "--format=%an%n%B")
        self.assertEqual((self.d / "out/steps.tsv").read_text().splitlines()[-1].split("\t")[2:4], ["COMMIT", "first-without in its place"])
        for x in ("infra-247", "first-without in its place", "PRELIMINARY", "Co-Authored-By: ", "Claude-Session: "):
            self.assertIn(x, said)
        (v2 / "b.npz").write_text("git ignores this one")
        self.stops("1 files of version 2's aren't in the commit", "commit", "x")

    def test_the_places_are_the_profile_s(self):
        self.assertEqual((C.V2, C.REPO), (M.V2, M.REPO))


if __name__ == "__main__":
    unittest.main()
