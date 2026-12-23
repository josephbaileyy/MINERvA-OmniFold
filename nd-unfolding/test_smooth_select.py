"""M2b on made-up products: the selection rules at their edges, the checks on every product, refused and missing rows.

Everything but the products is real: the committed criteria, functionals, sigma and B0 reference, the nine C2 manifests
(on a made-up template), smooth_dev's queue and its checks."""
import contextlib
import hashlib
import io
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parent
if str(ND) not in sys.path:
    sys.path.insert(0, str(ND))
import smooth_candidate as sc  # noqa: E402
import smooth_dev as sd  # noqa: E402
import smooth_select as ss  # noqa: E402

ROOT = "/scratch/root"
NPZ, BKG = "a" * 64, "b" * 64
FULL = ss.frozen()
CELLS = sorted({int(np.flatnonzero(u)[0]) for u in FULL["U"]})  # few cells that give every functional a value; the products hold these
FZ = {**FULL, "U": FULL["U"][:, CELLS]}
SMALL = 1e-60  # a truth so small that no pull matters


def spread(n):
    """n different numbers with mean 0 and standard deviation 1."""
    z = np.arange(n) - (n - 1) / 2
    return z / z.std(ddof=1)


Z = spread(20)
MED = {k: FZ["b0"]["B0_reference_s5n"][k]["ew_median_abs_pct"] / 100 for k in ("eavail", "q3")}
MAX = {k: FZ["b0"]["B0_reference_s5n"][k]["ew_max_abs_pct"] / 100 for k in ("eavail", "q3")}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def truth(scale=1.0):
    return np.full(len(CELLS), scale)


PULL = float(np.max(FZ["U"] @ truth() / FZ["sigma"]))  # the largest pull per unit of relative residual, at scale 1


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="m2b-"))
        self.addCleanup(shutil.rmtree, self.dir)
        template = np.random.default_rng(0).normal(size=(40, 5))
        (self.dir / "prep").mkdir()
        files = {}
        for D, c in sd.GRID:
            path = self.dir / "prep" / f"c2_{sd.name(D, c)}.json"
            sc.write_manifest(sc.build_c2_manifest(template, sc.N_ROWS, D, c, sd.SEED, sd.TOL, sd.MAX_ITER, sd.THREADS), path)
            files[path.name] = sha(path)
        self.prep = self.dir / "prep/prep.json"
        self.prep.write_bytes(sd.dump({
            "schema": sd.PREP_SCHEMA, "npz_sha256": NPZ, "bkg_sha256": BKG, "n_rows": sc.N_ROWS, "template_rows": 40,
            "template_sha256": "c" * 64, "seed": sd.SEED, "tol": sd.TOL, "max_iter": sd.MAX_ITER, "threads": sd.THREADS,
            "manifests": files, "sigma_source": {}, "b0_k1_reuse": sd.B0_REUSE}))
        self.common = ["--prep", f"{self.prep}:{sha(self.prep)}", "--npz", "/s/in.npz", "--bkg", "/s/bkg.npz", "--root", ROOT]
        self.code = sd.code_sha256()
        self.old = json.loads(json.dumps(FZ["b0"]))
        patcher = mock.patch.object(ss, "frozen", lambda: {**FZ, "b0": self.old})
        patcher.start()
        self.addCleanup(patcher.stop)

    def queue(self, *extra):
        out = Path(tempfile.mkdtemp(dir=self.dir))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sd.main(["queue", *self.common, "--out", str(out), *extra]), 0)
        return out

    def meta(self, row):
        """What s5n_pseudo.main writes for this row (its base_meta, truth_meta and the evidence of the refinement)."""
        args = dict(zip(row[row.index("--") + 1::2], row[row.index("--") + 2::2]))
        seed, code = int(args["--pseudo-seed"]), dict(self.code)
        ref = {"ran": True, "classifier_params": {}}
        if row[2] == "smooth_candidate.py":
            config, _, config_sha = row[row.index("--config") + 1].rpartition(":")
            doc = json.loads((self.dir / "prep" / Path(config).name).read_text())
            lam = doc["c"] * 3289238
            ref["classifier_params"] = {**{k: doc[k] for k in ("D", "c", "seed", "tol", "max_iter", "threads")}, "lam": lam}
            ref["identity"] = {"candidate": "C2", "module": "srff_refine.py", "module_sha256": code["srff_refine.py"], "D": doc["D"],
                               "config_sha256": config_sha, "seed": 1042, "threads": 32, "lam": lam, "n_rows_pinned": 3289238,
                               "overlap_k": 2048, "overlap_seed": 20261221, "overlap_path": "subsample", "n_rows_fit": 9}
            code.update(candidate="C2", config_sha256=config_sha)
        else:
            code = {k: v for k, v in code.items() if k not in ("smooth_candidate.py", "srff_refine.py")} | {"candidate": "B0"}
        code["candidate_refine_override"] = {}
        meta = {"schema": "s5n-unfold/1", "bkg_mode": "negweight-refined", "config": "deterministic", "threads": 32, "iters": 5,
                "estimator_seed": int(args.get("--estimator-seed", 42)), "input_npz_sha256": NPZ, "bkg_dump_sha256": BKG,
                "eavail_ratio_sha256": sd.EAVAIL_SHA256 if "--eavail-ratio" in args else None, "code_sha256": code,
                "truth": args["--truth"], "amplitude": float(args["--amplitude"]), "no_background": False,
                "prior_matches_truth": False, "permute_seed": int(args["--permute-seed"]) if "--permute-seed" in args else None,
                "pseudo_seed": seed, "split_key": (seed * 0x9E3779B1 + 0x5C5C) % (2**61 - 1), "experiment": {"n": seed}, "refinement": ref}
        if "--bootstrap-seeds" in args:
            meta["bootstrap_seed"] = int(args["--bootstrap-seeds"].split(":")[0])
        return meta

    def product(self, path, row, x, t, shape=None, **change):
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, xsec_flat=x, xtrue_flat=t, shape=np.array(shape or [len(t)]), meta=json.dumps({**self.meta(row), **change}))

    def fill(self, queue, rel, scale=1.0):
        """Products for every row of a queue; rel(row id, i) is the relative residual (a number or one per cell)."""
        out = Path(tempfile.mkdtemp(dir=self.dir))
        t = truth(scale)
        for row in ss.rows_of({"queue.tsv": (queue / "queue.tsv").read_bytes()}):
            i = int(row[0].rpartition("_s")[2]) % 1000 if row[0].rpartition("_s")[2].isdigit() else 0
            self.product(out / sd.row_product(row)[len(ROOT) + 1:], row, t * (1 + rel(row[0], i)), t)
        return self.sums(out)

    @staticmethod
    def sums(out):
        (out / "SHA256SUMS").unlink(missing_ok=True)
        text = "".join(f"{sha(p)}  {p.relative_to(out)}\n" for p in sorted(out.rglob("*")) if p.is_file())
        (out / "SHA256SUMS").write_text(text)
        return out

    def refuse_row(self, products, queue, row_id, **change):
        row = next(r for r in ss.rows_of({"queue.tsv": (queue / "queue.tsv").read_bytes()}) if r[0] == row_id)
        path = products / sd.row_product(row)[len(ROOT) + 1:]
        path.unlink(missing_ok=True)
        doc = {"schema": "smooth-dev-refused/1", "row": row, "queue_sha256": sha(queue / "queue.tsv"), "exit_code": 1,
               "refusal": "L-BFGS-B reached max_iter", "config_sha256": row[6].rpartition(":")[2], "code_sha256": self.code,
               "slurm_job": "123", "stderr": "Traceback\nSmoothRefusal: L-BFGS-B reached max_iter\n", **change}
        Path(f"{path}.refused.json").write_text(json.dumps(doc))
        return self.sums(products)

    def run_select(self, *args):
        out, err = Path(tempfile.mkdtemp(dir=self.dir)), io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = ss.main([args[0], *self.common, "--out", str(out), *map(str, args[1:])])
        got = {p.name: json.loads(p.read_text()) for p in out.iterdir()}
        if rc:
            self.assertEqual((rc, got), (2, {}))  # a refusal writes nothing
        return out, got, err.getvalue()

    def k1(self, products):
        return self.run_select("k1", "--products", products, "--sums", sha(products / "SHA256SUMS"))

    def refuses(self, products, why, run=None):
        _, got, err = (run or self.k1)(products)
        self.assertEqual(got, {})
        self.assertRegex(err, why)

    def b0_was(self, products):
        """Make the receipt's B0 the one in these products, as in the expected case."""
        self.old["K1"]["B0_same_seeds"] = self.k1(products)[1]["table.json"]["settings"]["B0"]["K1_summary"]

    def good_k1(self, passing, scale=SMALL):
        """K1 products in which exactly these settings pass, B0 being the old one."""
        q = self.queue()
        p = self.fill(q, lambda r, i: 0.001 * (Z[i] + (0 if r.rpartition("_k1_")[0] in passing else 1)), scale)
        self.b0_was(p)
        return q, p

    def after(self, out, products):
        return ["--after-k1", f"{out / 'pass.json'}:{sha(out / 'pass.json')}", "--k1-products", str(products), "--repo", "/repo"]

    def k23(self, k1_out, products, k23_products):
        return self.run_select("k23", "--products", products, "--k1-pass", f"{k1_out / 'pass.json'}:{sha(k1_out / 'pass.json')}",
                               "--repo", "/repo", "--k23-products", k23_products, "--k23-sums", sha(k23_products / "SHA256SUMS"))


def shift(t):
    """A bias with this t at a spread of 0.001."""
    return 0.001 * t / math.sqrt(20)


class FrozenTest(unittest.TestCase):
    def test_pins(self):
        self.assertEqual((FULL["U"].shape, len(FULL["names"]), len(FULL["sigma"])), ((153, 65856), 153, 153))
        self.assertEqual(FULL["crit"]["C3"]["t_crit"], 3.6)
        for key in ss.PINS:
            with self.subTest(key), mock.patch.dict(ss.PINS, {key: (ss.PINS[key][0], "0" * 64)}):
                with self.assertRaisesRegex(sd.DevRefusal, "does not hash to the pinned"):
                    ss.frozen()


class K1Test(Base):
    def test_t_edge_and_refused_row(self):
        q = self.queue()
        t = {"D64_c0.0001": 3.59, "D64_c0.001": 3.61, "D64_c0.01": -3.59, "D128_c0.0001": -3.61, "B0": 9.0}
        p = self.fill(q, lambda r, i: 0.001 * Z[i] + shift(t.get(r.rpartition("_k1_")[0], 0.0)), SMALL)
        self.refuse_row(p, q, "D256_c0.01_k1_s700007")
        out, got, _ = self.k1(p)
        want = {"D64_c0.0001": "pass", "D64_c0.001": "fail", "D64_c0.01": "pass", "D128_c0.0001": "fail", "D128_c0.001": "pass",
                "D128_c0.01": "pass", "D256_c0.0001": "pass", "D256_c0.001": "pass", "D256_c0.01": "fit refused at max_iter", "B0": "fail"}
        self.assertEqual({k: v["K1"] for k, v in got["table.json"]["settings"].items()}, want)
        rec = got["pass.json"]
        record = p / "dev/D256_c0.01/k1/nominal_a0_s700007.npz.refused.json"
        self.assertEqual(rec["pass"], [n for n in sd.NAMES if want[n] == "pass"])
        self.assertEqual(rec["refused"], {"D256_c0.01_k1_s700007": {"sha256": sha(record), "slurm_job": "123"}})
        self.assertEqual(rec["b0_reference"], "rerun")  # this B0 is not the receipt's
        self.assertEqual(got["table.json"]["settings"]["D64_c0.001"]["overlap_paths"], {"subsample": 20})
        self.assertNotIn("selection.json", got)
        rows = (self.queue(*self.after(out, p)) / "queue.tsv").read_text().splitlines()  # smooth_dev takes the record
        self.assertEqual(len(rows), 40 * (len(rec["pass"]) + 1))
        self.assertEqual(sum(r.startswith("B0_") for r in rows), 40)
        for label, change in {"a refused setting passes": {"pass": [*rec["pass"], "D256_c0.01"]}, "refusals left out": {"refused": {}},
                              "no reference": {"b0_reference": "old"}}.items():
            (out / "pass.json").write_text(json.dumps({**rec, **change}))
            err = io.StringIO()
            with self.subTest(label), contextlib.redirect_stderr(err):
                self.assertEqual(sd.main(["queue", *self.common, "--out", str(self.dir / "no"), *self.after(out, p)]), 2)
                self.assertRegex(err.getvalue(), "refused|b0_reference")

    def test_pull_edge(self):
        """|mean pull| > 0.5 fails only with |t| > 3."""
        q = self.queue()
        case = {"D64_c0.0001": (3.2, 0.51), "D64_c0.001": (2.9, 0.51), "D64_c0.01": (3.2, 0.49), "D128_c0.0001": (-3.2, -0.51)}

        def rel(r, i):
            t, pull = case.get(r.rpartition("_k1_")[0], (1.0, 0.1))
            bias = pull / PULL / 1e-42
            return bias + bias * math.sqrt(20) / t * Z[i]
        got = self.k1(self.fill(q, rel, 1e-42))[1]["table.json"]["settings"]
        self.assertEqual([got[n]["K1"] for n in case], ["fail", "pass", "pass", "fail"])
        self.assertAlmostEqual(max(got["D64_c0.0001"]["K1_per_functional"]["mean_pull"]), 0.51, 6)

    def test_nobody_passes(self):
        q = self.queue()
        p = self.fill(q, lambda r, i: 0.001 * (Z[i] + 1))
        out, got, _ = self.k1(p)
        self.assertEqual(sorted(got), ["selection.json", "table.json"])
        self.assertEqual((got["selection.json"]["verdict"], got["selection.json"]["selected"], got["selection.json"]["decided_at"]), ("STOP", None, "K1"))
        self.assertEqual((got["selection.json"]["table_sha256"], got["selection.json"]["k1_products_sha256sums"]), (sha(out / "table.json"), sha(p / "SHA256SUMS")))
        for n in sd.NAMES:  # all nine ineligible, each by one refused fit
            self.refuse_row(p, q, f"{n}_k1_s700000")
        _, got, _ = self.k1(p)
        self.assertEqual(got["selection.json"]["verdict"], "STOP")
        self.assertEqual({got["table.json"]["settings"][n]["K1"] for n in sd.NAMES}, {"fit refused at max_iter"})

    def test_missing_rows_stop_everything(self):
        q = self.queue()
        p = self.fill(q, lambda r, i: 0.001 * Z[i])
        row = "D64_c0.001_k1_s700003"
        path = p / "dev/D64_c0.001/k1/nominal_a0_s700003.npz"
        b0 = p / "dev/B0/k1/nominal_a0_s700003.npz"
        keep = {f: f.read_bytes() for f in (path, b0)}
        for f in keep:
            f.unlink()
            self.refuses(self.sums(p), "does not list exactly this K1 queue's outputs")
            f.write_bytes(keep[f])
        not_max_iter = {"other refusal": {"stderr": "SmoothRefusal: threads differs from the pinned manifest\n"},
                        "the fit's text only": {"stderr": "srff_refine.SRFFRefusal: L-BFGS-B reached max_iter\n"},
                        "C3P's text": {"stderr": "SmoothRefusal: L-BFGS-B stopped at max_iter\n"}, "no log": {"stderr": None},
                        "another error after it": {"stderr": "SmoothRefusal: L-BFGS-B reached max_iter\nOSError: disk full\n"},
                        "inside a line": {"stderr": "note: SmoothRefusal: L-BFGS-B reached max_iter\n"},
                        "exit code": {"exit_code": 137}, "queue": {"queue_sha256": "0" * 64}, "config": {"config_sha256": "0" * 64},
                        "code": {"code_sha256": {**self.code, "srff_refine.py": "0" * 64}}, "row": {"row": ["x"]}, "extra": {"note": 1},
                        "no job": {"slurm_job": None}, "not a job": {"slurm_job": "none"}, "true is not 1": {"exit_code": True}, "nor is 1.0": {"exit_code": 1.0}}
        for label, change in not_max_iter.items():
            self.refuse_row(p, q, row, **change)
            with self.subTest(label):
                self.refuses(p, "not this row's record of a max_iter refusal")
        self.refuse_row(p, q, row)
        self.assertIn("pass.json", self.k1(p)[1])
        extra = p / "dev/D64_c0.001/k1/nominal_a0_s700020.npz"
        extra.write_bytes(keep[path])
        self.refuses(self.sums(p), "does not list exactly this K1 queue's outputs: dev/D64_c0.001/k1/nominal_a0_s700020.npz")
        extra.unlink()
        self.sums(p)
        path.write_bytes(keep[path])  # both, one of them unlisted
        self.refuses(p, "has a product and a refusal")
        self.refuses(self.sums(p), "does not list exactly")
        Path(f"{path}.refused.json").unlink()
        self.sums(p)
        Path(f"{path}.refused.json").write_text("{}")
        self.refuses(p, "has a product and a refusal")
        Path(f"{path}.refused.json").unlink()
        self.refuse_row(p, q, "B0_k1_s700003", config_sha256="0" * 64)
        self.refuses(p, "not this row's record")
        self.refuses(p, "SHA256SUMS does not hash", lambda x: self.run_select("k1", "--products", x, "--sums", "0" * 64))

    def test_config_dir(self):
        rows = ss.rows_of({"queue.tsv": (self.queue("--config-dir", "/private/grid") / "queue.tsv").read_bytes()})
        want = json.loads(self.prep.read_text())["manifests"]["c2_D64_c0.0001.json"]
        self.assertEqual(rows[0][6], f"/private/grid/c2_D64_c0.0001.json:{want}")
        for bad in ("private/grid", "/private/../grid"):
            err = io.StringIO()
            with self.subTest(bad), contextlib.redirect_stderr(err):
                self.assertEqual(sd.main(["queue", *self.common, "--out", str(self.dir / "no"), "--config-dir", bad]), 2)
                self.assertIn("must be absolute", err.getvalue())

    def test_a_product_must_be_its_rows(self):
        q = self.queue()
        p = self.fill(q, lambda r, i: 0.001 * Z[i])
        rows = {r[0]: r for r in ss.rows_of({"queue.tsv": (q / "queue.tsv").read_bytes()})}
        t = truth()
        c2, b0 = rows["D64_c0.001_k1_s700003"], rows["B0_k1_s700003"]
        m = self.meta(c2)
        ref, ident, code = m["refinement"], m["refinement"]["identity"], m["code_sha256"]
        top = {"pseudo_seed": 700004, "split_key": 5, "truth": "eavail_shape", "amplitude": 0.3, "threads": 8, "iters": 4, "data": True,
               "estimator_seed": 43, "input_npz_sha256": "0" * 64, "bkg_dump_sha256": "0" * 64, "eavail_ratio_sha256": "0" * 64,
               "permute_seed": 1, "bootstrap_seed": 1, "no_background": True, "prior_matches_truth": True, "bkg_mode": "purity",
               "schema": "s5c-unfold/1", "config": "e"}
        cases = [(c2, {k: v}, f"differs from its row in .*{k}") for k, v in top.items()]
        cases += [(c2, {"no_background": 0}, "no_background"), (c2, {"amplitude": 0}, "amplitude")]  # equal, but another type
        cases += [(c2, {"code_sha256": {**code, k: "0" * 64}}, "code_sha256") for k in (*self.code, "config_sha256", "candidate")]
        cases += [(c2, {"refinement": {**ref, "identity": {**ident, k: v}}}, f"identity {k}") for k, v in {
            "candidate": "C3P", "module": "x", "module_sha256": "0", "config_sha256": "0", "seed": 1, "threads": 8, "D": 128, "lam": 1.0,
            "n_rows_pinned": 1, "overlap_k": 1024, "overlap_seed": 1}.items()]
        cases += [(c2, {"refinement": {**ref, "identity": {**ident, "overlap_path": "axis_gap"}}}, "overlap_path"),
                  (c2, {"refinement": {**ref, "ran": False}}, "in refinement"),
                  (c2, {"refinement": {**ref, "classifier_params": {**ref["classifier_params"], "tol": 1e-6}}}, "classifier_params"),
                  (c2, {"refinement": {"ran": True}}, "not a readable product"), (c2, {"experiment": {"n": 1}}, "different experiment"), (c2, {"experiment": [1]}, "refinement"),
                  (b0, {"refinement": ref}, "identity"), (b0, {"code_sha256": code}, "code_sha256")]
        for row, change, why in cases:
            path = p / sd.row_product(row)[len(ROOT) + 1:]
            keep = path.read_bytes()
            self.product(path, row, t * (1 + 0.001 * Z[3]), t, **change)
            with self.subTest(row=row[0], change=str(change)[:60]):
                self.refuses(self.sums(p), why)
            path.write_bytes(keep)
        path = p / sd.row_product(c2)[len(ROOT) + 1:]
        self.product(path, c2, np.append(t, 0.0), t)
        self.refuses(self.sums(p), "in shape")
        self.product(path, c2, t, t, shape=[len(t) + 1])
        self.refuses(self.sums(p), "in shape")
        self.product(path, c2, t.astype(np.float32), t)
        self.refuses(self.sums(p), "number type")
        self.product(path, c2, t, t, shape=[float(len(t))])
        self.refuses(self.sums(p), "shape")
        self.product(path, c2, t + 1j * np.nan, t)
        self.refuses(self.sums(p), "number type")
        other = t.copy()
        other[0] *= 1 + 1e-12
        self.product(path, c2, t, other)
        self.refuses(self.sums(p), "different experiment")

    def test_damaged_files_and_repeated_numbers(self):
        q = self.queue()
        p = self.fill(q, lambda r, i: 0.001 * Z[i])
        path = p / "dev/D64_c0.001/k1/nominal_a0_s700003.npz"
        keep = path.read_bytes()
        middle = bytearray(keep)
        middle[60:90] = b"x" * 30
        for label, raw in {"half": keep[:len(keep) // 2], "empty": b"", "damaged": bytes(middle), "text": b"no archive"}.items():
            path.write_bytes(raw)
            with self.subTest(label):
                self.refuses(self.sums(p), "D64_c0.001_k1_s700003: this row's file is not a readable product")
        rows = {r[0]: r for r in ss.rows_of({"queue.tsv": (q / "queue.tsv").read_bytes()})}
        t = truth()
        self.product(path, rows["D64_c0.001_k1_s700003"], t * (1 + 0.001 * Z[4]), t)  # seed 700004's numbers under 700003's name
        self.refuses(self.sums(p), "D64_c0.001_k1_s700004 holds the same numbers as D64_c0.001_k1_s700003")
        path.unlink()
        Path(f"{path}.refused.json").write_text("[" * 100000)
        self.refuses(self.sums(p), "is not JSON")

    def test_the_table_names_the_code_it_checked(self):
        """A source file replaced after the start, and left so: the table still names the digests that the products were compared with."""
        q = self.queue()
        p = self.fill(q, lambda r, i: 0.001 * Z[i])
        with mock.patch.object(sd, "code_sha256", return_value={**self.code, "srff_refine.py": "0" * 64}):
            got = self.k1(p)[1]["table.json"]["code_sha256"]
        self.assertEqual({k: got[k] for k in self.code}, self.code)
        self.assertEqual({k: got[k] for k in got if k not in self.code}, {Path(m.__file__).name: sha(m.__file__) for m in (ss, sd, ss.ac, ss.s5c_coverage)})

    def test_a_result_swapped_during_the_read(self):
        """Another fetch replaces the products, or the products and their list, while k1 reads. In the pinned products D64_c0.01 fails K1; in the others it
        passes. Whatever is replaced before it was read is refused; whatever is replaced afterwards changes nothing."""
        q = self.queue()
        pinned = self.fill(q, lambda r, i: 0.001 * Z[i] + (0.001 if r.startswith("D64_c0.01_") else 0))
        others = self.fill(q, lambda r, i: 0.001 * Z[i])
        want = self.k1(pinned)[1]
        self.assertEqual((want["table.json"]["settings"]["D64_c0.01"]["K1"], self.k1(others)[1]["table.json"]["settings"]["D64_c0.01"]["K1"]), ("fail", "pass"))
        args = ["k1", "--sums", sha(pinned / "SHA256SUMS")]
        real, n_files = sd.read, len(list(pinned.rglob("*.npz")))
        for with_list in (False, True):
            for after in (0, 1, 57, n_files - 1, n_files, n_files + 1):  # so many files of the folder were read when the swap comes
                here = Path(tempfile.mkdtemp(dir=self.dir)) / "p"
                shutil.copytree(pinned, here)
                seen = []

                def read(path):
                    if Path(path).is_relative_to(here):
                        if len(seen) == after:
                            swap()
                        seen.append(path)
                    return real(path)

                def swap():
                    for f in others.rglob("*"):
                        if f.is_file() and (with_list or f.name != "SHA256SUMS"):
                            shutil.copy(f, here / f.relative_to(others))
                checked = lambda *a: (after == n_files + 1 and swap(), real_checked(*a))[1]  # noqa: E731
                real_checked = ss.checked
                with self.subTest(with_list=with_list, after=after), mock.patch.object(sd, "read", read), mock.patch.object(ss, "checked", checked):
                    _, got, err = self.run_select(*args, "--products", here)
                    self.assertEqual(len(seen), n_files + 1 if after > n_files or not err else len(seen))
                    if after > n_files:
                        self.assertEqual(got, want)
                    else:
                        self.assertEqual(got, {})
                        self.assertRegex(err, "SHA256SUMS does not hash" if with_list and after == 0 else "does not hash as its SHA256SUMS says")

    def test_not_finite(self):
        q = self.queue()
        p = self.fill(q, lambda r, i: 0.001 * Z[i])
        row = ss.rows_of({"queue.tsv": (q / "queue.tsv").read_bytes()})[3]
        path = p / sd.row_product(row)[len(ROOT) + 1:]
        keep = path.read_bytes()
        for bad in (np.nan, np.inf):
            x = truth()
            x[-1] = bad
            self.product(path, row, x, truth())
            self.refuses(self.sums(p), "not finite")
            self.product(path, row, truth(), x)
            self.refuses(self.sums(p), "not finite")
        path.write_bytes(keep)
        self.assertIn("pass.json", self.k1(self.sums(p))[1])
        self.refuses(self.fill(q, lambda r, i: 0.0), "holds the same numbers as")
        still = FZ["U"][29] != 0  # the cells of one functional: 20 equal residuals there, while the others spread
        self.refuses(self.fill(q, lambda r, i: np.where(still, 0.003, 0.001 * Z[i])), "K1: a functional has no spread")
        self.refuses(self.fill(q, lambda r, i: 0.001 * Z[i], np.where(still, 0.0, 1.0)), "not finite")  # a truth of 0 in one functional: NaN

    def test_b0_check(self):
        old = {"max_abs_t": 9.0, "n_abs_t_gt_3.6": 56, "ew_median_abs_pct": 1.0, "ew_max_abs_pct": 2.0, "all_max_abs_pct": 3.0}
        receipt = {"K1": {"B0_same_seeds": old}}
        self.assertTrue(ss.b0_is_the_old_one({k: v * (1 + 5e-7) if k != "n_abs_t_gt_3.6" else v for k, v in old.items()}, receipt))
        for k, v in old.items():
            with self.subTest(k):
                self.assertFalse(ss.b0_is_the_old_one({**old, k: 57 if k == "n_abs_t_gt_3.6" else v * (1 + 2e-6)}, receipt))


class K23Test(Base):
    def setUp(self):
        super().setUp()
        self.passing = ["D64_c0.001", "D64_c0.01", "D128_c0.01"]
        self.q1, self.p1 = self.good_k1(self.passing)
        self.out1, got, _ = self.k1(self.p1)
        self.assertEqual((got["pass.json"]["pass"], got["pass.json"]["b0_reference"]), (self.passing, "committed"))
        self.q2 = self.queue(*self.after(self.out1, self.p1))

    def rel(self, factor):
        """factor[cell] = (K2, K3) as multiples of B0's median and, in one EW cell, of B0's maximum."""
        spike = np.zeros(FZ["U"].shape[1])
        spike[np.flatnonzero(FZ["U"][29])] = 1

        def rel(r, i):
            cell, k = r.split("_k")[0], "eavail" if "_k2_" in r else "q3"
            med, top = factor.get(cell, ((1, 1), (1, 1)))[0 if k == "eavail" else 1]
            return med * MED[k] + spike * (top * MAX[k] - med * MED[k]) + 0.001 * Z[i]
        return rel

    def settings(self, factor):
        got = self.k23(self.out1, self.p1, self.fill(self.q2, self.rel(factor), SMALL))[1]
        return got["table.json"]["settings"], got["selection.json"]

    def test_edges_and_order(self):
        ok, bad = 1.099, 1.101
        table, sel = self.settings({"D64_c0.01": ((ok, ok), (-ok, -ok))})
        self.assertEqual({n: table[n]["eligible"] for n in sd.NAMES}, {n: n in self.passing for n in sd.NAMES})
        self.assertEqual((sel["selected"], sel["eligible"]), ("D64_c0.01", ["D64_c0.01", "D64_c0.001", "D128_c0.01"]))  # smaller D, larger c
        self.assertEqual((sel["config"], sel["config_sha256"]), ("c2_D64_c0.01.json", sha(self.dir / "prep/c2_D64_c0.01.json")))
        self.assertEqual(table["D64_c0.0001"]["K2"], "not run: K1 did not pass")
        self.assertEqual(table["B0"]["K2_reference"], {"n": 60, "ew_median_abs_pct": 100 * MED["eavail"], "ew_max_abs_pct": 100 * MAX["eavail"]})
        for k, which in (("K2", 0), ("K3", 1)):
            for fault in ((bad, 1), (1, bad), (-bad, 1), (1, -bad)):
                pair = [(1, 1), (1, 1)]
                pair[which] = fault
                table, sel = self.settings({"D64_c0.01": pair})
                self.assertEqual((sel["selected"], table["D64_c0.01"][k], table["D64_c0.01"]["eligible"]), ("D64_c0.001", "fail", False))
        table, sel = self.settings({n: ((bad, 1), (1, 1)) for n in self.passing})
        self.assertEqual((sel["verdict"], sel["selected"], sel["eligible"], sel["decided_at"]), ("STOP", None, [], "K2K3"))
        self.assertEqual(sum(table["D64_c0.01"]["overlap_paths"].values()), 60)

    def test_refused_and_broken_rows(self):
        p = self.fill(self.q2, self.rel({}), SMALL)
        self.refuse_row(p, self.q2, "D64_c0.01_k3_s702005")
        out, got, _ = self.k23(self.out1, self.p1, p)
        record = next(p.glob("dev/D64_c0.01/k3/*.refused.json"))
        want = {"products_sha256sums": sha(p / "SHA256SUMS"), "sha256sums": sha(self.q2 / "SHA256SUMS"),
                "refused": {"D64_c0.01_k3_s702005": {"sha256": sha(record), "slurm_job": "123"}}}
        self.assertEqual(got["table.json"]["k23_record"], want)
        self.assertEqual((got["selection.json"]["table_sha256"], got["selection.json"]["k1_products_sha256sums"]),
                         (sha(out / "table.json"), sha(self.p1 / "SHA256SUMS")))
        entry = got["table.json"]["settings"]["D64_c0.01"]
        self.assertEqual((entry["K2"], entry["K3"], entry["refused_rows"], entry["eligible"]), ("pass", "fit refused at max_iter", ["D64_c0.01_k3_s702005"], False))
        self.assertEqual(got["selection.json"]["selected"], "D64_c0.001")
        self.refuse_row(p, self.q2, "D64_c0.001_k2_s701004")  # and one in K2
        got = self.k23(self.out1, self.p1, p)[1]
        self.assertEqual((got["table.json"]["settings"]["D64_c0.001"]["K2"], got["selection.json"]["selected"]), ("fit refused at max_iter", "D128_c0.01"))
        p = self.fill(self.q2, self.rel({}), SMALL)
        run = lambda x: self.k23(self.out1, self.p1, x)  # noqa: E731
        path = p / "dev/D64_c0.001/k2/eavail_shape_a1_s701002.npz"
        row = next(r for r in ss.rows_of({"queue.tsv": (self.q2 / "queue.tsv").read_bytes()}) if r[0] == "D64_c0.001_k2_s701002")
        t = truth(SMALL)
        self.product(path, row, t, t, eavail_ratio_sha256="0" * 64)
        self.refuses(self.sums(p), "eavail_ratio_sha256", run)
        self.product(path, row, t * np.nan, t)
        self.refuses(self.sums(p), "not finite", run)
        path.unlink()
        self.refuses(self.sums(p), "does not list exactly this K2/K3 queue's outputs", run)

    def test_the_ratio_file_is_checked(self):
        p = self.fill(self.q2, self.rel({}), SMALL)
        with mock.patch.object(sd, "eavail_check", side_effect=sd.DevRefusal("another ratio")):
            self.refuses(p, "another ratio", lambda x: self.k23(self.out1, self.p1, x))

    def test_products_swapped_after_the_read_change_nothing(self):
        """The attack that selected D64_c0.01 instead of D128_c0.01: products and list replaced between the checks and the numbers."""
        bad = ((1.2, 1), (1, 1))
        pinned = self.fill(self.q2, self.rel({"D64_c0.01": bad, "D64_c0.001": bad}), SMALL)
        others = self.fill(self.q2, self.rel({}), SMALL)
        real, calls = ss.checked, []

        def checked(*a):
            calls.append(1)
            if len(calls) == 2:  # the K2 and K3 products
                shutil.copytree(others, pinned, dirs_exist_ok=True)
            return real(*a)
        with mock.patch.object(ss, "checked", checked):
            got = self.k23(self.out1, self.p1, pinned)[1]
        self.assertEqual((len(calls), got["selection.json"]["selected"]), (2, "D128_c0.01"))
        self.assertEqual(self.k23(self.out1, self.p1, pinned)[1]["selection.json"]["selected"], "D64_c0.01")

    def test_pass_record_must_follow_from_the_products(self):
        p = self.fill(self.q2, self.rel({}), SMALL)
        rec = json.loads((self.out1 / "pass.json").read_text())
        (self.out1 / "pass.json").write_bytes(sd.dump({**rec, "pass": ["D64_c0.0001"]}))
        self.refuses(p, "not what these K1 products give", lambda x: self.k23(self.out1, self.p1, x))

    def test_b0_rerun_is_the_reference(self):
        self.old["K1"]["B0_same_seeds"]["max_abs_t"] *= 1 + 1e-5
        out, got, _ = self.k1(self.p1)
        self.assertEqual(got["pass.json"]["b0_reference"], "rerun")
        self.assertEqual([[w in n for w in ("iterations", "20", "60", "No limit changes")] for n in got["table.json"]["notes"]], [[True, False, False, False], [False, True, True, True]])
        self.q2, self.out1 = self.queue(*self.after(out, self.p1)), out
        half = ((0.5, 0.5), (0.5, 0.5))
        table, sel = self.settings({"B0": half, "D64_c0.01": ((0.56, 0.5), (0.5, 0.5)), "D64_c0.001": ((0.54, 0.54), (0.54, 0.54))})
        self.assertEqual((sel["selected"], sel["eligible"], table["B0"]["K2_reference"]["n"]), ("D64_c0.001", ["D64_c0.001"], 20))


class ProbesTest(Base):
    def test_probes(self):
        q1, p1 = self.good_k1(["D64_c0.01"], 1e-42)
        out1 = self.k1(p1)[0]
        q2 = self.queue(*self.after(out1, p1))
        out2, got, _ = self.k23(out1, p1, self.fill(q2, lambda r, i: 0.001 * Z[i], 1e-42))
        self.assertEqual(got["selection.json"]["selected"], "D64_c0.01")
        sel = f"{out2 / 'selection.json'}:{sha(out2 / 'selection.json')}"
        qdir = self.dir / "probes"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ss.main(["probes-queue", *self.common, "--selection", sel, "--out", str(qdir)]), 0)
        rows = ss.rows_of({"queue.tsv": (qdir / "queue.tsv").read_bytes()})
        self.assertEqual(len(rows), 104)
        self.assertEqual([r[0] for r in rows[:5]], [f"D64_c0.01_k4_{x}" for x in ("base", "seed43", "perm1", "perm2")] + ["D64_c0.01_k5_b1"])
        self.assertTrue(all(r[r.index("--pseudo-seed") + 1] == "700000" for r in rows))
        added = {r[0].rpartition("_")[2]: r[r.index("--threads") + 2:r.index("--out")] for r in rows[:5]}
        self.assertEqual(added, {"base": [], "seed43": ["--estimator-seed", "43"], "perm1": ["--permute-seed", "1"],
                                 "perm2": ["--permute-seed", "2"], "b1": ["--bootstrap-seeds", "1:1"]})
        self.assertEqual(sd.row_product(rows[-1]), f"{ROOT}/dev/D64_c0.01/k5/b100/boot_b100.npz")
        base = 0.001 * Z[0]
        boot = {f"D64_c0.01_k5_b{b}": base + 0.002 * spread(100)[b - 1] for b in range(1, 101)}  # standard deviation 0.002
        moves = {"D64_c0.01_k4_seed43": base + 0.00008, "D64_c0.01_k4_perm1": base - 0.00012}

        def run(change=None, scale=1e-42):
            p = self.fill(qdir, lambda r, i: {**moves, **boot, **(change or {})}.get(r, base), scale)
            return p, lambda x: self.run_select("probes", "--products", p1, "--selection", sel, "--probe-products", x,
                                                "--probe-sums", sha(x / "SHA256SUMS"))
        p, go = run()
        doc = go(p)[1]["probes.json"]
        moved = doc["K4"]["max_abs_over_own_sigma"]
        for k, v in {"seed43": 0.04, "perm1": 0.06, "perm2": 0.0}.items():
            self.assertAlmostEqual(moved[k], v, 9)
        self.assertEqual((doc["K4"]["limit"], doc["K4"]["within_limit"], doc["K4"]["base_equals_k1_product_bit_for_bit"], doc["gating"]), (0.05, False, True, False))
        self.assertEqual(doc["K5"]["replicas"], 100)
        np.testing.assert_allclose(doc["K5"]["sigma"], 0.002 * (FZ["U"] @ truth(1e-42)), rtol=1e-9)
        self.assertTrue(doc["K5"]["K1_criterion_with_own_sigma"]["pass"])
        other = run({"D64_c0.01_k4_base": base * (1 + 1e-9)})[0]
        self.assertFalse(go(other)[1]["probes.json"]["K4"]["base_equals_k1_product_bit_for_bit"])
        self.refuse_row(other, qdir, "D64_c0.01_k4_perm1")
        self.refuses(other, "need every product", go)
        victim = p / "dev/D64_c0.01/k5/b7/boot_b7.npz"
        victim.unlink()
        self.refuses(self.sums(p), "does not list exactly this K4/K5", go)
        self.refuses(run({r: base for r in boot})[0], "holds the same numbers as", go)
        still = FZ["U"][29] != 0
        self.refuses(run({r: np.where(still, base, v) for r, v in boot.items()})[0], "a sigma is 0", go)
        self.assertEqual((doc["selection_sha256"], json.loads((qdir / "queue.json").read_text())["selection_sha256"]), (sel[-64:], sel[-64:]))
        self.refuses(run({"D64_c0.01_k5_b7": np.nan})[0], "not finite", go)
        self.refuses(run({"D64_c0.01_k4_perm2": np.nan})[0], "not finite", go)
        near = go(run({"D64_c0.01_k4_seed43": base, "D64_c0.01_k4_perm1": base + 0.00009})[0])[1]["probes.json"]["K4"]
        self.assertTrue(near["within_limit"])
        self.refuses(run({r: base + 1e-13 * i for i, r in enumerate(boot)} | {"D64_c0.01_k4_seed43": 1e300})[0], "not finite", go)
        off = run()[0]
        row = next(r for r in rows if r[0] == "D64_c0.01_k5_b7")
        t = truth(1e-42)
        self.product(off / sd.row_product(row)[len(ROOT) + 1:], row, t, t * (1 + 1e-9))
        self.refuses(self.sums(off), "different experiment", go)
        stop = json.loads((out2 / "selection.json").read_text())
        path = self.dir / "sel.json"
        path.write_text(json.dumps({**stop, "k1_products_sha256sums": "0" * 64}))  # selected from other K1 products
        self.refuses(p, "K1 products' SHA256SUMS does not hash", lambda x: self.run_select(
            "probes", "--products", p1, "--selection", f"{path}:{sha(path)}", "--probe-products", x, "--probe-sums", sha(x / "SHA256SUMS")))
        less = Path(shutil.copytree(p1, self.dir / "less"))
        self.refuse_row(less, q1, "D64_c0.01_k1_s700007")
        path.write_text(json.dumps({**stop, "k1_products_sha256sums": sha(less / "SHA256SUMS")}))
        self.refuses(p, "has a refused K1 row", lambda x: self.run_select(
            "probes", "--products", less, "--selection", f"{path}:{sha(path)}", "--probe-products", x, "--probe-sums", sha(x / "SHA256SUMS")))
        for change in ({"selected": None}, {"config_sha256": "0" * 64}, {"account": "m5425"}, {"note": 1}, {"eligible": []}, {"eligible": "all"}, {"eligible": None},
                       {"eligible": ["D64_c0.001", "D64_c0.01"]}, {"eligible": ["D64_c0.01", "D128_c0.0001", "D128_c0.01"]}, {"selected": "D256_c0.001"}):
            path = self.dir / "sel.json"
            path.write_text(json.dumps({**stop, **change}))
            self.refuses(p, "selects no setting", lambda x: self.run_select("probes-queue", "--selection", f"{path}:{sha(path)}"))
        for text, why in (("[]", "selects no setting"), ("{", "is not JSON")):
            path.write_text(text)
            self.refuses(p, why, lambda x: self.run_select("probes-queue", "--selection", f"{path}:{sha(path)}"))


class SmallRulesTest(unittest.TestCase):
    def test_b0_edge(self):
        """The tolerance is relative to the committed number."""
        old = {"n_abs_t_gt_3.6": 0, **{k: 1.0 for k in ss.B0_COMPARED}}
        receipt = {"K1": {"B0_same_seeds": old}}
        for k in ss.B0_COMPARED:
            for v, want in ((1.0000009999, True), (0.9999990001, True), (1.0000010000005, False), (0.9999989999, False)):
                with self.subTest(k, v=v):
                    self.assertIs(ss.b0_is_the_old_one({**old, k: v}, receipt), want)
        self.assertFalse(ss.b0_is_the_old_one({**old, "n_abs_t_gt_3.6": 1}, receipt))

    def test_the_limits_themselves(self):
        """At a limit a setting passes; the next number above it fails, with either sign. K1 looks at all 153 functionals."""
        crit = FULL["crit"]["C3"]
        limits = crit["t_crit"], crit["mean_pull_max"], crit["t_with_pull"]
        self.assertEqual(limits, (3.6, 0.5, 3.0))
        up = lambda v: float(np.nextafter(v, 9))  # noqa: E731
        for t, pull, want in ((3.6, 0.0, True), (up(3.6), 0.0, False), (up(3.0), 0.5, True), (3.0, up(0.5), True), (up(3.0), up(0.5), False)):
            for sign in (1, -1):
                for at in (0, 41, 42, 152):
                    pt = {"t": np.zeros(153), "mean_pull": np.zeros(153)}
                    pt["t"][at], pt["mean_pull"][at] = sign * t, sign * pull
                    with self.subTest(t=t, pull=pull, sign=sign, at=at):
                        self.assertIs(ss.ac.c3(pt, crit)["pass"], want)
        ref = {"ew_median_abs_pct": 0.7, "ew_max_abs_pct": 3.1}
        edge = {k: 1.1 * v for k, v in ref.items()}
        self.assertEqual(FULL["crit"]["departure_not_worse_relative"], 0.1)
        self.assertTrue(ss.not_worse(edge, ref, 0.1))
        for k in ref:
            self.assertFalse(ss.not_worse({**edge, k: up(edge[k])}, ref, 0.1))
        old = {"n_abs_t_gt_3.6": 0, **{k: 0.0 for k in ss.B0_COMPARED}}  # a tolerance of 0: equal numbers agree
        self.assertTrue(ss.b0_is_the_old_one(dict(old), {"K1": {"B0_same_seeds": old}}))

    def test_which_functionals_count(self):
        """A bias in one functional: K1 sees it in any of the 153, the median and maximum of K2 and K3 only in the first 42, whatever its sign."""
        fz = {"U": np.eye(153)}
        for at, counts in ((0, True), (41, True), (42, False), (152, False)):
            for sign in (1, -1):
                raws = []
                for i in range(20):
                    x = 1 + 0.001 * Z[i] + sign * 0.5 * (np.arange(153) == at)
                    stream = io.BytesIO()
                    np.savez(stream, xsec_flat=x, xtrue_flat=np.ones(153), meta="{}")
                    raws.append(stream.getvalue())
                pt = ss.point("a test", raws, fz, np.ones(153))
                with self.subTest(at=at, sign=sign):
                    self.assertAlmostEqual(pt["summary"]["ew_max_abs_pct"], 50.0 if counts else 0.0, 9)
                    self.assertFalse(ss.ac.c3(pt, FULL["crit"]["C3"])["pass"])

    def test_two_rows_with_one_output(self):
        with tempfile.TemporaryDirectory() as d:
            sums = Path(d) / "SHA256SUMS"
            sums.write_text(f"{'0' * 64}  a.npz\n")
            tsv = b"r1\t1\tx.py\t--out\t/r/a.npz\nr2\t1\tx.py\t--out\t/r/a.npz\n"
            with self.assertRaisesRegex(sd.DevRefusal, "two K1 rows name one output"):
                sd.k1_products_check(Path(d), sha(sums), tsv, "/r")


class RunRowTest(unittest.TestCase):
    """run-row starts a real process. The program in it is smooth_candidate.py with a main that only fits or fails."""
    FIT = '''
def main(argv=None):
    import numpy as np, srff_refine, time
    rng = np.random.default_rng(1)
    feat, w = rng.normal(size=(60, 5)), np.where(rng.random(60) < 0.7, 1.0, -0.5)
    freq, phase = srff_refine.draw_frequencies(5, 64, 1)
    try:
        srff_refine.refine_stay_positive_srff(feat, w, mean=feat.mean(0), sd=feat.std(0), freq=freq, phase=phase, lam=1e-3,
                                              threads=THREADS, tol=1e-10, max_iter=MAX_ITER)
    except srff_refine.SRFFRefusal as exc:
        raise SmoothRefusal(str(exc)) from exc
    Path(sys.argv[-1]).parent.mkdir(parents=True, exist_ok=True)
    Path(sys.argv[-1]).write_text("product")
    return 0
'''

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="m2b-row-"))
        self.addCleanup(shutil.rmtree, self.dir)
        for rel in sd.CODE_FILES:
            (self.dir / rel).parent.mkdir(exist_ok=True)
            shutil.copy(ND.parent / rel, self.dir / rel)
        shutil.copy(ND.parent / "2d-unfolding/spl_refine.py", self.dir / "2d-unfolding")
        self.program = self.dir / "nd-unfolding/smooth_candidate.py"
        self.source = self.program.read_text()
        self.out = self.dir / "root/dev/x/k1/p.npz"
        self.row = ["x_k1_s1", "1", "smooth_candidate.py", "--candidate", "C2", "--config", f"/c.json:{'d' * 64}", "--", "--pseudo-seed", "1", "--out", str(self.out)]
        for patcher in (mock.patch.object(sd, "_ND", self.dir / "nd-unfolding"), mock.patch.dict(
                os.environ, {**{v: "1" for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}, "SLURM_JOB_ID": "123"})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_row(self, main, row=None):
        head, sep, tail = self.source.rpartition('\nif __name__ == "__main__":')
        self.program.write_text(head + "\n" + main + sep + tail)
        queue = self.dir / "queue.tsv"
        queue.write_text("\t".join(row or self.row) + "\n")
        err = io.TextIOWrapper(io.BytesIO())
        with contextlib.redirect_stderr(err):
            rc = sd.run_row(f"{queue}:{sha(queue)}", "x_k1_s1")
        self.said = err.buffer.getvalue().decode()
        return rc, queue

    def test_rows(self):
        record = Path(f"{self.out}.refused.json")
        fit = lambda n, threads=1: self.FIT.replace("MAX_ITER", str(n)).replace("THREADS", str(threads))  # noqa: E731
        others = {"wrong threads": (fit(1, 2), 1), "a crash": ("def main():\n    import os; os.kill(os.getpid(), 9)\n", 137),
                  "text, other code": ('def main():\n    print("SmoothRefusal: L-BFGS-B reached max_iter", file=sys.stderr); return 4\n', 4),
                  "another error after the text": (fit(1).replace("raise SmoothRefusal(str(exc)) from exc", "print(f'SmoothRefusal: {exc}', file=sys.stderr); raise KeyError(1)"), 1),
                  "program changed meanwhile": (fit(1).replace("    try:", "    open(__file__, 'a').write('#')\n    try:"), 1),
                  "product there": (fit(1).replace("    try:", "    Path(sys.argv[-1]).parent.mkdir(parents=True); Path(sys.argv[-1]).write_text('p')\n    try:"), 1)}
        for label, (main, want) in others.items():
            with self.subTest(label):
                self.assertEqual(self.run_row(main)[0], want, self.said)
                self.assertFalse(record.exists())
        shutil.rmtree(self.dir / "root")
        self.assertEqual(self.run_row(fit(1), [*self.row[:10], "--bootstrap-seeds", "1:1", "--out", str(self.out)])[0], 1)
        self.assertFalse((self.dir / "root").exists())
        b0 = self.dir / "nd-unfolding/s5e_candidate.py"
        real = b0.read_bytes()
        b0.write_text('import sys\nprint("SmoothRefusal: L-BFGS-B reached max_iter", file=sys.stderr)\nsys.exit(1)\n')  # B0 has no such refusal
        self.assertEqual(self.run_row(fit(1), [*self.row[:2], "s5e_candidate.py", *self.row[3:]])[0], 1)
        self.assertFalse((self.dir / "root").exists())
        b0.write_bytes(real)
        with self.assertRaisesRegex(sd.DevRefusal, "not one runnable row"):  # the queue can name two programs only
            self.run_row(fit(1), [*self.row[:2], "s5n_pseudo.py", *self.row[3:]])
        with self.assertRaisesRegex(sd.DevRefusal, "'x_k1_s1' is not one runnable row"):
            self.run_row(fit(1), self.row[:1])
        for job in ("", "none"):
            with self.subTest(job=job), mock.patch.dict(os.environ, {"SLURM_JOB_ID": job}), self.assertRaisesRegex(sd.DevRefusal, "only in a Slurm job"):
                self.run_row(fit(1))

        def half(path, data):
            with open(path, "wb") as stream:
                stream.write(data[:300])
            raise OSError("disk full")
        with mock.patch.object(Path, "write_bytes", half), self.assertRaisesRegex(OSError, "disk full"):  # no half record, and the row can run again
            self.run_row(fit(1))
        self.assertFalse(record.exists())
        real_write, writers = Path.write_bytes, []

        def two(path, data):
            """The first run-row has written its record. Before it gives it its name, a second one of the same row starts to write, and is killed."""
            writers.append(path)
            if len(writers) == 1:
                real_write(path, data)
                with mock.patch.object(os, "getpid", return_value=-1), self.assertRaisesRegex(OSError, "disk full"):
                    self.run_row(fit(1))
            else:
                half(path, data)
        with mock.patch.object(Path, "write_bytes", two):
            self.assertEqual(self.run_row(fit(1))[0], 1, self.said)
        self.assertEqual((len(writers), json.loads(record.read_text())["exit_code"]), (2, 1))
        shutil.rmtree(self.dir / "root")
        rc, queue = self.run_row(fit(1))
        self.assertEqual((rc, [f.name for f in record.parent.iterdir()]), (1, [record.name]), self.said)
        doc = json.loads(record.read_text())
        self.assertEqual((doc["exit_code"], doc["refusal"], doc["config_sha256"], doc["queue_sha256"], doc["row"]), (1, "L-BFGS-B reached max_iter", "d" * 64, sha(queue), self.row))
        self.assertEqual(doc["code_sha256"]["smooth_candidate.py"], sha(self.program))
        self.assertEqual(doc["stderr"], self.said)
        (self.dir / "root/SHA256SUMS").write_text(f"{sha(record)}  dev/x/k1/p.npz.refused.json\n")  # and the reader takes it
        check = lambda: sd.k1_products_check(self.dir / "root", sha(self.dir / "root/SHA256SUMS"), queue.read_bytes(), str(self.dir / "root"))  # noqa: E731
        self.assertEqual(check(), ({}, {"x_k1_s1": {"sha256": sha(record), "slurm_job": "123"}}))
        boot = ["x_k5_b1", *self.row[1:10], "--bootstrap-seeds", "1:1", "--out", str(self.dir / "boot/dev/k5")]  # a bootstrap has no such refusal
        tsv = ("\t".join(boot) + "\n").encode()
        there = self.dir / "boot/dev/k5/boot_b1.npz.refused.json"
        there.parent.mkdir(parents=True)
        there.write_bytes(sd.dump({**sd.refused_record(boot, hashlib.sha256(tsv).hexdigest(), sd.code_sha256()), "slurm_job": "123", "stderr": self.said}))
        (self.dir / "boot/SHA256SUMS").write_text(f"{sha(there)}  dev/k5/boot_b1.npz.refused.json\n")
        with self.assertRaisesRegex(sd.DevRefusal, "is not this row's record of a max_iter refusal"):
            sd.k1_products_check(self.dir / "boot", sha(self.dir / "boot/SHA256SUMS"), tsv, str(self.dir / "boot"))
        with self.assertRaisesRegex(sd.DevRefusal, "a row runs once"):
            self.run_row(fit(1))
        record.unlink()
        self.assertEqual(self.run_row(fit(3000))[0], 0, self.said)
        self.assertTrue(self.out.exists() and not record.exists())
        with self.assertRaisesRegex(sd.DevRefusal, "a row runs once"):
            self.run_row(fit(3000))
        with self.assertRaisesRegex(sd.DevRefusal, "not one runnable row"):
            self.run_row(fit(1), ["other", *self.row[1:]])
        for extra in (["--data"], ["--data", "1"], ["--da", "1"], ["--truth=nominal", "1"], ["--construction", "data"], ["--threads", "--data"], ["--permute-seed"],
                      ["--pseudo-seed", "2"], ["--", "x"]):
            for program in ("smooth_candidate.py", "s5e_candidate.py"):
                with self.subTest(extra), self.assertRaisesRegex(sd.DevRefusal, "observed data is refused"):
                    self.run_row(fit(1), [*self.row[:2], program, *self.row[3:], *extra])
        with self.assertRaisesRegex(sd.DevRefusal, "observed data is refused"):
            self.run_row(fit(1), [*self.row[:8], "--out", str(self.out)])
        with self.assertRaisesRegex(sd.DevRefusal, "observed data is refused"):
            self.run_row(fit(1), [x for x in self.row if x != "--"])
        smoke = shutil.copy(queue, self.dir / "smoke.tsv")
        with self.assertRaisesRegex(sd.DevRefusal, "takes queue.tsv"):
            sd.run_row(f"{smoke}:{sha(smoke)}", "other")


class RealProgramTest(unittest.TestCase):
    """The real programs on made-up events; only LightGBM and ROOT are stand-ins. The checks must take real products."""
    LIGHTGBM = '''
import numpy as np
__version__ = "stand-in"
class LGBMClassifier:
    def __init__(self, **k): self.k = k
    def get_params(self): return dict(self.k)
    def set_params(self, **k): self.k.update(k); return self
    def fit(self, x, y, sample_weight=None): self.p = float(np.average(y, weights=sample_weight)); return self
    def predict_proba(self, x): p = np.clip(self.p + 1e-3 * np.tanh(np.asarray(x, float)[:, 0]), 0.01, 0.99); return np.column_stack([1 - p, p])
class LGBMRegressor(LGBMClassifier):
    def predict(self, x): return np.full(len(x), self.p)
'''

    def test_real_products(self):
        import project_cov_nd as pc
        import s5c_coverage

        d = Path(tempfile.mkdtemp(prefix="m2b-real-"))
        self.addCleanup(shutil.rmtree, d)
        rng = np.random.default_rng(5)
        edges = [np.asarray(pc.AXIS_EDGES[a], float) for a in s5c_coverage.AXES]
        events = lambda n: np.column_stack([rng.uniform(e[0], e[-1], n) for e in edges]).astype(np.float32)  # noqa: E731
        n, shape = 3000, tuple(len(e) - 1 for e in edges)
        gen = events(n)
        np.savez(d / "in.npz", MCgen=gen, MCreco=np.clip(gen * 1.01, 0, None), measured=events(5), pass_reco=np.ones(n, bool),
                 pass_truth=np.ones(n, bool), w_truth=np.ones(n), w_reco=np.ones(n), measured_weights=np.ones(5),
                 denom_nd=np.ones(shape), flux=np.ones(shape[0]), data_pot=1.0, n_nucleons=1.0, nedges=5,
                 **{f"edges_{i}": e for i, e in enumerate(edges)})
        np.savez(d / "bkg.npz", bkg_reco=events(600), bkg_w=np.full(600, 0.5), bkg_nd=np.ones(1), meta=json.dumps({"npz_sha256": sha(d / "in.npz")}))
        (d / "stubs").mkdir()
        (d / "stubs/lightgbm.py").write_text(self.LIGHTGBM)
        (d / "stubs/ROOT.py").write_text("class _Any:\n    def __getattr__(self, n): return _Any()\n    def __call__(self, *a, **k): return _Any()\n"
                                         "def __getattr__(n): return _Any()\n")
        env = {**os.environ, "PYTHONPATH": str(d / "stubs"), "SLURM_JOB_ID": "123", **{v: "32" for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")}}

        def run(program, *args):
            got = subprocess.run([sys.executable, "-B", str(ND / program), *map(str, args)], env=env, cwd=d, capture_output=True, text=True)
            self.assertEqual(got.returncode, 0, got.stderr[-3000:])
        state = ss.STATE
        run("smooth_dev.py", "manifests", "--npz", d / "in.npz", "--bkg", d / "bkg.npz", "--expect-npz-sha256", sha(d / "in.npz"),
            "--expect-bkg-sha256", sha(d / "bkg.npz"), "--sigma", f"{state / 's5n/stage1/dev_receipt.json'}:{sd.SIGMA_SHA256}",
            "--names", f"{state / 's5e/cand/assess_receipt.json'}:{sd.NAMES_SHA256}", "--out", d / "prep")
        prep_path, prep_sha, prep = sd.load_prep(f"{d / 'prep/prep.json'}:{sha(d / 'prep/prep.json')}")
        build = lambda account, after=None, table=None: sd.build_queue(  # noqa: E731
            prep_path, prep_sha, prep, str(d / "in.npz"), str(d / "bkg.npz"), str(d / "root"), account, after, table, str(ND.parent))
        q = {"build": build, "root": str(d / "root"), "account": "m3246_g", "prep_sha": prep_sha}
        nm = "D64_c0.01"
        k23 = build("m3246_g", None, {"pass": [nm], "b0_reference": "rerun", "k1_products_sha256sums": None})
        rows = {r[0]: r for r in ss.rows_of(build("m3246_g")) + ss.rows_of(k23) + ss.rows_of(ss.probe_queue(q, nm, "0" * 64))}
        some = [f"{nm}_k1_s700000", "B0_k1_s700000", f"{nm}_k2_s701001", "B0_k3_s702000", f"{nm}_k4_seed43", f"{nm}_k4_perm1", f"{nm}_k5_b7"]
        queue = d / "queue.tsv"
        queue.write_text("".join("\t".join(rows[r]) + "\n" for r in some))
        for r in some:
            run("smooth_dev.py", "run-row", "--queue", f"{queue}:{sha(queue)}", "--row", r)
        files = {r: Path(sd.row_product(rows[r])).read_bytes() for r in some}
        metas = ss.checked(files, [rows[r] for r in some], prep, {"U": np.zeros((1, int(np.prod(shape)))), "code": sd.code_sha256()})
        self.assertEqual(list(metas), some)
        self.assertFalse(list(d.rglob("*.refused.json")))
        with self.assertRaisesRegex(sd.DevRefusal, "differs from its row"):  # and not another row's
            ss.checked({some[0]: files[some[2]]}, [rows[some[0]]], prep, {"U": np.zeros((1, int(np.prod(shape)))), "code": sd.code_sha256()})
        # a row run through run-row equals the direct call, apart from its times
        for r in some[:2]:
            direct = d / f"direct_{r}.npz"
            run(rows[r][2], *rows[r][3:-1], direct)
            with np.load(io.BytesIO(files[r])) as a, np.load(direct) as b:
                self.assertEqual(sorted(a.files), sorted(b.files))
                for k in ("xsec_flat", "xtrue_flat", "shape"):
                    self.assertEqual((a[k].dtype, a[k].tobytes()), (b[k].dtype, b[k].tobytes()))
                self.assertGreater(np.count_nonzero(a["xsec_flat"]), 100)
                timeless = lambda o: {k: timeless(v) for k, v in o.items() if not k.startswith("seconds")} if isinstance(o, dict) else o  # noqa: E731
                self.assertEqual(timeless(json.loads(str(a["meta"]))), timeless(json.loads(str(b["meta"]))))


if __name__ == "__main__":
    unittest.main()
