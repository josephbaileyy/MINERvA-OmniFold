"""Tests for make_ratio_manifest.py v2.3 (closure_nuwro's three-way pin). Run: python3 -I test_make_ratio_manifest.py
Set MANIFEST_GEN_MODULE to test another copy (the mutant runner). Every case reads real git objects through the
generator's own `show`; a case that tampers with one source wraps it, so only that source's bytes differ."""
import hashlib
import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("MANIFEST_GEN_MODULE", HERE / "make_ratio_manifest.py"))
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
AMENDA = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA"
# independent expected values (not read from the module under test)
PIN = "38e47eb6b6ac63f6657022ae0cc5a2b5eaffc6a2e503735ce7222275771fea6e"  # fd_f0_regrade RATIO["closure_nuwro"] = prep-SHA256SUMS:25 = the fetch record's nuwro.json line
CLOSURE = f"{AMENDA}/ratios/L-5D-PV/nuwro.json"
MANIFEST_REL = f"{AMENDA}/manifest/ratio_manifest.tsv"


def load():
    spec = importlib.util.spec_from_file_location("make_ratio_manifest_under_test", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class ClosureRow(unittest.TestCase):
    def setUp(self):
        self.g = load()

    def tampered(self, rel, fn):
        """The generator's show, with only `rel`'s bytes passed through fn."""
        def get(rev, r):
            data = self.g.show(rev, r)
            return fn(data) if r == rel else data
        return get

    def refused(self, get):
        with self.assertRaises(SystemExit) as cm:
            self.g.closure_row(get)
        self.assertIsInstance(cm.exception.code, str, "a refusal must exit with a message, not a status")
        return cm.exception.code

    def test_row_on_the_placed_commit(self):
        self.assertEqual(self.g.closure_row(), f"closure_nuwro\t{CLOSURE}\t{PIN}")

    def test_placed_file_changed_is_refused(self):
        msg = self.refused(self.tampered(self.g.CLOSURE_REL, lambda b: b + b" "))
        self.assertIn("closure_nuwro:", msg)

    def test_regrade_line_changed_is_refused(self):
        new = lambda b: b.replace(f'"closure_nuwro": "{PIN}"'.encode(), f'"closure_nuwro": "{"0" * 64}"'.encode())
        self.g.REGRADE_SHA256 = sha(new(self.g.show(self.g.PLACED_COMMIT, self.g.REGRADE)))
        self.assertIn("fd_f0_regrade RATIO", self.refused(self.tampered(self.g.REGRADE, new)))

    def test_regrade_line_duplicated_is_refused(self):
        line = f'    "closure_nuwro": "{PIN}",\n'.encode()
        new = lambda b: b + line
        self.g.REGRADE_SHA256 = sha(new(self.g.show(self.g.PLACED_COMMIT, self.g.REGRADE)))
        self.assertIn("fd_f0_regrade RATIO", self.refused(self.tampered(self.g.REGRADE, new)))

    def test_prep_line_changed_is_refused(self):
        new = lambda b: b.replace(f"{PIN}  ./ratios/L-5D-PV/nuwro.json".encode(),
                                  f"{'0' * 64}  ./ratios/L-5D-PV/nuwro.json".encode())
        self.g.PREP_SUMS_SHA256 = sha(new(self.g.show(self.g.PLACED_COMMIT, self.g.PREP_SUMS)))
        self.assertIn("prep-SHA256SUMS", self.refused(self.tampered(self.g.PREP_SUMS, new)))

    def test_prep_line_missing_is_refused(self):
        new = lambda b: b.replace(b"./ratios/L-5D-PV/nuwro.json", b"./ratios/L-5D-PV/other.json")
        self.g.PREP_SUMS_SHA256 = sha(new(self.g.show(self.g.PLACED_COMMIT, self.g.PREP_SUMS)))
        self.assertIn("prep-SHA256SUMS", self.refused(self.tampered(self.g.PREP_SUMS, new)))

    def test_fetch_line_changed_is_refused(self):
        new = lambda b: b.replace(f"{PIN}  nuwro.json".encode(), f"{'0' * 64}  nuwro.json".encode())
        self.assertIn("fetch SHA256SUMS", self.refused(self.tampered(self.g.FETCH_SUMS, new)))

    def test_fetch_line_duplicated_is_refused(self):
        new = lambda b: b + f"{PIN}  nuwro.json\n".encode()
        self.assertIn("fetch SHA256SUMS", self.refused(self.tampered(self.g.FETCH_SUMS, new)))

    def test_fetch_name_must_match_exactly(self):
        new = lambda b: b.replace(f"{PIN}  nuwro.json".encode(), f"{PIN}  sub/nuwro.json".encode())
        self.assertIn("fetch SHA256SUMS", self.refused(self.tampered(self.g.FETCH_SUMS, new)))

    def test_unpinned_regrade_is_refused(self):
        self.assertIn("not A0-L's pinned bytes", self.refused(self.tampered(self.g.REGRADE, lambda b: b + b"\n")))

    def test_unpinned_prep_sums_is_refused(self):
        self.assertIn("not A0-L's pinned bytes", self.refused(self.tampered(self.g.PREP_SUMS, lambda b: b + b"\n")))


class Manifest(unittest.TestCase):
    def setUp(self):
        self.g = load()

    def test_written_text_equals_the_committed_manifest(self):
        head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
        committed = subprocess.run(["git", "-C", str(REPO), "show", f"{head}:{MANIFEST_REL}"], capture_output=True,
                                   check=True).stdout.decode()
        self.assertEqual(self.g.manifest_text(), committed)

    def test_eleven_rows_closure_last(self):
        rows = self.g.manifest_text().splitlines()
        self.assertEqual(rows[0], "truth\tpath\tsha256")
        self.assertEqual([r.split("\t")[0] for r in rows[1:]],
                         ["nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv", "W1", "W3", "A7_nuwro",
                          "stage0c_gibuu", "A7_gibuu", "closure_nuwro"])
        self.assertEqual(rows[-1], f"closure_nuwro\t{CLOSURE}\t{PIN}")

    def test_check_mode_exit_status(self):
        """--check exits 0 when the worktree manifest equals the generated text, 1 when it differs (via main())."""
        g = self.g
        text = g.manifest_text()
        saved_here, saved_env = g.HERE, os.environ.get("MANIFEST_GEN_REPO")
        with tempfile.TemporaryDirectory() as td:
            # git still runs in the repository: the runner's MANIFEST_GEN_REPO when set (a copy outside the repository is
            # under test), else the module's own directory
            os.environ["MANIFEST_GEN_REPO"] = saved_env if saved_env is not None else str(saved_here)
            g.HERE = Path(td)                                        # while main() checks a manifest in td
            try:
                (Path(td) / "ratio_manifest.tsv").write_text(text)
                self.assertEqual(g.main(["make_ratio_manifest.py", "--check"]), 0)
                (Path(td) / "ratio_manifest.tsv").write_text(text + "x\n")
                self.assertEqual(g.main(["make_ratio_manifest.py", "--check"]), 1)
            finally:
                g.HERE = saved_here
                if saved_env is None:
                    os.environ.pop("MANIFEST_GEN_REPO", None)
                else:
                    os.environ["MANIFEST_GEN_REPO"] = saved_env

    def test_record_pin_must_equal_the_placed_file(self):
        def get(rev, r):
            data = self.g.show(rev, r)
            return data.replace(PIN.encode(), b"0" * 64) if r == self.g.RECORD else data
        with self.assertRaises(SystemExit) as cm:
            self.g.manifest_text(get)
        self.assertIn("the record's pin", str(cm.exception.code))


if __name__ == "__main__":
    unittest.main(verbosity=2)
