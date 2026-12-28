#!/usr/bin/env python3
"""Tests of the runs in which only some statistical streams vary (fv_member.py --vary, fv_batch.py streams:A-B), on made-up events with version 2's own
unfolding programs (needs lightgbm and ROOT; no real input, no NERSC).

    python3 -I -B test_fv_split.py

The login step asks for "OK" with nothing skipped."""
import contextlib
import importlib.util
import io
import json
import sys
import tarfile
import unittest
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_fv_five as T  # noqa: E402

FB, FV, common = T.FB, T.FV, T.common
import s5n_pseudo  # noqa: E402

KEYS = {"data": ("obs_counts",), "simulation": ("w_truth", "w_reco"), "background": ("tmpl_w",)}


@unittest.skipUnless(importlib.util.find_spec("lightgbm"), "no lightgbm")
class Split(T.Five):
    """test_fv_five.py's made-up file and helpers; that file's own tests don't run again here."""
    def argv(self, out, pair="3:103"):
        return [*self.common_argv(out), "--construction", "data", f"--pairs={pair}", "--estimator-seed", "42", "--tag", "data"]

    def run_member(self, name, vary=None, variables=T.FIVE, writer="s5p_numerics", argv=None, extra=()):
        rec = self.d / name / "record.json"
        rec.parent.mkdir()
        rc = T.quiet(FV.main, ["run", "--variables", variables, "--writer", writer, "--record", str(rec), "--released", str(self.released), "--expect-released-sha256", T.sha(self.released),
                               *(["--vary", vary] if vary else []), *extra, "--", *(argv or self.argv(self.d / name / "out"))])
        return rc, json.loads(rec.read_text())

    def plain_program(self, argv):
        with T.s5c_unfold.completeness_forwarding():                # as in version 2's runs of the replicas
            self.assertEqual(T.quiet(T.s5p_numerics.main, argv), 0)

    def by_hand(self, name, streams):
        """The plain program with a replica put together here: the joint one, with the central arrays of every other stream."""
        joint = s5n_pseudo.bootstrap_replica

        def drawn(exp, b):
            return joint(exp, b) | {k: exp[k] for s, keys in KEYS.items() if s not in streams for k in keys}
        s5n_pseudo.bootstrap_replica = drawn
        try:
            self.plain_program(self.argv(self.d / name))
        finally:
            s5n_pseudo.bootstrap_replica = joint
        return FV.sha(np.load(next((self.d / name).iterdir()))["xsec_flat"])

    def test_each_choice_against_the_plain_program(self):
        self.plain_program(self.argv(self.d / "joint"))          # version 2's writer as it is
        plain = FV.sha(np.load(next((self.d / "joint").iterdir()))["xsec_flat"])
        seen = {FV.sha(self.plain)}
        for vary in ("data,simulation,background", "data", "simulation,background"):
            rc, r = self.run_member(vary, vary)
            self.assertEqual((rc, r["verdict"], r["weights"], r["replica"]), (0, "PASS", None, {"paired_with_five_variables": True, "replica": 3, "varied": vary.split(",")}))
            self.assertEqual(r["xsec_sha256"], plain if vary.count(",") == 2 else self.by_hand(f"hand-{vary}", vary.split(",")))
            self.assertNotIn(r["xsec_sha256"], seen)
            seen.add(r["xsec_sha256"])
            self.assertIn("part_replica.py", r["code_sha256"])
            self.assertTrue(all((self.d / vary / f"record.{x}.npz").is_file() for x in ("union", "added")))
        self.assertEqual(list(self.store.iterdir()), [])

    def test_what_is_refused(self):
        bank = self.variation(self.d / "v")
        for i, k in enumerate(({"vary": "data", "extra": ("--weights-dir", str(self.store))}, {"vary": "data", "variables": "pt,pz"}, {"vary": "data", "writer": "s5p_universe", "argv": bank},
                               {"vary": "data", "argv": self.central(self.d / "c")})):
            with self.assertRaisesRegex(FV.Stop, "--vary is for a replica"):
                self.run_member(f"r{i}", **k)
        with self.assertRaises(ValueError):
            self.run_member("name", "both")

    def rows(self, known):
        shared = json.dumps([["--npz", str(self.f), T.sha(self.f)], ["--bkg", str(self.b), T.sha(self.b)]])
        rest = [shared, "[]", json.dumps([str(self.released), T.sha(self.released)])]
        base = ["--config", "R", "--iters", "2", "--threads", "1", "--construction", "data", "--estimator-seed", "42", "--tag", "data"]
        check = ["check", "five-check", "1", "s5p_numerics", T.FIVE, "0", "1e-3", json.dumps({"weights": False, "xsec": known}), *rest, json.dumps([*base, "--pairs=1:101"]), "null"]
        return [check, *([f"{n}_b{{B}}_j{{J}}", "part", "0", "s5p_numerics", T.FIVE, "0", "1e-3", json.dumps({"weights": False, "xsec": None}), *rest, json.dumps([*base, "--pairs={B}:{J}"]), json.dumps(v)]
                         for n, v in (("data", ["data"]), ("simulation", ["simulation", "background"])))]

    def batch_split(self, rows, select, cols=None, member=None):
        for x in ("out", "mem"):
            (self.d / x).mkdir(exist_ok=True)
        runs = self.d / "runs.tsv"
        runs.write_text("\n".join("\t".join(r) for r in [cols or [*FB.COLUMNS, "vary"], *rows]) + "\n")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = FB.main(["--runs", str(runs), "--select", select, "--part", "0/1", "--out", str(self.d / "out"), "--store", str(self.store), "--lanes", "2", "--last-start", "900", "--memory", str(self.d / "mem"),
                          "--launcher-json", "[]", "--poll", "0.05", *(["--member", str(member)] if member else [])])
        return rc, {x.split("\t")[0]: x.split("\t")[2] for x in (self.d / "out/part-0.tsv").read_text().splitlines()[1:]}

    def test_a_batch(self):
        rc, got = self.batch_split(self.rows(None), "streams:3-4")
        self.assertEqual((rc, got), (0, {f"{n}_b{b}_j{b + 100}": "PASS" for b in (3, 4) for n in ("data", "simulation")}))
        self.assertEqual(list(self.store.iterdir()), [])
        with tarfile.open(self.d / "out/part-0.tar") as t:
            r = {n: json.loads(t.extractfile(f"{n}/record.json").read()) for n in got}
        for b in (3, 4):
            self.assertEqual([r[f"{n}_b{b}_j{b + 100}"]["replica"]["varied"] for n in ("data", "simulation")], [["data"], ["simulation", "background"]])
            self.assertEqual([r[f"{n}_b{b}_j{b + 100}"]["replica"]["replica"] for n in ("data", "simulation")], [b, b])
        self.assertEqual(r["data_b3_j103"]["xsec_sha256"], self.by_hand("hand", ["data"]))

    def test_the_check_run_first(self):
        """Replica 1 with every stream, whose cross section is known: right, and with one that isn't the known one."""
        self.assertEqual([r["run"] for r in self.select(self.rows(None), "first")], ["check"])
        self.plain_program(self.argv(self.d / "one", "1:101"))
        known = FV.sha(np.load(next((self.d / "one").iterdir()))["xsec_flat"])
        self.assertEqual(self.batch_split(self.rows(known), "first"), (0, {"check": "PASS"}))
        T.shutil.rmtree(self.d / "out")
        T.shutil.rmtree(self.store / "five-check")
        self.assertEqual(self.batch_split(self.rows("0" * 64), "first"), (1, {"check": "exit 1"}))

    def select(self, rows, what, cols=None):
        p = self.d / "list.tsv"
        p.write_text("\n".join("\t".join(r) for r in [cols or [*FB.COLUMNS, "vary"], *rows]) + "\n")
        return FB.select(p, what)

    def test_the_lists(self):
        rows = self.rows(None)
        self.assertEqual(len(self.select(rows, "streams:1-200")), 400)
        for bad in ("streams:0-3", "streams:3-2", "streams:1-2001", "replicas:2-3", "rest"):
            with self.assertRaises(SystemExit):
                self.select(rows, bad)
        fixed = [*rows[1][:11], json.dumps(["--pairs=1:101"]), rows[1][12]]
        for wrong in ([rows[0], rows[1], rows[1]], [rows[0], fixed], [*rows, ["data_b{B}_j{J}", *rows[2][1:12], "null"]]):          # a pattern twice; one without the number; version 2's own pattern beside them
            with self.assertRaises(SystemExit):
                self.select(wrong, "streams:1-2")
        with self.assertRaises(SystemExit):
            self.select([r[:12] for r in rows[:1]], "streams:1-2", FB.COLUMNS)

    def test_a_program_that_varies_something_else(self):
        """A member program that ignores --vary, or keeps weights, doesn't pass."""
        for i, (varied, weights, why) in enumerate(((None, None, "the run varied other streams than the ones asked for"), (["data"], {"path": "x"}, "no record of a passed run without weights"))):
            m = self.d / f"m{i}.py"
            m.write_text("import json, sys\nfrom pathlib import Path\na = sys.argv\nPath(a[a.index('--record') + 1]).write_text(json.dumps(" + repr({"verdict": "PASS", "weights": weights, "replica": {"replica": 1, "varied": varied}}) + "))\n")
            rc, got = self.batch_split(self.rows(None)[:2], "streams:1-1", member=m)
            self.assertEqual((rc, got), (1, {"data_b1_j101": why}))
            T.shutil.rmtree(self.d / "out")


for name in [n for n in dir(T.Five) if n.startswith("test")]:
    setattr(Split, name, None)
del name

if __name__ == "__main__":
    warnings.filterwarnings("ignore", message="X does not have valid feature names")
    unittest.main(warnings="ignore", defaultTest=[f"Split.{n}" for n in vars(Split) if n.startswith("test") and getattr(Split, n)])
