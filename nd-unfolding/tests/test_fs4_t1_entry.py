#!/usr/bin/env python3
"""Tests of the T1 entry (fs4_t1_entry.py): W-T1a (the fixed-edge install on all three chains), W-T1b's prep and
member rule, W-T1c ((T1,B0)), the T1 GO's erratum E1 and pair widening (STEP4-T1-INTERFACE-SPEC.md §7 tests 1, 2, 4
and 7; tests 3, 5 and 6 are the readout's and the runner's).

The rows go through the real T1 entry, T0's real run(), step (iii)'s real install, the real probe and the bound
s5p_numerics / s5p_nullexp / s5n_pseudo / s5e_candidate, on test_fs4_t0's synthetic staged tree with finer coordinates
(so set E1's 253 edges are placeable) and some rows failing reco (so the reg role fits). The estimators are
test_rounding_mechanism's stand-ins; PILOT-FB's G3 (a)-(c) need LightGBM's own Dataset and model text, so they are
stubbed to pass here, and RealLightGBM runs them for real where LightGBM is importable.
Run: python3 -B nd-unfolding/tests/test_fs4_t1_entry.py
"""
import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import traceback
import unittest
import unittest.mock as um
from pathlib import Path

import numpy as np

ND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ND))
sys.path.insert(0, str(ND / "tests"))
import fb_pilot_edges as E  # noqa: E402
import fb_pilot_probe as P  # noqa: E402
import fs4_t0_entry as T0E  # noqa: E402
import fs4_t1_entry as T1  # noqa: E402
import fs4_t1_members as M  # noqa: E402
import fs4_manifest as MF  # noqa: E402
import fs4_readout as RO  # noqa: E402
import fs4t1_manifest as TM  # noqa: E402
import fs4t1_readout as TR  # noqa: E402
import rounding_mechanism_probe as rmp  # noqa: E402
import test_fs4_t0 as T  # noqa: E402

for _m in (T1, M):
    if not Path(_m.__file__).resolve().is_relative_to(ND.resolve()):
        raise SystemExit(f"{_m.__name__} was imported from {_m.__file__}, not this tree's {ND}")
B0 = T.B0
R = T.R
LGB = "4.6.0"  # fb_pilot_s.O3_RECEIPT's version


# ---------------------------------------------------------------------------------------------- the fixture
def write_t1_fixture(d: Path) -> dict:
    """test_fs4_t0's staged tree on a 1/4096 lattice, with 15% of the rows failing reco (npz and bank alike)."""
    lat0 = T.trm.lattice
    with um.patch.object(T.trm, "lattice", lambda rng, n: lat0(rng, n, step=1 / 4096)):
        st = T.write_fixture(d)
    npz, bkg, cv = Path(st["npz"]), Path(st["bkg"]), Path(st["bank"]) / "cv.npz"
    with np.load(npz) as z:
        a = {k: z[k] for k in z.files}
    pr = np.random.default_rng(12).random(a["pass_reco"].shape[0]) < 0.85
    a["pass_reco"] = pr
    np.savez(npz, **a)
    with np.load(bkg, allow_pickle=True) as z:
        b = {k: z[k] for k in z.files}
    b["meta"] = json.dumps({"npz_sha256": T.s5n_pseudo.sha256_path(npz)})
    np.savez(bkg, **b)
    with np.load(cv) as z:
        c = {k: z[k] for k in z.files}
    c["pass_reco"] = pr
    np.savez(cv, **c)
    st["sha"] = (T.s5n_pseudo.sha256_path(npz), T.s5n_pseudo.sha256_path(bkg))
    return st


def stability_rules(st, d) -> dict:
    """RS1's stability rules (the bound PILOT-FB check's) at the fixture's own inputs and test sizes."""
    return dict(rmp.STABILITY, truth="nominal", amplitude=0.0, ratio_sha256=T.s5n_pseudo.sha256_path(d / "ratio.json"),
                iters=2, threads=1, npz_sha256=st["sha"][0], bkg_sha256=st["sha"][1])


@contextlib.contextmanager
def stubs(staged, real=False):
    with T.standins(staged), contextlib.ExitStack() as x:
        if not real:
            x.enter_context(um.patch.object(P.G, "g3a", lambda *a, **k: {"pass": True}))
            x.enter_context(um.patch.object(P.G, "g3bc", lambda *a, **k: [{"pass": True}][0]))
            x.enter_context(um.patch.object(T.trm.Booster, "model_to_string", lambda self: "", create=True))
        yield


def call(staged, rules, argv, real=False):
    """(rc, stderr) of one T1 entry invocation, everything rebound restored after."""
    err = io.StringIO()
    with stubs(staged, real), um.patch.dict(rmp.STABILITY, rules), contextlib.redirect_stderr(err), \
            contextlib.redirect_stdout(io.StringIO()):
        try:
            rc = T1.main(argv, lightgbm_version=LGB)
        except SystemExit as exc:
            rc = exc.code
        except Exception:
            traceback.print_exc()
            rc = "raised"
    return rc, err.getvalue()


def t0row(install, argv, esig=False):
    return ["--install", install] + (["--signal-only"] if esig else []) + ["--"] + argv


def tree_sha(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*")):
        h.update(str(p.relative_to(root)).encode())
        if p.is_file():
            h.update(p.read_bytes())
    return h.hexdigest()


def product(out: Path):
    got = sorted(Path(out).rglob("*.npz"))
    if len(got) != 1:
        return None
    with np.load(got[0], allow_pickle=False) as z:
        meta = json.loads(str(z["meta"]))
    side = got[0].with_name(got[0].name[:-4] + ".pfb.json")
    return meta, (json.loads(side.read_text()) if side.exists() else None)


class Runs(unittest.TestCase):
    """One fixture: six preps, members.json, then the T1 rows; built once and shared by every Runs class."""
    REAL = False
    _shared: dict = {}

    @classmethod
    def setUpClass(cls):
        if not Runs._shared:
            Runs._build()
        for k, v in Runs._shared.items():
            setattr(cls, k, v)

    @classmethod
    def _build(cls):
        cls = Runs
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = d = Path(cls.tmp.name)
        cls.st = st = write_t1_fixture(d)
        cls.rules = stability_rules(st, d)
        cls.root = root = d / "t1"
        pu = d / "prep-unused"
        preps = {
            "S": t0row("R", T.stability_argv(st, d, "p_S", pu / "S", pair="-:-")),
            "S_again": t0row("B0", T.stability_argv(st, d, "p_S2", pu / "S2", pair="-:-")),
            "B_nominal": t0row("R", T.closure_argv(st, d, "p_B", pu / "B")),
            "E_sig": t0row("R", T.closure_argv(st, d, "p_E", pu / "E"), esig=True),
            "C3_s800000": t0row("R", T.c3_argv(st, "R", pu / "C3a")),
            "C3_s800001": t0row("R", T.c3_argv(st, "R", pu / "C3b", seed=800001)),
        }
        cls.prep_rc = {k: call(st, cls.rules, ["prep", "--root", str(root), "--key", k, "--"] + v, cls.REAL)
                       for k, v in preps.items()}
        runs = {  # task id: (prep key, T0 row)
            "S_base_R": ("S", t0row("R", T.stability_argv(st, d, "r_S", d / "runs/S_base", pair="-:-"))),
            "S_j1_R": ("S", t0row("R", T.stability_argv(st, d, "r_S", d / "runs/S_j1", pair="-:1"))),
            "S_j21_R": ("S", t0row("R", T.stability_argv(st, d, "r_S", d / "runs/S_j21", pair="-:21"))),
            "S_j51_B0": ("S_again", t0row("B0", T.stability_argv(st, d, "r_S", d / "runs/S_j51", pair="-:51"))),
            "B_R": ("B_nominal", t0row("R", T.closure_argv(st, d, "r_B", d / "runs/B_R"))),
            "B_B0": ("B_nominal", t0row("B0", T.closure_argv(st, d, "r_B0", d / "runs/B_B0"))),
            "Esig_R": ("E_sig", t0row("R", T.closure_argv(st, d, "r_E", d / "runs/Esig_R"), esig=True)),
            "Esig_B0": ("E_sig", t0row("B0", T.closure_argv(st, d, "r_E0", d / "runs/Esig_B0"), esig=True)),
            "C3_R": ("C3_s800000", t0row("R", T.c3_argv(st, "R", d / "runs/C3_R"))),
            "C3_B0": ("C3_s800001", t0row("B0", T.c3_argv(st, "B0", d / "runs/C3_B0", seed=800001))),
            "C3_wrong_member": ("C3_s800000", t0row("R", T.c3_argv(st, "R", d / "runs/C3_wrong", seed=800001))),
        }
        (d / "rows.json").write_text(json.dumps({k: v[0] for k, v in runs.items()}))
        cls.members_rc = call(st, cls.rules, ["members", "--root", str(root), "--rows", str(d / "rows.json")])
        cls.sets_before = tree_sha(root / "sets")
        cls.run_rc = {k: call(st, cls.rules, ["run", "--root", str(root), "--task-id", k, "--"] + v[1], cls.REAL)
                      for k, v in runs.items()}
        cls.sets_after = tree_sha(root / "sets")
        cls.out = {k: Path(v[1][v[1].index("--out") + 1]) for k, v in runs.items()}
        cls.doc = json.loads((root / "members.json").read_text()) if (root / "members.json").exists() else None
        Runs._shared = {k: getattr(cls, k) for k in ("tmp", "d", "st", "rules", "root", "prep_rc", "members_rc",
                                                    "sets_before", "run_rc", "sets_after", "out", "doc")}

    def one(self, key):
        got = product(self.out[key])
        self.assertIsNotNone(got, f"{key}: {self.run_rc[key]}")
        return got

    def index_sha(self, key):
        return T0E.sha256_path(self.root / "sets" / key / "INDEX.json")


ROWS = ("S_base_R", "S_j1_R", "S_j21_R", "S_j51_B0", "B_R", "B_B0", "Esig_R", "Esig_B0", "C3_R", "C3_B0")
CHAIN = {"S": "s5p_numerics", "B": "s5p_nullexp", "Esig": "s5p_nullexp", "C3": "s5n_pseudo"}


# --------------------------------------------------------------------------------- 1. edges act on every chain
class T1EdgesOnEveryChain(Runs):
    def test_every_prep_and_row_ran(self):
        self.assertEqual({k: v[0] for k, v in self.prep_rc.items()}, {k: 0 for k in self.prep_rc}, self.prep_rc)
        self.assertEqual(self.members_rc[0], 0, self.members_rc)
        self.assertEqual({k: self.run_rc[k][0] for k in ROWS}, {k: 0 for k in ROWS},
                         {k: self.run_rc[k][1][-1500:] for k in ROWS if self.run_rc[k][0] != 0})

    def test_each_chain_trains_every_role_on_its_members_forced_bounds(self):
        for k in ROWS:
            meta, side = self.one(k)
            key = json.loads((self.root / "members.json").read_text())["members"][meta["fs4"]["member"]]["keys"][0]
            f, pf = meta["fs4"], meta["pilot_fb"]
            self.assertEqual(f["chain"], CHAIN[k.split("_")[0]], k)
            self.assertEqual(pf["set"], "E1", k)
            self.assertEqual(pf["edges_index_sha256"], self.index_sha(key), k)
            self.assertEqual(f["edges_index_sha256"], self.index_sha(key), k)
            self.assertIsNotNone(side, f"{k}: no gate sidecar")
            index = json.loads((self.root / "sets" / key / "INDEX.json").read_text())
            want = M.LOOP_ROLES if k.startswith("Esig") else M.ROLES
            ident = side["gates"]["identity"]["roles"]
            self.assertEqual(set(ident), set(want), k)
            for r in want:
                self.assertTrue(ident[r]["pass"], f"{k} {r}: {ident[r]}")
                self.assertGreaterEqual(ident[r]["fits"], 1, f"{k} {r}")
                self.assertEqual(index["sets"]["E1"]["roles"][r]["sha256"],
                                 T0E.sha256_path(self.root / "sets" / key / index["sets"]["E1"]["roles"][r]["file"]))
            self.assertTrue(f["gates_t1"]["pass"], f"{k}: {f['gates_t1']}")
            self.assertTrue(side["gates"]["G3"]["pass"] and side["gates"]["G2"]["pass"], k)

    def test_the_product_block_is_t0s_plus_the_t1_keys(self):
        meta, _ = self.one("C3_R")
        f = meta["fs4"]
        self.assertEqual(f["schema"], T1.SCHEMA)
        self.assertEqual(f["t0_schema"], T0E.SCHEMA)
        for k in ("install", "install_calls", "refine_fits", "signal_only", "opened", "entry", "cell", "chain",
                  "task_id", "member", "edges", "edges_index_sha256", "gates_t1"):
            self.assertIn(k, f)
        self.assertEqual((f["cell"], f["task_id"], f["install"]), ("T1,R", "C3_R", "R"))
        self.assertEqual(set(f["code_sha256"]), {"fs4_t0_entry.py", "relocation.json", "ratio-relocation.json",
                                                  "fs4_t1_entry.py", "fs4_t1_members.py"})
        self.assertIn("pfb_s", meta)
        self.assertEqual(meta["pfb_s"]["set"], "E1")


# --------------------------------------------------------------------------------------------- 2. the member rule
class T2Members(Runs):
    def test_two_keys_with_one_digest_share_one_set_and_unequal_digests_get_two(self):
        self.assertIsNotNone(self.doc, self.members_rc)
        by_key = {k: m for m, e in self.doc["members"].items() for k in e["keys"]}
        self.assertEqual(by_key["S"], by_key["S_again"])
        self.assertEqual(self.doc["members"][by_key["S"]]["keys"], ["S", "S_again"])
        self.assertEqual(self.doc["members"][by_key["S"]]["edges"], "sets/S")
        self.assertEqual(len({by_key[k] for k in ("S", "B_nominal", "E_sig", "C3_s800000", "C3_s800001")}), 5)
        self.assertEqual(self.doc["rows"]["S_j51_B0"], by_key["S"])

    def test_a_jittered_row_reuses_its_bases_set_and_no_row_builds(self):
        self.assertEqual(self.sets_before, self.sets_after)
        shas = {self.one(k)[0]["pilot_fb"]["edges_index_sha256"] for k in ("S_base_R", "S_j1_R", "S_j21_R", "S_j51_B0")}
        self.assertEqual(shas, {self.index_sha("S")})
        self.assertEqual(self.one("S_j21_R")[0]["pilot_fb"]["jitter_seed"], 21)

    def test_a_row_whose_base_is_another_member_refuses(self):
        rc, err = self.run_rc["C3_wrong_member"]
        self.assertEqual(rc, 5, err[-1500:])
        self.assertIn("its base construction is member", err)
        self.assertIsNone(product(self.out["C3_wrong_member"]))

    def test_a_built_index_carries_its_member_and_e_sigs_has_no_ref(self):
        for k in ("S", "B_nominal", "E_sig", "C3_s800000"):
            index = json.loads((self.root / "sets" / k / "INDEX.json").read_text())
            rec = json.loads((self.root / "prep" / f"{k}.json").read_text())
            self.assertEqual(index["member"], rec["member"], k)
            self.assertEqual(M.member_digest({"sim": index["sim"], "obs": index["obs"]}), rec["member"], k)
            self.assertEqual(set(index["sets"]), {"E1"}, k)
        index = json.loads((self.root / "sets" / "E_sig" / "INDEX.json").read_text())
        self.assertEqual(set(index["sets"]["E1"]["roles"]), set(M.LOOP_ROLES))
        self.assertEqual(index["roles_not_fitted"], {"ref": M.ESIG_REF})
        rec = json.loads((self.root / "prep" / "E_sig.json").read_text())
        self.assertEqual(rec["roles"]["ref"], M.ESIG_REF)
        self.assertEqual(rec["sim"]["ref"], hashlib.sha256(b"").hexdigest())


# ------------------------------------------------------------------------------------------------- 4. (T1, B0)
class T4B0(Runs):
    def test_b0s_refinement_parameters_and_the_fixed_edges_on_every_fit(self):
        for k, want in (("B_B0", B0), ("B_R", R), ("C3_B0", B0), ("C3_R", R)):
            meta, side = self.one(k)
            fits = meta["fs4"]["refine_fits"]
            self.assertTrue(fits, k)
            for p in fits:
                self.assertEqual({q: p[q] for q in want}, want, k)
                self.assertTrue(p["forcedbins_filename"].endswith("E1_ref.json"), k)
            self.assertEqual(meta["fs4"]["cell"], f"T1,{k.split('_')[1]}")
            self.assertTrue(side["gates"]["identity"]["roles"]["ref"]["pass"], k)

    def test_e_sig_is_signal_only_in_both_cells(self):
        for k in ("Esig_R", "Esig_B0"):
            meta, _ = self.one(k)
            self.assertTrue(meta["fs4"]["signal_only"])
            self.assertEqual(meta["experiment"]["pseudo_background_events"], 0.0)
            self.assertIs(meta["refinement"]["ran"], False)


# ------------------------------------------------------------------------------------------------ erratum E1
ESIG = {"esig": True, "cell": "T1,R", "chain": "s5p_nullexp"}
NOT_ESIG = {"esig": False, "cell": "T1,R", "chain": "s5p_nullexp"}
OK_META = {"fs4": {"signal_only": True}, "experiment": {"pseudo_background_events": 0.0},
           "refinement": {"ran": False, "n_template_rows": 0}}


class TErratumE1(Runs):
    def test_an_e_sig_row_passes_with_ref_not_fitted(self):
        for k in ("Esig_R", "Esig_B0"):
            g = self.one(k)[0]["fs4"]["gates_t1"]
            self.assertEqual(g["missing_roles"], ["ref"], k)
            self.assertTrue(g["erratum_e1"]["accepted"], g)
            self.assertTrue(g["pass"], g)
        for k in ("B_R", "C3_R", "S_j1_R"):
            g = self.one(k)[0]["fs4"]["gates_t1"]
            self.assertEqual((g["missing_roles"], g["erratum_e1"]), ([], None), k)

    def test_the_z_witness_sees_the_three_loop_roles_on_e_sig(self):
        # fb_pilot_s.z_witness reads fb_pilot_edges.ROLES at write time; the layer holds it at the loop roles on E_sig
        for k in ("Esig_R", "Esig_B0"):
            meta = self.one(k)[0]
            z = meta["pfb_s"]["z"]
            self.assertEqual(z["missing_roles"], [], k)
            self.assertEqual({f["role"] for f in z["fits"]}, set(M.LOOP_ROLES), k)
            self.assertTrue(z["pass"], f"{k}: {z}")
            self.assertTrue(meta["fs4"]["gates_t1"]["bound"]["z"], k)
        z = self.one("B_R")[0]["pfb_s"]["z"]
        self.assertEqual(({f["role"] for f in z["fits"]}, z["pass"]), (set(M.ROLES), True), "a closure fits all four")

    def test_a_row_that_is_not_e_sig_missing_ref_fails(self):
        self.assertTrue(T1.esig_problems(NOT_ESIG, ["ref"], OK_META))
        self.assertFalse(T1.gates_t1(NOT_ESIG, set(M.LOOP_ROLES), {**OK_META, "pilot_fb": {"gates_pass": {
            "J": True, "G2": True, "G3": True, "identity": True}}, "pfb_s": {"z": {"pass": True}}})["pass"])
        with self.assertRaisesRegex(T1.Refusal, "only E_sig's may lack ref"):
            T1.check_set(NOT_ESIG, self.root / "sets" / "E_sig", {"reused_from": None}, "x")
        with self.assertRaisesRegex(T1.Refusal, "erratum E1 gives the three loop roles"):
            T1.check_set(ESIG, self.root / "sets" / "B_nominal", {"reused_from": None}, "x")

    def test_an_e_sig_row_missing_another_role_fails(self):
        self.assertFalse(T1.esig_problems(ESIG, ["ref"], OK_META))
        self.assertTrue(T1.esig_problems(ESIG, ["clf1", "ref"], OK_META))
        self.assertTrue(T1.esig_problems(ESIG, ["clf1"], OK_META))

    def test_a_failed_signal_only_witness_is_refused(self):
        for bad in ({"experiment": {"pseudo_background_events": 3.0}}, {"refinement": {"ran": True, "n_template_rows": 0}},
                    {"refinement": {"ran": False, "n_template_rows": 7}}, {"fs4": {"signal_only": False}}):
            self.assertTrue(T1.esig_problems(ESIG, ["ref"], {**OK_META, **bad}), bad)


# --------------------------------------------------------------------------------------------- the pair widening
class TPairs(unittest.TestCase):
    def setUp(self):
        self.calls = []

        def cn0(ns, s):
            self.calls.append((ns.pairs, s))
            return None if getattr(ns, "ok", True) else "bound rule"
        self.check = T1.widened_check(cn0)

    def ns(self, pairs, ok=True):
        return type("NS", (), {"pairs": pairs, "ok": ok, "__init__": lambda s: None})()

    def test_e1_takes_the_base_and_jitters_1_to_51_one_per_invocation(self):
        import argparse
        for p in ["-:-"] + [f"-:{j}" for j in (1, 20, 21, 37, 51)]:
            self.assertIsNone(self.check(argparse.Namespace(pairs=p, ok=True), "E1"), p)
        for p in ("-:52", "-:0", "1:-", "1:21", "-:1,-:2", "-:-,-:21"):
            self.assertIsNotNone(self.check(argparse.Namespace(pairs=p, ok=True), "E1"), p)

    def test_every_other_rule_is_the_bound_checks_on_a_base_copy(self):
        import argparse
        self.assertEqual(self.check(argparse.Namespace(pairs="-:21", ok=False), "E1"), "bound rule")
        self.assertEqual(self.calls[-1], ("-:-", "E1"))
        self.check(argparse.Namespace(pairs="-:21", ok=True), "E2")
        self.assertEqual(self.calls[-1], ("-:21", "E2"))

    def test_jitters_21_to_51_are_the_same_definition_as_1_to_20(self):
        """The widening touches only the pair list: the S row's argv differs from j1's in its pair alone, and the
        bound jitter (s5p_numerics.jittered, edge_safe) is called with the row's own j."""
        st, d = {"npz": "a", "bkg": "b", "sha": ("x", "y"), "bank": "c", "detector_dir": "e"}, Path("/r")
        a1 = T.stability_argv(st, d, "t", d / "o", pair="-:1")
        for j in (21, 51):
            aj = T.stability_argv(st, d, "t", d / "o", pair=f"-:{j}")
            self.assertEqual([i for i, (x, y) in enumerate(zip(a1, aj)) if x != y], [a1.index("--pairs=-:1")])
        self.assertEqual(P.PAIRS["E1"], ["-:-"] + [f"-:{s}" for s in range(1, 21)])  # the bound list, unchanged
        self.assertEqual(T1.S_PAIRS[:21], P.PAIRS["E1"])


class TJitterSeen(Runs):
    def test_the_bound_jitter_ran_with_seeds_1_21_and_51(self):
        for k, j in (("S_j1_R", 1), ("S_j21_R", 21), ("S_j51_B0", 51)):
            meta, side = self.one(k)
            self.assertEqual((meta["jitter_seed"], meta["jitter_mode"], meta["coords"]), (j, "edge_safe", "float64"), k)
            self.assertEqual((meta["pilot_fb"]["jitter_seed"], meta["pfb_s"]["jitter_seed"]), (j, j), k)
            self.assertTrue(side["gates"]["J"]["pass"], f"{k}: {side['gates']['J']}")


# ------------------------------------------------------------------------------------------------- refusals
class TRefusals(Runs):
    def run_row(self, task, argv, root=None):
        return call(self.st, self.rules, ["run", "--root", str(root or self.root), "--task-id", task, "--"] + argv)

    def test_an_unlisted_row_and_a_missing_members_file_refuse(self):
        argv = t0row("R", T.c3_argv(self.st, "R", self.d / "runs/x1"))
        rc, err = self.run_row("nope", argv)
        self.assertEqual(rc, 5, err)
        self.assertIn("is not in", err)
        rc, err = self.run_row("C3_R", argv, root=self.d / "empty")
        self.assertEqual(rc, 5, err)

    def test_a_changed_set_refuses_before_any_fit(self):
        root = self.d / "t1-copy"
        import shutil
        shutil.copytree(self.root, root)
        p = root / "sets" / "C3_s800000" / "INDEX.json"
        p.write_bytes(p.read_bytes() + b" ")
        rc, err = self.run_row("C3_R", t0row("R", T.c3_argv(self.st, "R", self.d / "runs/x2")), root=root)
        self.assertEqual(rc, 5, err)
        self.assertIn("INDEX is not at", err)
        self.assertIsNone(product(self.d / "runs/x2"))

    def test_a_members_file_pointing_a_member_at_another_members_set_refuses(self):
        root = self.d / "t1-forged"
        import shutil
        shutil.copytree(self.root, root)
        doc = json.loads((root / "members.json").read_text())
        m = doc["rows"]["C3_R"]
        other = next(e for e in doc["members"].values() if e["keys"] == ["C3_s800001"])
        doc["members"][m].update(edges=other["edges"], index_sha256=other["index_sha256"])
        (root / "members.json").write_text(json.dumps(doc))
        rc, err = self.run_row("C3_R", t0row("R", T.c3_argv(self.st, "R", self.d / "runs/x4")), root=root)
        self.assertEqual(rc, 5, err)
        self.assertIn("does not carry its member", err)
        self.assertIsNone(product(self.d / "runs/x4"))

    def test_a_closure_or_c3_row_of_more_than_one_experiment_refuses(self):
        argv = t0row("R", T.c3_argv(self.st, "R", self.d / "runs/x3"))
        argv[argv.index("--pseudo-seeds") + 1] = "800000:800001"
        rc, err = self.run_row("C3_R", argv)
        self.assertEqual(rc, 2, err)
        self.assertIn("one pseudo-experiment", err)

    def test_prep_refuses_an_existing_key_and_reuse_off_the_s_chain(self):
        argv = t0row("R", T.c3_argv(self.st, "R", self.d / "prep-unused/x"))
        rc, err = call(self.st, self.rules, ["prep", "--root", str(self.root), "--key", "C3_s800000", "--"] + argv)
        self.assertEqual(rc, 5, err)
        self.assertIn("exists", err)
        rc, err = call(self.st, self.rules, ["prep", "--root", str(self.root), "--key", "new", "--reuse-step3", "--"] + argv)
        self.assertEqual(rc, 5, err)
        self.assertIn("only the S member", err)

    def test_another_lightgbm_refuses(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            rc = T1.main(["run", "--root", str(self.root), "--task-id", "C3_R", "--"] + t0row("R", ["x"]),
                         lightgbm_version="4.5.0")
        self.assertEqual(rc, 5)
        self.assertIn("O3", err.getvalue())


# ----------------------------------------------------------------------------------- the S member's step (iii) set
class TReuse(Runs):
    def reuse(self, key, index_sha=None, inputs=None):
        """Prep the S member with --reuse-step3 against a stand-in for step (iii)'s set: a copy of this run's S set,
        with step (iii)'s INDEX fields (no "member"; the given inputs) at its own pin."""
        src = self.d / f"iii-{key}"
        import shutil
        shutil.copytree(self.root / "sets" / "S", src)
        index = json.loads((src / "INDEX.json").read_text())
        for k in ("member", "sim", "obs"):
            index.pop(k)
        index["inputs"] = inputs or {"npz_sha256": self.st["sha"][0], "bkg_sha256": self.st["sha"][1],
                                     "pseudo_seed": T.esp.STABILITY_PSEUDO_SEED, "truth": "nominal"}
        (src / "INDEX.json").write_text(json.dumps(index))
        sha = index_sha or T0E.sha256_path(src / "INDEX.json")
        argv = t0row("R", T.stability_argv(self.st, self.d, f"u_{key}", self.d / f"prep-unused/{key}", pair="-:-"))
        with um.patch.object(M, "S_REUSE_DIR", str(src)), um.patch.object(M, "S_REUSE_INDEX_SHA256", sha), \
                um.patch.object(M.reuse_problems, "__defaults__", (sha,)):
            rc = call(self.st, self.rules, ["prep", "--root", str(self.root), "--key", key, "--reuse-step3", "--"] + argv)
        return rc, src

    def test_the_s_member_reuses_step_iiis_set_in_place_when_it_matches(self):
        (rc, err), src = self.reuse("S_iii")
        self.assertEqual(rc, 0, err[-1500:])
        rec = json.loads((self.root / "prep" / "S_iii.json").read_text())
        self.assertEqual((rec["edges"], rec["reused_from"], rec["reuse_refused"]), (str(src), str(src), []))
        self.assertFalse((self.root / "sets" / "S_iii").exists())
        self.assertEqual(rec["index_sha256"], T0E.sha256_path(src / "INDEX.json"))
        self.assertEqual(rec["roles"], {r: "reused" for r in M.ROLES})

    def test_a_step_iii_set_at_another_sha_or_input_is_rebuilt_here(self):
        for key, kw, why in (("S_pin", {"index_sha": "0" * 64}, "is not at"),
                             ("S_inp", {"inputs": {"npz_sha256": "0" * 64}}, "inputs")):
            (rc, err), src = self.reuse(key, **kw)
            self.assertEqual(rc, 0, err[-1500:])
            rec = json.loads((self.root / "prep" / f"{key}.json").read_text())
            self.assertEqual((rec["edges"], rec["reused_from"]), (f"sets/{key}", None), key)
            self.assertTrue(any(why in b for b in rec["reuse_refused"]), rec["reuse_refused"])
            self.assertTrue((self.root / "sets" / key / "INDEX.json").exists())


# ----------------------------------------------------------------------------------------------- 7. the paths
class TReadBack(Runs):
    """What the T1 manifest and readout ask of one row, asked of products the entry itself wrote. Their own tests write
    their products by hand, so a field the entry changed (the T0 fix's third opened root) did not reach them."""

    def rows(self):
        self.assertIsNotNone(self.doc)
        for k in ROWS:
            family = {"S": "S", "B": "B", "Esig": "E", "C3": "C3"}[k.split("_")[0]]
            path = next(iter(sorted(self.out[k].rglob("*.npz"))))
            prod = MF.read_product(str(path))
            name = MF.expected_name(family, prod["meta"]) or {"B": "nominal", "E": "E_sig"}[family]
            member = prod["meta"]["fs4"]["member"]
            e = self.doc["members"][member]
            line = {"task_id": k, "member": member, "edges": e["edges"], "edges_dir": TM.edges_dir(self.root, e["edges"])}
            r = TM.make_row("T1R" if k.endswith("_R") else "T1B0", family, name, {"B": "E_bkg", "E": "E_sig"}.get(family, ""),
                            prod, "new", line, e["index_sha256"], k)
            yield k, r, e["index_sha256"]

    def test_the_manifest_takes_the_entrys_members_file_and_each_row_has_its_members_inputs(self):
        esig = frozenset(r["member"] for _, r, _ in self.rows() if r["role"] == "E_sig")
        _, _, refusals, inputs = TM.read_members(self.root / "members.json", self.root, "0" * 64, esig)
        self.assertEqual(refusals, [])
        for k, r, _ in self.rows():
            idx = inputs[r["member"]]
            self.assertEqual((idx["npz_sha256"], idx["bkg_sha256"], idx["pseudo_seed"]),
                             (r["inputs"]["input_npz_sha256"], r["inputs"]["bkg_dump_sha256"], r["pseudo_seed"]), k)

    def test_the_readouts_checks_of_one_row_pass_on_every_row_the_entry_wrote(self):
        repo = ND.parent
        code, o3 = TR.bound_code(repo), TR.o3_record(repo)
        opened = 0
        for k, r, index_sha in self.rows():
            u = TR.units({"rows": [r]})[0]
            opened += len(u["fs4"]["opened"])
            staged = {"roots": T0E.opened_roots(self.st), "digest": {p: "a" * 64 for p in u["fs4"]["opened"]}, "unpinned": []}
            with self.subTest(row=k):
                self.assertEqual(TR.fixed_edge_problems(r, index_sha, code, o3), [])
                self.assertEqual(RO.identity_problems(u), [])
                self.assertEqual(RO.opened_problems(u, staged), [])
                if r["role"] == "E_sig":
                    self.assertEqual(RO.esig_problems(u), [])
        self.assertGreater(opened, 0)


class T7Paths(unittest.TestCase):
    def test_no_t1_file_names_an_original(self):
        files = [ND / "fs4_t1_entry.py", ND / "fs4_t1_members.py", ND / "fs4_t1_prep_probe.py",
                 ND / "sbatch_fs4_t1_prep_probe.sh"]
        bad = [(f.name, s) for f in files for s in T.forbidden_strings() if s in f.read_text()]
        self.assertEqual(bad, [])


# ------------------------------------------------------------------------------------------ real LightGBM (G3)
try:
    import lightgbm  # noqa: F401
    HAVE_LGB = lightgbm.__version__ == LGB
except ImportError:
    HAVE_LGB = False


@unittest.skipUnless(HAVE_LGB, f"LightGBM {LGB} is not importable")
class RealLightGBM(unittest.TestCase):
    """A closure and a C3 row, each trained by LightGBM's own estimators with the member's forced bounds; PILOT-FB's
    G3 (a)-(c) and identity read them for real (spec §7 test 1)."""

    @classmethod
    def setUpClass(cls):
        import lightgbm
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = d = Path(cls.tmp.name)
        cls.st = st = write_t1_fixture(d)
        cls.rules = stability_rules(st, d)
        root, pu = d / "t1", d / "prep-unused"
        rows = {"B": ("B", t0row("R", T.closure_argv(st, d, "p_B", pu / "B")), t0row("R", T.closure_argv(st, d, "r_B", d / "runs/B"))),
                "C3": ("C3", t0row("R", T.c3_argv(st, "R", pu / "C3")), t0row("R", T.c3_argv(st, "R", d / "runs/C3")))}
        u2d = type("U2D", (), {"_make_bkg_classifier": staticmethod(
            lambda est, params, dev: lightgbm.LGBMClassifier(**{**T.s5n_pseudo.DRIVER_CLASSIFIER_DEFAULTS, **params,
                                                                 "verbose": -1})),
            "refine_stay_positive": staticmethod(T.refine_stay_positive)})

        def ests(kind, nvars, seed=None):
            p = {"n_estimators": 5, "num_leaves": 8, "verbose": -1, "random_state": seed}
            return lightgbm.LGBMClassifier(**p), lightgbm.LGBMClassifier(**p), lightgbm.LGBMRegressor(**p)  # clf1, clf2, reg

        cls.rc = {}
        with um.patch.object(T, "U2D", u2d), um.patch.object(T.trm, "standin_estimators", ests):
            for k, (key, p, r) in rows.items():
                cls.rc[f"prep {k}"] = call(st, cls.rules, ["prep", "--root", str(root), "--key", key, "--"] + p, real=True)
            (d / "rows.json").write_text(json.dumps({k: v[0] for k, v in rows.items()}))
            cls.rc["members"] = call(st, cls.rules, ["members", "--root", str(root), "--rows", str(d / "rows.json")])
            for k, (key, p, r) in rows.items():
                cls.rc[k] = call(st, cls.rules, ["run", "--root", str(root), "--task-id", k, "--"] + r, real=True)
        cls.out = {"B": d / "runs/B", "C3": d / "runs/C3"}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_g3_and_identity_hold_on_every_fit_of_a_closure_and_a_c3_row(self):
        self.assertEqual({k: v[0] for k, v in self.rc.items()}, {k: 0 for k in self.rc},
                         {k: v[1][-1500:] for k, v in self.rc.items() if v[0] != 0})
        for k in ("B", "C3"):
            meta, side = product(self.out[k])
            g = side["gates"]
            self.assertTrue(g["G3"]["pass"], f"{k}: {g['G3']}")
            self.assertTrue(g["identity"]["pass"], k)
            self.assertEqual(set(g["G3"]["roles"]), set(M.ROLES), k)
            for r, v in g["G3"]["roles"].items():
                self.assertTrue(v["g3a"]["pass"] and v["g3bc"], f"{k} {r}")
            self.assertTrue(meta["fs4"]["gates_t1"]["pass"], k)


def tearDownModule():
    if Runs._shared:
        Runs._shared["tmp"].cleanup()


if __name__ == "__main__":
    unittest.main()
