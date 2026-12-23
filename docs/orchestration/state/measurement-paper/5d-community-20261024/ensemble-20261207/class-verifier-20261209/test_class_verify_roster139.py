"""Tests of class_verify_roster139.py, the class verifier's reference-free roster mode.

The PASS evidence is REAL: main/r3's and repeat/r3's run.json, done marker and SHA256SUMS from the refree leg's
fetch (refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out, read with `git show HEAD:` and cut out at the
digests the transcript records), the leg's frozen roster rosters/refree.tsv and its inputs/inputs-139.json. The real
run records pass the 139 checks unmodified, and each field changed alone fails them. The end-to-end fixtures publish
synthetic products through ensemble_data.publish_verdict with the REAL run record's fields, changing only the product
digests, identity, stem, node and job.

    python3 -B test_class_verify_roster139.py
"""
import argparse
import copy
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_ensemble_class_verify as base  # noqa: E402  (its Fixture and the release verifier's imports)
import class_verify_roster139 as r  # noqa: E402

v, common, data, sha, committed = base.v, base.common, base.data, base.sha, base.committed
LEG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/refree-leg-20261210"
FETCH = f"{LEG}/receipts/fetch-submit-20261211T182158Z/s.out"
KLASS = "C_stat set A"
SHIM = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import ensemble_class_verify as v; "
        "import class_verify_roster139 as r; v.ROSTER, v.ROSTER_SHA = Path(sys.argv[2]), sys.argv[3]; "
        "r.TRACKED_REPO = Path(sys.argv[4]); sys.exit(r.main(sys.argv[5:]))")


def fetched_files():
    """The fetch transcript's `== FILE <path> sha256=<d> bytes=<n>` blocks: path -> bytes, each at its digest."""
    raw = committed(FETCH)
    out = {}
    for m in re.finditer(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n", raw, re.M):
        body = raw[m.end():m.end() + int(m.group(3))]
        assert sha(body) == m.group(2).decode(), m.group(1)
        out[m.group(1).decode().split("ensemble-refree-leg-20261211/", 1)[1]] = body
    return out


FILES = fetched_files()
REAL_RUN = json.loads(FILES["main/r3/run.json"])
REAL_REPEAT = json.loads(FILES["repeat/r3/run.json"])
REAL_ROSTER = committed(f"{LEG}/rosters/refree.tsv")
INPUTS_SHA = sha(committed(f"{LEG}/inputs/inputs-139.json"))
REAL_STEM = REAL_RUN["stem"]


def task_argv(stem):
    """The real main/r3 task argv, its data pair set to the stem's (data_b<b>_j<j>)."""
    b, j = re.fullmatch(r"data_b(\d+)_j(\d+)", stem).groups() if re.fullmatch(r"data_b\d+_j\d+", stem) else ("0", "0")
    return [f"--pairs={b}:{j}" if a.startswith("--pairs=") else a for a in REAL_RUN["task_argv"]]


def producer_argv(stem, attempt="main/r3"):
    """The real effective argv: its data pair the stem's, its --out under ``attempt`` (main/r3 keeps the real one)."""
    p = task_argv(stem)[[a.startswith("--pairs=") for a in REAL_RUN["task_argv"]].index(True)]
    return [p if a.startswith("--pairs=") else a.replace("/main/r3/product", f"/{attempt}/product")
            for a in REAL_RUN["producer_argv"]]


def argv_sha(argv):
    """The refree leg's argv file encoding (json indent 1, LF), measured on the real record."""
    return sha((json.dumps(argv, indent=1) + "\n").encode())


def pins(roster=REAL_ROSTER, definition="139", inputs=INPUTS_SHA):
    return argparse.Namespace(expect_roster_sha256=sha(roster), definition=definition,
                              expect_input_manifest_sha256=inputs)


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


class Fixture139(base.Fixture):
    """A 139 (A) class: members at main/task-<k>/<stem>, ensemble_data's layout, each with the REAL main/r3 record's
    fields; the 139 roster tracked in its own repository; a release roster that lists none of the members."""

    def __init__(self, d, stems=("data_b51_j151", "data_b52_j152", "data_b53_j153"), roster=None, klass=KLASS,
                 writers=None):
        self.d, self.klass, self.kind, self.mode = d, klass, "A", "reference-free"
        self.writers = dict(writers or {})
        self.code = data.wrapper_code_digests()
        self.root = d / "root"
        self.root.mkdir()
        self.rows, self.roster_rows = [], []
        self.stems = list(stems)
        self.attempts = {}
        for k, stem in enumerate(self.stems):
            self.attempts[stem] = f"main/task-{k}/{stem}"
            self.add_member(f"{stem}.npz", k, attempt=self.attempts[stem])
            row = self.rows[-1]
            for key in ("done", "product", "side", "column"):
                row[key] = self.attempts[stem] + row[key][len(stem):]
            row.update(attempt=self.attempts[stem], reference_sha256="-")
        self.roster_rows = [dict(ensemble=KLASS, set="A", replica_id="1",
                                 content="fine-grid unfold", file_name="data_b1_j101.npz", sha256="1" * 64, bytes="1",
                                 location="x", verification="v", pin="p", bytes_record="r")]
        self.repo = d / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        self.roster139 = self.repo / "rosters" / "refree.tsv"
        self.roster139.parent.mkdir()
        self.set_roster(roster if roster is not None else self.synthetic_roster())
        for stem in self.stems:
            self.publish(self.attempts[stem])
        self.inputs = INPUTS_SHA
        self.write()

    def add_member(self, name, i, node="nid00100", attempt=None, job="1000", register=True, writer=None,
                   per_run=True):
        """The release fixture's member, its side file and column re-written with the 139 meta ensemble_data writes
        (definition, input_manifest_sha256): deterministic, so a witness's are the member's bit for bit."""
        got = super().add_member(name, i, node=node, attempt=attempt, job=job, register=register, writer=writer,
                                 per_run=per_run)
        stem = name[:-4]
        out = self.root / (attempt or stem) / "product"
        for p in (out / "ensemble-union" / f"{stem}.union.npz", out / "ensemble-columns" / f"{stem}.w.npz"):
            arrays = common.read_npz_hashed(p)[1]
            meta = dict(json.loads(str(arrays["meta"])), definition="139", input_manifest_sha256=INPUTS_SHA)
            arrays["meta"] = data.meta_array(meta)
            p.unlink()
            common.write_npz_x(p, arrays)
        return got

    def synthetic_roster(self, extra=()):
        lines = [f"# {common.SCHEMA_ROSTER}", "\t".join(common.ROSTER_COLUMNS)]
        lines += [f"139\t{self.klass}\t{self.writers.get(s, 's5p_numerics')}\t{s}\t{argv_sha(task_argv(s))}"
                  for s in self.stems]
        lines += [f"135\t{self.klass}\ts5p_numerics\t{self.stems[0]}\t{'b' * 64}", f"139\tC_seed\ts5p_numerics\tseed_x\t{'c' * 64}"]
        lines += list(extra)
        return ("\n".join(lines) + "\n").encode()

    def set_roster(self, raw, add=True):
        self.roster139.write_bytes(raw)
        if add:
            git(self.repo, "add", "rosters/refree.tsv")
        self.roster_raw = raw

    def roster_row(self, stem):
        return r.roster_rows_139(self.roster_raw, "139", self.klass)[f"{stem}.npz"]

    def publish(self, attempt, member_stem=None, drop=(), **fields):
        """Re-publish ``attempt``'s run.json as the REAL record of its roster row, with ``fields`` changed."""
        out = self.root / attempt
        old = json.loads((out / "run.json").read_text())
        done = json.loads((out / data.DONE).read_text())
        digests = {k: sha((out / k).read_bytes()) for k in done["products"] if k != "run.json" and (out / k).exists()}
        stem = member_stem or old["stem"]
        old["stem"] = stem
        rec = copy.deepcopy(REAL_RUN)
        for key in ("verdict", "peak_rss_kib"):
            rec.pop(key)
        row = self.roster_row(stem)
        rec.update(product_sha256=old["product_sha256"], product_identity_sha256=old["product_identity_sha256"],
                   stem=old["stem"], node=old["node"], hostname=old["node"], slurm_job=old["slurm_job"],
                   roster_row=dict(row), task_argv_sha256=row["task_argv_sha256"], writer=row["writer"],
                   task_argv=task_argv(stem), producer_argv=producer_argv(stem, attempt), roster_sha256=sha(self.roster_raw))
        rec.pop("reference_sha256", None)
        rec.update(fields)
        for key in drop:
            rec.pop(key)
        for name in ("run.json", "SHA256SUMS", data.DONE):
            (out / name).unlink()
        data.publish_verdict(out, rec, digests, "PASS")
        new = sha((out / data.DONE).read_bytes())
        for mrow in self.rows:
            if mrow["attempt"] == attempt:
                mrow["done_sha256"] = new
                for key in ("side", "column"):
                    mrow[f"{key}_sha256"] = digests[mrow[key][len(attempt) + 1:]]
        self.write()
        return new

    def witness(self, stem, node="nid00200", **fields):
        k = self.stems.index(stem)
        attempt = f"repeat/task-{k}/{stem}"
        w = self.add_member(f"{stem}.npz", k, node=node, attempt=attempt, job="2000", register=False)
        w["done_sha256"] = self.publish(attempt, **fields)
        prod = self.root / attempt / "product"
        w["side_sha256"] = sha((prod / "ensemble-union" / f"{stem}.union.npz").read_bytes())
        w["column_sha256"] = sha((prod / "ensemble-columns" / f"{stem}.w.npz").read_bytes())
        return w

    def run(self, report=None, manifest_sha=None, expect_code=None, repeats=None, repeats_sha=None, fresh=True,
            **opts):
        report = report or self.d / "report.json"
        if fresh and report.exists():
            report.unlink()
        o = {"class": self.klass, "roster-139": str(self.roster139), "expect-roster-sha256": sha(self.roster_raw),
             "definition": "139", "expect-input-manifest-sha256": self.inputs}
        o.update({k.replace("_", "-"): val for k, val in opts.items()})
        argv = ["--manifest", str(self.manifest), "--expect-manifest-sha256",
                manifest_sha or sha(self.manifest.read_bytes()), "--root", str(self.root), "--report", str(report)]
        for k, val in o.items():
            if val is not None:
                argv += [f"--{k}", val]
        if repeats is not None:
            argv += ["--repeats", str(repeats), "--expect-repeats-sha256", repeats_sha or sha(Path(repeats).read_bytes())]
        if expect_code is not None:
            code = self.d / "expect-code.json"
            code.write_text(json.dumps(expect_code))
            argv += ["--expect-code-sha256", str(code)]
        p = subprocess.run([sys.executable, "-I", "-B", "-c", SHIM, str(HERE), str(self.roster),
                            sha(self.roster.read_bytes()), str(self.repo), *argv],
                           capture_output=True, text=True, timeout=120)
        rep = json.loads(report.read_text()) if report.exists() else None
        return p, rep


class RealRecords(unittest.TestCase):
    """The refree leg's real records, roster and input manifest."""

    def test_the_real_records_pass_the_139_checks_unmodified(self):
        self.assertEqual(sha(FILES["main/r3/run.json"]), json.loads(FILES["main/r3/ensemble_data.done"])["products"]["run.json"])
        self.assertEqual(sha(REAL_ROSTER), REAL_RUN["roster_sha256"])
        self.assertEqual(INPUTS_SHA, REAL_RUN["input_manifest_sha256"])
        members = r.roster_rows_139(REAL_ROSTER, "139", KLASS)
        self.assertEqual(list(members), [f"{REAL_STEM}.npz"])
        for run in (REAL_RUN, REAL_REPEAT):
            r.check_free(run, members[f"{REAL_STEM}.npz"], pins())
        self.assertNotEqual(REAL_RUN["node"], REAL_REPEAT["node"])
        # the digest is of the argv FILE's bytes (ensemble_data.producer_args); the leg wrote json indent 1 + LF
        self.assertEqual(argv_sha(REAL_RUN["task_argv"]), REAL_RUN["task_argv_sha256"])
        self.assertEqual(task_argv(REAL_STEM), REAL_RUN["task_argv"])
        self.assertEqual(producer_argv(REAL_STEM), REAL_RUN["producer_argv"])

    def test_each_field_of_the_real_record_fails_alone(self):
        row = r.roster_rows_139(REAL_ROSTER, "139", KLASS)[f"{REAL_STEM}.npz"]
        cases = [("mode", "reproduction", "mode is 'reproduction'"),
                 ("definition", "135", "definition is '135'"),
                 ("roster_sha256", "0" * 64, "roster_sha256 is"),
                 ("roster_row", dict(row, writer="s5n_pseudo"), "roster_row is"),
                 ("roster_row", dict(row, extra="x"), "roster_row is"),
                 ("task_argv_sha256", "1" * 64, "task_argv_sha256 is"),
                 ("writer", "s5n_pseudo", "writer is"),
                 ("input_manifest_sha256", "2" * 64, "input_manifest_sha256 is"),
                 ("data_classes", ["C_seed"], "data_classes"),
                 ("data_classes", KLASS, "data_classes"),
                 ("reference_sha256", "3" * 64, "names a saved reference")]
        for key, value, needle in cases:
            with self.subTest(key=key, value=value):
                run = dict(copy.deepcopy(REAL_RUN), **{key: value})
                with self.assertRaisesRegex(v.Incomplete, re.escape(needle)):
                    r.check_free(run, row, pins())
        for key in ("mode", "roster_row", "data_classes", "input_manifest_sha256"):
            with self.subTest(dropped=key):
                run = copy.deepcopy(REAL_RUN)
                run.pop(key)
                with self.assertRaises(v.Incomplete):
                    r.check_free(run, row, pins())
        run = dict(copy.deepcopy(REAL_RUN), reference_sha256=None)          # present but null is still refused
        with self.assertRaisesRegex(v.Incomplete, "names a saved reference"):
            r.check_free(run, row, pins())

    def test_the_pins_the_caller_passes_bind(self):
        row = r.roster_rows_139(REAL_ROSTER, "139", KLASS)[f"{REAL_STEM}.npz"]
        with self.assertRaisesRegex(v.Incomplete, "roster_sha256"):
            r.check_free(REAL_RUN, row, argparse.Namespace(expect_roster_sha256="4" * 64,
                                                           expect_input_manifest_sha256=INPUTS_SHA))
        with self.assertRaisesRegex(v.Incomplete, "input_manifest_sha256"):
            r.check_free(REAL_RUN, row, pins(inputs="5" * 64))

    def test_the_real_manifest_row_reads(self):
        """ens-build's example row (ibu-chi's hook form), its digests the real main/r3 done marker's listing."""
        done = json.loads(FILES["main/r3/ensemble_data.done"])
        p = done["products"]
        row = [f"{REAL_STEM}.npz", "-", "main/r3/ensemble_data.done", sha(FILES["main/r3/ensemble_data.done"]),
               f"main/r3/product/{REAL_STEM}.npz", p[f"product/{REAL_STEM}.npz"],
               f"main/r3/product/ensemble-union/{REAL_STEM}.union.npz", p[f"product/ensemble-union/{REAL_STEM}.union.npz"],
               f"main/r3/product/ensemble-columns/{REAL_STEM}.w.npz", p[f"product/ensemble-columns/{REAL_STEM}.w.npz"],
               "main/r3", "-", "-"]
        raw = "\n".join([f"# {v.MANIFEST_SCHEMA}", "\t".join(v.MANIFEST_COLUMNS), "\t".join(row)]) + "\n"
        rows = r.manifest_rows(raw.encode(), "A")
        self.assertEqual(list(rows), [f"{REAL_STEM}.npz"])
        self.assertIsNone(rows[f"{REAL_STEM}.npz"]["reference_sha256"])
        self.assertEqual(rows[f"{REAL_STEM}.npz"]["attempt"], "main/r3")
        with self.assertRaisesRegex(v.Refused, "reference_sha256 is -"):
            r.manifest_rows(raw.replace("\t-\tmain/r3/ensemble_data.done", "\t" + "a" * 64 + "\tmain/r3/ensemble_data.done").encode(), "A")

    def test_the_real_member_has_no_saved_reference(self):
        release = committed(v.ROSTER.relative_to(base.REPO).as_posix())
        self.assertEqual(sha(release), v.ROSTER_SHA)
        self.assertNotIn(f"{REAL_STEM}.npz", r.release_names(release))
        self.assertIn("data_b1_j101.npz", r.release_names(release))


class Base139(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="classver139-"))
        self.f = Fixture139(self.d)
        self.w = self.f.witness("data_b52_j152")
        self.reps = self.f.write_repeats([self.w])

    def tearDown(self):
        shutil.rmtree(self.d)

    def ok(self, **kw):
        p, rep = self.f.run(repeats=self.reps, **kw)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return rep

    def failed(self, needle, member="data_b52_j152.npz", n_failed=1, **kw):
        p, rep = self.f.run(repeats=self.reps, **kw)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertFalse(rep["C-COMPLETE"]["pass"])
        self.assertIn(member, rep["failed"], rep["failed"])
        self.assertIn(needle, rep["failed"][member])
        self.assertEqual(len(rep["failed"]), n_failed, rep["failed"])
        return rep

    def refused(self, needle, repeats=True, **kw):
        p, rep = self.f.run(repeats=self.reps if repeats else None, **kw)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(needle, p.stderr)
        self.assertIsNone(rep)


class Complete139(Base139):
    def test_a_complete_139_class_passes(self):
        rep = self.ok()
        self.assertTrue(rep["C-COMPLETE"]["pass"] and rep["C-REPEAT"]["pass"])
        self.assertEqual((rep["C-COMPLETE"]["n_roster"], rep["C-COMPLETE"]["n_verified"]), (3, 3))
        self.assertEqual(rep["mode"], "roster-139")
        self.assertEqual(rep["roster"], {"path": str(self.f.roster139), "sha256": sha(self.f.roster_raw), "members": 3,
                                         "schema": "ensemble-roster/1", "definition": "139"})
        self.assertEqual(rep["release_roster"]["sha256"], sha(self.f.roster.read_bytes()))
        self.assertEqual(rep["input_manifest_sha256"], INPUTS_SHA)
        m = rep["members"]["data_b52_j152.npz"]
        self.assertEqual((m["mode"], m["reference_free"], m["attempt"]), ("reference-free", True, "main/task-1/data_b52_j152"))
        self.assertEqual(m["roster_row"], self.f.roster_row("data_b52_j152"))
        self.assertEqual(rep["repeats"][0]["attempt"], "repeat/task-1/data_b52_j152")

    def test_the_real_roster_and_record_pass_end_to_end(self):
        (self.d / "x").mkdir()
        f = Fixture139(self.d / "x", stems=(REAL_STEM,), roster=REAL_ROSTER)
        self.assertEqual(f.roster_row(REAL_STEM), REAL_RUN["roster_row"])
        run = json.loads((f.root / f.attempts[REAL_STEM] / "run.json").read_text())
        same = {k for k in REAL_RUN if run.get(k) == REAL_RUN[k]}
        self.assertEqual(set(REAL_RUN) - same, {"product_sha256", "product_identity_sha256", "node", "hostname",
                                                "slurm_job", "peak_rss_kib", "producer_argv"})
        self.assertEqual(run["producer_argv"], producer_argv(REAL_STEM, f.attempts[REAL_STEM]))   # only --out moves
        w = f.witness(REAL_STEM, node=REAL_REPEAT["node"])
        p, rep = f.run(repeats=f.write_repeats([w]))
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(rep["roster"]["sha256"], REAL_RUN["roster_sha256"])
        self.assertIn("C-COMPLETE PASS: C_stat set A (139 roster) 1/1", p.stdout)

    def test_without_a_witness_c_repeat_fails(self):
        p, rep = self.f.run()
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertEqual(rep["C-REPEAT"]["missing_nodes"], ["nid00100"])

    def test_a_missing_member_is_incomplete_never_substituted(self):
        self.f.write(rows=[row for row in self.f.rows if row["member"] != "data_b53_j153.npz"])
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(rep["missing"], ["data_b53_j153.npz"])
        self.assertFalse(rep["C-COMPLETE"]["pass"])

    def test_a_member_outside_the_roster_is_refused(self):
        self.f.add_member("data_b60_j160.npz", 9, attempt="main/task-9/data_b60_j160")
        row = self.f.rows[-1]
        for key in ("done", "product", "side", "column"):
            row[key] = "main/task-9/data_b60_j160" + row[key][len("data_b60_j160"):]
        row.update(attempt="main/task-9/data_b60_j160", reference_sha256="-")
        self.f.roster_rows = self.f.roster_rows[:1]
        self.f.write()
        self.refused("are not 139 roster members of C_stat set A")

    def test_a_row_of_another_class_or_definition_is_outside(self):
        """The roster's 139 C_seed row and its 135 row are not members of (139, C_stat set A)."""
        members = r.roster_rows_139(self.f.roster_raw, "139", KLASS)
        self.assertEqual(sorted(members), [f"{s}.npz" for s in self.f.stems])
        self.assertEqual(sorted(r.roster_rows_139(self.f.roster_raw, "135", KLASS)), ["data_b51_j151.npz"])
        self.assertEqual(sorted(r.roster_rows_139(self.f.roster_raw, "139", "C_seed")), ["seed_x.npz"])

    def test_the_report_is_opened_exclusively(self):
        """Read 1, MINOR: with the existence check passed (the file appears after it), the exclusive open refuses."""
        report = self.d / "late.json"
        report.write_text("{}")
        p1, p2, p3 = self.patched()
        real = os.path.lexists
        with p1, p2, p3, base.mock.patch.object(r.os.path, "lexists",
                                                 lambda q: False if str(q) == str(report) else real(q)):
            rc = r.main(self.argv(report))
        self.assertEqual(rc, 2)
        self.assertEqual(report.read_text(), "{}")

    def test_the_report_is_exclusive(self):
        report = self.d / "report.json"
        report.write_text("{}")
        p, rep = self.f.run(repeats=self.reps, report=report, fresh=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn(f"REFUSED: Refused: {report} exists", p.stderr)

    def argv(self, report):
        return ["--class", KLASS, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--report", str(report),
                "--roster-139", str(self.f.roster139), "--expect-roster-sha256", sha(self.f.roster_raw),
                "--definition", "139", "--expect-input-manifest-sha256", INPUTS_SHA, "--repeats", str(self.reps),
                "--expect-repeats-sha256", sha(self.reps.read_bytes())]

    def patched(self):
        return (base.mock.patch.object(v, "ROSTER", self.f.roster),
                base.mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())),
                base.mock.patch.object(r, "TRACKED_REPO", self.f.repo))

    def test_a_failed_report_write_leaves_no_file(self):
        report = self.d / "partial.json"

        class Boom:
            def write(self, text):
                raise OSError("disk full")
        p1, p2, p3 = self.patched()
        with p1, p2, p3, base.mock.patch("builtins.open", side_effect=lambda *a, **k: base._Writer(a[0], Boom())):
            rc = r.main(self.argv(report))
        self.assertEqual(rc, 2)
        self.assertFalse(os.path.lexists(report))

    def test_a_close_failure_leaves_no_report(self):
        """KNOWN_ISSUES 159: the report's close fails after a complete write; nothing is left (v.publish_report)."""
        out = self.d / "reports"
        out.mkdir()
        closed = []
        p1, p2, p3 = self.patched()
        with p1, p2, p3, base.mock.patch.object(v, "open", base.close_fails(closed), create=True), \
                base.mock.patch("sys.stderr"):
            rc = r.main(self.argv(out / "report.json"))
        self.assertEqual(rc, 2)
        self.assertEqual(closed, [1])
        self.assertEqual(list(out.iterdir()), [])

    def test_a_report_appearing_after_the_check_is_never_replaced(self):
        """KNOWN_ISSUES 159: the file appears after main's check, during verify: the exclusive open refuses."""
        report = self.d / "late2.json"
        real = r.verify

        def verify(a):
            out = real(a)
            report.write_text("other")
            return out
        p1, p2, p3 = self.patched()
        with p1, p2, p3, base.mock.patch.object(r, "verify", verify), base.mock.patch("sys.stderr"):
            rc = r.main(self.argv(report))
        self.assertEqual(rc, 2)
        self.assertEqual(report.read_text(), "other")

    def test_the_139_checks_read_the_run_record_at_its_verified_digest(self):
        """Every open of member 1's run.json after the release verifier's two (its listing hash and its parse) sees
        other bytes, which the 139 checks would pass: the member fails on the digest, never on unhashed bytes."""
        real, seen = v.read_inside, {}
        rel = f"{self.f.attempts['data_b52_j152']}/run.json"

        def read(root, path):
            raw = real(root, path)
            if path == rel:
                seen[path] = seen.get(path, 0) + 1
                if seen[path] > 2:
                    doc = json.loads(raw)
                    doc["hostname"] = "nid99999"
                    return json.dumps(doc).encode()
            return raw
        p1, p2, p3 = self.patched()
        with p1, p2, p3, base.mock.patch.object(v, "read_inside", read):
            rep = r.verify(r.parse(self.argv(self.d / "unused.json")))
        self.assertEqual(seen[rel], 3)
        self.assertIn("the run record main/task-1/data_b52_j152/run.json is", rep["failed"]["data_b52_j152.npz"])


class Member139(Base139):
    """Each 139 field of member 1's run record, changed alone in a self-consistent re-publish."""

    def test_each_139_field_fails_its_member_alone(self):
        row = self.f.roster_row("data_b52_j152")
        cases = [({"mode": "reproduction"}, (), "mode is 'reproduction'"),
                 ({"definition": "135"}, (), "definition is '135'"),
                 ({"roster_sha256": "0" * 64}, (), "roster_sha256 is"),
                 ({"roster_row": dict(row, writer="s5n_pseudo")}, (), "roster_row is"),
                 ({"roster_row": self.f.roster_row("data_b51_j151")}, (), "roster_row is"),
                 ({"task_argv_sha256": "1" * 64}, (), "task_argv_sha256 is"),
                 ({"writer": "s5n_pseudo"}, (), "writer is"),
                 ({"input_manifest_sha256": "2" * 64}, (), "input_manifest_sha256 is"),
                 ({"data_classes": ["C_seed"]}, (), "data_classes"),
                 ({"reference_sha256": "3" * 64}, (), "is not the member's roster reference"),
                 ({"reference_sha256": None}, (), "names a saved reference"),
                 ({}, ("roster_row",), "roster_row is None"),
                 ({"stem": "data_b51_j151"}, (), "the run record's stem is 'data_b51_j151'")]
        attempt = self.f.attempts["data_b52_j152"]
        for fields, drop, needle in cases:
            with self.subTest(fields=fields, drop=drop):
                self.f.publish(attempt, member_stem="data_b52_j152", drop=drop, **fields)
                self.failed(needle)
        self.f.publish(attempt, member_stem="data_b52_j152")
        self.ok()

    def remeta(self, stem, key, **changes):
        sub = {"side": f"ensemble-union/{stem}.union.npz", "column": f"ensemble-columns/{stem}.w.npz"}[key]
        path = self.f.root / self.f.attempts[stem] / "product" / sub
        arrays = common.read_npz_hashed(path)[1]
        arrays["meta"] = data.meta_array(dict(json.loads(str(arrays["meta"])), **changes))
        path.unlink()
        common.write_npz_x(path, arrays)
        self.f.publish(self.f.attempts[stem], member_stem=stem)

    def test_the_side_file_and_column_carry_the_runs_definition_and_input_pin(self):
        """Read 1, MAJOR: ensemble_data writes definition and input_manifest_sha256 into both metas. A 135 side file
        and column (agreeing with each other, so the release check passes) fail; so does either one's input pin."""
        self.remeta("data_b52_j152", "side", definition="135")
        self.remeta("data_b52_j152", "column", definition="135")
        self.failed("the side's meta definition is '135'")
        self.remeta("data_b52_j152", "side", definition="139")
        self.remeta("data_b52_j152", "column", definition="139", input_manifest_sha256="7" * 64)
        self.failed("the column's meta input_manifest_sha256 is")
        self.remeta("data_b52_j152", "column", input_manifest_sha256=INPUTS_SHA)
        self.remeta("data_b52_j152", "side", input_manifest_sha256="7" * 64)
        self.failed("the side's meta input_manifest_sha256 is")

    def test_the_input_manifest_pin_binds_every_member(self):
        self.f.inputs = "6" * 64
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(sorted(rep["failed"]), [f"{s}.npz" for s in self.f.stems])
        self.assertIn("input_manifest_sha256 is", rep["failed"]["data_b51_j151.npz"])

    def test_one_run_cannot_count_for_two_members(self):
        rows = [dict(row) for row in self.f.rows]
        for k in ("done", "done_sha256", "product", "product_sha256", "side", "side_sha256", "column", "column_sha256",
                  "attempt"):
            rows[1][k] = rows[0][k]
        self.f.write(rows=rows)
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("data_b51_j151.npz", rep["failed"])
        self.assertIn("data_b52_j152.npz", rep["failed"])

    def test_the_one_run_check_covers_each_digest_and_the_identity(self):
        """A member whose row shares ONE digest (or only the identity) with another member's fails with it."""
        for key in ("product_sha256", "side_sha256", "column_sha256", "product_identity_sha256"):
            with self.subTest(key=key):
                report = {"members": {}, "failed": {}}
                rows = {"a.npz": {"product_sha256": "1", "side_sha256": "2", "column_sha256": "3"},
                        "b.npz": {"product_sha256": "4", "side_sha256": "5", "column_sha256": "6"}}
                if key == "product_identity_sha256":
                    ident = ("7", "7")
                else:
                    rows["b.npz"][key] = rows["a.npz"][key]
                    ident = ("7", "8")
                report["members"] = {"a.npz": {"product_identity_sha256": ident[0]},
                                     "b.npz": {"product_identity_sha256": ident[1]}}
                self.assertEqual(sorted(one_run(rows, report)), ["a.npz", "b.npz"])

    def test_samecode_uniform_and_expected(self):
        rep = self.ok(expect_code=self.f.code)
        self.assertEqual(rep["code_sha256"], self.f.code)
        p, rep = self.f.run(repeats=self.reps, expect_code=dict(self.f.code, **{"ensemble_data.py": "9" * 64}))
        self.assertEqual(p.returncode, 3)
        self.assertIn("not --expect-code-sha256's", rep["code_error"])
        p, rep = self.f.run(repeats=self.reps, expect_code=["x"])
        self.assertEqual(p.returncode, 2)
        self.assertIn("is not a JSON object of path -> sha256", p.stderr)

    def test_a_member_on_another_code_set_fails_samecode(self):
        side = self.f.root / self.f.attempts["data_b53_j153"] / "product/ensemble-union/data_b53_j153.union.npz"
        arrays = common.read_npz_hashed(side)[1]
        meta = json.loads(str(arrays["meta"]))
        meta["code_sha256"] = dict(meta["code_sha256"], **{"ensemble_data.py": "8" * 64})
        arrays["meta"] = data.meta_array(meta)
        side.unlink()
        new = common.write_npz_x(side, arrays)
        attempt = self.f.attempts["data_b53_j153"]
        out = self.f.root / attempt
        done = json.loads((out / data.DONE).read_text())
        done["products"]["product/ensemble-union/data_b53_j153.union.npz"] = new
        digests = {k: dg for k, dg in done["products"].items() if k != "run.json"}
        run = json.loads((out / "run.json").read_text())
        run.pop("verdict"), run.pop("peak_rss_kib")
        for name in ("run.json", "SHA256SUMS", data.DONE):
            (out / name).unlink()
        data.publish_verdict(out, run, digests, "PASS")
        for row in self.f.rows:
            if row["attempt"] == attempt:
                row.update(side_sha256=new, done_sha256=sha((out / data.DONE).read_bytes()))
        self.f.write()
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("more than one code set", rep["code_error"])

    def test_rejected_attempts_are_checked(self):
        rej = self.f.root / "main/task-1/rej"
        rej.mkdir(parents=True)
        (rej / "STOP.json").write_text("{}")
        rows = [dict(row) for row in self.f.rows]
        rows[1]["rejected_attempts"] = "main/task-1/rej"
        self.f.write(rows=rows)
        rep = self.ok()
        self.assertEqual(rep["members"]["data_b52_j152.npz"]["rejected"], {"main/task-1/rej": {"stop": True, "markers": {}}})
        (rej / "STOP.json").unlink()
        self.failed("holds neither STOP.json")


class Repeat139(Base139):
    def test_a_witness_of_a_member_failing_the_one_run_check_does_not_count(self):
        w = self.f.witness("data_b51_j151")
        rows = [dict(row) for row in self.f.rows]
        for k in ("done", "done_sha256", "product", "product_sha256", "side", "side_sha256", "column", "column_sha256",
                  "attempt"):
            rows[1][k] = rows[0][k]
        self.f.write(rows=rows)
        p, rep = self.f.run(repeats=self.f.write_repeats([w]))
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(rep["C-REPEAT"]["failed"],
                         {"data_b51_j151.npz@repeat/task-0/data_b51_j151": "its member did not verify"})

    def test_every_writer_needs_its_witness(self):
        (self.d / "x").mkdir()
        f = Fixture139(self.d / "x", writers={"data_b53_j153": "s5n_pseudo"})
        p, rep = f.run(repeats=f.write_repeats([f.witness("data_b52_j152")]))
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertEqual(rep["members"]["data_b53_j153.npz"]["writer"], "s5n_pseudo")
        self.assertEqual((rep["C-REPEAT"]["missing_nodes"], rep["C-REPEAT"]["missing_writers"]), ([], ["s5n_pseudo"]))
        self.assertEqual(rep["C-REPEAT"]["failed"], {})

    def test_the_witness_marker_is_read_at_its_digest(self):
        """Every open of the witness's marker after the release verifier's two sees other bytes (a harmless extra
        key): the 139 post-check reads it at the repeats row's digest, so the witness fails."""
        real, seen = v.read_inside, {}
        rel = self.w["done"]

        def read(root, path):
            raw = real(root, path)
            if path == rel:
                seen[path] = seen.get(path, 0) + 1
                if seen[path] > 2:
                    return json.dumps(dict(json.loads(raw), extra=1)).encode()
            return raw
        rep = Refusals139.in_process(self, base.mock.patch.object(v, "read_inside", read))
        self.assertEqual(seen[rel], 3)
        self.assertIn("the witness's done marker", rep["C-REPEAT"]["failed"][f"{self.w['member']}@{self.w['attempt']}"])

    def test_a_witness_failing_a_139_check_covers_nothing(self):
        w = self.f.witness("data_b51_j151", roster_sha256="0" * 64)
        p, rep = self.f.run(repeats=self.f.write_repeats([w]))
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        key = "data_b51_j151.npz@repeat/task-0/data_b51_j151"
        self.assertIn("the witness's run record's roster_sha256 is", rep["C-REPEAT"]["failed"][key])
        self.assertEqual(rep["repeats"], [])
        self.assertEqual(rep["C-REPEAT"]["missing_nodes"], ["nid00100"])

    def test_a_witness_of_another_roster_row_fails(self):
        w = self.f.witness("data_b51_j151", roster_row=self.f.roster_row("data_b52_j152"))
        p, rep = self.f.run(repeats=self.f.write_repeats([w, self.w]))
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("roster_row is", rep["C-REPEAT"]["failed"]["data_b51_j151.npz@repeat/task-0/data_b51_j151"])
        self.assertEqual(len(rep["repeats"]), 1)
        self.assertEqual(rep["C-REPEAT"]["missing_nodes"], [])

    def test_a_witness_whose_run_record_is_unlisted_fails_without_a_crash(self):
        """The release c_repeat passes a witness; its marker re-written without run.json then fails the 139 read."""
        done = self.f.root / self.w["attempt"] / data.DONE
        real_load = v.load_hashed

        def unlisted(root, rel, digest, what, cache=None):
            raw = real_load(root, rel, digest, what, cache)
            if what == "the witness's done marker":
                doc = json.loads(raw)
                doc["products"].pop("run.json")
                return json.dumps(doc).encode()
            return raw
        a = r.parse(["--class", KLASS, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                     sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--report", str(self.d / "x.json"),
                     "--roster-139", str(self.f.roster139), "--expect-roster-sha256", sha(self.f.roster_raw),
                     "--definition", "139", "--expect-input-manifest-sha256", INPUTS_SHA, "--repeats", str(self.reps),
                     "--expect-repeats-sha256", sha(self.reps.read_bytes())])
        with base.mock.patch.object(v, "ROSTER", self.f.roster), \
                base.mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())), \
                base.mock.patch.object(r, "TRACKED_REPO", self.f.repo), \
                base.mock.patch.object(v, "load_hashed", unlisted):
            rep = r.verify(a)
        self.assertTrue(done.exists())
        self.assertEqual(rep["repeats"], [])
        self.assertEqual(rep["C-REPEAT"]["failed"], {f"{self.w['member']}@{self.w['attempt']}": "KeyError: 'run.json'"})
        self.assertFalse(rep["C-REPEAT"]["pass"])

    def test_the_witness_run_record_is_read_at_its_digest(self):
        """Every open of the witness's run.json after the release verifier's two sees other bytes the 139 checks would
        pass: the post-check reads it at the marker's listed digest, so the witness fails (read 2)."""
        real, seen = v.read_inside, {}
        rel = f"{self.w['attempt']}/run.json"

        def read(root, path):
            raw = real(root, path)
            if path == rel:
                seen[path] = seen.get(path, 0) + 1
                if seen[path] > 2:
                    return json.dumps(dict(json.loads(raw), hostname="nid99999")).encode()
            return raw
        rep = Refusals139.in_process(self, base.mock.patch.object(v, "read_inside", read))
        self.assertEqual(seen[rel], 3)
        self.assertIn("the witness's run record", rep["C-REPEAT"]["failed"][f"{self.w['member']}@{self.w['attempt']}"])

    def test_repeats_and_its_pin_go_together(self):
        p, rep = self.f.run(repeats=self.reps, repeats_sha="0" * 64)
        self.assertEqual(p.returncode, 2)
        self.assertIn("the repeats table", p.stderr)
        a = r.parse(["--class", KLASS, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                     sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--report", str(self.d / "x.json"),
                     "--roster-139", str(self.f.roster139), "--expect-roster-sha256", sha(self.f.roster_raw),
                     "--definition", "139", "--expect-input-manifest-sha256", INPUTS_SHA, "--repeats", str(self.reps)])
        with base.mock.patch.object(v, "ROSTER", self.f.roster), \
                base.mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())), \
                base.mock.patch.object(r, "TRACKED_REPO", self.f.repo):
            with self.assertRaisesRegex(v.Refused, "go together"):
                r.verify(a)


class Binding139(Base139):
    """The producer binding the report carries for class_join_roster139.py."""

    def test_the_report_names_each_members_producer(self):
        rep = self.ok()
        code, files = REAL_RUN["code"], {}
        for path, digest in code.items():
            files[path.split("/producer-", 1)[1].split("/", 1)[1]] = digest
        commit = next(iter(code)).split("/producer-", 1)[1].split("/", 1)[0]
        self.assertEqual(rep["producer_code"], {r.code_digest(files): files})
        for m in rep["members"].values():
            self.assertEqual((m["validation_sha256"], m["producer_commit"], m["producer_code_sha256"]),
                             (REAL_RUN["validation"]["sha256"], commit, r.code_digest(files)))
        self.assertNotIn("_bindings", rep)

    def test_a_record_without_a_binding_fails(self):
        path, digest = next(iter(REAL_RUN["code"].items()))
        head, rel = path.split("/producer-", 1)
        for fields, needle in (({"validation": None}, "names no validation sha256"),
                               ({"validation": {"sha256": "x"}}, "names no validation sha256"),
                               ({"code": {}}, "records no producer code set"),
                               ({"code": {path: "x"}}, "records no producer code set"),
                               ({"code": {"/w/ens.py": digest}}, "is not one file under producer-<commit>/"),
                               ({"code": {path: digest, f"/other/producer-{rel}": digest}}, "is not one file under"),
                               ({"code": {path: digest, f"{head}/producer-{'e' * 40}/z.py": digest}},
                                "code comes from 2 producer commits")):
            with self.subTest(needle):
                self.f.publish("main/task-1/data_b52_j152", **fields)
                self.failed(needle)

    def test_a_witness_on_another_validation_or_code_fails(self):
        path = next(iter(REAL_RUN["code"]))
        for fields in ({"validation": dict(REAL_RUN["validation"], sha256="e" * 64)},
                       {"code": dict(REAL_RUN["code"], **{path: "e" * 64})}):
            with self.subTest(sorted(fields)):
                self.w["done_sha256"] = self.f.publish("repeat/task-1/data_b52_j152", **fields)
                p, rep = self.f.run(repeats=self.f.write_repeats([self.w]))
                self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
                self.assertTrue(rep["C-COMPLETE"]["pass"])
                self.assertFalse(rep["C-REPEAT"]["pass"])
                self.assertIn("validation, producer commit or code set is not its member's", json.dumps(rep["C-REPEAT"]))


class Part139(Base139):
    """--part: exactly the part's members, on the part's PW, validation, producer commit and code set."""

    def setUp(self):
        super().setUp()
        stems = ("data_b52_j152", "data_b53_j153")
        rep = self.ok()
        m = rep["members"]["data_b52_j152.npz"]
        self.part = {"schema": r.PART_SCHEMA, "class": KLASS, "definition": "139", "roster_sha256": sha(self.f.roster_raw),
                     "part": "late", "pw": "root", "members": [f"{s}.npz" for s in stems],
                     "validation": {"done": "v/ensemble_data.done", "sha256": m["validation_sha256"]},
                     "producer_commit": m["producer_commit"], "producer_code": rep["producer_code"][m["producer_code_sha256"]]}
        self.f.rows = [row for row in self.f.rows if row["attempt"].split("/")[-1] in stems]
        self.f.write()

    def opts(self, **over):
        path = self.d / "part.json"
        raw = json.dumps(dict(self.part, **over)).encode()
        path.write_bytes(raw)
        return {"part": str(path), "expect_part_sha256": sha(raw)}

    def test_a_part_passes_and_says_it_is_a_part(self):
        o = self.opts()
        p, rep = self.f.run(repeats=self.reps, **o)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(rep["schema"], "ensemble-class-verify-part/1")
        self.assertEqual(rep["part"], {"name": "late", "path": o["part"], "sha256": o["expect_part_sha256"], "pw": "root",
                                       "members": 2})
        c = rep["C-COMPLETE"]
        self.assertEqual((c["n_roster"], c["n_expected"], c["n_verified"]), (3, 2, 2))
        self.assertIn("PART late of 3: not the class) 2/2 verified", p.stdout)

    def test_without_the_part_file_the_same_pw_is_incomplete(self):
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual((rep["missing"], rep["schema"]), (["data_b51_j151.npz"], "ensemble-class-verify/1"))

    def test_a_missing_part_member_is_incomplete(self):
        self.f.rows = self.f.rows[:1]
        self.f.write()
        p, rep = self.f.run(repeats=self.reps, **self.opts())
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(rep["missing"], ["data_b53_j153.npz"])
        # the report is written all the same, still as a part's, and its verdict line says so
        self.assertEqual((rep["schema"], rep["part"]["name"], rep["C-COMPLETE"]["pass"]), (r.PART_SCHEMA_REPORT, "late", False))
        self.assertIn("PART late of 3: not the class) 1/2 verified", p.stdout)

    def test_a_manifest_row_outside_the_part_is_refused(self):
        self.refused("1 manifest member(s) are not 139 roster members of C_stat set A in part late",
                     **self.opts(members=["data_b52_j152.npz"]))

    def test_a_part_member_off_the_roster_is_refused(self):
        self.refused("1 part member(s) are not 139 roster members",
                     **self.opts(members=[*self.part["members"], "data_b99_j199.npz"]))

    def test_a_part_file_that_is_not_this_runs(self):
        for key, bad in (("class", "C_seed"), ("definition", "135"), ("roster_sha256", "e" * 64), ("pw", "other")):
            with self.subTest(key):
                self.refused(f"the part file's {key} is {bad!r}", **self.opts(**{key: bad}))

    def test_the_part_files_form(self):
        val = self.part["validation"]
        for over, needle in (({"schema": "x"}, "exactly the keys"), ({"note": "x"}, "exactly the keys"),
                             ({"members": []}, "sorted list"), ({"members": self.part["members"][::-1]}, "sorted list"),
                             ({"members": ["data_b52_j152.npz"] * 2}, "sorted list"), ({"members": ["data_b52_j152"]}, "sorted list"),
                             ({"validation": dict(val, sha256="x")}, "the part file's validation"),
                             ({"validation": {"sha256": val["sha256"]}}, "the part file's validation"),
                             ({"producer_commit": "main"}, "no 40-hex producer commit"),
                             ({"producer_code": {}}, "no producer code set"), ({"part": "a b"}, "not a plain name"),
                             ({"pw": "a/b"}, "not a plain name")):
            with self.subTest(over):
                self.refused(needle, **self.opts(**over))

    def test_a_member_on_another_binding_than_the_parts(self):
        code = dict(self.part["producer_code"])
        code[sorted(code)[0]] = "e" * 64
        for over, what in (({"validation": dict(self.part["validation"], sha256="e" * 64)}, "validation"),
                           ({"producer_commit": "e" * 40}, "producer commit"), ({"producer_code": code}, "producer code set")):
            with self.subTest(what):
                self.failed(f"the member's {what} is not the part's", n_failed=2, **self.opts(**over))

    def test_the_part_file_is_read_at_its_pin(self):
        self.refused("the part file", **dict(self.opts(), expect_part_sha256="e" * 64))

    def test_part_and_its_pin_go_together(self):
        o = self.opts()
        self.refused("--part and --expect-part-sha256 go together", part=o["part"])
        self.refused("--part and --expect-part-sha256 go together", expect_part_sha256=o["expect_part_sha256"])

    def test_a_b_class_takes_no_part(self):
        self.refused("--part is an (A) option", **self.opts(), **{"kind": "B", "class": "model spread",
                     "input_manifest": "x", "expect_validation_sha256": "e" * 64}, expect_code={"x.py": "e" * 64})


class Refusals139(Base139):
    def test_definition_135_or_any_other_is_refused(self):
        for definition in ("135", "138", ""):
            with self.subTest(definition=definition):
                self.refused("--roster-139 is for definition 139", definition=definition)

    def test_a_b_class_and_an_unknown_class_are_refused(self):
        self.refused("verifies ensemble_data (A) members; 'model spread' is (B)", **{"class": "model spread"})
        self.refused("is not one of the declaration's", **{"class": "nope"})

    def test_the_pins_are_64_hex(self):
        self.refused("--expect-input-manifest-sha256 is not 64 hex", expect_input_manifest_sha256="x")
        self.refused("--expect-roster-sha256 is not 64 hex", expect_roster_sha256="x" * 64)

    def test_the_roster_pin_and_the_release_and_manifest_pins(self):
        self.refused("the 139 roster", expect_roster_sha256="0" * 64)
        self.refused("the manifest", manifest_sha="0" * 64)
        p, rep = subprocess.run([sys.executable, "-I", "-B", "-c", SHIM, str(HERE), str(self.f.roster), "0" * 64,
                                 str(self.f.repo), "--class", KLASS, "--manifest", str(self.f.manifest),
                                 "--expect-manifest-sha256", sha(self.f.manifest.read_bytes()), "--root",
                                 str(self.f.root), "--report", str(self.d / "r.json"), "--roster-139",
                                 str(self.f.roster139), "--expect-roster-sha256", sha(self.f.roster_raw),
                                 "--definition", "139", "--expect-input-manifest-sha256", INPUTS_SHA],
                                capture_output=True, text=True), None
        self.assertEqual(p.returncode, 2)
        self.assertIn("the release roster", p.stderr)

    def test_the_roster_must_be_tracked_at_its_blob(self):
        git(self.f.repo, "rm", "-q", "--cached", "rosters/refree.tsv")
        self.refused("C-PINS: the 139 roster rosters/refree.tsv is not tracked in")
        git(self.f.repo, "add", "rosters/refree.tsv")
        self.f.roster139.write_bytes(self.f.roster_raw + b"139\tC_seed\ts5p_numerics\tseed_y\t" + b"d" * 64 + b"\n")
        self.refused("is not a regular file tracked in", expect_roster_sha256=sha(self.f.roster139.read_bytes()))
        self.f.set_roster(self.f.roster_raw)
        outside = self.d / "elsewhere.tsv"
        outside.write_bytes(self.f.roster_raw)
        self.refused("is not inside", roster_139=str(outside))
        self.refused("is not a regular file", roster_139=str(self.f.roster139.parent))

    def test_a_symlinked_roster_is_refused(self):
        link = self.f.repo / "rosters" / "link.tsv"
        link.symlink_to(self.f.roster139)
        git(self.f.repo, "add", "rosters/link.tsv")
        self.refused("is not a regular file reached from", roster_139=str(link))
        # read 1: the index holds a REGULAR file, the working path is a symlink to identical bytes
        copy_ = self.d / "same-bytes.tsv"
        copy_.write_bytes(self.f.roster_raw)
        self.f.roster139.unlink()
        self.f.roster139.symlink_to(copy_)
        self.refused("is not a regular file reached from")

    def test_a_member_with_a_saved_reference_is_refused(self):
        self.f.roster_rows.append(dict(self.f.roster_rows[0], ensemble="C_seed", file_name="data_b52_j152.npz"))
        self.f.write()
        self.refused("1 row stem(s) of the 139 roster have a saved reference in the release roster: ['data_b52_j152.npz']")

    def test_an_unselected_roster_row_with_a_saved_reference_is_refused(self):
        """Read 1, MINOR: "any row of it" - the roster's 139 C_seed row (not a member of this class)."""
        self.f.roster_rows.append(dict(self.f.roster_rows[0], ensemble="C_seed", file_name="seed_x.npz"))
        self.f.write()
        self.refused("1 row stem(s) of the 139 roster have a saved reference in the release roster: ['seed_x.npz']")

    def in_process(self, *patches):
        a = r.parse(["--class", KLASS, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                     sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--report", str(self.d / "u.json"),
                     "--roster-139", str(self.f.roster139), "--expect-roster-sha256", sha(self.f.roster_raw),
                     "--definition", "139", "--expect-input-manifest-sha256", INPUTS_SHA, "--repeats", str(self.reps),
                     "--expect-repeats-sha256", sha(self.reps.read_bytes())])
        import contextlib
        with contextlib.ExitStack() as st:
            for pt in (base.mock.patch.object(v, "ROSTER", self.f.roster),
                       base.mock.patch.object(v, "ROSTER_SHA", sha(self.f.roster.read_bytes())),
                       base.mock.patch.object(r, "TRACKED_REPO", self.f.repo), *patches):
                st.enter_context(pt)
            return r.verify(a)

    def test_read1_b1_the_roster_is_read_once_for_its_pin_and_its_blob(self):
        """Read 1, BLOCKER 1, the reader's case: the index holds rows A, B, C; the working copy (at the caller's pin)
        holds A, C; it is restored to A, B, C just before the blob check. The blob is of the bytes read: REFUSED."""
        full = self.f.roster_raw
        short = b"".join(line + b"\n" for line in full.split(b"\n")[:-1] if b"data_b53_j153" not in line)
        self.f.set_roster(full)
        self.f.roster139.write_bytes(short)
        self.f.roster_raw = short
        self.f.write(rows=[row for row in self.f.rows if row["member"] != "data_b53_j153.npz"])
        real_run = subprocess.run

        def restore_then_run(cmd, *a, **k):
            if "ls-files" in cmd:
                self.f.roster139.write_bytes(full)
            return real_run(cmd, *a, **k)
        with self.assertRaisesRegex(v.Refused, "is not a regular file tracked in .* at these bytes' blob"):
            self.in_process(base.mock.patch.object(r.subprocess, "run", restore_then_run))

    def test_the_index_entry_is_exactly_this_path_at_stage_0(self):
        """Read 2: a literal pathspec also lists a DESCENDANT (an index holding only rosters/refree.tsv/child), and a
        lone unmerged entry is not stage 0. Each has the roster's mode and blob; each is REFUSED."""
        blob = subprocess.run(["git", "-C", str(self.f.repo), "hash-object", "-w", "rosters/refree.tsv"],
                              capture_output=True, text=True, check=True).stdout.strip()
        git(self.f.repo, "rm", "-q", "--cached", "rosters/refree.tsv")
        git(self.f.repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},rosters/refree.tsv/child")
        self.refused("is not tracked in")
        git(self.f.repo, "rm", "-q", "--cached", "rosters/refree.tsv/child")
        subprocess.run(["git", "-C", str(self.f.repo), "update-index", "--index-info"], check=True,
                       input=f"100644 {blob} 1\trosters/refree.tsv\n", text=True, capture_output=True)
        out = subprocess.run(["git", "-C", str(self.f.repo), "ls-files", "-s"], capture_output=True, text=True).stdout
        self.assertEqual(out, f"100644 {blob} 1\trosters/refree.tsv\n")
        self.refused("is not a regular file tracked in")

    def test_a_parent_swapped_to_a_symlink_after_the_containment_check_is_refused(self):
        """Read 2: rosters/ becomes a symlink to an outside copy of identical bytes, after realpath placed the path
        inside the checkout. The read walks down from the checkout with O_NOFOLLOW: REFUSED."""
        outside = self.d / "out-rosters"
        outside.mkdir()
        (outside / "refree.tsv").write_bytes(self.f.roster_raw)
        inside = self.f.roster139.parent
        shutil.move(str(inside), str(self.d / "moved-rosters"))
        inside.symlink_to(outside)
        real = os.path.realpath
        fake = lambda q, **kw: str(Path(real(str(self.f.repo))) / "rosters") if Path(q) == inside else real(q, **kw)
        with self.assertRaisesRegex(v.Refused, "is not a regular file reached from"):
            self.in_process(base.mock.patch.object(r.os.path, "realpath", fake))

    def test_an_index_entry_that_is_not_a_regular_file_is_refused(self):
        real_run = subprocess.run
        blob = hashlib.sha1(b"blob %d\0" % len(self.f.roster_raw) + self.f.roster_raw).hexdigest()

        def as_symlink(cmd, *a, **k):
            if "ls-files" in cmd:
                return subprocess.CompletedProcess(cmd, 0, f"120000 {blob} 0\trosters/refree.tsv\0".encode(), b"")
            return real_run(cmd, *a, **k)
        with self.assertRaisesRegex(v.Refused, "is not a regular file tracked in"):
            self.in_process(base.mock.patch.object(r.subprocess, "run", as_symlink))

    def test_the_release_roster_form_is_checked(self):
        self.f.roster.write_text(self.f.roster.read_text().replace("\n", "\r\n"))
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 2)
        self.assertIn("the roster is not LF-terminated", p.stderr)

    def test_the_roster_form(self):
        raw = self.f.roster_raw.decode()
        stem2 = f"139\t{KLASS}\ts5n_pseudo\tdata_b52_j152\t{'e' * 64}\n"
        cases = [(raw.replace("\n", "\r\n"), "the 139 roster: the roster is not an LF-terminated"),
                 (raw.split("\n", 1)[1], "the 139 roster: the roster is not an LF-terminated"),
                 (raw.replace("task_argv_sha256", "argv"), "the 139 roster: the roster is not an LF-terminated"),
                 (raw + "139\tC_seed\tx\n", "is malformed or repeated"),
                 (raw + raw.split("\n")[2] + "\n", "is malformed or repeated"),
                 (raw + f"139\tC_seed\tw\ts\t{'z' * 64}\n", "is malformed or repeated"),
                 (raw + stem2, "lists data_b52_j152 twice in C_stat set A (139)"),
                 (raw + f"139\t{KLASS}\tw\ta/b\t{'f' * 64}\n", "stem 'a/b' is not a product stem"),
                 (raw + f"139\t{KLASS}\tw\t.x\t{'f' * 64}\n", "stem '.x' is not a product stem"),
                 (raw + f"139\t{KLASS}\tw\t\t{'f' * 64}\n", "stem '' is not a product stem"),
                 (raw.rstrip("\n"), "the roster is not an LF-terminated")]
        for text, needle in cases:
            with self.subTest(needle=needle, text=text[-40:]):
                self.f.set_roster(text.encode())
                self.refused(needle)
        self.f.set_roster(self.f.synthetic_roster())
        self.f.roster_rows.append(dict(self.f.roster_rows[0], ensemble="C_resp", file_name="resp_x.npz"))
        self.f.write()
        self.refused("has no rows of 'C_resp' at definition 139", **{"class": "C_resp"})

    def test_a_roster_row_repeated_with_its_writer_is_refused_by_roster_row(self):
        """Two rows of one (definition, writer, stem) in two classes: roster_row's one-row rule refuses them."""
        raw = self.f.roster_raw.decode() + f"139\tC_seed\ts5p_numerics\tdata_b52_j152\t{'a' * 64}\n"
        self.f.set_roster(raw.encode())
        self.refused("data_b52_j152 (s5p_numerics, 139) with this argv is not exactly one row")

    def test_a_manifest_row_with_a_reference_is_refused(self):
        rows = [dict(row) for row in self.f.rows]
        rows[1]["reference_sha256"] = "a" * 64
        self.f.write(rows=rows)
        self.refused("manifest line 4: a 139 roster member has no saved reference: reference_sha256 is -")

    def test_the_manifest_form_is_the_release_verifiers(self):
        self.f.write(header=list(v.MANIFEST_COLUMNS[:-1]) + ["x"])
        self.refused("the manifest's header is not")
        self.f.write()
        rows = [dict(row) for row in self.f.rows]
        rows[1]["product_sha256"] = "x"
        self.f.write(rows=rows)
        self.refused("manifest line 4: product_sha256 is not 64 hex")
        rows = [dict(row) for row in self.f.rows] + [dict(self.f.rows[0])]
        self.f.write(rows=rows)
        self.refused("is listed twice")


ARRAYS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210"


class RealRosters(unittest.TestCase):
    """ROSTER139-R1-A-1222: the roster check on the COMMITTED 139 rosters against the REAL release roster. Every one of
    these members keeps its 135 file name, and the (A) mode used to refuse all of them."""
    CASES = (("laterals-139", "laterals", 10), ("seeds-139", "C_seed", 80), ("universes-139", "universes", 175),
             ("periods-139", "C_PL,5D", 33), ("setA-139", KLASS, 50))
    NEW = (("setA-139-b2", KLASS, 640), ("setA-139-b3", KLASS, 640), ("setA-139-b4", KLASS, 670))     # b51-b2000

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="classver139-real-"))
        git(self.d, "init", "-q")
        self.release = committed(v.ROSTER.relative_to(base.REPO).as_posix())
        self.assertEqual(sha(self.release), v.ROSTER_SHA)

    def tearDown(self):
        shutil.rmtree(self.d)

    def check(self, raw, klass):
        p = self.d / "roster.tsv"
        p.write_bytes(raw)
        git(self.d, "add", "roster.tsv")
        a = argparse.Namespace(roster_139=p, expect_roster_sha256=sha(raw), definition="139", klass=klass)
        with base.mock.patch.object(r, "TRACKED_REPO", self.d):
            return r.roster_139(a, self.release)

    def rosters(self):
        for name, klass, n in self.CASES:
            yield name, klass, n, committed(f"{ARRAYS}/tables/rosters/{name}.tsv")

    def test_every_committed_139_roster_is_accepted(self):
        for name, klass, n, raw in self.rosters():
            with self.subTest(name):
                members = self.check(raw, klass)
                self.assertEqual(len(members), n)
                self.assertEqual(set(members) & r.release_names(self.release), set(members))   # all share a 135 name

    def test_setA139s_new_replicas_share_no_release_name(self):
        for name, klass, n in self.NEW:
            with self.subTest(name):
                members = self.check(committed(f"{ARRAYS}/tables/rosters/{name}.tsv"), klass)
                self.assertEqual((len(members), set(members) & r.release_names(self.release)), (n, set()))

    def test_no_release_digest_is_listed_under_two_names(self):
        """The premise of release_digests: refusing any release digest cannot refuse a product for sharing one."""
        names = {}
        for line in self.release.decode()[:-1].split("\n")[1:]:
            row = dict(zip(v.ROSTER_COLUMNS, line.split("\t")))
            names.setdefault(row["sha256"], set()).add(row["file_name"])
        self.assertEqual({d: n for d, n in names.items() if len(n) > 1}, {})
        self.assertEqual({d: {n} for d, n in r.release_digests(self.release).items()}, names)

    def test_one_row_under_another_class_refuses_the_real_roster(self):
        for name, klass, n, raw in self.rosters():
            with self.subTest(name):
                other = "C_seed" if klass != "C_seed" else "laterals"
                lines = raw.decode().split("\n")
                stem = lines[2].split("\t")[3]
                lines[2] = lines[2].replace(f"\t{klass}\t", f"\t{other}\t")
                with self.assertRaisesRegex(v.Refused, re.escape(f"1 row stem(s) of the 139 roster have a saved reference "
                                                                 f"in the release roster: ['{stem}.npz']")):
                    self.check("\n".join(lines).encode(), klass)


class ReleaseStemsFixture(Fixture139):
    """The 139 class as it really is: every member's file name is a 135 release row of the same class. ``says``: a
    stem whose product meta states a ``definition``."""

    def __init__(self, d, says=None):
        self.says = says or {}
        stems = ("data_b1_j101", "data_b2_j102", "data_b3_j103")
        rows = [f"139\t{KLASS}\ts5p_numerics\t{s}\t{argv_sha(task_argv(s))}" for s in stems]
        super().__init__(d, stems=stems, roster=self.text(rows))
        self.roster_rows = [dict(self.roster_rows[0], replica_id=str(k), file_name=f"{s}.npz",
                                 sha256=sha(f"135 {s}".encode())) for k, s in enumerate(stems)]
        self.write()

    @staticmethod
    def text(rows):
        return ("\n".join([f"# {common.SCHEMA_ROSTER}", "\t".join(common.ROSTER_COLUMNS), *rows]) + "\n").encode()

    def add_member(self, name, i, **kw):
        real, says = data.meta_array, self.says.get(name[:-4])

        def meta_array(meta):
            return real(dict(meta, definition=says) if says and "tag" in meta else meta)
        with base.mock.patch.object(data, "meta_array", meta_array):
            return super().add_member(name, i, **kw)


class ReleaseStemsA(Base139):
    """ROSTER139-R1-A-1222 end to end: R1 and NOT A 135 PRODUCT on an (A) class."""

    def make(self, **kw):
        shutil.rmtree(self.d, ignore_errors=True)
        self.d.mkdir()
        self.f = ReleaseStemsFixture(self.d, **kw)
        self.w = self.f.witness("data_b2_j102")
        self.reps = self.f.write_repeats([self.w])

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="classver139-"))
        self.make()

    def test_a_class_on_release_stems_passes(self):
        rep = self.ok()
        self.assertEqual((rep["kind"], rep["C-COMPLETE"]["n_verified"], rep["C-REPEAT"]["pass"]), ("A", 3, True))
        self.assertTrue({f"{s}.npz" for s in self.f.stems} <= r.release_names(self.f.roster.read_bytes()))

    def test_a_name_the_release_lists_only_in_another_class_is_refused(self):
        self.f.roster_rows[1]["ensemble"] = "C_seed"
        self.f.write()
        self.refused("1 row stem(s) of the 139 roster have a saved reference in the release roster: ['data_b2_j102.npz']")

    def test_a_name_the_release_also_lists_in_another_class_passes(self):
        self.f.roster_rows.append(dict(self.f.roster_rows[1], ensemble="C_seed"))
        self.f.write()
        self.ok()

    def test_another_class_or_definition_row_of_a_member_stem_is_refused(self):
        for row in (f"139\tC_seed\ts5p_universe\tdata_b2_j102\t{'d' * 64}",
                    f"135\t{KLASS}\ts5p_numerics\tdata_b2_j102\t{'d' * 64}"):
            with self.subTest(row):
                self.make()
                self.f.set_roster(self.f.roster_raw + row.encode() + b"\n")
                self.refused("1 row stem(s) of the 139 roster have a saved reference in the release roster: "
                             "['data_b2_j102.npz']")

    def test_one_release_name_at_two_digests_is_refused(self):
        self.f.roster_rows.append(dict(self.f.roster_rows[1], ensemble="C_seed", sha256="e" * 64))
        self.f.write()
        self.refused("names data_b2_j102.npz at two digests")

    def test_a_member_that_is_the_135_product_fails(self):
        self.f.roster_rows[0]["sha256"] = self.f.rows[0]["product_sha256"]
        self.f.write()
        self.failed("is the release roster's 135 product data_b1_j101.npz", member="data_b1_j101.npz")

    def test_a_witness_that_is_the_135_product_fails(self):
        self.assertNotEqual(self.w["product_sha256"], self.f.rows[1]["product_sha256"])
        self.f.roster_rows[1]["sha256"] = self.w["product_sha256"]
        self.f.write()
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertFalse(rep["C-REPEAT"]["pass"])
        self.assertIn("is the release roster's 135 product",
                      rep["C-REPEAT"]["failed"]["data_b2_j102.npz@repeat/task-1/data_b2_j102"])

    def test_a_member_that_is_another_members_135_product_fails(self):
        """limitation-resolver's case (ROSTER139-A-READ.md, finding 1): b1 carries what the release lists for b2."""
        self.f.roster_rows[1]["sha256"] = self.f.rows[0]["product_sha256"]
        self.f.write()
        self.failed("the product is a 135 product the release roster lists as data_b2_j102.npz", member="data_b1_j101.npz")

    def test_a_member_with_no_release_row_that_is_a_135_product_fails(self):
        """b51-b2000 have no release row of their own; the digest is another class's, of another content."""
        self.f.roster_rows[0].update(ensemble="C_seed", content="rows sidecar", file_name="seed_y.npz",
                                     sha256=self.f.rows[0]["product_sha256"])
        self.f.write()
        self.assertNotIn("data_b1_j101.npz", r.release_names(self.f.roster.read_bytes()))
        self.failed("the product is a 135 product the release roster lists as seed_y.npz", member="data_b1_j101.npz")

    def test_a_witness_that_is_another_135_product_fails(self):
        self.f.roster_rows[0]["sha256"] = self.w["product_sha256"]
        self.f.write()
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertIn("the product is a 135 product the release roster lists as data_b1_j101.npz",
                      rep["C-REPEAT"]["failed"]["data_b2_j102.npz@repeat/task-1/data_b2_j102"])

    def test_a_product_whose_meta_states_another_definition_fails(self):
        self.make(says={"data_b1_j101": "135"})
        self.failed("the product's meta definition is '135', not '139'", member="data_b1_j101.npz")
        self.make(says={"data_b1_j101": "139"})
        self.ok()


class Cli139(unittest.TestCase):
    def test_every_roster_option_is_required(self):
        argv = {"--class": KLASS, "--manifest": "m", "--expect-manifest-sha256": "a", "--root": "r", "--report": "o",
                "--roster-139": "x", "--expect-roster-sha256": "a", "--definition": "139",
                "--expect-input-manifest-sha256": "a"}
        for opt in ("--roster-139", "--expect-roster-sha256", "--definition", "--expect-input-manifest-sha256"):
            with self.subTest(missing=opt):
                p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "class_verify_roster139.py"),
                                    *[x for k, val in argv.items() if k != opt for x in (k, val)]],
                                   capture_output=True, text=True)
                self.assertEqual(p.returncode, 2)
                self.assertIn(f"the following arguments are required: {opt}", p.stderr)

    def test_the_release_default_behaves_the_same_with_this_module_loaded(self):
        """Read 1: the release CLI on a release fixture gives the same exit code, stdout, stderr and report bytes
        whether or not class_verify_roster139 was imported first."""
        d = Path(tempfile.mkdtemp(prefix="classver139-rel-"))
        try:
            f = base.Fixture(d, "laterals", 3, "A")
            loaded = base.SHIM.replace("import ensemble_class_verify as v; ",
                                       "import ensemble_class_verify as v; import class_verify_roster139; ")
            self.assertNotEqual(loaded, base.SHIM)
            outs = []
            for shim in (base.SHIM, loaded):
                report = d / "report.json"
                if report.exists():
                    report.unlink()
                argv = ["--class", "laterals", "--manifest", str(f.manifest), "--expect-manifest-sha256",
                        sha(f.manifest.read_bytes()), "--root", str(f.root), "--report", str(report)]
                p = subprocess.run([sys.executable, "-I", "-B", "-c", shim, str(HERE), str(f.roster),
                                    sha(f.roster.read_bytes()), *argv], capture_output=True, text=True, timeout=120)
                outs.append((p.returncode, p.stdout, p.stderr, report.read_bytes()))
            self.assertEqual(outs[0], outs[1])
            self.assertEqual(outs[0][0], 0, outs[0][2])
        finally:
            shutil.rmtree(d)

    def test_the_runner_never_gates_the_baseline(self):
        """Read 2: an inherited CLASSVER_MUTANT never reaches the baseline; every mutant run carries it."""
        import mutants_class_verify as mcv
        envs = []

        def fake(cmd, **kw):
            envs.append(kw["env"])
            return subprocess.CompletedProcess(cmd, 0, "", "OK\n")
        with base.mock.patch.dict(os.environ, {"CLASSVER_MUTANT": "1"}), \
                base.mock.patch.object(mcv.subprocess, "run", fake):
            mcv.run(Path("/nonexistent"), mutant=False)
            base_envs, envs[:] = list(envs), []
            mcv.run(Path("/nonexistent"), mutant=True)
        self.assertEqual(len(base_envs), len(mcv.TESTS))
        self.assertTrue(all("CLASSVER_MUTANT" not in e for e in base_envs))
        self.assertTrue(all(e.get("CLASSVER_MUTANT") == "1" for e in envs))

    @unittest.skipUnless(v.ROSTER.exists(), "the release roster is not at its repository path (a mutant mirror)")
    def test_the_release_default_on_its_own_roster_behaves_the_same(self):
        """Read 2: the release CLI with its BUILT-IN roster (no shim), on an empty manifest of laterals: exit 3 with all
        ten release members missing, the same bytes whether or not this module was imported first."""
        d = Path(tempfile.mkdtemp(prefix="classver139-own-"))
        try:
            manifest = d / "m.tsv"
            manifest.write_text(f"# {v.MANIFEST_SCHEMA}\n" + "\t".join(v.MANIFEST_COLUMNS) + "\n")
            (d / "root").mkdir()
            argv = ["--class", "laterals", "--manifest", str(manifest), "--expect-manifest-sha256",
                    sha(manifest.read_bytes()), "--root", str(d / "root"), "--report", str(d / "r.json")]
            loaded = ("import sys; sys.path.insert(0, sys.argv[1]); import class_verify_roster139; "
                      "import ensemble_class_verify as v; sys.exit(v.main(sys.argv[2:]))")
            outs = []
            for cmd in ([sys.executable, "-I", "-B", str(HERE / "ensemble_class_verify.py"), *argv],
                        [sys.executable, "-I", "-B", "-c", loaded, str(HERE), *argv]):
                if (d / "r.json").exists():
                    (d / "r.json").unlink()
                p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
                outs.append((p.returncode, p.stdout, p.stderr, (d / "r.json").read_bytes()))
            self.assertEqual(outs[0], outs[1])
            rep = json.loads(outs[0][3])
            self.assertEqual((outs[0][0], rep["roster"]["sha256"], len(rep["missing"])), (3, v.ROSTER_SHA, 10))
        finally:
            shutil.rmtree(d)

    def test_the_release_verifier_is_unchanged(self):
        """The release default: ensemble_class_verify.py takes no roster option of this mode, importing this module
        rebinds none of its names, and its bytes are the blob the ACTIVE copy and verify-arrays logins pin."""
        p = subprocess.run([sys.executable, "-I", "-B", str(HERE / "ensemble_class_verify.py"), "--class", KLASS,
                            "--manifest", "m", "--expect-manifest-sha256", "a", "--root", "r", "--report", "o",
                            "--roster-139", "x"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("unrecognized arguments: --roster-139", p.stderr)
        names = ("ROSTER", "ROSTER_SHA", "manifest_rows", "check_member", "check_witness", "c_repeat", "verify",
                 "parse", "main", "roster_members")
        probe = ("import sys; sys.path.insert(0, sys.argv[1]); import ensemble_class_verify as v; "
                 f"before = [id(getattr(v, n)) for n in {names!r}]; import class_verify_roster139; "
                 f"print([id(getattr(v, n)) for n in {names!r}] == before)")
        p = subprocess.run([sys.executable, "-I", "-B", "-c", probe, str(HERE)], capture_output=True, text=True)
        self.assertEqual(p.stdout.strip(), "True", p.stderr)
        if os.environ.get("CLASSVER_MUTANT"):     # a mutant mirror changes the bytes on purpose (read 1, runner MAJOR)
            return
        raw = (HERE / "ensemble_class_verify.py").read_bytes()
        rel = HERE.relative_to(base.REPO).as_posix() + "/ensemble_class_verify.py"
        for login in ("copy-20261209/copy_login.sh", "verify-arrays-20261211/login_verify.sh"):
            with self.subTest(login=login):
                text = committed(f"{HERE.parent.relative_to(base.REPO).as_posix()}/{login}").decode()
                pinned = [line.split()[0] for line in text.splitlines() if line.endswith(f"  {rel}")]
                self.assertEqual(pinned, [sha(raw)])


# ----------------------------------------------------------------------------------------------------------------------
# The (B) path (DIR-GO-MS139-CLASSVERIFY-B-1218, D02 R0-R6; DIR-RULING-MS139-NO-RENAME-1218). The fixtures are written by
# the wrapper's OWN code: ens_capture.finish_run lays out each invocation, ens_capture.RunMode.record() gives the
# reference-free fields, ens_capture.argv_sha256 the roster's task_argv_sha256. The stems are 135 release file names,
# as MS139's are (LR's roster at 5c482bc7 / d1df4470).

cap = base.cap
KLASS_B = "model spread"
MODELS = ("tune_v1", "nuwro", "gibuu", "genie_mec", "closure_nuwro", "closure_tune_v1")
B_STEMS = tuple(f"L-5D-PV_e_{m}" for m in MODELS)       # the release roster's 6 model spread fine-grid names
VALIDATION = "7" * 64
B_INPUTS = {"eav139-b1-run2/out/of_inputs_5d_v2.npz": "1" * 64, "eav139-u1a/lane4/out/bkg/bkg_dump.npz": "2" * 64,
            **{f"eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/{m}.json": f"{k + 3}" * 64
               for k, m in enumerate(MODELS)}}


def b_argv(stem, where):
    """A pvl_unfold writer argv (the 135 table's form after --), its --npz/--bkg/--ratio the 139 inputs'."""
    m = stem.split("_e_", 1)[1]
    p = "/pscratch/sd/j/josephrb/"
    return ["--rung", "L-5D-PV", "--arm", "e", "--features", "all",
            "--ratio", f"{p}eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/{m}.json",
            "--expect-ratio-sha256", B_INPUTS.get(f"eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/{m}.json", "6" * 64),
            "--npz", f"{p}eav139-b1-run2/out/of_inputs_5d_v2.npz", "--expect-npz-sha256", "1" * 64,
            "--bkg", f"{p}eav139-u1a/lane4/out/bkg/bkg_dump.npz", "--expect-bkg-sha256", "2" * 64,
            "--estimator-seed", "42", "--threads", "32", "--iters", "5", "--out", f"{where}/{stem}.npz"]


def b_matched(stem):
    m = stem.split("_e_", 1)[1]
    p = "/pscratch/sd/j/josephrb/"
    names = ("eav139-b1-run2/out/of_inputs_5d_v2.npz", "eav139-u1a/lane4/out/bkg/bkg_dump.npz",
             f"eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/{m}.json")
    return {p + n: B_INPUTS.get(n, "6" * 64) for n in names}


class FixtureB(base.Fixture):
    """A 139 (B) class: one finish_run invocation per member at main/ms139_<k>/, the 139 roster tracked in its own
    repository, the input manifest pinned, and a release roster that lists every member under this class (and one
    of them under a second class too, as L-5D-PV_e_closure_nuwro / L-5D-PV_e_genie_mec are)."""

    def __init__(self, d, stems=B_STEMS, klass=KLASS_B):
        self.d, self.klass, self.kind, self.mode = d, klass, "B", "reference-free"
        self.code = data.wrapper_code_digests()
        self.root = d / "root"
        self.root.mkdir()
        self.stems = list(stems)
        self.repo = d / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        self.roster139 = self.repo / "rosters" / "ms139.tsv"
        self.roster139.parent.mkdir()
        self.inputs_path = d / "ms139-inputs.json"
        self.inputs_path.write_text(json.dumps({"schema": "ensemble-inputs/1", "definition": "139", "inputs": [
            {"name": n, "sha256": s, "receipt": "docs/receipts/x.txt"} for n, s in B_INPUTS.items()]}, indent=1) + "\n")
        self.inputs = sha(self.inputs_path.read_bytes())
        self.entries = json.loads(self.inputs_path.read_text())["inputs"]
        self.validation = VALIDATION
        self.set_roster(self.synthetic_roster())
        self.rows, self.release = [], {}
        for k, stem in enumerate(self.stems):
            self.rows.append(self.invocation(stem, k, f"main/ms139_{k}"))
        self.roster_rows = [dict(ensemble=klass, set="ms", replica_id=str(k), content="fine-grid unfold",
                                 file_name=f"{s}.npz", sha256=sha(f"135 {s}".encode()), bytes="1", location="x",
                                 verification="v", pin="p", bytes_record="r") for k, s in enumerate(self.stems)]
        self.roster_rows.append(dict(self.roster_rows[1], ensemble="closure and coverage (F0, 8,545)"))
        self.write()

    def synthetic_roster(self, extra=(), rows=None):
        lines = [f"# {common.SCHEMA_ROSTER}", "\t".join(common.ROSTER_COLUMNS)]
        lines += rows if rows is not None else [
            f"139\t{self.klass}\tpvl_unfold\t{s}\t{cap.argv_sha256(b_argv(s, '/w'))}" for s in self.stems]
        lines += [f"139\tC_seed\ts5p_numerics\tseed_x\t{'c' * 64}"]
        lines += list(extra)
        return ("\n".join(lines) + "\n").encode()

    def set_roster(self, raw, add=True):
        self.roster139.write_bytes(raw)
        if add:
            git(self.repo, "add", "rosters/ms139.tsv")
        self.roster_raw = raw

    def row_of(self, stem):
        rows = r.roster_rows_139(self.roster_raw, "139", self.klass)
        if f"{stem}.npz" in rows:
            return rows[f"{stem}.npz"]
        return {"definition": "139", "class": self.klass, "writer": "pvl_unfold", "stem": stem,     # an unrostered
                "task_argv_sha256": cap.argv_sha256(b_argv(stem, "/w"))}                          # member (T7)

    def record(self, stem, where, written, node, job, **fields):
        """The writer wrapper's record (ens_pvl_unfold.run) with RunMode.record()'s reference-free fields."""
        mode = cap.RunMode.__new__(cap.RunMode)
        mode.free, mode.definition, mode.role, mode.klass = True, "139", "data", self.klass
        mode.manifest_sha256, mode.rows, mode.census = self.inputs, [self.row_of(stem)], None
        mode.opts, mode.matched = {"expect_roster_sha256": sha(self.roster_raw)}, b_matched(stem)
        val = {"done": "/pscratch/ms135/validation/RUN.done", "sha256": self.validation}
        mode.samecode = {"pass": True, "validation": val}
        rec = {"schema": "ensemble-run/1", "writer": "pvl_unfold", "writer_argv": b_argv(stem, where),
               "definition": "139", "producer_repo": "/prod", "module_origins": {"pass": True},
               "slurm_job": job, "node": node, "code_sha256": dict(self.code),
               "code_guard": {"pass": True, "validation": dict(val), "rerun": {}, "files": {}},
               **mode.record(), "input_check": {}, "normalization": {}, "writer_rc": 0, "refused": None,
               "side_files": [written], "complete": {"pass": True, "n_pass": 1, "n_expected": 1},
               "inputs_after": {"pass": True}}
        rec.update(fields)
        return rec

    def invocation(self, stem, k, attempt, node="nid00100", job="1000", side_meta=None, product_meta=None,
                   register=True, **fields):
        where = self.root / attempt
        where.mkdir(parents=True)
        name = f"{stem}.npz"
        pmeta = dict({"tag": stem, "slurm_job": job}, **(product_meta or {}))
        product = {"xsec_flat": np.arange(6, dtype=np.float64) + k, "shape": np.array([2, 3]),
                   "meta": data.meta_array(pmeta)}
        p_sha = common.write_npz_x(where / name, product)
        identity = common.product_identity_sha256(product)
        smeta = dict({"schema": common.SCHEMA_UNION, "definition": "139", "product_identity_sha256": identity,
                      "input_manifest_sha256": self.inputs, "code_sha256": dict(self.code)}, **(side_meta or {}))
        (where / cap.SIDE_DIR).mkdir()
        s_sha = common.write_npz_x(where / cap.SIDE_DIR / f"{stem}.union.npz",
                                   {"union_xsec": np.ones(4) + k, "meta": data.meta_array(smeta)})
        written = {"product": name, "stem": stem, "product_sha256": p_sha, "product_identity_sha256": identity,
                   "side": f"{stem}.union.npz", "side_sha256": s_sha, "controls": {}}
        rec_name = f"RUN-pvl_unfold-{stem}-{job}-1.json"
        assert cap.finish_run(where, rec_name, self.record(stem, str(where), written, node, job, **fields), True, [name])
        done = where / f"RUN-pvl_unfold-{stem}-{job}-1.done"
        row = {"member": name, "reference_sha256": "-", "done": f"{attempt}/{done.name}",
               "done_sha256": sha(done.read_bytes()), "product": f"{attempt}/{name}", "product_sha256": p_sha,
               "side": f"{attempt}/{cap.SIDE_DIR}/{stem}.union.npz", "side_sha256": s_sha, "column": "-",
               "column_sha256": "-", "attempt": attempt, "rejected_attempts": "-", "rerun_sha256": "-"}
        if not register:
            return {"member": name, "attempt": attempt, "done": row["done"], "done_sha256": row["done_sha256"],
                    "product_sha256": p_sha, "side_sha256": s_sha, "column_sha256": "-"}
        return row

    def redo(self, stem, **kw):
        """Re-make ``stem``'s main invocation with changed fields (a new attempt dir; the manifest row replaced)."""
        k = self.stems.index(stem)
        attempt = f"main/ms139_{k}_redo{len(list(self.root.glob(f'main/ms139_{k}_redo*')))}"
        self.rows[k] = self.invocation(stem, k, attempt, **kw)
        self.write()

    def witness(self, stem, node="nid00200", **kw):
        k = self.stems.index(stem)
        return self.invocation(stem, k, f"repeat/ms139_{k}", node=node, job="2000", register=False, **kw)

    def run(self, report=None, manifest_sha=None, expect_code="wrapper", repeats=None, repeats_sha=None, fresh=True,
            **opts):
        if expect_code == "wrapper":              # (B) requires the code pin: the wrapper set the fixture wrote
            expect_code = dict(self.code)
        report = report or self.d / "report.json"
        if fresh and report.exists():
            report.unlink()
        o = {"kind": "B", "class": self.klass, "roster-139": str(self.roster139),
             "expect-roster-sha256": sha(self.roster_raw), "definition": "139",
             "input-manifest": str(self.inputs_path), "expect-input-manifest-sha256": self.inputs,
             "expect-validation-sha256": self.validation}
        o.update({k.replace("_", "-"): val for k, val in opts.items()})
        argv = ["--manifest", str(self.manifest), "--expect-manifest-sha256",
                manifest_sha or sha(self.manifest.read_bytes()), "--root", str(self.root), "--report", str(report)]
        for k, val in o.items():
            if val is not None:
                argv += [f"--{k}", val]
        if repeats is not None:
            argv += ["--repeats", str(repeats), "--expect-repeats-sha256", repeats_sha or sha(Path(repeats).read_bytes())]
        if expect_code is not None:
            code = self.d / "expect-code.json"
            code.write_text(json.dumps(expect_code))
            argv += ["--expect-code-sha256", str(code)]
        p = subprocess.run([sys.executable, "-I", "-B", "-c", SHIM, str(HERE), str(self.roster),
                            sha(self.roster.read_bytes()), str(self.repo), *argv],
                           capture_output=True, text=True, timeout=120)
        rep = json.loads(report.read_text()) if report.exists() else None
        return p, rep

    def a(self, **kw):
        """The pins as verify() holds them, for the in-process check_free_b tests."""
        ns = argparse.Namespace(klass=self.klass, definition="139", expect_roster_sha256=sha(self.roster_raw),
                                expect_input_manifest_sha256=self.inputs, expect_validation_sha256=self.validation)
        for k, val in kw.items():
            setattr(ns, k, val)
        return ns

    def main_record(self, stem):
        row = self.rows[self.stems.index(stem)]
        return r.b_record(r.v.Root(self.root), row["done"], row["done_sha256"], "the run record")


np, mock = base.np, base.mock


class BaseB(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="classverB-"))
        self.f = FixtureB(self.d)
        self.reps = self.f.write_repeats([self.f.witness("L-5D-PV_e_nuwro")])

    def tearDown(self):
        shutil.rmtree(self.d)

    def ok(self, **kw):
        p, rep = self.f.run(repeats=self.reps, **kw)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return rep

    def failed(self, needle, member="L-5D-PV_e_nuwro.npz", n_failed=1, **kw):
        p, rep = self.f.run(repeats=self.reps, **kw)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertFalse(rep["C-COMPLETE"]["pass"])
        self.assertIn(member, rep["failed"], rep["failed"])
        self.assertIn(needle, rep["failed"][member])
        self.assertEqual(len(rep["failed"]), n_failed, rep["failed"])
        return rep

    def refused(self, needle, repeats=True, **kw):
        p, rep = self.f.run(repeats=self.reps if repeats else None, **kw)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(needle, p.stderr)
        self.assertIsNone(rep)


class T1CompleteB(BaseB):
    def test_a_complete_b_class_on_release_stems_passes(self):
        rep = self.ok()
        self.assertEqual(rep["kind"], "B")
        self.assertEqual(rep["C-COMPLETE"]["n_verified"], 6)
        self.assertEqual(rep["validation_sha256"], VALIDATION)
        self.assertEqual({m["definition"] for m in rep["members"].values()}, {"139"})
        self.assertTrue(rep["C-REPEAT"]["pass"], rep["C-REPEAT"])
        self.assertEqual({w["member"] for w in rep["repeats"]}, {"L-5D-PV_e_nuwro.npz"})
        # the stems ARE release file names: the scoped R1 is what lets them through
        self.assertTrue({f"{s}.npz" for s in B_STEMS} <= r.release_names(self.f.roster.read_bytes()))

    def test_the_fixture_record_has_the_wrappers_fields(self):
        """The record the verifier reads is RunMode.record()'s and finish_run's: every key R3-R5 read is there."""
        run = self.f.main_record("L-5D-PV_e_tune_v1")
        for key in ("mode", "definition", "class", "writer", "writer_argv", "roster_sha256", "roster_rows",
                    "input_manifest_sha256", "inputs", "validation", "code_guard", "inputs_after", "side_files"):
            self.assertIn(key, run)
        r.check_free_b(run, self.f.row_of("L-5D-PV_e_tune_v1"), self.f.a(), self.f.entries)

    def test_without_a_witness_c_repeat_fails(self):
        p, rep = self.f.run(repeats=None)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertFalse(rep["C-REPEAT"]["pass"])


class T2ThePathIsChosenByKind(BaseB):
    def test_without_kind_a_b_class_is_still_refused(self):
        p, rep = self.f.run(repeats=self.reps, kind=None, input_manifest=None, expect_validation_sha256=None)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIsNone(rep)
        # the (A) mode's refusal, word for word as before the (B) path
        self.assertIn("the 139 roster mode verifies ensemble_data (A) members; 'model spread' is (B)\n", p.stderr)

    def test_verify_leaves_the_callers_namespace_alone(self):
        a = argparse.Namespace(klass="model spread", definition="139")
        before = dict(vars(a))
        with self.assertRaises(v.Refused):
            r.verify(a)
        self.assertEqual(vars(a), before)

    def test_the_a_mode_never_loads_the_wrapper(self):
        """The (A) mode runs without ens_capture: a (B)-only import (read 1, item 5)."""
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import class_verify_roster139; "
                "print('ens_capture' in sys.modules)")
        out = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(HERE)], capture_output=True, text=True,
                             timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "False")

    def test_r0_kind_must_be_the_declarations(self):
        self.refused("--kind A but 'model spread' is (B)", kind="A")
        self.refused("--kind B but 'C_stat set A' is (A)", **{"class": "C_stat set A"})

    def test_r0_the_b_options(self):
        self.refused("--kind B needs --input-manifest", input_manifest=None)
        self.refused("--kind B needs --input-manifest", expect_validation_sha256=None)
        p, rep = self.f.run(repeats=self.reps, expect_code=None)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("and --expect-code-sha256", p.stderr)
        self.refused("--expect-validation-sha256 is not 64 hex", expect_validation_sha256="x")
        self.refused("the input manifest", expect_input_manifest_sha256="0" * 64)

    def test_the_input_manifest_must_be_139s(self):
        doc = json.loads(self.f.inputs_path.read_text())
        doc["definition"] = "135"
        self.f.inputs_path.write_text(json.dumps(doc))
        self.refused("the input manifest: C-INPUT", expect_input_manifest_sha256=sha(self.f.inputs_path.read_bytes()))

    def test_b_options_on_an_a_class_are_refused(self):
        (self.d / "a").mkdir()
        f = Fixture139(self.d / "a")
        p, rep = f.run(input_manifest=str(self.f.inputs_path))
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("are (B) options", p.stderr)


class T3TheReleaseVerifierGap(unittest.TestCase):
    """D02 F4 / D01: the RELEASE verifier's (B) path checked no definition (#2304). DIR-RULING-RELEASE-B-GAP-1218
    closed it there: a (B) record or side file of definition 139 under the model spread rows now FAILS the release
    verifier, as it fails this module's (B) path; the unplanted 135 fixture still passes."""

    def run_release(self, **plants):
        d = Path(tempfile.mkdtemp(prefix="classverB-rel-"))
        try:
            f = base.Fixture(d, KLASS_B, 2, "B", "reference-free", **plants)
            reps = f.write_repeats(f.add_member(f.rows[0]["member"], 0, node="nid00200", attempt="w0", register=False))
            return f.run(repeats=reps)
        finally:
            shutil.rmtree(d)

    def test_the_release_verifier_passes_a_genuine_135_b_class(self):
        p, rep = self.run_release()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"] and rep["C-REPEAT"]["pass"])

    def test_the_release_verifier_now_fails_a_139_definition_under_ms_rows(self):
        for plants in ({"side_changes": {"definition": "139"}},
                       {"record_changes": {"definition": "139"}, "side_changes": {"definition": "139"}}):
            with self.subTest(plants=plants):
                p, rep = self.run_release(**plants)
                self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
                self.assertFalse(rep["C-COMPLETE"]["pass"])


class T4RecordFieldsB(BaseB):
    def test_each_r3_r5_field_fails_alone(self):
        stem = "L-5D-PV_e_tune_v1"
        good = self.f.main_record(stem)
        row, a, ins = self.f.row_of(stem), self.f.a(), self.f.entries
        other_argv = list(good["writer_argv"])
        other_argv[other_argv.index("--iters") + 1] = "6"
        cases = [("mode", "reproduction", "mode is 'reproduction'"),
                 ("definition", "135", "definition is '135'"),
                 ("class", "closure and coverage (F0, 8,545)", "class is"),
                 ("writer", "s5n_pseudo", "writer is"),
                 ("roster_sha256", "0" * 64, "roster_sha256 is"),
                 ("input_manifest_sha256", "2" * 64, "input_manifest_sha256 is"),
                 ("roster_rows", [], "roster_rows is"),
                 ("roster_rows", [row, row], "roster_rows is"),
                 ("roster_rows", [dict(row, writer="s5n_pseudo")], "roster_rows is"),
                 ("writer_argv", other_argv, "writer_argv hashes to"),
                 ("writer_argv", "--rung L-5D-PV", "writer_argv is not a list"),
                 ("writer_argv", [a_ for a_ in good["writer_argv"] if a_ != "--out" and not a_.endswith(".npz")],
                  "writer_argv: "),
                 ("reference_sha256", "3" * 64, "names a saved reference"),
                 ("reference_sha256", None, "names a saved reference"),
                 ("side_files", [dict(good["side_files"][0], reference_sha256="3" * 64)], "names a saved reference"),
                 ("code_guard", dict(good["code_guard"], **{"pass": False}), "code_guard did not pass"),
                 ("code_guard", None, "code_guard did not pass"),
                 ("validation", {"done": "/x", "sha256": "8" * 64}, "is not code_guard's"),
                 ("inputs", {}, "matched no inputs"),
                 ("inputs", None, "matched no inputs"),
                 ("inputs", dict(good["inputs"], **{"/p/of_inputs_5d.npz": "07fccc1a" + "0" * 56}),
                  "'s input /p/of_inputs_5d.npz: C-INPUT"),
                 ("inputs", {k: ("2" * 64 if k.endswith("of_inputs_5d_v2.npz") else d)
                             for k, d in good["inputs"].items()}, "is not the pinned input manifest's"),
                 ("inputs", {k: d for k, d in good["inputs"].items() if not k.endswith("bkg_dump.npz")},
                  "which its inputs do not record"),
                 ("inputs", {**{k: d for k, d in good["inputs"].items() if not k.endswith("bkg_dump.npz")},
                             "eav139-u1a/lane4/out/bkg/bkg_dump.npz": "2" * 64}, "is not the pinned input manifest's"),
                 ("complete", dict(good["complete"], reference_sha256="3" * 64), "names a saved reference"),
                 ("side_files", [good["side_files"][0], dict(good["side_files"][0], product="x.npz")],
                  "is not ONE entry"),
                 ("side_files", [dict(good["side_files"][0], product="L-5D-PV_e_gibuu.npz")], "is not ONE entry"),
                 ("side_files", [], "is not ONE entry"),
                 ("writer_argv", good["writer_argv"][:-1] + ["/w/L-5D-PV_e_gibuu.npz"], "--out is not"),
                 ("writer_argv", good["writer_argv"] + ["--out", "/w/x.npz"], "writer_argv: "),
                 ("inputs_after", {"pass": False}, "inputs_after did not pass")]
        for key, value, needle in cases:
            with self.subTest(key=key, value=str(value)[:40]):
                run = dict(copy.deepcopy(good), **{key: value})
                with self.assertRaisesRegex(v.Incomplete, re.escape(needle)):
                    r.check_free_b(run, row, a, ins)
        with self.subTest("validation pin"):
            with self.assertRaisesRegex(v.Incomplete, "expect-validation-sha256"):
                r.check_free_b(good, row, self.f.a(expect_validation_sha256="9" * 64), ins)
        with self.subTest("validation equal to code_guard's but not the pin"):
            val = {"done": "/x", "sha256": "8" * 64}
            run = dict(copy.deepcopy(good), validation=val, code_guard=dict(good["code_guard"], validation=val))
            with self.assertRaisesRegex(v.Incomplete, "is not code_guard's at"):
                r.check_free_b(run, row, a, ins)
        with self.subTest("validation at the pin but not code_guard's"):
            run = dict(copy.deepcopy(good), validation={"done": "/elsewhere/RUN.done", "sha256": VALIDATION})
            with self.assertRaisesRegex(v.Incomplete, "is not code_guard's at"):
                r.check_free_b(run, row, a, ins)
        for key in ("mode", "roster_rows", "class", "validation", "inputs", "inputs_after", "writer_argv"):
            with self.subTest(dropped=key):
                run = copy.deepcopy(good)
                run.pop(key)
                with self.assertRaises(v.Incomplete):
                    r.check_free_b(run, row, a, ins)
        r.check_free_b(good, row, a, ins)                     # the unmodified record passes
        with self.subTest("an --out basename change alone keeps the argv digest: --out is bound separately"):
            self.assertEqual(cap.argv_sha256(good["writer_argv"][:-1] + ["/w/L-5D-PV_e_gibuu.npz"]),
                             row["task_argv_sha256"])
        with self.subTest("out_value: ONE --out X, no --out= form"):
            self.assertEqual(r.out_value(["--a", "--out", "/w/m.npz"], "w"), "/w/m.npz")
            for argv in (["--out"], ["--x"], ["--out", "a", "--out", "b"], ["--out", "a", "--out=b"]):
                with self.assertRaisesRegex(v.Incomplete, "ONE --out value"):
                    r.out_value(argv, "w")
        with self.subTest("a recorded input under a relative key"):
            rel = {k.replace("/pscratch/sd/j/josephrb/", ""): d for k, d in good["inputs"].items()}
            with self.assertRaisesRegex(v.Incomplete, "is not the pinned input manifest's"):
                r.check_free_b(dict(copy.deepcopy(good), inputs=rel), row, a, ins)


    def test_a_record_field_fails_its_member_end_to_end(self):
        self.f.redo("L-5D-PV_e_nuwro", definition="135")
        self.failed("definition is '135'")

    def test_a_side_meta_naming_a_reference_fails(self):
        self.f.redo("L-5D-PV_e_nuwro", side_meta={"reference_sha256": "3" * 64})
        self.failed("the side's meta names a saved reference")
        self.f.redo("L-5D-PV_e_nuwro", side_meta={"extra": {"reference_sha256": "3" * 64}})
        self.failed("the side's meta names a saved reference")

    def test_the_side_meta_carries_139_and_the_pin(self):
        self.f.redo("L-5D-PV_e_nuwro", side_meta={"definition": "135"})
        self.failed("the side's meta definition is '135'")
        self.f.redo("L-5D-PV_e_nuwro", side_meta={"input_manifest_sha256": "0" * 64})
        self.failed("the side's meta input_manifest_sha256")


class B_InputsBindTheArgv(BaseB):
    """check_inputs_b alone (delta read, BLOCKER 1): the wrapper keys inputs by abspath in ITS working directory."""

    def setUp(self):
        super().setUp()
        self.good = self.f.main_record("L-5D-PV_e_tune_v1")
        self.argv = self.good["writer_argv"]

    def check(self, argv, inputs=None):
        r.check_inputs_b(dict(self.good, inputs=inputs or self.good["inputs"]), argv, self.f.entries, "the record")

    def test_the_genuine_absolute_argv_passes(self):
        self.check(self.argv)

    def test_a_relative_argv_input_recorded_under_its_abspath_passes(self):
        """STOP: a genuine relative --npz (the wrapper resolved it in its own cwd) is not refused."""
        self.check([x.replace("/pscratch/sd/j/josephrb/", "") if x.endswith(".npz") and "of_inputs" in x else x
                    for x in self.argv])

    def test_a_relative_argv_input_not_recorded_fails(self):
        inputs = {k: d for k, d in self.good["inputs"].items() if "of_inputs" not in k}
        argv = [x.replace("/pscratch/sd/j/josephrb/", "") if "of_inputs" in x else x for x in self.argv]
        with self.assertRaisesRegex(v.Incomplete, "which its inputs do not record"):
            self.check(argv, inputs)

    def test_a_dotted_relative_argv_input_fails(self):
        argv = [x.replace("/pscratch/sd/j/josephrb/", "../") if "of_inputs" in x else x for x in self.argv]
        with self.assertRaisesRegex(v.Incomplete, "which its inputs do not record"):
            self.check(argv)

    def test_a_dotted_relative_argv_input_fails_even_against_a_dotted_recorded_key(self):
        """STOP (VM run r139b-mut-10, B56 SURVIVED at ce221379): match_input normalizes, so a recorded absolute key
        that keeps a ".." component passes it, and without the ".." clause a relative "../" argv value would match that
        key's suffix. The clause must refuse it."""
        key = next(k for k in self.good["inputs"] if "of_inputs" in k)
        self.assertTrue(key.startswith("/pscratch/sd/j/josephrb/"), key)
        dotted = key.replace("/pscratch/sd/j/josephrb/", "/pscratch/sd/j/josephrb/x/../", 1)
        inputs = {(dotted if k == key else k): d for k, d in self.good["inputs"].items()}
        self.check(self.argv, {k: d for k, d in inputs.items()} | {key: self.good["inputs"][key]})   # sanity: keys pass
        argv = [x.replace("/pscratch/sd/j/josephrb/", "../") if "of_inputs" in x else x for x in self.argv]
        with self.assertRaisesRegex(v.Incomplete, "which its inputs do not record"):
            self.check(argv, inputs)

    def test_the_opt_equals_form_is_read_as_its_value(self):
        argv = list(self.argv)
        i = argv.index("--npz")
        argv[i:i + 2] = [f"--npz={argv[i + 1]}"]
        self.check(argv)                                                   # recorded: passes
        inputs = {k: d for k, d in self.good["inputs"].items() if "of_inputs" not in k}
        with self.assertRaisesRegex(v.Incomplete, "which its inputs do not record"):
            self.check(argv, inputs)

    def test_the_out_value_is_never_an_input(self):
        """STOP: an --out destination sharing a manifest name's suffix is not taken for an input."""
        argv = self.argv[:-1] + ["/w/eav139-b1-run2/out/of_inputs_5d_v2.npz"]
        inputs = {k: d for k, d in self.good["inputs"].items()}
        self.check(argv, inputs)
        self.assertNotIn("/w/eav139-b1-run2/out/of_inputs_5d_v2.npz", inputs)

    def test_an_absolute_argv_input_not_recorded_fails(self):
        inputs = {k: d for k, d in self.good["inputs"].items() if "bkg_dump" not in k}
        with self.assertRaisesRegex(v.Incomplete, "which its inputs do not record"):
            self.check(self.argv, inputs)


class B_NamespaceDefaults(unittest.TestCase):
    def test_a_namespace_subclass_keeps_its_class_attributes(self):
        """STOP (delta read, BLOCKER 2): a caller's Namespace subclass with a class-level default still has it."""
        class Opts(argparse.Namespace):
            expect_code_sha256 = None
        a = Opts(klass="C_stat set A")
        b = r.with_b_defaults(a)
        self.assertIsInstance(b, Opts)
        self.assertIsNone(b.expect_code_sha256)
        self.assertEqual((b.kind, b.input_manifest, b.expect_validation_sha256), (None, None, None))
        self.assertFalse(hasattr(a, "kind"))                             # the caller's object is unchanged
        c = r.with_b_defaults(Opts(klass="x", kind="B"))
        self.assertEqual(c.kind, "B")                                     # a given value is kept

class B_RecordIsReadAtItsDigests(BaseB):
    def test_the_done_marker_at_its_digest(self):
        row = self.f.rows[0]
        root = r.v.Root(self.f.root)
        try:
            with self.assertRaisesRegex(v.Incomplete, "done marker"):
                r.b_record(root, row["done"], "0" * 64, "the run record")
        finally:
            root.close()

    def test_the_run_record_at_the_markers_digest(self):
        row = self.f.rows[0]
        attempt = row["done"].rsplit("/", 1)[0]
        done = json.loads((self.f.root / row["done"]).read_text())
        rec = self.f.root / attempt / done["run_record"]
        rec.write_bytes(rec.read_bytes() + b" ")             # the same JSON, other bytes
        root = r.v.Root(self.f.root)
        try:
            with self.assertRaisesRegex(v.Incomplete, "the run record"):
                r.b_record(root, row["done"], row["done_sha256"], "the run record")
        finally:
            root.close()

    def test_a_marker_without_its_run_record_listed(self):
        row = self.f.rows[0]
        done = self.f.root / row["done"]
        doc = json.loads(done.read_text())
        doc["products"].pop(doc["run_record"])
        done.write_text(json.dumps(doc))
        root = r.v.Root(self.f.root)
        try:
            with self.assertRaisesRegex(v.Incomplete, "does not list its run_record"):
                r.b_record(root, row["done"], sha(done.read_bytes()), "the run record")
        finally:
            root.close()


class T5NotA135ProductB(BaseB):
    def test_a_product_at_the_release_digest_fails(self):
        k = self.f.stems.index("L-5D-PV_e_nuwro")
        self.f.roster_rows[k]["sha256"] = self.f.rows[k]["product_sha256"]
        self.f.roster_rows[-1]["sha256"] = self.f.rows[k]["product_sha256"]   # its second class's row: one digest
        self.f.write()
        self.failed("is the release roster's 135 product")

    def test_another_members_135_product_fails(self):
        k, m = self.f.stems.index("L-5D-PV_e_nuwro"), self.f.stems.index("L-5D-PV_e_gibuu")
        self.f.roster_rows[m]["sha256"] = self.f.rows[k]["product_sha256"]
        self.f.write()
        self.failed("the product is a 135 product the release roster lists as L-5D-PV_e_gibuu.npz")

    def test_a_witness_that_is_another_members_135_product_fails(self):
        stem = "L-5D-PV_e_gibuu"
        k, m = self.f.stems.index(stem), self.f.stems.index("L-5D-PV_e_tune_v1")
        wit = self.f.witness(stem, node="nid00300")
        self.f.roster_rows[m]["sha256"] = wit["product_sha256"]
        self.f.write()
        p, rep = self.f.run(repeats=self.f.write_repeats([wit]))
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("the product is a 135 product the release roster lists as L-5D-PV_e_tune_v1.npz",
                      rep["C-REPEAT"]["failed"][f"{stem}.npz@repeat/ms139_{k}"])

    def test_a_product_whose_meta_says_135_fails(self):
        self.f.redo("L-5D-PV_e_nuwro", product_meta={"definition": "135"})
        self.failed("the product's meta definition is '135'")

    def test_a_135_input_digest_fails_end_to_end(self):
        stem = "L-5D-PV_e_nuwro"
        self.f.redo(stem, inputs=dict(b_matched(stem), **{"/pscratch/x/of_inputs_5d.npz": "07fccc1a" + "0" * 56}))
        self.failed("'s input /pscratch/x/of_inputs_5d.npz: C-INPUT")

    def test_another_members_ratio_under_this_path_fails(self):
        stem = "L-5D-PV_e_nuwro"
        ratio = "eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/"
        self.f.redo(stem, inputs={k: (B_INPUTS[ratio + "gibuu.json"] if k.endswith("nuwro.json") else d)
                                  for k, d in b_matched(stem).items()})
        self.failed("is not the pinned input manifest's")

    def test_a_witness_product_at_the_release_digest_fails(self):
        stem = "L-5D-PV_e_gibuu"
        k = self.f.stems.index(stem)
        wit = self.f.witness(stem, node="nid00300")
        self.f.roster_rows[k]["sha256"] = wit["product_sha256"]           # gibuu has no second-class release row
        self.f.write()
        p, rep = self.f.run(repeats=self.f.write_repeats([wit]))
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertIn("is the release roster's 135 product", rep["C-REPEAT"]["failed"][f"{stem}.npz@repeat/ms139_{k}"])


class T6ScopedR1(BaseB):
    def test_another_class_row_naming_a_release_file_is_refused(self):
        self.f.set_roster(self.f.synthetic_roster(extra=[f"139\tC_seed\ts5p_numerics\tL-5D-PV_e_gibuu\t{'d' * 64}"]))
        self.refused("have a saved reference in the release roster")

    def test_another_definitions_row_of_a_member_stem_is_refused(self):
        self.f.set_roster(self.f.synthetic_roster(extra=[f"135\t{KLASS_B}\tpvl_unfold\tL-5D-PV_e_gibuu\t{'d' * 64}"]))
        self.refused("have a saved reference in the release roster")

    def test_a_member_the_release_lists_only_in_another_class_is_refused(self):
        k = self.f.stems.index("L-5D-PV_e_gibuu")
        self.f.roster_rows[k]["ensemble"] = "closure and coverage (F0, 8,545)"
        self.f.write()
        self.refused("have a saved reference in the release roster")

    def test_one_release_name_at_a_135_and_a_139_digest_is_refused(self):
        """DIR-RULING-MS139-NO-RENAME-1218: a release manifest listing a 135 and a 139 MS row under one name."""
        k = self.f.stems.index("L-5D-PV_e_nuwro")
        self.f.roster_rows.append(dict(self.f.roster_rows[k], set="ms139", sha256=self.f.rows[k]["product_sha256"]))
        self.f.write()
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIsNone(rep)
        self.assertRegex(p.stderr, "twice in model spread|at two digests")
        # across classes (the same name, a 139 digest in another class): the R1 index refuses it
        self.f.roster_rows.pop()
        self.f.roster_rows[-1]["sha256"] = self.f.rows[k]["product_sha256"]
        self.f.write()
        self.refused("names L-5D-PV_e_nuwro.npz at two digests")

    def test_the_wrappers_release_products_refuses_one_name_at_two_digests(self):
        """The consumer-side half of the same ruling: ens_capture.release_products (ens_capture.py:1153-1154)."""
        k = self.f.stems.index("L-5D-PV_e_nuwro")
        self.f.roster_rows.append(dict(self.f.roster_rows[k], set="ms139", sha256="e" * 64))
        self.f.write()
        raw = self.f.roster.read_bytes()
        with mock.patch.object(cap, "RELEASE", self.f.roster), mock.patch.object(cap, "RELEASE_SHA", sha(raw)):
            with self.assertRaisesRegex(common.Refused, "at two digests"):
                cap.release_products()
        self.f.roster_rows.pop()
        self.f.write()
        with mock.patch.object(cap, "RELEASE", self.f.roster), \
                mock.patch.object(cap, "RELEASE_SHA", sha(self.f.roster.read_bytes())):
            self.assertIn("L-5D-PV_e_nuwro.npz", cap.release_products())

    def test_the_b_roster_is_accepted_on_release_stems(self):
        a = self.f.a(roster_139=str(self.f.roster139))
        with mock.patch.object(r, "TRACKED_REPO", self.f.repo):
            self.assertEqual(len(r.roster_139(a, self.f.roster.read_bytes())), 6)


class T7CompleteB(BaseB):
    def test_a_missing_member_is_incomplete(self):
        self.f.write(rows=self.f.rows[:2])
        p, rep = self.f.run(repeats=self.reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(rep["missing"], sorted({f"{s}.npz" for s in B_STEMS} - {row["member"] for row in self.f.rows[:2]}))
        self.assertFalse(rep["C-COMPLETE"]["pass"])

    def test_a_member_outside_the_roster_is_refused(self):
        extra = self.f.invocation("L-5D-PV_e_extra", 9, "main/ms139_extra")
        self.f.write(rows=self.f.rows + [extra])
        self.refused("are not 139 roster members of model spread")

    def test_a_manifest_row_with_a_reference_is_refused(self):
        rows = [dict(row) for row in self.f.rows]
        rows[0]["reference_sha256"] = "a" * 64
        self.f.write(rows=rows)
        self.refused("reference_sha256 is -")

    def test_a_b_row_with_a_column_is_refused(self):
        rows = [dict(row) for row in self.f.rows]
        rows[0].update(column="x/col.w.npz", column_sha256="a" * 64)
        self.f.write(rows=rows)
        self.refused("a (B) member has no column")

    def test_no_column_is_no_shared_digest(self):
        """Every (B) row's column is "-": the one-run check must not count that as three members sharing one."""
        rep = self.ok()
        self.assertEqual(rep["failed"], {})


class T8RepeatB(BaseB):
    def test_a_witness_failing_r3_covers_nothing(self):
        bad = self.f.witness("L-5D-PV_e_tune_v1", definition="135")
        reps = self.f.write_repeats([bad])
        p, rep = self.f.run(repeats=reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertTrue(rep["C-COMPLETE"]["pass"])
        self.assertFalse(rep["C-REPEAT"]["pass"])
        self.assertIn("L-5D-PV_e_tune_v1.npz@repeat/ms139_0", rep["C-REPEAT"]["failed"])
        self.assertIn("definition is '135'", rep["C-REPEAT"]["failed"]["L-5D-PV_e_tune_v1.npz@repeat/ms139_0"])
        self.assertEqual(rep["repeats"], [])

    def test_a_witness_on_the_members_node_fails(self):
        k = self.f.stems.index("L-5D-PV_e_gibuu")
        reps = self.f.write_repeats([self.f.witness("L-5D-PV_e_gibuu", node="nid00100")])
        p, rep = self.f.run(repeats=reps)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertFalse(rep["C-REPEAT"]["pass"])
        self.assertIn("the witness ran on the member's own node nid00100",
                      rep["C-REPEAT"]["failed"][f"L-5D-PV_e_gibuu.npz@repeat/ms139_{k}"])


def one_run(rows, report):
    """The 139 verifier's one-run block run alone: the members it fails."""
    import ast
    import textwrap
    src = Path(r.__file__).read_text()
    start = src.index("        # One run, one member (the release verifier's rule)")
    end = src.index("        repeat = c_repeat(root, a, kind, rows, report, cache, members)")
    code = textwrap.dedent(src[start:end])
    ast.parse(code)
    exec(code, {}, {"rows": rows, "report": report})
    return report["failed"]


if __name__ == "__main__":
    unittest.main()
