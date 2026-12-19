import ast
import os
import sys
import tempfile
import unittest
from fnmatch import fnmatch
from pathlib import Path


ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))

from writer_temp import is_writer_temp, temp_name


class WriterTempTests(unittest.TestCase):
    def test_is_writer_temp(self):
        for name in ("a.npz.partial-123.npz", "a.npz.tmp-123"):
            with self.subTest(name=name):
                self.assertTrue(is_writer_temp(name))
                self.assertTrue(is_writer_temp(Path("/d") / name))
        for name in ("a.npz", "k_x_1.npz.partial.npz", "a.partial.npz", "a.tmp-x"):
            with self.subTest(name=name):
                self.assertFalse(is_writer_temp(name))
                self.assertFalse(is_writer_temp(Path("/d/a.npz.tmp-123") / name))

    def test_temp_name(self):
        tmp = temp_name(Path("/d/a.npz"), 7)
        self.assertEqual(tmp, Path("/d/a.npz.tmp-7"))
        self.assertFalse(tmp.name.endswith(".npz"))

    def test_product_glob_families(self):
        tree = ast.parse((ND / "s5p_stage2_analyze.py").read_text())
        patterns = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if node.func.attr not in ("glob", "rglob"):
                continue
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    patterns.append(arg.value)
                elif isinstance(arg, ast.JoinedStr):
                    patterns.append("".join("*" if isinstance(part, ast.FormattedValue) else part.value
                                            for part in arg.values))

        self.assertGreaterEqual(len(patterns), 15)
        for pattern in patterns:
            with self.subTest(pattern=pattern):
                sample = pattern.replace("*", "x1").replace("?", "y").replace("[0-9]", "5")
                self.assertTrue(fnmatch(sample, pattern))
                self.assertFalse(fnmatch(sample + ".tmp-4242", pattern))
                old_tmp = sample + ".partial-4242.npz"
                if fnmatch(old_tmp, pattern):
                    self.assertTrue(is_writer_temp(old_tmp))

    def test_analyzer_selection_source(self):
        source = (ND / "s5p_stage2_analyze.py").read_text()
        main = next(node for node in ast.parse(source).body
                    if isinstance(node, ast.FunctionDef) and node.name == "main")
        new_products = next(node.value for node in main.body
                            if isinstance(node, ast.Assign) and any(
                                isinstance(target, ast.Name) and target.id == "new_products"
                                for target in node.targets))
        conditions = [ast.dump(condition) for node in ast.walk(new_products)
                      if isinstance(node, ast.comprehension) for condition in node.ifs]
        expected_filter = ast.dump(ast.parse("not is_writer_temp(p)", mode="eval").body)
        self.assertEqual(conditions, [expected_filter, expected_filter])
        self.assertIn('    finals = sorted(p for p in conv.glob("k_*.npz") if ".partial" not in p.name)',
                      source.splitlines())

    def test_writer_source(self):
        source = (ND / "s5n_pseudo.py").read_text()
        writer = next(node for node in ast.parse(source).body
                      if isinstance(node, ast.FunctionDef) and node.name == "write_product")
        writer_source = ast.get_source_segment(source, writer)
        self.assertIn("tmp = temp_name(out, os.getpid())", writer_source)
        self.assertIn('with open(tmp, "wb") as fh:', writer_source)
        self.assertIn("np.savez_compressed(fh,", writer_source)
        self.assertNotIn(".partial-", writer_source)

    def test_binary_write_and_replace(self):
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            out = parent / "a.npz"
            tmp = temp_name(out, 4242)
            with open(tmp, "wb") as fh:
                fh.write(b"product contents")
                self.assertEqual(list(parent.glob("*.npz")), [])
            self.assertEqual(list(parent.glob("*.npz")), [])
            os.replace(tmp, out)
            self.assertEqual(list(parent.iterdir()), [out])
            self.assertEqual(list(parent.glob("*.npz")), [out])
            self.assertEqual(out.read_bytes(), b"product contents")


if __name__ == "__main__":
    unittest.main()
