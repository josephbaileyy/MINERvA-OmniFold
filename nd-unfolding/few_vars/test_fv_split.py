#!/usr/bin/env python3
"""Tests of the runs in which only some statistical streams or only the shift vary (fv_member.py --vary --shift, fv_batch.py streams:A-B), on made-up events with version 2's own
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
import unittest.mock
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_fv_five as T  # noqa: E402

FB, FV, common = T.FB, T.FV, T.common
import part_replica  # noqa: E402
import s5n_pseudo  # noqa: E402

KEYS = {"data": ("obs_counts",), "simulation": ("w_truth", "w_reco"), "background": ("tmpl_w",)}


@unittest.skipUnless(importlib.util.find_spec("lightgbm"), "no lightgbm")
class Split(T.Five):
    """test_fv_five.py's made-up file and helpers; that file's own tests don't run again here."""
    def argv(self, out, pair="3:-"):
        return [*self.common_argv(out), "--construction", "data", f"--pairs={pair}", "--estimator-seed", "42", "--tag", "data"]

    def run_member(self, name, vary=None, shift="none", variables=T.FIVE, writer="s5p_numerics", argv=None, extra=()):
        rec = self.d / name / "record.json"
        rec.parent.mkdir()
        rc = T.quiet(FV.main, ["run", "--variables", variables, "--writer", writer, "--record", str(rec), "--released", str(self.released), "--expect-released-sha256", T.sha(self.released),
                               *(["--vary", vary] if vary else []), *(["--shift", shift] if shift else []), *extra, "--", *(argv or self.argv(self.d / name / "out"))])
        return rc, json.loads(rec.read_text())

    def plain_program(self, argv):
        with T.s5c_unfold.completeness_forwarding():                # as in version 2's runs of the replicas
            self.assertEqual(T.quiet(T.s5p_numerics.main, argv), 0)

    def by_hand(self, name, streams, pair="3:-"):
        """The plain program with a replica put together here: the joint one, with the central arrays of every other stream."""
        joint = s5n_pseudo.bootstrap_replica

        def drawn(exp, b):
            return joint(exp, b) | {k: exp[k] for s, keys in KEYS.items() if s not in streams for k in keys}
        s5n_pseudo.bootstrap_replica = drawn
        try:
            self.plain_program(self.argv(self.d / name, pair))
        finally:
            s5n_pseudo.bootstrap_replica = joint
        return FV.sha(np.load(next((self.d / name).iterdir()))["xsec_flat"])

    def test_each_choice_against_the_plain_program(self):
        """Each part alone, and all of them together, against version 2's writer as it is or with a replica put together by hand."""
        seen = {FV.sha(self.plain)}
        every = list(KEYS)
        for vary, shift, pair in ((every, "103", "3:103"), (every, "none", "3:-"), (["data"], "none", "3:-"), (["simulation", "background"], "none", "3:-"), ([], "103", "-:103")):
            name = f"{'-'.join(vary)}{shift}"
            rc, r = self.run_member(name, ",".join(vary) or "none", shift, argv=self.argv(self.d / name / "out", pair))
            want = {"paired_with_five_variables": True, "replica": 3 if vary else None, "varied": vary, "shift": int(shift) if shift != "none" else "none"}
            self.assertEqual((rc, r["verdict"], r["weights"], r["replica"]), (0, "PASS", None, want))
            differ = r["controls"]["streams"]["differ_from_central"]
            self.assertEqual(differ["weights"], {s: [s in vary] * n for s, n in (("data", 1), ("simulation", 2), ("background", 1))})
            self.assertEqual(differ["coordinates"], {s: [shift != "none"] * n for s, n in (("data", 1), ("simulation", 2), ("background", 1))})
            if vary in ([], every):
                self.plain_program(self.argv(self.d / f"plain-{name}", pair))
                self.assertEqual(r["xsec_sha256"], FV.sha(np.load(next((self.d / f"plain-{name}").iterdir()))["xsec_flat"]))
            else:
                self.assertEqual(r["xsec_sha256"], self.by_hand(f"hand-{name}", vary))
            self.assertNotIn(r["xsec_sha256"], seen)
            seen.add(r["xsec_sha256"])
            self.assertIn("part_replica.py", r["code_sha256"])
            self.assertTrue(all((self.d / name / f"record.{x}.npz").is_file() for x in ("union", "added")))
        self.assertEqual(list(self.store.iterdir()), [])

    def failed(self, name, vary, shift, pair, controls=("streams",)):
        rc, r = self.run_member(name, vary, shift, argv=self.argv(self.d / name / "out", pair))
        self.assertEqual((rc, r["verdict"], [k for k, c in r["controls"].items() if not c["pass"]]), (1, "FAIL", list(controls)), name)
        return r["controls"]["streams"]["differ_from_central"]

    def test_a_shift_that_was_left_in_or_is_missing(self):
        """The two planted faults of ADDENDUM-1, section 3: with the wrong --pairs, and with a writer that says the right seed but shifts otherwise."""
        self.assertTrue(all(x == [True] * len(x) for x in self.failed("left", "data", "none", "3:103", ("seeds", "streams"))["coordinates"].values()))
        self.assertFalse(any(any(x) for x in self.failed("missing", "none", "103", "-:-", ("seeds", "streams"))["coordinates"].values()))
        jittered = T.s5p_numerics.jittered
        part = {"none": lambda i, b, j: jittered(i, b, None), "data": lambda i, b, j: (jittered(i, b, None)[0] | {"measured": jittered(i, b, j)[0]["measured"]}, jittered(i, b, None)[1]),
                "all but the background": lambda i, b, j: (jittered(i, b, j)[0], jittered(i, b, None)[1]), "all but the measured simulation": lambda i, b, j: (jittered(i, b, j)[0] | {"MCreco": i["MCreco"]}, jittered(i, b, j)[1])}
        for k, (name, f) in enumerate(part.items()):
            with unittest.mock.patch.object(T.s5p_numerics, "jittered", f):
                self.failed(f"part{k}", "none", "103", "-:103")
        load = T.s5c_unfold.load_inputs                              # a shift inside the first reading: the seed says none, and the second reading shows it
        calls = []

        def once(p):
            calls.append(p)
            return jittered(load(p), {"bkg_reco": np.zeros((0, 5), np.float32)}, 103)[0] if len(calls) == 1 else load(p)
        with unittest.mock.patch.object(T.s5c_unfold, "load_inputs", once):
            differ = self.failed("inside", "data", "none", "3:-")["coordinates"]
        self.assertEqual(differ, {"data": [True], "simulation": [True, True], "background": [False]})

    def test_a_replacement_that_was_not_in_place(self):
        """A "data-only" run that is silently the joint replica, and one in which a single array is wrong."""
        joint, right = s5n_pseudo.bootstrap_replica, part_replica.part_replica
        with unittest.mock.patch.object(part_replica, "part_replica", lambda e, b, v: joint(e, b)):
            self.assertEqual(self.failed("joint", "data", "none", "3:-")["weights"], {"data": [True], "simulation": [True, True], "background": [True]})
        for k, (vary, key, value) in enumerate((("data", "obs_counts", lambda e, b: e["obs_counts"]), ("data", "w_reco", lambda e, b: joint(e, b)["w_reco"]), ("simulation,background", "tmpl_w", lambda e, b: e["tmpl_w"]))):
            with unittest.mock.patch.object(part_replica, "part_replica", lambda e, b, v: right(e, b, v) | {key: value(e, b)}):
                self.failed(f"one{k}", vary, "none", "3:-")

    def test_what_is_refused(self):
        bank = self.variation(self.d / "v")
        for i, (why, k) in enumerate((("keeps no weights", {"vary": "data", "extra": ("--weights-dir", str(self.store))}), ("keeps no weights", {"vary": "data", "variables": "pt,pz"}),
                                      ("keeps no weights", {"vary": "data", "writer": "s5p_universe", "argv": bank}), ("drew no replica", {"vary": "data", "argv": self.central(self.d / "c")}),
                                      ("draws a replica", {"vary": "none", "shift": "103", "argv": self.argv(self.d / "c2", "3:103")}), ("go together", {"vary": "data", "shift": None}), ("go together", {"vary": None}),
                                      ("this is the central run", {"vary": "none"}))):
            with self.assertRaisesRegex(FV.Stop, why):
                self.run_member(f"r{i}", **k)
        with self.assertRaises(ValueError):
            self.run_member("name", "both")

    def rows(self, known):
        shared = json.dumps([["--npz", str(self.f), T.sha(self.f)], ["--bkg", str(self.b), T.sha(self.b)]])
        rest = [shared, "[]", json.dumps([str(self.released), T.sha(self.released)])]
        base = ["--config", "R", "--iters", "2", "--threads", "1", "--construction", "data", "--estimator-seed", "42", "--tag", "data"]
        check = ["check", "five-check", "1", "s5p_numerics", T.FIVE, "0", "1e-3", json.dumps({"weights": False, "xsec": known}), *rest, json.dumps([*base, "--pairs=1:101"]), "null"]
        return [check, *([n, "part", "0", "s5p_numerics", T.FIVE, "0", "1e-3", json.dumps({"weights": False, "xsec": None}), *rest, json.dumps([*base, f"--pairs={p}"]), json.dumps({"streams": v, "shift": s, "to": to})]
                         for n, p, v, s, to in (("data_b{B}_j-", "{B}:-", ["data"], "none", 200), ("simulation_b{B}_j-", "{B}:-", ["simulation", "background"], "none", 200), ("shift_b-_j{J}", "-:{J}", [], "{J}", 3)))]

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
        self.assertEqual((rc, got), (0, {n: "PASS" for n in ("data_b3_j-", "simulation_b3_j-", "shift_b-_j103", "data_b4_j-", "simulation_b4_j-")}))      # the shifts end at 3 here
        self.assertEqual(list(self.store.iterdir()), [])
        with tarfile.open(self.d / "out/part-0.tar") as t:
            r = {n: json.loads(t.extractfile(f"{n}/record.json").read()) for n in got}
        for n, want in (("data_b3_j-", (3, ["data"], "none")), ("simulation_b4_j-", (4, ["simulation", "background"], "none")), ("shift_b-_j103", (None, [], 103))):
            self.assertEqual(tuple(r[n]["replica"][k] for k in ("replica", "varied", "shift")), want)
        self.assertEqual(r["data_b3_j-"]["xsec_sha256"], self.by_hand("hand", ["data"]))

    def test_a_list_that_asks_for_a_shift_in_a_data_only_run(self):
        rows = self.rows(None)[:2]
        rows[1][11] = rows[1][11].replace("{B}:-", "{B}:{J}")
        self.assertEqual(self.batch_split(rows, "streams:3-3"), (1, {"data_b3_j-": "exit 1"}))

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
        got = self.select(rows, "streams:1-200")
        self.assertEqual([len(got), sum(r["run"].startswith("shift") for r in got)], [403, 3])
        self.assertEqual(got[2]["vary"], {"streams": [], "shift": "101", "to": 3})
        for bad in ("streams:0-3", "streams:3-2", "streams:1-2001", "replicas:2-3", "rest"):
            with self.assertRaises(SystemExit):
                self.select(rows, bad)
        fixed = [*rows[1][:11], json.dumps(["--pairs=1:101"]), rows[1][12]]
        for wrong in ([rows[0], rows[1], rows[1]], [rows[0], fixed], [rows[0], [*rows[1][:12], json.dumps({"streams": ["data"]})]], [*rows, ["data_b{B}_j{J}", *rows[2][1:12], "null"]]):          # a pattern twice; one without the number; version 2's own pattern beside them
            with self.assertRaises(SystemExit):
                self.select(wrong, "streams:1-2")
        with self.assertRaises(SystemExit):
            self.select([r[:12] for r in rows[:1]], "streams:1-2", FB.COLUMNS)

    def test_a_program_that_varies_something_else(self):
        """A member program that ignores --vary, or keeps weights, doesn't pass."""
        other = "the run varied other streams than the ones asked for, or had another shift"
        for i, (varied, shift, weights, why) in enumerate(((None, "none", None, other), (["data"], 101, None, other), (["data"], None, None, other), (["data"], "none", {"path": "x"}, "no record of a passed run without weights"))):
            m = self.d / f"m{i}.py"
            m.write_text("import json, sys\nfrom pathlib import Path\na = sys.argv\nPath(a[a.index('--record') + 1]).write_text(json.dumps(" + repr({"verdict": "PASS", "weights": weights, "replica": {"replica": 1, "varied": varied, "shift": shift}}) + "))\n")
            rc, got = self.batch_split(self.rows(None)[:2], "streams:1-1", member=m)
            self.assertEqual((rc, got), (1, {"data_b1_j-": why}))
            T.shutil.rmtree(self.d / "out")


for name in [n for n in dir(T.Five) if n.startswith("test")]:
    setattr(Split, name, None)
del name

if __name__ == "__main__":
    warnings.filterwarnings("ignore", message="X does not have valid feature names")
    unittest.main(warnings="ignore", defaultTest=[f"Split.{n}" for n in vars(Split) if n.startswith("test") and getattr(Split, n)])
