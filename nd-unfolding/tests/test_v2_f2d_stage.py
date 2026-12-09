"""Tests for v2_f2d_stage.py: the layout and control 1 (a), on a synthetic INPUTS table and stage."""
from __future__ import annotations

import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

_ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ND))
import v2_f2d_stage as st  # noqa: E402,I001
import v2_f2d_grade as g  # noqa: E402

ROLES = {"BAND": 2, "HELDOUT-TOY": 2}


class Staged(unittest.TestCase):
    """A synthetic INPUTS table and stage."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.repo, self.stage = root / "repo", root / "stage"
        (self.repo / "docs" / "s1").mkdir(parents=True)
        (self.stage / "saved").mkdir(parents=True)
        self.rows = []
        for i, (role, where) in enumerate([("BAND", "repo"), ("BAND", "hpss"), ("HELDOUT-TOY", "hpss"),
                                           ("HELDOUT-TOY", "hpss"), ("NOT-USED", "hpss")]):
            name = f"f{i}.npz"
            data = f"bytes of {name}".encode()
            if where == "repo":
                (self.repo / "docs" / "s1" / name).write_bytes(data)
                loc = f"repo:docs/s1/{name}"
            else:
                if role != "NOT-USED":
                    (self.stage / "saved" / name).write_bytes(data)
                loc = f"hpss:/home/x/t.tar#{name}"
            self.rows.append({"role": role, "file_name": name, "sha256": hashlib.sha256(data).hexdigest(),
                              "bytes": str(len(data)), "location": loc})

    def tearDown(self):
        self.tmp.cleanup()

    def check(self, mapped=frozenset()):
        out, paths, self.later = st.control_1a(self.rows, self.repo, self.stage, mapped, ROLES)
        return out, paths

    def refuses(self):
        with self.assertRaises(g.Refusal):
            self.check()

    def deferred_pair(self):
        for name in ("nuwro-saved.npz", "nuwro-tune.npz"):
            (self.stage / "saved" / name).write_bytes(b"bytes that match no row")
            self.rows.append({"role": "CAL-DESCRIPTIVE", "file_name": name, "sha256": "0" * 64, "bytes": "1",
                              "location": f"hpss:/home/x/t.tar#{name}"})

    def rerun(self, rel, data=b"rerun bytes"):
        p = self.stage / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return rel


class Stage(Staged):
    def test_pass(self):
        out, paths = self.check()
        self.assertEqual(self.later, {})
        self.assertTrue(out["pass"])
        self.assertEqual((out["files"], out["repo"], out["staged"]), (4, 1, 3))
        self.assertEqual(paths["f0.npz"], self.repo / "docs" / "s1" / "f0.npz")
        self.assertEqual(paths["f2.npz"], self.stage / "saved" / "f2.npz")
        self.assertNotIn("f4.npz", paths)

    def test_reads_tsv_through_read_inputs(self):
        head = "role\tfile_name\tsha256\tbytes\tlocation"
        text = "\n".join([head] + ["\t".join(r[k] for k in head.split("\t")) for r in self.rows]) + "\n"
        self.assertEqual(g.read_inputs(text), self.rows)

    def test_changed_byte(self):
        (self.stage / "saved" / "f2.npz").write_bytes(b"bytes of f2.npy")
        self.refuses()

    def test_changed_repo_byte(self):
        (self.repo / "docs" / "s1" / "f0.npz").write_bytes(b"other")
        self.refuses()

    def test_missing_staged(self):
        (self.stage / "saved" / "f3.npz").unlink()
        self.refuses()

    def test_missing_repo_file(self):
        (self.repo / "docs" / "s1" / "f0.npz").unlink()
        self.refuses()

    def test_unlisted_staged_file(self):
        (self.stage / "saved" / "extra.npz").write_bytes(b"x")
        self.refuses()

    def test_not_used_file_staged_is_unlisted(self):
        (self.stage / "saved" / "f4.npz").write_bytes(b"bytes of f4.npz")
        self.refuses()

    def test_repo_file_also_staged(self):
        (self.stage / "saved" / "f0.npz").write_bytes(b"bytes of f0.npz")
        self.refuses()

    def test_symlink_and_subdirectory(self):
        os.symlink(self.stage / "saved" / "f2.npz", self.stage / "saved" / "link.npz")
        self.refuses()
        (self.stage / "saved" / "link.npz").unlink()
        (self.stage / "saved" / "sub").mkdir()
        self.refuses()

    def test_staged_file_replaced_by_symlink(self):
        p = self.stage / "saved" / "f2.npz"
        data = p.read_bytes()
        real = Path(self.tmp.name) / "elsewhere.npz"
        real.write_bytes(data)
        p.unlink()
        os.symlink(real, p)                    # same bytes, but not a staged regular file
        self.refuses()

    def test_repo_location_rules(self):
        """Each location below names a file that exists with the right bytes, so only the path rule refuses it."""
        data = (self.repo / "docs" / "s1" / "f0.npz").read_bytes()
        outside = Path(self.tmp.name) / "f0.npz"
        outside.write_bytes(data)
        (self.repo / "docs" / "s1" / "other.npz").write_bytes(data)
        for loc in (f"repo:{outside}", "repo:docs/../../f0.npz", "repo:docs/s1/other.npz"):
            self.rows[0]["location"] = loc
            self.refuses()

    def test_repo_symlink(self):
        p = self.repo / "docs" / "s1" / "f0.npz"
        data = p.read_bytes()
        real = Path(self.tmp.name) / "f0-real.npz"
        real.write_bytes(data)
        p.unlink()
        os.symlink(real, p)
        self.refuses()

    def test_role_counts(self):
        self.rows[2]["role"] = "BAND"
        self.refuses()

    def test_saved_may_not_be_a_symlink(self):
        real = Path(self.tmp.name) / "real-saved"
        (self.stage / "saved").rename(real)
        os.symlink(real, self.stage / "saved")
        self.refuses()

    def test_not_used_rows_are_ignored(self):
        """A NOT-USED row's file, even in the repo, is not an input: it is neither required nor counted as unlisted."""
        data = b"not used"
        (self.repo / "docs" / "s1" / "nu.npz").write_bytes(data)
        self.rows.append({"role": "NOT-USED", "file_name": "nu.npz", "sha256": hashlib.sha256(data).hexdigest(),
                          "bytes": str(len(data)), "location": "repo:docs/s1/nu.npz"})
        out, paths = self.check()
        self.assertTrue(out["pass"])
        self.assertNotIn("nu.npz", paths)

    def test_the_saved_nuwro_pair_is_not_checked_at_step_1(self):
        """Wrong bytes on both saved NuWro files: step 1 passes and hands them to step 3 unhashed."""
        self.deferred_pair()
        out, paths = self.check()
        self.assertTrue(out["pass"])
        self.assertEqual(sorted(self.later), ["saved/nuwro-saved.npz", "saved/nuwro-tune.npz"])
        self.assertNotIn("nuwro-saved.npz", paths)
        self.assertEqual(out["later"], 2)

    def test_the_default_roles_leave_the_saved_nuwro_pair_to_step_3(self):
        self.assertNotIn("CAL-DESCRIPTIVE", st.STEP1_ROLES)
        self.assertEqual(st.STEP1_ROLES, {"BAND": 254, "CAL-CLOSURE": 220, "HELDOUT-NULL": 454, "HELDOUT-TOY": 1200})
        self.assertEqual(st.DEFERRED_ROLES, {"CAL-DESCRIPTIVE": 2})

    def test_a_location_neither_repo_nor_hpss_is_refused(self):
        for i in (0, 2):
            with self.subTest(row=i):
                keep = self.rows[i]["location"]
                self.rows[i]["location"] = "s3://bucket/" + self.rows[i]["file_name"]
                self.refuses()
                self.rows[i]["location"] = keep
        self.deferred_pair()
        self.rows[-1]["location"] = "file:/x/nuwro-tune.npz"
        self.refuses()

    def test_mapped_rerun_files_go_to_step_3_and_unmapped_ones_stop(self):
        a = self.rerun("reruns/C_resp/s1/A1/x.npz")
        b = self.rerun("reruns/C_resp/s1/A0/STOP.json")
        out, paths = self.check({a, b})
        self.assertEqual(sorted(self.later), sorted([a, b]))
        self.assertEqual(out["staged"], 3)
        with self.assertRaises(g.Refusal):
            self.check({a})                                     # the STOP.json is identified with nothing

    def test_a_mapped_record_in_saved_is_not_a_global_stop(self):
        rel = self.rerun("saved/A0-STOP.json")
        self.check({rel})
        self.assertEqual(list(self.later), [rel])
        with self.assertRaises(g.Refusal):
            self.check()

    def test_a_symlink_anywhere_under_the_stage_is_refused(self):
        a = self.rerun("reruns/C_resp/s1/A1/x.npz")
        os.symlink(self.stage / a, self.stage / "reruns" / "C_resp" / "link.npz")
        with self.assertRaises(g.Refusal):
            self.check({a})                                     # an unmapped symlink (a mapped one: DeltaRead)
        (self.stage / "reruns" / "C_resp" / "link.npz").unlink()
        os.symlink(self.stage / "reruns" / "C_resp" / "s1", self.stage / "reruns" / "dirlink")
        with self.assertRaises(g.Refusal):
            self.check({a})

    def test_a_file_listed_twice_with_the_counts_unchanged_is_refused(self):
        self.rows[1] = dict(self.rows[0], location=self.rows[1]["location"], file_name=self.rows[0]["file_name"])
        (self.stage / "saved" / "f1.npz").unlink()
        self.assertEqual(sum(r["role"] == "BAND" for r in self.rows), 2)
        with self.assertRaisesRegex(g.Refusal, "listed twice"):
            self.check()

    def test_a_size_only_mismatch_is_refused(self):
        self.rows[2]["bytes"] = str(int(self.rows[2]["bytes"]) + 1)
        with self.assertRaisesRegex(g.Refusal, "sha256 or bytes differ"):
            self.check()

    def test_saved_must_be_a_directory(self):
        for e in (self.stage / "saved").iterdir():
            e.unlink()
        (self.stage / "saved").rmdir()
        self.refuses()


INPUTS = (_ND.parent / "docs" / "orchestration" / "state" / "measurement-paper" / "5d-community-20261024"
          / "v2-fine2d-closure-20261207" / "INPUTS.tsv")


class RealInputs(unittest.TestCase):
    """The layout on the committed INPUTS.tsv: every repo-located used row resolves to a tracked file with its sha256
    and bytes; the rest (to be staged) are the 1,917 tape rows, with unique names."""

    def test_repo_rows_resolve_and_tape_rows_count(self):
        rows = st.used_rows(g.read_inputs(INPUTS.read_text()))
        repo_rows = [r for r in rows if r["location"].startswith(st.REPO_PREFIX)]
        tape = [r for r in rows if not r["location"].startswith(st.REPO_PREFIX)]
        self.assertEqual((len(rows), len(repo_rows), len(tape)), (2130, 213, 1917))
        self.assertTrue(all(r["location"].startswith("hpss:") for r in tape))
        self.assertEqual(len({r["file_name"] for r in rows}), len(rows))
        later = st.used_rows(g.read_inputs(INPUTS.read_text()), st.DEFERRED_ROLES)
        self.assertEqual(len(later), 2)
        self.assertTrue(all(r["location"].startswith(st.TAPE_PREFIX) for r in later))
        self.assertEqual(len(st.used_rows(rows, st.STEP1_ROLES)), 2128)
        for r in repo_rows:
            p = st.repo_path(r, _ND.parent)
            self.assertTrue(p.is_file() and not p.is_symlink(), r["file_name"])
            self.assertEqual(st.sha256_file(p), (r["sha256"], int(r["bytes"])), r["file_name"])


class DeltaRead(Staged):
    """The delta read's reproductions (reads/driver-code-delta-1)."""

    def test_a_symlink_at_a_saved_nuwro_path_goes_to_its_owner(self):
        """BLOCKER 2: a symlink at a saved NuWro path is not a global STOP at step 1. It is named as malformed and
        not handed on as a path, so step 3's checks fail it under the NuWro rule."""
        self.deferred_pair()
        target = self.stage / "elsewhere.npz"
        target.write_bytes(b"x")
        link = self.stage / "saved" / "nuwro-saved.npz"
        link.unlink()
        os.symlink(target, link)
        target_rel = "elsewhere.npz"
        out, paths = self.check({target_rel})
        self.assertTrue(out["pass"])
        self.assertEqual(sorted(out["malformed"]), ["saved/nuwro-saved.npz"])
        self.assertEqual(sorted(self.later), ["elsewhere.npz", "saved/nuwro-tune.npz"])

    def test_a_malformed_mapped_rerun_file_goes_to_its_owner(self):
        a = self.rerun("reruns/C_resp/s1/A1/x.npz")
        os.symlink(self.stage / a, self.stage / "reruns" / "C_resp" / "link.npz")
        out, _ = self.check({a, "reruns/C_resp/link.npz"})
        self.assertEqual(sorted(out["malformed"]), ["reruns/C_resp/link.npz"])
        self.assertEqual(sorted(self.later), [a])

    def test_a_symlinked_directory_over_a_mapped_path_goes_to_its_owner(self):
        real = self.stage / "reruns" / "C_resp" / "real"
        real.mkdir(parents=True)
        (real / "x.npz").write_bytes(b"x")
        os.symlink(real, self.stage / "reruns" / "C_resp" / "A1")
        out, _ = self.check({"reruns/C_resp/real/x.npz", "reruns/C_resp/A1/x.npz"})
        self.assertEqual(out["malformed"], {"reruns/C_resp/A1/x.npz": "under reruns/C_resp/A1, a symlink"})
        self.assertEqual(sorted(self.later), ["reruns/C_resp/real/x.npz"])
        with self.assertRaises(g.Refusal):
            self.check({"reruns/C_resp/real/x.npz"})          # a symlinked directory over no step-3 path

    def test_a_malformed_required_file_still_stops(self):
        p = self.stage / "saved" / "f2.npz"
        p.unlink()
        os.symlink(self.repo / "docs" / "s1" / "f0.npz", p)
        with self.assertRaises(g.Refusal):
            self.check()

    def test_an_unreadable_subtree_stops(self):
        """BLOCKER 3: a subtree whose listing raises PermissionError, holding a file the mapping identifies with
        nothing, must not escape the inventory."""
        d = self.stage / "reruns" / "hidden"
        d.mkdir(parents=True)
        (d / "stray.npz").write_bytes(b"identified with nothing")
        d.chmod(0)
        try:
            if os.access(d, os.R_OK):
                self.skipTest("running with privileges that read a mode-0 directory")
            with self.assertRaises(g.Refusal):
                self.check()
        finally:
            d.chmod(0o700)


if __name__ == "__main__":
    unittest.main()
