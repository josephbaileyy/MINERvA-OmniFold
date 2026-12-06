"""Tests for readset.py (the A0-L v2 / adapter v2 read layer). Each case has an expected value. Run: python3 -I test_readset.py
Set READSET_MODULE to test another copy (the mutant runner). Denied and outside paths here are never read: readset
must refuse them before git runs, and a test fails if git ever ran for one (the log stays empty)."""
import importlib.util
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("READSET_MODULE", HERE / "readset.py"))
spec = importlib.util.spec_from_file_location("readset_under_test", SRC)
readset = importlib.util.module_from_spec(spec)
spec.loader.exec_module(readset)
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
HEAD = readset.head(REPO)
AMENDA = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
# Deny and Outside cases read against an EMPTY COMMIT in a throwaway repository: if a mutant lets a refused path
# through, git finds nothing, so no banned or outside bytes are ever read, and the test still fails on the refusal.
_EMPTY_DIR = tempfile.mkdtemp(prefix="readset-empty.")
_GENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
_GENV.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.invalid", "GIT_COMMITTER_NAME": "t",
              "GIT_COMMITTER_EMAIL": "t@t.invalid"})
subprocess.run(["git", "-C", _EMPTY_DIR, "init", "-q"], check=True, env=_GENV)
subprocess.run(["git", "-C", _EMPTY_DIR, "-c", "core.hooksPath=/dev/null", "commit", "-q", "--allow-empty", "-m", "e"],
               check=True, env=_GENV)
EMPTY_REPO = Path(_EMPTY_DIR)
EMPTY_COMMIT = subprocess.run(["git", "-C", _EMPTY_DIR, "rev-parse", "HEAD"], capture_output=True, text=True, check=True,
                              env=_GENV).stdout.strip()


def tearDownModule():
    """The module-level throwaway repository is removed when the module's tests end."""
    shutil.rmtree(_EMPTY_DIR, ignore_errors=True)


def allowlisted(rs, paths):
    """Force paths into a ReadSet's allowlist (the tests' only bypass of the read-only attribute)."""
    object.__setattr__(rs, "_allow", frozenset(paths))
    return rs
MANIFEST_SHA256 = "33cf9d5fda1bee1dd44ca5621c66120710b9cbb205339e82bf50623e71a3af9b"  # v2.3 (closure_nuwro added)
# the director's denylist of 2026-12-02, as an independent expected value: one probe per family
FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/"
FAMILIES = {
    "receipts-cov2d": FD + "receipts-cov2d/x.json",
    "t2a": FD + "tier2-20261110/t2a/x.json",
    "regrade-": FD + "regrade-x/x.json",
    "COV2D-": "docs/orchestration/state/measurement-paper/5d-community-20261024/COV2D-X.md",
    "ibu-coverage-p-": FD + "ibu-coverage-p-20261128/x.json",
    "ibu-coverage-f-": FD + "ibu-coverage-f-20261128/x.json",
    "COVFIX-DECLARATION": "docs/orchestration/state/2d-closeout/covfix-20261122/COVFIX-DECLARATION.md",
    "covfix-reads": "docs/orchestration/state/2d-closeout/covfix-20261122/reads/x.md",
    "2d-unfolding-cov2d": "2d-unfolding/cov2d/x.py",
    "g2r-integration": "docs/orchestration/state/2d-closeout/stageF/methods/g2r-integration/x.json",
}
OUTSIDE = ("/Users/josephbailey/ibucov-data/x", "~/ibucov-data/x", "../ibucov-data/x", "nd-unfolding/../../x",
           "/etc/hosts", "", "nd-unfolding\\fd_1b_toys.py")


class Deny(unittest.TestCase):
    def test_each_family_is_refused(self):
        for fam, probe in FAMILIES.items():
            with self.subTest(family=fam):
                self.assertRegex(readset.denied(probe) or "", "denylisted prefix")
                rs = allowlisted(readset.ReadSet(EMPTY_REPO, EMPTY_COMMIT, set()), {probe})  # refused even when allowlisted
                with self.assertRaisesRegex(readset.Refusal, "denylisted prefix"):
                    rs.read(probe)
                self.assertEqual(rs.log, [])

    def test_ten_families(self):
        self.assertEqual(len(readset.DENY_PREFIXES), 10)
        self.assertRegex(readset.DENY_SOURCE, "^the director, 2026-12-02")

    def test_allowed_inputs_are_not_denied(self):
        for rel in ("nd-unfolding/fd_f0_regrade.py", "nd-unfolding/fd_1b_toys.py", readset.MANIFEST_REL,
                    "docs/orchestration/state/s5e/w2-genie-mec-over-cv-eavailW.json"):
            with self.subTest(rel=rel):
                self.assertIsNone(readset.denied(rel))


class Outside(unittest.TestCase):
    def test_outside_paths_are_refused_unread(self):
        for p in OUTSIDE:
            with self.subTest(path=p):
                self.assertRegex(readset.denied(p) or "", "not a plain path inside the repository")
                rs = allowlisted(readset.ReadSet(EMPTY_REPO, EMPTY_COMMIT, set()), {p})
                with self.assertRaisesRegex(readset.Refusal, "not a plain path inside the repository"):
                    rs.read(p)
                self.assertEqual(rs.log, [])


class Canonical(unittest.TestCase):
    def test_noncanonical_spellings_are_refused(self):
        rel = readset.MANIFEST_REL
        for p in ("./" + rel, rel.replace("/", "//", 1), rel + "/", rel.replace("/manifest/", "/manifest/./"), ".",
                  "nd-unfolding/."):
            with self.subTest(path=p):
                self.assertRegex(readset.denied(p) or "", "not a canonical repository path")
                with self.assertRaisesRegex(readset.Refusal, "not a canonical repository path"):
                    readset.ReadSet(EMPTY_REPO, EMPTY_COMMIT, {p})


class NoGitBeforeRefusal(unittest.TestCase):
    """A refused read must not invoke git at all (the check precedes the subprocess)."""

    def test_refusals_never_call_git(self):
        calls = []
        real = readset.subprocess.run
        sets = [allowlisted(readset.ReadSet(EMPTY_REPO, EMPTY_COMMIT, set()), {p} if p != "AGENTS.md" else set())
                for p in [FAMILIES["ibu-coverage-p-"], "~/ibucov-data/x", "AGENTS.md"]]

        def counting(*a, **k):
            calls.append(a[0] if a else k.get("args"))
            return real(*a, **k)

        readset.subprocess.run = counting
        try:
            for rs, p in zip(sets, [FAMILIES["ibu-coverage-p-"], "~/ibucov-data/x", "AGENTS.md"]):
                with self.assertRaises(readset.Refusal):
                    rs.read(p)
        finally:
            readset.subprocess.run = real
        self.assertEqual(calls, [], f"git ran before a refusal: {calls}")


class FixedCommit(unittest.TestCase):
    """Reads come from the commit given, not HEAD: amendA/a0l/a0l.py at b00fac6e is v1 (7f7e1c48), not HEAD's v2."""

    def test_reads_use_the_given_commit(self):
        rel = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0l/a0l.py"
        rs = readset.ReadSet(REPO, "b00fac6efe524f026fb4c1b973dca60f46d3b59a", {rel})
        got = readset.sha256(rs.read(rel))
        self.assertEqual(got, "7f7e1c48ceb24cd10cf7ea79135db31865801db71cb1a8e0dc01d36d277f85ad")


class GitHygiene(unittest.TestCase):
    """The commit is a full object id; git ignores replacement objects and inherited GIT_* variables."""

    def test_commit_must_be_a_full_object_id(self):
        for bad in ("HEAD", HEAD[:12], "-p", HEAD + "\n", HEAD.upper(), None):
            with self.subTest(commit=bad):
                try:
                    readset.ReadSet(REPO, bad, {readset.MANIFEST_REL})
                except readset.Refusal as e:
                    self.assertRegex(str(e), "^the commit must be a full 40-hex object id")
                except Exception as e:   # a crash in place of the refusal is a FAILURE here, not an ERROR
                    self.fail(f"{bad!r}: {type(e).__name__} instead of the refusal: {e}")
                else:
                    self.fail(f"{bad!r} was accepted")

    def test_inherited_git_variables_are_ignored(self):
        saved = {k: os.environ.get(k) for k in ("GIT_DIR", "GIT_OBJECT_DIRECTORY")}
        os.environ["GIT_DIR"] = "/nonexistent-git-dir"
        os.environ["GIT_OBJECT_DIRECTORY"] = "/nonexistent-objects"
        try:
            try:
                rs = readset.ReadSet(REPO, HEAD, {readset.MANIFEST_REL})
                got = readset.sha256(rs.read(readset.MANIFEST_REL))
            except readset.Refusal as e:
                self.fail(f"an inherited GIT_* variable redirected the read: {e}")
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.assertEqual(got, MANIFEST_SHA256)

    def test_replacement_objects_are_ignored(self):
        """In a throwaway repository, `git replace` swaps a committed blob for another; the read returns the original."""
        with tempfile.TemporaryDirectory() as td:
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            env.update({"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.invalid", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t.invalid"})

            def g(*a):
                return subprocess.run(["git", "-C", td, *a], capture_output=True, text=True, check=True, env=env).stdout.strip()
            g("init", "-q")
            Path(td, "x.txt").write_text("original\n")
            g("add", "x.txt")
            g("-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "x")
            commit = g("rev-parse", "HEAD")
            old = g("rev-parse", "HEAD:x.txt")
            Path(td, "y.txt").write_text("replaced\n")
            new = g("hash-object", "-w", "y.txt")
            g("replace", old, new)
            self.assertEqual(g("show", f"{commit}:x.txt"), "replaced")   # the fixture works: plain git sees the swap
            got = readset.ReadSet(Path(td), commit, {"x.txt"}).read("x.txt")
        self.assertEqual(got, b"original\n")


class CommitIdentity(unittest.TestCase):
    def test_tree_object_refused(self):
        with self.assertRaisesRegex(readset.Refusal, f"^{EMPTY_TREE} is not a commit object"):
            readset.ReadSet(REPO, EMPTY_TREE, {readset.MANIFEST_REL})

    def test_commit_and_allow_are_read_only(self):
        rs = readset.ReadSet(REPO, HEAD, {readset.MANIFEST_REL})
        for attr in ("commit", "allow", "_commit", "_allow", "repo"):
            with self.subTest(attr=attr):
                with self.assertRaises(AttributeError):
                    setattr(rs, attr, "0" * 40)
        self.assertEqual((rs.commit, rs.allow), (HEAD, frozenset({readset.MANIFEST_REL})))


class Clean(unittest.TestCase):
    """C-CLEAN runs git status limited to its pathspecs, and refuses a pathspec that holds denylisted paths."""

    def test_clean_is_limited_to_its_pathspecs(self):
        calls = []
        real = readset.subprocess.run

        def recording(*a, **k):
            calls.append(list(a[0] if a else k.get("args")))
            return real(*a, **k)
        readset.subprocess.run = recording
        try:
            readset.clean(REPO, ("nd-unfolding", AMENDA))
        finally:
            readset.subprocess.run = real
        self.assertEqual(calls, [["git", "--no-replace-objects", "-C", str(REPO), "status", "--porcelain",
                                  "--untracked-files=no", "--", "nd-unfolding", AMENDA]])

    def test_clean_refuses_a_pathspec_holding_denylisted_paths(self):
        for ps in ("docs/orchestration", "docs/orchestration/state/2d-closeout/covfix-20261122/reads", "2d-unfolding"):
            with self.subTest(pathspec=ps):
                with self.assertRaisesRegex(readset.Refusal, "contains a denylisted prefix"):
                    readset.clean(REPO, (ps,))

    def test_clean_refuses_glob_and_magic_pathspecs(self):
        for ps in ("*", "nd-*", "nd-unfolding/fd_?_toys.py", "nd-unfolding/[a]", ":(glob)nd-unfolding"):
            with self.subTest(pathspec=ps):
                with self.assertRaisesRegex(readset.Refusal, "uses glob or pathspec magic"):
                    readset.clean(REPO, (ps,))

    def test_clean_checks_what_git_receives(self):
        """A one-shot iterator is materialised once: git gets exactly the checked pathspecs, never a repository-wide
        status."""
        calls = []
        real = readset.subprocess.run

        def recording(*a, **k):
            calls.append(list(a[0] if a else k.get("args")))
            return real(*a, **k)
        readset.subprocess.run = recording
        try:
            readset.clean(REPO, iter(["nd-unfolding", AMENDA]))
        finally:
            readset.subprocess.run = real
        self.assertEqual(calls[-1][-3:], ["--", "nd-unfolding", AMENDA])

    def test_clean_refuses_denied_or_empty_pathspecs(self):
        with self.assertRaisesRegex(readset.Refusal, "^C-CLEAN needs at least one pathspec$"):
            readset.clean(REPO, ())
        with self.assertRaisesRegex(readset.Refusal, "not a plain path inside the repository"):
            readset.clean(REPO, ("~/ibucov-data",))


class GitFailures(unittest.TestCase):
    """Every git failure is a refusal, never an empty answer."""

    def test_head_clean_tracked_refuse_on_git_failure(self):
        nowhere = Path(tempfile.mkdtemp(prefix="readset-nogit."))
        self.addCleanup(shutil.rmtree, nowhere, True)
        for name, call in (("head", lambda: readset.head(nowhere)),
                           ("clean", lambda: readset.clean(nowhere, ("nd-unfolding",))),
                           ("tracked", lambda: readset.tracked(nowhere, ["nd-unfolding/x.py"])),
                           ("ReadSet", lambda: readset.ReadSet(nowhere, HEAD, set()))):
            with self.subTest(call=name):
                with self.assertRaises(readset.Refusal):
                    call()

    def test_missing_in_commit_refused(self):
        rs = allowlisted(readset.ReadSet(EMPTY_REPO, EMPTY_COMMIT, set()), {"nd-unfolding/fd_1b_toys.py"})
        with self.assertRaisesRegex(readset.Refusal, "is not in commit"):
            rs.read("nd-unfolding/fd_1b_toys.py")
        self.assertEqual(rs.log, [])


class Allow(unittest.TestCase):
    def test_unlisted_path_is_refused(self):
        rs = readset.ReadSet(REPO, HEAD, {readset.MANIFEST_REL})
        with self.assertRaisesRegex(readset.Refusal, "is not in the allowlist"):
            rs.read("AGENTS.md")
        self.assertEqual(rs.log, [])

    def test_allowlist_naming_a_denied_path_is_refused(self):
        with self.assertRaisesRegex(readset.Refusal, "^the allowlist itself names refused paths"):
            readset.ReadSet(REPO, HEAD, {FAMILIES["ibu-coverage-p-"]})
        with self.assertRaisesRegex(readset.Refusal, "^the allowlist itself names refused paths"):
            readset.ReadSet(REPO, HEAD, {"~/ibucov-data/x"})

    def test_reads_come_from_the_fixed_commit_and_are_logged(self):
        rs = readset.ReadSet(REPO, HEAD, {readset.MANIFEST_REL})
        data = rs.read(readset.MANIFEST_REL)
        want = subprocess.run(["git", "-C", str(REPO), "show", f"{HEAD}:{readset.MANIFEST_REL}"], capture_output=True,
                              check=True).stdout
        self.assertEqual(data, want)
        self.assertEqual(rs.log, [readset.MANIFEST_REL])

    def test_read_pinned_returns_the_buffer_it_hashed(self):
        rs = readset.ReadSet(REPO, HEAD, {readset.MANIFEST_REL})
        data = rs.read_pinned(readset.MANIFEST_REL, MANIFEST_SHA256)
        self.assertEqual(readset.sha256(data), MANIFEST_SHA256)
        self.assertEqual(rs.log, [readset.MANIFEST_REL], "read_pinned must read once and return the bytes it hashed")

    def test_pin_mismatch_is_refused(self):
        rs = readset.ReadSet(REPO, HEAD, {readset.MANIFEST_REL})
        with self.assertRaisesRegex(readset.Refusal, "is not the pin"):
            rs.read_pinned(readset.MANIFEST_REL, "0" * 64)


class Manifest(unittest.TestCase):
    def test_load_extends_the_allowlist_by_exactly_the_ratio_paths(self):
        rs = readset.ReadSet(REPO, HEAD, {readset.MANIFEST_REL})
        m = rs.load_manifest(MANIFEST_SHA256)
        self.assertEqual(sorted(m), sorted(["nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv", "W1", "W3",
                                            "A7_nuwro", "stage0c_gibuu", "A7_gibuu", "closure_nuwro"]))
        self.assertEqual(m["nominal"], (None, None))
        self.assertEqual(m["closure_nuwro"], (AMENDA + "/ratios/L-5D-PV/nuwro.json",
                                              "38e47eb6b6ac63f6657022ae0cc5a2b5eaffc6a2e503735ce7222275771fea6e"))
        self.assertEqual(len(rs.allow), 1 + 10)
        self.assertEqual(rs.allow - {readset.MANIFEST_REL}, {r for r, _ in m.values() if r})

    def test_malformed_rows_are_refused(self):
        h = "truth\tpath\tsha256\n"
        cases = {"bad header": "truth\tpath\n",
                 "duplicate": h + "W1\ta.json\t" + "1" * 64 + "\nW1\tb.json\t" + "1" * 64 + "\n",
                 "non-nominal without ratio": h + "W1\t-\t-\n",
                 "nominal with ratio": h + "nominal\ta.json\t" + "1" * 64 + "\n",
                 "denied path": h + "W1\t" + FAMILIES["ibu-coverage-f-"] + "\t" + "1" * 64 + "\n",
                 "short pin": h + "W1\ta.json\tabc\n"}
        for why, text in cases.items():
            with self.subTest(case=why):
                with self.assertRaisesRegex(readset.Refusal, "^ratio manifest: "):
                    readset.parse_manifest(text.encode())


if __name__ == "__main__":
    unittest.main(verbosity=2)
