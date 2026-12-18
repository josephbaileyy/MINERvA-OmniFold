"""Tests of ensemble_copy_list.py and ensemble_copy.py on classes built by the class verifier's own fixture
(test_ensemble_class_verify.Fixture: publish_verdict and finish_run layouts), verified by the real verifier first.

    python3 -B test_ensemble_copy.py
"""
import contextlib
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
CV = HERE.parent / "class-verifier-20261209"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(CV))
import ensemble_copy as ec  # noqa: E402
import ensemble_copy_list as ecl  # noqa: E402
import ensemble_class_verify as v  # noqa: E402
import test_ensemble_class_verify as tcv  # noqa: E402

PROTECTED_SOURCE = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/d2s0e1-20261127/"
                    "production-config.ready.json")


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Base(unittest.TestCase):
    kind, klass, mode = "A", "laterals", "reproduction"

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="enscopy-")).resolve()
        (self.d / "stage").mkdir()
        self.f = tcv.Fixture(self.d / "stage", self.klass, 3, self.kind, mode=self.mode)
        self.protected = [str(self.d / ("protected-%02d" % i)) for i in range(36)]
        self.repeats = None

    def tearDown(self):
        shutil.rmtree(self.d)

    # the class verifier, then the list builder, in this process against the fixture's roster
    def roster(self):
        return mock.patch.multiple(v, ROSTER=self.f.roster, ROSTER_SHA=sha(self.f.roster.read_bytes()))

    def verify(self):
        report = self.f.d / "report.json"
        if report.exists():
            report.unlink()
        argv = ["--class", self.klass, "--manifest", str(self.f.manifest), "--expect-manifest-sha256",
                sha(self.f.manifest.read_bytes()), "--root", str(self.f.root), "--report", str(report)]
        if self.repeats is not None:
            argv += ["--repeats", str(self.repeats), "--expect-repeats-sha256", sha(self.repeats.read_bytes())]
        if self.kind == "B":            # DIR-RULING-RELEASE-B-GAP-1218: a (B) class's caller pins its input table
            table = self.f.write_inputs()
            argv += ["--input-table", str(table), "--expect-input-table-sha256", sha(table.read_bytes())]
        with self.roster(), mock.patch("sys.stdout", new_callable=_Buf):
            rc = v.main(argv)
        return rc, report

    def list_argv(self, report, out=None, **over):
        args = {"--class": self.klass, "--layout": "reruns", "--stage": str(self.f.d), "--root": str(self.f.root),
                "--manifest": str(self.f.manifest), "--expect-manifest-sha256": sha(self.f.manifest.read_bytes()),
                "--report": str(report), "--expect-report-sha256": sha(report.read_bytes()),
                "--out": str(out or self.d / "list.tsv")}
        if self.repeats is not None:
            args.update({"--repeats": str(self.repeats), "--expect-repeats-sha256": sha(self.repeats.read_bytes())})
        args.update(over)
        args.setdefault("--stage-root", os.path.dirname(args["--stage"]))
        if "--specs" not in over:
            args["--specs"] = str(self.write_list_specs(args))
        if "--expect-specs-sha256" not in over:              # the job passes the bound digest of the specs it read
            spec = Path(args["--specs"])
            args["--expect-specs-sha256"] = sha(spec.read_bytes()) if spec.is_file() else "0" * 64
        return [x for k, val in args.items() if val is not None for x in (k, val)]

    skip, pins = [], {}

    def good_specs(self, report):
        """A copy of the specs a default argv writes (a valid row), for a test of the builder's own argument checks."""
        argv = self.list_argv(report)
        good = self.d / "good-specs.json"
        shutil.copyfile(argv[argv.index("--specs") + 1], good)
        return str(good)

    def write_list_specs(self, args):
        """A copy-specs.json whose row for the class agrees with ``args`` (the job builds both from one row)."""
        row = {"layout": args["--layout"], "skip": list(self.skip), "context": dict(self.pins),
               "stage": args["--stage"], "root": args["--root"], "manifest": args["--manifest"],
               "manifest_sha256": args["--expect-manifest-sha256"], "report": args["--report"],
               "report_sha256": args["--expect-report-sha256"], "repeats": args.get("--repeats"),
               "repeats_sha256": args.get("--expect-repeats-sha256"), "dest_name": "x", "cap_bytes": 1 << 40,
               "hpss_dir": "/home/j/josephrb/e", "archive_name": "x",
               "tl": {"list": "00:30:00", "copy": "01:00:00", "hpss": "02:00:00"}}
        if args["--layout"] not in ("arrays-a", "latredump"):     # the PW layouts pin skips and context
            row["skip"], row["context"] = [], {}
        f = self.d / "specs.json"
        f.write_text(json.dumps({"schema": "ensemble-copy-specs/1", "classes": {ecl.slug(self.klass): row}}))
        return f

    def make_list(self, expect_rc=0, needle=None, **over):
        rc, report = self.verify()
        self.assertEqual(rc, 0, "the class verifier did not pass the fixture")
        out = self.d / "list.tsv"
        if out.exists():
            out.unlink()
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err, \
                mock.patch("sys.stdout", new_callable=_Buf):
            got = ecl.main(self.list_argv(report, **over), protected=self.protected)
        self.assertEqual(got, expect_rc, err.text)
        if needle:
            self.assertIn(needle, err.text)
        return out if got == 0 else None

    def rows(self, out):
        return ec.parse_list(out.read_bytes())

    # the copy
    def copy(self, out, expect_rc=0, needle=None, hook=None, dest_name="ens-copy-test", cap=None, list_sha=None,
             dest_parent=None, record_dir=None):
        if dest_parent is None:                                 # the usual parent exists; a given one is left as is
            dest_parent = self.d / "cfs"
            dest_parent.mkdir(exist_ok=True)
        argv = ["--stage", str(self.f.d), "--list", str(out), "--expect-list-sha256", list_sha or sha(out.read_bytes()),
                "--dest-parent", str(dest_parent), "--dest-name", dest_name,
                "--cap-bytes", str(cap if cap is not None else 1 << 40)]
        if record_dir is not None:
            argv += ["--record-dir", str(record_dir)]
        with mock.patch("sys.stdout", new_callable=_Buf) as so:
            rc = ec.main(argv, protected=self.protected, hook=hook)
        last = so.text.strip().split("\n")[-1]
        self.assertEqual(rc, expect_rc, so.text)
        if needle:
            self.assertIn(needle, last)
        return dest_parent / dest_name, so.text


class _Buf:
    def __init__(self):
        self.text = ""

    def write(self, s):
        self.text += s

    def flush(self):
        pass


class Protected(unittest.TestCase):
    def test_the_embedded_list_is_the_committed_36(self):
        doc = json.loads((REPO / PROTECTED_SOURCE).read_text())
        self.assertEqual(ec.protected_paths(), doc["cov2d_protected_paths"])
        self.assertEqual(sha(ec.PROTECTED.encode()), ec.PROTECTED_SHA256)

    def test_an_altered_list_is_refused(self):
        with self.assertRaisesRegex(ec.Stop, "differs from its pinned sha256"):
            ec.protected_paths(ec.PROTECTED + "/x\n")
        text = ec.PROTECTED.rstrip("\n").rsplit("\n", 1)[0] + "\n"          # the last path dropped
        with self.assertRaisesRegex(ec.Stop, "36 distinct"):
            ec.protected_paths(text, sha(text.encode()))
        text = ec.PROTECTED + ec.PROTECTED.split("\n")[1] + "\n"           # 37 lines, one repeated
        with self.assertRaisesRegex(ec.Stop, "36 distinct"):
            ec.protected_paths(text, sha(text.encode()))

    def test_relations(self):
        self.assertEqual(ec.relation("/a/b", "/a/b"), "EQUAL")
        self.assertEqual(ec.relation("/a/b/c", "/a/b"), "UNDER")
        self.assertEqual(ec.relation("/a", "/a/b"), "ABOVE")
        self.assertIsNone(ec.relation("/a/bc", "/a/b"))
        self.assertIsNone(ec.relation("/a/b", "/a/bc"))


class List(Base):
    def test_an_a_class_lists_every_evidence_file_and_the_receipts(self):
        out = self.make_list()
        rows = self.rows(out)
        kinds = [r[0] for r in rows]
        self.assertEqual((kinds.count("evidence"), kinds.count("receipt"), kinds.count("rejected")), (18, 2, 0))
        for kind, rel, size, digest in rows:              # every digest and size is the file's own
            raw = (self.f.d / rel).read_bytes()
            self.assertEqual((sha(raw), len(raw)), (digest, size), rel)
        names = {r[1].rsplit("/", 1)[-1] for r in rows if r[1].startswith("root/lat_E1_b-_j-/")}
        self.assertEqual(names, {"ensemble_data.done", "SHA256SUMS", "run.json", "lat_E1_b-_j-.npz",
                                 "lat_E1_b-_j-.union.npz", "lat_E1_b-_j-.w.npz"})

    def test_an_extra_or_special_file_in_the_class_root_refuses(self):
        (self.f.root / "lat_E1_b-_j-" / "stray.log").write_text("x")
        self.make_list(2, "stray.log is neither evidence nor under a rejected attempt")
        (self.f.root / "lat_E1_b-_j-" / "stray.log").unlink()
        os.symlink(self.f.root / "lat_E0_b-_j-" / "run.json", self.f.root / "lat_E1_b-_j-" / "link.json")
        self.make_list(2, "is neither a directory nor a regular file")
        (self.f.root / "lat_E1_b-_j-" / "link.json").unlink()
        os.mkfifo(str(self.f.root / "fifo"))
        self.make_list(2, "fifo is neither a directory nor a regular file")

    def test_an_evidence_file_missing_from_the_class_root_refuses(self):
        """The list builder runs after the verifier; a file removed in between is a missing evidence file."""
        rc, report = self.verify()
        (self.f.root / "lat_E1_b-_j-" / "SHA256SUMS").unlink()
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err:
            self.assertEqual(ecl.main(self.list_argv(report), protected=self.protected), 2)
        self.assertIn("SHA256SUMS", err.text)

    def test_an_existing_out_is_never_overwritten(self):
        rc, report = self.verify()
        out = self.d / "list.tsv"
        out.write_text("old\n")
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err:
            self.assertEqual(ecl.main(self.list_argv(report), protected=self.protected), 2)
        self.assertIn("%s exists" % out, err.text)
        self.assertEqual(out.read_text(), "old\n")

    def test_rejected_attempts_are_listed_without_a_digest(self):
        stop = self.f.root / "retry" / "lat_E1_a1"
        stop.mkdir(parents=True)
        (stop / "STOP.json").write_text(json.dumps({"error": "C-BIND"}))
        (stop / "sub").mkdir()
        (stop / "sub" / "partial.npz").write_bytes(b"x" * 7)
        rows = [dict(r) for r in self.f.rows]
        rows[1]["rejected_attempts"] = "retry/lat_E1_a1"
        self.f.write(rows=rows)
        got = [r for r in self.rows(self.make_list()) if r[0] == "rejected"]
        self.assertEqual(got, [("rejected", "root/retry/lat_E1_a1/STOP.json", len((stop / "STOP.json").read_bytes()), "-"),
                               ("rejected", "root/retry/lat_E1_a1/sub/partial.npz", 7, "-")])

    def test_the_report_must_be_this_classs_pass(self):
        rc, report = self.verify()
        cases = [
            (lambda r: r["C-COMPLETE"].update({"pass": False}), "not a C-COMPLETE and C-REPEAT PASS"),
            (lambda r: r["C-REPEAT"].update({"pass": False}), "not a C-COMPLETE and C-REPEAT PASS"),
            (lambda r: r.update({"failed": {"x": "y"}}), "nothing failed or missing"),
            (lambda r: r["manifest"].update({"sha256": "0" * 64}), "not this manifest's"),
            (lambda r: r["roster"].update({"sha256": "0" * 64}), "not on the frozen roster"),
            (lambda r: r.update({"class": "universes"}), "the report's class"),
            (lambda r: r["members"].pop("lat_E0_b-_j-.npz"), "verified members are not the manifest's"),
            (lambda r: r["members"]["lat_E0_b-_j-.npz"].update({"attempt": "x"}), "attempt is not the manifest's"),
            (lambda r: r["C-REPEAT"].update({"repeats": {"sha256": "1" * 64}}), "repeats table is"),
            (lambda r: r["C-REPEAT"].update({"witnesses": [{"member": "m", "attempt": "a"}]}), "witnesses are not"),
        ]
        base = json.loads(report.read_text())
        for edit, needle in cases:
            with self.subTest(needle=needle):
                doc = json.loads(json.dumps(base))
                edit(doc)
                bad = self.f.d / "bad-report.json"
                bad.write_text(json.dumps(doc))
                with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err:
                    self.assertEqual(ecl.main(self.list_argv(bad), protected=self.protected), 2)
                self.assertIn(needle, err.text)
                bad.unlink()
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err:
            self.assertEqual(ecl.main(self.list_argv(report, **{"--expect-report-sha256": "0" * 64}),
                                      protected=self.protected), 2)
        self.assertIn("the report", err.text)

    def test_the_fence_refuses_protected_and_tape_paths(self):
        self.protected[5] = str(self.f.root / "lat_E1_b-_j-")       # a protected directory inside the class root
        self.make_list(2, "--stage %s is ABOVE protected" % self.f.d)
        self.protected[5] = str(self.f.root / "lat_E1_b-_j-" / "run.json")
        self.make_list(2, "--stage %s is ABOVE protected" % self.f.d)
        self.protected[5] = str(self.f.d)                           # the stage under a protected path
        self.make_list(2, "--stage %s is EQUAL protected" % self.f.d)
        self.protected[5] = str(self.d / "protected-05")
        (self.f.root / ".tape").mkdir()
        (self.f.root / ".tape" / "x").write_text("x")
        self.make_list(2, "has a .tape component")

    def test_a_protected_path_reached_through_a_symlink_refuses(self):
        """The realpath leg: a receipt whose path is clean but whose realpath is protected."""
        target = self.d / "protected-07"
        target.mkdir()
        shutil.copy(self.f.manifest, target / "manifest.tsv")
        os.symlink(target, self.f.d / "via")
        rc, report = self.verify()
        argv = self.list_argv(report, **{"--manifest": str(self.f.d / "via" / "manifest.tsv")})
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err:
            self.assertEqual(ecl.main(argv, protected=self.protected), 2)
        self.assertIn("is UNDER protected %s" % target, err.text)

    def test_a_linked_root_refuses_before_the_census_enters_it(self):
        rc, report = self.verify()
        real = self.f.root.parent / (self.f.root.name + "-real")
        os.rename(self.f.root, real)
        os.symlink(str(real), self.f.root)
        listed = []
        real_listdir = os.listdir

        def listdir(p):
            listed.append(str(p))
            return real_listdir(p)
        try:
            with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err, \
                    mock.patch.object(ecl.os, "listdir", listdir):
                self.assertEqual(ecl.main(self.list_argv(report), protected=self.protected), 2)
            self.assertIn("is not a directory, or is a symlink (--root)", err.text)
        finally:
            os.unlink(self.f.root)
            os.rename(real, self.f.root)
        self.assertFalse([p for p in listed if p.startswith(str(self.f.root))])

    def test_receipts_and_root_must_lie_under_the_stage(self):
        rc, report = self.verify()
        outside = self.d / "report.json"
        shutil.copy(report, outside)
        good = self.good_specs(report)                      # the row is valid; the builder's own check refuses
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err:
            self.assertEqual(ecl.main(self.list_argv(outside, **{"--specs": good}), protected=self.protected), 2)
        self.assertIn("is not under --stage", err.text)
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err:
            self.assertEqual(ecl.main(self.list_argv(report, **{"--root": str(self.d)}), protected=self.protected), 2)
        self.assertIn("--root %s is not under --stage" % self.d, err.text)

    def test_the_list_is_exclusive(self):
        out = self.make_list()
        rc, report = self.verify()
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err:
            self.assertEqual(ecl.main(self.list_argv(report, out=out), protected=self.protected), 2)
        self.assertIn("exists", err.text)


class ListB(Base):
    kind, klass, mode = "B", "model spread", "reference-free"

    def test_one_invocation_of_several_members_is_listed_once(self):
        self.f.add_b_members(["batch_s1.npz", "batch_s2.npz"], 10, task="task-7")
        self.f.write()
        w = self.f.add_b_members(["lat_E1_b-_j-.npz"], 1, node="nid00200", task="repeat-1", job="2000",
                                 register=False)[0]
        self.repeats = self.f.write_repeats([w])
        rows = self.rows(self.make_list())
        task7 = sorted(r[1].rsplit("/", 1)[-1] for r in rows if r[1].startswith("root/task-7/"))
        self.assertEqual(task7, ["RUN-pvl_unfold-task-7.SHA256SUMS", "RUN-pvl_unfold-task-7.done",
                                 "RUN-pvl_unfold-task-7.json", "batch_s1.npz", "batch_s1.union.npz", "batch_s2.npz",
                                 "batch_s2.union.npz"])
        self.assertTrue(any(r[1].startswith("root/repeat-1/") for r in rows))    # the witness is copied too
        self.assertEqual([r[1] for r in rows if r[0] == "receipt"], ["manifest.tsv", "repeats.tsv", "report.json"])

    def test_without_its_witnesses_a_reference_free_class_has_no_pass_to_copy(self):
        rc, report = self.verify()
        self.assertEqual(rc, 3)


class ListFormat(unittest.TestCase):
    def good(self):
        return [("evidence", "a/b.npz", 3, "a" * 64), ("receipt", "m.tsv", 1, "b" * 64), ("rejected", "r/x", 0, "-")]

    def test_the_writer_and_the_reader_agree(self):
        self.assertEqual(ec.parse_list(ec.list_text(self.good()).encode()), sorted(self.good(), key=lambda r: r[1]))

    def test_malformed_lists_are_refused(self):
        text = ec.list_text(self.good())
        cases = [
            (text.replace("evidence", "other"), "kind"),
            (text.replace("a" * 64, "-"), "'-' only for a rejected"),
            (text.replace("\t3\t", "\t03\t"), "size"),
            (text.replace("a/b.npz", "a/../b.npz"), "'..'"),
            (text.replace("a/b.npz", "a/.tape/b.npz"), ".tape"),
            (text.replace("a/b.npz", "/a/b.npz"), "not a plain relative path"),
            (text[:-1], "LF"),
            (text.replace("# ensemble-copy-list/1", "# ensemble-copy-list/2"), "first lines"),
            ("\n".join(text.split("\n")[:2] + list(reversed(text.split("\n")[2:-1]))) + "\n", "sorted"),
            (text + text.split("\n")[2] + "\n", "sorted by path, or a path is listed twice"),
        ]
        for bad, needle in cases:
            with self.subTest(needle=needle):
                with self.assertRaises(ec.Stop) as cm:
                    ec.parse_list(bad.encode())
                self.assertIn(needle, cm.exception.msg)


class Copy(Base):
    def test_a_class_is_copied_and_verified(self):
        out = self.make_list()
        dest, log = self.copy(out, needle="ENS-COPY DONE files=20")
        rows = self.rows(out)
        sums = (dest / "COPY.SHA256SUMS").read_text()
        self.assertEqual(sums, "".join("%s  %s\n" % (sha((self.f.d / r[1]).read_bytes()), r[1])
                                       for r in sorted(rows, key=lambda r: r[1])))
        for r in rows:
            self.assertEqual((dest / r[1]).read_bytes(), (self.f.d / r[1]).read_bytes())
        rec = json.loads((dest / "COPY-RECORD.json").read_text())
        self.assertEqual((rec["schema"], rec["files"], rec["list_sha256"], rec["sums_sha256"]),
                         (ec.RECORD_SCHEMA, 20, sha(out.read_bytes()), sha(sums.encode())))
        self.assertEqual(sorted(p.name for p in dest.rglob("*") if ".partial." in p.name), [])

    def test_refusals_before_anything_is_written(self):
        out = self.make_list()
        (self.d / "cfs" / "taken").mkdir(parents=True)
        self.copy(out, 9, "exists (the copy goes to a NEW directory)", dest_name="taken")
        self.copy(out, 9, "LIST:", list_sha="0" * 64)
        self.copy(out, 9, "CAP: the list holds", cap=10)
        self.copy(out, 9, "is not one name", dest_name="a/b")
        self.copy(out, 9, "'..' component", dest_name="..")
        self.assertEqual(sorted(p.name for p in (self.d / "cfs").iterdir()), ["taken"])

    def test_pass_1_refuses_a_changed_or_linked_source(self):
        out = self.make_list()
        run = self.f.root / "lat_E1_b-_j-" / "run.json"
        raw = run.read_bytes()
        run.write_bytes(raw + b" ")
        self.copy(out, 9, "size %d" % len(raw))
        run.write_bytes(raw)
        moved = self.f.root / "lat_E1_b-_j-" / "run.moved"
        run.rename(moved)
        os.symlink(moved, run)
        self.copy(out, 9, "expected a regular file")
        run.unlink()
        moved.rename(run)
        d = self.f.root / "lat_E1_b-_j-"
        d.rename(self.f.root / "real")
        os.symlink(self.f.root / "real", d)
        self.copy(out, 9, "is not a directory, or is a symlink")
        self.assertFalse((self.d / "cfs" / "ens-copy-test").exists())

    def test_a_source_hard_link_is_refused(self):
        out = self.make_list()
        os.link(self.f.root / "lat_E1_b-_j-" / "run.json", self.d / "elsewhere.json")
        self.copy(out, 9, "nlink 2")

    def test_the_fence_refuses_before_pass_1(self):
        out = self.make_list()
        self.protected[3] = str(self.f.root / "lat_E2_b-_j-")
        self.copy(out, 9, "--stage %s is ABOVE protected %s" % (self.f.d, self.protected[3]))
        self.protected[3] = str(self.d / "cfs")
        self.copy(out, 9, "--dest-parent %s is EQUAL protected" % (self.d / "cfs"))
        self.assertFalse((self.d / "cfs" / "ens-copy-test").exists())

    def test_a_digest_that_is_not_the_lists_fails_after_writing(self):
        out = self.make_list()
        run = self.f.root / "lat_E1_b-_j-" / "run.json"
        raw = run.read_bytes()
        run.write_bytes(raw[:-2] + b"\n\n" if raw[-2:] != b"\n\n" else raw[:-2] + b" \n")   # same size, other bytes
        dest, _ = self.copy(out, 1, "not the list's")
        self.assertFalse((dest / "root/lat_E1_b-_j-/run.json").exists())

    def alarmed(self, fn):
        """fn() under a 20 s alarm: a blocked open or an endless read fails the test instead of hanging it."""
        def alarm(*_):
            raise TimeoutError("blocked")
        old = signal.signal(signal.SIGALRM, alarm)
        signal.alarm(20)
        try:
            return fn()
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)

    def test_a_fifo_swapped_in_before_the_open_fails_without_blocking(self):           # read 1 (files) M2
        out = self.make_list()

        def hook(step, path):
            if step == "before-open" and path.endswith("lat_E1_b-_j-/run.json"):
                os.unlink(path)
                os.mkfifo(path)
        self.alarmed(lambda: self.copy(out, 1, "changed between pass 1 and the open", hook=hook))

    def test_a_growing_source_stops_before_its_listed_size_is_passed(self):           # read 1 (files) M2
        out = self.make_list()
        rows = {r[1]: r[2] for r in self.rows(out)}
        target = next(r for r in sorted(rows) if r.endswith("lat_E1_b-_j-/run.json"))
        ino = os.lstat(self.f.d / target).st_ino
        real_read, extra = os.read, [1 << 20]

        def read(fd, n):                  # the source keeps growing: 1 MiB more after its listed end
            b = real_read(fd, n)
            if not b and extra[0] > 0 and os.fstat(fd).st_ino == ino:
                k = min(n, extra[0])
                extra[0] -= k
                return b"x" * k
            return b
        with mock.patch.object(ec.os, "read", read):
            dest, _ = self.alarmed(lambda: self.copy(out, 1, "grew past the list's %d bytes" % rows[target]))
        self.assertLess(extra[0], 1 << 20)            # the source really grew under the copy (closure read 2)
        mine = [p for p in dest.rglob("*.partial.*") if str(p.relative_to(dest)).split(".partial.")[0] == target]
        self.assertEqual(len(mine), 1, "the target's own partial is inspected, not whatever partials exist")
        self.assertLessEqual(mine[0].stat().st_size, rows[target])
        self.assertFalse((dest / target).exists())   # nothing past its size was published under its name
        for p in dest.rglob("*.partial.*"):
            rel = str(p.relative_to(dest)).split(".partial.")[0]
            self.assertLessEqual(p.stat().st_size, rows[rel], rel)

    def test_a_source_changed_mid_copy_fails(self):
        out = self.make_list()

        def hook(step, path):
            if step == "after-copy" and path.endswith("lat_E1_b-_j-/run.json"):
                os.utime(path, ns=(0, 0))
        self.copy(out, 1, "changed during the read", hook=hook)

        def hook2(step, path):
            if step == "before-open" and path.endswith("lat_E2_b-_j-/run.json"):
                os.utime(path, ns=(0, 0))
        self.copy(out, 1, "changed between pass 1 and the open", hook=hook2, dest_name="second")

    def test_an_earlier_source_changed_after_its_copy_fails_at_the_last_lstat(self):
        out = self.make_list()
        first = self.f.root / "lat_E0_b-_j-" / "run.json"

        def hook(step, path):
            if step == "after-copy" and path.endswith("lat_E2_b-_j-/run.json"):
                os.utime(first, ns=(0, 0))
        self.copy(out, 1, "root/lat_E0_b-_j-/run.json changed after the copy", hook=hook)

    def test_a_source_swapped_for_a_link_before_the_open_is_not_followed(self):
        """O_NOFOLLOW: the open itself fails (ELOOP), so a link is never read; a stop after a write is rc 1."""
        out = self.make_list()
        twin = self.d / "twin.json"

        def hook(step, path):
            if step == "before-open" and path.endswith("lat_E1_b-_j-/run.json"):
                shutil.copyfile(path, twin)
                os.unlink(path)
                os.symlink(twin, path)
        dest, log = self.copy(out, 1, "OSError", hook=hook)
        self.assertIn("Too many levels of symbolic links", log.strip().split("\n")[-1])

    # CFS-copy read 1, BLOCKER 2 (s7.3, the dirfd rewrite): a DIRECTORY replaced between pass 1 and its use
    def test_b2_a_source_directory_swapped_for_a_link_is_not_followed(self):
        """The source's parent renamed away and a symlink to it put in its place: same file, same key, so only the
        no-follow directory walk refuses it (a full-path open followed the link and copied)."""
        out = self.make_list()

        def hook(step, path):
            if step == "before-open" and path.endswith("lat_E1_b-_j-/run.json"):
                d = os.path.dirname(path)
                os.rename(d, d + ".real")
                os.symlink(d + ".real", d)
        self.copy(out, 1, "a directory replaced after pass 1 refuses; root/lat_E1_b-_j-/run.json", hook=hook)

    R = "root/lat_E1_b-_j-/run.json"

    def on_open_dirs(self, what, act, nth=1, before=False):
        """mock.patch of the copy's open_dirs: on the ``nth`` call for ``what``, run ``act`` after (or ``before``) the
        real call. A swap made right after the directory's descriptor exists is seen only by a full-path call."""
        real, n = ec.open_dirs, [0]

        def wrapped(base, parts, w, keys=None):
            hit = False
            if w == what:
                n[0] += 1
                hit = n[0] == nth
            if hit and before:
                act()
            fd = real(base, parts, w, keys)
            if hit and not before:
                act()
            return fd
        return mock.patch.object(ec, "open_dirs", wrapped)

    def swap_for_link(self, d, body=b"planted\n"):
        """``d`` renamed to d.real and a symlink to a planted directory (same entries, other bytes) put in its place."""
        other = Path(str(d) + ".other")
        other.mkdir()
        for f in os.listdir(str(d)):
            (other / f).write_bytes(body)
        os.rename(d, str(d) + ".real")
        os.symlink(other, d)

    def test_b2_the_source_leaf_is_opened_through_its_directory(self):
        """The source's directory swapped for a link right after its descriptor is opened: the open goes through the
        descriptor (the pass-1 file), and the last lstat's fresh walk refuses. A full-path open would follow the link
        and refuse at the key instead."""
        out = self.make_list()
        d = self.f.d / os.path.dirname(self.R)
        with self.on_open_dirs(self.R, lambda: self.swap_for_link(d)):      # the directory's next walk refuses
            self.copy(out, 1, "(a directory replaced after pass 1 refuses; root/lat_E1_b-_j-/")

    def test_b2_the_after_read_stat_goes_through_the_directory(self):
        out = self.make_list()
        d = self.f.d / os.path.dirname(self.R)

        def hook(step, path):
            if step == "after-copy" and path.endswith(self.R):
                self.swap_for_link(d)
        self.copy(out, 1, "(a directory replaced after pass 1 refuses; root/lat_E1_b-_j-/", hook=hook)

    def test_b2_the_last_lstat_goes_through_the_directory(self):
        """The swap right after the last lstat's walk reached the directory: the stat goes through the descriptor (the
        pass-1 file) and the copy completes. A full-path lstat would see the planted file and refuse."""
        out = self.make_list()
        d = self.f.d / os.path.dirname(self.R)
        with self.on_open_dirs(self.R, lambda: self.swap_for_link(d), nth=2):
            dest, _ = self.copy(out, 0)
        self.assertTrue((dest / "COPY.SHA256SUMS").exists())

    def test_b2_the_list_is_read_through_its_directory(self):
        out = self.make_list()
        ld = self.d / "listdir"
        ld.mkdir()
        shutil.copy(out, ld / "list.tsv")
        with self.on_open_dirs("--list", lambda: self.swap_for_link(ld)):
            self.copy(ld / "list.tsv", 0)

    def test_b2_the_destination_parent_is_opened_with_its_key(self):
        out = self.make_list()
        cfs = self.d / "cfs"
        cfs.mkdir()

        def replace():
            os.rename(cfs, str(cfs) + ".old")
            cfs.mkdir()
        with self.on_open_dirs("--dest-parent", replace, before=True):
            self.copy(out, 9, "changed between pass 1 and the open (--dest-parent)")
        self.assertEqual(list(cfs.iterdir()), [])

    def test_b1_a_link_swapped_in_after_a_mkdir_is_never_opened(self):
        """A destination directory this run made swapped for a symlink to an empty directory of ours before its open:
        O_NOFOLLOW refuses (an empty target would pass the ours/empty/nlink-2 check), nothing lands in the target."""
        out = self.make_list()
        real = os.mkdir
        outside = self.d / "outside"
        outside.mkdir()

        def mkdir(path, mode=0o777, *, dir_fd=None):
            real(path, mode, dir_fd=dir_fd)
            if dir_fd is not None and path == "lat_E1_b-_j-":
                os.rename(path, "gone", src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
                os.symlink(outside, path, dir_fd=dir_fd)
        with mock.patch.object(ec.os, "mkdir", mkdir):
            self.copy(out, 1)
        self.assertEqual(list(outside.iterdir()), [])

    def test_b2_a_source_directory_replaced_by_another_directory_fails_at_the_directory(self):
        out = self.make_list()

        def hook(step, path):
            if step == "before-open" and path.endswith("lat_E1_b-_j-/run.json"):
                d = os.path.dirname(path)
                os.rename(d, d + ".old")
                os.mkdir(d)
                shutil.copy2(d + ".old/run.json", path)
        self.copy(out, 1, "lat_E1_b-_j- changed between pass 1 and the open", hook=hook)

    def test_b2_a_destination_directory_swapped_for_a_link_is_never_written_through(self):
        """This run's new destination directory renamed away and a symlink to elsewhere put in its place before the
        partial is created: nothing lands in the link's target (a full-path create followed it), and the run fails
        at the destination check."""
        out = self.make_list()
        outside = self.d / "outside"
        outside.mkdir()

        def hook(step, path):
            if step == "before-open" and path.endswith("lat_E1_b-_j-/run.json"):
                d = self.d / "cfs" / "ens-copy-test" / Path(path).relative_to(self.f.d).parent
                os.rename(d, str(d) + ".moved")
                os.symlink(outside, d)
        self.copy(out, 1, "(a directory replaced after pass 1 refuses; the destination)", hook=hook)
        self.assertEqual(list(outside.iterdir()), [])

    def test_b2_an_absent_dest_parent_is_made_by_the_copy_through_its_parent(self):
        """The job no longer mkdirs DEST_PARENT: the copy makes it (one mkdir) relative to its parent's descriptor."""
        out = self.make_list()
        dest, _ = self.copy(out, dest_parent=self.d / "cfs-new")
        self.assertTrue((dest / "COPY.SHA256SUMS").exists())

    def test_b2_an_absent_dest_parent_needs_its_parent(self):
        out = self.make_list()
        self.copy(out, 9, "(--dest-parent's parent)", dest_parent=self.d / "absent" / "cfs")
        self.assertFalse((self.d / "absent").exists())         # never -p

    def test_b2_the_dest_parents_parent_swapped_for_a_link_is_never_written_through(self):
        """DEST_PARENT's parent renamed away and a symlink to elsewhere put in its place after it was opened: the mkdir
        goes through the held descriptor (a full-path mkdir would follow the link), and the run fails at the lstat."""
        out = self.make_list()
        (self.d / "cfsroot").mkdir()
        outside = self.d / "outside"
        outside.mkdir()

        def hook(step, path):
            if step == "before-dest-parent":
                os.rename(self.d / "cfsroot", self.d / "cfsroot.moved")
                os.symlink(outside, self.d / "cfsroot")
        self.copy(out, 1, "cfsroot is not a directory, or is a symlink (--dest-parent)", hook=hook,
                  dest_parent=self.d / "cfsroot" / "cfs")
        self.assertEqual(list(outside.iterdir()), [])
        self.assertTrue((self.d / "cfsroot.moved" / "cfs").is_dir())

    def test_b4_a_list_one_byte_off_its_sha256_refuses_before_anything_is_written(self):
        """The job no longer pre-hashes the list (s7.3 read 1, BLOCKER 4): ensemble_copy.py's --expect-list-sha256 is
        the only check, so it must fail closed on a one-byte change."""
        out = self.make_list()
        good = sha(out.read_bytes())
        raw = bytearray(out.read_bytes())
        raw[-2] ^= 1
        out.write_bytes(bytes(raw))
        self.copy(out, 9, "LIST: ", list_sha=good)
        self.assertEqual(list((self.d / "cfs").iterdir()), [])

    def test_b2_a_list_directory_replaced_before_the_read_refuses(self):
        """The list's directory replaced (another directory, an identical list inside) between its lstat and the read:
        the read goes through the lstat'd directory's key and refuses (BLOCKER 2: the --list ancestry is keyed)."""
        out = self.make_list()
        ld = self.d / "listdir"
        ld.mkdir()
        lst = ld / "list.tsv"
        shutil.copy(out, lst)

        def hook(step, path):
            if step == "before-list-read":
                os.rename(ld, str(ld) + ".moved")
                ld.mkdir()
                shutil.copy(str(ld) + ".moved/list.tsv", lst)
        self.copy(lst, 9, "changed between pass 1 and the open (--list)", hook=hook)

    def test_b2_a_shared_directory_changed_during_pass_1_refuses(self):
        keys = {}
        d = self.d / "shared"
        d.mkdir()
        ec.lstat_dirs(str(d), (), "first", keys)
        os.rename(d, str(d) + ".moved")
        d.mkdir()
        with self.assertRaises(ec.Stop) as cm:
            ec.lstat_dirs(str(d), (), "second", keys)
        self.assertIn("changed while pass 1 ran (second)", cm.exception.msg)

    def test_b2_a_made_dest_parent_replaced_after_it_was_made_refuses(self):
        """DEST_PARENT made by this run, then replaced by another (empty) directory: its key was bound from the
        descriptor that made it, so the later lstat refuses (BLOCKER 2) instead of adopting the replacement."""
        out = self.make_list()
        dp = self.d / "cfs-new"

        def hook(step, path):
            if step == "after-dest-parent":
                os.rename(dp, str(dp) + ".moved")
                dp.mkdir()
        self.copy(out, 1, "changed while pass 1 ran (--dest-parent)", hook=hook, dest_parent=dp)
        self.assertEqual(list(dp.iterdir()), [])

    def test_b1_a_non_empty_directory_swapped_in_after_the_mkdir_refuses(self):
        """POSIX has no mkdir that returns a descriptor: a directory swapped in between this run's mkdir and its open
        must be ours, empty and nlink 2, else the run refuses (s7.3 read 1, BLOCKER 1)."""
        out = self.make_list()
        real = os.mkdir
        planted = self.d / "planted"

        def mkdir(path, mode=0o777, *, dir_fd=None):
            real(path, mode, dir_fd=dir_fd)
            if dir_fd is not None and path == "ens-copy-test":
                os.rename(path, "gone", src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
                real(planted)
                (planted / "old.txt").write_text("x")
                os.rename(planted, path, dst_dir_fd=dir_fd)
        with mock.patch.object(ec.os, "mkdir", mkdir):
            self.copy(out, 1, "the directory this run made was replaced before it was opened")
        self.assertEqual(os.listdir(self.d / "cfs" / "ens-copy-test"), ["old.txt"])

    def test_b4_the_records_are_also_written_into_the_record_dir(self):
        out = self.make_list()
        rd = self.d / "pw"
        rd.mkdir()
        dest, _ = self.copy(out, record_dir=rd)
        for x in ("COPY.SHA256SUMS", "COPY-RECORD.json"):
            self.assertEqual((rd / x).read_bytes(), (dest / x).read_bytes())

    def test_b4_an_existing_record_in_the_record_dir_refuses_before_anything_is_written(self):
        out = self.make_list()
        rd = self.d / "pw"
        rd.mkdir()
        (rd / "COPY-RECORD.json").write_text("planted\n")
        self.copy(out, 9, "RECORD: ", record_dir=rd)
        self.assertEqual(list((self.d / "cfs").iterdir()), [])
        self.assertEqual((rd / "COPY-RECORD.json").read_text(), "planted\n")

    def test_b4_a_record_dir_swapped_for_a_link_is_never_written_through(self):
        out = self.make_list()
        rd, outside = self.d / "pw", self.d / "outside"
        rd.mkdir()
        outside.mkdir()

        def hook(step, path):
            if step == "before-records":
                os.rename(rd, str(rd) + ".moved")
                os.symlink(outside, rd)
        self.copy(out, 1, "(a directory replaced after pass 1 refuses; --record-dir)", hook=hook, record_dir=rd)
        self.assertEqual(list(outside.iterdir()), [])

    def test_b2_a_destination_directory_replaced_by_another_directory_fails(self):
        out = self.make_list()

        def hook(step, path):
            if step == "before-open" and path.endswith("lat_E1_b-_j-/run.json"):
                d = self.d / "cfs" / "ens-copy-test" / Path(path).relative_to(self.f.d).parent
                os.rename(d, str(d) + ".moved")
                os.mkdir(d)
        dest, _ = self.copy(out, 1, "changed between pass 1 and the open (the destination)", hook=hook)
        self.assertFalse((dest / Path("root/lat_E1_b-_j-/run.json")).exists())

    def test_b2_a_source_directory_swapped_for_a_link_after_its_copy_fails_at_the_last_lstat(self):
        out = self.make_list()
        first = self.f.root / "lat_E0_b-_j-"

        def hook(step, path):
            if step == "after-copy" and path.endswith("lat_E2_b-_j-/run.json"):
                os.rename(first, str(first) + ".real")
                os.symlink(str(first) + ".real", first)
        self.copy(out, 1, "a directory replaced after pass 1 refuses; root/lat_E0_b-_j-/", hook=hook)

    def test_b2_the_partial_is_verified_published_and_removed_through_its_directory(self):
        """The destination directory swapped, before the verify, for a link to a directory holding an altered
        partial: the verify, link and unlink act on the directory this run made (the copy is good), and the run
        fails only at the destination check; nothing reads, links or removes through the link."""
        out = self.make_list()
        outside = self.d / "outside"

        def hook(step, path):
            if step == "before-verify" and "lat_E1_b-_j-/run.json.partial." in path:
                d = Path(path).parent
                os.rename(d, str(d) + ".moved")
                outside.mkdir()
                (outside / Path(path).name).write_bytes(b"altered")
                os.symlink(outside, d)
        self.copy(out, 1, "(a directory replaced after pass 1 refuses; the destination)", hook=hook)
        self.assertEqual([p.read_bytes() for p in outside.iterdir()], [b"altered"])   # untouched: one file, as planted

    def test_b2_the_list_is_read_through_its_directory_without_following(self):
        linked = self.d / "linked-dir"
        real = self.d / "real-dir"
        real.mkdir()
        (real / "list.tsv").write_text("x")
        os.symlink(real, linked)
        with self.assertRaises(ec.Stop) as cm:
            ec.read_regular(str(linked / "list.tsv"), "--list")
        self.assertIn("a directory replaced after pass 1 refuses", cm.exception.msg)
        self.assertEqual(ec.read_regular(str(real / "list.tsv"), "--list"), b"x")

    def test_an_os_error_after_a_write_is_rc_1(self):
        out = self.make_list()

        def hook(step, path):
            if step == "after-copy":
                raise PermissionError(13, "denied by the test", path)
        self.copy(out, 1, "PermissionError", hook=hook)

    def test_a_cfs_copy_that_re_reads_otherwise_fails_before_its_final_name(self):
        out = self.make_list()

        def hook(step, path):
            if step == "before-verify" and "run.json.partial." in path:
                with open(path, "r+b") as fh:
                    fh.write(b"X")
        dest, _ = self.copy(out, 1, "the CFS copy re-reads as", hook=hook)
        self.assertFalse(any(p.name == "run.json" for p in dest.rglob("run.json")))

    def test_a_final_name_taken_meanwhile_fails(self):
        out = self.make_list()

        def hook(step, path):
            if step == "before-verify" and "run.json.partial." in path:
                Path(path.split(".partial.")[0]).write_text("other")
        self.copy(out, 1, "exists: another instance wrote it", hook=hook)

    def test_rejected_files_are_copied_and_hashed(self):
        stop = self.f.root / "retry" / "a1"
        stop.mkdir(parents=True)
        (stop / "STOP.json").write_text("{}")
        rows = [dict(r) for r in self.f.rows]
        rows[1]["rejected_attempts"] = "retry/a1"
        self.f.write(rows=rows)
        out = self.make_list()
        dest, _ = self.copy(out)
        self.assertIn("%s  root/retry/a1/STOP.json\n" % sha(b"{}"), (dest / "COPY.SHA256SUMS").read_text())


class Read1List(Base):
    """Read 1 (codex-school, abe194e3): F1, F2 and F8 on the list builder."""

    def test_f1_a_receipt_spelled_through_a_symlink_and_dotdot_refuses(self):
        os.symlink(self.f.root, self.f.d / "alias")        # alias/../manifest.tsv folds to the manifest when normalized
        rc, report = self.verify()
        self.make_list(2, "is not an absolute, normalized path", **{"--specs": self.good_specs(report),
                       "--manifest": str(self.f.d / "alias") + "/../" + self.f.manifest.name})

    def test_f1_a_symlinked_receipt_or_receipt_directory_refuses(self):
        link = self.f.d / "m-link.tsv"
        os.symlink(self.f.manifest, link)
        self.make_list(2, "the open refused", **{"--manifest": str(link)})
        real = self.f.d / "realdir"
        real.mkdir()
        shutil.copyfile(self.f.manifest, real / "manifest.tsv")
        os.symlink(real, self.f.d / "linkdir")
        self.make_list(2, "is not a directory, or is a symlink", **{"--manifest": str(self.f.d / "linkdir/manifest.tsv")})

    def test_f1_an_out_under_a_protected_path_refuses_before_its_existence_check(self):
        rc, report = self.verify()
        self.assertEqual(rc, 0)
        bad = self.protected[3] + "/list.tsv"
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err, \
                mock.patch("sys.stdout", new_callable=_Buf), \
                mock.patch("os.path.lexists", side_effect=AssertionError("lexists ran before the fence")):
            got = ecl.main(self.list_argv(report, out=bad), protected=self.protected)
        self.assertEqual(got, 2, err.text)
        self.assertIn("FENCE: --out", err.text)

    def test_f2_a_tape_directory_in_the_class_root_is_refused_before_it_is_listed(self):
        rc, report = self.verify()                        # the verifier passes the class, then .tape appears
        self.assertEqual(rc, 0)
        tape = self.f.root / "lat_E1_b-_j-" / ".tape"
        tape.mkdir()
        (tape / "x").write_text("x")
        real = os.listdir

        def listdir(p):
            if Path(p).name == ".tape":
                raise AssertionError("the .tape directory was listed")
            return real(p)
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err, \
                mock.patch("sys.stdout", new_callable=_Buf), mock.patch("os.listdir", side_effect=listdir):
            got = ecl.main(self.list_argv(report), protected=self.protected)
        self.assertEqual(got, 2, err.text)
        self.assertIn("has a .tape component", err.text)

    def test_f8_every_class_has_one_launch_slug(self):
        slugs = [ecl.slug(k) for k in v.KIND]
        self.assertEqual(len(set(slugs)), len(v.KIND))
        for k, s in zip(v.KIND, slugs):
            self.assertRegex(s, r"^[a-z][a-z0-9_-]{0,40}$")
            self.assertEqual(ecl.resolve_class(s), k)
            self.assertEqual(ecl.resolve_class(k), k)
        self.assertEqual(ecl.slug("C_PL,5D"), "c-pl-5d")
        with self.assertRaisesRegex(ecl.Refused, "nor exactly one class's slug"):
            ecl.resolve_class("c-pl")


class Read1ListB(Base):
    kind, klass, mode = "B", "model spread", "reference-free"

    def test_f8_a_class_whose_name_has_a_space_lists_by_its_slug(self):
        w = self.f.add_b_members(["lat_E1_b-_j-.npz"], 1, node="nid00200", task="repeat-1", job="2000",
                                 register=False)[0]
        self.repeats = self.f.write_repeats([w])
        rows = self.rows(self.make_list(**{"--class": "model-spread"}))
        self.assertTrue(any(r[1].startswith("root/repeat-1/") for r in rows))


class Read1Fence(unittest.TestCase):
    """F3: the lexical pass ends before realpath(); resolve=False never calls it."""

    def test_f3_a_protected_spelling_refuses_without_a_realpath(self):
        q = ec.protected_paths()
        with mock.patch("os.path.realpath", side_effect=AssertionError("realpath before the lexical refusal")):
            for p in (q[0], q[0] + "/x", q[0].rsplit("/", 1)[0]):
                with self.assertRaisesRegex(ec.Stop, "is (EQUAL|UNDER|ABOVE) protected"):
                    ec.fence(p, q, "t")
            ec.fence("/pscratch/sd/j/josephrb/ensemble-copy-20261209/x", q, "t", resolve=False)


class Read1Copy(Base):
    def test_f3_a_symlinked_list_refuses(self):
        out = self.make_list()
        link = self.d / "list-link.tsv"
        os.symlink(out, link)
        self.copy(link, expect_rc=9, needle="a symlink refuses", list_sha=sha(out.read_bytes()))
        self.assertFalse((self.d / "cfs" / "ens-copy-test").exists())


class Read2(Base):
    """Read 2 (delta, codex-school): N3, no realpath() or open before the lexical fence and the lstat walk."""

    def test_n3_an_existing_out_symlink_refuses_without_a_realpath(self):
        rc, report = self.verify()
        self.assertEqual(rc, 0)
        out = self.d / "list.tsv"
        os.symlink(self.protected[0], out)
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err, mock.patch("sys.stdout", new_callable=_Buf), \
                mock.patch("os.path.realpath", side_effect=AssertionError("realpath on --out")):
            got = ecl.main(self.list_argv(report, out=out), protected=self.protected)
        self.assertEqual(got, 2, err.text)
        self.assertIn("exists", err.text)

    def test_n3_an_out_in_a_symlinked_directory_refuses(self):
        rc, report = self.verify()
        real = self.d / "real-out"
        real.mkdir()
        os.symlink(real, self.d / "out-link")
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err, mock.patch("sys.stdout", new_callable=_Buf):
            got = ecl.main(self.list_argv(report, out=self.d / "out-link/list.tsv"), protected=self.protected)
        self.assertEqual(got, 2, err.text)
        self.assertIn("is not a directory, or is a symlink (--out's directory)", err.text)
        self.assertEqual(os.listdir(real), [])

    def test_n3_a_list_in_a_symlinked_directory_refuses(self):
        out = self.make_list()
        real = self.d / "real-list"
        real.mkdir()
        shutil.copyfile(out, real / "list.tsv")
        os.symlink(real, self.d / "list-dir-link")
        self.copy(self.d / "list-dir-link/list.tsv", expect_rc=9, needle="(--list's directory)",
                  list_sha=sha(out.read_bytes()))

    def test_n3_a_symlinked_list_refuses_without_a_realpath(self):
        out = self.make_list()
        link = self.d / "list-link.tsv"
        os.symlink(out, link)
        (self.d / "cfs").mkdir(exist_ok=True)
        argv = ["--stage", str(self.f.d), "--list", str(link), "--expect-list-sha256", sha(out.read_bytes()),
                "--dest-parent", str(self.d / "cfs"), "--dest-name", "x", "--cap-bytes", "1"]
        with mock.patch("sys.stdout", new_callable=_Buf) as so, \
                mock.patch("os.path.realpath", side_effect=AssertionError("realpath on --list")):
            rc = ec.main(argv, protected=self.protected)
        self.assertEqual(rc, 9, so.text)
        self.assertIn("a symlink refuses", so.text)


VD = "verify-20261211T000000Z"


def lock_tree(root, skip):
    """verify_guard.lock's effect on the fixture PW: every write bit cleared, the skipped top-level dirs untouched."""
    for dirpath, dirnames, filenames in os.walk(root, topdown=True):
        if dirpath == str(root):
            dirnames[:] = [d for d in dirnames if d not in skip]
        for n in dirnames + filenames:
            p = os.path.join(dirpath, n)
            if not os.path.islink(p):
                os.chmod(p, stat.S_IMODE(os.lstat(p).st_mode) & ~0o222)
    os.chmod(root, stat.S_IMODE(os.lstat(root).st_mode) & ~0o222)


def unlock_tree(root):
    os.chmod(root, 0o755)
    for dirpath, dirnames, filenames in os.walk(root):
        for n in dirnames + filenames:
            p = os.path.join(dirpath, n)
            if not os.path.islink(p):
                os.chmod(p, stat.S_IMODE(os.lstat(p).st_mode) | 0o200)


CONTEXT = ["bound.sha256", "first.jobid", "main.jobid", "repeat.jobid", "job/sbatch_arrays_a.sh",
           "preflight/preflight.json", "tables/arrays-a-laterals.json", "first/arrays-run.json",
           "first/table/of_inputs_5d.table.npz", "first/logs-table/make-table.out",
           "first/logs-table/make-table.err", "main/task-0/arrays-run.json", "main/task-2/arrays-run.json",
           "repeat/task-0/arrays-run.json", "logs/login.log", "logs/tee.rc", "logs/ensarra_first_uni_62992537.out",
           "logs/ensarra_main_uni_62992538_0.out", "logs/ensarra_rep_uni_62992540_10.out",
           "logs/env-first-62992537-x.log", "logs/env-main-62992538-0.log", "logs/env-repeat-62992540-1.log",
           "main/task-0/logs/lat_E0_b-_j-.out", "main/task-0/logs/lat_E0_b-_j-.err",
           "main/task-2/logs/lat_E2_b-_j-.out", "repeat/task-0/logs/lat_E0_b-_j-.out",
           "repeat/task-0/logs/lat_E0_b-_j-.err"]


def relayout(t):
    """The arrays-a PW from the reruns fixture: root/<stem> -> root/main/task-i/<stem>; a witness at repeat/task-0;
    the run's records as context files (t.pins); deploy/ and a verify dir (t.skip, holding a link and a fifo); the PW
    then write-locked."""
    root = t.f.root
    for i, row in enumerate(t.f.rows):
        task = "main/task-%d" % i
        (root / task).mkdir(parents=True)
        os.rename(root / row["attempt"], root / task / row["attempt"])
        for k in ("done", "product", "side", "column", "attempt"):
            row[k] = task + "/" + row[k]
    t.f.write()
    w = t.f.add_member("lat_E0_b-_j-.npz", 0, node="nid00200", attempt="repeat/task-0/lat_E0_b-_j-",
                         job="2000", register=False)
    t.repeats = t.f.write_repeats([w])
    t.pins = {}
    for rel in CONTEXT:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(("context " + rel).encode())
        t.pins[rel] = sha(("context " + rel).encode())
    for d in ("deploy/wrapper/.git", VD + "/deploy/wrapper"):  # skipped trees: a link and a fifo inside them
        (root / d).mkdir(parents=True)
        (root / d / "f").write_text("x")
    os.symlink("/etc/hosts", root / "deploy" / "wrapper" / "link")
    os.mkfifo(str(root / VD / "fifo"))
    t.skip = ["deploy", VD]
    lock_tree(root, t.skip)


class S73Read2(Base):
    """s7.3 read 2 (codex-school2 at 0feb44aa): B1 (an existing --dest-parent keyed from its own descriptor), B2 and
    MAJOR 1 (both records re-hashed through the keyed --record-dir after the writes; their digests on the DONE line)."""

    def test_b1_an_existing_dest_parent_replaced_after_it_was_keyed_refuses(self):
        out = self.make_list()
        cfs = self.d / "cfs"
        cfs.mkdir()

        def hook(step, path):
            if step == "after-dest-parent":
                os.rename(cfs, str(cfs) + ".moved")
                os.mkdir(cfs)
        self.copy(out, 9, "changed while pass 1 ran (--dest-parent)", hook=hook, dest_parent=cfs)
        self.assertEqual(list(cfs.iterdir()), [])
        self.assertEqual(list((self.d / "cfs.moved").iterdir()), [])

    def test_b1_an_absent_dest_parent_replaced_after_it_was_made_refuses(self):
        out = self.make_list()
        cfs = self.d / "cfs-new"

        def hook(step, path):
            if step == "after-dest-parent":
                os.rename(cfs, str(cfs) + ".moved")
                os.mkdir(cfs)
        # rc 1, not 9: this run made the directory, so it has written (main maps 9 to 1 once WROTE is set)
        self.copy(out, 1, "changed while pass 1 ran (--dest-parent)", hook=hook, dest_parent=cfs)
        self.assertEqual(list(cfs.iterdir()), [])
        self.assertEqual(list((self.d / "cfs-new.moved").iterdir()), [])

    def test_b1_an_existing_dest_parent_swapped_for_a_link_before_its_open_refuses(self):
        out = self.make_list()
        cfs = self.d / "cfs"
        cfs.mkdir()
        (self.d / "elsewhere").mkdir()

        def hook(step, path):
            if step == "before-dest-parent":
                os.rmdir(cfs)
                os.symlink(self.d / "elsewhere", cfs)
        self.copy(out, 9, "(not a directory, or a symlink)", hook=hook, dest_parent=cfs)
        self.assertEqual(list((self.d / "elsewhere").iterdir()), [])

    def test_read2_minor_read_regular_closes_its_descriptor_when_fdopen_fails(self):
        f = self.d / "plain"
        f.write_bytes(b"x\n")
        before = set(os.listdir("/proc/self/fd")) if os.path.isdir("/proc/self/fd") else None
        if before is None:
            self.skipTest("no /proc/self/fd to count descriptors")
        real = os.fdopen

        def boom(*a, **k):
            raise OSError("fdopen planted failure")
        os.fdopen = boom
        try:
            with self.assertRaisesRegex(OSError, "planted"):
                ec.read_regular(str(f), "--plain")
        finally:
            os.fdopen = real
        self.assertEqual(set(os.listdir("/proc/self/fd")), before)

    def test_b2_the_done_line_names_the_digests_of_both_records_in_the_record_dir(self):
        out = self.make_list()
        rd = self.d / "pw"
        rd.mkdir()
        _, text = self.copy(out, record_dir=rd)
        last = text.strip().split("\n")[-1]
        self.assertIn(" sums_sha256=%s record_sha256=%s " % (sha((rd / "COPY.SHA256SUMS").read_bytes()),
                                                             sha((rd / "COPY-RECORD.json").read_bytes())), last)

    def test_major1_a_record_replaced_after_the_writes_refuses(self):
        out = self.make_list()
        rd = self.d / "pw"
        rd.mkdir()

        def hook(step, path):
            if step == "before-record-check":
                (rd / "COPY-RECORD.json").unlink()
                (rd / "COPY-RECORD.json").write_text("{}\n")
        # read 3: the identity check (a new inode) refuses before the hash compare
        self.copy(out, 1, "COPY-RECORD.json is not the file this run wrote", hook=hook, record_dir=rd)

    def test_major1_the_record_dir_replaced_after_the_writes_refuses_at_the_keyed_re_reach(self):
        out = self.make_list()
        rd = self.d / "pw"
        rd.mkdir()

        def hook(step, path):
            if step == "before-record-check":
                os.rename(rd, str(rd) + ".moved")
                os.mkdir(rd)
                for x in ("COPY.SHA256SUMS", "COPY-RECORD.json"):
                    shutil.copy2(self.d / "pw.moved" / x, rd / x)
        self.copy(out, 1, "changed between pass 1 and the open (--record-dir)", hook=hook, record_dir=rd)


class S73Read3(Base):
    """s7.3 read 3 (codex-school2 at 0c695ef6): MAJOR 1 (the record read-back held to the file written: no FIFO
    block, nlink 1, size, inode; both names re-reached after the hashes), MAJOR 2 (the list's bytes), MINOR (the
    dest-parent leaf descriptor)."""

    def rd_copy(self, plant, needle, step="before-record-check"):
        out = self.make_list()
        rd = self.d / "pw"
        rd.mkdir()

        def hook(st, path):
            if st == step:
                plant(rd)
        self.copy(out, 1, needle, hook=hook, record_dir=rd)
        return rd

    def test_major1_a_record_swapped_for_a_fifo_refuses_without_blocking(self):
        def plant(rd):
            (rd / "COPY-RECORD.json").unlink()
            os.mkfifo(rd / "COPY-RECORD.json")
        self.rd_copy(plant, "RECORD: %s/COPY-RECORD.json is not a regular file" % (self.d / "pw"))

    def test_major1_a_record_with_a_second_link_refuses(self):
        self.rd_copy(lambda rd: os.link(rd / "COPY.SHA256SUMS", rd / "extra-link"),
                     "COPY.SHA256SUMS is not the file this run wrote")

    def test_major1_a_record_grown_in_place_refuses(self):
        def plant(rd):
            with open(rd / "COPY-RECORD.json", "ab") as fh:
                fh.write(b" ")
        self.rd_copy(plant, "COPY-RECORD.json is not the file this run wrote")

    def test_major1_a_record_rewritten_in_place_same_size_refuses_at_the_hash(self):
        def plant(rd):
            with open(rd / "COPY.SHA256SUMS", "r+b") as fh:
                b = fh.read(1)
                fh.seek(0)
                fh.write(b"0" if b != b"0" else b"1")
        self.rd_copy(plant, "COPY.SHA256SUMS is not the record this run wrote")

    def test_major1_a_record_moved_after_the_read_back_refuses(self):
        def plant(rd):
            os.rename(rd / "COPY-RECORD.json", rd / "moved")
            shutil.copy2(rd / "moved", rd / "COPY-RECORD.json")
        self.rd_copy(plant, "COPY-RECORD.json moved after the read-back", step="after-record-check")

    def test_major1_the_record_dir_moved_after_the_read_back_refuses(self):
        def plant(rd):
            os.rename(rd, str(rd) + ".moved")
            os.mkdir(rd)
        self.rd_copy(plant, "changed between pass 1 and the open (--record-dir)", step="after-record-check")

    def test_major2_the_list_is_written_as_the_exact_bytes_given(self):
        raw = "# x\npath\tdigest\ncaf\u00e9.npz\t-\n".encode("utf-8")
        out = self.d / "out-list.tsv"
        keys = {}
        ec.lstat_dirs(str(self.d), (), "--out's directory", keys)        # the caller's lstat walk, as main does
        ecl.write_out(str(out), raw, keys)
        self.assertEqual(out.read_bytes(), raw)

    def test_minor_make_dest_parent_closes_the_leaf_descriptor_when_fstat_fails(self):
        cfs = self.d / "cfs"
        cfs.mkdir()
        before = set(os.listdir("/proc/self/fd")) if os.path.isdir("/proc/self/fd") else None
        if before is None:
            self.skipTest("no /proc/self/fd to count descriptors")
        real, calls = os.fstat, []
        leaf = os.lstat(cfs)

        def fstat(fd):                       # fails only on the leaf's own descriptor (the parent's fstat is open_dirs')
            s = real(fd)
            if (s.st_ino, s.st_dev) == (leaf.st_ino, leaf.st_dev) and not calls:
                calls.append(fd)
                raise OSError("fstat planted failure")
            return s
        keys = {}
        ec.lstat_dirs(str(self.d), (), "test", keys)
        ec.os.fstat = fstat
        try:
            with self.assertRaises((OSError, ec.Stop)):
                ec.make_dest_parent(str(cfs), keys)
        finally:
            ec.os.fstat = real
        self.assertEqual(len(calls), 1, "the planted failure never reached the leaf's fstat")
        self.assertEqual(set(os.listdir("/proc/self/fd")), before)


class ArraysA(Base):
    """The arrays-a layout (verify-arrays-20261211's PW): the class root IS the stage; the attempts sit at
    main|repeat/task-N/<stem>; the row PINS the skipped top-level names and every context file (path and sha256); the
    PW is write-locked. Only the pinned skips are not entered (the director, 2026-12-11; second read 1)."""

    def setUp(self):
        super().setUp()
        relayout(self)

    def tearDown(self):
        unlock_tree(self.f.root)
        super().tearDown()

    def plant(self, rel, body=b"stray"):
        """Create root/rel (and its new directories) as the owner would by first restoring write bits, then relock."""
        unlock_tree(self.f.root)
        p = self.f.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body)
        lock_tree(self.f.root, self.skip)
        return p

    def unplant(self, rel):
        unlock_tree(self.f.root)
        p = self.f.root / rel
        p.unlink()
        for q in p.relative_to(self.f.root).parents:
            d = self.f.root / q
            if str(q) != "." and not any(d.iterdir()):
                d.rmdir()
        lock_tree(self.f.root, self.skip)

    def make_aa_list(self, expect_rc=0, needle=None, during=None, **over):
        rc, report = self.verify()
        self.assertEqual(rc, 0, "the class verifier did not pass the fixture")
        out_dir = self.f.root / VD / "out"
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir()
        rec = {}
        for name, src in (("class-manifest.tsv", self.f.manifest), ("class-verify.json", report),
                          ("class-repeats.tsv", self.repeats)):
            shutil.copyfile(src, out_dir / name)
            rec[name] = str(out_dir / name)
        out = self.d / "list.tsv"
        if out.exists():
            out.unlink()
        args = {"--layout": "arrays-a", "--stage": str(self.f.root), "--root": str(self.f.root),
                "--manifest": rec["class-manifest.tsv"], "--report": rec["class-verify.json"],
                "--repeats": rec["class-repeats.tsv"]}
        args.update(over)
        with self.roster(), mock.patch("sys.stderr", new_callable=_Buf) as err, \
                mock.patch("sys.stdout", new_callable=_Buf) as so, during or contextlib.nullcontext():
            got = ecl.main(self.list_argv(report, **args), protected=self.protected)
        self.assertEqual(got, expect_rc, err.text)
        if needle:
            self.assertIn(needle, err.text)
        return (out if got == 0 else None), so.text

    def test_evidence_context_and_receipts_are_listed_and_only_the_pinned_skips_skipped(self):
        out, log = self.make_aa_list()
        rows = self.rows(out)
        by = {k: sorted(r[1] for r in rows if r[0] == k) for k in ec.KINDS}
        self.assertEqual(len(by["evidence"]), 4 * 6)          # 3 members + 1 witness, 6 files each
        self.assertTrue(all(p.startswith(("main/task-", "repeat/task-0/lat_E0_b-_j-/")) for p in by["evidence"]))
        self.assertEqual(by["context"], sorted(CONTEXT))
        self.assertEqual(by["receipt"], [VD + "/out/class-manifest.tsv", VD + "/out/class-repeats.tsv",
                                         VD + "/out/class-verify.json"])
        self.assertEqual(by["rejected"], [])
        for kind, rel, size, digest in rows:              # every digest and size is the file's own
            raw = (self.f.root / rel).read_bytes()
            self.assertEqual((sha(raw), len(raw)), (digest, size), rel)
        self.assertIn("skipped (declared, arrays-a): deploy %s" % VD, log)

    def test_a_stray_file_anywhere_but_under_the_pinned_skips_refuses(self):
        strays = ["stray", "main/stray", "main/task-0/stray", "main/task-0/lat_E0_b-_j-/stray",
                  "main/task-0/lat_E0_b-_j-/product/stray.npz", "main/task-0/logs/stranger.out",
                  "main/task-0/logs/lat_E1_b-_j-.out", "repeat/task-0/logs/lat_E2_b-_j-.err",
                  "main/task-0/logs/lat_E0_b-_j-.log", "main/task-999/arrays-run.json", "main/task-1/arrays-run.json",
                  "tables/arrays-a-planted.json", "logs/env-main-0-999.log", "logs/ensarra_main_uni_62992538_1.out",
                  "first/stray", "first/table/other.table.npz", "first/logs-table/other.out", "logs/stray.txt",
                  "preflight/other.json", "job/other.sh", "deploy.txt", "deployx/f", "verify-x/f",
                  "verify-20261399T999999Z/stray", "verify-20261211T000001Z/f", VD + "x/f", "main/task-0/deploy/f",
                  "main/" + VD + "/f", "repeat/stray"]
        for rel in strays:
            with self.subTest(rel=rel):
                self.plant(rel)
                self.make_aa_list(2, "CENSUS: %s is neither evidence" % rel)
                self.unplant(rel)
        self.make_aa_list()                                   # the fixture is clean again

    def test_a_pinned_context_file_absent_or_at_other_bytes_refuses(self):
        p = self.f.root / "first" / "arrays-run.json"
        body = p.read_bytes()
        self.unplant("first/arrays-run.json")
        self.make_aa_list(2, "pinned context files missing from the census: ['first/arrays-run.json']")
        self.plant("first/arrays-run.json", body.upper())          # same size, other bytes
        self.make_aa_list(2, "the context file first/arrays-run.json is %s, not the row's" % sha(body.upper()))

    def test_a_hard_linked_file_refuses_in_the_census_before_any_read(self):
        os.link(self.f.root / "logs" / "tee.rc", self.d / "alias")
        self.make_aa_list(2, "CENSUS: logs/tee.rc is not a file of this uid with one link")
        (self.d / "alias").unlink()
        done = self.f.rows[0]["done"]                         # a done marker: the census refuses before it is read
        os.link(self.f.root / done, self.d / "alias")
        reads = []
        real = ecl.v.load_hashed

        def load_hashed(*args):
            reads.append(args)
            return real(*args)
        self.make_aa_list(2, "CENSUS: %s is not a file of this uid with one link" % done,
                          during=mock.patch.object(ecl.v, "load_hashed", load_hashed))
        self.assertEqual(reads, [])

    def test_a_census_file_of_another_uid_refuses_before_any_marker_is_read(self):
        done = self.f.rows[0]["done"]
        ino, real = os.lstat(self.f.root / done).st_ino, os.lstat

        def lstat(p, *a, **k):
            st = real(p, *a, **k)
            if st.st_ino != ino:
                return st
            t = list(st)
            t[stat.ST_UID] += 1
            return os.stat_result(t)
        reads, real_load = [], ecl.v.load_hashed

        def load_hashed(*args):
            reads.append(args)
            return real_load(*args)
        @contextlib.contextmanager
        def both():
            with mock.patch.object(ecl.os, "lstat", lstat), mock.patch.object(ecl.v, "load_hashed", load_hashed):
                yield
        self.make_aa_list(2, "CENSUS: %s is not a file of this uid with one link" % done, during=both())
        self.assertEqual(reads, [])

    def test_a_row_that_skips_the_attempts_refuses_before_any_marker_is_read(self):
        self.make_aa_list()
        doc = json.loads((self.d / "specs.json").read_text())
        row = doc["classes"]["laterals"]
        row["skip"] = row["skip"] + ["main"]
        row["context"] = {p: h for p, h in row["context"].items() if not p.startswith("main/")}
        wide = self.d / "wide-specs.json"
        wide.write_text(json.dumps(doc))
        reads, real_load = [], ecl.v.load_hashed

        def load_hashed(*args):
            reads.append(args)
            return real_load(*args)
        self.make_aa_list(2, "the done marker main/task-0/", **{"--specs": str(wide)},
                          during=mock.patch.object(ecl.v, "load_hashed", load_hashed))
        self.assertEqual(reads, [])

    def test_the_specs_path_is_never_resolved(self):
        calls, real = [], os.path.realpath

        def realpath(p, *a, **k):
            calls.append(str(p))
            return real(p, *a, **k)
        self.make_aa_list(during=mock.patch.object(ecl.os.path, "realpath", realpath))
        self.assertFalse([c for c in calls if c.endswith("specs.json")], calls)

    def fake_fstat(self, path, **field):
        """mock.patch of os.fstat: for the inode of ``path`` only, report the given st_uid / st_nlink offsets."""
        ino, real = os.lstat(path).st_ino, os.fstat

        def fstat(fd):
            st = real(fd)
            if st.st_ino != ino:
                return st
            t = list(st)
            for k, d in field.items():
                t[{"uid": stat.ST_UID, "nlink": stat.ST_NLINK}[k]] += d
            return os.stat_result(t)
        return mock.patch.object(ecl.os, "fstat", fstat)

    def test_a_context_file_with_a_second_link_at_the_open_refuses(self):
        self.make_aa_list(2, "the context file logs/tee.rc is not a regular file of this uid with one link",
                          during=self.fake_fstat(self.f.root / "logs" / "tee.rc", nlink=1))

    def test_a_receipt_of_another_uid_refuses_before_it_is_read(self):
        self.make_aa_list()                                   # makes the receipts
        rep = self.f.root / VD / "out" / "class-verify.json"
        real = ecl.pinned

        def pinned(stage, rel, digest, what):                 # the receipts are rewritten by make_aa_list: patch late
            if rel.endswith("class-verify.json"):
                with self.fake_fstat(rep, uid=1):
                    return real(stage, rel, digest, what)
            return real(stage, rel, digest, what)
        self.make_aa_list(2, "the report %s is not a regular file of this uid with one link" % rep,
                          during=mock.patch.object(ecl, "pinned", pinned))

    def test_the_specs_must_be_the_bound_bytes(self):
        self.make_aa_list(2, "not the bound %s" % ("0" * 64), **{"--expect-specs-sha256": "0" * 64})

    def test_the_pw_must_be_write_locked(self):
        os.chmod(self.f.root / "logs" / "tee.rc", 0o644)
        self.make_aa_list(2, "CENSUS: logs/tee.rc is not write-locked")
        os.chmod(self.f.root / "logs" / "tee.rc", 0o444)
        os.chmod(self.f.root / "main", 0o755)
        self.make_aa_list(2, "CENSUS: main is not write-locked")
        os.chmod(self.f.root / "main", 0o555)
        os.chmod(self.f.root, 0o755)
        self.make_aa_list(2, "is not write-locked")

    def test_a_pinned_skip_name_must_be_a_real_directory(self):
        root = self.f.root
        unlock_tree(root)
        shutil.rmtree(root / "deploy")
        (root / "deploy").write_text("x")
        lock_tree(root, [VD])
        self.make_aa_list(2, "deploy is a declared skip but not a directory")
        unlock_tree(root)
        (root / "deploy").unlink()
        os.symlink(str(root / "main"), root / "deploy")
        lock_tree(root, self.skip)
        self.make_aa_list(2, "deploy is a declared skip but not a directory")
        unlock_tree(root)
        (root / "deploy").unlink()
        lock_tree(root, self.skip)
        self.make_aa_list()                                   # a pinned skip that is absent is fine

    def test_a_link_or_special_file_outside_the_skips_still_refuses(self):
        unlock_tree(self.f.root)
        os.symlink("/etc/hosts", self.f.root / "logs" / "login2.log")
        lock_tree(self.f.root, self.skip)
        self.make_aa_list(2, "is neither a directory nor a regular file")
        unlock_tree(self.f.root)
        (self.f.root / "logs" / "login2.log").unlink()
        os.mkfifo(str(self.f.root / "first" / "fifo"))
        lock_tree(self.f.root, self.skip)
        self.make_aa_list(2, "first/fifo is neither a directory nor a regular file")

    def test_the_arrays_a_root_is_the_stage(self):
        self.make_aa_list(2, "--root is the PW itself", **{"--root": str(self.f.root / "main")})

    def test_the_out_may_not_lie_in_the_root(self):
        self.make_aa_list(2, "lies inside --root", **{"--out": str(self.f.root / VD / "list.tsv")})

    def test_the_row_must_agree_with_the_arguments(self):
        stale = self.d / "stale.json"
        self.make_aa_list()
        shutil.copy(self.d / "specs.json", stale)
        doc = json.loads(stale.read_text())
        doc["classes"]["laterals"]["layout"] = "reruns"
        stale.write_text(json.dumps(doc))
        self.make_aa_list(2, "the class row: a reruns row pins no skip and no context", **{"--specs": str(stale)})
        doc["classes"]["laterals"].update(layout="arrays-a", root=str(self.f.root / "main"))
        stale.write_text(json.dumps(doc))
        self.make_aa_list(2, "the class row's layout, stage and root are not", **{"--specs": str(stale)})

    def test_every_attempt_has_the_task_shape_and_none_is_rejected(self):
        real = ecl.v.repeats_rows

        def nested(*args):
            return [dict(r, attempt="main/task-0") for r in real(*args)]

        def flat(*args):
            return [dict(r, attempt="lat_E0_b-_j-") for r in real(*args)]
        self.make_aa_list(2, "the attempt main/task-0 is not <main|repeat>/task-N/<name>",
                          during=mock.patch.object(ecl.v, "repeats_rows", nested))
        self.make_aa_list(2, "the attempt lat_E0_b-_j- is not <main|repeat>/task-N/<name>",
                          during=mock.patch.object(ecl.v, "repeats_rows", flat))
        real_m = ecl.v.manifest_rows

        def rejects_one(*args):
            rows = real_m(*args)
            first = sorted(rows)[0]
            rows[first] = dict(rows[first], rejected=list(rows[first]["rejected"]) + ["main/task-0/lat_E0_b-_j--old"])
            return rows
        self.make_aa_list(2, "the arrays-a layout takes no rejected attempts (main/task-0/lat_E0_b-_j--old)",
                          during=mock.patch.object(ecl.v, "manifest_rows", rejects_one))

    def test_the_reruns_layout_skips_nothing(self):
        """Under `reruns` the same PW refuses: deploy/ is entered (its link refuses)."""
        self.make_aa_list(2, "CENSUS: deploy/wrapper/link is neither a directory nor a regular file",
                          **{"--layout": "reruns", "--stage": str(self.f.d)})

    def test_an_unknown_layout_refuses(self):
        rc, report = self.verify()
        argv = self.list_argv(report)
        argv[argv.index("--layout") + 1] = "flat"
        with self.roster(), self.assertRaises(SystemExit), mock.patch("sys.stderr", new_callable=_Buf):
            ecl.main(argv, protected=self.protected)

    def test_a_context_file_changed_after_the_census_refuses(self):
        real = ecl.census

        def touched(*args, **kw):
            files = real(*args, **kw)
            p = self.f.root / "first" / "arrays-run.json"
            os.chmod(p, 0o644)
            p.write_bytes(p.read_bytes())                     # same bytes, new mtime/ctime
            os.chmod(p, 0o444)
            return files
        with mock.patch.object(ecl, "census", touched):
            self.make_aa_list(2, "the context file first/arrays-run.json changed after the census")

    def after_census(self, act):
        """mock.patch of census that runs ``act`` once the census has been taken."""
        real = ecl.census

        def wrapped(*args, **kw):
            files = real(*args, **kw)
            act()
            return files
        return mock.patch.object(ecl, "census", wrapped)

    def while_hashing(self, act, body=None):
        """mock.patch of the list's sha256 that runs ``act`` once a chunk (``body``, else any) has been hashed."""
        real, done = hashlib.sha256, []

        class H:
            def __init__(self, *a):
                self.h = real(*a)

            def update(self, b):
                self.h.update(b)
                if not done and body in (None, b):
                    done.append(1)
                    act()

            def hexdigest(self):
                return self.h.hexdigest()
        return mock.patch.object(ecl.hashlib, "sha256", H)

    def test_a_context_file_edited_while_it_is_hashed_refuses(self):
        p = self.f.root / "bound.sha256"                      # the first context file in path order

        def edit():
            os.chmod(p, 0o644)
            p.write_bytes(p.read_bytes().upper())             # same size
            os.chmod(p, 0o444)
        self.make_aa_list(2, "the context file bound.sha256 changed while it was hashed", during=self.while_hashing(edit))

    def swapped_after_open_dirs(self, what, d, elsewhere):
        """mock.patch of the list's ec.open_dirs: once ``what``'s directory is opened, ``d`` is renamed away and a
        symlink to ``elsewhere`` takes its name. Only a full-path open (not one relative to the descriptor) sees it."""
        real, done = ec.open_dirs, []

        def wrapped(base, parts, w, keys=None):
            fd = real(base, parts, w, keys)
            if w == what and not done:
                done.append(1)
                target = elsewhere() if callable(elsewhere) else elsewhere
                os.chmod(d.parent, 0o755)
                os.rename(d, str(d) + ".moved")
                os.symlink(target, d)
            return fd
        return mock.patch.object(ecl.ec, "open_dirs", wrapped)

    def test_b2_a_context_file_is_opened_through_its_directory_not_its_path(self):
        """preflight/ swapped for a link to a directory holding a different preflight.json once the list has opened
        preflight/: the leaf is opened through the descriptor (the census's own file), and the fresh re-reach from "/"
        then refuses. A full-path open would read the link's file and refuse at the census identity instead."""
        root, other = self.f.root, self.d / "other"
        other.mkdir()
        (other / "preflight.json").write_text("{}\n")
        self.make_aa_list(2, "the context file preflight/preflight.json was replaced while it was hashed",
                          during=self.swapped_after_open_dirs("the context file preflight/preflight.json",
                                                              root / "preflight", other))

    def test_b2_a_receipt_is_read_through_its_directory_not_its_path(self):
        """The receipts' directory swapped for a link to a directory of planted receipts (mode 000) once the
        manifest's directory is opened: the manifest is read through the descriptor (its pinned bytes, the planted file
        never opened), and the fresh post-read reach refuses. A full-path open would hit the planted file and refuse
        at the open instead."""
        out_dir, other = self.f.root / VD / "out", self.d / "other"

        def plant():
            other.mkdir()
            for f in out_dir.iterdir():
                (other / f.name).write_bytes(f.read_bytes() + b"# planted\n")
                os.chmod(other / f.name, 0)
            return other
        self.make_aa_list(2, "was replaced while it was read",           # the fresh post-read reach (MAJOR)
                          during=self.swapped_after_open_dirs("the manifest", out_dir, plant))

    def test_b2_the_list_is_written_through_its_directory_not_its_path(self):
        """--out's directory swapped for a link to elsewhere once it is opened for the write: the list lands in the
        lstat'd directory (now renamed), nothing is written through the link, and the fresh re-reach refuses: the
        path no longer names what was written (s7.3 read 1, MAJOR)."""
        od, other = self.d / "outdir", self.d / "other"
        od.mkdir()
        other.mkdir()
        self.make_aa_list(2, "--out %s moved while the list was written" % (od / "list.tsv"),
                          during=self.swapped_after_open_dirs("--out's directory", od, other),
                          **{"--out": str(od / "list.tsv")})
        self.assertEqual(list(other.iterdir()), [])
        self.assertTrue((self.d / "outdir.moved" / "list.tsv").is_file())

    def test_b2_a_receipt_replaced_in_its_own_directory_while_read_refuses(self):
        """The manifest renamed away and a copy put in its place while it is read: the bytes read are the pinned
        ones, but the fresh post-read reach finds another file at the path (s7.3 read 1, MAJOR)."""
        m = self.f.root / VD / "out" / "class-manifest.tsv"
        real_read, hit = os.read, []

        def read(fd, n):
            b = real_read(fd, n)
            if b and not hit and m.exists() and os.fstat(fd).st_ino == os.lstat(m).st_ino:
                hit.append(1)
                os.rename(m, str(m) + ".old")
                shutil.copy2(str(m) + ".old", m)
            return b
        self.make_aa_list(2, "was replaced while it was read", during=mock.patch.object(ecl.os, "read", read))
        self.assertEqual(hit, [1])

    def test_a_context_file_replaced_while_it_is_hashed_refuses(self):
        root = self.f.root

        def swap():                                           # the file's inode is untouched; its path now names
            os.chmod(root, 0o755)                             # another file with the same bytes
            os.rename(root / "preflight", root / "preflight.old")
            (root / "preflight").mkdir()
            shutil.copy2(root / "preflight.old" / "preflight.json", root / "preflight" / "preflight.json")
            os.chmod(root, 0o555)
        self.make_aa_list(2, "the context file preflight/preflight.json was replaced while it was hashed",
                          during=self.while_hashing(swap, b"context preflight/preflight.json"))

    def test_read2_a_context_file_replaced_in_its_own_directory_at_the_re_reach_refuses_at_the_leaf(self):
        """s7.3 read 2 (B2s/A8c not masked): once the hash is done, as the re-reach opens preflight/ again, the file is
        renamed away and a copy takes its name IN THE SAME directory. The directory is the lstat'd one (its key
        holds), the hashed inode is untouched, so only the re-reached leaf's identity can refuse."""
        root, what = self.f.root, "the context file preflight/preflight.json"
        real, calls = ecl.ec.open_dirs, []

        def wrapped(base, parts, w, keys=None):
            if w == what:
                calls.append(1)
                if len(calls) == 2:                 # the second open of the file's directory is the re-reach
                    d = root / "preflight"
                    os.chmod(d, 0o755)
                    os.rename(d / "preflight.json", d / "preflight.json.old")
                    shutil.copy2(d / "preflight.json.old", d / "preflight.json")
            return real(base, parts, w, keys)
        self.make_aa_list(2, "the context file preflight/preflight.json was replaced while it was hashed",
                          during=mock.patch.object(ecl.ec, "open_dirs", wrapped))
        self.assertEqual(len(calls), 2)

    def test_read2_a_context_directory_replaced_while_hashed_refuses_at_the_keyed_re_reach(self):
        """s7.3 read 2 (B2t not masked): preflight/ replaced by an ordinary directory holding a same-bytes copy while
        the file is hashed. The re-reach must refuse at the directory, held to the lstat's keys (the diagnostic names
        open_dirs' key check), not only later at the leaf's identity."""
        root = self.f.root

        def swap():
            os.chmod(root, 0o755)
            os.rename(root / "preflight", root / "preflight.old")
            (root / "preflight").mkdir()
            shutil.copy2(root / "preflight.old" / "preflight.json", root / "preflight" / "preflight.json")
            os.chmod(root, 0o555)
        self.make_aa_list(2, "changed between pass 1 and the open (the context file preflight/preflight.json)",
                          during=self.while_hashing(swap, b"context preflight/preflight.json"))

    def test_a_fifo_swapped_in_after_the_census_refuses_without_blocking(self):
        p = self.f.root / "logs" / "tee.rc"

        def swap():
            os.chmod(p.parent, 0o755)
            p.unlink()
            os.mkfifo(str(p))
            os.chmod(p.parent, 0o555)

        def alarm(*_):
            raise TimeoutError("the list blocked opening a FIFO")
        old = signal.signal(signal.SIGALRM, alarm)
        signal.alarm(20)
        try:
            self.make_aa_list(2, "the context file logs/tee.rc is not a regular file", during=self.after_census(swap))
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)

    def test_a_context_file_of_another_uid_refuses_before_it_is_read(self):
        ino = os.lstat(self.f.root / "logs" / "tee.rc").st_ino
        real_fstat, real_read = os.fstat, os.read
        reads = []

        def fstat(fd):
            st = real_fstat(fd)
            if st.st_ino != ino:
                return st
            t = list(st)
            t[stat.ST_UID] = st.st_uid + 1
            return os.stat_result(t)

        def read(fd, n):
            if real_fstat(fd).st_ino == ino:
                reads.append(fd)
            return real_read(fd, n)
        with mock.patch.object(ecl.os, "fstat", fstat), mock.patch.object(ecl.os, "read", read):
            self.make_aa_list(2, "the context file logs/tee.rc is not a regular file of this uid with one link")
        self.assertEqual(reads, [])

    def test_a_context_leaf_swapped_for_a_link_after_the_census_refuses_unfollowed(self):
        p = self.f.root / "logs" / "tee.rc"

        def swap():
            os.chmod(p.parent, 0o755)
            body = p.read_bytes()
            p.unlink()
            (self.d / "elsewhere").write_bytes(body)
            os.symlink(str(self.d / "elsewhere"), p)
            os.chmod(p.parent, 0o555)
        self.make_aa_list(2, "symbolic link", during=self.after_census(swap))

    def test_a_hard_linked_receipt_refuses_before_it_is_read(self):
        real = ecl.pinned

        def linked(stage, rel, digest, what):
            if rel.endswith("class-verify.json"):
                os.link(stage + "/" + rel, self.d / "receipt-alias")
            return real(stage, rel, digest, what)
        self.make_aa_list(2, "the report %s/%s/out/class-verify.json is not a regular file of this uid with one link"
                          % (self.f.root, VD), during=mock.patch.object(ecl, "pinned", linked))

    def test_a_fifo_receipt_refuses_without_blocking(self):
        real = ecl.pinned

        def fifo(stage, rel, digest, what):
            if rel.endswith("class-verify.json"):
                os.unlink(stage + "/" + rel)
                os.mkfifo(stage + "/" + rel)
            return real(stage, rel, digest, what)

        def alarm(*_):
            raise TimeoutError("the list blocked opening a FIFO")
        old = signal.signal(signal.SIGALRM, alarm)
        signal.alarm(20)
        try:
            self.make_aa_list(2, "class-verify.json is not a regular file of this uid with one link",
                              during=mock.patch.object(ecl, "pinned", fifo))
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)

    def test_the_specs_are_fenced_and_read_safely(self):
        self.make_aa_list()
        good = (self.d / "specs.json").read_bytes()
        prot = Path(self.protected[0])
        prot.mkdir()
        (prot / "specs.json").write_bytes(good)
        self.make_aa_list(2, "--specs", **{"--specs": str(prot / "specs.json")})
        real = self.d / "real"
        real.mkdir()
        (real / "specs.json").write_bytes(good)
        os.symlink(str(real), self.d / "via")
        self.make_aa_list(2, "is not a directory, or is a symlink (--specs)", **{"--specs": str(self.d / "via" / "specs.json")})
        os.link(real / "specs.json", self.d / "alias.json")
        self.make_aa_list(2, "is not a regular file of this uid with one link", **{"--specs": str(real / "specs.json")})

    def test_the_row_must_name_the_receipts_given(self):
        self.make_aa_list()
        doc = json.loads((self.d / "specs.json").read_text())
        for k, val in (("manifest_sha256", "0" * 64), ("report", str(self.f.root / VD / "out" / "other.json")),
                       ("report_sha256", "2" * 64), ("repeats_sha256", "1" * 64),
                       ("manifest", str(self.f.root / VD / "out" / "other.tsv")),
                       ("repeats", str(self.f.root / VD / "out" / "other-repeats.tsv"))):
            with self.subTest(k=k):
                stale = self.d / ("stale-%s.json" % k)
                d2 = json.loads(json.dumps(doc))
                d2["classes"]["laterals"][k] = val
                stale.write_text(json.dumps(d2))
                self.make_aa_list(2, "the class row's %s is %r" % (k, val), **{"--specs": str(stale)})

    def test_build_refuses_an_unknown_layout_without_argparse(self):
        rc, report = self.verify()
        a = ecl.parse(self.list_argv(report))
        a.layout = "flat"
        with self.roster(), self.assertRaisesRegex(ecl.Refused, "layout 'flat' is not one of"):
            ecl.build(a, self.protected)

    def test_the_arrays_a_list_is_copied_and_a_changed_context_file_fails(self):
        out, _ = self.make_aa_list()
        rows = self.rows(out)
        (self.d / "cfs").mkdir()
        argv = ["--stage", str(self.f.root), "--list", str(out), "--expect-list-sha256", sha(out.read_bytes()),
                "--dest-parent", str(self.d / "cfs"), "--dest-name", "aa", "--cap-bytes", str(1 << 40)]
        with mock.patch("sys.stdout", new_callable=_Buf) as so:
            self.assertEqual(ec.main(argv, protected=self.protected), 0, so.text)
        self.assertIn("ENS-COPY DONE files=%d" % len(rows), so.text)
        dest = self.d / "cfs" / "aa"
        for r in rows:
            self.assertEqual((dest / r[1]).read_bytes(), (self.f.root / r[1]).read_bytes())
        self.assertFalse((dest / "deploy").exists())
        ctx = self.f.root / "first" / "arrays-run.json"       # same size, other bytes: the list's digest catches it
        unlock_tree(self.f.root)
        ctx.write_bytes(ctx.read_bytes().upper())
        lock_tree(self.f.root, self.skip)
        argv[argv.index("--dest-name") + 1] = "aa2"
        with mock.patch("sys.stdout", new_callable=_Buf) as so:
            self.assertEqual(ec.main(argv, protected=self.protected), 1, so.text)
        self.assertIn("not the list's", so.text.strip().split("\n")[-1])


CONTEXT_LAT = ["bound.sha256", "dump.jobid", "main.jobid", "repeat.jobid", "job/sbatch_latredump.sh",
               "dump/dump-run.json", "dump/records/lat_E0.json", "main/main-run.json", "repeat/repeat-run.json",
               "repeat/c-repeat.json", "main/inputs/lat_E0_b-_j-/argv.json", "logs/login.log",
               "logs/enslat_dump_62963094.out", "logs/enslat_main_62963095.out", "logs/enslat_repeat_62963096.out",
               "logs/env-main.log", "tables/latredump.json"]


def relayout_lat(t):
    """§8 run 3's PW shape from the reruns fixture: root/<stem> -> root/main/<stem>; a witness at repeat/<stem>; run
    3's records as context files (t.pins); deploy/ and a verify dir skipped (holding a link and a fifo); then locked."""
    root = t.f.root
    (root / "main").mkdir()
    for row in t.f.rows:
        os.rename(root / row["attempt"], root / "main" / row["attempt"])
        for k in ("done", "product", "side", "column", "attempt"):
            row[k] = "main/" + row[k]
    t.f.write()
    w = t.f.add_member("lat_E0_b-_j-.npz", 0, node="nid00200", attempt="repeat/lat_E0_b-_j-", job="2000",
                       register=False)
    t.repeats = t.f.write_repeats([w])
    t.pins = {}
    for rel in CONTEXT_LAT:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_bytes(("context " + rel).encode())
        t.pins[rel] = sha(("context " + rel).encode())
    for d in ("deploy/wrapper/.git", VD + "/deploy/wrapper"):
        (root / d).mkdir(parents=True)
        (root / d / "f").write_text("x")
    os.symlink("/etc/hosts", root / "deploy" / "wrapper" / "link")
    os.mkfifo(str(root / VD / "fifo"))
    t.skip = ["deploy", VD]
    lock_tree(root, t.skip)


class Latredump(ArraysA):
    """The latredump layout (ibu-chi 6e1a2bcf): ArraysA's PW rules on run 3's shape, attempts <main|repeat>/<endpoint>.
    ArraysA's own tests (task-N paths and wording) are not re-run here; this class's are."""

    def setUp(self):
        Base.setUp(self)
        relayout_lat(self)

    def make_lat_list(self, expect_rc=0, needle=None, during=None, **over):
        return self.make_aa_list(expect_rc, needle, during, **{"--layout": "latredump", **over})

    def test_lat_evidence_context_and_receipts_are_listed(self):
        out, log = self.make_lat_list()
        rows = self.rows(out)
        by = {k: sorted(r[1] for r in rows if r[0] == k) for k in ec.KINDS}
        self.assertEqual(len(by["evidence"]), 4 * 6)
        self.assertTrue(all(re.fullmatch(r"(main/lat_E[0-2]_b-_j-|repeat/lat_E0_b-_j-)/.+", p) for p in by["evidence"]),
                        by["evidence"])
        self.assertEqual(by["context"], sorted(CONTEXT_LAT))
        self.assertEqual(by["rejected"], [])
        self.assertEqual(len(by["receipt"]), 3)
        for kind, rel, size, digest in rows:
            raw = (self.f.root / rel).read_bytes()
            self.assertEqual((sha(raw), len(raw)), (digest, size), rel)
        self.assertIn("skipped (declared, latredump): deploy %s" % VD, log)

    def test_lat_every_attempt_has_the_endpoint_shape_and_none_is_rejected(self):
        real = ecl.v.repeats_rows
        for att in ("main/task-0/lat_E0_b-_j-", "lat_E0_b-_j-", "other/lat_E0_b-_j-", "main/lat.E0", "repeat/"):
            with self.subTest(att=att):
                self.make_lat_list(2, "the attempt %s is not <main|repeat>/<endpoint>" % att,
                                   during=mock.patch.object(ecl.v, "repeats_rows",
                                                            lambda *a, x=att: [dict(r, attempt=x) for r in real(*a)]))
        real_m = ecl.v.manifest_rows

        def rejects_one(*args):
            rows = real_m(*args)
            first = sorted(rows)[0]
            rows[first] = dict(rows[first], rejected=list(rows[first]["rejected"]) + ["main/lat_E0_b-_j--old"])
            return rows
        self.make_lat_list(2, "the latredump layout takes no rejected attempts (main/lat_E0_b-_j--old)",
                           during=mock.patch.object(ecl.v, "manifest_rows", rejects_one))

    def test_lat_the_arrays_a_layout_refuses_run_3s_shape(self):
        self.make_lat_list(2, "is not <main|repeat>/task-N/<name>", **{"--layout": "arrays-a"})

    def test_lat_the_root_is_the_stage(self):
        self.make_lat_list(2, "the latredump layout's --root is the PW itself", **{"--root": str(self.f.root / "main")})

    def test_lat_a_stray_file_refuses(self):
        for rel in ("stray", "main/stray", "main/lat_E0_b-_j-/stray", "repeat/lat_E1_b-_j-/x", "logs/stray.out",
                    "deployx/f", VD + "x/f", "main/deploy/f"):
            with self.subTest(rel=rel):
                self.plant(rel)
                try:
                    self.make_lat_list(2)
                finally:
                    self.unplant(rel)

    def test_lat_a_pinned_context_file_absent_or_changed_refuses(self):
        p = self.f.root / "repeat" / "c-repeat.json"
        unlock_tree(self.f.root)
        p.write_bytes(p.read_bytes().upper())
        lock_tree(self.f.root, self.skip)
        self.make_lat_list(2)

    def test_lat_the_row_must_be_a_latredump_row_with_skips_and_context(self):
        import copy_spec as cs
        self.make_lat_list()
        doc = json.loads((self.d / "specs.json").read_text())
        row = doc["classes"]["laterals"]
        self.assertEqual(cs.row(doc, "laterals", protected=self.protected, stage_root=str(self.f.d))["layout"],
                         "latredump")
        for what, over in (("no skip", {"skip": []}), ("no context", {"context": {}}),
                           ("skip not a list", {"skip": "deploy"}), ("a repeated skip", {"skip": ["deploy", "deploy"]}),
                           ("a .tape context path", {"context": {"a/.tape/b": "0" * 64}})):
            with self.subTest(what):
                bad = {"schema": doc["schema"], "classes": {"laterals": {**row, **over}}}
                with self.assertRaises(cs.Refuse):
                    cs.row(bad, "laterals", protected=self.protected, stage_root=str(self.f.d))
        bad = {"schema": doc["schema"], "classes": {"laterals": {**row, "layout": "latredumps"}}}
        with self.assertRaises(cs.Refuse):
            cs.row(bad, "laterals", protected=self.protected, stage_root=str(self.f.d))

    def test_lat_the_list_is_copied(self):
        out, _ = self.make_lat_list()
        rows = self.rows(out)
        (self.d / "cfs").mkdir()
        argv = ["--stage", str(self.f.root), "--list", str(out), "--expect-list-sha256", sha(out.read_bytes()),
                "--dest-parent", str(self.d / "cfs"), "--dest-name", "lat", "--cap-bytes", str(1 << 40)]
        with mock.patch("sys.stdout", new_callable=_Buf) as so:
            self.assertEqual(ec.main(argv, protected=self.protected), 0, so.text)
        dest = self.d / "cfs" / "lat"
        for r in rows:
            self.assertEqual((dest / r[1]).read_bytes(), (self.f.root / r[1]).read_bytes())
        self.assertFalse((dest / "deploy").exists())


for _n in [n for n in dir(ArraysA) if n.startswith("test_")]:
    setattr(Latredump, _n, None)          # not re-run on this shape (their paths and wording are arrays-a's)
del _n


class NoAtime(Base):
    """Parity note N5: on Linux a python without os.O_NOATIME refuses (no silent fallback to a plain open)."""

    def test_the_copy_and_the_list_refuse_without_o_noatime_on_linux(self):
        out = self.make_list()
        with mock.patch.object(ec, "NEED_NOATIME", True), mock.patch.object(ec, "NOATIME", 0):
            dest, text = self.copy(out, expect_rc=3, needle="no os.O_NOATIME")
            self.assertFalse(dest.exists())
            self.make_list(expect_rc=2, needle="no os.O_NOATIME")
        with mock.patch.object(ec, "NEED_NOATIME", True), mock.patch.object(ec, "NOATIME", 0o1000000):
            ec.require_noatime()                         # the flag present: no refusal
        with mock.patch.object(ec, "NEED_NOATIME", False), mock.patch.object(ec, "NOATIME", 0):
            ec.require_noatime()                         # off Linux (this laptop's tests): no refusal

    def test_need_noatime_is_exactly_linux(self):
        self.assertEqual(ec.NEED_NOATIME, sys.platform.startswith("linux"))
        if sys.platform.startswith("linux"):
            self.assertTrue(ec.NOATIME)


class ArraysARealPW(unittest.TestCase):
    """The universes row pins EXACTLY the real PW's non-attempt files, at the digests the committed receipts give:
    the production fetch's MANIFEST (every file under the PW but deploy/; sha256 under 64 MiB) and, for the one larger
    context file, the table, the producer's own sha256sum line in the first job's log. Attempts come from the PINNED
    manifest and repeats table (the verify fetch), not from the file names."""

    def test_the_universes_pins_are_the_real_pw_files_outside_the_attempts(self):
        run = (HERE.parent / "arrays-a-run-20261211" / "fetch-20261211T051000Z" / "s.out").read_text()
        vfy = (HERE.parent / "verify-arrays-run-20261211" / "fetch-20261211T074107Z" / "s.out").read_text()

        def section(text, name):
            m = re.search(r"^== FILE %s sha256=\S+ bytes=(\d+)\n" % re.escape(name), text, re.M)
            return text[m.end():m.end() + int(m.group(1))]

        def attempts(text, col):
            lines = [l.split("\t") for l in text.splitlines() if l and not l.startswith("#")]
            return {r[lines[0].index(col)] for r in lines[1:]}
        att = attempts(section(vfy, "out/class-manifest.tsv"), "attempt")
        self.assertEqual(len(att), 175)
        att |= attempts(section(vfy, "out/class-repeats.tsv"), "attempt")
        self.assertEqual(len(att), 186)
        man = {}
        for l in run[run.index("== MANIFEST"):].splitlines()[1:]:
            t = l.split("\t")
            if len(t) == 3:
                man[t[2]] = t[0]
        self.assertEqual(len(man), 1569)
        rest = {p: h for p, h in man.items() if not any(p.startswith(a + "/") for a in att)}
        self.assertEqual((len(man) - len(rest), len(rest)), (1116, 453))
        pw = "/pscratch/sd/j/josephrb/ensemble-arraysa-universes-20261211T033148Z"
        table = set(re.findall(r"^([0-9a-f]{64})  %s/first/table/of_inputs_5d\.table\.npz$" % re.escape(pw), run, re.M))
        self.assertEqual(len(table), 1)
        self.assertEqual(rest.pop("first/table/of_inputs_5d.table.npz"), "size-only")
        rest["first/table/of_inputs_5d.table.npz"] = table.pop()
        row = json.loads((HERE / "copy-specs.json").read_text())["classes"]["universes"]
        self.assertEqual(row["context"], rest)
        self.assertEqual(row["skip"], ["deploy", "verify-20261211T071438Z"])
        self.assertNotIn("deploy", {p.split("/")[0] for p in man})

class Files(unittest.TestCase):
    """The `files` layout (the 139 inputs with no copy anywhere, the director 2026-12-11): the stage is ANOTHER lane's
    directory, so there is no census; exactly the row's pinned files are listed, each at its pinned sha256 and size,
    and the copy takes only those."""
    KLASS = "inputs139"
    PINS = {"bank_v2/cv.npz": b"cv " * 1000, "bank_detector_v2/A_denom_nd.npy": b"denom",
            "bank_detector_v2/B_denom_nd.npy": b"denom"}
    OTHERS = {"bank_v2/other.npy": b"not ours", "bank_detector_v2/A.npy": b"not ours", "of_inputs.npz": b"x",
              "stray-dir/f": b"y"}

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="enscopy-files-")).resolve()
        self.stage = self.d / "eav" / "out"
        for rel, body in {**self.PINS, **self.OTHERS}.items():
            (self.stage / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.stage / rel).write_bytes(body)
        os.mkfifo(self.stage / "a-fifo")                 # not pinned: never looked at (no census)
        self.protected = [str(self.d / ("protected-%02d" % i)) for i in range(36)]
        self.row = {"layout": "files", "skip": [],
                    "context": {rel: {"sha256": sha(b), "size": len(b)} for rel, b in self.PINS.items()},
                    "stage": str(self.stage), "root": str(self.stage), "manifest": None, "manifest_sha256": None,
                    "report": None, "report_sha256": None, "repeats": None, "repeats_sha256": None,
                    "dest_name": "inputs139-x", "cap_bytes": 1 << 30, "hpss_dir": "/home/j/josephrb/e",
                    "archive_name": "x", "tl": {"list": "00:30:00", "copy": "01:00:00", "hpss": "01:00:00"}}

    def tearDown(self):
        shutil.rmtree(self.d)

    def specs(self):
        f = self.d / "specs.json"
        f.write_text(json.dumps({"schema": "ensemble-copy-specs/1", "classes": {self.KLASS: self.row}}))
        return f

    def argv(self, **over):
        f = self.specs()
        args = {"--class": self.KLASS, "--layout": "files", "--specs": str(f), "--expect-specs-sha256": sha(f.read_bytes()),
                "--stage-root": str(self.d), "--stage": str(self.stage), "--root": str(self.stage),
                "--out": str(self.d / "list.tsv")}
        args.update(over)
        return [x for k, val in args.items() if val is not None for x in (k, val)]

    def make(self, expect_rc=0, needle=None, **over):
        out = self.d / "list.tsv"
        if out.exists():
            out.unlink()
        with mock.patch("sys.stderr", new_callable=_Buf) as err, mock.patch("sys.stdout", new_callable=_Buf) as so:
            got = ecl.main(self.argv(**over), protected=self.protected)
        self.assertEqual(got, expect_rc, err.text)
        if needle:
            self.assertIn(needle, err.text)
        return (out if got == 0 else None), so.text

    def test_exactly_the_pinned_files_are_listed_and_copied(self):
        out, log = self.make()
        doc = json.loads(self.specs().read_text())
        self.assertEqual(sha(out.read_bytes()), ecl.copy_spec.row(doc, self.KLASS, self.protected, str(self.d))[
            "files_list_sha256"])                         # the list IS the row's canonical list (read 1 M1)
        rows = ec.parse_list(out.read_bytes())
        self.assertEqual(rows, sorted(("context", rel, len(b), sha(b)) for rel, b in self.PINS.items()))
        self.assertNotIn("skipped", log)
        (self.d / "cfs").mkdir()
        argv = ["--stage", str(self.stage), "--list", str(out), "--expect-list-sha256", sha(out.read_bytes()),
                "--dest-parent", str(self.d / "cfs"), "--dest-name", "inputs139-x", "--cap-bytes", str(1 << 30)]
        with mock.patch("sys.stdout", new_callable=_Buf) as so:
            self.assertEqual(ec.main(argv, protected=self.protected), 0, so.text)
        self.assertIn("ENS-COPY DONE files=3 ", so.text)
        dest = self.d / "cfs" / "inputs139-x"
        got = sorted(str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file())
        self.assertEqual(got, sorted(list(self.PINS) + ["COPY-RECORD.json", "COPY.SHA256SUMS"]))
        for rel, body in self.PINS.items():
            self.assertEqual((dest / rel).read_bytes(), body)

    def test_a_pinned_file_absent_resized_or_at_other_bytes_refuses(self):
        cv = self.stage / "bank_v2" / "cv.npz"
        body = cv.read_bytes()
        cv.write_bytes(body + b"!")
        self.make(2, "is %d bytes, not the row's %d" % (len(body) + 1, len(body)))
        cv.write_bytes(body.upper())                       # same size, other bytes
        self.make(2, "the context file bank_v2/cv.npz is %s, not the row's" % sha(body.upper()))
        cv.unlink()
        self.make(2, "the pinned file bank_v2/cv.npz")

    def test_a_linked_pinned_file_or_directory_refuses(self):
        cv = self.stage / "bank_v2" / "cv.npz"
        real = self.d / "elsewhere-cv.npz"
        real.write_bytes(cv.read_bytes())
        cv.unlink()
        cv.symlink_to(real)
        self.make(2, "is not a regular file")
        cv.unlink()
        os.link(real, cv)                                 # a hard link: nlink 2
        self.make(2, "is not a regular file of this uid with one link")
        cv.unlink()
        shutil.copyfile(real, cv)
        det = self.stage / "bank_detector_v2"
        det.rename(self.d / "det-real")
        det.symlink_to(self.d / "det-real")
        self.make(2, "is not a directory, or is a symlink")

    def test_a_pin_or_stage_related_to_a_protected_path_refuses(self):
        self.protected[0] = str(self.stage / "bank_v2")          # a protected tree inside the stage
        with mock.patch.object(ecl, "read_own", side_effect=AssertionError("the specs were read")):
            self.make(2, "FENCE: --stage %s is ABOVE protected %s" % (self.stage, self.protected[0]))
        self.protected[0] = str(self.d / "eav")                  # the stage inside a protected tree
        self.make(2, "FENCE: --stage %s is UNDER protected" % self.stage)

    def watched(self, link, **over):
        """make() while recording every path lstat'd, stat'd, opened or resolved: none may lie beyond ``link``."""
        seen, real = [], {n: getattr(os, n) for n in ("lstat", "stat", "open")}
        real_rp = os.path.realpath

        def wrap(name):
            def f(p, *a, **k):
                seen.append(str(p))
                return real[name](p, *a, **k)
            return f

        def rp(p, *a, **k):
            seen.append(str(p))
            return real_rp(p, *a, **k)
        with mock.patch.object(os, "lstat", wrap("lstat")), mock.patch.object(os, "stat", wrap("stat")), \
                mock.patch.object(os, "open", wrap("open")), mock.patch.object(os.path, "realpath", rp):
            got = self.make(**over)
        beyond = [p for p in seen if p.startswith(str(link) + "/")]
        self.assertEqual(beyond, [], "looked up through the link %s" % link)
        return got

    def test_nothing_is_looked_up_through_a_link_into_a_protected_tree(self):         # read 1 (files) B1
        self.protected[0] = str(self.d / "protected-00")
        link = self.stage / "bank_v2"
        link.rename(self.protected[0])
        link.symlink_to(self.protected[0])
        self.watched(link, expect_rc=2, needle="is not a directory, or is a symlink")
        link.unlink()
        Path(self.protected[0]).rename(link)
        eav = self.d / "eav"                                     # a link on the stage's own chain
        eav.rename(self.d / "eav-real")
        eav.symlink_to(self.d / "eav-real")
        self.watched(eav, expect_rc=2, needle="is not a directory, or is a symlink")

    def test_a_pinned_fifo_refuses_without_blocking(self):
        cv = self.stage / "bank_v2" / "cv.npz"
        cv.unlink()
        os.mkfifo(cv)

        def alarm(*_):
            raise TimeoutError("blocked")
        old = signal.signal(signal.SIGALRM, alarm)
        signal.alarm(20)
        try:
            self.make(2, "the pinned file bank_v2/cv.npz is not a regular file")
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old)

    def test_receipts_or_a_root_other_than_the_stage_refuse(self):
        self.make(2, "takes no manifest, report or repeats", **{"--manifest": str(self.stage / "of_inputs.npz")})
        self.make(2, "takes no manifest, report or repeats", **{"--expect-report-sha256": "a" * 64})
        self.make(2, "--root is the stage itself", **{"--root": str(self.stage / "bank_v2")})
        self.make(2, "lies inside --root", **{"--out": str(self.stage / "list.tsv")})
        self.assertFalse((self.stage / "list.tsv").exists())

    def test_the_row_must_be_the_bound_files_row_for_these_arguments(self):
        self.make(2, "not the bound", **{"--expect-specs-sha256": "0" * 64})
        self.row["stage"] = self.row["root"] = str(self.d / "eav")
        self.make(2, "layout, stage and root are not")
        self.row["stage"] = self.row["root"] = str(self.stage)
        self.make(2, "not a class name", **{"--class": "Inputs139;x"})
        self.make(2, "not a class name", **{"--class": "Inputs139"})    # its slug WOULD reach the row
        self.make(2, "no row for class", **{"--class": "inputs140"})

    def test_a_pinned_file_edited_while_it_is_hashed_refuses(self):
        real_read = os.read
        cv = self.stage / "bank_v2" / "cv.npz"
        hit = []
        # backdate the mtime: on a coarse-clock filesystem (ext4 on the hub VM) an edit within the same tick as the
        # file's creation leaves mtime/ctime unchanged, and this test flaked at main (3 of 8 full-suite runs, 12-13)
        old = os.stat(cv).st_mtime_ns - 10 ** 10
        os.utime(cv, ns=(old, old))

        def read(fd, n):
            b = real_read(fd, n)
            if b and not hit and os.fstat(fd).st_ino == os.lstat(cv).st_ino:
                hit.append(1)
                with open(cv, "r+b") as fh:
                    fh.write(b"X")
            return b
        with mock.patch.object(ecl.os, "read", read):
            self.make(2, "changed while it was hashed")

    def test_the_other_layouts_still_need_their_receipts(self):
        a = ecl.parse(self.argv(**{"--layout": "reruns"}))
        with self.assertRaisesRegex(ecl.Refused, "the reruns layout needs --manifest"):
            ecl.build(a, self.protected)
        a = ecl.parse(self.argv(**{"--layout": "arrays-a", "--manifest": "/m", "--expect-manifest-sha256": "a" * 64}))
        with self.assertRaisesRegex(ecl.Refused, "the arrays-a layout needs --report"):
            ecl.build(a, self.protected)


if __name__ == "__main__":
    unittest.main()
