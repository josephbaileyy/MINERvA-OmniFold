"""Check audit source stripping and detector false positives on synthetic inputs."""

import importlib.util
import unittest
from pathlib import Path


AUDIT_PATH = Path(__file__).resolve().with_name("audit_gates_that_cannot_fail.py")
SPEC = importlib.util.spec_from_file_location("audit_gates_that_cannot_fail", AUDIT_PATH)
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)


class TestStripNoncode(unittest.TestCase):
    def test_python_full_line_comment(self):
        """Blank a Python comment without shifting the next statement."""
        lines = ["# EarlyStopping(patience=10)", "epochs = 8"]

        self.assertEqual([line.rstrip() for line in audit.strip_noncode(lines, True)],
                         ["", "epochs = 8"])

    def test_python_indented_docstring(self):
        """Blank a function docstring and keep the surrounding indented code."""
        lines = ["def read_count():", '    """Return the sample count."""', "    return 4"]

        self.assertEqual([line.rstrip() for line in audit.strip_noncode(lines, True)],
                         ["def read_count():", "", "    return 4"])

    def test_python_multiline_docstring(self):
        """Keep the original line numbers after a multiline module docstring."""
        lines = ['"""Sample audit', 'text with "quotes" and # hashes', '"""', "count = 4"]

        self.assertEqual(audit.strip_noncode(lines, True), ["", "", "", "count = 4"])

    def test_python_standalone_literal(self):
        """Blank a standalone string literal between two statements."""
        lines = ["count = 4", '"A # literal mention"', "total = count + 1"]

        self.assertEqual([line.rstrip() for line in audit.strip_noncode(lines, True)],
                         ["count = 4", "", "total = count + 1"])

    def test_python_inline_comment_after_string(self):
        """Keep hashes and quotes in assigned strings when removing inline comments."""
        code = 'label = "it\'s # data"'

        self.assertEqual(audit.strip_noncode([code + "  # discard this"], True)[0].rstrip(),
                         code)

    def test_python_assigned_multiline_literal(self):
        """Preserve assigned shell text and the Python code after its closing quotes."""
        lines = ["stub = '''", 'printf "%s\\n" "shell # literal"', "'''", "count = 4"]

        self.assertEqual(audit.strip_noncode(lines, True), lines)

    def test_shell_full_line_comment(self):
        """Blank an indented shell comment and preserve the next command's line number."""
        lines = ['  # [[ -s "$output" ]] && skip', '  run_job "$output"']

        self.assertEqual(audit.strip_noncode(lines, False), ["", '  run_job "$output"'])

    def test_shell_inline_comment_after_expansion(self):
        """Remove a shell trailing comment while preserving hashes in an expansion."""
        code = 'name="${path##*/}"'

        self.assertEqual(audit.strip_noncode([code + " # keep only the basename"], False),
                         [code])

    # "Blank comments and docstrings, PRESERVING line numbers. Tokenizer-based since OI-180."
    def test_shell_quoted_hash(self):
        """Keep a quoted hash and remove the trailing shell comment."""
        code = 'printf "%s\\n" "sample # label"'

        self.assertEqual([line.rstrip() for line in
                          audit.strip_noncode([code + " # discard this"], False)], [code])

    def test_shell_comment_rule_matches_bash(self):
        """A # is a comment only outside quotes at a word start; everything else is code (KI 166)."""
        for line, want in [
            ("echo 'a # b' # c", "echo 'a # b'"),
            ('echo "say \\"hi\\" # x" # c', 'echo "say \\"hi\\" # x"'),
            ("echo a\\ #b", "echo a\\ #b"),
            ('echo "a"#b', 'echo "a"#b'),
            ("echo a\t# tab comment", "echo a"),
            ("echo a \\# b", "echo a \\# b"),
            ('n=$# # count', "n=$#"),
            ('n=${#arr[@]}', "n=${#arr[@]}"),
            ("x=a#b", "x=a#b"),
            ("true;# trailing", "true;"),
            ("run #no-space comment", "run"),
            ('echo "unterminated # still quoted', 'echo "unterminated # still quoted'),
            ("    # indented full-line comment", ""),
        ]:
            self.assertEqual(audit.strip_noncode([line], False), [want], line)


class TestDetectorNegatives(unittest.TestCase):
    def test_reachable_early_stopping(self):
        """Accept early stopping whose patience fits within the epoch budget."""
        lines = ["stopper = EarlyStopping(patience=3)", "model.fit(train, epochs=8)"]

        self.assertEqual(audit.d_unreachable_trigger("train.py", lines), [])

    def test_deliberately_fixed_learning_rate(self):
        """Ignore a learning-rate callback whose patience exceeds the epoch budget."""
        lines = ["scheduler = ReduceLROnPlateau(patience=20)", "model.fit(train, epochs=8)"]

        self.assertEqual(audit.d_unreachable_trigger("train.py", lines), [])

    def test_relative_tolerance_without_unit_floor(self):
        """Accept a tolerance scaled to the largest eigenvalue magnitude."""
        lines = ["psd_tol = 1e-9 * max(abs(min_eig), abs(max_eig))"]

        self.assertEqual(audit.d_absolute_floor_in_tolerance("covariance.py", lines), [])

    def test_epsilon_multiplied_by_scale(self):
        """Accept an epsilon multiplied by the data scale even for tiny values."""
        lines = ["scale = 2e-80", "too_large = error > 1e-12 * scale"]

        self.assertEqual(audit.d_scale_blind_epsilon("covariance.py", lines), [])

    def test_epsilon_compared_to_quotient(self):
        """Accept an epsilon compared against an already normalized residual."""
        lines = ["scale = 2e-80", "too_large = abs(actual - expected) / scale > 1e-12"]

        self.assertEqual(audit.d_scale_blind_epsilon("covariance.py", lines), [])

    def test_size_check_fails_on_missing_or_empty_output(self):
        """Accept a size check that fails when the output is missing or empty."""
        lines = ['[[ -s "$output" ]] || die "missing or empty output"']

        self.assertEqual(audit.d_size_only_completeness("launch.sh", lines), [])

    def test_skip_requires_content_validation(self):
        """Accept skipping an existing output only after its content is validated."""
        lines = ['[[ -s "$output" ]] && valid_root "$output" && skip']

        self.assertEqual(audit.d_size_only_completeness("launch.sh", lines), [])

    def test_nonempty_check_for_optional_label(self):
        """Accept a nonemptiness check that selects an optional label."""
        lines = ['[[ -n "$LABEL" ]] && print_label "$LABEL"']

        self.assertEqual(audit.d_nonemptiness_gate("launch.sh", lines), [])

    # "BEN-046: a gate that tests only that a variable is set."
    def test_nonempty_gate_also_checks_value(self):
        """Accept an approval gate that also requires the expected value."""
        lines = ['[[ -n "$APPROVAL" && "$APPROVAL" == approved ]] || die "approval required"']

        self.assertEqual(audit.d_nonemptiness_gate("launch.sh", lines), [])

    def test_value_check_forms_accepted_in_the_same_expression(self):
        """Each value-comparison form on the same variable in the same expression clears the gate (KI 167)."""
        for line in ['[[ -n "$APPROVAL" && "$APPROVAL" = approved ]] || die x',
                     '[[ -n "${APPROVAL:-}" && "${APPROVAL:-}" == "approved" ]] || die x',
                     '[[ -n "$P4_VERIFIER_PASS" && $P4_VERIFIER_PASS =~ ^PASS-[0-9a-f]{64}$ ]] || die x',
                     '[[ -z "$GATE_OK" || "$GATE_OK" != yes ]] && die x',
                     '[ -n "$APPROVAL" -a approved = "$APPROVAL" ] || die x']:
            self.assertEqual(audit.d_nonemptiness_gate("launch.sh", [line]), [], line)

    def test_nonempty_gate_still_flags_without_a_value_check_on_that_variable(self):
        """Another variable, a longer name sharing a prefix, a compare in a LATER expression, or none: still flags (KI 167)."""
        for line in ['[[ -n "$APPROVAL" && "$MODE" == approved ]] || die x',
                     '[[ -n "$APPROVAL" && "$APPROVAL_NOTE" == approved ]] || die x',
                     '[[ -n "$APPROVAL" && approved == "$APPROVAL_NOTE" ]] || die x',
                     '[[ -n "$APPROVAL" ]] || die x; [[ "$APPROVAL" == shown ]] && echo y',
                     '[[ -n "$P4_VERIFIER_PASS" ]] || die x']:
            hits = audit.d_nonemptiness_gate("launch.sh", [line])
            self.assertEqual([h[0] for h in hits], ["DEFECT"], line)

    def test_strong_body_checks_reference_with_isclose(self):
        """Accept a validation function that checks both finiteness and a reference."""
        lines = [
            "def validate_total(total, expected):",
            "    assert np.isfinite(total)",
            "    assert np.isclose(total, expected)",
        ]

        self.assertEqual(audit.d_strong_name_weak_body("totals.py", lines), [])

    # "Strong-name/weak-check: assert_*/validate_* whose body compares against nothing."
    def test_strong_body_checks_reference_with_equality(self):
        """Accept an equality check against an independent count."""
        lines = [
            "def assert_sample_count(samples, expected_count):",
            "    assert len(samples) == expected_count",
        ]

        self.assertEqual(audit.d_strong_name_weak_body("counts.py", lines), [])

    def test_spaced_and_unspaced_operators_all_count_as_comparisons(self):
        """Each comparison operator, spaced or not, is a reference check (KI 168)."""
        for op in ("==", "!=", "<=", ">="):
            for expr in (f"len(samples) {op} expected_count", f"len(samples){op}expected_count"):
                lines = ["def assert_sample_count(samples, expected_count):",
                         "    assert np.isfinite(len(samples))", f"    assert {expr}"]
                self.assertEqual(audit.d_strong_name_weak_body("counts.py", lines), [], expr)

    def test_weak_only_body_is_still_reviewed(self):
        """A body with only finiteness, length and positivity checks still gets REVIEW (KI 168)."""
        lines = ["def validate_samples(samples):",
                 "    assert np.isfinite(samples).all()",
                 "    assert len(samples) > 0"]
        self.assertEqual([h[0] for h in audit.d_strong_name_weak_body("s.py", lines)], ["REVIEW"])

    def test_measured_ratio_computed_from_output(self):
        """Accept an outcome computed from the observed output."""
        lines = ["measured_ratio = (predictions == 1).sum() / len(predictions)"]

        self.assertEqual(audit.d_tautological_datum("measure.py", lines), [])

    def test_environment_fixture_passed_to_child(self):
        """Accept an environment helper used in a plain fixture assignment."""
        lines = [
            "def child_env():",
            "    return dict(os.environ)",
            "def test_child():",
            "    env = child_env()",
            '    env["ALLOWED_PREFIXES"] = "/fixture/bin"',
            '    subprocess.run(["launcher"], env=env, check=True)',
        ]

        self.assertEqual(audit.d_environment_derived_expectation("test_child.py", lines), [])

    def test_environment_forwarded_by_production_launcher(self):
        """Accept deriving a child setting from the environment in production code."""
        lines = [
            "def current_path():",
            '    return os.getenv("PATH")',
            'env = {"PATH": "/fixture/bin"}',
            'env["PATH"] = current_path()',
            'subprocess.run(["launcher"], env=env, check=True)',
        ]

        self.assertEqual(audit.d_environment_derived_expectation("launch.py", lines), [])

    # "Producers are FUNCTIONS whose body reads the"
    # "environment, not bare names assigned from it:"
    def test_environment_read_outside_reference_function(self):
        """Accept a constant reference when an environment read follows its function."""
        lines = [
            "def expected_prefixes():",
            '    return "/fixture/bin"',
            "",
            'ambient_path = os.getenv("PATH")',
            "",
            "def test_child():",
            '    env = {"PATH": ambient_path}',
            '    env["ALLOWED_PREFIXES"] = expected_prefixes()',
            '    subprocess.run(["launcher"], env=env, check=True)',
        ]

        self.assertEqual(audit.d_environment_derived_expectation("test_child.py", lines), [])

    def _keyed_use(self, producer_lines):
        return producer_lines + ["", "def test_child():", "    env = {}",
                                 '    env["ALLOWED_PREFIXES"] = expected_prefixes()',
                                 '    subprocess.run(["launcher"], env=env, check=True)']

    def test_environment_read_after_a_column0_comment_is_still_in_the_body(self):
        """A comment-only line at column 0 inside a body does not end it (KI 169)."""
        lines = self._keyed_use(["def expected_prefixes():",
                                 "# a column-0 comment inside the body",
                                 '    return os.environ["PATH"]'])
        self.assertEqual([h[0] for h in audit.d_environment_derived_expectation("test_child.py", lines)], ["REVIEW"])

    def test_body_ends_at_a_dedented_decorator_or_statement(self):
        """A dedented decorator or statement after a constant function is not its body (KI 169)."""
        for after in ("@functools.cache", 'if os.getenv("CI"):'):
            lines = self._keyed_use(["def expected_prefixes():", '    return "/fixture/bin"', after,
                                     "def other():", '    return os.getenv("HOME")'])
            self.assertEqual(audit.d_environment_derived_expectation("test_child.py", lines), [], after)

    def test_indented_environment_read_in_the_body_still_flags(self):
        """An env read anywhere in the indented body, after blank lines, still makes a producer (KI 169)."""
        lines = self._keyed_use(["def expected_prefixes():", '    base = "/fixture"', "",
                                 '    return base + os.getenv("PATH")'])
        self.assertEqual([h[0] for h in audit.d_environment_derived_expectation("test_child.py", lines)], ["REVIEW"])
