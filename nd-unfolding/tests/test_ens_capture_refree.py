#!/usr/bin/env python3
"""The (B) reference-free mode (design note ensemble-20261207/reference-free-20261209/DESIGN.md): RunMode, C-SAMECODE
(samecode_guard), the frozen roster, C-NOREF, C-INPUT, complete()'s re-hash and finish_run's ensemble-capture/1
marker, end to end through ens_s5n_pseudo with the stand-in writer of test_ens_s5n_pseudo.
Run: python3 -B test_ens_capture_refree.py (its own process: test_ens_ll5d_lat leaves producer modules loaded)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

_T = Path(__file__).resolve().parent
sys.path.insert(0, str(_T))
sys.path.insert(0, str(_T.parent / "ensemble"))
import ens_capture as cap  # noqa: E402
import ens_s5n_pseudo as w  # noqa: E402
import ensemble_common as ec  # noqa: E402
import test_ens_s5n_pseudo as ts  # noqa: E402

KLASS = "closure and coverage (F0, 8,545)"


def git_repo(root: Path, files: dict) -> Path:
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
        subprocess.run(["git", "-C", str(root), "add", rel], check=True)
    return root


class FreeB(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.npz, self.bkg = self.root / "in" / "of_inputs_5d.npz", self.root / "in" / "bkg_dump.npz"
        self.npz.parent.mkdir()
        self.npz.write_bytes(b"signal")
        self.bkg.write_bytes(b"background")
        self.npz_sha, self.bkg_sha = ec.sha256_file(self.npz), ec.sha256_file(self.bkg)
        self.deploy = git_repo(self.root / "deploy", {"nd-unfolding/s5n_pseudo.py": "writer v1\n"})
        self.receipts = git_repo(self.root / "wrapper", {"receipts/b.txt": f"{self.npz_sha}\n{self.bkg_sha}\n"})
        patcher = mock.patch.object(cap, "RECEIPT_REPO", self.receipts)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)
        self.entries = [{"name": "in/of_inputs_5d.npz", "sha256": self.npz_sha, "receipt": "receipts/b.txt"},
                        {"name": "in/bkg_dump.npz", "sha256": self.bkg_sha, "receipt": "receipts/b.txt"}]
        self.val_done = self.validation()

    def argv(self, out, *extra):
        a = ts.argv(out, *extra)
        a[a.index("--npz") + 1], a[a.index("--bkg") + 1] = str(self.npz), str(self.bkg)
        return a

    def mods(self):
        mods = ts.make_mods()
        s5n = mods["s5n_pseudo"]
        real = s5n.write_product

        def write_product(out, arrays, meta):              # the real writer records its inputs' digests
            return real(out, arrays, {**meta, "input_npz_sha256": self.npz_sha, "bkg_dump_sha256": self.bkg_sha})
        s5n.write_product = write_product
        return mods

    def validation(self) -> Path:
        """The class's passing 135 validation: a reproduction run under --class, its code guard against a reference
        whose code_sha256 names the deploy's writer."""
        ref = self.root / "reference.npz"
        np.savez(ref, meta=np.array(json.dumps({"code_sha256": {
            "s5n_pseudo.py": ec.sha256_file(self.deploy / "nd-unfolding/s5n_pseudo.py")}})))
        out = self.root / "validation"
        mode = cap.RunMode({"definition": "135", "class": KLASS}, [ref], writer=w.WRITER, role="pseudo")
        self.assertEqual(w.run(self.argv(out, "--pseudo-seeds", "1:2"), self.mods(), [ref], self.deploy,
                               definition="135", mode=mode), 0)
        (done,) = out.glob("*.done")
        return done

    def free_opts(self, definition="139", rows=None, manifest=None, extra=()):
        m = self.root / f"inputs-{len(list(self.root.glob('inputs-*')))}.json"
        m.write_text(json.dumps(manifest or {"schema": "ensemble-inputs/1", "definition": definition,
                                             "inputs": self.entries}))
        r = self.root / f"roster-{len(list(self.root.glob('roster-*')))}.tsv"
        r.write_text("\n".join(["# ensemble-roster/1", "\t".join(ec.ROSTER_COLUMNS), *("\t".join(x) for x in rows)])
                     + "\n")
        _, _, opts = cap.split_run_args(
            ["--reference-free", "--definition", definition, "--producer-repo", str(self.deploy),
             "--input-manifest", str(m), "--expect-input-manifest-sha256", ec.sha256_file(m),
             "--validation", str(self.val_done), "--expect-validation-sha256", ec.sha256_file(self.val_done),
             "--roster", str(r), "--expect-roster-sha256", ec.sha256_file(r), *extra, "--", "x"])
        return opts

    def rows(self, argv, seeds, definition="139", klass=KLASS):
        return [(definition, klass, w.WRITER, f"nominal_a0_s{s}", cap.argv_sha256(argv)) for s in seeds]

    def run_free(self, out, seeds="5:6", role="pseudo", **kw):
        a = self.argv(out, "--pseudo-seeds", seeds)
        first, last = (int(v) for v in seeds.split(":"))
        opts = self.free_opts(rows=kw.pop("rows", None) or self.rows(a, range(first, last + 1)), **kw)
        mode = cap.RunMode(opts, [], writer=w.WRITER, role=role)
        return w.run(a, self.mods(), None, self.deploy, definition=opts["definition"], mode=mode)

    # ------------------------------------------------------------------------------------------------------ PASS

    def test_a_reference_free_invocation_passes_with_its_marker(self):
        out = self.root / "free"
        self.assertEqual(self.run_free(out), 0)
        (done,) = out.glob("*.done")
        marker, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
        # one marker for the whole invocation: 2 products, 2 side files, 1 record (LR's A1)
        self.assertEqual(sorted(marker["products"]), sorted(
            ["nominal_a0_s5.npz", "nominal_a0_s6.npz", "ensemble-union/nominal_a0_s5.union.npz",
             "ensemble-union/nominal_a0_s6.union.npz", marker["run_record"]]))
        self.assertTrue(marker["run_record"].startswith("ensemble-union/RUN-s5n_pseudo-"))   # LR's A5: its path
        self.assertEqual((run["verdict"], run["mode"], run["definition"], run["class"], run["role"]),
                         ("PASS", "reference-free", "139", KLASS, "pseudo"))
        self.assertEqual(run["validation"]["sha256"], ec.sha256_file(self.val_done))
        self.assertEqual({r["stem"] for r in run["side_files"]}, {"nominal_a0_s5", "nominal_a0_s6"})
        self.assertEqual(len(run["roster_rows"]), 2)
        for rec in run["side_files"]:
            self.assertEqual(ec.sha256_file(out / rec["product"]), rec["product_sha256"])
            _, side = ec.read_npz_hashed(out / cap.SIDE_DIR / rec["side"])
            self.assertEqual(json.loads(str(side["meta"]))["input_manifest_sha256"], run["input_manifest_sha256"])
        self.assertTrue(run["complete"]["pass"])

    def test_the_validation_record_carries_what_samecode_compares(self):
        _, run = ec.done_chain(self.val_done, ec.sha256_file(self.val_done), cap.SCHEMA_DONE)
        self.assertEqual((run["mode"], run["definition"], run["class"], run["role"]),
                         ("reproduction", "135", KLASS, "pseudo"))
        self.assertEqual(run["code_guard"]["rows"][0]["files"],
                         {"s5n_pseudo.py": ec.sha256_file(self.deploy / "nd-unfolding/s5n_pseudo.py")})
        for rec in run["side_files"]:
            _, side = ec.read_npz_hashed(self.val_done.parent / cap.SIDE_DIR / rec["side"])
            self.assertNotIn("input_manifest_sha256", json.loads(str(side["meta"])))

    def test_two_invocations_in_one_directory_keep_their_own_markers(self):
        d = self.root / "shared"
        for pid, seed in ((101, "11"), (102, "12")):           # two jobs: their records differ by pid
            mode = cap.RunMode({"definition": "135"}, [], writer=w.WRITER, role="pseudo")
            with mock.patch.object(w.os, "getpid", return_value=pid):
                self.assertEqual(w.run(self.argv(d / f"one_{seed}.npz", "--pseudo-seed", seed), self.mods(),
                                       definition="135", mode=mode), 0)
        markers = sorted(d.glob("*.done"))
        self.assertEqual(len(markers), 2)
        for done in markers:
            marker, _ = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
            self.assertEqual(len([k for k in marker["products"] if k.endswith(".npz")]), 2)

    # ------------------------------------------------------------------------------------------------- refusals

    def refused(self, needle, **kw):
        out = self.root / "refused"
        with self.assertRaises(ec.Refused) as cm:
            self.run_free(out, **kw)
        self.assertIn(needle, str(cm.exception))
        self.assertFalse(out.exists() and any(out.iterdir()), "the writer ran before the refusal")

    def test_c_samecode_refusals(self):
        self.refused("role", role="bootstrap")
        (self.deploy / "nd-unfolding/s5n_pseudo.py").write_text("writer v2\n")
        self.refused("not the validation's code set")

    def test_a_validation_of_another_class(self):
        a = self.argv(self.root / "refused", "--pseudo-seeds", "5:6")
        self.refused("class", rows=self.rows(a, (5, 6), klass="LL5D toys"))

    def test_roster_refusals(self):
        a = self.argv(self.root / "refused", "--pseudo-seeds", "5:6")
        self.refused("not exactly one row", rows=self.rows(a, (5,)))                       # s6 not frozen
        self.refused("not exactly one row", rows=[(*r[:4], "c" * 64) for r in self.rows(a, (5, 6))])
        self.refused("2 classes", rows=[self.rows(a, (5,))[0], self.rows(a, (6,), klass="LL5D toys")[0]])

    def test_c_noref_on_135(self):
        saved = self.root / "saved.tsv"
        saved.write_text(f"nominal_a0_s6.npz\t{'a' * 64}\n")
        a = self.argv(self.root / "refused", "--pseudo-seeds", "5:6")
        entries = [{**e, "receipt": None} for e in self.entries]
        self.refused("C-NOREF", rows=self.rows(a, (5, 6), definition="135"),
                     manifest={"schema": "ensemble-inputs/1", "definition": "135", "inputs": entries},
                     definition="135", extra=("--saved-manifest", str(saved),
                                              "--expect-saved-manifest-sha256", ec.sha256_file(saved)))

    def test_c_input_refusals(self):
        self.refused("matches 0", manifest={"schema": "ensemble-inputs/1", "definition": "139",
                                            "inputs": self.entries[:1]})
        self.refused("not its manifest pin", manifest={"schema": "ensemble-inputs/1", "definition": "139",
                                                       "inputs": [self.entries[0],
                                                                  {**self.entries[1], "sha256": "c" * 64}]})
        (self.receipts / "receipts/b.txt").write_text(self.npz_sha)
        self.refused("does not record")

    def test_a_directory_input_with_a_symlink_or_an_unpinned_file(self):
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        d = self.root / "in" / "bank"
        d.mkdir()
        (d / "cv.npz").write_bytes(b"cv")
        with self.assertRaisesRegex(ec.Refused, "matches 0"):
            mode.check_inputs(dirs={d: "bank"})
        (d / "link.npz").symlink_to(d / "cv.npz")
        with self.assertRaisesRegex(ec.Refused, "not a regular file"):
            mode.check_inputs(dirs={d: "bank"})

    def test_split_run_args_keeps_the_modes_apart(self):
        base = ["--definition", "139", "--producer-repo", "p"]
        for argv, needle in ((["--reference-free", *base, "--", "x"], "requires"),
                             (["--reference-free", *base, "--code-reference", "r", "--", "x"], "--code-reference"),
                             ([*base, "--input-manifest", "m", "--", "x"], "belong to --reference-free")):
            with self.assertRaisesRegex(ValueError, needle):
                cap.split_run_args(argv)

    # ----------------------------------------------------------------------------------------- after the run

    def test_a_product_or_side_file_changed_after_its_record_fails_complete(self):
        out = self.root / "free"
        self.assertEqual(self.run_free(out), 0)
        (done,) = out.glob("*.done")
        _, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
        names = [r["product"] for r in run["side_files"]]
        args = (out, names, dict.fromkeys(names, True), "139")
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        self.assertTrue(cap.complete(*args, written=run["side_files"], mode=mode)["pass"])
        side = out / cap.SIDE_DIR / run["side_files"][0]["side"]
        side.write_bytes(side.read_bytes() + b"\0")
        rows = cap.complete(*args, written=run["side_files"], mode=mode)["rows"]
        self.assertFalse(rows[0]["side_bytes_recorded"])
        self.assertFalse(rows[0]["pass"])
        self.assertTrue(rows[1]["pass"])

    def test_a_product_not_recording_the_pinned_inputs_fails_complete(self):
        mods = ts.make_mods()
        s5n = mods["s5n_pseudo"]
        real = s5n.write_product
        s5n.write_product = lambda out, arrays, meta: real(out, arrays, {**meta, "input_npz_sha256": self.npz_sha,
                                                                         "bkg_dump_sha256": "c" * 64})
        out = self.root / "free"
        a = self.argv(out, "--pseudo-seeds", "5:6")
        opts = self.free_opts(rows=self.rows(a, (5, 6)))
        mode = cap.RunMode(opts, [], writer=w.WRITER, role="pseudo")
        self.assertEqual(w.run(a, mods, None, self.deploy, definition="139", mode=mode), w.RC_STOP)
        (done,) = out.glob("*.done")
        marker = json.loads(done.read_text())
        self.assertEqual(marker["verdict"], "FAIL")
        record = json.loads((out / marker["run_record"]).read_text())
        self.assertFalse(any(r["inputs_recorded"] for r in record["complete"]["rows"]))


if __name__ == "__main__":
    unittest.main()
