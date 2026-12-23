"""Tests of the 2D half on made-up numbers. No real pseudo-experiment, truth or covariance file is opened.
    python3 -I -B test_covcmp_2d.py CLONE"""
import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = Path(sys.argv.pop(1)).resolve()
sys.path[:0] = [str(HERE), str(REPO / "2d-unfolding/cov2d")]
import cov2d_score as cs  # noqa: E402
import covcmp_2d as h  # noqa: E402
import covcmp_stats as st  # noqa: E402

c = cs.c


def made_up(truth, seed, b_true=0.03):
    """Every input of one tune, made up: X = T (1 + b_true) + noise, then the committed scorer's two steps."""
    rng = np.random.default_rng(seed)
    rep = np.zeros(224, bool)
    rep[rng.permutation(np.delete(np.arange(224), c.OUTLIER_CELL))[:204]] = True
    rep[c.OUTLIER_CELL] = True
    seeds = list(c.TOY_SEEDS[truth])
    all_seeds = [c.REALIZATION_SEED[truth]] + seeds
    base = 10 ** rng.uniform(-42, -38, 224)
    xs = base * (1 + 0.05 * rng.normal(size=(301, 224)))
    T = xs[1:, rep]
    X = T * (1 + b_true) + 0.02 * base[rep] * rng.normal(size=T.shape)
    bands = {f"band__{b}": base[rep] * (1 + 0.01 * rng.normal(size=(2, 205))) for b in c.LATERAL_BANDS[:-1]}
    minos = base[rep] * (1 + 0.01 * rng.normal(size=(2, 205)))
    natures = [{"role": "realization", "seed": all_seeds[0], "lateral_signs": [1] * 5, "norm_z": 0.0}] + [
        {"role": "toy", "seed": s, "lateral_signs": [int(v) for v in rng.choice((-1, 1), 5)],
         "norm_z": float(rng.normal())} for s in seeds]
    d = cs.lateral_deltas({k[6:]: v for k, v in bands.items()}, minos)
    after = np.stack([cs.surrogate(X[k], n["lateral_signs"], n["norm_z"], d)[0] for k, n in enumerate(natures[1:])])
    return {"E": {"E": after - T, "seeds": np.array(seeds)}, "blocks": {"rep": rep, "minos_x": minos, **bands},
            "truth": {"xsec": xs.reshape(301, 14, 16), "seeds": np.array(all_seeds)},
            "pseudo": {"natures": natures}, "null": {"truth": truth, "verdict": "PASS"},
            "score": {"truth": truth, "verdict": "UNDER-COVERS", "controls_failed": []}, "X": X, "T": T, "after": after}


def dump(o):
    f = io.BytesIO()
    np.savez(f, **o)
    return f.getvalue()


class Case(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        self.addCleanup(self.td.cleanup)
        self.edit = {}
        self.m = {"G18": made_up("G18", 1), "AR23": made_up("AR23", 2, -0.02)}

    def write(self):
        pins = {}
        repo, tdir = self.root / "in", self.root / "truth"
        repo.mkdir(), tdir.mkdir()
        for t, m in self.m.items():
            raw = dump(m["truth"])
            (tdir / f"truth_{t}.npz").write_bytes(raw)
            H = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
            r = {k: dump(m[k]) if k in ("E", "blocks") else json.dumps(m[k]).encode()
                 for k in ("E", "blocks", "score", "pseudo")}
            m["null"].update(blocks_npz_sha256=H(r["blocks"]), inventory={
                "truth_xsec_npz": {"sha256": H(raw)}, "pseudo_a_json": {"sha256": H(r["pseudo"])}})
            self.edit.get("null", lambda n: None)(m["null"])
            r["null"] = json.dumps(m["null"]).encode()
            cap = {"truth": t, "status": "OK", "A0": {"equal": True}, "e_npz_sha256": H(r["E"]),
                   "ref_score_sha256": H(r["score"]), "null_digest": H(r["null"])}
            self.edit.get("capture", lambda n: None)(cap)
            r["capture"] = json.dumps(cap).encode()
            pins[t] = {}
            for k, raw in r.items():
                (repo / f"{t}_{k}").write_bytes(raw)
                pins[t][k] = (str(repo / f"{t}_{k}"), hashlib.sha256(raw).hexdigest())   # absolute: replaces --repo
        return pins, tdir

    def run_main(self, pins, tdir):
        out, buf = self.root / "out", io.StringIO()
        with mock.patch.object(h, "PINS", pins), contextlib.redirect_stdout(buf):
            h.main(["--repo", str(REPO), "--truth-dir", str(tdir), "--out", str(out)])
        return out, buf.getvalue()

    def refuses(self, text, pins=None):
        p, tdir = self.write()
        with self.assertRaisesRegex(h.Refusal, text):
            self.run_main(pins(p, tdir) if pins else p, tdir)
        self.assertFalse((self.root / "out").exists())

    def test_values_against_a_direct_computation(self):
        out, said = self.run_main(*self.write())
        for t, m in self.m.items():
            rows = [r.split("\t") for r in (out / f"bins_{t}.tsv").read_text().splitlines()]
            self.assertEqual(rows[0], ["cell", "pt_row", "pz_col", "bias", "bias_se", "spread"])
            v = np.array(rows[1:], float)
            self.assertEqual(v.shape, (205, 6))
            np.testing.assert_array_equal(v[:, 0], np.flatnonzero(m["blocks"]["rep"]))
            np.testing.assert_array_equal(v[:, 0], v[:, 1] * 16 + v[:, 2])
            tb = m["T"].mean(0)
            np.testing.assert_allclose(v[:, 3], (m["X"].mean(0) - tb) / tb, rtol=0, atol=1e-13)
            np.testing.assert_allclose(v[:, 5], np.std(m["after"] - m["T"], axis=0, ddof=1) / tb, rtol=1e-10)
        self.assertNotIn("bias", (out / "record.json").read_text())
        self.assertNotRegex(said.replace("bins_*.tsv", ""), r"bias|spread")

    def test_bias_is_before_the_steps_and_spread_after(self):
        out, _ = self.run_main(*self.write())
        m = self.m["G18"]
        v = np.loadtxt(out / "bins_G18.tsv", skiprows=1)
        b_after = (m["after"] - m["T"]).mean(0) / m["T"].mean(0)
        s_before = np.std(m["X"] - m["T"], axis=0, ddof=1) / m["T"].mean(0)
        self.assertGreater(np.max(np.abs(v[:, 3] - b_after)), 1e-5)
        self.assertGreater(np.min(np.abs(v[:, 5] - s_before)), 1e-7)

    def test_standard_error_against_many_repeats(self):
        rng = np.random.default_rng(3)
        T = 5 * (1 + 0.1 * rng.normal(size=(4000, 300, 2)))
        X = T * np.array([1.2, 1.0]) + 0.1 * rng.normal(size=T.shape)     # a bias proportional to T has little noise
        got = [st.bias(X[i], T[i]) for i in range(4000)]
        ratio = np.mean([g[1] for g in got], axis=0) / np.std([g[0] for g in got], axis=0)
        np.testing.assert_allclose(ratio, 1, atol=0.05)
        np.testing.assert_allclose(np.mean([g[0] for g in got], axis=0), [0.2, 0.0], atol=1e-3)

    def test_stats_refuse(self):
        g = np.ones((3, 2))
        for X, T, text in ((g, g[:2], "shape"), (g * np.nan, g, "finite"), (g, g * 0, "positive"), (g[:1], g[:1], "shape")):
            with self.assertRaisesRegex(st.Refusal, text):
                st.bias(X, T)
            with self.assertRaisesRegex(st.Refusal, text):
                st.spread(X, T)

    def test_wrong_sha(self):
        self.refuses("is sha256", lambda p, d: {**p, "AR23": {**p["AR23"], "E": (p["AR23"]["E"][0], "0" * 64)}})

    def test_wrong_truth_file(self):
        self.edit["null"] = lambda n: n["inventory"]["truth_xsec_npz"].update(sha256="1" * 64)
        self.refuses("truth_G18.npz is sha256")

    def test_each_link_between_the_records(self):
        bad = "2" * 64
        for where, edit, text in (
                ("capture", lambda d: d.update(e_npz_sha256=bad), "name this E"),
                ("capture", lambda d: d.update(ref_score_sha256=bad), "name this score"),
                ("capture", lambda d: d.update(null_digest=bad), "name this null record"),
                ("null", lambda d: d.update(blocks_npz_sha256=bad), "name this blocks"),
                ("null", lambda d: d["inventory"]["pseudo_a_json"].update(sha256=bad), "name this pseudo_a.json"),
                ("capture", lambda d: d.update(status="STOP"), "status OK"),
                ("capture", lambda d: d["A0"].update(equal=False), "status OK"),
                ("capture", lambda d: d.update(truth="G18C"), "status OK"),
                ("capture", lambda d: d.pop("e_npz_sha256"), "name this E")):
            with self.subTest(text=text), tempfile.TemporaryDirectory() as td:
                self.root, self.edit = Path(td), {where: edit}
                self.refuses(text)

    def test_truth_shape(self):
        t = self.m["G18"]["truth"]
        t["xsec"] = t["xsec"].reshape(301, 16, 14)
        self.refuses("not 301 x 14 x 16")

    def test_scorer_is_pinned(self):
        with mock.patch.dict(h.SCORER, {"2d-unfolding/cov2d/cov2d_score.py": "3" * 64}):
            self.refuses("cov2d_score.py is sha256")

    def test_swapped_tunes(self):
        self.refuses("not G18's", lambda p, d: {"G18": p["AR23"], "AR23": p["G18"]})

    def test_null_not_pass(self):
        self.m["AR23"]["null"]["verdict"] = "INVALID"
        self.refuses("null record's verdict")

    def test_grade_invalid(self):
        self.m["AR23"]["score"]["verdict"] = "INVALID"
        self.refuses("failed control or a stop")

    def test_control_failed(self):
        self.m["AR23"]["score"]["controls_failed"] = ["x"]
        self.refuses("failed control or a stop")

    def test_error_seed_order(self):
        s = self.m["G18"]["E"]["seeds"]
        s[[0, 1]] = s[[1, 0]]
        self.refuses("in seed order")

    def test_pseudo_order(self):
        n = self.m["G18"]["pseudo"]["natures"]
        n[1], n[2] = n[2], n[1]
        self.refuses("declared seeds in order")

    def test_truth_rows_order(self):
        s = self.m["G18"]["truth"]["seeds"]
        s[[1, 2]] = s[[2, 1]]
        self.refuses("draws in order")

    def test_204_bins(self):
        r = self.m["G18"]["blocks"]["rep"]
        r[np.flatnonzero(r)[0]] = False
        self.refuses("not 205")

    def test_truth_not_positive(self):
        m = self.m["G18"]
        m["truth"]["xsec"].reshape(301, -1)[5, np.flatnonzero(m["blocks"]["rep"])[7]] = 0
        self.refuses("not positive")

    def test_bad_sign_is_refused_by_the_committed_scorer(self):
        self.m["G18"]["pseudo"]["natures"][4]["lateral_signs"][0] = 0
        with self.assertRaisesRegex(c.Refusal, "sign"):
            self.run_main(*self.write())

    def test_round_trip_catches_a_changed_step(self):
        p = self.write()
        real = cs.surrogate
        with mock.patch.object(cs, "surrogate", lambda x, s, z, d: real(x, s, z * (1 + 1e-6), d)):
            with self.assertRaisesRegex(h.Refusal, "does not return"):
                self.run_main(*p)

    def test_existing_out(self):
        p = self.write()
        (self.root / "out").mkdir()
        with self.assertRaisesRegex(h.Refusal, "--out exists"):
            self.run_main(*p)


if __name__ == "__main__":
    unittest.main()
