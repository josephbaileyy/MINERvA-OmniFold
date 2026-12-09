#!/usr/bin/env python3
"""The (B) reference-free mode (design note ensemble-20261207/reference-free-20261209/DESIGN.md): RunMode, C-SAMECODE
(samecode_guard), the frozen roster, C-NOREF, C-INPUT, complete()'s re-hash and finish_run's ensemble-capture/1
marker, end to end through ens_s5n_pseudo with the stand-in writer of test_ens_s5n_pseudo.
Run: python3 -B test_ens_capture_refree.py (its own process: test_ens_ll5d_lat leaves producer modules loaded)."""
from __future__ import annotations

import json
import os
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
        self.refused("not a data class of s5n_pseudo", rows=self.rows(a, (5, 6), klass="LL5D toys"))

    def test_roster_refusals(self):
        a = self.argv(self.root / "refused", "--pseudo-seeds", "5:6")
        self.refused("not exactly one row", rows=self.rows(a, (5,)))                       # s6 not frozen
        self.refused("not exactly one row", rows=[(*r[:4], "c" * 64) for r in self.rows(a, (5, 6))])
        self.refused("2 classes", rows=[self.rows(a, (5,))[0], self.rows(a, (6,), klass="model spread")[0]])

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
            q.write_bytes(f"{flag} bytes".encode())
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

    def validation(self, deploy, producer, runner, klass):
        """The class's passing 135 reproduction run of this wrapper, role and class."""
        ref = self.root / "reference.npz"
        np.savez(ref, meta=np.array(json.dumps({"code_sha256": {
            producer: ec.sha256_file(deploy / "nd-unfolding" / producer)}})))
        where = self.root / "validation"
        self.assertEqual(runner(where, {"definition": "135", "class": klass}, [ref]), 0)
        (done,) = where.glob("*.done")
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
                                  klass)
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
        self.passes(world, wp.WRITER, "pvl_unfold.py", "model spread", argv_of, ["L-5D-PV_e_nuwro.npz"], runner,
                    lambda out: out)

    # ------------------------------------------------------------------------------------------ the census

    def census_stop(self, world, change, needle):
        """A change to a directory input after the census STOPs the member before its writer runs."""
        change(world)
        deploy = self.deploy("ll5d_b.py")
        runner, argv_of = self.ll5d_runner(), self.ll5d_argv(world)
        with mock.patch.object(cap, "RECEIPT_REPO", world.receipts):
            val = self.validation(deploy, "ll5d_b.py", lambda out, o, refs: runner(argv_of(out), o, refs, deploy, None),
                                  "LL5D toys")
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


if __name__ == "__main__":
    unittest.main()
