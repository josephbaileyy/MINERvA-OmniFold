"""Tests for smooth_dev.py (fix-study M2a): prep manifests and the development queue, on stand-in modules."""
import hashlib
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import smooth_dev as sd  # noqa: E402


def sha(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def window_only(path, **more) -> None:
    """An npz with nothing but the window edges: load_inputs fails on it."""
    np.savez(path, **{"nedges": 5, "edges_0": [-1e9, 0.5], **{f"edges_{i}": [-1e9, 1e9 + i] for i in range(1, 5)}, **more})


class StandIns:
    """smooth_candidate and s5n_pseudo stand-ins: the real ones need the 5-D inputs (NERSC) and M1's module."""

    def __init__(self):
        rng = np.random.default_rng(7)
        self.template = rng.normal(size=(30, 5))
        self.calls = []
        cand = types.ModuleType("smooth_candidate")
        cand.N_ROWS = 3289238
        cand.N_ROWS_SOURCE = "fs4-manifest-full.json sha256 " + "7ae20ea0" * 8
        cand.template_rows = lambda exp: (np.asarray(exp["tmpl"], float)[exp["tmpl_w"] > 0], self.n_rows)
        self.n_rows = cand.N_ROWS

        class SmoothRefusal(ValueError):
            pass

        cand.SmoothRefusal = SmoothRefusal
        self.build_refuses = False

        def build(template_feat, n_rows, D, c, seed, tol, max_iter, threads):
            if self.build_refuses:
                raise SmoothRefusal("template statistics must be finite")
            self.calls.append((template_feat.shape, n_rows, D, c, seed, tol, max_iter, threads))
            mean, sd_ = template_feat.mean(0), template_feat.std(0)
            return {"D": D, "c": c, "n_rows": n_rows, "seed": seed, "tol": tol, "max_iter": max_iter, "threads": threads,
                    "mean": mean.tolist(), "mean_sha256": hashlib.sha256(mean.tobytes()).hexdigest(),
                    "sd_sha256": hashlib.sha256(sd_.tobytes()).hexdigest()}

        def load_manifest(path, sha256):
            try:  # as the real load_manifest: an unreadable file is a SmoothRefusal
                raw = Path(path).read_bytes()
            except OSError as exc:
                raise SmoothRefusal("could not read manifest") from exc
            if hashlib.sha256(raw).hexdigest() != sha256:
                raise SmoothRefusal("manifest digest mismatch")
            return json.loads(raw)

        cand.build_c2_manifest = build
        cand.load_manifest = load_manifest
        cand.write_manifest = lambda doc, path: Path(path).write_text(json.dumps(doc, sort_keys=True, indent=1) + "\n")
        pseudo = types.ModuleType("s5n_pseudo")
        pseudo.s5c_unfold = types.SimpleNamespace(load_inputs=mock.Mock(side_effect=AssertionError("load_inputs reads observed rows")))
        pseudo.fid_mask = lambda coords, edges: (self.edges.append([list(e) for e in edges]), (coords[:, 0] >= edges[0][0]) & (coords[:, 0] < edges[0][1]))[1]
        self.edges = []
        pseudo.build_data = mock.Mock(side_effect=AssertionError("build_data reads observed rows"))
        self.modules = {"smooth_candidate": cand, "s5n_pseudo": pseudo}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.stand = StandIns()
        patcher = mock.patch.dict(sys.modules, self.stand.modules)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.npz, self.bkg = self.dir / "in.npz", self.dir / "bkg.npz"
        self.sigma, self.names = self.dir / "dev_receipt.json", self.dir / "assess_receipt.json"
        window_only(self.npz)
        reco = np.vstack((self.stand.template, np.full((4, 5), 0.9)))  # 4 rows outside the window (x0 >= 0.5)
        reco[:, 0] = np.where(np.arange(34) < 30, np.minimum(reco[:, 0], 0.4), 0.9)
        w = np.ones(34)
        w[3] = 0.0  # a zero-weight row in the window is dropped
        self.reco, self.w = reco, w
        np.savez(self.bkg, bkg_reco=reco, bkg_w=w, bkg_nd=np.ones(1), meta=json.dumps({"npz_sha256": sha(self.npz)}))
        self.expect_template = reco[:30][w[:30] > 0]
        self.fn = [f"EW{i}" for i in range(153)]
        self.write_sigma()
        self.names.write_text(json.dumps({"functional_names": self.fn, "sigma_replicas": 100}))
        self.pin()

    def write_sigma(self, **change):
        doc = {"functional_names": self.fn, "sigma": [0.5 + i for i in range(153)], "sigma_replicas": 200, **change}
        self.sigma.write_text(json.dumps(doc))

    def pin(self):
        for attr, path in (("SIGMA_SHA256", self.sigma), ("NAMES_SHA256", self.names)):
            patcher = mock.patch.object(sd, attr, sha(path))
            patcher.start()
            self.addCleanup(patcher.stop)

    def specs(self):
        return f"{self.sigma}:{sha(self.sigma)}", f"{self.names}:{sha(self.names)}"

    def prep(self, out=None):
        out = out or self.dir / "prep"
        sd.manifests(self.npz, self.bkg, sha(self.npz), sha(self.bkg), *self.specs(), out)
        return out / "prep.json"

    def queue(self, out_name="q", after=None, prep=None):
        prep = prep or self.prep()
        extra = () if after is None else ("m3246_g", self.products(after), "/repo")
        return sd.queue(f"{prep}:{sha(prep)}", "/s/in.npz", "/s/bkg.npz", "/root", self.dir / out_name, after, *extra)

    def products(self, spec):
        return self.dir / f"k1p_{Path(spec.rpartition(':')[0]).name}"

    def k1_table(self, prep, passing, account="m3246_g", root="/root", name="k1.json", ran=True, **change):
        """A K1 pass record bound to the K1 queue this prep and these inputs give, and to its products on disk:
        one file per K1 output under k1p_<name>/ (relative to root) plus their SHA256SUMS. ran=False is a record
        made from the unrun queue alone: its 'products' are the K1 queue's own files (LR N1)."""
        k1 = self.dir / f"k1q_{name}"
        sd.queue(f"{prep}:{sha(prep)}", "/s/in.npz", "/s/bkg.npz", root, k1, None, account)
        products = self.dir / f"k1p_{name}"
        products.mkdir()
        if ran:
            lines = []
            for row in (k1 / "queue.tsv").read_text().splitlines():
                cells = row.split("\t")
                rel = cells[cells.index("--out") + 1][len(root) + 1:]
                (products / rel).parent.mkdir(parents=True, exist_ok=True)
                (products / rel).write_text(f"product {rel}")
                lines.append(f"{sha(products / rel)}  {rel}\n")
            (products / "SHA256SUMS").write_text("".join(lines))
        else:
            for n in ("queue.json", "queue.tsv", "smoke.tsv", "SHA256SUMS"):
                (products / n).write_bytes((k1 / n).read_bytes())
        doc = {"pass": passing, "prep_sha256": sha(prep), "account": account, "k1_sha256sums": sha(k1 / "SHA256SUMS"),
               "k1_products_sha256sums": sha(products / "SHA256SUMS"), "refused": {}, "b0_reference": "committed", **change}
        table = self.dir / name
        table.write_text(json.dumps(doc))
        return f"{table}:{sha(table)}"

    def variant(self, prep, name, **change):
        """prep.json rewritten beside its manifests, re-hashed: what a tampering editor would produce."""
        doc = {**json.loads(prep.read_text()), **change}
        doc = {k: v for k, v in doc.items() if v is not None}
        path = prep.parent / name
        path.write_text(json.dumps(doc))
        return f"{path}:{sha(path)}"

    def rows(self, out_name="q"):
        return [line.split("\t") for line in (self.dir / out_name / "queue.tsv").read_text().splitlines()]


class ManifestsTest(Base):
    def test_nine_manifests_and_prep(self):
        prep_path = self.prep()
        prep = json.loads(prep_path.read_text())
        self.assertEqual(sorted(prep["manifests"]), sorted(f"c2_{n}.json" for n in sd.NAMES))
        for fname, want in prep["manifests"].items():
            self.assertEqual(sha(prep_path.parent / fname), want)
        self.assertEqual(prep["n_rows"], 3289238)
        self.assertEqual(prep["template_rows"], 29)
        self.assertEqual(prep["template_sha256"], hashlib.sha256(self.expect_template.astype(np.float64).tobytes()).hexdigest())
        self.assertEqual(prep["sigma_source"], {"path": str(self.sigma), "sha256": sha(self.sigma), "key": "sigma",
                                                "n": 153, "sigma_replicas": 200, "names_path": str(self.names),
                                                "names_sha256": sha(self.names)})
        self.assertEqual(prep["b0_k1_reuse"]["result"], "rerun")
        self.assertEqual((prep["seed"], prep["tol"], prep["max_iter"], prep["threads"]), (1042, 1e-10, 3000, 32))
        self.assertEqual([tuple(c[2:4]) for c in self.stand.calls], list(sd.GRID))
        self.assertTrue(all(c[0] == (29, 5) and c[1] == 3289238 and c[4:] == (1042, 1e-10, 3000, 32) for c in self.stand.calls))
        self.assertEqual(sd.NAMES[0], "D64_c0.0001")
        self.assertEqual(prep_path.read_bytes(), sd.dump(prep))

    def test_no_data_count(self):
        self.prep()
        self.stand.modules["s5n_pseudo"].build_data.assert_not_called()
        cand = self.stand.modules["smooth_candidate"]
        for old in ("fs4-manifest-full.json\n" + "7ae20ea0" * 8, None):
            with self.subTest(old=old), mock.patch.object(cand, "N_ROWS_SOURCE", old, create=True):
                if old is None:
                    del cand.N_ROWS_SOURCE
                with self.assertRaises(sd.DevRefusal):
                    self.prep(self.dir / f"v32_{old is None}")
                self.assertEqual(len(self.stand.calls), 9)  # no manifest built after the first prep
        self.stand.n_rows = 3289239
        with self.assertRaises(sd.DevRefusal):
            self.prep(self.dir / "unpinned")

    def test_refusals(self):
        good = (self.npz, self.bkg, sha(self.npz), sha(self.bkg), *self.specs())
        cases = {"npz sha": (good[0], good[1], "0" * 64, *good[3:]),
                 "bkg sha": (*good[:3], "0" * 64, *good[4:]),
                 "sigma sha": (*good[:4], f"{self.sigma}:{'0' * 64}", good[5]),
                 "sigma form": (*good[:4], str(self.sigma), good[5]),
                 "names swapped": (*good[:4], good[5], good[4])}
        for label, args in cases.items():
            with self.subTest(label), self.assertRaises(sd.DevRefusal):
                sd.manifests(*args, self.dir / label.replace(" ", "_"))
        busy = self.dir / "busy"
        busy.mkdir()
        (busy / "x").write_text("x")
        with self.assertRaises(sd.DevRefusal):
            sd.manifests(*good, busy)
        self.assertEqual(self.stand.calls, [])
        np.savez(self.bkg, bkg_reco=np.zeros((2, 5)), bkg_w=np.ones(2))
        with self.assertRaises(sd.DevRefusal):
            sd.manifests(self.npz, self.bkg, sha(self.npz), sha(self.bkg), *good[4:], self.dir / "nokey")

    def test_only_the_named_members_are_read(self):
        """Observed rows and bkg_nd may be there, but reading one would raise: they are pickled objects."""
        want = json.loads(self.prep().read_text())
        poison = np.array([{}], dtype=object)
        window_only(self.npz, measured=poison, measured_weights=poison, MCgen=poison)
        np.savez(self.bkg, bkg_reco=self.reco, bkg_w=self.w, bkg_nd=poison, meta=json.dumps({"npz_sha256": sha(self.npz)}))
        got = json.loads(self.prep(self.dir / "poison").read_text())
        self.assertEqual({k: v for k, v in got.items() if k not in ("npz_sha256", "bkg_sha256")},
                         {k: v for k, v in want.items() if k not in ("npz_sha256", "bkg_sha256")})
        np.savez(self.bkg, bkg_reco=poison, bkg_w=self.w, meta="{}")
        with self.assertRaisesRegex(sd.DevRefusal, "Object arrays cannot be loaded"):
            self.prep(self.dir / "pickled")

    def test_more_refusals(self):
        a_file = self.dir / "a_file"
        a_file.write_text("x")
        with self.assertRaises(sd.DevRefusal):
            self.prep(a_file)
        cases = {"names not json": ("{", "is not JSON"),
                 "names short": (json.dumps({"functional_names": self.fn[:152]}), "lacks 153")}
        for label, (text, why) in cases.items():  # the message pins which check refused
            self.names.write_text(text)
            with self.subTest(label), mock.patch.object(sd, "NAMES_SHA256", sha(self.names)):
                with self.assertRaisesRegex(sd.DevRefusal, why):
                    self.prep(self.dir / label.replace(" ", "_"))
        self.names.write_text(json.dumps({"functional_names": self.fn, "sigma_replicas": 100}))
        np.savez(self.bkg, bkg_reco=self.reco, bkg_w=self.w, bkg_nd=np.ones(1), meta=json.dumps({"npz_sha256": "0" * 64}))
        with self.assertRaisesRegex(sd.DevRefusal, "was dumped against npz"):  # a bkg dumped against another npz (LR F8)
            self.prep(self.dir / "meta")
        for label, meta in {"no npz_sha256": json.dumps({"other": 1}), "meta not JSON": "{",
                            "meta a list": json.dumps([1])}.items():  # LR N4
            np.savez(self.bkg, bkg_reco=self.reco, bkg_w=self.w, bkg_nd=np.ones(1), meta=meta)
            with self.subTest(label), self.assertRaisesRegex(sd.DevRefusal, "meta has no npz_sha256"):
                self.prep(self.dir / label.replace(" ", "_"))
            self.assertFalse((self.dir / label.replace(" ", "_")).exists())
        np.savez(self.bkg, bkg_reco=self.reco, bkg_w=self.w, bkg_nd=np.ones(1), meta=json.dumps({"npz_sha256": sha(self.npz)}))
        self.stand.build_refuses = True
        with self.assertRaises(sd.DevRefusal):  # SmoothRefusal is reported as a DevRefusal (LR F7)
            self.prep(self.dir / "build")
        for label in ("a_file", "names_not_json", "names_short", "meta", "build"):
            self.assertTrue(not (self.dir / label).is_dir() or not any((self.dir / label).iterdir()), label)


class SigmaTest(Base):
    def test_sigma_refusals(self):
        swapped = self.fn[:]
        swapped[0], swapped[1] = swapped[1], swapped[0]
        cases = {"names order": dict(functional_names=swapped), "short": dict(sigma=[1.0] * 152),
                 "nonpositive": dict(sigma=[0.0] + [1.0] * 152), "bool": dict(sigma=[True] + [1.0] * 152),
                 "nan": dict(sigma=[float("nan")] + [1.0] * 152), "replicas": dict(sigma_replicas=100)}
        for label, change in cases.items():
            self.write_sigma(**change)
            with self.subTest(label), mock.patch.object(sd, "SIGMA_SHA256", sha(self.sigma)):
                with self.assertRaises(sd.DevRefusal):
                    sd.sigma_source(*self.specs())
        self.write_sigma()
        with mock.patch.object(sd, "SIGMA_SHA256", "f" * 64), self.assertRaises(sd.DevRefusal):
            sd.sigma_source(*self.specs())  # a file other than the pinned dev_receipt
        self.assertEqual(sd.sigma_source(*self.specs())["n"], 153)



class RealSigmaTest(unittest.TestCase):
    def test_committed_receipts_pass_unpatched(self):
        state = Path(__file__).resolve().parent.parent / "docs/orchestration/state"
        sigma, names = state / "s5n/stage1/dev_receipt.json", state / "s5e/cand/assess_receipt.json"
        got = sd.sigma_source(f"{sigma}:{sd.SIGMA_SHA256}", f"{names}:{sd.NAMES_SHA256}")
        self.assertEqual((got["n"], got["sigma_replicas"], got["sha256"]), (153, 200, sd.SIGMA_SHA256))


class LoadPrepTest(Base):
    def test_load_prep_refusals(self):
        prep = self.prep()
        manifests = json.loads(prep.read_text())["manifests"]
        sd.queue(self.variant(prep, "same.json"), "n", "b", "/r", self.dir / "same", None)  # the unchanged variant passes
        swapped = prep.parent / "c2_D64_c0.0001.json"
        cases = {"no b0_k1_reuse": dict(b0_k1_reuse=None), "extra key": dict(note="x"), "threads": dict(threads=8),
                 "seed": dict(seed=7), "tol": dict(tol=1e-6), "max_iter": dict(max_iter=30),
                 "n_rows": dict(n_rows=3289239), "npz sha form": dict(npz_sha256="x"),
                 "manifest list": dict(manifests={swapped.name: manifests[swapped.name]}), "schema": dict(schema="other/1")}
        for label, change in cases.items():  # every manifest is intact here, so only the change can refuse
            with self.subTest(label), self.assertRaises(sd.DevRefusal):
                sd.queue(self.variant(prep, f"{label}.json", **change), "n", "b", "/r", self.dir / label, None)
            self.assertFalse((self.dir / label).exists(), label)
        swapped.write_bytes((prep.parent / "c2_D256_c0.01.json").read_bytes())
        with self.assertRaises(sd.DevRefusal):  # D256's manifest under D64's name, prep re-hashed
            sd.queue(self.variant(prep, "swap.json", manifests={**manifests, swapped.name: sha(swapped)}),
                     "n", "b", "/r", self.dir / "swap", None)
        odd = json.loads(swapped.read_text())
        odd.update(D=64, c=1e-4, seed=7)
        swapped.write_text(json.dumps(odd))
        with self.assertRaises(sd.DevRefusal):  # right name and (D, c), wrong pinned seed
            sd.queue(self.variant(prep, "seed7.json", manifests={**manifests, swapped.name: sha(swapped)}),
                     "n", "b", "/r", self.dir / "seed7", None)
        odd.update(seed=1042, mean_sha256="0" * 64)
        swapped.write_text(json.dumps(odd))
        with self.assertRaises(sd.DevRefusal):  # a manifest from another template
            sd.queue(self.variant(prep, "mean.json", manifests={**manifests, swapped.name: sha(swapped)}),
                     "n", "b", "/r", self.dir / "mean", None)
        not_json = prep.parent / "nj.json"
        not_json.write_text("{")
        with self.assertRaises(sd.DevRefusal):
            sd.queue(f"{not_json}:{sha(not_json)}", "n", "b", "/r", self.dir / "nj", None)


class QueueTest(Base):
    def test_k1_queue(self):
        meta = self.queue()
        rows = self.rows()
        self.assertEqual(len(rows), 200)
        self.assertEqual(meta["rows"], 200)
        self.assertEqual([r[0] for r in rows[:2]], ["D64_c0.0001_k1_s700000", "D64_c0.0001_k1_s700001"])
        self.assertEqual(rows[180][0], "B0_k1_s700000")
        self.assertEqual(len({r[0] for r in rows}), 200)
        prep = json.loads((self.dir / "prep" / "prep.json").read_text())
        c2 = rows[0]
        want_cfg = f"{self.dir / 'prep' / 'c2_D64_c0.0001.json'}:{prep['manifests']['c2_D64_c0.0001.json']}"
        self.assertEqual(c2, ["D64_c0.0001_k1_s700000", "1", "smooth_candidate.py", "--candidate", "C2", "--config",
                              want_cfg, "--", "--npz", "/s/in.npz", "--bkg", "/s/bkg.npz", "--expect-npz-sha256",
                              sha(self.npz), "--expect-bkg-sha256", sha(self.bkg), "--bkg-mode", "negweight-refined",
                              "--truth", "nominal", "--amplitude", "0", "--pseudo-seed", "700000", "--threads", "32",
                              "--out", "/root/dev/D64_c0.0001/k1/nominal_a0_s700000.npz"])
        self.assertEqual(rows[199][:5], ["B0_k1_s700019", "1", "s5e_candidate.py", "--candidate", "B0"])
        self.assertEqual(rows[199][-1], "/root/dev/B0/k1/nominal_a0_s700019.npz")
        for r in rows[:180]:
            cfg_path, _, cfg_sha = r[6].rpartition(":")
            self.assertEqual(sha(cfg_path), cfg_sha)
        self.assertTrue(all(r[r.index("--threads") + 1] == "32" for r in rows))
        self.assertEqual(len({r[r.index("--out") + 1] for r in rows}), 200)
        q = json.loads((self.dir / "q" / "queue.json").read_text())
        self.assertEqual((q["account"], q["stage"], q["smoke_rows"]), ("m3246_g", "K1", 4))
        self.assertEqual(q["threads_env"], {"OMP_NUM_THREADS": "32", "OPENBLAS_NUM_THREADS": "32", "MKL_NUM_THREADS": "32"})
        smoke = [line.split("\t")[0] for line in (self.dir / "q" / "smoke.tsv").read_text().splitlines()]
        self.assertEqual(smoke, ["D64_c0.001_k1_s700000", "D128_c0.001_k1_s700000", "D256_c0.001_k1_s700000",
                                 "B0_k1_s700000"])
        sums = (self.dir / "q" / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(sums, [f"{sha(self.dir / 'q' / n)}  {n}" for n in ("queue.json", "queue.tsv", "smoke.tsv")])
        self.queue("q2", prep=self.dir / "prep" / "prep.json")
        for n in ("queue.json", "queue.tsv", "smoke.tsv", "SHA256SUMS"):
            self.assertEqual((self.dir / "q" / n).read_bytes(), (self.dir / "q2" / n).read_bytes())

    def test_after_k1(self):
        prep = self.prep()
        meta = self.queue("k23", after=self.k1_table(prep, ["D256_c0.01", "D64_c0.0001"]), prep=prep)
        self.assertEqual(meta["eavail_ratio"], {"path": f"/repo/{sd.EAVAIL_RATIO}", "sha256": sd.EAVAIL_SHA256,
                                                "row_check": "at readout, each K2 product's meta eavail_ratio_sha256 "
                                                             "must equal sha256"})
        self.assertEqual(meta["k1_products_sha256sums"], sha(self.dir / "k1p_k1.json" / "SHA256SUMS"))
        rows = self.rows("k23")
        self.assertEqual(len(rows), 80)
        self.assertEqual(meta["stage"], "K2K3")
        self.assertEqual({r[0].split("_k")[0] for r in rows}, {"D64_c0.0001", "D256_c0.01"})
        self.assertEqual(rows[0][0], "D64_c0.0001_k2_s701000")
        k2 = [r for r in rows if "_k2_" in r[0]]
        k3 = [r for r in rows if "_k3_" in r[0]]
        self.assertEqual((len(k2), len(k3)), (40, 40))
        self.assertTrue(all(r[r.index("--eavail-ratio") + 1] == f"/repo/{sd.EAVAIL_RATIO}" for r in k2))
        self.assertTrue(all("--eavail-ratio" not in r for r in k3))
        self.assertTrue(all(r[r.index("--amplitude") + 1] == "0.3" and r[r.index("--truth") + 1] == "q3_given_eavail_w"
                            for r in k3))
        self.assertEqual((self.dir / "k23" / "smoke.tsv").read_text(), "")

    def test_k1_products(self):
        """LR N1: the pass record binds to K1 products on disk, not to a queue anyone can rebuild."""
        prep = self.prep()
        good = f"{prep}:{sha(prep)}"
        run = lambda spec, products=None: sd.queue(  # noqa: E731
            good, "/s/in.npz", "/s/bkg.npz", "/root", self.dir / "k23", spec, "m3246_g",
            products or self.products(spec), "/repo")
        unrun = self.k1_table(prep, ["D64_c0.001"], name="unrun.json", ran=False)
        with self.assertRaisesRegex(sd.DevRefusal, "list exactly this K1 queue's outputs"):
            run(unrun)
        spec = self.k1_table(prep, ["D64_c0.001"], name="ran.json")
        products = self.products(spec)
        sums = (products / "SHA256SUMS").read_text()
        first = sums.splitlines()[0].partition("  ")[2]
        cases = {
            "a product altered": (lambda: (products / first).write_text("changed"), "does not hash as its SHA256SUMS"),
            "a product missing": (lambda: (products / first).unlink(), "cannot read|cannot hash"),
            "SHA256SUMS edited": (lambda: (products / "SHA256SUMS").write_text(sums + " "), "does not hash to the pass"),
            "a dir with no SHA256SUMS": (lambda: (products / "SHA256SUMS").unlink(), "cannot read|cannot hash"),
        }
        for label, (damage, why) in cases.items():
            snapshot = {p: p.read_bytes() for p in products.rglob("*") if p.is_file()}
            damage()
            with self.subTest(label), self.assertRaisesRegex(sd.DevRefusal, why):
                run(spec)
            self.assertFalse((self.dir / "k23").exists(), label)
            for p, data in snapshot.items():
                p.write_bytes(data)
        lines = sums.splitlines(keepends=True)
        bad_sums = {"line dropped": ("".join(lines[1:]), "list exactly"),
                    "line duplicated": ("".join(lines + lines[:1]), "bad line"),
                    "absolute path": (sums.replace(f"  {first}", f"  /{first}", 1), "bad line"),
                    "dotdot path": (sums.replace(f"  {first}", f"  ../{first}", 1), "bad line"),
                    "no separator": (sums.replace(f"  {first}", f" {first}", 1), "bad line")}
        doc = json.loads(Path(spec.rpartition(":")[0]).read_text())
        for label, (text, why) in bad_sums.items():
            alt = self.dir / f"alt_{label.replace(' ', '_')}"
            for p in products.rglob("*"):
                if p.is_file() and p.name != "SHA256SUMS":
                    (alt / p.relative_to(products)).parent.mkdir(parents=True, exist_ok=True)
                    (alt / p.relative_to(products)).write_bytes(p.read_bytes())
            (alt / "SHA256SUMS").write_text(text)
            table = self.dir / f"{alt.name}.json"
            table.write_text(json.dumps({**doc, "k1_products_sha256sums": sha(alt / "SHA256SUMS")}))
            with self.subTest(label), self.assertRaisesRegex(sd.DevRefusal, why):
                run(f"{table}:{sha(table)}", alt)
        tsv = "".join(f"r{i}\t1\t--\t--out\t/outside/x{i}.npz\n" for i in range(2)).encode("utf-8")
        with self.assertRaisesRegex(sd.DevRefusal, "outside the root"):
            sd.k1_products_check(products, sha(products / "SHA256SUMS"), tsv, "/root")
        self.assertEqual(run(spec)["stage"], "K2K3")  # the undamaged products pass

    def test_k23_account_is_the_k1_account(self):
        """tier3 M1: K2/K3 run on the account K1 ran on (A2 §6: the node class is chosen once)."""
        prep = self.prep()
        good = f"{prep}:{sha(prep)}"
        for k1_account, cli in (("m3246_g", "m5425"), ("m5425", "m3246_g")):
            spec = self.k1_table(prep, ["D64_c0.001"], account=k1_account, name=f"acct_{k1_account}.json")
            with self.subTest(k1=k1_account, cli=cli), self.assertRaisesRegex(sd.DevRefusal, "differs from the K1 pass"):
                sd.queue(good, "/s/in.npz", "/s/bkg.npz", "/root", self.dir / f"x_{cli}", spec, cli,
                         self.products(spec), "/repo")
            self.assertFalse((self.dir / f"x_{cli}").exists())
            meta = sd.queue(good, "/s/in.npz", "/s/bkg.npz", "/root", self.dir / f"ok_{k1_account}", spec, k1_account,
                            self.products(spec), "/repo")
            self.assertEqual((meta["account"], meta["stage"]), (k1_account, "K2K3"))

    def test_refusals(self):
        prep = self.prep()
        good = f"{prep}:{sha(prep)}"
        with self.assertRaisesRegex(sd.DevRefusal, "does not hash"):
            sd.queue(f"{prep}:{'0' * 64}", "n", "b", "/r", self.dir / "a", None)
        for spec in (str(prep), f"{prep}:{sha(prep)[:63]}", f":{sha(prep)}"):
            with self.subTest(spec=spec), self.assertRaisesRegex(sd.DevRefusal, "is not PATH:SHA256"):
                sd.queue(spec, "n", "b", "/r", self.dir / "a", None)
        tables = {"empty": dict(passing=[]), "unknown": dict(passing=["D32_c0.001"]),
                  "dup": dict(passing=["D64_c0.001"] * 2), "shape": dict(passing="D64_c0.001"),
                  "element type": dict(passing=[["D64_c0.001"]]),
                  "other prep": dict(passing=["D64_c0.001"], prep_sha256="0" * 64),
                  "other K1": dict(passing=["D64_c0.001"], k1_sha256sums="0" * 64),
                  "other root": dict(passing=["D64_c0.001"], root="/elsewhere"),
                  "bad account": dict(passing=["D64_c0.001"], account="m3246"),
                  "extra key": dict(passing=["D64_c0.001"], note="x")}
        for label, kw in tables.items():
            passing = kw.pop("passing")
            if label == "bad account":
                spec = self.k1_table(prep, passing, name=f"{label}.json")
                path = Path(spec.rpartition(":")[0])
                path.write_text(json.dumps({**json.loads(path.read_text()), **kw}))
                spec = f"{path}:{sha(path)}"
            else:
                spec = self.k1_table(prep, passing, name=f"{label}.json", **kw)
            why = "account is not one of" if label == "bad account" else ""
            with self.subTest(label), self.assertRaisesRegex(sd.DevRefusal, why):
                sd.queue(good, "/s/in.npz", "/s/bkg.npz", "/root", self.dir / f"t_{label}", spec, "m3246_g",
                         self.products(spec), "/repo")
            self.assertFalse((self.dir / f"t_{label}").exists())
        not_json = self.dir / "nj.json"
        not_json.write_text("{")
        with self.assertRaisesRegex(sd.DevRefusal, "is not JSON|is not a K1 pass record"):
            sd.queue(good, "n", "b", "/r", self.dir / "bad_after", f"{not_json}:{sha(not_json)}", "m3246_g",
                     self.dir, "/repo")
        with self.assertRaises(sd.DevRefusal):
            sd.queue(good, "n", "b", "/r", self.dir / "bad_after", f"{not_json}:{'0' * 64}", "m3246_g", self.dir, "/repo")
        spec = self.k1_table(prep, ["D64_c0.001"], name="ok.json")
        with mock.patch.object(sd, "EAVAIL_SHA256", "f" * 64), self.assertRaisesRegex(sd.DevRefusal, "does not hash"):
            sd.queue(good, "/s/in.npz", "/s/bkg.npz", "/root", self.dir / "eavail", spec, "m3246_g",
                     self.products(spec), "/repo")
        for label, (products, repo) in {"no products": (None, "/repo"), "no repo": (self.products(spec), None),
                                        "relative repo": (self.products(spec), "repo"),
                                        "dotdot repo": (self.products(spec), "/a/../b")}.items():
            with self.subTest(label), self.assertRaisesRegex(sd.DevRefusal, "needs --k1-products and an absolute"):
                sd.queue(good, "/s/in.npz", "/s/bkg.npz", "/root", self.dir / "k23x", spec, "m3246_g", products, repo)
        with self.assertRaisesRegex(sd.DevRefusal, "belong to the K2/K3 queue"):
            sd.queue(good, "n", "b", "/r", self.dir / "k1x", None, "m3246_g", None, "/repo")
        self.assertFalse((self.dir / "k23x").exists() or (self.dir / "k1x").exists())
        with mock.patch.object(sd, "K1", ("nominal", 0.0, None, [700000, 700000])), self.assertRaises(sd.DevRefusal):
            sd.queue(good, "n", "b", "/r", self.dir / "dup_rows", None)
        busy = self.dir / "busy"
        busy.mkdir()
        (busy / "x").write_text("x")
        with self.assertRaises(sd.DevRefusal):
            sd.queue(good, "n", "b", "/r", busy, None)
        with self.assertRaises(sd.DevRefusal):
            sd.queue(good, "n", "b", "/r", self.dir / "bad_acct", None, "m3246")
        self.assertEqual(sd.queue(good, "n", "b", "/r", self.dir / "fallback", None, "m5425")["account"], "m5425")
        manifest = prep.parent / "c2_D128_c0.01.json"
        manifest.write_text(manifest.read_text() + " ")
        with self.assertRaises(sd.DevRefusal):
            sd.queue(good, "n", "b", "/r", self.dir / "altered", None)
        manifest.unlink()
        with self.assertRaises(sd.DevRefusal):
            sd.queue(good, "n", "b", "/r", self.dir / "missing", None)

    def test_main_rc(self):
        prep = self.prep()
        with mock.patch("sys.stderr"), mock.patch("sys.stdout"):
            self.assertEqual(sd.main(["queue", "--prep", f"{prep}:{'0' * 64}", "--npz", "n", "--bkg", "b",
                                      "--root", "/r", "--out", str(self.dir / "m")]), 2)
            self.assertEqual(sd.main(["queue", "--prep", f"{prep}:{sha(prep)}", "--npz", "n", "--bkg", "b",
                                      "--root", "/r", "--out", str(self.dir / "m")]), 0)


class WindowTest(Base):
    def test_the_window_has_five_rising_axes(self):
        self.prep(self.dir / "good")
        self.assertEqual(self.stand.edges, [[[-1e9, 0.5], *([-1e9, 1e9 + i] for i in range(1, 5))]])
        meta = lambda: json.dumps({"npz_sha256": sha(self.npz)})  # noqa: E731
        bad = {"4 axes": {"nedges": 4}, "6 axes": {"nedges": 6}, "a truth value": {"nedges": True}, "a number": {"nedges": 5.0}, "a pair": {"nedges": [5, 5]},
               "falling": {"edges_3": [1.0, 0.0]}, "a step of 0": {"edges_4": [0.0, 1.0, 1.0]}, "not a number": {"edges_2": [0.0, np.nan]},
               "one edge": {"edges_1": [0.0]}, "a table": {"edges_1": [[0.0, 1.0]]}}
        for label, change in bad.items():
            window_only(self.npz, **change)
            np.savez(self.bkg, bkg_reco=self.reco, bkg_w=self.w, meta=meta())
            with self.subTest(label), self.assertRaisesRegex(sd.DevRefusal, "nedges is not 5|do not rise"):
                self.prep(self.dir / "bad")


if __name__ == "__main__":
    unittest.main()
