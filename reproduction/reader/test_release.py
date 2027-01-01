#!/usr/bin/env python3
"""Does release.py say no when it should? A tiny made-up repository in a temporary folder; needs git.   python3 test_release.py"""
import contextlib
import hashlib
import io
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import release

SHA = hashlib.sha256(b"print(1)\n").hexdigest()


class Release(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d, self.r = Path(t.name).resolve(), Path(t.name).resolve() / "repo"
        self.put("a/p.py", "print(1)\n")
        self.put("LICENSE", "free\n")
        self.put("secret.md", "not for readers\n")
        self.put(release.PROGRAMS, f"path\tjob\tchecked\tsha256\na/p.py\ta job\tran\t{SHA}\n")
        self.put(release.CONTENTS, "source\ttarget\nreproduction/reader/README.md\tREADME.md\nLICENSE\tLICENSE\n")
        self.put("reproduction/reader/README.md", f"Hello, [license](LICENSE). {release.VERSION_LINE}\n@@DOI@@\n")
        self.g("init", "-q", "-b", "main")
        self.g("config", "user.name", "t")
        self.g("config", "user.email", "t@example.org")
        self.commit()
        m = mock.patch.object(release, "REPO", self.r)
        m.start()
        self.addCleanup(m.stop)

    def put(self, p, text):
        (self.r / p).parent.mkdir(parents=True, exist_ok=True)
        (self.r / p).write_text(text)

    def g(self, *a):
        return subprocess.run(["git", "-C", self.r, *a], check=True, capture_output=True, text=True).stdout.strip()

    def commit(self):
        self.g("add", "-A")
        self.g("commit", "-q", "-m", "x")

    def go(self, *a):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = release.main([str(x) for x in a])
        return rc, said.getvalue()

    def refused(self, says, *a):
        with self.assertRaises(SystemExit) as c:
            self.go(*a)
        self.assertIn(says, str(c.exception))

    def text(self, line, says, *more):
        self.put("reproduction/reader/README.md", line + "\n")
        self.commit()
        self.refused(says, "folder", "main", self.d / "new", *more)
        self.assertFalse((self.d / "new").exists())

    def test_an_address_in_a_file(self):
        self.text(f"ask someone@example.org. {release.VERSION_LINE}", "README.md:1: an e-mail address")

    def test_a_tutorial_file_under_another_name(self):
        theirs = release.TUTORIAL + "a.h"
        self.put(theirs, "int a;\n")
        self.put("copy.h", "int a;\n")
        self.put("howto.md", release.BASE + "\n")
        sha = hashlib.sha256(b"int a;\n").hexdigest()
        self.put(release.PROGRAMS, f"path\tjob\tchecked\tsha256\na/p.py\ta job\tran\t{SHA}\n{theirs}\tx\tread\t{sha}\n")
        self.put(release.CONTENTS, "source\ttarget\nreproduction/reader/README.md\tREADME.md\nLICENSE\tLICENSE\ncopy.h\tcopy.h\nhowto.md\tMINERvA101/README.md\n")
        with mock.patch.object(release, "patch_results", lambda patch: {"a.h": self.g("hash-object", theirs)}):
            self.commit()
            self.refused("copy.h: a file of MINERvA's tutorial", "folder", "main", self.d / "new")

    def test_what_is_screened_of_a_root_file(self):
        noise, text = b"\x03\x9c7\\daN,x{\xf2", b"\x00written by someone@example.org\x01"
        self.assertEqual(release.export.screen({"a.root": release.readable("a.root", noise)}, readers=True), [])
        self.assertIn("an e-mail address", release.export.screen({"a.root": release.readable("a.root", noise + text)}, readers=True)[0])
        self.assertEqual(release.readable("a.py", noise), noise)

    def test_the_folder(self):
        self.assertEqual(self.go("folder", "main", self.d / "new")[0], 0)
        self.assertEqual(sorted(p.relative_to(self.d / "new").as_posix() for p in (self.d / "new").rglob("*") if p.is_file()), ["LICENSE", "README.md", "a/p.py"])

    def test_the_check(self):
        n = self.d / "new"
        self.go("folder", "main", n)
        for says, do, undo in (("changed: a/p.py", lambda: (n / "a/p.py").write_text("print(2)\n"), lambda: (n / "a/p.py").write_text("print(1)\n")),
                               ("missing: LICENSE", (n / "LICENSE").unlink, lambda: (n / "LICENSE").write_text("free\n")),
                               ("extra: x.md", lambda: (n / "x.md").write_text(""), (n / "x.md").unlink)):
            do()
            rc, said = self.go("check", "main", n)
            self.assertEqual(rc, 1)
            self.assertIn(says, said)
            undo()
            self.assertEqual(self.go("check", "main", n)[0], 0)

    def test_the_branch(self):
        self.assertEqual(self.go("branch", "main", "release")[0], 0)
        self.assertEqual(self.g("rev-list", "--count", "release"), "1")
        self.assertIn(self.g("rev-parse", "main"), self.g("log", "-1", "--format=%B", "release"))
        self.assertEqual(self.g("ls-tree", "-r", "--name-only", "release").split(), ["LICENSE", "README.md", "a/p.py"])
        self.assertEqual((self.g("branch", "--show-current"), self.g("status", "--porcelain")), ("main", ""))
        self.refused("already holds exactly these files", "branch", "main", "release")
        self.put("LICENSE", "freer\n")
        self.commit()
        self.assertEqual(self.go("check", "main", "release")[0], 1)
        self.assertEqual(self.go("branch", "main", "release")[0], 0)
        self.assertEqual(self.g("rev-list", "--count", "release"), "2")
        self.assertEqual(subprocess.run(["git", "-C", self.r, "merge", "release"], capture_output=True).returncode, 128)

    def test_a_hand_edit_on_the_branch(self):
        self.go("branch", "main", "release")
        self.g("switch", "-q", "release")
        self.put("LICENSE", "mine\n")
        self.commit()
        self.assertIn("changed: LICENSE", self.go("check", "main", "release")[1])
        self.refused("wasn't made by this program", "branch", "main", "release")

    def test_another_branch(self):
        self.g("branch", "work")
        self.refused("wasn't made by this program", "branch", "main", "work")
        self.refused("not a name", "branch", "main", "main")

    def test_only_what_is_committed(self):
        self.put("LICENSE", "not committed\n")
        self.go("folder", "main", self.d / "new")
        self.assertEqual((self.d / "new/LICENSE").read_text(), "free\n")

    def test_a_changed_program(self):
        self.put("a/p.py", "print(2)\n")
        self.commit()
        self.refused("changed since", "folder", "main", self.d / "new")

    def test_a_result_file_and_a_double_path(self):
        self.put("r.npz", "x")
        self.put(release.CONTENTS, "source\ttarget\nr.npz\tr.npz\n")
        self.commit()
        self.refused("not allowed", "folder", "main", self.d / "new")
        self.put(release.CONTENTS, "source\ttarget\nLICENSE\ta/p.py\n")
        self.commit()
        self.refused("two files", "folder", "main", self.d / "new")

    def tutorial(self, main_file="int b;\n"):
        """A made-up upstream, our changed file on main, the patch between them and the commands that name the base."""
        up = self.d / "up"
        up.mkdir()
        g = lambda *a: subprocess.run(["git", "-C", up, *a], check=True, capture_output=True, text=True).stdout
        g("init", "-q")
        (up / "x.cpp").write_text("int a;\n")
        g("add", "-A")
        g("-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", "x")
        base = g("rev-parse", "HEAD").strip()
        (up / "x.cpp").write_text("int b;\n")
        patch = g("diff", "--full-index")
        g("checkout", "-q", "x.cpp")
        path = release.TUTORIAL + "x.cpp"
        self.put(path, main_file)
        self.put(release.PROGRAMS, f"path\tjob\tchecked\tsha256\na/p.py\ta job\tran\t{SHA}\n{path}\tloop\tread\t{hashlib.sha256(main_file.encode()).hexdigest()}\n")
        self.rows = ("source\ttarget\nreproduction/reader/README.md\tREADME.md\nLICENSE\tLICENSE\n"
                 f"reproduction/reader/t.patch\t{release.PATCH}\nreproduction/reader/T.md\t{release.HOWTO}\n")
        self.put(release.CONTENTS, self.rows)
        self.put("reproduction/reader/t.patch", patch)
        self.put("reproduction/reader/T.md", f"checkout {base}\n")
        self.put("reproduction/reader/README.md", "Hello.\n")
        self.commit()
        m = mock.patch.object(release, "BASE", base)
        m.start()
        self.addCleanup(m.stop)
        return up, patch

    def test_the_patch_in_place_of_their_file(self):
        up, _ = self.tutorial()
        self.assertEqual(self.go("folder", "main", self.d / "new")[0], 0)
        self.assertFalse((self.d / "new" / release.TUTORIAL).exists())
        self.assertTrue((self.d / "new" / release.PATCH).exists())
        self.assertEqual(self.go("tutorial", "main", up)[0], 0)
        self.assertEqual(self.go("check", "main", self.d / "new", "--final", "--upstream", up)[0], 0)
        self.refused("--final needs --upstream", "folder", "main", self.d / "other", "--final")

    def test_main_moved_on(self):
        self.tutorial()
        self.put(release.TUTORIAL + "x.cpp", "int c;\n")
        self.put(release.PROGRAMS, f"path\tjob\tchecked\tsha256\n{release.TUTORIAL}x.cpp\tloop\tread\t{hashlib.sha256(b'int c;' + bytes([10])).hexdigest()}\n")
        self.commit()
        self.refused("not up to date with x.cpp", "folder", "main", self.d / "new")

    def test_a_patch_edited_by_hand(self):
        up, patch = self.tutorial()
        self.put("reproduction/reader/t.patch", patch.replace("+int b;", "+int c;"))
        self.commit()
        self.refused("after the patch, not as on main: x.cpp", "tutorial", "main", up)

    def test_commands_with_another_base(self):
        self.tutorial()
        self.put("reproduction/reader/T.md", "checkout main\n")
        self.commit()
        self.refused("doesn't name the patch's base", "folder", "main", self.d / "new")

    def test_no_patch_for_their_file(self):
        self.tutorial()
        self.put(release.CONTENTS, "".join(x for x in self.rows.splitlines(True) if ".patch" not in x))
        self.commit()
        self.refused("not up to date with x.cpp", "folder", "main", self.d / "new")

    def test_internal_words(self):
        for line in ("see KNOWN_ISSUES 113", "run 20261226", "the lane says", "this is version 2", "PRELIMINARY", "in /pscratch/x"):
            self.text(line, "internal")

    def test_a_dead_link(self):
        self.text("[x](secret.md)", "no such file: secret.md")

    def test_an_open_gap(self):
        self.refused("still open: @@DOI@@", "folder", "main", self.d / "new", "--final")

    def test_into_the_repository(self):
        self.refused("outside", "folder", "main", self.r / "new")


if __name__ == "__main__":
    unittest.main()
