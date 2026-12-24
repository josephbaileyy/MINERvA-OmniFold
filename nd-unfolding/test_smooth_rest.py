"""EST-7 on temporary, invented inputs and the committed development rules."""
import builtins
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np

import smooth_c4_row as c4row
import smooth_rest as rest
import smooth_candidate as sc
import smooth_dev as sd
import smooth_select as ss
import s5n_pseudo
from test_smooth_select import Base as C2Fixture, FZ, Z, SMALL, truth
from test_smooth_dev import window_only

ND = Path(__file__).resolve().parent
C3P = ("c0.01", "c0.001", "c0.0001", "c1e-05", "c1e-06")
C4 = ("h2_w32", "h3_w32", "h2_w64", "h3_w64", "h2_w128", "h3_w128")
GRIDS = {"C3P": C3P, "C4": C4}
C3P_SETTINGS = (0.01, 0.001, 0.0001, 0.00001, 0.000001)
C4_SETTINGS = ((2, 32), (3, 32), (2, 64), (3, 64), (2, 128), (3, 128))
C4_FIXED = {"lr": 0.001, "betas": [0.9, 0.999], "eps": 1e-8, "weight_decay": 0.01, "epochs": 20,
            "batch_size": 4096, "seed": 2042, "device": "cpu", "threads": 32}
C3P_FIXED = {"tol": 1e-10, "max_iter": 3000, "threads": 32}
TEXTS = ("L-BFGS-B reached max_iter", "L-BFGS-B stopped at max_iter",
         "Non-finite minibatch loss encountered during training.", "Non-finite evaluation logits encountered.")
MODULES = {"C3P": "spl_refine.py", "C4": "mlp_refine.py"}
PROGRAMS = {"C3P": "smooth_candidate.py", "C4": "smooth_c4_row.py"}
STATUS = {"C3P": "fit refused at max_iter", "C4": "fit refused: non-finite"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pin(path):
    return f"{path}:{sha(path)}"


def rows(path, name="queue.tsv"):
    return ss.rows_of({"queue.tsv": (path / name).read_bytes()})


def cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = rest.main(list(map(str, argv)))
    return rc, out.getvalue(), err.getvalue()


class Fixture:
    def __init__(self, test, candidate):
        self.test, self.candidate = test, candidate
        self.grid, self.c4 = GRIDS[candidate], candidate == "C4"
        self.dev = rest.Development(candidate)
        self.sd, self.ss = self.dev.sd, self.dev.ss
        temp = tempfile.TemporaryDirectory()
        test.addCleanup(temp.cleanup)
        self.d = Path(temp.name)
        self.root = "/fake/jobs"
        self.npz, self.bkg = self.d / "analysis.npz", self.d / "dump.npz"
        self.invalid = np.array([object()], dtype=object)
        window_only(self.npz, measured=self.invalid, MCgen=self.invalid, measured_weights=self.invalid)
        reco = np.random.default_rng(51).uniform(-1, 0.4, (40, 5))
        w = np.ones(42)
        w[0], w[1] = 0, -1
        np.savez(self.bkg, bkg_reco=np.vstack([reco, np.full((2, 5), 0.9)]), bkg_w=w,
                 bkg_nd=self.invalid, meta=json.dumps({"npz_sha256": sha(self.npz)}))
        self.template = reco[2:]
        self.prep_dir = self.make_prep()
        self.prep_path = self.prep_dir / "prep.json"
        self.prep = json.loads(self.prep_path.read_text())
        self.code = self.sd.code_sha256()
        self.old = copy.deepcopy(FZ["b0"])

    def folder(self):
        return Path(tempfile.mkdtemp(dir=self.d))

    def make_prep(self):
        out = self.folder()
        state = ss.STATE
        self.dev.manifests(self.npz, self.bkg, sha(self.npz), sha(self.bkg),
                           pin(state / "s5n/stage1/dev_receipt.json"), pin(state / "s5e/cand/assess_receipt.json"), out)
        return out

    def common(self):
        return ["--prep", pin(self.prep_path), "--npz", str(self.npz), "--bkg", str(self.bkg), "--root", self.root]

    def queue(self, *args, ok=True):
        out = self.folder()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            rc = self.sd.main(["queue", *self.common(), "--out", str(out), *map(str, args)])
        self.test.assertEqual(rc, 0 if ok else 2, err.getvalue())
        return out

    def select(self, sub, *args, ok=True, common=None):
        out = self.folder()
        fz = self.ss.frozen()
        fz.update(U=FZ["U"], b0=self.old)
        with mock.patch.object(self.ss, "frozen", return_value=fz), contextlib.redirect_stdout(io.StringIO()), \
                        contextlib.redirect_stderr(io.StringIO()) as err:
            rc = self.ss.main([sub, *(common or self.common()), "--out", str(out), *map(str, args)])
        self.test.assertEqual(rc, 0 if ok else 2, err.getvalue())
        if not ok:
            self.test.assertEqual(list(out.iterdir()), [])
        return out

    def config(self, nm):
        return f"{self.candidate.lower()}_{nm}.json"

    def meta(self, row):
        # Start with the existing independent B0 fixture for common pseudo metadata.
        base_row = [*row[:2], "s5e_candidate.py", *row[3:]]
        meta = C2Fixture.meta(self, base_row)
        meta.update(input_npz_sha256=sha(self.npz), bkg_dump_sha256=sha(self.bkg))
        code = meta["code_sha256"]
        module = MODULES[self.candidate]
        if row[2] == "s5e_candidate.py":
            code.pop(module)
            return meta
        fname, _, cfg_sha = row[6].rpartition(":")
        doc = json.loads((self.prep_dir / Path(fname).name).read_text())
        code.update(candidate=self.candidate, config_sha256=cfg_sha, **{"smooth_candidate.py": self.code["smooth_candidate.py"]})
        identity = {"candidate": self.candidate, "module": module, "module_sha256": code[module],
                    "config_sha256": cfg_sha, "threads": 32, "n_rows_pinned": 3289238,
                    "n_rows_fit": 4100, "n_dropped": 1, "frac_clipped": 0.25, "seconds": 0.5}
        if self.c4:
            params = {k: doc[k] for k in C4_FIXED.keys() | {"n_hidden", "width"}}
            identity.update(seed=2042, torch_num_threads=32, torch_num_interop_threads=16)
        else:
            params = {k: doc[k] for k in C3P_FIXED.keys() | {"c"}}
            params["lam"] = doc["c"] * 3289238
            identity.update(lam=params["lam"], overlap_k=2048, overlap_seed=20261221,
                            overlap_path="subsample", overlap_n_rows=4100)
        meta["refinement"] = {"ran": True, "classifier_params": params, "identity": identity}
        return meta

    def target(self, out, row):
        name = sd.row_product(row).removeprefix(f"{self.root}/")
        return out / name

    def loss(self, row, path, i):
        doc = {"schema": "smooth-c4-loss/1", "epoch_loss": [i + j / 2 for j in range(20)],
               "rows_per_epoch": 4100, "minibatches_per_epoch": 2, "product_sha256": sha(path),
               "config_sha256": row[6].rpartition(":")[2],
               "code_sha256": {k: sha(p) for k, p in (("mlp_refine.py", ND.parent / "2d-unfolding/mlp_refine.py"),
                                                    ("smooth_c4_row.py", ND / "smooth_c4_row.py"))}}
        Path(f"{path}.loss.json").write_text(json.dumps(doc))

    def fill(self, queue, residual):
        products = self.folder()
        t = truth(SMALL)
        for row in rows(queue):
            seed = int(row[row.index("--pseudo-seed") + 1])
            i = seed % 1000
            path = self.target(products, row)
            path.parent.mkdir(parents=True, exist_ok=True)
            x = t * (1 + residual(row[0], i))
            np.savez(path, xsec_flat=x, xtrue_flat=t, shape=[len(t)], meta=json.dumps(self.meta(row)))
            if self.c4 and row[2] != "s5e_candidate.py":
                self.loss(row, path, i)
        return C2Fixture.sums(products)

    def refuse(self, queue, out, row_id, **changes):
        row = next(r for r in rows(queue) if r[0] == row_id)
        path = self.target(out, row)
        path.unlink()
        Path(f"{path}.loss.json").unlink(missing_ok=True)
        code = dict(self.code)
        if self.c4:
            code["smooth_c4_row.py"] = sha(ND / "smooth_c4_row.py")
        doc = {"schema": "smooth-dev-refused/1", "row": row, "queue_sha256": sha(queue / "queue.tsv"),
               "exit_code": 1, "refusal": "non-finite loss or evaluation logits" if self.c4 else TEXTS[1],
               "config_sha256": row[6].rpartition(":")[2], "code_sha256": code, "slurm_job": "13",
               "stderr": (f"Traceback\nsmooth_candidate.SmoothRefusal: {TEXTS[2]}\n" if self.c4 else
                          f"Traceback\nSmoothRefusal: {TEXTS[1]}\n")}
        Path(f"{path}.refused.json").write_text(json.dumps({**doc, **changes}))
        C2Fixture.sums(out)

    def k1(self, products, **options):
        return self.select("k1", "--products", products, "--sums", sha(products / "SHA256SUMS"), **options)

    def after_k1(self, out, products):
        return self.queue("--after-k1", pin(out / "pass.json"), "--k1-products", products, "--repo", "/repo")

    def k23(self, k1, products, later, **options):
        return self.select("k23", "--products", products, "--k1-pass", pin(k1 / "pass.json"), "--repo", "/repo",
                           "--k23-products", later, "--k23-sums", sha(later / "SHA256SUMS"), **options)


def read(out, file):
    return json.loads((out / file).read_text())


class PrepQueueTest(unittest.TestCase):
    def test_manifest_bytes_and_members(self):
        for candidate in GRIDS:
            with self.subTest(candidate):
                f = Fixture(self, candidate)
                allowed = {"nedges", *(f"edges_{i}" for i in range(5)), "bkg_reco", "bkg_w", "meta"}
                touched = set()
                first = np.load
                npz_type = np.lib.npyio.NpzFile
                get = npz_type.__getitem__

                def observe(archive, name):
                    self.assertIn(name, allowed)
                    touched.add(name)
                    return get(archive, name)

                with mock.patch.object(npz_type, "__getitem__", observe), mock.patch.object(
                        s5n_pseudo.s5c_unfold, "load_inputs", side_effect=AssertionError("observed")), mock.patch.object(
                        s5n_pseudo, "build_data", side_effect=AssertionError("observed")):
                    second = f.make_prep()
                self.assertIs(np.load, first)
                self.assertEqual(touched, allowed)
                self.assertEqual({p.name: p.read_bytes() for p in second.iterdir()},
                                 {p.name: p.read_bytes() for p in f.prep_dir.iterdir()})
                fixed = C4_FIXED if f.c4 else {**C3P_FIXED, "n_rows": 3289238}
                self.assertEqual(f.prep, {"schema": "smooth-rest-prep/1", "candidate": candidate, **fixed,
                                        "template_rows": 38, "template_sha256": hashlib.sha256(f.template.tobytes()).hexdigest(),
                                        "npz_sha256": sha(f.npz), "bkg_sha256": sha(f.bkg),
                                        "b0_k1_reuse": sd.B0_REUSE, "sigma_source": f.prep["sigma_source"],
                                        "manifests": {f.config(nm): sha(f.prep_dir / f.config(nm)) for nm in f.grid}})
                for nm, setting in zip(f.grid, C4_SETTINGS if f.c4 else C3P_SETTINGS):
                    path = f.prep_dir / f.config(nm)
                    doc = sc.load_manifest(path, sha(path))
                    expected = (sc.build_c4_manifest(f.template, *setting) if f.c4 else
                                sc.build_c3p_manifest(f.template, 3289238, setting, 1e-10, 3000, 32))
                    self.assertEqual(doc, expected)
                    self.assertEqual({k: doc[k] for k in fixed}, fixed)
                    self.assertEqual("n_rows" in doc, not f.c4)
                self.assertEqual(f.sd.load_prep(pin(f.prep_path))[2], f.prep)
                c2out = f.folder()
                ordinary = sd.manifests(f.npz, f.bkg, sha(f.npz), sha(f.bkg), pin(ss.STATE / "s5n/stage1/dev_receipt.json"),
                                        pin(ss.STATE / "s5e/cand/assess_receipt.json"), c2out)
                for k in ("template_rows", "template_sha256", "sigma_source", "b0_k1_reuse"):
                    self.assertEqual(f.prep[k], ordinary[k])
                for patch in ({"npz_sha256": "x" * 64}, {"bkg_sha256": "x" * 64}, {"template_sha256": "x" * 64},
                              {"template_rows": 0}, {"b0_k1_reuse": {}}, {"threads": 1}, {"manifests": {}},
                              {"candidate": "C2"}, {"schema": "smooth-dev-prep/1"}):
                    f.prep_path.write_bytes(sd.dump({**f.prep, **patch}))
                    with self.assertRaises(f.sd.DevRefusal):
                        f.sd.load_prep(pin(f.prep_path))
                f.prep_path.write_bytes(sd.dump(f.prep))
                manifest = f.prep_dir / f.config(f.grid[0])
                original = manifest.read_bytes()
                bad_docs = [json.loads((f.prep_dir / f.config(f.grid[1])).read_text()),
                            {**json.loads(original), "extra": 1},
                            (sc.build_c4_manifest(f.template + 1, 2, 32) if f.c4 else
                             sc.build_c3p_manifest(f.template + 1, 3289238, 0.01, 1e-10, 3000, 32))]
                for doc in bad_docs:
                    manifest.write_bytes(sd.dump(doc))
                    f.prep_path.write_bytes(sd.dump({**f.prep, "manifests": {**f.prep["manifests"], manifest.name: sha(manifest)}}))
                    with self.assertRaises(f.sd.DevRefusal):
                        f.sd.load_prep(pin(f.prep_path))

    def test_bad_inputs(self):
        for candidate in GRIDS:
            f = Fixture(self, candidate)
            sigma, names = pin(ss.STATE / "s5n/stage1/dev_receipt.json"), pin(ss.STATE / "s5e/cand/assess_receipt.json")
            out = f.folder()

            def run(**kw):
                args = dict(npz=f.npz, bkg=f.bkg, npz_sha=sha(f.npz), bkg_sha=sha(f.bkg),
                            sigma_spec=sigma, names_spec=names, out=out)
                return f.dev.manifests(**{**args, **kw})

            for kwargs in ({"npz_sha": "a" * 64}, {"bkg_sha": "a" * 64}, {"out": f.prep_dir}):
                with self.assertRaises(f.sd.DevRefusal):
                    run(**kwargs)
            for bad in ({"nedges": [5]}, {"nedges": 5.0}, {"nedges": 6}, {"edges_0": [0, 0]},
                        {"edges_0": [[0, 1]]}, {"edges_0": [0]}):
                members = {"nedges": 5, **{f"edges_{i}": [-2, 2] for i in range(5)}, **bad}
                np.savez(f.npz, **members)
                with self.assertRaisesRegex(f.sd.DevRefusal, "nedges|an axis"):
                    run()
            window_only(f.npz)
            for doc, why in (({}, "no npz_sha256"), ({"npz_sha256": "bad"}, "dumped against")):
                np.savez(f.bkg, bkg_reco=f.template, bkg_w=np.ones(38), meta=json.dumps(doc))
                with self.assertRaisesRegex(f.sd.DevRefusal, why):
                    run()

    def test_queue(self):
        for candidate in GRIDS:
            with self.subTest(candidate):
                f = Fixture(self, candidate)
                q = f.queue("--config-dir", "/configs", "--account", "m5425")
                all_rows = rows(q)
                expected = []
                for nm in (*f.grid, "B0"):
                    fname = f.config(nm)
                    head = (["s5e_candidate.py", "--candidate", "B0"] if nm == "B0" else
                            [PROGRAMS[candidate], "--candidate", candidate, "--config",
                             f"/configs/{fname}:{f.prep['manifests'][fname]}"])
                    for seed in range(700000, 700020):
                        expected.append([f"{nm}_k1_s{seed}", "1", *head, "--", "--npz", str(f.npz), "--bkg", str(f.bkg),
                                         "--expect-npz-sha256", sha(f.npz), "--expect-bkg-sha256", sha(f.bkg),
                                         "--bkg-mode", "negweight-refined", "--truth", "nominal", "--amplitude", "0",
                                         "--pseudo-seed", str(seed), "--threads", "32", "--out",
                                         f"{f.root}/dev/{nm}/k1/nominal_a0_s{seed}.npz"])
                self.assertEqual(all_rows, expected)
                smoke = ("h3_w128", "h2_w128", "h3_w32", "B0") if f.c4 else (*C3P, "B0")
                self.assertEqual([r[0] for r in rows(q, "smoke.tsv")], [f"{nm}_k1_s700000" for nm in smoke])
                meta = read(q, "queue.json")
                self.assertEqual((meta["rows"], meta["smoke_rows"], meta["stage"], meta["account"]),
                                 (len(expected), len(smoke), "K1", "m5425"))
                self.assertEqual(meta["threads_env"], dict(OMP_NUM_THREADS="32", OPENBLAS_NUM_THREADS="32", MKL_NUM_THREADS="32"))
                self.assertEqual((q / "SHA256SUMS").read_text(), "".join(
                    f"{sha(q / fn)}  {fn}\n" for fn in ("queue.json", "queue.tsv", "smoke.tsv")))
                seen = mock.Mock(side_effect=KeyboardInterrupt)
                with mock.patch.object(s5n_pseudo.s5c_unfold, "load_inputs", seen):
                    for row in all_rows:
                        if row[2] != "s5e_candidate.py":
                            with self.assertRaises(KeyboardInterrupt):
                                sc.main(row[3:])
                    self.assertEqual(seen.call_count, len(f.grid) * 20)
                self.assertEqual(cli(["--candidate", candidate, "dev", "queue", *f.common(), "--out", f.folder()])[0], 0)

    def test_variable_grid(self):
        with mock.patch.object(rest, "C3P_GRID", (0.001, 0.00001)):
            f = Fixture(self, "C3P")
            self.assertEqual(f.sd.NAMES, ("c0.001", "c1e-05"))
            self.assertEqual(set(f.prep["manifests"]), {"c3p_c0.001.json", "c3p_c1e-05.json"})
            self.assertEqual(f.sd.load_prep(pin(f.prep_path))[2], f.prep)
            q = f.queue()
            self.assertEqual(len(rows(q)), 60)
            self.assertEqual([r[0] for r in rows(q, "smoke.tsv")], ["c0.001_k1_s700000", "c1e-05_k1_s700000", "B0_k1_s700000"])

    def test_private_drivers_and_c2_baseline(self):
        source = {"smooth_dev": sd, "smooth_select": ss}
        for name, module in source.items():
            self.assertEqual(rest.DRIVERS[name], sha(module.__file__))
            with mock.patch.dict(rest.DRIVERS, {name: "0" * 64}):
                rc, _, err = cli(["--candidate", "C3P", "dev", "queue"])
                self.assertEqual(rc, 2)
                self.assertIn("pinned SHA-256", err)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(rest, "ND", Path(tmp)):
            for name, module in source.items():
                path = Path(tmp) / f"{name}.py"
                path.write_bytes(Path(module.__file__).read_bytes())
            for name in source:
                path = Path(tmp) / f"{name}.py"
                raw = path.read_bytes()
                path.write_bytes(raw + b"\n")
                self.assertEqual(cli(["--candidate", "C4", "dev", "queue"])[0], 2)
                path.write_bytes(raw)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as err:
            rest.main(["--candidate", "C2", "dev", "queue"])
        self.assertEqual(err.exception.code, 2)
        c2 = C2Fixture()
        c2.setUp()
        self.addCleanup(c2.doCleanups)
        baseline = c2.queue()
        for candidate in GRIDS:
            f = Fixture(self, candidate)
            cli_out = f.folder()
            rc, _, err = cli(["--candidate", candidate, "dev", "manifests", "--npz", f.npz, "--bkg", f.bkg,
                              "--expect-npz-sha256", sha(f.npz), "--expect-bkg-sha256", sha(f.bkg),
                              "--sigma", pin(ss.STATE / "s5n/stage1/dev_receipt.json"),
                              "--names", pin(ss.STATE / "s5e/cand/assess_receipt.json"), "--out", cli_out])
            self.assertEqual(rc, 0, err)
            self.assertEqual((cli_out / "prep.json").read_bytes(), f.prep_path.read_bytes())
            self.assertIs(f.ss.sd, f.sd)
            self.assertIsNot(f.sd, sd)
            self.assertIsNot(f.ss, ss)
            self.assertIs(ss.sd, sd)
            self.assertEqual(f.sd.CANDIDATE, candidate)
            self.assertEqual(f.sd.CODE_FILES, (*sd.CODE_FILES[:-1], f"2d-unfolding/{MODULES[candidate]}"))
            queue = f.queue()
            for frozen, current in zip(rows(baseline)[-20:], rows(queue)[-20:]):
                self.assertEqual(frozen[:frozen.index("--")], current[:current.index("--")])
                for k in ("--truth", "--amplitude", "--pseudo-seed", "--threads", "--bkg-mode"):
                    self.assertEqual(frozen[frozen.index(k) + 1], current[current.index(k) + 1])
            row = rows(queue)[-1]
            raw = io.BytesIO()
            t = truth(SMALL)
            meta = f.meta(row)
            np.savez(raw, xsec_flat=t, xtrue_flat=t, shape=[len(t)], meta=json.dumps(meta))
            code = {**{k: v for k, v in f.code.items() if k != MODULES[candidate]}, "srff_refine.py": "unknown"}
            self.assertEqual(f.ss.check_product(raw.getvalue(), row, f.prep, f.code, len(t)),
                             ss.check_product(raw.getvalue(), row, f.prep, code, len(t)))
            p, psha, _ = sd.load_prep(c2.common[1])
            with self.assertRaises(f.sd.DevRefusal):
                f.sd.load_prep(f"{p}:{psha}")
        after = c2.queue()
        self.assertEqual({p.name: p.read_bytes() for p in baseline.iterdir()}, {p.name: p.read_bytes() for p in after.iterdir()})
        self.assertIs(ss.sd, sd)


class RowTest(unittest.TestCase):
    def test_run_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            queue, product = d / "queue.tsv", d / "result.npz"
            loss, refusal = Path(f"{product}.loss.json"), Path(f"{product}.refused.json")
            for candidate in GRIDS:
                dev = rest.Development(candidate)
                program = d / PROGRAMS[candidate]
                row = ["job", "1", program.name, "--candidate", candidate, "--config", "/cfg:" + "a" * 64,
                       "--", "--pseudo-seed", "700000", "--out", str(product)]
                code = {"smooth_candidate.py": "b" * 64}

                def run(message="", rc=1, statement="", other=None, spool=queue):
                    program.write_text("import sys\nfrom pathlib import Path\n" + statement + "\n" +
                                       f"sys.stderr.write({message!r})\nsys.exit({rc})\n")
                    spool.write_text("\t".join(row if other is None else other) + "\n")
                    err = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
                    with contextlib.redirect_stderr(err):
                        rc = dev.sd.run_row(pin(spool), "job")
                    self.assertEqual(err.buffer.getvalue().decode(), message)
                    return rc

                with mock.patch.object(dev.sd, "_ND", d), mock.patch.object(dev, "refusal_code", return_value=code), \
                        mock.patch.dict(os.environ, {"SLURM_JOB_ID": "123", "PYTHONDONTWRITEBYTECODE": "1"}):
                    is_c4 = candidate == "C4"
                    texts = TEXTS[2:] if is_c4 else TEXTS[1:2]
                    for msg in TEXTS:
                        with self.subTest(candidate=candidate, text=msg):
                            prefix = "smooth_candidate." if is_c4 else "__main__."
                            log = f"Traceback\n{prefix}SmoothRefusal: {msg}  \n\n"
                            self.assertEqual(run(log), 1)
                            self.assertEqual(refusal.exists(), msg in texts)
                            if refusal.exists():
                                doc = json.loads(refusal.read_text())
                                expected = "non-finite loss or evaluation logits" if is_c4 else msg
                                self.assertEqual(doc, {"schema": "smooth-dev-refused/1", "row": row, "queue_sha256": sha(queue),
                                                       "exit_code": 1, "refusal": expected, "config_sha256": "a" * 64,
                                                       "code_sha256": code, "stderr": log, "slurm_job": "123"})
                                with self.assertRaisesRegex(dev.sd.DevRefusal, "runs once"):
                                    run(log)
                                refusal.unlink()
                    log = f"SmoothRefusal: {texts[0]}\n"
                    self.assertEqual(run(log + "OSError: after\n"), 1)
                    self.assertEqual(run("note: " + log), 1)
                    self.assertEqual(run(log, 4), 4)
                    self.assertEqual(run(log, other=[*row[:-2], "--bootstrap-seeds", "1:1", *row[-2:]]), 1)
                    self.assertFalse(refusal.exists())
                    with mock.patch.dict(os.environ, {"SLURM_JOB_ID": ""}), self.assertRaisesRegex(dev.sd.DevRefusal, "Slurm"):
                        run(log)
                    with mock.patch.dict(os.environ, {"SLURM_JOB_ID": "a"}), self.assertRaisesRegex(dev.sd.DevRefusal, "Slurm"):
                        run(log)
                    with self.assertRaisesRegex(dev.sd.DevRefusal, "queue.tsv"):
                        run(log, spool=d / "smoke.tsv")
                    with self.assertRaisesRegex(dev.sd.DevRefusal, "observed data"):
                        run(log, other=[*row, "--da", "1"])
                    with self.assertRaisesRegex(dev.sd.DevRefusal, "another candidate"):
                        run(log, other=[*row[:4], "C2", *row[5:]])
                    for bad in (row[:1], [*row[:2], "other.py", *row[3:]]):
                        with self.assertRaisesRegex(dev.sd.DevRefusal, "not one runnable row"):
                            run(log, other=bad)
                    with mock.patch.object(dev, "refusal_code", side_effect=[code, {}]):
                        self.assertEqual(run(log), 1)
                        self.assertFalse(refusal.exists())
                    if is_c4:
                        for p in (product, loss):
                            with self.assertRaisesRegex(dev.sd.DevRefusal, "together"):
                                run(log, statement=f"Path({str(p)!r}).touch()")
                            with self.assertRaisesRegex(dev.sd.DevRefusal, "runs once"):
                                run(log)
                            p.unlink()
                        with self.assertRaisesRegex(dev.sd.DevRefusal, "together"):
                            run(rc=0)
                        with mock.patch.object(dev, "check_loss") as check:
                            self.assertEqual(run(rc=0, statement=f"Path({str(product)!r}).touch(); Path({str(loss)!r}).touch()"), 0)
                            check.assert_called_once()
                        loss.unlink()
                    else:
                        self.assertEqual(run(log, statement=f"Path({str(product)!r}).touch()"), 1)
                        self.assertFalse(refusal.exists())
                    with self.assertRaisesRegex(dev.sd.DevRefusal, "runs once"):
                        run(log)
                    product.unlink()
                    (d / "s5e_candidate.py").write_text(f"import sys\nsys.stderr.write({log!r})\nsys.exit(1)\n")
                    self.assertEqual(run(log, other=[*row[:2], "s5e_candidate.py", "--candidate", "B0", *row[7:]]), 1)
                    self.assertFalse(refusal.exists())


class ProductTest(unittest.TestCase):
    def test_metadata_and_array_checks(self):
        for candidate in GRIDS:
            f = Fixture(self, candidate)
            row = rows(f.queue())[0]
            meta = f.meta(row)
            t = truth(SMALL)

            def check(m=meta, x=t, y=t, shape=None, r=row):
                raw = io.BytesIO()
                np.savez(raw, xsec_flat=x, xtrue_flat=y, shape=[len(t)] if shape is None else shape, meta=json.dumps(m))
                return f.ss.check_product(raw.getvalue(), r, f.prep, f.code, len(t))

            got = check()
            self.assertEqual(got["xtrue_sha256"], hashlib.sha256(t.tobytes()).hexdigest())
            for key in ("schema", "bkg_mode", "config", "threads", "iters", "estimator_seed", "input_npz_sha256",
                        "bkg_dump_sha256", "truth", "amplitude", "eavail_ratio_sha256", "no_background",
                        "prior_matches_truth", "permute_seed", "pseudo_seed", "split_key", "data", "bootstrap_seed",
                        "experiment", "code_sha256"):
                with self.subTest(candidate=candidate, key=key), self.assertRaisesRegex(f.sd.DevRefusal, "differs"):
                    check({**meta, key: "wrong"})
            for key in ("identity", "classifier_params"):
                fields = meta["refinement"][key]
                names = set(fields) - {"n_rows_fit", "n_dropped", "frac_clipped", "seconds", "torch_num_interop_threads", "overlap_n_rows"}
                for field in names:
                    m = copy.deepcopy(meta)
                    m["refinement"][key][field] = "wrong"
                    with self.subTest(candidate=candidate, field=field), self.assertRaisesRegex(f.sd.DevRefusal, "differs"):
                        check(m)
            identity = meta["refinement"]["identity"]
            m = copy.deepcopy(meta)
            if f.c4:
                m["refinement"]["identity"]["overlap_path"] = "full"
            else:
                m["refinement"]["identity"]["overlap_path"] = "full"
                self.assertEqual(check(m)["refinement"]["identity"]["overlap_path"], "full")
                m["refinement"]["identity"]["overlap_path"] = None
            with self.assertRaisesRegex(f.sd.DevRefusal, "overlap"):
                check(m)
            m["refinement"]["identity"] = identity
            m["refinement"]["ran"] = 1
            with self.assertRaisesRegex(f.sd.DevRefusal, "refinement"):
                check(m)
            for change in ({"shape": [len(t) + 1]}, {"shape": [float(len(t))]}, {"x": t[:-1]}, {"x": t.astype(np.float32)},
                           {"y": t.astype(np.float32)}, {"x": t * np.nan}, {"y": t * np.inf}):
                with self.assertRaises(f.sd.DevRefusal):
                    check(**change)
            with self.assertRaisesRegex(f.sd.DevRefusal, "readable product"):
                f.ss.check_product(b"x", row, f.prep, f.code, len(t))
            bad = [*row]
            bad[6] = row[6].split(":")[0] + ":" + "a" * 64
            with self.assertRaisesRegex(f.sd.DevRefusal, "configuration"):
                check(r=bad)

    def test_c4_loss_checks(self):
        f = Fixture(self, "C4")
        row = rows(f.queue())[0]
        tsv = ("\t".join(row) + "\n").encode()
        out = f.folder()
        path = f.target(out, row)
        path.parent.mkdir(parents=True)
        path.write_bytes(b"fake product")
        f.loss(row, path, 1)
        loss = Path(f"{path}.loss.json")
        original = loss.read_bytes()
        doc = json.loads(original)
        sums = out / "SHA256SUMS"

        def check():
            C2Fixture.sums(out)
            return f.sd.k1_products_check(out, sha(sums), tsv, f.root, full=True)

        self.assertEqual(check(), ({row[0]: b"fake product"}, {}))
        for change in ({"schema": "wrong"}, {"rows_per_epoch": 0}, {"rows_per_epoch": True}, {"minibatches_per_epoch": 1},
                       {"minibatches_per_epoch": 2.0}, {"product_sha256": "x"}, {"config_sha256": "x"},
                       {"code_sha256": {**doc["code_sha256"], "mlp_refine.py": "x"}},
                       {"code_sha256": {**doc["code_sha256"], "smooth_c4_row.py": "x"}}, {"extra": True}, {"epoch_loss": []},
                       {"epoch_loss": [0] * 19 + [True]}, {"epoch_loss": [0] * 19 + [float("inf")]},
                       {"epoch_loss": [0] * 19 + [float("nan")]}, {"epoch_loss": "0" * 20}):
            loss.write_text(json.dumps({**doc, **change}))
            with self.subTest(change=change.keys()), self.assertRaisesRegex(f.sd.DevRefusal, "loss file"):
                check()
        loss.write_bytes(original)
        C2Fixture.sums(out)
        loss.write_bytes(original + b" ")
        with self.assertRaisesRegex(f.sd.DevRefusal, "does not hash"):
            f.sd.k1_products_check(out, sha(sums), tsv, f.root)
        loss.unlink()
        with self.assertRaises(f.sd.DevRefusal):
            check()
        loss.write_bytes(original)
        C2Fixture.sums(out)
        with self.assertRaisesRegex(f.sd.DevRefusal, "does not hash"):
            f.sd.k1_products_check(out, "1" * 64, tsv, f.root)
        for append in ("broken\n", f"{'a' * 64}  ../x\n", f"{'a' * 64}  /x\n", sums.read_text().splitlines()[0] + "\n"):
            good = sums.read_bytes()
            sums.write_bytes(good + append.encode())
            with self.assertRaisesRegex(f.sd.DevRefusal, "bad line"):
                f.sd.k1_products_check(out, sha(sums), tsv, f.root)
            sums.write_bytes(good)
        with self.assertRaisesRegex(f.sd.DevRefusal, "outside the root"):
            f.sd.k1_products_check(out, sha(sums), tsv, "/other")
        with self.assertRaisesRegex(f.sd.DevRefusal, "two K1 rows"):
            f.sd.k1_products_check(out, sha(sums), tsv * 2, f.root)
        (out / "extra").touch()
        with self.assertRaisesRegex(f.sd.DevRefusal, "unexpected entries"):
            check()
        (out / "extra").unlink()
        record = Path(f"{path}.refused.json")
        record.touch()
        with self.assertRaisesRegex(f.sd.DevRefusal, "must list one"):
            check()
        record.rename(out / "unused")
        C2Fixture.sums(out)
        (out / "unused").rename(record)
        with self.assertRaisesRegex(f.sd.DevRefusal, "product and a refusal"):
            f.sd.k1_products_check(out, sha(sums), tsv, f.root)
        record.unlink()
        path.unlink()
        with self.assertRaises(f.sd.DevRefusal):
            check()


class SelectionTest(unittest.TestCase):
    def test_end_to_end(self):
        for candidate in GRIDS:
            with self.subTest(candidate):
                f = Fixture(self, candidate)
                q = f.queue()
                first, second, third, fourth, *others = f.grid
                passing = (first, second, third)
                p = f.fill(q, lambda r, i: 0.001 * (Z[i] + (r.rpartition("_k1_")[0] not in passing)))
                f.refuse(q, p, f"{fourth}_k1_s700007")
                rc, _, err = cli(["--candidate", candidate, "select", "probes-queue", *f.common(),
                                  "--selection", pin(f.prep_path), "--out", f.folder()])
                self.assertEqual(rc, 2, err)
                k1 = f.k1(p)
                table, record = read(k1, "table.json"), read(k1, "pass.json")
                self.assertEqual(table["candidate"], candidate)
                self.assertEqual(record["pass"], list(passing))
                self.assertEqual(record["b0_reference"], "rerun")
                self.assertEqual(table["settings"][fourth]["K1"], STATUS[candidate])
                tools = table["code_sha256"]
                self.assertEqual(tools["smooth_rest.py"], sha(ND / "smooth_rest.py"))
                if f.c4:
                    self.assertEqual(tools["smooth_c4_row.py"], sha(ND / "smooth_c4_row.py"))
                    self.assertEqual(table["notes"][0], "The training loss per epoch is a readout. It decides nothing.")
                    self.assertEqual(table["settings"][first]["overlap_paths"], "not applicable")
                    self.assertEqual(table["settings"][first]["loss_per_epoch"], {
                        "mean": [9.5 + j / 2 for j in range(20)], "smallest": [j / 2 for j in range(20)],
                        "largest": [19 + j / 2 for j in range(20)]})
                else:
                    self.assertEqual(table["notes"], list(ss.NOTES))
                    self.assertEqual(table["settings"][first]["overlap_paths"], {"subsample": 20})
                    self.assertNotIn("smooth_c4_row.py", tools)
                q23 = f.after_k1(k1, p)
                rows23 = rows(q23)
                self.assertEqual(len(rows23), 160)
                self.assertEqual(rows(q23, "smoke.tsv"), [])
                self.assertEqual(read(q23, "queue.json")["stage"], "K2K3")
                expect = []
                for nm in (*passing, "B0"):
                    head = next(r[1:r.index("--")] for r in rows(q) if r[0].startswith(nm + "_k1_"))
                    for stage, true, amp, start in (("k2", "eavail_shape", "1", 701000), ("k3", "q3_given_eavail_w", "0.3", 702000)):
                        for seed in range(start, start + 20):
                            ratio = ["--eavail-ratio", "/repo/" + sd.EAVAIL_RATIO] if stage == "k2" else []
                            expect.append([f"{nm}_{stage}_s{seed}", *head, "--", "--npz", str(f.npz), "--bkg", str(f.bkg),
                                           "--expect-npz-sha256", sha(f.npz), "--expect-bkg-sha256", sha(f.bkg),
                                           "--bkg-mode", "negweight-refined", "--truth", true, "--amplitude", amp,
                                           *ratio, "--pseudo-seed", str(seed), "--threads", "32", "--out",
                                           f"{f.root}/dev/{nm}/{stage}/{true}_a{amp}_s{seed}.npz"])
                self.assertEqual(rows23, expect)
                later = f.fill(q23, lambda r, i: 0.001 * (Z[i] + (1 if r.startswith("B0_") else 0)))
                f.refuse(q23, later, f"{third}_k3_s702007")
                k23 = f.k23(k1, p, later)
                decision = read(k23, "selection.json")
                self.assertEqual((decision["selected"], decision["eligible"], decision["verdict"]), (first, [first, second], "SELECTED"))
                departure = f.fill(q23, lambda r, i: 0.001 * (
                    Z[i] + (2 if r.startswith(f"{second}_k2_") else int(r.startswith("B0_")))))
                f.refuse(q23, departure, f"{third}_k3_s702007")
                failed = read(f.k23(k1, p, departure), "table.json")["settings"][second]
                self.assertEqual((failed["K2"], failed["K3"], failed["eligible"]), ("fail", "pass", False))
                self.assertEqual(decision["config"], f.config(first))
                self.assertEqual(decision["table_sha256"], sha(k23 / "table.json"))
                table23 = read(k23, "table.json")
                self.assertEqual(table23["settings"][third]["K3"], STATUS[candidate])
                self.assertEqual(table23["settings"][fourth]["K2"], "not run: K1 did not pass")
                self.assertEqual(table23["settings"]["B0"]["K2_reference"]["n"], 20)
                if f.c4:
                    self.assertEqual(table23["settings"][first]["overlap_paths"], "not applicable")
                    for r in rows(q):
                        if r[2] == "smooth_c4_row.py":
                            loss = Path(f"{f.target(p, r)}.loss.json")
                            if loss.exists():
                                doc = json.loads(loss.read_text())
                                doc["epoch_loss"] = [100 + v for v in doc["epoch_loss"]]
                                loss.write_text(json.dumps(doc))
                    C2Fixture.sums(p)
                    self.assertEqual((f.k1(p) / "pass.json").read_bytes(), (k1 / "pass.json").read_bytes())
                    good = loss.read_bytes()  # the last row's, which has a product
                    loss.write_text(json.dumps({**json.loads(good), "rows_per_epoch": 5000}))  # also two minibatches, but not the product's rows
                    f.k1(C2Fixture.sums(p), ok=False)
                    loss.write_bytes(good)
                    C2Fixture.sums(p)
                    changed = read(f.k23(k1, p, later), "selection.json")
                    self.assertNotEqual(changed.pop("table_sha256"), decision["table_sha256"])
                    self.assertEqual(changed, {k: v for k, v in decision.items() if k != "table_sha256"})
                selected = pin(k23 / "selection.json")
                probes = f.select("probes-queue", "--selection", selected)
                probe_rows = rows(probes)
                self.assertEqual([r[0] for r in probe_rows],
                                 [f"{first}_k4_{k}" for k in ("base", "seed43", "perm1", "perm2")] +
                                 [f"{first}_k5_b{b}" for b in range(1, 101)])
                for r, extra in zip(probe_rows, [[], ["--estimator-seed", "43"], ["--permute-seed", "1"], ["--permute-seed", "2"]] +
                                    [["--bootstrap-seeds", f"{b}:{b}"] for b in range(1, 101)]):
                    self.assertEqual(r[1:-2], rows(q)[0][1:-2] + extra)
                    if "--bootstrap-seeds" in r:
                        b = int(r[0].rpartition("b")[2])
                        self.assertEqual(sd.row_product(r), f"{f.root}/dev/{first}/k5/b{b}/boot_b{b}.npz")
                    else:
                        self.assertEqual(r[-1], f"{f.root}/dev/{first}/k4/{r[0].rpartition('_')[2]}.npz")
                pp = f.fill(probes, lambda r, i: 0.001 * Z[i] if "_k4_" in r else 0.0001 * int(r.rpartition("b")[2]))
                result = read(f.select("probes", "--products", p, "--selection", selected,
                                       "--probe-products", pp, "--probe-sums", sha(pp / "SHA256SUMS")), "probes.json")
                self.assertFalse(result["gating"])
                self.assertTrue(result["K4"]["base_equals_k1_product_bit_for_bit"])
                self.assertEqual(result["K5"]["replicas"], 100)
                f.refuse(probes, pp, f"{first}_k5_b100")
                f.select("probes", "--products", p, "--selection", selected, "--probe-products", pp,
                         "--probe-sums", sha(pp / "SHA256SUMS"), ok=False)
                f.refuse(q23, later, f"{first}_k2_s701008")
                one = read(f.k23(k1, p, later), "selection.json")
                self.assertEqual((one["selected"], one["eligible"]), (second, [second]))
                f.refuse(q23, later, f"{second}_k3_s702007")
                self.assertEqual(read(f.k23(k1, p, later), "selection.json")["verdict"], "STOP")
                no = f.fill(q, lambda r, i: 0.001 * (Z[i] + 1))
                self.assertEqual(read(f.k1(no), "selection.json")["decided_at"], "K1")

    def test_committed_reference_and_mixing(self):
        c2 = C2Fixture()
        c2.setUp()
        self.addCleanup(c2.doCleanups)
        c2q, c2products = c2.good_k1((sd.NAMES[0],))
        c2out, _, _ = c2.k1(c2products)
        candidates = [Fixture(self, name) for name in GRIDS]
        recorded = []
        for f in candidates:
            first = f.grid[0]
            q = f.queue()
            p = f.fill(q, lambda r, i: 0.001 * (Z[i] + (not r.startswith(first + "_"))))
            first_k1 = f.k1(p)
            f.old["K1"]["B0_same_seeds"] = read(first_k1, "table.json")["settings"]["B0"]["K1_summary"]
            k1 = f.k1(p)
            self.assertEqual(read(k1, "pass.json")["b0_reference"], "committed")
            q23 = f.after_k1(k1, p)
            self.assertEqual(len(rows(q23)), 40)
            later = f.fill(q23, lambda r, i: 0.001 * Z[i])
            k23 = f.k23(k1, p, later)
            self.assertEqual(read(k23, "selection.json")["selected"], first)
            self.assertEqual(read(k23, "table.json")["settings"]["B0"]["K2_reference"]["n"], 60)
            f.k1(c2products, ok=False)
            f.queue("--after-k1", pin(c2out / "pass.json"), "--k1-products", p, "--repo", "/repo", ok=False)
            c2_row = rows(c2q)[0]
            raw = (c2products / sd.row_product(c2_row).removeprefix("/scratch/root/")).read_bytes()
            with self.assertRaises(f.sd.DevRefusal):
                f.ss.check_product(raw, rows(q)[0], f.prep, f.code, len(truth()))
            c2_fake_selection = f.folder() / "selection.json"
            doc = read(k23, "selection.json")
            c2_fake_selection.write_bytes(sd.dump({**doc, "candidate": "C2"}))
            f.select("probes-queue", "--selection", pin(c2_fake_selection), ok=False)
            recorded.append((f, q, p, k1, k23))
        (s, sq, sp, s1, s23), (m, mq, mp, m1, m23) = recorded
        with self.assertRaises(m.sd.DevRefusal):
            m.sd.load_prep(pin(s.prep_path))
        raw = s.target(sp, rows(sq)[0]).read_bytes()
        with self.assertRaises(m.sd.DevRefusal):
            m.ss.check_product(raw, rows(mq)[0], m.prep, m.code, len(truth()))
        m.k1(sp, ok=False)
        m.queue("--after-k1", pin(s1 / "pass.json"), "--k1-products", mp, "--repo", "/repo", ok=False)
        m.select("probes-queue", "--selection", pin(s23 / "selection.json"), ok=False)

    def test_bad_refusal_records(self):
        for candidate in GRIDS:
            f = Fixture(self, candidate)
            q = f.queue()
            p = f.fill(q, lambda r, i: 0.001 * Z[i])
            first = f.grid[0] + "_k1_s700000"
            first_row = rows(q)[0]
            keep = f.target(p, first_row).read_bytes()
            text = TEXTS[2 if f.c4 else 1]
            for change in ({"slurm_job": 1}, {"slurm_job": ""}, {"stderr": 1}, {"stderr": f"SmoothRefusal: {text}\nError: after\n"},
                           {"stderr": f"SmoothRefusal: {TEXTS[1 if f.c4 else 2]}\n"}, {"exit_code": True},
                           {"exit_code": 2}, {"config_sha256": "x"}, {"queue_sha256": "x"}, {"code_sha256": {}},
                           {"refusal": "x"}, {"row": []}):
                f.refuse(q, p, first, **change)
                f.k1(p, ok=False)
                f.target(p, first_row).write_bytes(keep)
                if f.c4:
                    f.loss(first_row, f.target(p, first_row), 0)
            f.refuse(q, p, first)
            self.assertEqual(read(f.k1(p), "table.json")["settings"][f.grid[0]]["K1"], STATUS[candidate])
            if f.c4:
                Path(f"{f.target(p, first_row)}.loss.json").touch()
                f.k1(p, ok=False)
                f.k1(C2Fixture.sums(p), ok=False)


class WrapperTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)
        self.cfg = self.d / "c.json"
        self.cfg.write_text(json.dumps({"batch_size": 3, "epochs": 2}))
        self.target = self.d / "out.npz"
        self.loss = Path(f"{self.target}.loss.json")
        self.args = ["--candidate", "C4", "--config", pin(self.cfg), "--", "--pseudo-seed", "700000", "--out", str(self.target)]
        self.mlp = types.ModuleType("mlp_refine")
        self.mlp.__file__ = str(ND.parent / "2d-unfolding/mlp_refine.py")
        self.cand = types.ModuleType("smooth_candidate")
        self.rng = np.random.get_state()
        self.calls = []
        self.last = None

        def loss(logits, targets, weights):
            self.calls.append((logits, targets, weights))
            self.last = types.SimpleNamespace(item=lambda: logits)
            return self.last

        self.mlp._minibatch_loss = self.original_loss = mock.Mock(side_effect=loss)
        self.mlp.refine_stay_positive_mlp = self.original_fit = self.fit
        patcher = mock.patch.dict(sys.modules, {"mlp_refine": self.mlp, "smooth_candidate": self.cand})
        patcher.start()
        self.addCleanup(patcher.stop)

    def fit(self, feat, signed_w, **options):
        self.assertIs(feat, self)
        self.assertEqual(len(signed_w), 5)
        self.assertEqual(options, {"flag": 17})
        for value, n in self.batches:
            targets, weights = [0] * n, [1] * n
            got = self.mlp._minibatch_loss(value, targets=targets, weights=weights)
            self.assertIs(got, self.last)
            self.original_loss.assert_called_with(value, targets=targets, weights=weights)
            self.assertIs(self.calls[-1][0], value)
            self.assertIs(self.calls[-1][1], targets)
            self.assertIs(self.calls[-1][2], weights)
        return self

    def invoke(self, batches=((1., 3), (3., 2), (3., 3), (1., 2)), fits=1, rc=0, product=True, error=None, args=None, target=None):
        self.batches = batches
        target = target or self.target
        args = args or self.args

        def run(passed):
            self.assertEqual(passed, args)
            for _ in range(fits):
                self.assertIs(self.mlp.refine_stay_positive_mlp(self, [0] * 5, flag=17), self)
            if error is not None:
                raise error
            if product:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"output")
            return rc

        self.cand.main = run
        try:
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                return c4row.main(args)
        finally:
            self.assertEqual(stdout.getvalue(), "")
            self.assertIs(self.mlp._minibatch_loss, self.original_loss)
            self.assertIs(self.mlp.refine_stay_positive_mlp, self.original_fit)
            now = np.random.get_state()
            self.assertEqual(now[0], self.rng[0])
            np.testing.assert_array_equal(now[1], self.rng[1])
            self.assertEqual(now[2:], self.rng[2:])

    def test_capture_and_bootstrap(self):
        self.assertEqual(self.invoke(), 0)
        self.assertEqual(len(self.calls), 4)
        doc = json.loads(self.loss.read_text())
        self.assertEqual(set(doc), {"schema", "epoch_loss", "rows_per_epoch", "minibatches_per_epoch", "product_sha256",
                                    "config_sha256", "code_sha256"})
        self.assertEqual(doc["schema"], "smooth-c4-loss/1")
        np.testing.assert_allclose(doc["epoch_loss"], [1.8, 2.2], rtol=1e-15)
        self.assertEqual((doc["rows_per_epoch"], doc["minibatches_per_epoch"]), (5, 2))
        self.assertEqual((doc["product_sha256"], doc["config_sha256"]), (sha(self.target), sha(self.cfg)))
        self.assertEqual(doc["code_sha256"], {"mlp_refine.py": sha(self.mlp.__file__), "smooth_c4_row.py": sha(c4row.__file__)})
        boot = self.d / "b7" / "boot_b7.npz"
        argv = [*self.args[:-2], "--bootstrap-seeds", "7:7", "--out", str(boot.parent)]
        self.assertEqual(self.invoke(args=argv, target=boot), 0)
        self.assertEqual(json.loads(Path(f"{boot}.loss.json").read_text()), doc)
        many = self.d / "many" / "q3_given_eavail_w_a0.3_s8.npz"
        argv = [*self.args[:-2], "--pseudo-seeds=8:8", "--truth", "q3_given_eavail_w", "--amplitude", "0.3", f"--out={many.parent}"]
        self.assertEqual(self.invoke(args=argv, target=many), 0)
        self.assertEqual(json.loads(Path(f"{many}.loss.json").read_text()), doc)
        self.assertFalse(list(self.d.rglob("*.partial-*")))

    def test_missing_torch_keeps_early_exit(self):
        original = builtins.__import__

        def import_module(name, *args, **kwargs):
            if name == "mlp_refine":
                raise ModuleNotFoundError("no torch", name="torch")
            return original(name, *args, **kwargs)

        with mock.patch.object(builtins, "__import__", side_effect=import_module):
            self.assertEqual(self.invoke(rc=2, fits=0, product=False), 2)
            error = ValueError("bad input")
            with self.assertRaises(ValueError) as got:
                self.invoke(error=error, fits=0)
            self.assertIs(got.exception, error)
            with self.assertRaisesRegex(ValueError, "exactly one fit"):
                self.invoke(fits=0)
        self.assertFalse(self.loss.exists())

    def test_no_loss_file(self):
        for args in ([], ["--candidate", "C2"], ["--candidate", "C3P"]):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(c4row.main(args), 2)
        for rc in (1, 2, 137):
            self.assertEqual(self.invoke(rc=rc, product=False), rc)
            self.assertFalse(self.loss.exists())
        error = RuntimeError("own error")
        with self.assertRaises(RuntimeError) as got:
            self.invoke(error=error)
        self.assertIs(got.exception, error)
        self.assertFalse(self.loss.exists())
        for options, why in (({"fits": 0}, "exactly one fit"), ({"fits": 2}, "exactly one fit"),
                             ({"batches": ((1., 3), (2., 2))}, "configured epochs"),
                             ({"batches": ((1., 2), (2., 3), (1., 2), (2., 3))}, "configured epochs"),
                             ({"batches": ((1., 3), (2., 3), (1., 3), (2., 3))}, "configured epochs"),
                             ({"batches": ((1., 3), (2., 2), (1., 3), (float("nan"), 2))}, "not finite"),
                             ({"args": [*self.args[:3], f"{self.cfg}:wrong", *self.args[4:]]}, "digest changed"),
                             ({"args": [*self.args, "--bootstrap-seeds", "1:2"]}, "exactly one bootstrap"),
                             ({"args": [*self.args, "--pseudo-seeds", "1:2"]}, "exactly one pseudo-experiment")):
            with self.subTest(why=why), self.assertRaisesRegex(ValueError, why):
                self.invoke(**options)
            self.assertFalse(self.loss.exists())
        self.target.unlink()
        with self.assertRaises(FileNotFoundError):
            self.invoke(product=False)
        self.assertFalse(self.loss.exists())
        with mock.patch.object(Path, "replace", side_effect=OSError("disk full")), self.assertRaisesRegex(OSError, "disk full"):
            self.invoke()
        self.assertFalse(self.loss.exists())
        self.assertFalse(list(self.d.rglob("*.partial-*")))


class RealTorchTest(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("torch"), "torch is not installed")
    def test_real_fit_and_independent_losses(self):
        # Both runs use the real refiner. Stand in for the unrelated unfolding.
        script = """
import sys
from pathlib import Path
import numpy as np
import torch
from torch import nn
import smooth_candidate as sc
import mlp_refine, smooth_c4_row as wrapper

torch.set_num_threads(1)
work, mode = Path(sys.argv[1]), sys.argv[2]
target = work / f"{mode}.npz"
rng = np.random.default_rng(71)
x = rng.normal(size=(19, 5))
w = np.where(np.arange(19) % 3 == 0, -0.5, 1.0)
doc = sc.build_c4_manifest(x, 2, 32)
config = work / "c4.json"
sc.write_manifest(doc, config)
argv = ["--candidate", "C4", "--config", f"{config}:{wrapper.sha256(config)}", "--", "--out", str(target)]
options = {k: doc[k] for k in ("n_hidden", "width", "lr", "betas", "eps", "weight_decay", "epochs", "batch_size", "seed", "device")}
mean, sd = np.array(doc["mean"]), np.array(doc["sd"])

def fit(args):
    assert args == argv
    writes = mlp_refine.refine_stay_positive_mlp(x, w, mean=mean, sd=sd, **options)
    np.savez(target, *writes)
    return 0

if mode == "wrapped":
    sc.main = fit
    sys.exit(wrapper.main(argv))

fit(argv)
torch.manual_seed(doc["seed"])
model = nn.Sequential(nn.Linear(5, 32, dtype=torch.float64), nn.SiLU(),
                      nn.Linear(32, 32, dtype=torch.float64), nn.SiLU(),
                      nn.Linear(32, 1, dtype=torch.float64))
opt = torch.optim.AdamW(model.parameters(), lr=doc["lr"], betas=tuple(doc["betas"]),
                        eps=doc["eps"], weight_decay=doc["weight_decay"], foreach=False)
z = torch.tensor((x - mean) / sd)
labels = torch.tensor((w > 0).astype(float))
weights = torch.tensor(np.abs(w) / np.abs(w).mean())
shuffle = torch.Generator().manual_seed(doc["seed"])
losses = []
for _ in range(doc["epochs"]):
    idx = torch.randperm(len(w), generator=shuffle)
    opt.zero_grad()
    logits = model(z[idx]).ravel()
    loss = (weights[idx] * nn.functional.binary_cross_entropy_with_logits(logits, labels[idx], reduction="none")).mean()
    losses.append(loss.item())
    loss.backward()
    opt.step()
np.save(work / "expected.npy", losses)
"""
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for mode in ("plain", "wrapped"):
                child = subprocess.run([sys.executable, "-B", "-c", script, tmp, mode], cwd=ND, capture_output=True, text=True)
                self.assertEqual(child.returncode, 0, child.stderr)
            with np.load(work / "plain.npz") as a, np.load(work / "wrapped.npz") as b:
                self.assertEqual({k: a[k].tobytes() for k in a.files}, {k: b[k].tobytes() for k in b.files})
            losses = read(work, "wrapped.npz.loss.json")
            np.testing.assert_array_equal(losses["epoch_loss"], np.load(work / "expected.npy"))


if __name__ == "__main__":
    unittest.main()
