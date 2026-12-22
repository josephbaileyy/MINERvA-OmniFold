"""Controls for vz139_rollup on SYNTHETIC members only (no real data are read): the declared band sets, every block
recomputed by an independent formula, the files read back through z_build's own Source and gates, and each refusal
beside a run that passes."""
import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
import p4_lib as p4  # noqa: E402
import s1_assemble as sa  # noqa: E402
import vz139_rollup as vr  # noqa: E402
import z_assembly as assembly  # noqa: E402
import z_build  # noqa: E402
import z_contract as contract  # noqa: E402
import z_receipt as receipt  # noqa: E402

N, NPT = 65856, sa.s1.fine_shape()[0]
K = 40                                              # reported bins, spread over the pT bins


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


class Fixture:
    """All declared members on a small support. ``self.x`` keeps every member's full-grid values."""

    def __init__(self, tmp: Path):
        self.tmp, self.rng = tmp, np.random.default_rng(139)
        self.rows = np.sort(self.rng.choice(N, K, replace=False))
        self.x, self.table = {}, []
        (tmp / "m").mkdir()
        base = self.rng.uniform(0.5, 1.5, K) * 1e-40
        self.base = base
        for role, members in vr.expected_members().items():
            for name in sorted(members):
                v = base if role == "central" else base * (1 + self.rng.normal(0, 0.05, K))
                x = np.zeros(N)
                x[self.rows] = v
                if role != "central":
                    x[(self.rows[0] + 1) % N] = 7e-40    # filled off the central's support: must be dropped
                self.write(role, name, x)
        self.flux = np.linspace(1, 2, NPT)
        self.inputs = tmp / "inputs.npz"
        np.savez(self.inputs, flux=self.flux)
        self.scale = 1 + self.rng.uniform(-0.1, 0.1, (2, NPT))
        self.x01 = tmp / "x01.npz"
        np.savez(self.x01, phi_cv=self.flux, scale=self.scale)
        self.w = self.rng.uniform(0, 2, 100)
        self.cons = tmp / "cons.txt"
        self.cons.write_text("".join(f"Flux {i} {float(v)!r}\n" for i, v in enumerate(self.w)))
        self.declaration = tmp / "D.md"
        self.declaration.write_text("synthetic declaration\n")

    def meta(self, role: str, name: str) -> dict:
        seed, b = 42, None
        if role == "stat":
            b = int(name[1:])
        elif role == "seeds":
            s, _, r = name.partition("_b")
            seed, b = int(s[1:]), int(r)
        m = {"schema": "s5p-universe/1" if role == "universes" else "s5p-numerics/1", "config": "R", "capacity": None,
             "iters": 5, "estimator_seed": seed,
             "estimator_params": [{"n_estimators": 100, "num_leaves": 8, "random_state": seed}] * 3,
             "refinement": {"classifier_params": {"n_estimators": 400, "num_leaves": 31, "random_state": seed + 3}},
             "bootstrap_seed": b, "jitter_seed": None if b is None else 100 + b,
             "coords": "float32" if b is None else "float64", "input_npz_sha256": "a" * 64, "bkg_dump_sha256": "b" * 64}
        if role == "universes":
            band, _, i = name.rpartition("_")
            m["universe"] = f"{band}:{i}"
            if band == "Flux":
                m.update(flux_universe_file="f.root", universe_info={"flux_ratio_mean": 1.0})
        return m

    def write(self, role: str, name: str, x: np.ndarray, **meta) -> None:
        p = self.tmp / "m" / f"{role}-{name}.npz"
        np.savez_compressed(p, xsec_flat=x, meta=json.dumps({**self.meta(role, name), **meta}))
        self.x[role, name] = x
        row = {"role": role, "member": name, "path": str(p), "sha256": digest(p), "input_npz_sha256": "a" * 64,
               "bkg_dump_sha256": "b" * 64}
        self.table = [r for r in self.table if (r["role"], r["member"]) != (role, name)] + [row]

    def roster(self, rows=None) -> Path:
        p = self.tmp / "roster.tsv"
        with p.open("w", newline="") as fh:
            w = csv.DictWriter(fh, vr.COLUMNS, delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(self.table if rows is None else rows)
        return p

    def run(self, out: str, rows=None, gate=None, inputs_sha=None) -> dict:
        with mock.patch.object(sa, "X01_SHA256", digest(self.x01)), \
                mock.patch.object(sa, "CONSTRAINT_SHA256", digest(self.cons)):
            return vr.rollup(self.roster(rows), self.inputs, inputs_sha or digest(self.inputs), self.x01, self.cons,
                             self.tmp / out, gate)

    def v(self, role: str, name: str) -> np.ndarray:
        return self.x[role, name][self.rows]


class DeclaredSets(unittest.TestCase):
    def test_the_member_counts_are_the_declarations(self):
        self.assertEqual({r: len(s) for r, s in vr.expected_members().items()},
                         {"central": 1, "universes": 175, "laterals": 10, "stat": 50, "seeds": 80, "cresp": 11})

    def test_the_residual_set_is_the_135s_without_rvp1pi_plus_the_response_bands(self):
        self.assertEqual(set(contract.RESIDUAL_BANDS) - set(vr.RESIDUAL_V21), {"Rvp1pi"})
        self.assertEqual(set(vr.RESIDUAL_V21) - set(contract.RESIDUAL_BANDS),
                         {"Resp_proton", "Resp_meson", "Resp_em", "Resp_other"})
        self.assertEqual(len(vr.RESIDUAL_V21), 30)

    def test_the_v2_universe_bands_fill_every_vertical_and_residual_name(self):
        self.assertEqual(set(sa.EXPECT) | {vr.NORM_BAND} | set(vr.RESP_BANDS),
                         set(contract.VERT_BANDS) | set(vr.RESIDUAL_V21))

    def test_the_support_prefix_is_z_builds(self):
        self.assertEqual(vr.SUPPORT_PREFIX, z_build.SUPPORT_PREFIX)


class Rollup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._t = tempfile.TemporaryDirectory()
        cls.fx = Fixture(Path(cls._t.name))
        cls.out, cls.error = cls.fx.tmp / "out", None
        try:
            cls.rec = cls.fx.run("out")
        except SystemExit as e:                     # else unittest exits with no verdict on any test
            cls.error = f"the rollup refused the declared members: {e}"
            return
        cls.sup = dict(np.load(cls.out / "support.npz"))
        cls.act = dict(np.load(cls.out / "active.npz"))

    @classmethod
    def tearDownClass(cls):
        cls._t.cleanup()

    def setUp(self):
        if self.error:
            self.fail(self.error)

    def close(self, got, want):
        np.testing.assert_allclose(got, want, rtol=1e-9, atol=1e-12 * np.abs(want).max())

    def cov_loop(self, X, w=None, ddof=0):
        """An independent form: an explicit sum of weighted outer products."""
        w = np.ones(len(X)) if w is None else w
        mu = sum(a * x for a, x in zip(w, X)) / sum(w)
        return sum(a * np.outer(x - mu, x - mu) for a, x in zip(w, X)) / (sum(w) - ddof)

    def test_universe_bands_are_mean_centred_over_n(self):
        for b in ("2p2h", "MaRES", "GEANT_Pion"):
            X = [self.fx.v("universes", f"{b}_{i}") for i in range(sa.EXPECT[b])]
            self.close(self.sup[vr.SUPPORT_PREFIX + b], self.cov_loop(X))

    def test_flux_carries_the_constraint_weights(self):
        X = [self.fx.v("universes", f"Flux_{i}") for i in range(100)]
        got = self.sup[vr.SUPPORT_PREFIX + "Flux"]
        self.close(got, self.cov_loop(X, self.fx.w))
        self.assertGreater(np.abs(got / self.cov_loop(X) - 1).max(), 0.01)      # the unweighted form is different

    def test_laterals_and_the_minos_rescale(self):
        pt = np.unravel_index(self.fx.rows, sa.s1.fine_shape())[0]
        total = 0
        for b in sa.LATERAL_BANDS:
            lo, hi = (self.fx.v("laterals", f"{b}_{i}") * (self.fx.scale[i][pt] if b == sa.MINOS else 1) for i in (0, 1))
            want = np.outer((hi - lo) / 2, (hi - lo) / 2)
            self.close(self.act[p4.candidate_band_key(b)], want)
            np.testing.assert_array_equal(self.sup[vr.SUPPORT_PREFIX + b], self.act[p4.candidate_band_key(b)])
            total = total + want
        self.close(self.act[p4.CANDIDATE_ACTIVE_TOTAL_KEY], total)

    def test_normalization_is_the_formula(self):
        self.close(self.sup[vr.SUPPORT_PREFIX + vr.NORM_BAND], 0.014 ** 2 * np.outer(self.fx.base, self.fx.base))

    def test_response_bands_and_cross_talk_kept_out(self):
        for s in ("proton", "meson", "em", "other"):
            d = (self.fx.v("cresp", f"{s}_p1") - self.fx.v("cresp", f"{s}_m1")) / 2
            self.close(self.sup[vr.SUPPORT_PREFIX + f"Resp_{s}"], np.outer(d, d))
        self.assertFalse([k for k in self.sup if "xtalk" in k.lower()])
        d = (self.fx.v("cresp", "xtalk_p1") - self.fx.v("cresp", "xtalk_m1")) / 2
        self.close(np.load(self.out / "beside.npz")["hCov_resp_xtalk_NOT_SUMMED"], np.outer(d, d))

    def test_stat_and_seed_blocks(self):
        S = [self.fx.v("stat", f"b{b}") for b in range(1, 51)]
        self.close(np.load(self.out / "stat.npz")[vr.STAT_KEY], self.cov_loop(S, ddof=1))
        M = [np.mean(S[:20], axis=0)] + [
            np.mean([self.fx.v("seeds", f"s{s}_b{b}") for b in range(1, 21)], axis=0) for s in (45, 48, 51, 54)]
        self.close(np.load(self.out / "ml.npz")[vr.ML_KEY], self.cov_loop(M, ddof=1))

    def test_support_rows_come_from_the_central(self):
        self.assertEqual(self.rec["n_rows"], K)                 # members' off-support bin is not a row
        self.assertEqual(self.rec["row_order_sha256"], receipt.sha256_array(self.fx.rows.astype(np.int64)))
        np.testing.assert_array_equal(np.load(self.out / "central.npz")["hXSecND_flat"], self.fx.x["central", "central"])

    def test_z_build_reads_the_files_and_the_assembly_closes(self):
        src = {n: z_build.Source({"path": str(self.out / f"{n}.npz"), "format": "npz",
                                  "sha256": self.rec["files"][n]["sha256"]}, self.out)
               for n in ("support", "active", "stat", "ml")}
        with src["support"] as sup, src["active"] as act, src["stat"] as st, src["ml"] as ml:
            inv = sorted(k[len(vr.SUPPORT_PREFIX):] for k in sup.keys())
            res = sorted(set(inv) - set(contract.VERT_BANDS) - set(contract.LATERAL_BANDS))
            lat = {b: act.read(p4.candidate_band_key(b), (K, K)) for b in contract.LATERAL_BANDS}
            p4.check_component_sum(act.read(p4.CANDIDATE_ACTIVE_TOTAL_KEY, (K, K)), lat)
            parts = {"cov_vert_sum": z_build._sum_bands(sup, contract.VERT_BANDS, vr.SUPPORT_PREFIX, K),
                     "cov_residual_sum": z_build._sum_bands(sup, res, vr.SUPPORT_PREFIX, K),
                     "cov_lateral_sum": sum(lat.values()), "cov_stat": st.read(vr.STAT_KEY, (K, K)),
                     "cov_ml": ml.read(vr.ML_KEY, (K, K))}
            assembly.gate_symmetry_psd(sum(parts.values()))
        # the 135 contract refuses this inventory (45 bands, Rvp1pi in); the v2.1 counts accept it
        with self.assertRaises(contract.ZContractError):
            contract.check_band_partition(contract.VERT_BANDS, res, contract.LATERAL_BANDS, inv)
        with self.assertRaises(contract.ZContractError):
            contract.check_declared_residual(res)
        with mock.patch.multiple(contract, N_BANDS_TOTAL=48, N_RESIDUAL=30, RESIDUAL_BANDS=vr.RESIDUAL_V21):
            contract.check_band_partition(contract.VERT_BANDS, res, contract.LATERAL_BANDS, inv)
            contract.check_declared_residual(res)


class Refusals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._t = tempfile.TemporaryDirectory()
        cls.fx = Fixture(Path(cls._t.name))
        cls.n = 0

    @classmethod
    def tearDownClass(cls):
        cls._t.cleanup()

    def refuses(self, pattern, **k):
        type(self).n += 1
        try:
            self.fx.run(f"r{self.n}", **k)
        except SystemExit as e:
            self.assertRegex(str(e), pattern)
        except Exception as e:
            self.fail(f"not refused, but broke later: {e!r}")
        else:
            self.fail("not refused")

    def edit(self, role, name, **new):
        return [{**r, **new} if (r["role"], r["member"]) == (role, name) else r for r in self.fx.table]

    def with_product(self, role, name, x=None, **meta):
        """The roster with one product rewritten; the original is restored afterwards."""
        old, table = self.fx.x[role, name], self.fx.table
        self.addCleanup(setattr, self.fx, "table", table)
        self.addCleanup(self.fx.write, role, name, old)
        self.fx.write(role, name, old if x is None else x, **meta)

    def test_a_missing_and_an_extra_member(self):
        self.refuses("universes differs.*MaRES_1", rows=[r for r in self.fx.table if r["member"] != "MaRES_1"])
        extra = {**self.fx.table[0], "role": "universes", "member": "Rvp1pi_0", "sha256": "c" * 64}
        self.refuses("extra.*Rvp1pi_0", rows=self.fx.table + [extra])

    def test_a_repeated_member_and_repeated_bytes(self):
        self.refuses("listed twice", rows=self.fx.table + [self.fx.table[0]])
        a, b = [r for r in self.fx.table if r["role"] == "stat"][:2]
        self.refuses("same bytes", rows=self.edit("stat", b["member"], path=a["path"], sha256=a["sha256"]))

    def test_changed_bytes_and_wrong_inputs(self):
        self.refuses("stat/b7", rows=self.edit("stat", "b7", sha256="d" * 64))
        self.refuses("input_npz_sha256", rows=self.edit("laterals", "BeamAngleX_0", input_npz_sha256="e" * 64))

    def test_a_swapped_universe(self):
        self.with_product("universes", "MaRES_1", universe="MaRES:0")
        self.refuses("universe 'MaRES:0' != 'MaRES:1'")

    def test_a_flux_universe_without_its_flux(self):
        self.with_product("universes", "Flux_3", flux_universe_file=None)
        self.refuses("universes/Flux_3: a Flux universe without its own flux")

    def test_a_wrong_seed_and_a_wrong_replica(self):
        self.with_product("seeds", "s45_b2", bootstrap_seed=3)
        self.refuses("bootstrap_seed 3 != 2")

    def test_non_finite_members(self):
        x = self.fx.x["cresp", "em_p1"].copy()
        x[5] = np.nan
        self.with_product("cresp", "em_p1", x)
        self.refuses("cresp/em_p1.*non-finite")

    def test_an_existing_output(self):
        (self.fx.tmp / "there").mkdir()
        with self.assertRaises(FileExistsError):
            self.fx.run("there")

    def test_real_inputs_cannot_be_called_synthetic(self):
        self.refuses("real run and needs the gate record", inputs_sha=vr.REAL_INPUTS_SHA256)
        self.refuses("real run and needs the gate record",
                     rows=self.edit("stat", "b7", input_npz_sha256=vr.REAL_INPUTS_SHA256))
        self.refuses("must bind the 139 inputs", gate={"x": 1})

    def test_the_gate_record(self):
        d, g = self.fx.declaration, self.fx.tmp / "gate.json"
        ok = {"reader": "tier3-design", "verdict": "ACCEPT", "declaration_sha256": digest(d)}
        g.write_text(json.dumps(ok))
        self.assertEqual(vr.check_gate(g, d)["declaration_sha256"], digest(d))
        for bad in ({"verdict": "REVISE"}, {"reader": "eav139"}, {"declaration_sha256": "0" * 64}):
            g.write_text(json.dumps({**ok, **bad}))
            with self.assertRaisesRegex(SystemExit, "is not tier3-design's ACCEPT"):
                vr.check_gate(g, d)
        with self.assertRaisesRegex(SystemExit, "need --gate-record"):
            vr.check_gate(None, d)


if __name__ == "__main__":
    unittest.main()
