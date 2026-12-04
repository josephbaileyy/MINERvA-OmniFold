"""Tests for a0l.py v2.1 (FDBIAS Amendment A step A0-L). Each case has an expected value. Run: python3 -I test_a0l.py
Set A0L_MODULE to test another copy of a0l.py (the mutant runner). The tests need a clean tree at a commit that holds
the manifest and readset.py (they read with git show at HEAD). A test that expects a refusal lets any OTHER exception
propagate as an ERROR (refusal_of), and the mutant runner credits only a FAILURE: a mutant is killed only by an assertion
of the property it breaks, never by a crash it happens to cause."""
import builtins
import importlib.util
import io
import os
import re
import site
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("A0L_MODULE", HERE / "a0l.py"))
spec = importlib.util.spec_from_file_location("a0l_under_test", SRC)
a0l = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a0l)
REPO = a0l.REPO
readset = a0l.readset
REGRADE_SRC = (REPO / "nd-unfolding/fd_f0_regrade.py").read_text()

# The expected survey: A0-L v1 record b5d82620 (the director ruled its verdicts stand), written out independently;
# v2.3: closure_nuwro is committed (manifest v2.3) and classified ADAPTER-III (the director's rulings of 2026-12-04).
WANT = {  # name: (model, schema, pin)
    "nominal": ("nominal", None, None),
    "A7_mnvtune": ("f4", "s5p-coarse-ratio/1", "ceea00e77dbf4b64df24141435f131b40fa769f8fb038e9d7bc99758f504bf76"),
    "W2": ("ratio_nd", "s5e-shape-ratio/1", "80e16f95702266d0e61b7529c8b5d36a5e4b140cfcde04640606b408c2b1e19b"),
    "A7_genie_mec": ("f4", "s5p-fine-ratio/1", "9033c952ff56a2b85f03a4b21479e0e561641223d8538f573a632582bafd2563"),
    "A7_genie_cv": ("f4", "s5p-fine-ratio/1", "8c37f5459358d1eceb08745ac81644775a32cf84bd90839e67b298c6d1991cd0"),
    "W1": ("eavail_shape", "s5n-eavail-ratio/1", "2a208df97fcd63937587d67098feb542c5e7e6759693bcc0609f0eb5fa0ff767"),
    "W3": ("ratio_nd", "s5e-shape-ratio/1", "3455daf3ab5321a33314ca9ab51644c34134443cc49168c3be5c06a41d0e87bb"),
    "A7_nuwro": ("f4", "s5p-fine-ratio/1", "9297a698f6573ea08fdb2047f621c24a18912afe0d5bafa8d8a01e304610f601"),
    "closure_nuwro": ("closure", "pvl-ratio/1", "38e47eb6b6ac63f6657022ae0cc5a2b5eaffc6a2e503735ce7222275771fea6e"),
    "stage0c_gibuu": ("eavail_shape", "s5n-eavail-ratio/1", "c001dce873f2a758b0f62c1a8abc5c39a7bafdab4025429e350dbadd1bd8638b"),
    "A7_gibuu": ("f4", "s5p-fine-ratio/1", "0080495c911143be29bbd780063a85b2890cd30d10c1e5b29f1f5cdb71013a77"),
}
WANT_VERDICT = {"nominal": "NATIVE", "A7_mnvtune": "ADAPTER-II", "W2": "NATIVE", "A7_genie_mec": "ADAPTER-II",
                "A7_genie_cv": "ADAPTER-II", "W1": "ADAPTER-I", "W3": "NATIVE", "A7_nuwro": "ADAPTER-II",
                "closure_nuwro": "ADAPTER-III", "stage0c_gibuu": "ADAPTER-I", "A7_gibuu": "ADAPTER-II"}
WANT_FAMILY = {"GENIE": "HAS-NATIVE-MEMBER", "NuWro": "HAS-NATIVE-MEMBER", "GiBUU": "EMPTY-WITHOUT-ADAPTERS"}
WANT_FAMILY_MEMBERS = {"GENIE": ["nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv"],
                       "NuWro": ["W1", "W3", "A7_nuwro", "closure_nuwro"], "GiBUU": ["stage0c_gibuu", "A7_gibuu"]}
AMENDA_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
WANT_STATIC_ALLOW = {  # the amendment, the manifest, and the 8 pinned files
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/AMENDMENT-A-DRAFT-20261202.md",
    f"{AMENDA_REL}/manifest/ratio_manifest.tsv",
    "nd-unfolding/fd_1b_toys.py", "nd-unfolding/s5n_pseudo.py", "nd-unfolding/fd_f0_regrade.py",
    "nd-unfolding/s5e_candidate.py", "nd-unfolding/s5e_deform.py", "nd-unfolding/pv-ladder/prep-SHA256SUMS",
    f"{AMENDA_REL}/manifest/readset.py", "nd-unfolding/pv-ladder/pvl_lib.py",
}
SAFE_ROOTS = tuple(os.path.realpath(p) for p in {sys.prefix, sys.base_prefix, *site.getsitepackages()})


def refusal_of(test, fn, *a, **k) -> str:
    """The Refusal message from fn(...). No exception FAILS the test; any other exception propagates (an ERROR)."""
    try:
        fn(*a, **k)
    except a0l.Refusal as e:
        return str(e)
    test.fail("expected a Refusal, got none")


EXPECT_HEAD = readset.head(REPO)
_m = readset.ReadSet(REPO, EXPECT_HEAD, {readset.MANIFEST_REL})
ALLOWED_READS = frozenset(a0l.STATIC_ALLOW) | readset.manifest_paths(_m.read(readset.MANIFEST_REL))


def git_ok(argv, extra=frozenset()) -> bool:
    """readset's own git calls only, with their actual operands: this repository; show of EXPECT_HEAD:<a path A0-L may
    read>; cat-file -t EXPECT_HEAD; rev-parse HEAD; status limited to A0-L's C-CLEAN pathspecs."""
    if argv[:3] != ["git", "--no-replace-objects", "-C"] or len(argv) < 5 or argv[3] != str(REPO):
        return False
    verb, rest = argv[4], argv[5:]
    if verb == "show":
        m = re.fullmatch(r"([0-9a-f]{40}):(.+)", rest[0]) if len(rest) == 1 else None
        return bool(m) and m.group(1) == EXPECT_HEAD and m.group(2) in ALLOWED_READS | set(extra)
    return (verb, rest) in (("rev-parse", ["HEAD"]), ("cat-file", ["-t", EXPECT_HEAD]),
                            ("status", ["--porcelain", "--untracked-files=no", "--", *a0l.CLEAN_PATHSPECS]))


class Guard:
    """During the block: any read-mode open() and any os.open() (whatever its flags) of a path outside the interpreter's
    own trees (compared by realpath), any subprocess other than readset's own git calls (git_ok), and os.system all
    raise (and are recorded) before acting. Imports use io.open_code and are unaffected (a stated limit)."""

    def __init__(self, extra=frozenset()):
        self.extra = frozenset(extra)

    def __enter__(self):
        self.hits = []
        extra = self.extra
        self.saved = (builtins.open, io.open, os.open, subprocess.Popen, os.system)
        real_open, real_os_open, RealPopen = builtins.open, os.open, subprocess.Popen
        hits = self.hits

        def outside(p) -> bool:
            return not os.path.realpath(os.path.expanduser(str(p))).startswith(SAFE_ROOTS)

        def g_open(file, mode="r", *a, **k):
            if not isinstance(file, int) and not any(m in str(mode) for m in "wax") and outside(file):
                hits.append(f"open {file}")
                raise PermissionError(f"direct read of {file}")
            return real_open(file, mode, *a, **k)

        def g_os_open(path, flags, *a, **k):
            if outside(path):
                hits.append(f"os.open {path}")
                raise PermissionError(f"direct read of {path}")
            return real_os_open(path, flags, *a, **k)

        class GPopen(RealPopen):
            def __init__(self, args, *a, **k):
                argv = [str(x) for x in args] if not isinstance(args, str) else [args]
                if not git_ok(argv, extra):
                    hits.append(f"subprocess {argv}")
                    raise PermissionError(f"subprocess {argv}")
                super().__init__(args, *a, **k)

        def g_system(cmd):
            hits.append(f"os.system {cmd}")
            raise PermissionError("os.system")

        builtins.open = io.open = g_open
        os.open, subprocess.Popen, os.system = g_os_open, GPopen, g_system
        return self

    def __exit__(self, *exc):
        builtins.open, io.open, os.open, subprocess.Popen, os.system = self.saved
        return False


def run_guarded():
    with Guard() as g:
        try:
            return a0l.run(), g.hits, None
        except Exception as e:  # noqa: BLE001 (recorded; test_run_completes fails on it)
            return None, g.hits, f"{type(e).__name__}: {e}"


class Classify(unittest.TestCase):
    def test_table(self):
        cases = [(("nominal", "nominal", None, False, False), "NATIVE"),
                 (("nominal", "nominal", None, False, True), "REJECTED"),
                 (("nominal", "nominal", "s5e-shape-ratio/1", True, True), "REJECTED"),
                 (("W1", "nominal", None, False, False), "REJECTED"),        # model nominal under another label
                 (("nominal", "ratio_nd", "s5e-shape-ratio/1", True, True), "REJECTED"),  # the nominal label, another model
                 (("W2", "ratio_nd", "s5e-shape-ratio/1", True), "NATIVE"),
                 (("W2", "ratio_nd", "s5n-eavail-ratio/1", True), "REJECTED"),
                 (("W1", "eavail_shape", "s5n-eavail-ratio/1", True), "ADAPTER-I"),
                 (("W1", "eavail_shape", "s5e-shape-ratio/1", True), "REJECTED"),
                 (("A7_x", "f4", "s5p-fine-ratio/1", True), "ADAPTER-II"),
                 (("A7_x", "f4", "s5p-coarse-ratio/1", True), "ADAPTER-II"),
                 (("A7_x", "f4", "s5e-shape-ratio/1", True), "REJECTED"),
                 (("closure_nuwro", "closure", None, False), "UNKNOWN-NOT-COMMITTED"),
                 (("W2", "ratio_nd", None, False), "UNKNOWN-NOT-COMMITTED"),
                 (("closure_nuwro", "closure", "s5e-shape-ratio/1", True), "REJECTED"),
                 (("closure_nuwro", "closure", "pvl-ratio/1", True), "ADAPTER-III"),
                 (("closure_nuwro", "ratio_nd", "pvl-ratio/1", True), "REJECTED"),   # only the closure model
                 (("W2", "closure", "s5p-fine-ratio/1", True), "REJECTED")]
        for args, want in cases:
            with self.subTest(args=args):
                self.assertEqual(a0l.classify(*args), want)


class Family(unittest.TestCase):
    def test_status(self):
        self.assertEqual(a0l.family_status({"a": "NATIVE", "b": "ADAPTER-II"}), "HAS-NATIVE-MEMBER")
        self.assertEqual(a0l.family_status({"a": "NATIVE", "b": "UNKNOWN-NOT-COMMITTED"}), "HAS-NATIVE-MEMBER")
        self.assertEqual(a0l.family_status({"a": "ADAPTER-I", "b": "UNKNOWN-NOT-COMMITTED"}),
                         "NO-NATIVE-MEMBER-UNLESS-UNKNOWN-RESOLVES")
        self.assertEqual(a0l.family_status({"a": "ADAPTER-I", "b": "ADAPTER-II"}), "EMPTY-WITHOUT-ADAPTERS")
        self.assertEqual(a0l.family_status({"a": "REJECTED"}), "EMPTY-WITHOUT-ADAPTERS")
        self.assertEqual(a0l.family_status({"a": "ADAPTER-III", "b": "ADAPTER-I"}), "EMPTY-WITHOUT-ADAPTERS")

    def test_build_set_is_the_amendments(self):
        self.assertEqual({f: list(m) for f, m in a0l.BUILD.items()}, WANT_FAMILY_MEMBERS)


class Regrade(unittest.TestCase):
    """fd_f0_regrade's values come from a fail-closed AST evaluation of its verified bytes, never from an import."""

    def test_values_equal_the_production_import(self):
        r = a0l.regrade_values(REGRADE_SRC)
        out = subprocess.run([sys.executable, "-I", "-c",
                              "import sys, json; sys.path.insert(0, sys.argv[1]); import fd_f0_regrade as f; "
                              "print(json.dumps([list(f.TRUTHS), f.RATIO, f.HYP], sort_keys=True))",
                              str(REPO / "nd-unfolding")], capture_output=True, text=True, check=True).stdout
        import json
        self.assertEqual(json.dumps([list(r.TRUTHS), r.RATIO, r.HYP], sort_keys=True), out.strip())

    def test_a0l_never_imports_regrade(self):
        code = ("import importlib.util, sys; s = importlib.util.spec_from_file_location('a', sys.argv[1]); "
                "m = importlib.util.module_from_spec(s); s.loader.exec_module(m); m.regrade_values(open(sys.argv[2]).read()); "
                "print('fd_f0_regrade' in sys.modules)")
        out = subprocess.run([sys.executable, "-I", "-c", code, str(SRC), str(REPO / "nd-unfolding/fd_f0_regrade.py")],
                             capture_output=True, text=True, env={**os.environ, "A0L_REPO": str(REPO)}).stdout.strip()
        self.assertEqual(out, "False")
        self.assertNotIn("import fd_f0_regrade", SRC.read_text())

    def _refuses(self, truths_expr: str, kind: str):
        src = f'HYP = {{"h": "x"}}\nRATIO = {{"W1": "r"}}\nTRUTHS = ({truths_expr},)\n'
        msg = refusal_of(self, a0l.regrade_values, src)
        self.assertRegex(msg, rf"^regrade AST \(TRUTHS\): {kind} at line 3 is outside the allowlist$")

    def test_refuses_call_other_than_dict(self):
        self._refuses("list()", "Call")

    def test_refuses_dict_with_positional_args(self):
        self._refuses('dict({"a": 1})', "Call")

    def test_refuses_dict_with_kwargs_unpack(self):
        self._refuses('dict(**{"a": 1})', "Call")

    def test_refuses_bare_name(self):
        self._refuses("FOO", "Name")

    def test_refuses_subscript_of_other_name(self):
        self._refuses('HYP["W1"]', "Subscript")

    def test_refuses_subscript_with_nonconstant_key(self):
        src = 'HYP = {}\nRATIO = {("W", "1"): "r"}\nTRUTHS = (RATIO["W", "1"],)\n'
        self.assertRegex(refusal_of(self, a0l.regrade_values, src), r"^regrade AST \(TRUTHS\): Subscript at line 3 is outside the allowlist$")

    def test_refuses_attribute(self):
        self._refuses("os.environ", "Attribute")

    def test_refuses_lambda(self):
        self._refuses("lambda: 1", "Lambda")

    def test_refuses_comprehension(self):
        self._refuses("[x for x in ()]", "ListComp")

    BASE = 'HYP = {"h": "x"}\nRATIO = {"W1": "r"}\nTRUTHS = (RATIO["W1"],)\n'

    def _changed(self, extra: str, why: str, line: int):
        """BASE plus `extra` must refuse with exactly this reason. Each fixture fires one rule only."""
        self.assertEqual(refusal_of(self, a0l.regrade_values, self.BASE + extra + "\n"), f"regrade AST: line {line}: {why}")

    def _accepted(self, src: str):
        try:
            return a0l.regrade_values(src)
        except a0l.Refusal as e:
            self.fail(f"refused source that only reads the names where allowed: {e}")

    # stores, deletes and method calls at the ROOT of any chain, anywhere (function bodies included)
    def test_refuses_augmented_assignment(self):
        self._changed("def f():\n    TRUTHS += ()", "TRUTHS is changed", 4)

    def test_refuses_item_assignment(self):
        self._changed('RATIO["W1"] = "z"', "RATIO is changed", 4)

    def test_refuses_annotated_rebinding(self):
        self._changed("def f():\n    HYP: dict = {}", "HYP is changed", 4)

    def test_refuses_tuple_target(self):
        self._changed("HYP, X = {}, 1", "HYP is changed", 4)

    def test_refuses_delete(self):
        self._changed("def f():\n    del HYP", "HYP is changed", 4)

    def test_refuses_a_nested_store_in_a_function(self):
        self._changed('def f():\n    TRUTHS[0]["ident"]["truth"] = "nominal"', "TRUTHS is changed", 4)

    def test_refuses_a_nested_method_call_in_a_function(self):
        self._changed("def f():\n    TRUTHS[0].update(name=1)", "TRUTHS is changed by a method call", 4)

    def test_refuses_module_level_method_call(self):
        self._changed('RATIO.update(W1="z")', "RATIO is changed by a method call", 4)

    def test_refuses_a_method_call_in_a_function(self):
        self._changed('def f():\n    return RATIO.update(W1="z")', "RATIO is changed by a method call", 4)

    def test_refuses_walrus_inside_the_assignment(self):
        src = 'HYP = {"h": (RATIO := 1)}\nRATIO = {"W1": "r"}\nTRUTHS = (RATIO["W1"],)\n'
        self.assertEqual(refusal_of(self, a0l.regrade_values, src), "regrade AST: line 1: RATIO is changed")

    # other bindings of the names
    def test_refuses_global_in_a_function(self):
        self._changed("def f():\n    global HYP\n    return HYP", "HYP is rebound", 4)

    def test_refuses_an_import_rebinding(self):
        self._changed("def f():\n    from helpers import HYP", "HYP is rebound", 4)

    def test_refuses_a_def_named_like_one(self):
        self._changed("def RATIO():\n    return 1", "RATIO is rebound", 4)

    # module level: reads (aliasing) and calls
    def test_refuses_an_alias_read_at_module_level(self):
        self._changed('hyp = HYP', "HYP is read outside its allowed positions", 4)

    def test_refuses_globals_at_module_level(self):
        self._changed("g = globals()", "globals() is called at module level", 4)

    def test_refuses_calling_a_local_function_at_module_level(self):
        self._changed("def f():\n    return 1\nx = f()", "f() is called at module level", 6)

    def test_refuses_a_store_under_not_main(self):
        self._changed('if __name__ != "__main__":\n    RATIO["W1"] = "z"', "RATIO is changed", 4)

    def test_refuses_a_read_in_a_default(self):
        self._changed("def f(x=HYP):\n    return x", "HYP is read outside its allowed positions", 4)

    def test_refuses_a_module_level_augmented_assignment(self):
        self._changed("X = 1\nX += 1", "a module-level AugAssign statement is outside the allowlist", 5)

    def test_refuses_a_for_at_module_level(self):
        self._changed("for i in ():\n    pass", "a module-level For statement is outside the allowlist", 4)

    def test_refuses_a_decorator(self):
        self._changed("@dec\ndef f():\n    return 1", "the decorator dec runs at module level", 5)

    def test_refuses_calling_a_lambda_at_module_level(self):
        self._changed("g = lambda: 1\nx = g()", "g() is called at module level", 5)

    def test_class_staticmethod_is_allowed(self):
        got = self._accepted(self.BASE + "class C:\n    @staticmethod\n    def g():\n        return 1\n")
        self.assertEqual(got.TRUTHS, ("r",))

    def test_function_bodies_may_read(self):
        got = self._accepted(self.BASE + 'def f():\n    return RATIO["W1"], HYP, TRUTHS\n')
        self.assertEqual(got.TRUTHS, ("r",))

    def test_main_block_is_not_scanned(self):
        got = self._accepted(self.BASE + 'def main():\n    return HYP\nif __name__ == "__main__":\n    main()\n')
        self.assertEqual(got.TRUTHS, ("r",))

    def test_assignment_values_may_read_ratio(self):
        self.assertEqual(self._accepted(self.BASE).TRUTHS, ("r",))

    def test_refuses_same_line_reversal(self):
        src = 'HYP = {}\nTRUTHS = (RATIO["W1"],); RATIO = {"W1": "r"}\n'
        self.assertEqual(refusal_of(self, a0l.regrade_values, src), "regrade AST: TRUTHS is assigned before RATIO, which it reads")

    def test_refuses_truths_before_ratio(self):
        src = 'HYP = {}\nTRUTHS = ()\nRATIO = {}\n'
        self.assertEqual(refusal_of(self, a0l.regrade_values, src), "regrade AST: TRUTHS is assigned before RATIO, which it reads")

    def test_refuses_a_second_assignment(self):
        src = 'HYP = {}\nRATIO = {}\nTRUTHS = ()\nHYP = {"h": "y"}\n'
        self.assertEqual(refusal_of(self, a0l.regrade_values, src), "regrade AST: HYP is assigned twice")

    def test_refuses_a_missing_name(self):
        self.assertEqual(refusal_of(self, a0l.regrade_values, 'HYP = {}\nRATIO = {}\n'), "regrade AST: ['TRUTHS'] not found")

    def test_refuses_an_undefined_ratio_key(self):
        self.assertEqual(refusal_of(self, a0l.regrade_values, 'HYP = {}\nRATIO = {"W1": "r"}\nTRUTHS = (RATIO["W9"],)\n'),
                         "regrade AST (TRUTHS): RATIO['W9'] at line 3 is not defined")

    def test_refuses_an_unhashable_key(self):
        self.assertEqual(refusal_of(self, a0l.regrade_values, 'HYP = {(1, {}): 2}\nRATIO = {}\nTRUTHS = ()\n'),
                         "regrade AST (HYP): an unhashable dict key at line 1")

    def test_refuses_bytes_ellipsis_and_list(self):
        for expr, kind in (('b"x"', "Constant"), ("...", "Constant"), ("[1]", "List"), ("1j", "Constant")):
            with self.subTest(expr=expr):
                self._refuses(expr, kind)

    def test_refuses_dict_unpacking(self):
        msg = refusal_of(self, a0l.regrade_values, 'HYP = {}\nRATIO = {}\nTRUTHS = ({**RATIO},)\n')
        self.assertRegex(msg, r"^regrade AST \(TRUTHS\): dict unpacking at line 3 is outside the allowlist$")


class Spec(unittest.TestCase):
    def test_three_kinds(self):
        ratio, hyp = {"closure_nuwro": "c" * 64}, {"genie_cv": "h" * 64}
        self.assertEqual(a0l.spec_of({"name": "W1", "ident": {"truth": "eavail_shape", "eavail_ratio_sha256": "w"}},
                                     ratio, hyp), ("eavail_shape", "w"))
        self.assertEqual(a0l.spec_of({"name": "closure_nuwro", "product": "x"}, ratio, hyp), ("closure", "c" * 64))
        self.assertEqual(a0l.spec_of({"name": "A7_genie_cv", "d16": "genie_cv"}, ratio, hyp), ("f4", "h" * 64))
        self.assertEqual(refusal_of(self, a0l.spec_of, {"name": "z"}, ratio, hyp), "no model for z")

    def test_real_regrade_mapping(self):
        r = a0l.regrade_values(REGRADE_SRC)
        by = {t["name"]: t for t in r.TRUTHS}
        for name, (model, _, pin) in WANT.items():
            with self.subTest(truth=name):
                self.assertEqual(a0l.spec_of(by[name], r.RATIO, r.HYP), (model, pin))


class Lookup(unittest.TestCase):
    def test_sums_name_resolves_closure_and_floor(self):
        r = a0l.regrade_values(REGRADE_SRC)
        rs = readset.ReadSet(REPO, readset.head(REPO), {a0l.SUMS})
        text = rs.read_pinned(a0l.SUMS, a0l.CODE_PINS[a0l.SUMS]).decode()
        self.assertEqual(a0l.sums_name(r.RATIO["closure_nuwro"], text), "ratios/L-5D-PV/nuwro.json")
        self.assertEqual(a0l.sums_name(r.RATIO["floor"], text), "ratios/L-5D-PV/tune_v1.json")
        self.assertIsNone(a0l.sums_name("0" * 64, text))


def _survey_inputs(extra=frozenset()):
    rs = readset.ReadSet(REPO, readset.head(REPO), {readset.MANIFEST_REL, a0l.SUMS, *extra})
    sums_text = rs.read_pinned(a0l.SUMS, a0l.CODE_PINS[a0l.SUMS]).decode()
    return rs, rs.load_manifest(a0l.MANIFEST_SHA256), sums_text


def _regrade_with(change):
    r = a0l.regrade_values(REGRADE_SRC)
    truths = [dict(t, ident=dict(t["ident"])) if "ident" in t else dict(t) for t in r.TRUTHS]
    change(truths)
    return a0l.Regrade(tuple(truths), dict(r.RATIO), dict(r.HYP))


class Nominal(unittest.TestCase):
    """Nominal is judged by its label, model and pin together, through survey(), with a per-truth verdict."""

    def setUp(self):
        if not readset.clean(REPO, a0l.CLEAN_PATHSPECS):
            self.skipTest("tracked changes present")

    def test_pinned_nominal_is_rejected_via_survey(self):
        def pin_nominal(ts):
            next(t for t in ts if t["name"] == "nominal")["ident"]["eavail_ratio_sha256"] = "a" * 64
        rs, m, sums = _survey_inputs()
        try:
            rec = a0l.survey(_regrade_with(pin_nominal), rs, m, sums)
        except Exception as e:  # noqa: BLE001
            self.fail(f"survey raised instead of a per-truth verdict: {type(e).__name__}: {e}")
        self.assertEqual(rec["truths"]["nominal"]["verdict"], "REJECTED")

    def test_nominal_model_under_another_label_is_rejected(self):
        def w1_as_nominal(ts):
            w1 = next(t for t in ts if t["name"] == "W1")
            w1["ident"]["truth"], w1["ident"]["eavail_ratio_sha256"] = "nominal", None
        rs, m, sums = _survey_inputs()
        try:
            rec = a0l.survey(_regrade_with(w1_as_nominal), rs, m, sums)
        except Exception as e:  # noqa: BLE001
            self.fail(f"survey raised instead of a per-truth verdict: {type(e).__name__}: {e}")
        self.assertEqual(rec["truths"]["W1"]["verdict"], "REJECTED")


class Controls(unittest.TestCase):
    def setUp(self):
        if not readset.clean(REPO, a0l.CLEAN_PATHSPECS):
            self.skipTest("tracked changes present")

    def test_pass_on_the_bound_inputs(self):
        rs = readset.ReadSet(REPO, readset.head(REPO), a0l.STATIC_ALLOW)
        self.assertEqual(a0l.controls(rs)["amendment_sha256"], a0l.AMENDMENT_SHA256)

    def _refuses(self, attr, value, pattern):
        old = getattr(a0l, attr)
        setattr(a0l, attr, value)
        try:
            rs = readset.ReadSet(REPO, readset.head(REPO), a0l.STATIC_ALLOW | set(getattr(a0l, "CODE_PINS")))
            self.assertRegex(refusal_of(self, a0l.controls, rs), pattern)
        finally:
            setattr(a0l, attr, old)

    def test_blind_refuses_another_amendment(self):
        self._refuses("AMENDMENT_SHA256", "0" * 64, "^C-BLIND: ")

    def test_pin_refuses_a_changed_input(self):
        self._refuses("CODE_PINS", {**a0l.CODE_PINS, "nd-unfolding/fd_1b_toys.py": "0" * 64}, "^C-PIN: ")

    def test_pin_covers_the_native_install(self):
        for rel in ("nd-unfolding/s5e_candidate.py", "nd-unfolding/s5e_deform.py"):
            with self.subTest(rel=rel):
                self.assertIn(rel, a0l.CODE_PINS)
                self._refuses("CODE_PINS", {**a0l.CODE_PINS, rel: "0" * 64}, f"^C-PIN: {rel}")

    def test_cap_refuses_a_missing_capability(self):
        self._refuses("CAPABILITY", {"nd-unfolding/s5n_pseudo.py": ("no such line in the file",)}, "^C-CAP: ")

    def test_cap_names_install_ratio_truth_schema_check(self):
        self.assertIn('if r is None or r.get("schema") != "s5e-shape-ratio/1":',
                      a0l.CAPABILITY["nd-unfolding/s5e_deform.py"])
        self.assertIn('    s5e_deform.install_ratio_truth(s5n_pseudo)', a0l.CAPABILITY["nd-unfolding/s5e_candidate.py"])

    def test_cap_names_the_pvl_loader(self):
        """v2.3: ADAPTER-III rests on pvl_lib's pinned pvl-ratio/1 loader."""
        pvl = "nd-unfolding/pv-ladder/pvl_lib.py"
        self.assertIn(pvl, a0l.CODE_PINS)
        self.assertEqual(set(a0l.CAPABILITY.get(pvl, ())),
                         {'RATIO_SCHEMA = "pvl-ratio/1"', "def row_weight(gen, names, ratio, pass_truth):"})
        self._refuses("CODE_PINS", {**a0l.CODE_PINS, pvl: "0" * 64}, f"^C-PIN: {pvl}")

    def test_clean_pathspecs_are_the_running_code(self):
        self.assertEqual(a0l.CLEAN_PATHSPECS, ("nd-unfolding", AMENDA_REL))

    def test_clean_refuses_a_dirty_tree(self):
        old = readset.clean
        readset.clean = lambda repo, pathspecs: False
        try:
            self.assertRegex(refusal_of(self, a0l.controls, readset.ReadSet(REPO, readset.head(REPO), a0l.STATIC_ALLOW)),
                             "^C-CLEAN: ")
        finally:
            readset.clean = old

    def _run_with(self, name, fake):
        old = getattr(readset, name)
        setattr(readset, name, fake)
        try:
            return refusal_of(self, a0l.run)
        finally:
            setattr(readset, name, old)

    def test_end_clean_refuses_a_tree_dirtied_during_the_run(self):
        calls = []

        def clean(repo, pathspecs):
            calls.append(1)
            return len(calls) == 1      # clean at the start, dirty at the end
        self.assertEqual(self._run_with("clean", clean), "C-CLEAN: the tree or HEAD changed during the run")

    def test_end_head_check_refuses_a_moved_head(self):
        real = readset.head
        calls = []

        def head(repo):
            calls.append(1)
            return real(repo) if len(calls) == 1 else "0" * 40
        self.assertEqual(self._run_with("head", head), "C-CLEAN: the tree or HEAD changed during the run")

    def test_run_refuses_an_unread_allowlisted_path(self):
        old = a0l.STATIC_ALLOW
        a0l.STATIC_ALLOW = old | {"AGENTS.md"}
        try:
            self.assertRegex(refusal_of(self, a0l.run), r"^the read set .* is not the allowlist")
        finally:
            a0l.STATIC_ALLOW = old

    def test_unpinned_truth_with_a_manifest_ratio_is_refused(self):
        def w2_unpinned(ts):
            next(t for t in ts if t["name"] == "W2")["ident"]["eavail_ratio_sha256"] = None
        rs, m, sums = _survey_inputs()
        self.assertEqual(refusal_of(self, a0l.survey, _regrade_with(w2_unpinned), rs, m, sums),
                         "W2: no pin in fd_f0_regrade, but a ratio in the manifest")

    def test_nominal_with_a_manifest_ratio_is_rejected(self):
        rs, m, sums = _survey_inputs()
        m = dict(m, nominal=("docs/orchestration/state/s5e/w2-genie-mec-over-cv-eavailW.json", "a" * 64))
        rec = a0l.survey(a0l.regrade_values(REGRADE_SRC), rs, m, sums)
        self.assertEqual(rec["truths"]["nominal"]["verdict"], "REJECTED")

    def test_manifest_pin_must_agree_with_regrade(self):
        def w2_pin(ts):
            next(t for t in ts if t["name"] == "W2")["ident"]["eavail_ratio_sha256"] = "b" * 64
        rs, m, sums = _survey_inputs()
        msg = refusal_of(self, a0l.survey, _regrade_with(w2_pin), rs, m, sums)
        self.assertRegex(msg, "^W2: the manifest's sha256 [0-9a-f]{64} is not fd_f0_regrade's pin b{64}$")


class Boundary(unittest.TestCase):
    """The read boundary, asserted directly (not through run()): the static allowlist is exactly the pinned set, every
    entry is a canonical in-repo path, no entry is under any denylist family, and survey() reads only the manifest's
    ratio paths. Each denylist family has its own test."""

    def test_guard_refuses_git_operands_outside_the_contract(self):
        cases = {"another commit": ["show", "0" * 40 + ":" + readset.MANIFEST_REL],
                 "an unallowlisted path": ["show", EXPECT_HEAD + ":AGENTS.md"],
                 "a repository-wide status": ["status", "--porcelain", "--untracked-files=no"],
                 "another repository": None}
        for why, rest in cases.items():
            with self.subTest(case=why):
                argv = (["git", "--no-replace-objects", "-C", str(REPO), *rest] if rest else
                        ["git", "--no-replace-objects", "-C", "/tmp", "rev-parse", "HEAD"])
                self.assertFalse(git_ok(argv))
        self.assertTrue(git_ok(["git", "--no-replace-objects", "-C", str(REPO), "show", EXPECT_HEAD + ":" + readset.MANIFEST_REL]))

    def test_static_allowlist_is_exactly_the_pinned_set(self):
        self.assertEqual(set(a0l.STATIC_ALLOW), WANT_STATIC_ALLOW)

    def test_static_allowlist_paths_are_inside_repo(self):
        for p in a0l.STATIC_ALLOW:
            with self.subTest(path=p):
                self.assertFalse(p.startswith(("/", "~", "..")) or ".." in Path(p).parts, f"{p!r} is not a plain in-repo path")
                self.assertIsNone(readset.denied(p))

    def test_survey_reads_only_manifest_paths(self):
        """survey() under the guard, with a ReadSet whose allowlist also admits AGENTS.md: an extra read through the
        ReadSet succeeds, so only this test's comparison of the read log can catch it."""
        if not readset.clean(REPO, a0l.CLEAN_PATHSPECS):
            self.skipTest("tracked changes present")
        rs, m, sums = _survey_inputs(extra={"AGENTS.md"})
        before = len(rs.log)
        regrade = a0l.regrade_values(REGRADE_SRC)
        with Guard(extra={"AGENTS.md"}) as g:
            a0l.survey(regrade, rs, m, sums)
        self.assertEqual(g.hits, [])
        self.assertEqual(sorted(rs.log[before:]), sorted(r for r, _ in m.values() if r))


def _family_test(k: int, prefix: str):
    def test(self):
        hits = [p for p in a0l.STATIC_ALLOW if p.startswith(prefix)]
        self.assertEqual(hits, [], f"the static allowlist names a path under denylist family {k} ({prefix})")
    return test


for _k, _p in enumerate(readset.DENY_PREFIXES):
    setattr(Boundary, f"test_allowlist_excludes_deny_family_{_k}", _family_test(_k, _p))


class Survey(unittest.TestCase):
    """The full run under the guard: the whole per-truth record, the family result, and the exact read set."""

    @classmethod
    def setUpClass(cls):
        if not readset.clean(REPO, a0l.CLEAN_PATHSPECS):
            raise unittest.SkipTest("tracked changes present")
        if os.environ.get("A0L_NO_SURVEY"):  # the mutant runner's second pass: kills must not depend on run()
            raise unittest.SkipTest("A0L_NO_SURVEY set")
        cls.rec, cls.hits, cls.error = run_guarded()

    def setUp(self):
        if self._testMethodName not in ("test_run_completes", "test_no_read_bypasses_readset") and self.rec is None:
            self.fail(f"the run did not complete ({self.error}; guard hits: {self.hits})")

    def test_run_completes(self):
        self.assertIsNone(self.error)
        self.assertIsNotNone(self.rec)

    def test_no_read_bypasses_readset(self):
        self.assertEqual(self.hits, [])

    def test_full_record(self):
        for name, (model, schema, pin) in WANT.items():
            with self.subTest(truth=name):
                t = self.rec["truths"][name]
                self.assertEqual((t["model"], t["schema"], t["pin_sha256"], t["verdict"]),
                                 (model, schema, pin, WANT_VERDICT[name]))
        self.assertEqual({f: s["status"] for f, s in self.rec["families"].items()}, WANT_FAMILY)
        self.assertEqual({f: list(s["members"]) for f, s in self.rec["families"].items()}, WANT_FAMILY_MEMBERS)
        self.assertEqual(self.rec["families_without_native_member"], ["GiBUU"])
        self.assertEqual(self.rec["truths"]["closure_nuwro"]["sums_name"], "ratios/L-5D-PV/nuwro.json")
        self.assertEqual(self.rec["schema"], "fdbias-a0l/3")

    def test_paths_are_the_manifests(self):
        rs = readset.ReadSet(REPO, readset.head(REPO), {readset.MANIFEST_REL})
        m = rs.load_manifest(a0l.MANIFEST_SHA256)
        got = {n: t["committed_paths"] for n, t in self.rec["truths"].items()}
        self.assertEqual(got, {n: ([m[n][0]] if m.get(n, (None,))[0] else []) for n in WANT_VERDICT})

    def test_read_set_is_exactly_the_allowlist(self):
        rs = readset.ReadSet(REPO, readset.head(REPO), {readset.MANIFEST_REL})
        want = set(WANT_STATIC_ALLOW) | set(readset.manifest_paths(rs.read(readset.MANIFEST_REL)))
        self.assertEqual(len(want), 10 + 10)  # v2.3: the amendment, the manifest, 8 pins; 10 ratio paths (closure_nuwro's added)
        self.assertEqual(sorted(self.rec["read_set"]), sorted(want))
        self.assertEqual(len(self.rec["read_set"]), len(set(self.rec["read_set"])))

    def test_read_set_avoids_every_denied_prefix(self):
        for rel in self.rec["read_set"]:
            with self.subTest(rel=rel):
                self.assertIsNone(readset.denied(rel))
                self.assertFalse(rel.startswith(readset.DENY_PREFIXES))
        self.assertNotIn("docs/orchestration/state/2d-closeout/covfix-20261122/COVFIX-DECLARATION.md", self.rec["read_set"])
        self.assertFalse(any("/reads/" in r and "covfix-" in r for r in self.rec["read_set"]))

    def test_record_commit_is_head(self):
        self.assertEqual(self.rec["controls"]["head"], readset.head(REPO))


if __name__ == "__main__":
    unittest.main(verbosity=2)
