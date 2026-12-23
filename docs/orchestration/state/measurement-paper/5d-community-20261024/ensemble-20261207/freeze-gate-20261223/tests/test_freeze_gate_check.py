"""Tests of freeze_gate_check.py on made-up runs. [FG_ND=<nd-unfolding>] python3 -B test_freeze_gate_check.py"""
import contextlib, hashlib, io, json, os, sys, tempfile, unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import freeze_gate_check as fg
ND = Path(os.environ.get("FG_ND", str(Path(__file__).resolve().parents[8] / "nd-unfolding")))                              # nd-unfolding of the checkout whose programs the gate judges
sys.path.insert(0, str(ND))
import fs4_sm_entry, smooth_candidate, test_fs4_sm_entry

CODE = {k: c * 64 for k, c in zip(("smooth_candidate.py", "srff_refine.py", "spl_refine.py", "mlp_refine.py", *fg.ENTRY), "abcdef")}
CFG = {"C2": {"D": 64, "c": 1e-3, "seed": 1042, "threads": 32}, "C3P": {"c": 1e-2, "threads": 32}, "C4": {"seed": 2042, "threads": 32}}
OWN = {"C2": {"D": 64, "lam": 1e-3 * 3289238, "seed": 1042, "overlap_path": "subsample", "overlap_k": 2048, "overlap_seed": 20261221}, "C3P": {"lam": 1e-2 * 3289238, "overlap_path": "subsample", "overlap_k": 2048, "overlap_seed": 20261221},
       "C4": {"seed": 2042, "torch_num_threads": 32, "torch_num_interop_threads": 1}}
TIME = "\tElapsed (wall clock) time (h:mm:ss or m:ss): 1:05:13.50\n\tMaximum resident set size (kbytes): 11635328\n"
ALL = {"C2": "PASS", "C3P": "PASS", "C4": "PASS"}


class Gate(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.t = Path(t.name); self.root = self.t / "job"; self.x = np.ones(fg.N_FINE); self.configs = {}
        for c, doc in CFG.items():
            p = self.t / f"{c}.json"; p.write_text(json.dumps({**doc, "module": fg.MODULE[c]}))
            self.configs[c] = (p, hashlib.sha256(p.read_bytes()).hexdigest())
        for n in fg.RUNS: self.put(n)
        for n, (rc, said) in fg.REFUSED.items(): self.files(n, rc, f"refusing: {said}\n")

    def files(self, n, rc, err=""):
        d = self.root / n; (d / "out").mkdir(parents=True, exist_ok=True)
        (d / "rc").write_text(f"{rc}\n"); (d / "stderr").write_text(err); (d / "time").write_text(TIME)
        return d

    def meta(self, n):
        kind, so, c = fg.RUNS[n]; sha = self.configs[c][1]; module = fg.MODULE[c]
        ident = {"candidate": c, "config_sha256": sha, "module": module, "module_sha256": CODE[module], "threads": 32, "n_rows_pinned": 3289238, "n_rows_fit": 10822980 if kind == "probe-closure" else 3289238, **OWN[c]}
        m = {"code_sha256": {"candidate": c, "config_sha256": sha, "smooth_candidate.py": "a" * 64, module: CODE[module]},
             "refinement": {"ran": False, "n_template_rows": 0} if so else {"ran": True, "identity": ident},
             "experiment": {"pseudo_background_events": 0.0 if so else 5.0}}
        if kind:
            m["fs4"] = {"schema": "fs4-sm-product/1", "install": c, "candidate": c, "install_calls": 1, "refine_fits": [],
                        "signal_only": so, "entry": kind, "config_sha256": sha, "n_rows": 3289238, "cell": f"T0,{c}",
                        "code_sha256": {k: CODE[k] for k in fg.ENTRY}, "opened": ["/x", fg.F_NULL] if n == "G5" else ["/x"]}
        return m

    def put(self, n, edit=lambda m: None, x=None, name="p.npz"):
        m = self.meta(n); edit(m); d = self.files(n, 0)
        np.savez(d / "out" / name, xsec_flat=self.x if x is None else x, meta=json.dumps(m))

    def judge(self): return fg.judge(self.root, self.configs, CODE)

    def fails(self, n, text):
        d = self.judge(); self.assertEqual([k for k, r in d["runs"].items() if not r["pass"]], [n])
        c = fg.RUNS[n][2] if n in fg.RUNS else "C2"
        self.assertEqual(d["verdict"], {"C2": {"C2": "FAIL", "C3P": "WAITS", "C4": "WAITS"}, "C3P": {"C2": "WAITS", "C3P": "FAIL", "C4": "PASS"},
                                        "C4": {"C2": "WAITS", "C3P": "PASS", "C4": "FAIL"}}[c])
        self.assertIn(text, "; ".join(d["runs"][n]["problems"])); self.put(n) if n in fg.RUNS else None

    def test_pass_and_the_file_written(self):
        d = self.judge(); self.assertEqual(d["verdict"], ALL, d); self.assertEqual((d["runs"]["G1"]["wall_s"], d["runs"]["G1"]["peak_kib"]), (3913.5, 11635328))
        (self.t / "code.json").write_text(json.dumps(CODE)); out = self.t / "o.json"
        a = ["--root", str(self.root), "--code", str(self.t / "code.json"), "--out", str(out)]
        for c, (p, sha) in self.configs.items(): a += ["--config", c, str(p), sha]
        with contextlib.redirect_stdout(io.StringIO()) as s: self.assertEqual(fg.main(a), 0)
        for c in ALL: self.assertIn(f"FREEZE GATE {c} PASS", s.getvalue())
        self.assertEqual(json.loads(out.read_text()), d)
        with self.assertRaises(FileExistsError), contextlib.redirect_stdout(io.StringIO()): fg.main(a)
        for n in ("G2", "G7"):
            self.files(n, 5); out.unlink()
            with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(fg.main(a), 1)
            self.files(n, 0)
        with self.assertRaises(SystemExit): fg.main([*a, *a[6:10]])

    def test_fewer_candidates(self):
        for left in (("C2",), ("C2", "C3P"), ("C2", "C4")):
            with self.subTest(left=left):
                configs = {c: self.configs[c] for c in left}
                code = {k: v for k, v in CODE.items() if k not in fg.MODULE.values() or k in [fg.MODULE[c] for c in left]}
                gone = [n for n in ("G6", "G7") if fg.RUNS[n][2] not in left]
                with self.assertRaises(SystemExit): fg.judge(self.root, configs, code)         # the job ran more than was asked
                for n in gone: (self.root / n).rename(self.t / n)
                self.assertEqual(fg.judge(self.root, configs, code)["verdict"], dict.fromkeys(left, "PASS"))
                with self.assertRaises(SystemExit): self.judge()                               # a run is missing
                for n in gone: (self.t / n).rename(self.root / n)

    def test_two_failures(self):
        self.files("G6", 4); self.files("G7", 4); self.assertEqual(self.judge()["verdict"], {"C2": "WAITS", "C3P": "FAIL", "C4": "FAIL"})
        self.files("G1", 4); self.assertEqual(self.judge()["verdict"], dict.fromkeys(ALL, "FAIL"))

    def test_every_field_of_a_product(self):
        def at(*path, v):
            def edit(m):
                for k in path[:-1]: m = m[k]
                m[path[-1]] = v
            return edit
        cases = []
        for n, (kind, so, c) in fg.RUNS.items():
            cases += [(n, ("code_sha256", k), "z", f"code_sha256.{k}") for k in ("candidate", "config_sha256", "smooth_candidate.py", fg.MODULE[c])]
            if not so:
                cases += [(n, ("refinement", "identity", k), v, f"identity.{k}") for k in ("candidate", "config_sha256", "module", "module_sha256", "threads",
                          "n_rows_pinned", *OWN[c]) if k != "torch_num_interop_threads" for v in ("z", None)]
                cases.append((n, ("refinement", "ran"), False, "did not run"))
                cases += [(n, ("refinement", "identity", "n_rows_fit"), v, "n_rows_fit") for v in (None, 0, -1, True, 5.0)]
            if kind:
                cases += [(n, ("fs4", k), v, f"fs4.{k}") for k, v in (("schema", "z"), ("install", "B0"), ("candidate", "B0"), ("install_calls", 2),
                          ("install_calls", True), ("refine_fits", [{}]), ("signal_only", not so), ("signal_only", int(so)), ("entry", "z"),
                          ("config_sha256", "z"), ("n_rows", 1), ("cell", "T0,B0"))]
                cases += [(n, ("fs4", "code_sha256", k), "z", f"fs4.code_sha256.{k}") for k in fg.ENTRY] + [(n, ("fs4",), None, "fs4.schema")]
                cases.append((n, ("fs4", "opened"), ["/x"] if n == "G5" else [fg.F_NULL], "F null"))
        cases += [(n, ("refinement", "identity", "overlap_path"), "full", "identity.overlap_path") for n in ("G1", "G6")]
        cases += [("G7", ("refinement", "identity", k), None, "overlap value") for k in fg.OVERLAP]
        cases += [("G3", ("refinement", "ran"), True, "refined"), ("G3", ("refinement", "n_template_rows"), 3, "refined"),
                  ("G3", ("experiment", "pseudo_background_events"), 1.0, "background"), ("G4", ("fs4",), {}, "has an fs4 block")]
        for n, path, v, said in cases:
            with self.subTest(run=n, path=path, v=v): self.put(n, at(*path, v=v)); self.fails(n, said)

    def test_products_and_values(self):
        bad = self.x.copy(); bad[7] = np.nan
        for n in ("G1", "G6", "G7"):
            for x in (bad, self.x[:-1], 0 * self.x): self.put(n, x=x); self.fails(n, "xsec_flat")
            self.put(n, name="second.npz"); self.fails(n, "2 files"); (self.root / n / "out/second.npz").unlink()
            (self.root / n / "out/p.npz").unlink(); self.fails(n, "0 files")
            self.files(n, 4); self.fails(n, "exit code 4")
            (self.root / n / "time").write_text(""); self.fails(n, "AttributeError")

    def test_refusals(self):
        for n, (rc, said) in fg.REFUSED.items():
            self.files(n, 0, said); self.fails(n, "exit code 0"); self.files(n, rc, "other"); self.fails(n, "stderr"); self.files(n, rc, said)
            f = self.root / n / "out/x.tmp"; f.write_text(""); self.fails(n, "left a file"); f.unlink()
        self.assertEqual(self.judge()["verdict"], ALL)

    def test_the_runs_of_the_design(self):
        self.assertEqual(fg.RUNS, {"G1": ("probe-stability", False, "C2"), "G2": ("probe-closure", False, "C2"), "G3": ("probe-closure", True, "C2"), "G4": (None, False, "C2"),
                                   "G5": ("probe-closure", False, "C2"), "G6": ("probe-closure", False, "C3P"), "G7": ("probe-closure", False, "C4")})
        self.assertEqual({k: v[0] for k, v in fg.REFUSED.items()}, {"R1-data": 2, "R2-config": 4})

    def test_the_job_and_its_pins(self):
        c = self.configs
        for said, configs, code in (("C2 is not at its sha256", {**c, "C2": (c["C2"][0], "0" * 64)}, CODE), ("C4 is not at its sha256", {**c, "C4": (c["C4"][0], "0" * 64)}, CODE),
                ("CODE.json", c, {**CODE, "srff_refine.py": "z"}), ("CODE.json", c, {k: v for k, v in CODE.items() if k != "spl_refine.py"}),
                ("CODE.json", c, {**CODE, "other.py": "a" * 64}), ("another candidate's", {**c, "C3P": c["C4"], "C4": c["C3P"]}, CODE),
                ("needs C2", {k: c[k] for k in ("C3P", "C4")}, {k: v for k, v in CODE.items() if k != "srff_refine.py"}), ("needs C2", {**c, "B0": c["C2"]}, CODE)):
            with self.subTest(said=said), self.assertRaisesRegex(SystemExit, said): fg.judge(self.root, configs, code)
        (self.root / "G8").mkdir()
        with self.assertRaises(SystemExit): self.judge()

    def test_the_made_up_runs_are_like_the_real_programs(self):
        """The fs4 block that the real fs4_sm_entry.py writes, in its own tests, against the made-up one; constants, modules and
        the configuration refusal against the source."""
        c = test_fs4_sm_entry.SmoothEntryTest("test_r3_signal_only_success"); r = unittest.TestResult(); c.run(r)
        self.assertTrue(r.wasSuccessful(), r.errors + r.failures)
        real, ours = c.writes[0][2]["fs4"], self.meta("G3")["fs4"]
        self.assertLessEqual(set(ours), set(real))
        for k in ("schema", "install", "candidate", "cell", "install_calls", "refine_fits", "signal_only", "entry"):
            self.assertEqual((type(real[k]), real[k]), (type(ours[k]), ours[k]), k)
        self.assertEqual(smooth_candidate.N_ROWS, fg.N_ROWS)
        import srff_refine, spl_refine
        for m, c in ((srff_refine, "C2"), (spl_refine, "C3P")): self.assertEqual((m.OVERLAP_K, m.OVERLAP_SEED), (OWN[c]["overlap_k"], OWN[c]["overlap_seed"]))
        self.assertEqual({k: s.module for k, s in smooth_candidate._SPECS.items()}, fg.MODULE)
        self.assertLessEqual(set(fg.ENTRY), set(real["code_sha256"])); self.assertEqual(fs4_sm_entry.SCHEMA, ours["schema"])
        with self.assertRaises(fs4_sm_entry.t0.Refusal) as e: fs4_sm_entry.guard_observed_data(["--data"])
        self.assertIn(fg.REFUSED["R1-data"][1], str(e.exception))
        with self.assertRaises(smooth_candidate.SmoothRefusal) as e: smooth_candidate.load_manifest(self.configs["C2"][0], "0" * 64)
        self.assertIn(fg.REFUSED["R2-config"][1], str(e.exception))
        source = (ND / "smooth_candidate.py").read_text()
        for k in ("candidate", "module", "module_sha256", "config_sha256", "seed", "threads", "lam", "n_rows_pinned", "n_rows_fit", "torch_num_threads", *fg.OVERLAP):
            self.assertRegex(source, rf"\b{k}=")


if __name__ == "__main__":
    unittest.main()
