#!/usr/bin/env python3
"""Do export.py and the small case say no when they should? Made-up files only; needs numpy.   python3 test_minimal.py"""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / "small_case")]
import export  # noqa: E402
import run_case  # noqa: E402


class Export(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.repo = self.d / "repo"
        (self.repo / "a").mkdir(parents=True)
        (self.repo / "a/p.py").write_text("print(1)\n")
        self.row = ["a/p.py", "a job", "ran", hashlib.sha256(b"print(1)\n").hexdigest()]
        for name, value in (("REPO", self.repo), ("HERE", self.repo)):
            m = mock.patch.object(export, name, value)
            m.start()
            self.addCleanup(m.stop)

    def go(self, *rows, target="new"):
        (self.repo / "FILES.tsv").write_text("\n".join(["# a comment", "\t".join(export.COLUMNS), *("\t".join(r) for r in rows)]) + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            return export.main([str(self.d / target)])

    def refused(self, *rows, says, target="new"):
        with self.assertRaises(SystemExit) as c:
            self.go(*rows, target=target)
        self.assertIn(says, str(c.exception))
        self.assertFalse((self.d / "new").exists())

    def test_it_copies(self):
        self.assertEqual(self.go(self.row), 0)
        self.assertEqual([p.relative_to(self.d / "new").as_posix() for p in (self.d / "new").rglob("*.*")], ["a/p.py"])

    def test_a_changed_file(self):
        (self.repo / "a/p.py").write_text("print(2)\n")
        self.refused(self.row, says="changed since")

    def test_a_missing_file(self):
        self.refused(self.row, ["a/q.py", *self.row[1:]], says="missing")

    def test_a_result_file(self):
        (self.repo / "a/r.npz").write_bytes(b"x")
        self.refused(self.row, ["a/r.npz", "result", "ran", hashlib.sha256(b"x").hexdigest()], says="not allowed")

    def planted(self, line, kind):
        """the export says no to ``line`` in a listed file, names the place and writes nothing"""
        raw = f"print(1)\n# {line}\n".encode()
        (self.repo / "a/p.py").write_bytes(raw)
        self.refused([*self.row[:3], hashlib.sha256(raw).hexdigest()], says=f"a/p.py:2: {kind}")

    def test_an_email_address(self):
        self.planted("ask someone@example.org", "an e-mail address")

    def test_a_name(self):
        self.planted("as Ruterbories did", "a person's name")

    def test_a_login(self):
        self.planted("read /pscratch/sd/s/somebody/file", "a login or account")

    def test_a_github_account(self):
        self.planted("see https://github.com/somebody/thing", "a login or account")

    def test_another_author(self):
        self.planted("Author: Some Body", "another author")

    def test_a_key(self):
        # put together here, so that this file holds nothing that looks like one
        self.planted("ghp_" + "a1" * 18, "a key or token")
        with self.assertRaises(SystemExit) as c:
            self.go([*self.row[:3], hashlib.sha256((self.repo / "a/p.py").read_bytes()).hexdigest()])
        self.assertNotIn("a1a1", str(c.exception))

    def kinds(self, line):
        return [x.split(": ", 1)[1] for x in export.screen({"a/x.json": line.encode()})]

    def test_a_password_as_json_writes_it(self):
        secret = "hunter2" * 2
        for line in ('{"pass' 'word": "%s"}', '"api' '_key": "%s",', "my_pass" "word = '%s'", '"{\\"sec' 'ret\\": \\"%s\\"}"'):
            self.assertEqual(self.kinds(line % secret), ["a key or token"], line)
        self.assertEqual(self.kinds('secretary = "%s"' % secret), [])

    def test_a_password_without_quotes(self):
        secret = "hunter2" * 2                          # put together here, so that this file holds nothing that looks like one
        name = "pass" "word"
        for line in ("%s=%s.", "the %s=%s. Then log in", "%s: %s", "%s = %s", "  %s: %s  # the server's", "%s : %s."):
            self.assertEqual(self.kinds(line % (name, secret)), ["a key or token"], line)
        for line in ("%s = args.%s", "%s=%s.strip()", "%s = %s()", "%s: %s[0]", "%s = %s.value"):
            self.assertEqual(self.kinds(line % (name, secret)), [], line)
        for line in ("%s: Optional", "%s = environment", "%s: str = None"):
            self.assertEqual(self.kinds(line % name), [], line)

    def test_a_name_in_a_longer_word_or_another_case(self):
        for line in ("from ViniciusOmni", "DanRuterbories", "by RUTERBORIES", "drut_olivier", "ask dan"):
            self.assertIn("a person's name", self.kinds(line), line)
        self.assertEqual(self.kinds("the Hamiltonian, a redundant Danger"), [])

    def test_more_places_a_login_stands(self):
        for line in ("/global/cfs/cdirs/m0000/somebody/x", "/pnfs/minerva/persistent/users/somebody", "/minerva/data2/users/somebody"):
            self.assertEqual(self.kinds(line), ["a login or account"], line)
        self.assertEqual(self.kinds("/global/cfs/cdirs/m0000/josephrb/x"), [])

    def test_more_ways_to_name_an_author(self):
        for line in ("# @author Some Body", " * Written by Some Body", "(written by Some A. Body)"):
            self.assertEqual(self.kinds(line), ["another author"], line)
        for line in ("written by the event loop", "Written by Joseph Bailey", "# authors: Joseph Bailey and Benjamin Nachman."):
            self.assertEqual(self.kinds(line), [], line)

    def test_more_tokens(self):
        for token in ("glpat-" + "a1" * 12, "hf_" + "a1" * 20):
            self.assertEqual(self.kinds(token), ["a key or token"])

    def test_more_forms_of_a_login_a_key_and_an_author(self):
        secret = "hunter2" * 2                          # put together here, so that this file holds nothing that looks like one
        for line in ("/global/cscratch1/sd/somebody/x", "https://gitlab.com/somebody/thing"):
            self.assertEqual(self.kinds(line), ["a login or account"], line)
        for line in ("pass" "word=%s" % secret, "https://x.example/?api_" "key=%s&n=1" % secret, "Authorization: Bea" "rer %s" % (secret * 2)):
            self.assertEqual(self.kinds(line), ["a key or token"], line)
        for line in ("Author - Some Body", "# Authors \u2013 Some Body"):
            self.assertEqual(self.kinds(line), ["another author"], line)
        for line in ("/global/cscratch1/sd/josephrb/x", "secret=read_secret(name)", "api_key=settings.key", "the bearer of these results",
                     "# author-provided values", "Author - Joseph Bailey"):
            self.assertEqual(self.kinds(line), [], line)

    def test_each_form_of_a_key_by_itself(self):
        a = "a1" * 30                                   # put together here, so that this file holds nothing that looks like one
        for token in ("-----BEGIN " "RSA PRIVATE KEY-----", "gh" "p_" + a, "github_" "pat_" + a, "glp" "at-" + a, "h" "f_" + a, "AK" "IA" + "A1" * 8,
                      "AS" "IA" + "A1" * 8, "AI" "za" + a[:35], "s" "k-" + a, "xox" "b-" + a, "ssh-" "ed25519 AAAA" + a, "ey" "J" + a + ".eyJ" + a + "."):
            self.assertEqual(self.kinds(token), ["a key or token"], token[:6])
        self.assertEqual(self.kinds("https://GitHub.com/somebody/thing"), ["a login or account"])

    def test_a_files_own_path(self):
        self.assertEqual(export.screen({"a/ruterbories_cut.py": b""}), ["a/ruterbories_cut.py: its own path: a person's name"])

    def test_the_authors_are_fine(self):
        raw = b"# Author: Joseph Bailey\n# /pscratch/sd/j/josephrb/file\nprint(1)\n"
        (self.repo / "a/p.py").write_bytes(raw)
        self.assertEqual(self.go([*self.row[:3], hashlib.sha256(raw).hexdigest()]), 0)

    def test_an_allowed_line(self):
        line = "# as Ruterbories did"
        with mock.patch.object(export, "ALLOWED", {("a/p.py", line)}):
            self.assertEqual(export.screen({"a/p.py": line.encode()}), [])
            self.assertEqual(export.screen({"a/q.py": line.encode()}), ["a/q.py:1: a person's name"])
            self.assertEqual(export.screen({"a/p.py": (line + " twice").encode()}), ["a/p.py:1: a person's name"])

    def test_a_line_that_the_builder_allows(self):
        line = "as Ruterbories did"
        self.assertEqual(export.screen({"a/p.md": line.encode()}, readers=True, also={("a/p.md", line)}), [])
        self.assertEqual(export.screen({"a/p.md": line.encode()}, readers=True), ["a/p.md:1: a person's name"])

    def test_the_readers_get_no_tutorial_file_and_no_line_of_main_only(self):
        path = export.TUTORIAL + "event/CVUniverse.h"
        raw = "\n".join(sorted(line for _, line in export.ALLOWED_ON_MAIN)).encode()
        self.assertEqual(export.screen({path: raw}), [])
        found = export.screen({path: raw}, readers=True)
        self.assertEqual(found[0], f"{path}: a file of MINERvA's tutorial, which has no license")
        self.assertEqual(len(found), 1 + len(export.ALLOWED_ON_MAIN))

    def test_inside_an_npz(self):
        with tempfile.NamedTemporaryFile(suffix=".npz") as f:
            np.savez(f, meta=np.array("by someone@example.org"))
            found = export.screen({"a/r.npz": Path(f.name).read_bytes()})
        self.assertTrue(found and all("an e-mail address" in x for x in found), found)

    def test_a_large_file(self):
        with mock.patch.object(export, "LARGEST", 3):
            self.refused(self.row, says="too large")

    def test_a_link(self):
        (self.repo / "a/l.py").symlink_to("p.py")
        self.refused(["a/l.py", *self.row[1:]], says="missing")

    def test_a_path_outside(self):
        self.refused(["../p.py", *self.row[1:]], says="not allowed")

    def test_twice(self):
        self.refused(self.row, self.row, says="twice")

    def test_an_unknown_label(self):
        self.refused([*self.row[:2], "fine", self.row[3]], says="not allowed")

    def test_into_the_repository(self):
        self.refused(self.row, says="outside", target="repo/new")


class Compare(unittest.TestCase):
    def setUp(self):
        self.value = np.linspace(0.0, 2.0, 101)
        self.stored = json.loads(json.dumps(run_case.summary(self.value)))

    def good(self, value):
        return run_case.compare("x", value, self.stored)[0]

    def test_the_same(self):
        self.assertTrue(self.good(self.value))

    def test_a_stored_bin(self):
        v = self.value.copy()
        v[80] *= 1 + 1e-8
        self.assertFalse(self.good(v))

    def test_another_bin_changes_the_sum(self):
        v = self.value.copy()
        v[81] *= 1.001
        self.assertFalse(self.good(v))

    def test_no_number(self):
        v = self.value.copy()
        v[3] = np.nan
        self.assertFalse(self.good(v))

    def test_another_size(self):
        self.assertFalse(self.good(self.value[:-1]))

    def test_an_empty_bin(self):
        v = self.value.copy()
        v[1], v[2] = 0.0, v[1] + v[2]
        self.assertFalse(self.good(v))


class Strangers(unittest.TestCase):
    def test_a_file_from_elsewhere(self):
        with tempfile.TemporaryDirectory() as t:
            d = Path(t).resolve()
            (d / "in").mkdir()
            for f in ("in/a", "b"):
                (d / f).write_text("")
            (d / "log").write_text(f"{d}/in/a\n{d}/b\n{d}/not-there\n")
            self.assertEqual(run_case.strangers(d / "log", (d / "in",))[0], [f"{d}/b"])


if __name__ == "__main__":
    unittest.main()
