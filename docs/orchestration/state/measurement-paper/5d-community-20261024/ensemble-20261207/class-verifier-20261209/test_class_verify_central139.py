"""Tests of class_verify_central139.py on fixture runs written by the data wrapper's own publish_verdict
(test_ensemble_class_verify.Fixture), packed into fixture fetches. RealPins checks the committed files' pins.

    python3 -B test_class_verify_central139.py
"""
import base64
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import class_verify_central139 as c  # noqa: E402
import test_ensemble_class_verify as t  # noqa: E402

v = c.v
REF = c.sha(f"reference {c.MEMBER}".encode())
RUN = {"mode": "reproduction", "definition": "139", "data_classes": [c.CLASS]}


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="central139-"))
        self.addCleanup(shutil.rmtree, self.d)
        self.nodes = {c.MAIN: "nid1", c.REPEAT: "nid2"}
        self.jobs, self.changes, self.i = dict(c.JOBS), {}, {c.MAIN: 0, c.REPEAT: 0}
        self.ref, self.release = REF, "e" * 64
        self.n = 0

    def tsv(self, name, ref):
        row = dict.fromkeys(v.ROSTER_COLUMNS, "x")
        row.update(ensemble=c.CLASS, content=v.ROSTER_CONTENT, file_name=c.MEMBER, sha256=ref)
        p = self.d / name
        p.write_text("\t".join(v.ROSTER_COLUMNS) + "\n" + "\t".join(row[k] for k in v.ROSTER_COLUMNS) + "\n")
        return p, c.sha(p.read_bytes())

    def make(self, edit=None):
        """The two runs, the two fetches, the rosters and the --src files."""
        self.roster, self.roster_sha = self.tsv("roster.tsv", self.ref)
        self.rel, self.rel_sha = self.tsv("release.tsv", self.release)
        fx = object.__new__(t.Fixture)
        fx.d, fx.klass, fx.kind, fx.mode, fx.side_changes = self.d, c.CLASS, "A", "reproduction", {}
        fx.code, fx.root, fx.rows, fx.roster_rows = t.data.wrapper_code_digests(), self.d / "pw", [], []
        fx.root.mkdir()
        for a in (c.MAIN, c.REPEAT):
            fx.record_changes = {**RUN, "roster_sha256": self.roster_sha, **self.changes.get(a, {})}
            fx.add_member(c.MEMBER, self.i[a], node=self.nodes[a], attempt=a, job=self.jobs[a], register=False)
        if edit:
            edit(fx.root)
        self.pw = fx.root
        out = b"noise\n"
        for a in (c.MAIN, c.REPEAT):
            for n in c.RECORDS:
                raw = (fx.root / a / n).read_bytes()
                out += f"== FILE /x/{a}/{n} sha256={c.sha(raw)} bytes={len(raw)}\n".encode() + raw + b"\n"
        (self.d / "fetch").write_bytes(out)
        raw = (fx.root / c.MAIN / c.PRODUCT).read_bytes()
        b64 = base64.encodebytes(raw)
        (self.d / "cmodel").write_bytes(f"== FILE 139 c.npz sha256={c.sha(raw)} bytes={len(raw)}\n".encode() + b64 + b"== END\n")
        self.src = [fx.root / c.MAIN / c.SIDE, fx.root / c.MAIN / c.COLUMN, fx.root / c.REPEAT / c.PRODUCT]

    def run_it(self, *flags, src=None, **patch):
        self.n += 1
        self.out, self.root = self.d / f"out{self.n}", self.d / f"root{self.n}"
        pins = {"FETCH": self.d / "fetch", "CMODEL": self.d / "cmodel", "ROSTER": self.roster}
        pins.update({k + "_SHA": c.sha(p.read_bytes()) for k, p in list(pins.items())})
        pins.update(patch)
        argv = ["--root", str(self.root), "--out", str(self.out), *flags]
        for s in self.src if src is None else src:
            argv += ["--src", str(s)]
        so, se = io.StringIO(), io.StringIO()
        with mock.patch.multiple(c, **pins), mock.patch.multiple(v, ROSTER=self.rel, ROSTER_SHA=self.rel_sha), \
                contextlib.redirect_stdout(so), contextlib.redirect_stderr(se):
            rc = c.main(argv)
            self.assertEqual((v.ROSTER, v.ROSTER_SHA), (self.rel, self.rel_sha), "the frozen roster is put back")
        self.said, self.err = so.getvalue(), se.getvalue()
        p = self.out / "class-verify.json"
        self.report = json.loads(p.read_text()) if p.exists() else None
        return rc

    def refused(self, why, *a, **k):
        self.assertEqual(self.run_it(*a, **k), 2, self.said + self.err)
        self.assertIn(why, self.err)
        self.assertIsNone(self.report)


class Passes(Case):
    def test_with_the_repeat_as_witness(self):
        self.make()
        self.assertEqual(self.run_it(), 0, self.err)
        self.assertEqual(self.said, "CENTRAL139 PASS: C-COMPLETE 1/1, C-REPEAT PASS (1 witness compared); "
                                    "main on nid1, repeat on nid2\n")
        r, x = self.report, self.report["central139"]
        self.assertEqual((r["schema"], r["class"], r["C-COMPLETE"]["pass"], r["C-REPEAT"]["pass"]),
                         ("ensemble-class-verify/1", c.CLASS, True, True))
        self.assertEqual(r["roster"]["sha256"], self.roster_sha)
        self.assertEqual(r["manifest"]["sha256"], c.sha((self.out / "class-manifest.tsv").read_bytes()))
        self.assertEqual((x["witness_given"], x["witnesses_passed"], x["repeat_on_a_different_node"]), (True, 1, True))
        self.assertEqual(x["main"], {"attempt": "main/r1", "slurm_job": "63016699", "node": "nid1"})
        self.assertEqual(x["repeat"], {"attempt": "repeat/r1", "slurm_job": "63016700", "node": "nid2"})
        self.assertEqual(x["main_run_copies_used_for_the_repeat"],
                         {k: c.sha((self.pw / c.MAIN / k).read_bytes()) for k in (c.SIDE, c.COLUMN)})
        self.assertIn("recorded sha256s", x["why_copies"])
        self.assertEqual(sorted(x["sources"].values()),
                         sorted([c.sha((self.d / "fetch").read_bytes()), c.sha((self.d / "cmodel").read_bytes()),
                                 self.roster_sha]))

    def test_the_manifest_is_one_full_row_with_plain_paths(self):
        self.make()
        self.assertEqual(self.run_it(), 0, self.err)
        lines = (self.out / "class-manifest.tsv").read_text().split("\n")
        self.assertEqual((lines[0], lines[1], len(lines), lines[3]),
                         ("# ensemble-class-manifest/2", "\t".join(v.MANIFEST_COLUMNS), 4, ""))
        row = dict(zip(v.MANIFEST_COLUMNS, lines[2].split("\t")))
        self.assertTrue(all(row.values()))
        self.assertEqual((row["member"], row["reference_sha256"], row["attempt"]), (c.MEMBER, REF, "main/r1"))
        for k in ("done", "product", "side", "column"):
            self.assertTrue(row[k].startswith("main/r1/"))
            self.assertEqual(c.sha((self.root / row[k]).read_bytes()), row[k + "_sha256"])

    def test_without_the_repeat_only_with_the_flag_and_it_says_so(self):
        self.make()
        self.refused("would compare 0 witnesses", src=self.src[:2])
        self.assertFalse(self.root.exists() or self.out.exists())
        self.assertEqual(self.run_it("--allow-no-witness", src=self.src[:2]), 0, self.err)
        self.assertIn("C-REPEAT PASS (0 witnesses, nothing compared)", self.said)
        x = self.report["central139"]
        self.assertEqual((x["witness_given"], x["witnesses_passed"], x["main_run_copies_used_for_the_repeat"], x["why_copies"]),
                         (False, 0, {}, None))
        self.assertFalse((self.root / c.REPEAT).exists() or (self.out / "class-repeats.tsv").exists())

    def test_the_flag_does_not_drop_a_witness_that_is_given(self):
        self.make()
        self.assertEqual(self.run_it("--allow-no-witness"), 0, self.err)
        self.assertIn("1 witness compared", self.said)


class Fails(Case):
    def test_a_repeat_on_the_main_runs_node_fails_and_is_reported(self):
        self.nodes[c.REPEAT] = "nid1"
        self.make()
        self.assertEqual(self.run_it(), 3, self.err)
        self.assertIn("CENTRAL139 FAIL: C-COMPLETE 1/1, C-REPEAT FAIL (its witness was compared or refused, and "
                      "did not pass)", self.said)
        self.assertIn("own node", self.said)
        x = self.report["central139"]
        self.assertEqual((x["witness_given"], x["witnesses_passed"], x["repeat_on_a_different_node"]), (True, 0, False))

    def test_a_repeat_whose_product_differs_fails_and_is_not_called_uncompared(self):
        """The comparison ran and failed: the verdict line must not say that nothing was compared (outside read, D3)."""
        self.make()
        with mock.patch.object(v.common, "check_rerun", lambda *a, **k: {"pass": False, "why": "planted"}):
            self.assertEqual(self.run_it(), 3, self.err)
        self.assertIn("C-COMPLETE 1/1, C-REPEAT FAIL (its witness was compared or refused, and did not pass)", self.said)
        self.assertNotIn("nothing compared", self.said)
        self.assertEqual(self.report["central139"]["witnesses_passed"], 0)

    def test_a_verifier_that_passes_with_nothing_compared_is_refused(self):
        self.make()
        real = v.c_repeat
        with mock.patch.object(v, "c_repeat", lambda *a, **k: {**real(*a, **k), "witnesses": [], "pass": True}):
            self.refused("passed with 0 passing witnesses, not 1")

    def test_a_member_that_does_not_verify_fails(self):
        def drop_column_from_sums(root):
            p = root / c.MAIN / "SHA256SUMS"
            p.write_text("".join(x for x in p.read_text().splitlines(True) if "columns" not in x))
            q = root / c.MAIN / "ensemble_data.done"
            q.write_text(json.dumps({**json.loads(q.read_text()), "sha256sums_sha256": c.sha(p.read_bytes())}))
        self.make(drop_column_from_sums)
        self.assertEqual(self.run_it(), 3, self.err)
        self.assertIn("CENTRAL139 FAIL: C-COMPLETE 0/1", self.said)
        self.assertEqual(self.run_it("--allow-no-witness", src=self.src[:2]), 3, self.err)
        self.assertIn("C-COMPLETE 0/1, C-REPEAT PASS (0 witnesses, nothing compared)", self.said)


class Refusals(Case):
    def test_a_run_that_is_not_the_recorded_one(self):
        for a in (c.MAIN, c.REPEAT):
            for key, bad in (("slurm_job", "1"), ("mode", "reference-free"), ("definition", "135"),
                             ("data_classes", ["C_stat set A"]), ("reference_sha256", "f" * 64),
                             ("roster_sha256", "f" * 64), ("node", "")):
                with self.subTest(run=a, key=key):
                    shutil.rmtree(self.d / "pw", ignore_errors=True)
                    self.changes = {a: {key: bad}}
                    self.make()
                    self.refused("names no node" if key == "node" else f"{a}: run.json is not the recorded run's: "
                                                                       f"{{'{key}'")

    def test_a_run_record_whose_verdict_alone_is_fail(self):
        """The done marker says PASS and every digest is rebuilt, so only the run record's own verdict is wrong."""
        for a in (c.MAIN, c.REPEAT):
            def edit(root):
                run, sums, done = (root / a / n for n in c.RECORDS[:1] + ("SHA256SUMS", "ensemble_data.done"))
                old = c.sha(run.read_bytes())
                run.write_text(json.dumps({**json.loads(run.read_text()), "verdict": "FAIL"}))
                new = c.sha(run.read_bytes())
                self.assertEqual(sums.read_text().count(old), 1)
                sums.write_text(sums.read_text().replace(old, new))
                d = json.loads(done.read_text())
                self.assertEqual(d["verdict"], "PASS")
                d["products"]["run.json"], d["sha256sums_sha256"] = new, c.sha(sums.read_bytes())
                done.write_text(json.dumps(d))
            with self.subTest(run=a):
                shutil.rmtree(self.d / "pw", ignore_errors=True)
                self.make(edit)
                self.refused(f"{a}: run.json is not the recorded run's: {{'verdict': 'FAIL'}}")
                self.refused(f"{a}: run.json is not the recorded run's: {{'verdict': 'FAIL'}}", "--allow-no-witness",
                             src=self.src[:2])

    def test_the_done_marker(self):
        def edit(**ch):
            def go(root):
                q = root / c.MAIN / "ensemble_data.done"
                d = json.loads(q.read_text())
                d["products"].update(ch.pop("products", {}))
                q.write_text(json.dumps({**d, **ch}))
            return go
        for ch, why in (({"verdict": "FAIL"}, "not a passing one"), ({"products": {"extra": "a" * 64}}, "not a passing one"),
                        ({"products": {"run.json": "a" * 64}}, "does not name its own"),
                        ({"sha256sums_sha256": "a" * 64}, "does not name its own")):
            with self.subTest(why=why, ch=str(ch)):
                shutil.rmtree(self.d / "pw", ignore_errors=True)
                self.make(edit(**ch))
                self.refused(why)

    def test_a_repeat_with_another_side_file(self):
        self.i[c.REPEAT] = 1
        self.make()
        self.refused("not the main run's bit for bit")

    def test_a_repeat_whose_side_file_or_column_alone_differs(self):
        for k in (c.SIDE, c.COLUMN):
            def edit(root):
                q = root / c.REPEAT / "ensemble_data.done"
                d = json.loads(q.read_text())
                d["products"][k] = "a" * 64
                q.write_text(json.dumps(d))
            with self.subTest(k=k):
                shutil.rmtree(self.d / "pw", ignore_errors=True)
                self.make(edit)
                self.refused("not the main run's bit for bit")

    def test_sources(self):
        self.make()
        stray = self.d / "stray.npz"
        stray.write_bytes(b"x")
        self.refused("which neither run lists", src=[*self.src, stray])
        self.refused("no --src is the main run's ['product/ensemble-union", src=self.src[1:])
        self.refused("no --src is the main run's ['product/ensemble-columns", src=[self.src[0], self.src[2]])

    def test_a_refusal_inside_the_verifier_puts_the_roster_back(self):
        self.make()
        with mock.patch.object(v, "verify", side_effect=v.Refused("planted")):
            self.refused("planted")                     # run_it checks the frozen roster after every run

    def test_a_product_or_reference_the_135_release_lists(self):
        self.make()
        for d in (REF, c.sha((self.pw / c.MAIN / c.PRODUCT).read_bytes()), c.sha(self.src[2].read_bytes())):
            with self.subTest(d=d):
                self.release = d
                self.rel, self.rel_sha = self.tsv("release.tsv", d)
                self.refused("the 135 release lists")

    def test_the_roster_must_hold_this_member_alone(self):
        self.make()
        raw = self.roster.read_text()
        self.roster.write_text(raw + raw.split("\n")[1].replace(c.MEMBER, "data_b1_j101.npz") + "\n")
        self.refused("not data_b-_j-.npz alone")

    def test_each_committed_file_is_pinned(self):
        self.make()
        for k, what in (("FETCH_SHA", "the refree leg's fetch"), ("CMODEL_SHA", "the main product's fetch"),
                        ("ROSTER_SHA", "the 139 roster")):
            with self.subTest(k=k):
                self.refused(what, **{k: "0" * 64})
                self.assertFalse(self.root.exists(), "refused before anything is written")

    def test_fetch_blocks(self):
        self.make()
        f = self.d / "fetch"
        raw = f.read_bytes()
        f.write_bytes(raw + raw[raw.index(b"== FILE"):])
        self.refused("2 blocks for main/r1/run.json")
        f.write_bytes(raw.replace(b'"slurm_job": "63016699"', b'"slurm_job": "63016698"', 1))
        self.refused("not at its header's sha256")
        f.write_bytes(raw)
        g = self.d / "cmodel"
        b = g.read_bytes()
        g.write_bytes(b + b)
        self.refused("has 2 files at")
        g.write_bytes(b.replace(b"UEsD", b"UEsE", 1))
        self.refused("file is not at")

    def test_an_existing_directory_is_never_written(self):
        self.make()
        for k in ("root", "out"):
            p = self.d / f"{k}{self.n + 1}"
            p.mkdir()
            self.refused("exists")
            self.assertEqual(list(p.iterdir()), [])
            self.assertFalse((self.root if k == "out" else self.out).exists(), "the other one is not made")


class RealPins(unittest.TestCase):
    def test_the_committed_files_and_what_they_say(self):
        ref = v.roster_members(v.pinned(c.ROSTER, c.ROSTER_SHA, "roster"), c.CLASS)
        self.assertEqual(list(ref), [c.MEMBER])
        fetch = v.pinned(c.FETCH, c.FETCH_SHA, "fetch")
        m, r = (c.run_of(fetch, a, ref[c.MEMBER]) for a in (c.MAIN, c.REPEAT))
        # ../central139-20261222/README.md's table: the nodes and the main run's four files
        self.assertEqual((m["node"], r["node"]), ("nid008209", "nid008596"))
        self.assertEqual([m["files"][c.PRODUCT], m["files"][c.COLUMN], m["files"][c.SIDE], c.sha(m["raw"]["run.json"])],
                         ["91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365",
                          "db5882b8e6c20e6b36ee62fde9845341374f8a79b062975aea715944800b1bb5",
                          "72568b595bf1690927a43d725b6acce44bd3456c27e14df75015113bf68fad16",
                          "30f564ee0c891ce68fb35cd3c82fd43b054f3154a2a7f86e65201516e1b0f8b9"])
        self.assertEqual([m["files"][k] == r["files"][k] for k in (c.SIDE, c.COLUMN, c.PRODUCT)], [True, True, False])
        self.assertEqual(c.sha(c.packed(v.pinned(c.CMODEL, c.CMODEL_SHA, "cmodel"), m["files"][c.PRODUCT])),
                         m["files"][c.PRODUCT])


if __name__ == "__main__":
    unittest.main()
