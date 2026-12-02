"""Tests for a0l.py v2 (FDBIAS Amendment A step A0-L). Each case has an expected value. Run: python3 -I test_a0l.py
Set A0L_MODULE to test another copy of a0l.py (the mutant runner). The tests need a clean tree at a commit that holds
the manifest and readset.py (they read with git show at HEAD)."""
import builtins
import importlib.util
import io
import os
import site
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

# the expected survey (A0-L v1 record b5d82620, whose verdicts the director ruled stand; both read families agreed)
WANT_VERDICT = {"nominal": "NATIVE", "A7_mnvtune": "ADAPTER-II", "W2": "NATIVE", "A7_genie_mec": "ADAPTER-II",
                "A7_genie_cv": "ADAPTER-II", "W1": "ADAPTER-I", "W3": "NATIVE", "A7_nuwro": "ADAPTER-II",
                "closure_nuwro": "UNKNOWN-NOT-COMMITTED", "stage0c_gibuu": "ADAPTER-I", "A7_gibuu": "ADAPTER-II"}
WANT_FAMILY = {"GENIE": "HAS-NATIVE-MEMBER", "NuWro": "HAS-NATIVE-MEMBER", "GiBUU": "EMPTY-WITHOUT-ADAPTERS"}
WANT_FAMILY_MEMBERS = {"GENIE": ["nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv"],
                       "NuWro": ["W1", "W3", "A7_nuwro", "closure_nuwro"], "GiBUU": ["stage0c_gibuu", "A7_gibuu"]}
SAFE_ROOTS = tuple(str(Path(p).resolve()) for p in {sys.prefix, sys.base_prefix, *site.getsitepackages()})


class NoDirectReads:
    """During the block, any read-mode open() outside the interpreter's own trees raises (and is recorded) before the
    filesystem is touched. Imports use io.open_code and are unaffected."""

    def __enter__(self):
        self.hits, self.saved = [], (builtins.open, io.open)
        real = builtins.open

        def guarded(file, mode="r", *a, **k):
            p = str(file)
            if isinstance(file, int):  # a file descriptor (subprocess pipes), not a path
                return real(file, mode, *a, **k)
            if not any(m in str(mode) for m in "wax") and not str(Path(os.path.abspath(os.path.expanduser(p)))).startswith(SAFE_ROOTS):
                self.hits.append(p)
                raise PermissionError(f"direct read of {p} outside readset")
            return real(file, mode, *a, **k)

        builtins.open = io.open = guarded
        return self

    def __exit__(self, *exc):
        builtins.open, io.open = self.saved
        return False


def run_guarded():
    refusal = None
    with NoDirectReads() as g:
        try:
            rec = a0l.run()
        except PermissionError:
            rec = None
        except a0l.Refusal as e:
            rec, refusal = None, str(e)
    return rec, g.hits, refusal


class Classify(unittest.TestCase):
    def test_table(self):
        cases = [(("nominal", None, False, False), "NATIVE"),
                 (("nominal", None, False, True), "REJECTED"),
                 (("nominal", "s5e-shape-ratio/1", True, True), "REJECTED"),
                 (("ratio_nd", "s5e-shape-ratio/1", True), "NATIVE"),
                 (("ratio_nd", "s5n-eavail-ratio/1", True), "REJECTED"),
                 (("eavail_shape", "s5n-eavail-ratio/1", True), "ADAPTER-I"),
                 (("eavail_shape", "s5e-shape-ratio/1", True), "REJECTED"),
                 (("f4", "s5p-fine-ratio/1", True), "ADAPTER-II"),
                 (("f4", "s5p-coarse-ratio/1", True), "ADAPTER-II"),
                 (("f4", "s5e-shape-ratio/1", True), "REJECTED"),
                 (("closure", None, False), "UNKNOWN-NOT-COMMITTED"),
                 (("ratio_nd", None, False), "UNKNOWN-NOT-COMMITTED"),
                 (("closure", "s5e-shape-ratio/1", True), "REJECTED")]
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

    def test_build_set_is_the_amendments(self):
        self.assertEqual({f: list(m) for f, m in a0l.BUILD.items()}, WANT_FAMILY_MEMBERS)


class Spec(unittest.TestCase):
    def test_three_kinds(self):
        ratio, hyp = {"closure_nuwro": "c" * 64}, {"genie_cv": "h" * 64}
        self.assertEqual(a0l.spec_of({"name": "W1", "ident": {"truth": "eavail_shape", "eavail_ratio_sha256": "w"}},
                                     ratio, hyp), ("eavail_shape", "w"))
        self.assertEqual(a0l.spec_of({"name": "closure_nuwro", "product": "x"}, ratio, hyp), ("closure", "c" * 64))
        self.assertEqual(a0l.spec_of({"name": "A7_genie_cv", "d16": "genie_cv"}, ratio, hyp), ("f4", "h" * 64))
        with self.assertRaisesRegex(a0l.Refusal, "^no model for z$"):
            a0l.spec_of({"name": "z"}, ratio, hyp)

    def test_real_regrade_mapping(self):
        r = a0l.load_regrade()
        by = {t["name"]: t for t in r.TRUTHS}
        self.assertEqual(a0l.spec_of(by["W2"], r.RATIO, r.HYP), ("ratio_nd", r.RATIO["W2"]))
        self.assertEqual(a0l.spec_of(by["stage0c_gibuu"], r.RATIO, r.HYP), ("eavail_shape", r.RATIO["gibuu"]))
        self.assertEqual(a0l.spec_of(by["closure_nuwro"], r.RATIO, r.HYP), ("closure", r.RATIO["closure_nuwro"]))
        self.assertEqual(a0l.spec_of(by["A7_gibuu"], r.RATIO, r.HYP), ("f4", r.HYP["gibuu_cv"]))
        self.assertEqual(a0l.spec_of(by["nominal"], r.RATIO, r.HYP), ("nominal", None))


class Lookup(unittest.TestCase):
    def test_sums_name_resolves_closure_and_floor(self):
        r = a0l.load_regrade()
        rs = readset.ReadSet(REPO, readset.head(REPO), {a0l.SUMS})
        text = rs.read_pinned(a0l.SUMS, a0l.CODE_PINS[a0l.SUMS]).decode()
        self.assertEqual(a0l.sums_name(r.RATIO["closure_nuwro"], text), "ratios/L-5D-PV/nuwro.json")
        self.assertEqual(a0l.sums_name(r.RATIO["floor"], text), "ratios/L-5D-PV/tune_v1.json")
        self.assertIsNone(a0l.sums_name("0" * 64, text))


class Controls(unittest.TestCase):
    def setUp(self):
        if not readset.clean(REPO):
            self.skipTest("tracked changes present")

    def test_pass_on_the_bound_inputs(self):
        rs = readset.ReadSet(REPO, readset.head(REPO), a0l.STATIC_ALLOW)
        self.assertEqual(a0l.controls(rs)["amendment_sha256"], a0l.AMENDMENT_SHA256)

    def _refuses(self, attr, value, pattern):
        old = getattr(a0l, attr)
        setattr(a0l, attr, value)
        try:
            rs = readset.ReadSet(REPO, readset.head(REPO), a0l.STATIC_ALLOW | set(getattr(a0l, "CODE_PINS")))
            with self.assertRaisesRegex(a0l.Refusal, pattern):
                a0l.controls(rs)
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

    def test_clean_refuses_a_dirty_tree(self):
        old = readset.clean
        readset.clean = lambda repo: False
        try:
            with self.assertRaisesRegex(a0l.Refusal, "^C-CLEAN: "):
                a0l.controls(readset.ReadSet(REPO, readset.head(REPO), a0l.STATIC_ALLOW))
        finally:
            readset.clean = old


AMENDA_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
# the expected static allowlist, written out independently of a0l.py: the amendment, the manifest, and the 7 pinned files
WANT_STATIC_ALLOW = {
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/AMENDMENT-A-DRAFT-20261202.md",
    f"{AMENDA_REL}/manifest/ratio_manifest.tsv",
    "nd-unfolding/fd_1b_toys.py", "nd-unfolding/s5n_pseudo.py", "nd-unfolding/fd_f0_regrade.py",
    "nd-unfolding/s5e_candidate.py", "nd-unfolding/s5e_deform.py", "nd-unfolding/pv-ladder/prep-SHA256SUMS",
    f"{AMENDA_REL}/manifest/readset.py",
}


class Boundary(unittest.TestCase):
    """The read boundary, asserted directly (not through run()): the static allowlist is exactly the pinned set, every
    entry is a plain in-repo path, no entry is under any denylist family, and survey() reads only the manifest's ratio
    paths. Each denylist family has its own test."""

    def test_static_allowlist_is_exactly_the_pinned_set(self):
        self.assertEqual(set(a0l.STATIC_ALLOW), WANT_STATIC_ALLOW)

    def test_static_allowlist_paths_are_inside_repo(self):
        for p in a0l.STATIC_ALLOW:
            with self.subTest(path=p):
                self.assertFalse(p.startswith(("/", "~", "..")) or ".." in Path(p).parts, f"{p!r} is not a plain in-repo path")

    def test_survey_reads_only_manifest_paths(self):
        if not readset.clean(REPO):
            self.skipTest("tracked changes present")
        rs = readset.ReadSet(REPO, readset.head(REPO), {readset.MANIFEST_REL, a0l.SUMS})
        sums_text = rs.read_pinned(a0l.SUMS, a0l.CODE_PINS[a0l.SUMS]).decode()
        m = rs.load_manifest(a0l.MANIFEST_SHA256)
        before = len(rs.log)
        a0l.survey(a0l.load_regrade(), rs, m, sums_text)
        self.assertEqual(sorted(rs.log[before:]), sorted(r for r, _ in m.values() if r))


def _family_test(k: int, prefix: str):
    def test(self):
        hits = [p for p in a0l.STATIC_ALLOW if p.startswith(prefix)]
        self.assertEqual(hits, [], f"the static allowlist names a path under denylist family {k} ({prefix})")
    return test


for _k, _p in enumerate(readset.DENY_PREFIXES):
    setattr(Boundary, f"test_allowlist_excludes_deny_family_{_k}", _family_test(_k, _p))


class Survey(unittest.TestCase):
    """The full run, under the direct-read guard: the whole per-truth and family result, and the exact read set."""

    @classmethod
    def setUpClass(cls):
        if not readset.clean(REPO):
            raise unittest.SkipTest("tracked changes present")
        if os.environ.get("A0L_NO_SURVEY"):  # the mutant runner's second pass: kills must not depend on run()
            raise unittest.SkipTest("A0L_NO_SURVEY set")
        cls.rec, cls.hits, cls.refusal = run_guarded()

    def setUp(self):
        if self._testMethodName not in ("test_run_completes", "test_no_read_bypasses_readset") and self.rec is None:
            self.fail(f"the run did not complete (refusal: {self.refusal}; direct reads: {self.hits})")

    def test_run_completes(self):
        self.assertIsNone(self.refusal)
        self.assertIsNotNone(self.rec)

    def test_no_read_bypasses_readset(self):
        self.assertEqual(self.hits, [])

    def test_full_result(self):
        self.assertEqual({n: t["verdict"] for n, t in self.rec["truths"].items()}, WANT_VERDICT)
        self.assertEqual({f: s["status"] for f, s in self.rec["families"].items()}, WANT_FAMILY)
        self.assertEqual({f: list(s["members"]) for f, s in self.rec["families"].items()}, WANT_FAMILY_MEMBERS)
        self.assertEqual(self.rec["families_without_native_member"], ["GiBUU"])
        self.assertEqual(self.rec["truths"]["closure_nuwro"]["sums_name"], "ratios/L-5D-PV/nuwro.json")

    def test_paths_are_the_manifests(self):
        rs = readset.ReadSet(REPO, readset.head(REPO), {readset.MANIFEST_REL})
        m = rs.load_manifest(a0l.MANIFEST_SHA256)
        got = {n: t["committed_paths"] for n, t in self.rec["truths"].items()}
        self.assertEqual(got, {n: ([m[n][0]] if m.get(n, (None,))[0] else []) for n in WANT_VERDICT})

    def test_read_set_is_exactly_the_allowlist(self):
        rs = readset.ReadSet(REPO, readset.head(REPO), {readset.MANIFEST_REL})
        want = set(a0l.STATIC_ALLOW) | set(readset.manifest_paths(rs.read(readset.MANIFEST_REL)))
        self.assertEqual(len(want), 9 + 9)  # amendment, manifest, 7 pinned code/sums files; 9 ratio files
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
