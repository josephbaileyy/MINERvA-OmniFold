#!/usr/bin/env python3
"""The (B) reference-free mode (design note ensemble-20261207/reference-free-20261209/DESIGN.md): RunMode, C-SAMECODE
(samecode_guard), the frozen roster, C-NOREF, C-INPUT, complete()'s re-hash and finish_run's ensemble-capture/1
marker, end to end through ens_s5n_pseudo with the stand-in writer of test_ens_s5n_pseudo.
Run: python3 -B test_ens_capture_refree.py (its own process: test_ens_ll5d_lat leaves producer modules loaded)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import socket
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
import ens_ll5d_b as wl  # noqa: E402
import ens_pvl_unfold as wp  # noqa: E402
import ens_s5n_pseudo as w  # noqa: E402
import ens_s5p_nullexp as wn  # noqa: E402
import ensemble_common as ec  # noqa: E402
import test_ens_ll5d_b as tl  # noqa: E402
import test_ens_s5n_pseudo as ts  # noqa: E402
import test_ens_s5p_nullexp_pvl as tn  # noqa: E402

KLASS = "closure and coverage (F0, 8,545)"


def npz_bytes(flux=(1.0, 1.5, 2.0), data_pot=1.25e20, n_nucleons=3.5e30) -> bytes:
    """A --npz holding the three members the wrappers read before the writer (the normalization)."""
    buf = io.BytesIO()
    np.savez(buf, flux=np.asarray(flux, np.float64), data_pot=np.float64(data_pot), n_nucleons=np.float64(n_nucleons))
    return buf.getvalue()


def git_repo(root: Path, files: dict) -> Path:
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
        subprocess.run(["git", "-C", str(root), "add", rel], check=True)
    return root


RELEASE_HEADER = "ensemble\tset\treplica_id\tcontent\tfile_name\tsha256\n"


def release_with(test, saved: dict, klass: str = "x") -> Path:
    """A stand-in 135 release manifest naming these saved products (name -> sha256), of class ``klass``, pinned in
    place of the real one for the test (``cap.RELEASE``, ``cap.RELEASE_SHA``)."""
    rel = test.root / f"release-{len(list(test.root.glob('release-*')))}.tsv"
    rel.write_text(RELEASE_HEADER + "".join(f"{klass}\tA\t0\tfine-grid unfold\t{n}\t{h}\n" for n, h in saved.items()))
    for name, value in (("RELEASE", rel), ("RELEASE_SHA", ec.sha256_file(rel))):
        patcher = mock.patch.object(cap, name, value)
        patcher.start()
        test.addCleanup(patcher.stop)
    return rel


def code_refs(where: Path, names, code: dict) -> list[Path]:
    """The validation's --code-reference files: the saved products it reproduces, one per product and named as it,
    whose code_sha256 names the deploy's writer (C-SAMECODE ties the code guard to the products C-RERUN compared;
    delta read, BLOCKER 2)."""
    where.mkdir(parents=True, exist_ok=True)
    out = []
    for n in names:
        np.savez(where / n, meta=np.array(json.dumps({"code_sha256": code})))
        out.append(where / n)
    return out


def republish(done: Path, edit_run=None, edit_marker=None) -> None:
    """Doctor a published validation and re-pin it in place: the run record edited (``edit_run``), its digest, the
    SHA256SUMS and the marker re-made so done_chain still passes; then ``edit_marker`` on the marker's dict. The
    delta read's B2a reproductions (a validation whose pinned parts disagree with each other)."""
    marker = json.loads(done.read_text())
    rel = marker["run_record"]
    run = json.loads((done.parent / rel).read_text())
    if edit_run:
        edit_run(run)
    (done.parent / rel).write_text(json.dumps(run))
    marker["products"][rel] = ec.sha256_file(done.parent / rel)
    if edit_marker:
        edit_marker(marker)
    sums = done.parent / marker["sha256sums"]
    sums.write_text("".join(f"{d}  {n}\n" for n, d in sorted(marker["products"].items())))
    marker["sha256sums_sha256"] = ec.sha256_file(sums)
    done.write_text(json.dumps(marker))


def rerun_path(done: Path) -> Path:
    return done.parent.parent / f"{done.parent.name}-rerun.json"


def rerun_of(test, done: Path, edit=None, extra_saved=None) -> Path:
    """The validation's PASSING rerun-check (LR's ensemble-rerun/1): one row per validation product, its remade digest
    the validation record's and its saved digest the (stand-in) release manifest's. ``edit`` changes the document."""
    _, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
    shas = {r["product"]: r["product_sha256"] for r in run["side_files"]}
    release_with(test, {**shas, **(extra_saved or {})}, klass=run.get("class") or "x")
    doc = {"schema": "ensemble-rerun/1", "pass": True, "n_checked": len(shas),
           "member_set": {"missing": [], "extra": []},
           "rows": [{"product": n, "pass": True, "saved_sha256": h, "remade_sha256": h, "a3": {}}
                    for n, h in shas.items()]}
    if edit:
        edit(doc)
    path = rerun_path(done)
    path.write_text(json.dumps(doc))
    return path


def rerun_opts(done: Path) -> list[str]:
    q = rerun_path(done)
    return ["--validation-rerun", str(q), "--expect-validation-rerun-sha256", ec.sha256_file(q)]


class FreeB(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.npz, self.bkg = self.root / "in" / "of_inputs_5d.npz", self.root / "in" / "bkg_dump.npz"
        self.npz.parent.mkdir()
        self.npz.write_bytes(npz_bytes())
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
        refs = code_refs(self.root / "saved", ["nominal_a0_s1.npz", "nominal_a0_s2.npz"],
                         {"s5n_pseudo.py": ec.sha256_file(self.deploy / "nd-unfolding/s5n_pseudo.py")})
        out = self.root / "validation"
        mode = cap.RunMode({"definition": "135", "class": KLASS}, refs, writer=w.WRITER, role="pseudo")
        self.assertEqual(w.run(self.argv(out, "--pseudo-seeds", "1:2"), self.mods(), refs, self.deploy,
                               definition="135", mode=mode), 0)
        (done,) = out.glob("*.done")
        rerun_of(self, done)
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
             *rerun_opts(self.val_done),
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
        code = {"s5n_pseudo.py": ec.sha256_file(self.deploy / "nd-unfolding/s5n_pseudo.py")}
        for pid, seed in ((101, "11"), (102, "12")):           # two jobs: their records differ by pid
            refs = code_refs(self.root / f"saved-{seed}", [f"one_{seed}.npz"], code)
            mode = cap.RunMode({"definition": "135"}, refs, writer=w.WRITER, role="pseudo")
            with mock.patch.object(w.os, "getpid", return_value=pid):
                self.assertEqual(w.run(self.argv(d / f"one_{seed}.npz", "--pseudo-seed", seed), self.mods(), refs,
                                       self.deploy, definition="135", mode=mode), 0)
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
        self.refused("not a data class of s5n_pseudo", rows=self.rows(a, (5, 6), klass="LL5D toys"))

    def test_roster_refusals(self):
        a = self.argv(self.root / "refused", "--pseudo-seeds", "5:6")
        self.refused("not exactly one row", rows=self.rows(a, (5,)))                       # s6 not frozen
        self.refused("not exactly one row", rows=[(*r[:4], "c" * 64) for r in self.rows(a, (5, 6))])
        self.refused("2 classes", rows=[self.rows(a, (5,))[0], self.rows(a, (6,), klass="model spread")[0]])

    def test_c_noref_on_135(self):
        """C-NOREF reads the pinned 135 release manifest, never a caller's list (read 1, B1)."""
        a = self.argv(self.root / "refused", "--pseudo-seeds", "5:6")
        entries = [{**e, "receipt": None} for e in self.entries]
        kw = dict(rows=self.rows(a, (5, 6), definition="135"),
                  manifest={"schema": "ensemble-inputs/1", "definition": "135", "inputs": entries}, definition="135")
        with mock.patch.object(cap, "RELEASE_SHA", "c" * 64):                # the release manifest is pinned
            self.refused("the 135 release manifest", **kw)
        rerun_of(self, self.val_done, extra_saved={"nominal_a0_s6.npz": "a" * 64})
        self.refused("C-NOREF", **kw)
        with self.assertRaisesRegex(ValueError, "--saved-manifest"):       # the caller's list is gone
            self.free_opts(extra=("--saved-manifest", "x", "--expect-saved-manifest-sha256", "h"), rows=[])

    def test_c_input_refusals(self):
        self.refused("matches 0", manifest={"schema": "ensemble-inputs/1", "definition": "139",
                                            "inputs": self.entries[:1]})
        self.refused("not its manifest pin", manifest={"schema": "ensemble-inputs/1", "definition": "139",
                                                       "inputs": [self.entries[0],
                                                                  {**self.entries[1], "sha256": "c" * 64}]})
        (self.receipts / "receipts/b.txt").write_text(self.npz_sha)
        self.refused("does not record")

    def test_main_and_repeat_differ_only_in_out_and_share_one_roster_row(self):
        """LR's blocker 1: C-REPEAT runs the same argv at a new --out; the roster binds the argv with --out as a
        token, so one row admits both passes. Any other changed token refuses."""
        main_out, repeat_out = self.root / "main" / "task-1", self.root / "repeat" / "task-1"
        rows = self.rows(self.argv(main_out, "--pseudo-seeds", "5:6"), (5, 6))
        self.assertEqual(rows, self.rows(self.argv(repeat_out, "--pseudo-seeds", "5:6"), (5, 6)))
        self.assertEqual(self.run_free(main_out, rows=rows), 0)
        self.assertEqual(self.run_free(repeat_out, rows=rows), 0)
        for out in (main_out, repeat_out):
            (done,) = out.glob("*.done")
            _, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
            self.assertEqual(run["writer_argv"][run["writer_argv"].index("--out") + 1], str(out))   # the real --out
        a = self.argv(self.root / "x", "--pseudo-seeds", "5:6")
        a[a.index("--npz") + 1] = str(self.root / "in" / "other.npz")
        self.assertNotEqual(cap.argv_sha256(a), rows[0][4])

    def test_roster_argv_forms(self):
        self.assertEqual(cap.roster_argv(["--a", "1", "--out", "/p/q"]), ["--a", "1", "--out", cap.OUT_TOKEN])
        self.assertEqual(cap.roster_argv(["--out=/p/q", "--b"]), [f"--out={cap.OUT_TOKEN}", "--b"])
        self.assertEqual(cap.roster_argv(["--out-bkg", "/k", "--out", "/p"]), ["--out-bkg", "/k", "--out", cap.OUT_TOKEN])
        for bad in (["--a"], ["--out", "/p", "--out=/q"], ["--x", "--out"]):
            with self.assertRaisesRegex(ec.Refused, "--out"):
                cap.roster_argv(bad)

    def test_a_reproduction_class_that_is_not_the_writers(self):
        with self.assertRaisesRegex(ec.Refused, "not a data class of s5n_pseudo"):
            cap.RunMode({"definition": "135", "class": "LL5D toys"}, [], writer=w.WRITER, role="pseudo")
        with self.assertRaisesRegex(ec.Refused, "not a data class"):
            cap.RunMode({"definition": "135", "class": "closure and coverage"}, [], writer=w.WRITER, role="pseudo")

    def test_an_unreadable_input_or_an_unpinned_recorded_field_is_a_refusal(self):
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        self.npz.chmod(0)
        self.addCleanup(self.npz.chmod, 0o644)
        with self.assertRaisesRegex(ec.Refused, "could not be read: PermissionError"):
            mode.check_inputs(files={self.npz: "npz"})
        self.npz.chmod(0o644)
        with self.assertRaisesRegex(ec.Refused, "is not a regular file"):
            mode.check_inputs(files={self.npz.parent: "npz"})
        mode.check_inputs(files={self.npz: "npz"})
        with self.assertRaisesRegex(ec.Refused, "did not pin"):
            mode.expect_recorded({"bkg_dump_sha256": self.bkg})

    def test_a_directory_input_needs_the_census(self):
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        with self.assertRaisesRegex(ec.Refused, "--dir-census"):
            mode.check_inputs(files={self.npz: "npz"}, dirs={self.npz.parent: "bank"})

    def test_split_run_args_keeps_the_modes_apart(self):
        base = ["--definition", "139", "--producer-repo", "p"]
        for argv, needle in ((["--reference-free", *base, "--", "x"], "requires"),
                             ([*base, "--dir-census", "c", "--expect-dir-census-sha256", "h", "--", "x"],
                              "belong to --reference-free"),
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
        self.assertTrue(cap.complete(*args, written=run["side_files"], mode=mode, normalization=run["normalization"])["pass"])
        side = out / cap.SIDE_DIR / run["side_files"][0]["side"]
        side.write_bytes(side.read_bytes() + b"\0")
        rows = cap.complete(*args, written=run["side_files"], mode=mode, normalization=run["normalization"])["rows"]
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

    # ------------------------------------------------------------------------------- #1900 read 1 (codex-school)

    def test_the_validations_rerun_check_binds_its_own_products(self):
        """B2a: the validation's PASS is backed by its rerun-check against the saved 135 references, product by
        product (LR's ensemble-rerun/1); any other document STOPs before the writer."""
        _, run = ec.done_chain(self.val_done, ec.sha256_file(self.val_done), cap.SCHEMA_DONE)
        first = run["side_files"][0]["product"]

        def row(doc):
            return next(r for r in doc["rows"] if r["product"] == first)
        cases = [("not a PASS", lambda d: d.__setitem__("pass", False)),
                 ("not a PASS", lambda d: d.__setitem__("schema", "ensemble-rerun/0")),
                 ("missing or extra", lambda d: d["member_set"].__setitem__("missing", ["x.npz"])),
                 ("missing or extra", lambda d: d["member_set"].__setitem__("extra", ["x.npz"])),
                 ("no rows", lambda d: d.__setitem__("rows", [])),
                 ("not exactly the validation's products", lambda d: d["rows"].pop()),
                 ("not exactly the validation's products", lambda d: d["rows"].append(dict(d["rows"][0]))),
                 ("not a PASS of the validation's product", lambda d: row(d).__setitem__("pass", False)),
                 ("not a PASS of the validation's product", lambda d: row(d).__setitem__("remade_sha256", "c" * 64)),
                 ("not a PASS of the validation's product", lambda d: row(d).__setitem__("saved_sha256", "c" * 64))]
        for needle, edit in cases:
            with self.subTest(needle=needle):
                rerun_of(self, self.val_done, edit=edit)
                self.refused(needle)
        rerun_of(self, self.val_done)
        release_with(self, {})                                   # the saved side is not in the release manifest
        self.refused("not a PASS of the validation's product")
        with self.assertRaisesRegex(ValueError, "--validation-rerun"):   # never without one
            opts = self.free_opts(rows=[])
            argv = ["--reference-free", "--definition", "139", "--producer-repo", str(self.deploy),
                    *[x for k in ("input_manifest", "expect_input_manifest_sha256", "validation",
                                  "expect_validation_sha256", "roster", "expect_roster_sha256")
                      for x in ("--" + k.replace("_", "-"), str(opts[k]))], "--", "x"]
            cap.split_run_args(argv)

    def test_delta_b2_the_validations_parts_must_agree(self):
        """Delta read, BLOCKER 2, the reader's own reproductions: each STOPs before the writer.
        (1) the marker and SHA256SUMS list product digest A while the run record and a PASS rerun-check agree on B;
        (2) complete() failed a product; (3) a product recorded twice; (4) the release class is another;
        (5) the code guard read from other references than the products C-RERUN compared; (6) a rerun row that
        accepted a pins relocation on the caller's word."""
        def first(run):
            return run["side_files"][0]
        cases = [
            ("marker lists other products or digests",
             lambda: republish(self.val_done, lambda r: first(r).__setitem__("product_sha256", "b" * 64))),
            ("complete() did not pass", lambda: republish(
                self.val_done, lambda r: (r["complete"]["rows"][0].__setitem__("pass", False)))),
            ("names a product twice", lambda: republish(
                self.val_done, lambda r: r["side_files"].append(dict(first(r))))),
            ("read from other references", lambda: republish(
                self.val_done, lambda r: r["code_guard"]["rows"][0].__setitem__("reference", "other.npz"))),
        ]
        pristine = {q: q.read_bytes() for q in self.val_done.parent.rglob("*") if q.is_file()}
        for needle, doctor in cases:
            with self.subTest(needle=needle):
                for q, raw in pristine.items():
                    q.write_bytes(raw)
                doctor()
                rerun_of(self, self.val_done)
                self.refused(needle)
        for q, raw in pristine.items():
            q.write_bytes(raw)
        rerun_of(self, self.val_done)
        _, run = ec.done_chain(self.val_done, ec.sha256_file(self.val_done), cap.SCHEMA_DONE)
        release_with(self, {r["product"]: r["product_sha256"] for r in run["side_files"]}, klass="model spread")
        self.refused("is not a 'closure and coverage (F0, 8,545)' product of the release manifest")
        rerun_of(self, self.val_done, edit=lambda d: d["rows"][0].__setitem__(
            "a3", {"pins_pair": {"saved": "a" * 64, "remade": "b" * 64, "relocation_verdict": "PASS", "pass": True}}))
        self.refused("accepted a pins relocation")
        rerun_of(self, self.val_done, edit=lambda d: d["rows"][0].pop("a3"))
        self.refused("has no comparator record")
        # (7) None == None: a run record and a rerun row without digests are no PASS (unit: the marker check aside)
        rerun_of(self, self.val_done)
        q = rerun_path(self.val_done)
        bare = json.loads(json.dumps(run))
        bare["side_files"][0]["product_sha256"] = None
        doc = json.loads(q.read_text())
        doc["rows"] = [dict(r, remade_sha256=None) if r["product"] == bare["side_files"][0]["product"] else r
                       for r in doc["rows"]]
        q.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ec.Refused, "not a PASS of the validation's product"):
            cap.validation_rerun(q, ec.sha256_file(q), bare)

    def test_delta_b1_a_tag_spelled_with_a_directory_stops(self):
        """Delta read, BLOCKER 1, the reader's reproduction: s5p_nullexp with --tag ./foo names ./foo_s1.npz, which
        misses the release entry foo_s1.npz by spelling; the preflight STOPs before any module or writer."""
        a = tn.nargv(self.root / "nx")
        a[a.index("--tag") + 1] = "./cal_sJ"
        for opts in ({"definition": "135"}, self.free_opts(rows=[])):
            mode = cap.RunMode(opts, [self.root / "r.npz"], writer=wn.WRITER, role="null")
            with self.assertRaisesRegex(ec.Refused, "not plain <stem>.npz file names"):
                wn.preflight(a, mode, self.deploy)
        self.assertFalse((self.root / "nx").exists())

    def test_products_must_be_named_stem_npz(self):
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        for bad in (["one_11"], ["./foo_s1.npz"], ["d/foo_s1.npz"], ["..npz"], [".foo_s1.npz"], []):
            with self.assertRaisesRegex(ec.Refused, "not plain <stem>.npz file names"):
                mode.guard(self.deploy, {}, ["--out", "x"], bad)
            mode._guard_key = None

    def test_the_guard_runs_once_for_one_invocation(self):
        refs = code_refs(self.root / "saved-once", ["a.npz"],
                         {"s5n_pseudo.py": ec.sha256_file(self.deploy / "nd-unfolding/s5n_pseudo.py")})
        mode = cap.RunMode({"definition": "135"}, refs, writer=w.WRITER, role="pseudo")
        first = mode.guard(self.deploy, {}, ["--out", "x"], ["a.npz"])
        self.assertTrue(first["pass"])
        self.assertIs(mode.guard(self.deploy, {}, ["--out", "x"], ["a.npz"]), first)
        with self.assertRaisesRegex(ec.Refused, "another invocation"):
            mode.guard(self.deploy, {}, ["--out", "y"], ["a.npz"])

    def test_roster_argv_refuses_an_abbreviated_or_a_candidate_out(self):
        for bad, needle in ((["--ou", "/a", "--out", "/b"], "abbreviates --out"),
                            (["--o=/a", "--out", "/b"], "abbreviates --out"),
                            (["--candidate", "--out=/x", "--", "--out", "/b"], "before the writer argv's --")):
            with self.assertRaisesRegex(ec.Refused, needle, msg=bad):
                cap.roster_argv(bad)
        self.assertEqual(cap.roster_argv(["--candidate", "R", "--", "--out", "/b"]),
                         ["--candidate", "R", "--", "--out", cap.OUT_TOKEN])

    def test_a_receipt_is_a_literal_path_never_a_glob(self):
        """B4: an untracked file named receipts/a*.txt does not pass on the glob's match of a tracked receipt."""
        repo = git_repo(self.root / "globrepo", {"receipts/abc.txt": "unrelated\n"})
        (repo / "receipts" / "a*.txt").write_text(self.npz_sha)
        entry = {"name": "in/of_inputs_5d.npz", "sha256": self.npz_sha, "receipt": "receipts/a*.txt"}
        with self.assertRaisesRegex(ec.Refused, "not a tracked regular file"):
            ec.check_receipts([entry], repo)
        subprocess.run(["git", "-C", str(repo), "--literal-pathspecs", "add", "receipts/a*.txt"], check=True)
        self.assertEqual(ec.check_receipts([entry], repo), {entry["name"]: "receipts/a*.txt"})

    def test_a_fifo_ratio_is_refused_before_it_is_read(self):
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        fifo = self.root / "in" / "ratio.json"
        os.mkfifo(fifo)
        with self.assertRaisesRegex(ec.Refused, "not a regular file"):
            mode.check_inputs(files={self.npz: "npz"}, ratios={fifo: "ratio"})

    def test_a_ratio_is_pinned_then_parsed_from_one_read(self):
        """B4: the embedded rho comes from the bytes that were pinned; a ratio not at its pin STOPs before any rho
        lookup, and a pinned ratio is read once."""
        rho = self.root / "in" / "rho.npz"
        rho.write_bytes(b"rho")
        ratio = self.root / "in" / "h.json"
        ratio.write_text(json.dumps({"schema": "s5p-coarse-ratio/1", "rho_npz": {"path": str(rho)}}))
        (self.receipts / "receipts/b.txt").write_text("\n".join(
            [self.npz_sha, self.bkg_sha, ec.sha256_file(rho), ec.sha256_file(ratio)]) + "\n")
        subprocess.run(["git", "-C", str(self.receipts), "add", "receipts/b.txt"], check=True)

        def mode_with(ratio_sha):
            entries = [*self.entries, {"name": "in/h.json", "sha256": ratio_sha, "receipt": "receipts/b.txt"},
                       {"name": "in/rho.npz", "sha256": ec.sha256_file(rho), "receipt": "receipts/b.txt"}]
            return cap.RunMode(self.free_opts(rows=[], manifest={"schema": "ensemble-inputs/1", "definition": "139",
                                                                 "inputs": entries}),
                               [], writer=w.WRITER, role="pseudo")
        with self.assertRaisesRegex(ec.Refused, r"h.json \(hypothesis\) is not its manifest pin"):
            mode_with("c" * 64).check_inputs(files={self.npz: "npz"}, ratios={ratio: "hypothesis"})
        reads, plain = [], []
        real, real_plain = cap.open_noatime, Path.read_bytes

        def counting(path):                             # every open of the ratio, all through O_NOATIME (re-smoke 3)
            if Path(path) == ratio:
                reads.append(path)
            return real(path)

        def plain_read(path):
            if Path(path) == ratio:
                plain.append(path)
            return real_plain(path)
        with mock.patch.object(cap, "open_noatime", counting), mock.patch.object(Path, "read_bytes", plain_read):
            res = mode_with(ec.sha256_file(ratio)).check_inputs(files={self.npz: "npz"}, ratios={ratio: "hypothesis"})
        self.assertEqual((len(reads), plain), (1, []))
        self.assertEqual(res["n_files"], 3)                     # the signal, the ratio and the rho it names

    def test_census_options_without_a_directory_input_are_refused(self):
        opts = self.free_opts(rows=[], extra=("--dir-census", "c", "--expect-dir-census-sha256", "h"))
        mode = cap.RunMode(opts, [], writer=w.WRITER, role="pseudo")
        with self.assertRaisesRegex(ec.Refused, "reads no directory"):
            mode.check_inputs(files={self.npz: "npz"})

    def test_the_reference_free_mode_needs_the_signal_and_background_named(self):
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        mode.check_inputs(files={self.npz: "npz"})
        with self.assertRaisesRegex(ec.Refused, "names no input for bkg_dump_sha256"):
            mode.expect_recorded({"input_npz_sha256": self.npz, "bkg_dump_sha256": None})

    def test_an_extra_written_product_or_an_unreadable_one_fails_complete(self):
        """M6: complete() fails a run that wrote a product it does not expect, and fails (never raises on) an
        unreadable product."""
        out = self.root / "free"
        self.assertEqual(self.run_free(out), 0)
        (done,) = out.glob("*.done")
        _, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
        names = [r["product"] for r in run["side_files"]]
        args = (out, names, dict.fromkeys(names, True), "139")
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        stray = {**run["side_files"][0], "product": "stray.npz"}
        res = cap.complete(*args, written=[*run["side_files"], stray], mode=mode, normalization=run["normalization"])
        self.assertEqual((res["pass"], res["unexpected_products"], res["n_pass"]), (False, ["stray.npz"], 2))
        (out / names[0]).write_bytes(b"not an npz")
        res = cap.complete(*args, written=run["side_files"], mode=mode, normalization=run["normalization"])
        self.assertFalse(res["pass"])
        self.assertIn("unreadable", res["rows"][0])
        self.assertTrue(res["rows"][1]["pass"])

    def test_the_normalization_is_the_pinned_npz_s_in_the_record_and_every_side(self):
        """LR's spec (the director, 2026-12-09): data_pot, n_nucleons and the flux digest of the --npz, bound to its
        C-INPUT pin, in the run record and every side file. The expected values are computed here, not by the code."""
        import hashlib
        out = self.root / "free"
        self.assertEqual(self.run_free(out), 0)
        want = {"source": "--npz", "input_npz_sha256": self.npz_sha, "data_pot": 1.25e20, "n_nucleons": 3.5e30,
                "flux_cv_sha256": hashlib.sha256(np.array([1.0, 1.5, 2.0], "<f8").tobytes()).hexdigest(),
                "flux_cv_dtype": "<f8", "flux_cv_shape": [3], "extraction": ec.NPZ_EXTRACTION}
        (done,) = out.glob("*.done")
        _, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
        self.assertEqual(run["normalization"], want)
        for rec in run["side_files"]:
            _, side = ec.read_npz_hashed(out / cap.SIDE_DIR / rec["side"])
            self.assertEqual(json.loads(str(side["meta"]))["normalization"], want)

    def test_a_changed_flux_is_another_digest_and_stops_the_reference_free_run(self):
        """A --npz with another flux has another flux digest; in the reference-free mode it is also another file than
        C-INPUT pinned, so the run STOPs before the writer."""
        before = ec.normalization_of_npz(self.npz)
        self.npz.write_bytes(npz_bytes(flux=(1.0, 1.5, 2.5)))
        self.assertNotEqual(ec.normalization_of_npz(self.npz)["flux_cv_sha256"], before["flux_cv_sha256"])
        calls = []
        mods = self.mods()
        real = mods["s5e_candidate"].main
        mods["s5e_candidate"].main = lambda argv: calls.append(1) or real(argv)
        a = self.argv(self.root / "free", "--pseudo-seeds", "5:6")
        mode = cap.RunMode(self.free_opts(rows=self.rows(a, range(5, 7))), [], writer=w.WRITER, role="pseudo")
        with self.assertRaisesRegex(ec.Refused, "C-INPUT"):
            w.run(a, mods, None, self.deploy, definition="139", mode=mode)
        self.assertEqual(calls, [])

    def test_side_files_are_bitwise_equal_on_two_nodes(self):
        """C-REPEAT with the normalization in the side meta: two runs of one member on two nodes write side files
        equal byte for byte (the normalization holds nothing per-run)."""
        sides = []
        for k, node in enumerate(("nid00001", "nid00002")):
            env = {"SLURMD_NODENAME": node, "SLURM_JOB_ID": str(1000 + k)}
            with mock.patch.dict(os.environ, env), mock.patch.object(socket, "gethostname", return_value=node):
                self.assertEqual(self.run_free(self.root / f"node{k}"), 0)
            sides.append(sorted((q.name, q.read_bytes()) for q in (self.root / f"node{k}" / cap.SIDE_DIR).glob("*.union.npz")))
        self.assertEqual(len(sides[0]), 2)
        self.assertEqual(sides[0], sides[1])

    def test_delta_majors_direct_extra_npz_bad_meta_and_inputs_after_the_writer(self):
        """Delta read, MAJOR 6 and 4: an npz the writer wrote itself (no capture record) beside its products fails
        complete() unless it was there before the writer; a product whose meta is not JSON fails its row and never
        raises; an input changed after C-INPUT (between the preflight and the writer's own open) fails
        recheck_inputs."""
        out = self.root / "free"
        self.assertEqual(self.run_free(out), 0)
        (done,) = out.glob("*.done")
        _, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
        names = [r["product"] for r in run["side_files"]]
        args = (out, names, dict.fromkeys(names, True), "139")
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        before = cap.npz_listing(out)
        np.savez(out / "direct.npz", x=np.zeros(1))
        res = cap.complete(*args, written=run["side_files"], mode=mode, normalization=run["normalization"], before=before)
        self.assertEqual((res["pass"], res["unexpected_products"]), (False, ["direct.npz"]))
        res = cap.complete(*args, written=run["side_files"], mode=mode, normalization=run["normalization"], before=before | {"direct.npz"})
        self.assertTrue(res["pass"], res)
        (out / "direct.npz").unlink()
        meta_bad = out / names[0]
        with np.load(meta_bad, allow_pickle=False) as z:
            arrays = {k: z[k] for k in z.files}
        for bad in ("{not json", "[1]"):                       # not JSON; JSON but not an object
            arrays["meta"] = np.array(bad)
            np.savez(meta_bad, **arrays)
            res = cap.complete(*args, written=run["side_files"], mode=mode, normalization=run["normalization"], before=before)
            self.assertFalse(res["pass"])
            self.assertIn("unreadable", res["rows"][0])
        mode = cap.RunMode(self.free_opts(rows=[]), [], writer=w.WRITER, role="pseudo")
        mode.check_inputs(files={self.npz: "npz", self.bkg: "bkg"})
        self.assertTrue(mode.recheck_inputs()["pass"])
        self.npz.write_bytes(b"swapped")
        after = mode.recheck_inputs()
        self.assertFalse(after["pass"])
        self.assertEqual(list(after["changed"]), [str(Path(os.path.abspath(self.npz)))])

    def test_delta_a_file_added_to_the_producer_while_the_writer_runs_fails_the_run(self):
        """BLOCKER 3 through the wrapper (run 1, D-B3-s5n-after-weak survived): an untracked module appearing in the
        producer tree during the writer (a lazy import's shadow) FAILS the run via origins_after, which scans again."""
        prod = git_repo(self.root / "prod", {"nd-unfolding/lrprod_tracked.py": "T = 1\n"})
        saved_path = list(sys.path)
        self.addCleanup(lambda: sys.path.__setitem__(slice(None), saved_path))
        dirs = cap.producer_first(prod, ("nd-unfolding",))
        out = self.root / "free"
        a = self.argv(out, "--pseudo-seeds", "5:6")
        opts = self.free_opts(rows=self.rows(a, range(5, 7)))
        mode = cap.RunMode(opts, [], writer=w.WRITER, role="pseudo")
        mods = self.mods()
        mods["_producer_dirs"] = dirs
        mods["_producer_root"] = dirs.root
        real = mods["s5e_candidate"].main

        def shadow(argv):
            (prod / "nd-unfolding" / "lrprod_late.py").write_text("RAN = True\n")
            return real(argv)
        mods["s5e_candidate"].main = shadow
        self.assertEqual(w.run(a, mods, None, self.deploy, definition="139", mode=mode), w.RC_STOP)
        rec = json.loads(next((out / cap.SIDE_DIR).glob("RUN-*.json")).read_text())
        self.assertFalse(rec["module_origins_after"]["pass"])
        self.assertIn("untracked", rec["module_origins_after"]["error"])
        self.assertEqual(rec["verdict"], "FAIL")

    def test_delta_an_input_swapped_while_the_writer_runs_fails_the_run(self):
        """MAJOR 4 through the wrapper: the writer's own open sees another file than C-INPUT pinned; the run FAILS
        (inputs_after) and its marker says FAIL."""
        out = self.root / "free"
        a = self.argv(out, "--pseudo-seeds", "5:6")
        opts = self.free_opts(rows=self.rows(a, range(5, 7)))
        mode = cap.RunMode(opts, [], writer=w.WRITER, role="pseudo")
        mods = self.mods()
        real = mods["s5e_candidate"].main

        def swap(argv):
            self.bkg.write_bytes(b"another background")
            return real(argv)
        mods["s5e_candidate"].main = swap
        self.assertEqual(w.run(a, mods, None, self.deploy, definition="139", mode=mode), w.RC_STOP)
        rec = json.loads(next((out / cap.SIDE_DIR).glob("RUN-*.json")).read_text())
        self.assertFalse(rec["inputs_after"]["pass"])
        self.assertEqual(rec["verdict"], "FAIL")

    def cli(self, rows, *, manifest=None):
        """The wrapper CLI's options of free_opts."""
        opts = self.free_opts(rows=rows)
        if manifest is not None:
            opts["input_manifest"] = manifest
        return ["run", "--reference-free", "--definition", "139", "--producer-repo", str(self.deploy),
                *[x for k in ("input_manifest", "expect_input_manifest_sha256", "validation", "expect_validation_sha256",
                              "validation_rerun", "expect_validation_rerun_sha256", "roster", "expect_roster_sha256")
                  for x in ("--" + k.replace("_", "-"), str(opts[k]))]]

    def test_each_wrapper_main_stops_on_a_failed_read_before_any_producer_import(self):
        """M7 and B2b (1): a missing input manifest gives the one STOP line and RC_STOP from every wrapper's main, and
        no producer module is imported; ll5d_b's --stat-reference-argv read is inside the same handler."""
        base = self.cli([], manifest=self.root / "absent.json")
        cases = ((w, "ens_s5n_pseudo", self.argv(self.root / "o1", "--pseudo-seeds", "5:6"), []),
                 (wp, "ens_pvl_unfold", tn.pargv(self.root / "o2" / "L-5D-PV_e_nuwro.npz"), []),
                 (wn, "ens_s5p_nullexp", tn.nargv(self.root / "o3"), []),
                 (wl, "ens_ll5d_b", tl.argv(self.root / "o4"), []),
                 (wl, "ens_ll5d_b", tl.argv(self.root / "o5"), ["--stat-reference-argv", str(self.root / "no.json")]))
        for mod, key, wargv, extra in cases:
            with self.subTest(key=key, extra=extra), \
                    mock.patch.object(mod, "load_modules", side_effect=AssertionError("imported")) as lm:
                so = io.StringIO()
                with contextlib.redirect_stdout(so):
                    rc = mod.main([*base, *extra, "--", *wargv])
                self.assertEqual(rc, mod.RC_STOP)
                line = json.loads(so.getvalue().strip().splitlines()[-1])
                self.assertEqual(line[key], "STOP")
                self.assertRegex(line["refused"], r"^(FileNotFoundError|Refused): .*(absent|no)\.json")
                lm.assert_not_called()

    def test_the_main_runs_the_guard_before_the_modules_and_pins_them(self):
        """B2b (1): a guard refusal stops main before load_modules; a passing guard hands load_modules the code set
        it pinned, and run() reuses that guard."""
        a = self.argv(self.root / "m-refused", "--pseudo-seeds", "5:6")
        with mock.patch.object(w, "load_modules", side_effect=AssertionError("imported")) as lm, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(w.main([*self.cli([]), "--", *a]), w.RC_STOP)       # no roster row
        lm.assert_not_called()
        a = self.argv(self.root / "m-pass", "--pseudo-seeds", "5:6")
        seen = {}

        def load(repo, pinned=None):
            seen["pinned"] = pinned
            return self.mods()
        with mock.patch.object(w, "load_modules", load), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(w.main([*self.cli(self.rows(a, (5, 6))), "--", *a]), 0)
        self.assertEqual(seen["pinned"], {"s5n_pseudo.py": ec.sha256_file(self.deploy / "nd-unfolding/s5n_pseudo.py")})

    def test_an_untracked_or_changed_producer_module_stops(self):
        """B2b (2): every loaded producer module is the deploy's tracked blob and the guard's pinned digest; an
        untracked shadow earlier on the path STOPs."""
        repo = git_repo(self.root / "prod", {"nd-unfolding/lrshadow_mod.py": "X = 1\n"})
        nd = repo / "nd-unfolding"
        pv = nd / "pv-ladder"
        pv.mkdir()
        self.addCleanup(sys.modules.pop, "lrshadow_mod", None)

        def load(path):
            spec = importlib.util.spec_from_file_location("lrshadow_mod", path)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            sys.modules["lrshadow_mod"] = m
            return m
        sha = ec.sha256_file(nd / "lrshadow_mod.py")
        m = load(nd / "lrshadow_mod.py")
        self.assertTrue(cap.check_module_origins([pv, nd], {"m": m}, pinned={"lrshadow_mod.py": sha}, root=repo)["tracked"]["pass"])
        with self.assertRaisesRegex(ec.Refused, "not the guard's pinned"):
            cap.check_module_origins([pv, nd], {"m": m}, pinned={"lrshadow_mod.py": "c" * 64}, root=repo)
        (pv / "lrshadow_mod.py").write_text("X = 1\n")          # an untracked shadow, earlier on the path
        m = load(pv / "lrshadow_mod.py")
        with self.assertRaisesRegex(ec.Refused, "not a tracked file"):
            cap.check_module_origins([pv, nd], {"m": m}, pinned={"lrshadow_mod.py": sha}, root=repo)
        (pv / "lrshadow_mod.py").unlink()
        (nd / "lrshadow_mod.py").write_text("X = 2\n")           # tracked, changed in the work tree
        m = load(nd / "lrshadow_mod.py")
        with self.assertRaisesRegex(ec.Refused, "not a tracked file"):
            cap.check_module_origins([pv, nd], {"m": m}, root=repo)


FAKE_NOATIME = 1 << 30           # off Linux: a flag bit the emulated kernel below strips and honours


class _AtimeKept:
    """A file object whose reads leave the file's atime as it was at open: what O_NOATIME does in the kernel."""

    def __init__(self, fh, path, atime_ns):
        self._fh, self._path, self._atime_ns = fh, path, atime_ns

    def __getattr__(self, k):
        return getattr(self._fh, k)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        if not self._fh.closed:
            self._fh.close()
            os.utime(self._path, ns=(self._atime_ns, os.stat(self._path).st_mtime_ns))


@contextlib.contextmanager
def noatime_kernel():
    """On Linux, the real O_NOATIME. Elsewhere (macOS has none) an emulation inside ens_capture only: an os.open
    carrying FAKE_NOATIME keeps the file's atime; every other open, and every open by any other module, is plain."""
    if sys.platform.startswith("linux") and getattr(os, "O_NOATIME", 0):
        yield
        return
    real_open, real_fdopen, kept = os.open, os.fdopen, {}

    class OsView:
        def __getattr__(self, k):
            return getattr(os, k)

        def open(self, path, flags, *a):
            fd = real_open(path, flags & ~FAKE_NOATIME, *a)
            if flags & FAKE_NOATIME:
                kept[fd] = (path, os.fstat(fd).st_atime_ns)
            return fd

        def fdopen(self, fd, *a, **kw):
            fh = real_fdopen(fd, *a, **kw)
            return _AtimeKept(fh, *kept.pop(fd)) if fd in kept else fh
    with mock.patch.object(cap, "os", OsView()), mock.patch.object(cap, "NOATIME", FAKE_NOATIME):
        yield


def sibling_guard(paths):
    """A sibling member's writer guard, the real one (fd_1b_inv.open_noatime / atime_check): each path opened once,
    its atime recorded. Off Linux the guard's own open is plain (it reads nothing, so moves nothing)."""
    sys.path.insert(0, str(_T.parent))
    import fd_1b_inv as inv
    inv.OPENED.clear()
    flag = mock.patch.object(inv, "NOATIME_FLAG", inv.NOATIME_FLAG or 0)
    with flag:
        for p in paths:
            inv.open_noatime(p).close()
    return inv


class SharedInputAtime(unittest.TestCase):
    """LL5D re-smoke 3 (2026-12-11): the wrapper's own reads of a SHARED input (C-INPUT at the start, the
    normalization, the delta re-hash after its writer) must not move the input's atime under a sibling member whose
    writer guards it (ll5d_b exits 8 on a moved atime). Each input's atime is set before its mtime first, so any plain
    read moves it (relatime's rule on Linux; macOS's too). FreeB's world, without re-running FreeB's tests."""
    setUp, argv, mods, validation, free_opts, rows = (FreeB.setUp, FreeB.argv, FreeB.mods, FreeB.validation,
                                                      FreeB.free_opts, FreeB.rows)

    def age(self, *paths):
        for p in paths:
            st = os.stat(p)
            os.utime(p, ns=(st.st_mtime_ns - 10 ** 10, st.st_mtime_ns))

    def mode(self):
        a = self.argv(self.root / "free", "--pseudo-seeds", "5:6")
        return cap.RunMode(self.free_opts(rows=self.rows(a, range(5, 7))), [], writer=w.WRITER, role="pseudo")

    def wrapper_reads(self, mode):
        """What a member's wrapper reads of the shared inputs, in order: C-INPUT, the normalization, the delta re-hash
        (ens_ll5d_b.run: check_inputs, normalization, then recheck_inputs after the writer)."""
        res = mode.check_inputs(files={self.npz: "npz", self.bkg: "bkg"})
        norm = cap.normalization(self.npz, mode)
        after = mode.recheck_inputs()
        return res, norm, after

    def test_a_member_s_reads_leave_a_sibling_s_guarded_atimes_alone(self):
        mode = self.mode()
        self.age(self.npz, self.bkg)
        inv = sibling_guard([self.npz, self.bkg])        # the sibling's writer is running: its guard is open
        with noatime_kernel():
            res, norm, after = self.wrapper_reads(mode)
        self.assertTrue(res["pass"] and after["pass"], (res, after))
        self.assertEqual(norm["input_npz_sha256"], self.npz_sha)
        chk = inv.atime_check()
        self.assertEqual(sorted(chk["files"]), sorted(map(str, (self.npz, self.bkg))))
        self.assertEqual(chk["moved"], [])

    def test_the_old_plain_reads_move_both_inputs_under_the_guard(self):
        """The guard sees bkg_dump.npz as well as of_inputs: the pre-fix plain re-hash (ensemble_common.sha256_file)
        moves BOTH. So a bkg that did not trip in re-smoke 3 is not explained by the guard missing it."""
        mode = self.mode()
        mode.check_inputs(files={self.npz: "npz", self.bkg: "bkg"})
        self.age(self.npz, self.bkg)
        inv = sibling_guard([self.npz, self.bkg])
        with mock.patch.object(cap, "sha256_file_noatime", ec.sha256_file):
            self.assertTrue(mode.recheck_inputs()["pass"])
        self.assertEqual(inv.atime_check()["moved"], sorted(map(str, (self.npz, self.bkg))))

    def test_each_read_alone_would_move_the_atime_if_it_were_plain(self):
        """Mutation-style: each of the three wrapper reads, made plain again, is caught by the sibling's guard."""
        plain_open = lambda p: open(p, "rb")              # noqa: E731
        for name in ("check_inputs", "normalization", "recheck_inputs"):
            with self.subTest(read=name):
                mode = self.mode()
                with noatime_kernel():
                    if name != "check_inputs":
                        mode.check_inputs(files={self.npz: "npz", self.bkg: "bkg"})
                self.age(self.npz, self.bkg)
                inv = sibling_guard([self.npz, self.bkg])
                with noatime_kernel(), mock.patch.object(cap, "open_noatime", plain_open):
                    if name == "check_inputs":
                        mode.check_inputs(files={self.npz: "npz", self.bkg: "bkg"})
                    elif name == "normalization":
                        cap.normalization(self.npz, mode)
                    else:
                        mode.recheck_inputs()
                want = [str(self.npz)] if name == "normalization" else sorted(map(str, (self.npz, self.bkg)))
                self.assertEqual(inv.atime_check()["moved"], want)

    def test_a_census_hash_and_a_ratio_read_keep_atimes(self):
        """dir_census's per-file hash and a coarse ratio's one read go through O_NOATIME as well."""
        self.age(self.npz, self.bkg)
        inv = sibling_guard([self.npz, self.bkg])
        with noatime_kernel():
            self.assertEqual(cap.sha256_file_noatime(self.npz), self.npz_sha)
            self.assertEqual(cap.read_bytes_noatime(self.bkg), b"background")
        self.assertEqual(inv.atime_check()["moved"], [])

    def test_ensemble_common_and_ensemble_data_are_main_s_bytes(self):
        """The helpers live in ens_capture.py, not in these two: they are ensemble_data's wrapper_code_digests, which
        every 135 validation binds (C-SAMECODE: refree-leg's, and pilot-c's that 139 production uses), so a byte here
        voids them (the director, 2026-12-11). The digests are main's at 0ccc77bde556."""
        want = {"ensemble_common.py": "6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70",
                "ensemble_data.py": "cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6"}
        here = _T.parent / "ensemble"
        self.assertEqual({n: ec.sha256_file(here / n) for n in want}, want)
        self.assertFalse(hasattr(ec, "open_noatime") or hasattr(ec, "sha256_file_noatime"))

    def test_linux_without_the_flag_refuses_instead_of_a_plain_read(self):
        with mock.patch.object(cap, "NEED_NOATIME", True), mock.patch.object(cap, "NOATIME", 0), \
                mock.patch.object(cap.os, "open", side_effect=AssertionError("opened")):
            for f in (cap.sha256_file_noatime, cap.read_bytes_noatime, cap.open_noatime):
                with self.subTest(f=f.__name__), self.assertRaisesRegex(ec.Refused, "no os.O_NOATIME on Linux"):
                    f(self.npz)
            with self.assertRaisesRegex(ec.Refused, "no os.O_NOATIME on Linux"):
                self.mode().check_inputs(files={self.npz: "npz"})

    def test_a_failed_wrap_closes_the_descriptor(self):
        fds = []
        real = os.open

        def spy(path, flags, *a):
            fds.append(real(path, flags, *a))
            return fds[-1]
        with mock.patch.object(cap.os, "open", spy), self.assertRaises(IsADirectoryError):
            cap.open_noatime(self.npz.parent)
        self.assertEqual(len(fds), 1)
        with self.assertRaises(OSError):
            os.fstat(fds[0])

    def test_the_noatime_flag_is_passed_to_the_open(self):
        seen = []
        real = os.open

        def spy(path, flags, *a):
            seen.append((Path(path), flags))
            return real(path, flags & ~FAKE_NOATIME, *a)
        with mock.patch.object(cap, "NOATIME", FAKE_NOATIME), mock.patch.object(cap.os, "open", spy):
            cap.sha256_file_noatime(self.npz)
        self.assertEqual(seen, [(self.npz, os.O_RDONLY | FAKE_NOATIME)])


class World:
    """Real input files and directories, a receipts repository, an ensemble-inputs/1 manifest and the array's
    first-step directory census, for one wrapper's realistic argv."""

    def __init__(self, root: Path, files: dict, dirs: dict):
        self.root = root
        self.inp = root / "stage"
        self.paths, self.entries = {}, []
        for flag, rel in files.items():                      # --flag -> a file under stage/
            q = self.inp / rel
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(npz_bytes() if flag == "--npz" else f"{flag} bytes".encode())
            self.paths[flag] = q
        for flag, (name, n) in dirs.items():                 # --flag -> stage/<name>/ with n files, one nested
            d = self.inp / name
            for k in range(n):
                q = d / ("sub" if k == 0 else "") / f"f{k}.npz"
                q.parent.mkdir(parents=True, exist_ok=True)
                q.write_bytes(f"{name} {k}".encode())
            self.paths[flag] = d
        for q in sorted(self.inp.rglob("*")):
            if q.is_file():
                self.entries.append({"name": q.relative_to(self.inp).as_posix(), "sha256": ec.sha256_file(q),
                                     "receipt": "receipts/stage.txt"})
        self.receipts = git_repo(root / "wrapper", {"receipts/stage.txt": "".join(
            f"{e['sha256']}  {e['name']}\n" for e in self.entries)})
        self.manifest = root / "inputs.json"
        self.manifest.write_text(json.dumps({"schema": "ensemble-inputs/1", "definition": "139",
                                             "inputs": self.entries}))
        self.dirs = {self.paths[f]: f.lstrip("-") for f in dirs}
        self.census = root / "census.json"
        self.census_sha = cap.dir_census("139", self.manifest, ec.sha256_file(self.manifest), self.dirs,
                                         self.census) if dirs else None

    def opts(self, deploy, validation, roster):
        census = ["--dir-census", str(self.census), "--expect-dir-census-sha256", self.census_sha] \
            if self.census_sha else []
        _, _, opts = cap.split_run_args(
            ["--reference-free", "--definition", "139", "--producer-repo", str(deploy),
             "--input-manifest", str(self.manifest), "--expect-input-manifest-sha256", ec.sha256_file(self.manifest),
             "--validation", str(validation), "--expect-validation-sha256", ec.sha256_file(validation),
             *rerun_opts(validation),
             "--roster", str(roster), "--expect-roster-sha256", ec.sha256_file(roster), *census, "--", "x"])
        return opts


def recording(mods, fields):
    """The stand-in writer records its inputs' digests in each product's meta, as the real writers do."""
    s5n = mods["s5n_pseudo"]
    real = s5n.write_product

    def write_product(out, arrays, meta):
        meta = json.loads(json.dumps(meta))
        for key, digest in fields.items():
            cur = meta
            *head, last = key.split(".")
            for part in head:
                cur = cur.setdefault(part, {})
            cur[last] = digest
        return real(out, arrays, meta)
    s5n.write_product = write_product
    return mods


class Wrappers(unittest.TestCase):
    """LR's blocker 2: one reference-free invocation per (B) wrapper on a realistic argv, through its own run(),
    with its directory inputs checked against the census; and the census's STOPs (the director, 2026-12-09)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def deploy(self, producer):
        return git_repo(self.root / "deploy", {f"nd-unfolding/{producer}": "writer v1\n"})

    def validation(self, deploy, producer, runner, klass, names):
        """The class's passing 135 reproduction run of this wrapper, role and class, its code references the saved
        products it reproduces."""
        refs = code_refs(self.root / "saved", names, {producer: ec.sha256_file(deploy / "nd-unfolding" / producer)})
        where = self.root / "validation"
        self.assertEqual(runner(where, {"definition": "135", "class": klass}, refs), 0)
        (done,) = where.glob("*.done")
        rerun_of(self, done)
        return done

    def roster(self, rows):
        r = self.root / f"roster-{len(list(self.root.glob('roster-*')))}.tsv"
        r.write_text("\n".join(["# ensemble-roster/1", "\t".join(ec.ROSTER_COLUMNS),
                                *("\t".join(x) for x in rows)]) + "\n")
        return r

    def passes(self, world, writer, producer, klass, argv_of, names, runner, where_of):
        deploy = self.deploy(producer)
        with mock.patch.object(cap, "RECEIPT_REPO", world.receipts):
            val = self.validation(deploy, producer, lambda out, o, refs: runner(argv_of(out), o, refs, deploy, None),
                                  klass, names)
            out = self.root / "free" / "main"
            a = argv_of(out)
            rows = [("139", klass, writer, n[:-4], cap.argv_sha256(a)) for n in names]
            opts = world.opts(deploy, val, self.roster(rows))
            self.assertEqual(runner(a, opts, None, deploy, world), 0)
            (done,) = where_of(out).glob("*.done")
            _, run = ec.done_chain(done, ec.sha256_file(done), cap.SCHEMA_DONE)
        self.assertEqual((run["verdict"], run["mode"], run["class"]), ("PASS", "reference-free", klass))
        self.assertEqual(run["dir_census"], world.census_sha and {"path": str(world.census.resolve()),
                                                                   "sha256": world.census_sha})
        n_dir = sum(1 for d in world.dirs for q in d.rglob("*") if q.is_file())
        self.assertEqual(run["input_check"]["n_dir_files"], n_dir)
        self.assertEqual(len(run["inputs"]), len(world.entries))
        return run

    # -------------------------------------------------------------------------------------- one per wrapper

    def ll5d_world(self):
        return World(self.root, {"--npz": "of_inputs_5d.npz", "--bkg": "bkg_dump.npz", "--pins": "pins.json",
                                 "--flux-constraint": "flux_constraint.json", "--flux-table": "flux_table.tsv",
                                 "--manifest": "sf1/inputs-sha256.txt"},
                     {"--bank": ("bank", 3), "--detector-dir": ("bank_detector", 2), "--prep": ("prep", 10)})

    def ll5d_runner(self, world_files=None):
        def runner(a, opts, refs, deploy, world):
            mods, _ = tl.make_mods()
            inner = mods["ll5d_b"].main

            def main(argv):                                  # the stand-in parses only its own options
                keep, skip = [], False
                for x in argv:
                    if skip:
                        skip = False
                    elif x in [f"--{k}" for k in wl.READ_ARGS]:
                        skip = True
                    else:
                        keep.append(x)
                return inner(keep)
            mods["ll5d_b"].main = main
            if world is not None:
                recording(mods, {"input_npz_sha256": ec.sha256_file(world.paths["--npz"]),
                                 "bkg_dump_sha256": ec.sha256_file(world.paths["--bkg"])})
            mode = cap.RunMode(opts, refs, writer=wl.WRITER, role="toy")
            return wl.run(a, None, mods, refs, deploy, definition=opts["definition"], mode=mode)
        return runner

    def ll5d_argv(self, world):
        def argv_of(out):
            extra = [x for f, q in world.paths.items() for x in (f, str(q)) if f != "--npz"]
            a = tl.argv(out, extra=extra)
            a[a.index("--npz") + 1] = str(world.paths["--npz"])
            return a
        return argv_of

    def test_ll5d_b_reference_free_with_prep_as_a_directory(self):
        world = self.ll5d_world()
        self.passes(world, wl.WRITER, "ll5d_b.py", "LL5D toys", self.ll5d_argv(world),
                    ["ll5d_g18_toy_all_3620000.npz", "ll5d_g18_toy_minus2_3620000.npz"], self.ll5d_runner(),
                    lambda out: out)

    def test_s5p_nullexp_reference_free(self):
        world = World(self.root, {"--npz": "of_inputs_5d.npz", "--bkg": "bkg_dump.npz", "--hypothesis": "h.json",
                                  "--rho": "rho.npz"},
                      {"--bank": ("cv_bank", 3), "--detector-dir": ("det", 2)})
        hyp = world.paths["--hypothesis"]                   # an s5p-coarse-ratio/1 naming its rho npz
        hyp.write_text(json.dumps({"schema": "s5p-coarse-ratio/1", "rho_npz": {"path": str(world.paths["--rho"])}}))
        for e in world.entries:
            if e["name"] == "h.json":
                e["sha256"] = ec.sha256_file(hyp)
        world.manifest.write_text(json.dumps({"schema": "ensemble-inputs/1", "definition": "139",
                                              "inputs": world.entries}))
        (world.receipts / "receipts/stage.txt").write_text("".join(f"{e['sha256']}\n" for e in world.entries))
        subprocess.run(["git", "-C", str(world.receipts), "add", "receipts/stage.txt"], check=True)
        world.census.unlink()
        world.census_sha = cap.dir_census("139", world.manifest, ec.sha256_file(world.manifest), world.dirs,
                                          world.census)

        def argv_of(out):
            return ["--npz", str(world.paths["--npz"]), "--bkg", str(world.paths["--bkg"]),
                    "--bank", str(world.paths["--bank"]), "--detector-dir", str(world.paths["--detector-dir"]),
                    "--hypothesis", str(hyp), "--tag", "cal_sJ", "--pseudo-seeds", "100:101", "--out", str(out)]

        def runner(a, opts, refs, deploy, w_):
            mods = tn.nullexp_mods()
            if w_ is not None:
                recording(mods, {"input_npz_sha256": ec.sha256_file(w_.paths["--npz"]),
                                 "bkg_dump_sha256": ec.sha256_file(w_.paths["--bkg"]),
                                 "hypothesis.sha256": ec.sha256_file(hyp)})
            return wn.run(a, mods, refs, deploy, definition=opts["definition"], mode=wn.run_mode(opts, refs or [], a))
        run = self.passes(world, wn.WRITER, "s5p_nullexp.py", "closure and coverage (F0, 8,545)", argv_of,
                          ["cal_sJ_s100.npz", "cal_sJ_s101.npz"], runner, lambda out: out)
        self.assertIn(str(world.paths["--rho"].resolve()), {str(Path(k).resolve()) for k in run["inputs"]})

    def test_pvl_unfold_reference_free(self):
        world = World(self.root, {"--npz": "of_inputs_5d.npz", "--bkg": "bkg_dump.npz", "--ratio": "ratios/nuwro.json"},
                      {})
        argv_of, runner = self.pvl_parts(world)
        self.passes(world, wp.WRITER, "pvl_unfold.py", "model spread", argv_of, ["L-5D-PV_e_nuwro.npz"], runner,
                    lambda out: out)

    def pvl_parts(self, world):
        def argv_of(out):
            a = tn.pargv(out / "L-5D-PV_e_nuwro.npz")
            a[a.index("--ratio") + 1] = str(world.paths["--ratio"])
            return [*a, "--npz", str(world.paths["--npz"]), "--bkg", str(world.paths["--bkg"])]

        def runner(a, opts, refs, deploy, w_):
            mods = tn.pvl_mods()
            if w_ is not None:
                recording(mods, {"input_npz_sha256": ec.sha256_file(w_.paths["--npz"]),
                                 "bkg_dump_sha256": ec.sha256_file(w_.paths["--bkg"]),
                                 "ratio_sha256": ec.sha256_file(w_.paths["--ratio"])})
            mode = cap.RunMode(opts, refs, writer=wp.WRITER, role="data")
            return wp.run(a, mods, refs, deploy, definition=opts["definition"], mode=mode)
        return argv_of, runner

    # ------------------------------------------------------------------------------------------ the census

    def census_stop(self, world, change, needle):
        """A change to a directory input after the census STOPs the member before its writer runs."""
        change(world)
        deploy = self.deploy("ll5d_b.py")
        runner, argv_of = self.ll5d_runner(), self.ll5d_argv(world)
        with mock.patch.object(cap, "RECEIPT_REPO", world.receipts):
            val = self.validation(deploy, "ll5d_b.py", lambda out, o, refs: runner(argv_of(out), o, refs, deploy, None),
                                  "LL5D toys", ["ll5d_g18_toy_all_3620000.npz", "ll5d_g18_toy_minus2_3620000.npz"])
            out = self.root / "free" / "main"
            a = argv_of(out)
            rows = [("139", "LL5D toys", wl.WRITER, n[:-4], cap.argv_sha256(a))
                    for n in ("ll5d_g18_toy_all_3620000.npz", "ll5d_g18_toy_minus2_3620000.npz")]
            with self.assertRaises(ec.Refused) as cm:
                runner(a, world.opts(deploy, val, self.roster(rows)), None, deploy, world)
        self.assertIn(needle, str(cm.exception))
        self.assertFalse(out.exists() and any(out.iterdir()), "the writer ran before the refusal")

    def test_census_an_extra_file_stops(self):
        self.census_stop(self.ll5d_world(), lambda w_: (w_.paths["--prep"] / "late.txt").write_text("x"),
                         "extra ['late.txt']")

    def test_census_a_missing_file_stops(self):
        self.census_stop(self.ll5d_world(), lambda w_: (w_.paths["--bank"] / "f1.npz").unlink(),
                         "missing ['f1.npz']")

    def test_census_a_size_or_mtime_change_stops(self):
        def grow(w_):
            q = w_.paths["--detector-dir"] / "f1.npz"
            q.write_bytes(q.read_bytes() + b"!")
        self.census_stop(self.ll5d_world(), grow, "changed after the census")

        def touch(w_):
            q = w_.paths["--bank"] / "sub" / "f0.npz"
            st = q.stat()
            os.utime(q, ns=(st.st_atime_ns, st.st_mtime_ns + 1))
        second = tempfile.TemporaryDirectory()
        self.addCleanup(second.cleanup)
        self.root = Path(second.name)
        self.census_stop(self.ll5d_world(), touch, "changed after the census")

    def test_census_a_replaced_file_of_equal_size_stops(self):
        def replace(w_):                                     # a new inode, same size and mtime
            q = w_.paths["--prep"] / "f3.npz"
            st = q.stat()
            tmp = q.with_name("f3.tmp")
            tmp.write_bytes(q.read_bytes())
            os.utime(tmp, ns=(st.st_atime_ns, st.st_mtime_ns))
            os.replace(tmp, q)
        self.census_stop(self.ll5d_world(), replace, "changed after the census")

    def test_census_a_symlink_stops(self):
        self.census_stop(self.ll5d_world(),
                         lambda w_: (w_.paths["--bank"] / "link.npz").symlink_to(w_.paths["--bank"] / "f1.npz"),
                         "not a regular file")

    def test_census_refusals_at_the_first_step(self):
        world = self.ll5d_world()
        sha = ec.sha256_file(world.manifest)
        with self.assertRaisesRegex(ec.Refused, "written once"):
            cap.dir_census("139", world.manifest, sha, world.dirs, world.census)
        (world.paths["--bank"] / "f1.npz").write_bytes(b"other")
        with self.assertRaisesRegex(ec.Refused, "not its manifest pin"):
            cap.dir_census("139", world.manifest, sha, world.dirs, self.root / "c2.json")
        (world.paths["--bank"] / "extra.npz").write_bytes(b"e")
        with self.assertRaisesRegex(ec.Refused, "extra"):
            cap.dir_census("139", world.manifest, sha, world.dirs, self.root / "c3.json")
        self.assertFalse((self.root / "c2.json").exists() or (self.root / "c3.json").exists())

    def test_a_census_of_another_manifest_or_path_is_refused(self):
        world = self.ll5d_world()
        m2 = self.root / "inputs2.json"
        m2.write_text(world.manifest.read_text() + " ")
        with self.assertRaisesRegex(ec.Refused, "this input manifest"):
            cap.check_census(world.census, world.census_sha, "139", ec.sha256_file(m2))
        census = cap.check_census(world.census, world.census_sha, "139", ec.sha256_file(world.manifest))
        with self.assertRaisesRegex(ec.Refused, "0 records"):
            cap.census_dir(census, world.paths["--bank"], "prep", world.entries)

    def test_census_hash_keeps_a_sibling_s_guarded_atimes(self):
        """LL5D re-smoke 3: dir_census hashes every directory file through O_NOATIME, under a sibling's real guard."""
        world = self.ll5d_world()
        files = sorted(q for d in world.dirs for q in Path(d).rglob("*") if q.is_file())
        self.assertTrue(files)
        for q in files:
            st = os.stat(q)
            os.utime(q, ns=(st.st_mtime_ns - 10 ** 10, st.st_mtime_ns))
        inv = sibling_guard(files)
        with noatime_kernel():
            cap.dir_census("139", world.manifest, ec.sha256_file(world.manifest), world.dirs,
                           self.root / "census-noatime.json")
        chk = inv.atime_check()
        self.assertEqual(sorted(chk["files"]), sorted(map(str, files)))
        self.assertEqual(chk["moved"], [])
        # the control: the same census with a plain hash moves every one of those atimes under the same guard
        for q in files:
            st = os.stat(q)
            os.utime(q, ns=(st.st_mtime_ns - 10 ** 10, st.st_mtime_ns))
        inv = sibling_guard(files)
        with noatime_kernel(), mock.patch.object(cap, "sha256_file_noatime", ec.sha256_file):
            cap.dir_census("139", world.manifest, ec.sha256_file(world.manifest), world.dirs,
                           self.root / "census-plain.json")
        self.assertEqual(inv.atime_check()["moved"], sorted(map(str, files)))

    def test_census_cli(self):
        world = self.ll5d_world()
        out = self.root / "cli-census.json"
        argv = ["census", "--definition", "139", "--input-manifest", str(world.manifest),
                "--expect-input-manifest-sha256", ec.sha256_file(world.manifest),
                *[x for d, r in world.dirs.items() for x in ("--dir", f"{r}={d}")], "--out", str(out)]
        r = subprocess.run([sys.executable, "-B", str(_T.parent / "ensemble" / "ens_capture.py"), *argv],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["sha256"], ec.sha256_file(out))
        r = subprocess.run([sys.executable, "-B", str(_T.parent / "ensemble" / "ens_capture.py"), *argv],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, json.loads(r.stdout)["ens_capture census"]), (2, "STOP"))

    # ------------------------------------------------------------------------------- #1900 read 1 (codex-school)

    def test_pvl_a_validation_of_the_writers_other_class_stops(self):
        """Q5: both classes are pvl_unfold's; a 'closure and coverage' validation does not admit a 'model spread'
        member (the class comparison itself, not check_class)."""
        world = World(self.root, {"--npz": "of_inputs_5d.npz", "--bkg": "bkg_dump.npz", "--ratio": "ratios/nuwro.json"},
                      {})
        argv_of, runner = self.pvl_parts(world)
        deploy = self.deploy("pvl_unfold.py")
        out = self.root / "free" / "main"
        with mock.patch.object(cap, "RECEIPT_REPO", world.receipts):
            val = self.validation(deploy, "pvl_unfold.py",
                                  lambda o, opts, refs: runner(argv_of(o), opts, refs, deploy, None),
                                  "closure and coverage (F0, 8,545)", ["L-5D-PV_e_nuwro.npz"])
            a = argv_of(out)
            rows = [("139", "model spread", wp.WRITER, "L-5D-PV_e_nuwro", cap.argv_sha256(a))]
            with self.assertRaisesRegex(ec.Refused, "the validation's class is not"):
                runner(a, world.opts(deploy, val, self.roster(rows)), None, deploy, world)
        self.assertFalse(out.exists() and any(out.iterdir()), "the writer ran before the refusal")

    def test_census_a_dotdot_spelling_or_a_retargeted_link_stops(self):
        """B3: stage/hop/../bank names stage/bank lexically and other/bank by an open through the link; and a census
        taken through an ancestor link STOPs once the link is retargeted."""
        world = self.ll5d_world()
        sha_m = ec.sha256_file(world.manifest)
        census = cap.check_census(world.census, world.census_sha, "139", sha_m)
        other = self.root / "other" / "child"
        other.mkdir(parents=True)
        (world.inp / "hop").symlink_to(other)
        spelled = f"{world.inp}/hop/../bank"
        with self.assertRaisesRegex(ec.Refused, r"\. or \.\. component"):
            cap.census_dir(census, Path(spelled), "bank", world.entries)
        with self.assertRaisesRegex(ec.Refused, r"\. or \.\. component"):
            cap.dir_census("139", world.manifest, sha_m, {spelled: "bank"}, self.root / "c-dot.json")
        (world.inp / "hop").unlink()
        alias = self.root / "alias"
        alias.symlink_to(world.inp)
        sha = cap.dir_census("139", world.manifest, sha_m, {alias / "bank": "bank"}, self.root / "c-alias.json")
        c2 = cap.check_census(self.root / "c-alias.json", sha, "139", sha_m)
        self.assertEqual(len(cap.census_dir(c2, alias / "bank", "bank", world.entries)), 3)
        copy = self.root / "copy"
        shutil.copytree(world.inp, copy, copy_function=shutil.copy2)
        alias.unlink()
        alias.symlink_to(copy)
        with self.assertRaisesRegex(ec.Refused, "now resolves"):
            cap.census_dir(c2, alias / "bank", "bank", world.entries)

    def test_census_one_entry_under_two_directories_is_refused(self):
        """Q3: one manifest entry bank/x cannot pin both left/bank/x and right/bank/x."""
        for side in ("left", "right"):
            (self.root / side / "bank").mkdir(parents=True)
            (self.root / side / "bank" / "x.npz").write_bytes(b"same")
        m = self.root / "inputs.json"
        m.write_text(json.dumps({"schema": "ensemble-inputs/1", "definition": "135", "inputs": [
            {"name": "bank/x.npz", "sha256": ec.sha256_bytes(b"same"), "receipt": None}]}))
        dirs = {self.root / "left" / "bank": "bank", self.root / "right" / "bank": "detector-dir"}
        with self.assertRaisesRegex(ec.Refused, "pins a file under"):
            cap.dir_census("135", m, ec.sha256_file(m), dirs, self.root / "c.json")
        self.assertFalse((self.root / "c.json").exists())

    def test_census_a_subtree_that_cannot_be_listed_stops(self):
        """B3: a scan error is a STOP, never a silently shorter file set."""
        world = self.ll5d_world()
        sub = world.paths["--bank"] / "sub"
        sub.chmod(0)
        self.addCleanup(sub.chmod, 0o755)
        with self.assertRaisesRegex(ec.Refused, "could not be listed"):
            cap.dir_census("139", world.manifest, ec.sha256_file(world.manifest), world.dirs, self.root / "c-x.json")
        census = cap.check_census(world.census, world.census_sha, "139", ec.sha256_file(world.manifest))
        with self.assertRaisesRegex(ec.Refused, "could not be listed"):
            cap.census_dir(census, world.paths["--bank"], "bank", world.entries)


if __name__ == "__main__":
    unittest.main()
