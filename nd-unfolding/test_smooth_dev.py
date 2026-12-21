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


class StandIns:
    """smooth_candidate and s5n_pseudo stand-ins: the real ones need the 5-D inputs (NERSC) and M1's module."""

    def __init__(self):
        rng = np.random.default_rng(7)
        self.template = rng.normal(size=(30, 5))
        self.calls = []
        cand = types.ModuleType("smooth_candidate")
        cand.template_rows = lambda exp: (exp["tmpl"], 51)

        def build(template_feat, n_rows, D, c, seed, tol, max_iter, threads):
            self.calls.append((template_feat.shape, n_rows, D, c, seed, tol, max_iter, threads))
            return {"D": D, "c": c, "n_rows": n_rows, "seed": seed, "tol": tol, "max_iter": max_iter, "threads": threads,
                    "mean": template_feat.mean(0).tolist()}

        cand.build_c2_manifest = build
        cand.write_manifest = lambda doc, path: Path(path).write_text(json.dumps(doc, sort_keys=True, indent=1) + "\n")
        pseudo = types.ModuleType("s5n_pseudo")
        pseudo.s5c_unfold = types.SimpleNamespace(load_inputs=lambda p: {"npz": str(p)})
        pseudo.build_data = lambda inputs, bkg: {"tmpl": self.template, "bkg_keys": sorted(bkg)}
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
        np.savez(self.npz, x=np.arange(3))
        np.savez(self.bkg, bkg_reco=np.zeros((2, 5)), bkg_w=np.ones(2), bkg_nd=np.ones(1))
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
        return sd.queue(f"{prep}:{sha(prep)}", "/s/in.npz", "/s/bkg.npz", "/root", self.dir / out_name, after)

    def rows(self, out_name="q"):
        return [line.split("\t") for line in (self.dir / out_name / "queue.tsv").read_text().splitlines()]


class ManifestsTest(Base):
    def test_nine_manifests_and_prep(self):
        prep_path = self.prep()
        prep = json.loads(prep_path.read_text())
        self.assertEqual(sorted(prep["manifests"]), sorted(f"c2_{n}.json" for n in sd.NAMES))
        for fname, want in prep["manifests"].items():
            self.assertEqual(sha(prep_path.parent / fname), want)
        self.assertEqual(prep["n_rows"], 51)
        self.assertEqual(prep["template_rows"], 30)
        self.assertEqual(prep["template_sha256"], hashlib.sha256(self.stand.template.astype(np.float64).tobytes()).hexdigest())
        self.assertEqual(prep["sigma_source"], {"path": str(self.sigma), "sha256": sha(self.sigma), "key": "sigma",
                                                "n": 153, "sigma_replicas": 200, "names_path": str(self.names),
                                                "names_sha256": sha(self.names)})
        self.assertEqual(prep["b0_k1_reuse"]["result"], "rerun")
        self.assertEqual((prep["seed"], prep["tol"], prep["max_iter"], prep["threads"]), (1042, 1e-10, 3000, 32))
        self.assertEqual([tuple(c[2:4]) for c in self.stand.calls], list(sd.GRID))
        self.assertTrue(all(c[0] == (30, 5) and c[1] == 51 and c[4:] == (1042, 1e-10, 3000, 32) for c in self.stand.calls))
        self.assertEqual(sd.NAMES[0], "D64_c0.0001")
        self.assertEqual(prep_path.read_bytes(), sd.dump(prep))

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
        table = self.dir / "k1.json"
        table.write_text(json.dumps({"pass": ["D256_c0.01", "D64_c0.0001"]}))
        meta = self.queue("k23", after=f"{table}:{sha(table)}", prep=prep)
        rows = self.rows("k23")
        self.assertEqual(len(rows), 80)
        self.assertEqual(meta["stage"], "K2K3")
        self.assertEqual({r[0].split("_k")[0] for r in rows}, {"D64_c0.0001", "D256_c0.01"})
        self.assertEqual(rows[0][0], "D64_c0.0001_k2_s701000")
        k2 = [r for r in rows if "_k2_" in r[0]]
        k3 = [r for r in rows if "_k3_" in r[0]]
        self.assertEqual((len(k2), len(k3)), (40, 40))
        self.assertTrue(all(r[r.index("--eavail-ratio") + 1] == sd.EAVAIL_RATIO for r in k2))
        self.assertTrue(all("--eavail-ratio" not in r for r in k3))
        self.assertTrue(all(r[r.index("--amplitude") + 1] == "0.3" and r[r.index("--truth") + 1] == "q3_given_eavail_w"
                            for r in k3))
        self.assertEqual((self.dir / "k23" / "smoke.tsv").read_text(), "")

    def test_refusals(self):
        prep = self.prep()
        good = f"{prep}:{sha(prep)}"
        with self.assertRaises(sd.DevRefusal):
            sd.queue(f"{prep}:{'0' * 64}", "n", "b", "/r", self.dir / "a", None)
        table = self.dir / "t.json"
        for label, doc in {"empty": {"pass": []}, "unknown": {"pass": ["D32_c0.001"]}, "dup": {"pass": ["D64_c0.001"] * 2},
                           "shape": {"pass": "D64_c0.001"}}.items():
            table.write_text(json.dumps(doc))
            with self.subTest(label), self.assertRaises(sd.DevRefusal):
                sd.queue(good, "n", "b", "/r", self.dir / f"t_{label}", f"{table}:{sha(table)}")
        with self.assertRaises(sd.DevRefusal):
            sd.queue(good, "n", "b", "/r", self.dir / "bad_after", f"{table}:{'0' * 64}")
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


if __name__ == "__main__":
    unittest.main()
