"""Exercise the tolerance auditor against synthetic Python sources."""

import ast
import importlib.util
import io
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
from textwrap import dedent
import unittest
from unittest.mock import patch


TOOL_PATH = Path(__file__).resolve().with_name("audit_validator_tolerance_units.py")
SPEC = importlib.util.spec_from_file_location("audit_validator_tolerance_units", TOOL_PATH)
audit = importlib.util.module_from_spec(SPEC)
with patch.object(sys, "dont_write_bytecode", True):
    SPEC.loader.exec_module(audit)

CONTROL_PATH = Path("nd-unfolding/tests/fixtures/units_auditor_control/mat_gates_pre_oi12.py")
MIXED_SOURCE = """\
    def mat_gates(delta, scale):
        return delta > 1e-30 and delta / scale < 1e-9 and max(1e-300, scale) > delta
"""


class AuditValidatorToleranceUnitsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write_source(self, relative_path, source):
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(source).lstrip("\n"), encoding="utf-8")
        return path

    def classify(self, source):
        path = self.write_source("validator.py", source)
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        parents = {
            id(child): parent
            for parent in ast.walk(tree)
            for child in ast.iter_child_nodes(parent)
        }
        return audit.classify_function(tree.body[0], text.splitlines(), parents)

    def test_raw_quantities_use_absolute_tolerances(self):
        """Bare positive and negative thresholds on raw quantities are absolute."""
        rows = self.classify("""
            def validate(delta, diagonal):
                symmetric = delta <= 1e-30
                nonnegative = -1e-12 <= diagonal
        """)
        self.assertEqual(rows, [
            {"line": 2, "tol": 1e-30, "kind": "ABSOLUTE", "src": "symmetric = delta <= 1e-30"},
            {"line": 3, "tol": -1e-12, "kind": "ABSOLUTE", "src": "nonnegative = -1e-12 <= diagonal"},
        ])

    def test_scaled_tolerances_are_relative(self):
        """Multiplication or division by a scale makes the tolerance relative."""
        rows = self.classify("""
            def validate(ev, delta, scale):
                psd = ev[0] >= -1e-12 * abs(ev[-1])
                bounded = delta < 5e-4 / scale
        """)
        self.assertEqual([(r["tol"], r["kind"]) for r in rows], [
            (-1e-12, "RELATIVE"), (5e-4, "RELATIVE"),
        ])

    def test_quotient_is_relative(self):
        """A quotient makes a comparison relative even with a bare threshold."""
        rows = self.classify("""
            def validate(a, b, total):
                return abs(a - b) / total < 1e-9
        """)
        self.assertEqual([(r["tol"], r["kind"]) for r in rows], [(1e-9, "RELATIVE")])

    def test_ratio_names_and_calls_are_relative(self):
        """Compared names and calls can announce relative units without division."""
        rows = self.classify("""
            def validate(rel_asymmetry, matrix, residual_over_gap):
                symmetry = rel_asymmetry < 1e-9
                maximum = _relmax(matrix) < 5e-4
                residual = residual_over_gap <= 1e-2
        """)
        self.assertEqual([r["kind"] for r in rows], ["RELATIVE", "RELATIVE", "RELATIVE"])

    def test_max_and_min_guards_are_floors(self):
        """Small literals inside max or min alongside an expression count as floors."""
        rows = self.classify("""
            def validate(delta, scale):
                lower = delta < max(1e-300, abs(scale))
                upper = delta > min(-1e-30, scale)
        """)
        self.assertEqual([(r["tol"], r["kind"]) for r in rows], [
            (1e-300, "FLOOR"), (-1e-30, "FLOOR"),
        ])

    def test_cutoff_keeps_boundary_and_excludes_physics_bars(self):
        """The magnitude cutoff includes both boundaries and excludes larger physics bars."""
        rows = self.classify("""
            def validate(delta, recovery, residual, gap):
                upper = delta <= 1e-2
                lower = delta >= -1e-2
                outside = delta >= -0.010001
                recovered = recovery >= 0.80
                residual_ok = residual / gap <= 0.20
        """)
        self.assertEqual([(r["tol"], r["kind"]) for r in rows], [
            (1e-2, "ABSOLUTE"), (-1e-2, "ABSOLUTE"),
        ])

    def test_zero_threshold_is_outside_the_documented_cut(self):
        """An exact zero threshold is unit-free, so the documented cut 0 < |literal| <= 1e-2 excludes it (KI 164)."""
        # "TOLERANCE CUT: 0 < |literal| <= 1e-2."
        rows = self.classify("""
            def validate(delta, n):
                return delta <= 0.0 and n >= 0 and -0.0 <= delta
        """)
        self.assertEqual(rows, [])
        self.assertIn("0 < |literal| <= 1e-2", audit.__doc__)

    def test_zero_threshold_does_not_make_a_relative_function_mix(self):
        """A non-negativity check beside a relative tolerance is not mixing (KI 164)."""
        path = self.write_source("validator.py", """
            def relative_only(delta, scale):
                return delta >= 0.0 and delta / scale <= 1e-9
        """)
        self.assertEqual(audit.sweep_file(path, "validator.py"), [])

    def test_mixed_function_is_reported_with_its_rows(self):
        """One function mixing absolute and relative checks is reported with its floor."""
        path = self.write_source("validator.py", MIXED_SOURCE)
        hits = audit.sweep_file(path, "validator.py")
        self.assertEqual(len(hits), 1)
        hit = hits[0]
        self.assertEqual((hit["file"], hit["func"], hit["lineno"]), ("validator.py", "mat_gates", 1))
        self.assertEqual([r["kind"] for r in hit["rows"]], ["ABSOLUTE", "RELATIVE", "FLOOR"])

    def test_consistent_functions_are_clean(self):
        """Separate functions using one kind each stay clean with floors and physics bars."""
        path = self.write_source("validator.py", """
            def absolute_only(delta, scale):
                return delta <= 1e-30 and max(1e-300, scale) > delta

            async def relative_only(delta, scale, recovery):
                return delta / scale <= 1e-9 and recovery >= 0.80 and min(1e-30, scale) < delta
        """)
        self.assertEqual(audit.sweep_file(path, "validator.py"), [])

    def test_nested_function_checks_do_not_mix_with_outer_checks(self):
        """Checks in separate function scopes do not constitute mixing within one function."""
        # "Tabulate every validator's tolerances and flag functions that MIX absolute and relative units."
        path = self.write_source("validator.py", """
            def outer(delta, scale):
                def inner():
                    return delta / scale < 1e-9
                return delta > 1e-30 and inner()
        """)
        self.assertEqual(audit.sweep_file(path, "validator.py"), [])

    def test_nested_function_that_mixes_is_still_reported_on_its_own(self):
        """A nested def that mixes units is reported under its own name, and the outer one is not (KI 165)."""
        path = self.write_source("validator.py", """
            def outer(delta, scale):
                def inner():
                    return delta > 1e-30 and delta / scale < 1e-9
                return inner()
        """)
        self.assertEqual([h["func"] for h in audit.sweep_file(path, "validator.py")], ["inner"])

    def test_lambda_and_nested_default_count_toward_the_enclosing_function(self):
        """Lambdas and a nested def's default value are evaluated in the outer scope, so they still mix (KI 165)."""
        for src in ("""
            def outer(delta, scale):
                ok = lambda: delta / scale < 1e-9
                return delta > 1e-30 and ok()
        """, """
            def outer(delta, scale):
                def inner(flag=delta / scale < 1e-9):
                    return flag
                return delta > 1e-30 and inner()
        """):
            path = self.write_source("validator.py", src)
            self.assertEqual([h["func"] for h in audit.sweep_file(path, "validator.py")], ["outer"], src)

    def test_sweep_recurses_and_counts_eligible_files(self):
        """The walk reports relative paths and counts clean and invalid Python files."""
        relative_path = Path("package/orchestration/deep/validator.py")
        self.write_source(relative_path, MIXED_SOURCE.replace("def ", "async def "))
        self.write_source("package/clean.py", "def clean(delta):\n    return delta < 1e-30\n")
        self.write_source("broken.py", "def broken(:\n")

        hits, count = audit.sweep(self.root)

        self.assertEqual(count, 3)
        self.assertEqual([(h["file"], h["func"]) for h in hits], [(str(relative_path), "mat_gates")])

    def test_sweep_skips_excluded_directories_and_files(self):
        """The walk skips pruned directories, root orchestration, non-Python files and links."""
        for directory in (".git", "__pycache__", "worktrees", "node_modules", ".pytest_cache"):
            self.write_source(Path("package", directory, "validator.py"), MIXED_SOURCE)
        self.write_source("orchestration/deep/validator.py", MIXED_SOURCE)
        self.write_source(Path("package", TOOL_PATH.name), MIXED_SOURCE)
        target = self.write_source("package/validator.txt", MIXED_SOURCE)
        (self.root / "linked.py").symlink_to(target)

        self.assertEqual(audit.sweep(self.root), ([], 0))

    def run_main(self, *flags):
        argv = [str(TOOL_PATH), "--root", str(self.root), "--min-files", "1", *flags]
        output = io.StringIO()
        with patch.object(sys, "argv", argv), redirect_stdout(output):
            result = audit.main()
        return result, output.getvalue().splitlines()

    def test_main_prints_sorted_report_after_finding_control(self):
        """Plain output reports control success, sorted hits and tolerance details with status zero."""
        self.write_source(CONTROL_PATH, MIXED_SOURCE)
        self.write_source("alpha.py", MIXED_SOURCE.replace("mat_gates", "validate"))

        result, lines = self.run_main()

        self.assertEqual(result, 0)
        self.assertEqual(lines[0], f"POWER (positive control {CONTROL_PATH}:mat_gates): FOUND")
        self.assertEqual(lines[2], "=== 2 function(s) MIX absolute and relative tolerances (2 .py files) ===")
        self.assertLess(lines.index("alpha.py:1  validate()"), lines.index(f"{CONTROL_PATH}:1  mat_gates()"))
        start = lines.index("alpha.py:1  validate()") + 1
        self.assertEqual([line.split()[:3] for line in lines[start:start + 3]], [
            ["L2", "ABSOLUTE", "tol=1e-30"],
            ["L2", "RELATIVE", "tol=1e-09"],
            ["L2", "FLOOR", "tol=1e-300"],
        ])

    def test_main_prints_markdown_table(self):
        """Markdown output gives line-numbered thresholds and a floor count with status zero."""
        self.write_source(CONTROL_PATH, MIXED_SOURCE)

        result, lines = self.run_main("--markdown")

        self.assertEqual(result, 0)
        self.assertEqual(lines, [
            f"POWER (positive control {CONTROL_PATH}:mat_gates): FOUND",
            "",
            "| file | function | absolute checks | relative checks | floors |",
            "|---|---|---|---|---|",
            f"| `{CONTROL_PATH}` | `mat_gates` | L2 `1e-30` | L2 `1e-09` | 1 |",
        ])

    def test_main_refuses_to_print_below_file_minimum(self):
        """Too few visited Python files cause an exit before any report output."""
        self.write_source(CONTROL_PATH, MIXED_SOURCE)
        output = io.StringIO()
        argv = [str(TOOL_PATH), "--root", str(self.root), "--min-files", "2"]

        with patch.object(sys, "argv", argv), redirect_stdout(output), self.assertRaises(SystemExit) as raised:
            audit.main()

        self.assertIn(f"visited only 1 .py files under {self.root} (floor 2)", raised.exception.code)
        self.assertEqual(output.getvalue(), "")

    def test_main_refuses_to_print_without_exact_control_hit(self):
        """The control must be a mixed hit with both the designated path and function name."""
        self.write_source(CONTROL_PATH, MIXED_SOURCE.replace("mat_gates", "other_validator"))
        self.write_source("decoy.py", MIXED_SOURCE)
        output = io.StringIO()
        argv = [str(TOOL_PATH), "--root", str(self.root), "--min-files", "2", "--markdown"]

        with patch.object(sys, "argv", argv), redirect_stdout(output), self.assertRaises(SystemExit) as raised:
            audit.main()

        self.assertEqual(raised.exception.code, 3)
        self.assertEqual(output.getvalue().splitlines(), [
            f"POWER (positive control {CONTROL_PATH}:mat_gates): *** NOT FOUND ***",
            "  -> the frozen control was moved or edited, or the walk or classifier has regressed. "
            "Refusing to present the table until resolved.",
        ])
