"""KI-118: the combine's namespace check compares directories by identity (path_identity.same_dir), not by
spelling (os.path.normpath). Standard library only; run as a script or under unittest.

Case (i) reads unified_throw_cov.py with ast and never imports it (its imports need numpy and sibling modules).
"""
import ast
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND = HERE.parent
sys.path.insert(0, str(ND))

from path_identity import same_dir  # noqa: E402


class SameDir(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self._td.name)

    def tearDown(self):
        self._td.cleanup()

    def mkdir(self, *parts):
        p = os.path.join(self.root, *parts)
        os.makedirs(p)
        return p

    def test_a_identical_existing_dir(self):
        d = self.mkdir("arm")
        self.assertTrue(same_dir(d, d))

    def test_b_symlink_alias_is_the_same_dir(self):
        d = self.mkdir("arm")
        alias = os.path.join(self.root, "alias")
        os.symlink(d, alias)
        self.assertNotEqual(os.path.normpath(alias), os.path.normpath(d))   # the old check refused this
        self.assertTrue(same_dir(alias, d))
        self.assertTrue(same_dir(d, alias))

    def test_c_dotdot_through_a_link_is_not_the_lexical_parent(self):
        target = self.mkdir("A", "target")
        b = self.mkdir("B")
        link = os.path.join(b, "link")
        os.symlink(target, link)
        got = os.path.join(link, "..")
        self.assertEqual(os.path.normpath(got), os.path.normpath(b))         # the old check PASSED this
        self.assertNotEqual(os.path.realpath(got), os.path.realpath(b))
        self.assertEqual(os.path.realpath(got), os.path.dirname(target))
        self.assertFalse(same_dir(got, b))
        self.assertTrue(same_dir(got, os.path.dirname(target)))

    def test_d_trailing_slash_and_dot_spellings(self):
        d = self.mkdir("arm")
        self.assertTrue(same_dir(d + os.sep, d))
        self.assertTrue(same_dir(os.path.join(d, "."), d))
        self.assertTrue(same_dir(os.path.join(d, ".") + os.sep, d + os.sep))

    def test_e_two_different_existing_dirs(self):
        self.assertFalse(same_dir(self.mkdir("one"), self.mkdir("two")))

    def test_f_empty_or_none_never_means_the_cwd(self):
        d = self.mkdir("arm")
        cwd = os.getcwd()
        try:
            os.chdir(d)
            self.assertEqual(os.path.dirname("x.npz"), "")
            self.assertFalse(same_dir("", d))
            self.assertFalse(same_dir(None, d))
            self.assertFalse(same_dir("", "."))
        finally:
            os.chdir(cwd)

    def test_g_one_side_missing(self):
        d = self.mkdir("arm")
        missing = os.path.join(self.root, "nope")
        self.assertFalse(same_dir(missing, d))
        self.assertFalse(same_dir(d, missing))

    def test_h_both_missing(self):
        missing = os.path.join(self.root, "nope")
        self.assertTrue(same_dir(missing, missing + os.sep))
        self.assertTrue(same_dir(os.path.join(missing, "."), missing))
        self.assertFalse(same_dir(missing, os.path.join(self.root, "other")))


class CallSite(unittest.TestCase):
    """(i) the combine's namespace loop uses same_dir and no longer calls os.path.normpath."""

    @classmethod
    def setUpClass(cls):
        cls.tree = ast.parse((ND / "unified_throw_cov.py").read_text(), filename="unified_throw_cov.py")

    def loop_function(self):
        hits = []
        for fn in ast.walk(self.tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if any(isinstance(n, ast.Tuple) and any(isinstance(e, ast.Constant) and e.value == "--block-slabs"
                                                        for e in n.elts) for n in ast.walk(fn)):
                    hits.append(fn)
        self.assertTrue(hits, "no function holds the --block-slabs tuple")
        return min(hits, key=lambda f: (f.end_lineno or 0) - f.lineno)    # the innermost one

    def test_i_call_site(self):
        fn = self.loop_function()
        calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)]
        self.assertTrue(any(isinstance(c.func, ast.Name) and c.func.id == "same_dir" for c in calls),
                        "the namespace check does not call same_dir")
        self.assertFalse(any(isinstance(c.func, ast.Attribute) and c.func.attr == "normpath" for c in calls),
                         "the namespace check still calls os.path.normpath")
        imports = [n for n in ast.walk(fn) if isinstance(n, ast.ImportFrom) and n.module == "path_identity"]
        self.assertTrue(any(a.name == "same_dir" for n in imports for a in n.names), "same_dir is not imported there")
        texts = ["".join(v.value for v in j.values if isinstance(v, ast.Constant) and isinstance(v.value, str))
                 for j in ast.walk(fn) if isinstance(j, ast.JoinedStr)]
        self.assertTrue(any("This is the (c) defect itself" in t for t in texts),
                        "the SystemExit text lost 'This is the (c) defect itself'")


if __name__ == "__main__":
    unittest.main()
