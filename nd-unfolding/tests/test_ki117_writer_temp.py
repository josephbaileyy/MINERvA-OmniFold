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
        for name in ("a.npz.partial-123.npz", "a.npz.partial-123"):
            with self.subTest(name=name):
                self.assertTrue(is_writer_temp(name))
                self.assertTrue(is_writer_temp(Path("/d") / name))
        for name in ("a.npz", "k_x_1.npz.partial.npz", "a.partial.npz", "a.partial-x", "a.npz.tmp-123"):
            with self.subTest(name=name):
                self.assertFalse(is_writer_temp(name))
                self.assertFalse(is_writer_temp(Path("/d/a.npz.partial-123") / name))

    def test_temp_name(self):
        tmp = temp_name(Path("/d/a.npz"), 7)
        self.assertEqual(tmp, Path("/d/a.npz.partial-7"))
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
                self.assertFalse(fnmatch(sample + ".partial-4242", pattern))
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
        self.assertNotIn('f".partial-', writer_source)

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


# Every leftover detector keys on ".partial-" (director precheck B1, 2026-12-19). Each entry is
# (file under the repo root, the detector literal as written there, a product name of that family).
REPO = ND.parent
DETECTORS = [
    ("nd-unfolding/fd_1b_mc.py", 'unfolds.glob(f"{tag}_{truth}_*.partial-*")', "{tag}_{truth}_*.partial-*", "t_g18_toy_7.npz"),
    ("nd-unfolding/fd_1b_score.py", 'toy_dir.glob(f"{tag}_s*.npz.partial-*")', "{tag}_s*.npz.partial-*", "t_s2610042.npz"),
    ("nd-unfolding/ll5d_b.py", 'unfolds.glob(f"{TAG}_{truth}_*.partial-*")', "{TAG}_{truth}_*.partial-*", "T_g18_toy_7.npz"),
    ("nd-unfolding/ll5d_b.py", 'unfolds.glob(f"{TAG}_{truth}_toy_*.partial-*")', "{TAG}_{truth}_toy_*.partial-*", "T_g18_toy_7.npz"),
]
FAMILY = {"{tag}": "t", "{truth}": "g18", "{TAG}": "T"}
TEXT_DETECTORS = [  # substring / grep detectors in the pinned LL5D packages
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ll5d/null/package/connect-null.sh",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ll5d/readout/package/connect-readout.sh",
]


class DetectorTests(unittest.TestCase):
    def test_every_glob_detector_sees_the_new_temp(self):
        for rel, literal, pattern, product in DETECTORS:
            with self.subTest(file=rel, pattern=pattern):
                self.assertIn(literal, (REPO / rel).read_text(), "the detector changed; re-check KI-117")
                for k, v in FAMILY.items():
                    pattern = pattern.replace(k, v)
                tmp = temp_name(Path(product), 4242).name
                self.assertTrue(fnmatch(tmp, pattern), (tmp, pattern))
                self.assertFalse(fnmatch(tmp, "*.npz"))

    def test_text_detectors_key_on_the_partial_token(self):
        tmp = temp_name(Path("T_g18_toy_7.npz"), 4242).name
        for rel in TEXT_DETECTORS:
            with self.subTest(file=rel):
                self.assertIn(".partial-", (REPO / rel).read_text().replace("\\", ""))
        self.assertIn(".partial-", tmp)
        self.assertFalse(tmp.endswith(".npz"))

    def test_STOP_fd_1b_mc_refuses_a_new_spelling_leftover(self):
        sys.path.insert(1, str(ND))
        import fd_1b_mc as mc
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            temp_name(d / mc.product_name("t", "g18", "toy", "7"), 4242).write_bytes(b"")
            with self.assertRaisesRegex(mc.Refusal, "partial products"):
                mc.refuse_partials(d, "t", "g18")

    def test_STOP_fd_1b_score_refuses_a_new_spelling_leftover(self):
        sys.path.insert(1, str(ND))
        import fd_1b_score as sc
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            temp_name(d / "t_s2610042.npz", 4242).write_bytes(b"")
            with self.assertRaises(Exception) as cm:
                sc.load_toys(d, "t", "arm", [2610042], None, None)
            # the leftover check must be what fires, not a later step (a missing toy raises Insufficient)
            self.assertIsInstance(cm.exception, sc.Invalid, repr(cm.exception))
            self.assertIn("interrupted products", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
