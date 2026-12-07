#!/usr/bin/env python3
"""Tests of A1's a1_toys.py, part 1: the ledger, the truth dispatch, the toy item, the U·T STOP and C-NODRAW (local,
synthetic; 0 node-h). The module under test is A1_TOYS_PATH (default beside this file), so mutants can run against a
copy.
- The toy item runs on LL5D's own test world (nd-unfolding/tests/test_ll5d_b.World) with its fake_unfold. For a replay
  truth it must equal ll5d_b.run_item's toy product bit for bit, arrays and meta: the local analogue of C-REPLAY.
- The dispatch runs the real bound ratios (fdbias_core.open_bound at HEAD) on a synthetic of_inputs with the real fine
  grid, so the tree must be clean and this file tracked.
Run: python3 -I -B test_a1_toys.py
"""
import hashlib
import importlib.util
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
MOD = Path(os.environ.get("A1_TOYS_PATH", HERE / "a1_toys.py"))
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
sys.path.insert(1, str(REPO / "nd-unfolding"))
sys.path.insert(1, str(REPO / "nd-unfolding" / "tests"))
spec = importlib.util.spec_from_file_location("a1_toys_under_test", MOD)
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

import fd_1b_mc as mc  # noqa: E402
import ll5d  # noqa: E402
import ll5d_b as b  # noqa: E402
from test_ll5d import digest  # noqa: E402
from test_ll5d_b import World, fake_unfold, same, G  # noqa: E402

def must_refuse(tc, regex, fn, *args, **kw):
    """A target refusal case. Any other exception, or no refusal at all, is a test FAILURE and never an ERROR, so a
    mutant that breaks the guard is killed by a FAIL (the director 2026-12-07: an ERROR never counts)."""
    try:
        fn(*args, **kw)
    except A.Refusal as e:
        tc.assertRegex(str(e), regex)
        return e
    except Exception as e:  # noqa: BLE001 -- converted to a FAIL on purpose
        tc.fail(f"expected Refusal /{regex}/, got {type(e).__name__}: {e}")
    tc.fail(f"expected Refusal /{regex}/, got none")


def no_raise(tc, fn, *args, **kw):
    """A target case that must return: any exception (a Refusal included) is a test FAILURE, never an ERROR."""
    try:
        return fn(*args, **kw)
    except Exception as e:  # noqa: BLE001 -- converted to a FAIL on purpose
        tc.fail(f"expected a return, got {type(e).__name__}: {e}")


ORDER = ("nominal", "A7_mnvtune", "W2", "A7_genie_mec", "A7_genie_cv", "W1", "W3", "A7_nuwro", "closure_nuwro",
         "stage0c_gibuu", "A7_gibuu")


class Ledger(unittest.TestCase):
    def test_order_is_s2s_listing(self):
        self.assertEqual(A.TRUTHS, ORDER)
        self.assertEqual([A.k_of(t) for t in ORDER], list(range(1, 12)))

    def test_formula(self):
        self.assertEqual(A.seed("nominal", 0, 300), 4_801_000)
        self.assertEqual(A.seed("W1", 7, 300), 4_806_007)
        self.assertEqual(A.seed("A7_gibuu", 999, 1000), 4_811_999)

    def test_bounds(self):
        for t, n in ((300, 300), (-1, 300), (0, 0), (0, 1001), (1.0, 300)):
            with self.assertRaises(A.Refusal, msg=(t, n)):
                A.seed("W1", t, n)
        with self.assertRaises(A.Refusal):
            A.k_of("g18")

    def test_check_passes_at_300_and_1000(self):
        self.assertEqual(A.ledger_check(A.ledger(300))["rows"], 3300)
        self.assertEqual(A.ledger_check(A.ledger(1000))["max"], 4_811_999)

    def test_ledger_takes_a_retained_subset(self):
        """ruling B (2026-12-07): the truth count is a parameter. A retained subset keeps each truth's §2 k and seeds,
        and an exited truth's block is simply unused (rev 2 §9; (b1) §4 item 5)."""
        sub = ("nominal", "W2", "closure_nuwro", "A7_gibuu")
        rows = A.ledger(5, truths=sub)
        self.assertEqual([r[0] for r in rows[::5]], list(sub))
        self.assertEqual({r[0]: r[1] for r in rows}, {tr: A.TRUTHS.index(tr) + 1 for tr in sub})
        self.assertEqual({r[3] for r in rows}, {r[3] for r in A.ledger(5) if r[0] in sub})
        self.assertEqual(A.ledger_check(rows)["rows"], 20)

    def test_check_bounds_t(self):
        """read a1-1: ("W1", 6, 1000, 4,807,000) is W3's t = 0 seed and passed the formula check"""
        for row in (("W1", 6, 1000, 4_807_000), ("W1", 6, -1, 4_805_999), ("W1", 6, 1.0, 4_806_001)):
            with self.assertRaisesRegex(A.Refusal, "formula", msg=row):
                A.ledger_check([row])

    def test_check_refuses_a_row_off_formula_and_a_duplicate(self):
        rows = A.ledger(3)
        with self.assertRaisesRegex(A.Refusal, "formula"):
            A.ledger_check(rows + [("W1", 6, 0, 4_806_001)])
        with self.assertRaisesRegex(A.Refusal, "used twice"):
            A.ledger_check(rows + [rows[0]])

    def test_check_refuses_another_range_and_extra_seeds(self):
        with mock.patch.object(A, "OTHER_RANGES", A.OTHER_RANGES + (("test", 4_806_001, 4_806_001),)):
            with self.assertRaisesRegex(A.Refusal, "lies in test"):
                A.ledger_check(A.ledger(3))
        with self.assertRaisesRegex(A.Refusal, "occupied"):
            A.ledger_check(A.ledger(3), extra_occupied=[4_808_002])

    def test_other_ranges_are_s9s(self):
        self.assertEqual({n: (lo, hi) for n, lo, hi in A.OTHER_RANGES}["pilot"], (4_812_000, 4_812_099))
        self.assertEqual({n: (lo, hi) for n, lo, hi in A.OTHER_RANGES}["A0-N paired draw"], (4_814_000, 4_814_099))

    def test_every_other_range_is_s9s(self):
        """read a1-2 8b; the director, 2026-12-07: OTHER_RANGES equals rev 2 §9's ranges as read from the bound file
        at its pinned sha (A.BOUND), not from a second transcription. Every closed range in §9 that is not inside
        another (LL5D's three, the pilot, A2, A0-N's paired draw, the V3 reserve), plus V3-CAL from its stated start,
        which A1 closes just below the V3 reserve."""
        rel = A.FDBIAS_DIR + "/AMENDMENT-A-DRAFT-20261202.md"
        raw = (A.repo_root() / rel).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), A.BOUND[rel])
        text = raw.decode()
        s9 = text[text.index("\n## 9. Seeds (bound now)"):text.index("\n## 10. ")]
        num = lambda s: int(s.replace(",", ""))
        closed = {(num(a), num(b)) for a, b in re.findall(r"(\d,\d{3},\d{3})–(\d,\d{3},\d{3})", s9)}
        outer = {r for r in closed if not any(o != r and o[0] <= r[0] and r[1] <= o[1] for o in closed)}
        v3cal = re.findall(r"\| V3-CAL stream seeds \| (\d,\d{3},\d{3}) \+ i,", s9)
        reserve = re.findall(r"\*\*Reserved now for V3:\*\* (\d,\d{3},\d{3})–", s9)
        self.assertEqual((len(v3cal), len(reserve), len(outer)), (1, 1, 7))
        want = outer | {(num(v3cal[0]), num(reserve[0]) - 1)}
        self.assertEqual({(lo, hi) for _, lo, hi in A.OTHER_RANGES}, want)
        self.assertEqual(len(A.OTHER_RANGES), len(want))


class Routes(unittest.TestCase):
    """read a1-2 8e: the route of every build truth, from A0-L v1's verdicts (record b5d82620, which the director ruled
    stand): NATIVE, ADAPTER-I, ADAPTER-II, and closure_nuwro by adapter III (package v2.3)."""

    def test_every_truth_has_its_route(self):
        want = {"nominal": None, "W2": None, "W3": None, "W1": "I", "stage0c_gibuu": "I", "A7_mnvtune": "II",
                "A7_genie_mec": "II", "A7_genie_cv": "II", "A7_nuwro": "II", "A7_gibuu": "II", "closure_nuwro": "III"}
        self.assertEqual(set(want), set(A.TRUTHS))
        self.assertEqual({t: A.ADAPTER_OF.get(t) for t in A.TRUTHS}, want)
        self.assertEqual(set(A.NATIVE), {t for t, v in want.items() if v is None})
        self.assertEqual(set(A.FINE), {"A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu"})
        self.assertFalse(hasattr(A, "FAMILY"))                  # read a1-2 8d: the unused table is removed


class RStageGuards(unittest.TestCase):
    """read a1-2 8g, 8h: each r-stage guard alone, and r_for's finiteness."""

    def test_fd_1b_c2_alone_refuses(self):
        import types
        with mock.patch.dict(sys.modules, {"fd_1b_c2": types.ModuleType("fd_1b_c2")}):
            sys.modules.pop("ll5d", None)
            must_refuse(self, "must not import LL5D", A.r_stage, "W1", Path("x.npz"), "ab" * 32, Path("."))

    def test_unprepared_refuses(self):
        with mock.patch.dict(sys.modules), mock.patch.object(A, "_PREPARED_R", []):
            sys.modules.pop("ll5d", None)
            sys.modules.pop("fd_1b_c2", None)
            must_refuse(self, r"run prepare_r\(\) first", A.r_stage, "W1", Path("x.npz"), "ab" * 32, Path("."))

    def test_r_for_refuses_a_nonfinite_r(self):
        class S:
            def truth_weight(self, t, inputs):
                return np.r_[np.ones(4), np.nan]
        must_refuse(self, "not finite", A.r_for, S(), "W1", {"MCgen": np.zeros((5, 5))})


DISPATCH_SCRIPT = r"""
import importlib.util, json, sys
import numpy as np
spec = importlib.util.spec_from_file_location("a1", sys.argv[1]); A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)
sys.path.insert(0, sys.argv[2])
import s5p_stage1_inspect as s5p
rng = np.random.default_rng(1206)
rows = 40000
edges = [np.asarray(s5p.FINE[ax], float) for ax in s5p.AXES]
gen = np.empty((rows, 5), np.float32)
for k, e in enumerate(edges):
    gen[:, k] = rng.uniform(e[0], min(e[-1], e[-2] + (e[-2] - e[-3])), rows).astype(np.float32)
shape = tuple(len(e) - 1 for e in edges)
inputs = {"MCgen": gen, "MCreco": gen + rng.normal(0, 0.05, gen.shape).astype(np.float32),
          "pass_reco": rng.random(rows) > 0.2, "pass_truth": rng.random(rows) > 0.05,
          "w_truth": rng.uniform(0.5, 1.5, rows).astype(np.float32), "w_reco": rng.uniform(0.5, 1.5, rows).astype(np.float32),
          "edges": edges, "denom_nd": np.full(shape, 7.0), "flux": np.full(shape[0], 1e-8)}
A.prepare_r()
out = {"routes": {t: [m.NAME for m in A.adapters_for(t)] for t in ("nominal", "W1", "A7_gibuu", "closure_nuwro")}}
for t in ("nominal", "W1", "W2", "W3", "stage0c_gibuu", "A7_mnvtune"):
    try:
        with A.truth_session(t) as (sess, bound):
            r = A.r_for(sess, t, inputs)
        out[t] = {"shape": list(r.shape), "all_ones": bool(np.all(r == 1.0)), "finite": bool(np.all(np.isfinite(r))),
                  "commit": bound.commit,
                  "canonical": __import__("hashlib").sha256(np.ascontiguousarray(r, dtype="<f8").tobytes()).hexdigest()}
    except Exception as e:
        out[t] = {"error": "%s: %s" % (type(e).__name__, e)}
fine = {}
for t in A.FINE:
    try:
        with A.truth_session(t):
            fine[t] = "opened"
    except Exception as e:                      # any refusal class is recorded; the test checks A1's own message
        fine[t] = "refused: %s: %s" % (type(e).__name__, e)
out["fine"] = fine
try:
    A.prepare_r()
    out["prepare_twice"] = "ran"
except Exception as e:
    out["prepare_twice"] = "refused: %s: %s" % (type(e).__name__, e)
import hashlib, pathlib
rdir = pathlib.Path(sys.argv[3])
arrs = {k: inputs[k] for k in ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "denom_nd", "flux")}
arrs.update(measured=inputs["MCreco"][:1000], measured_weights=np.ones(1000), data_pot=np.float64(1e20),
            n_nucleons=np.float64(3e30), nedges=np.int64(len(edges)))
for i, e in enumerate(edges):
    arrs["edges_%d" % i] = e
npz = rdir / "inputs.npz"
np.savez(npz, **arrs)
pin = hashlib.sha256(npz.read_bytes()).hexdigest()
out["npz"], out["pin"] = str(npz), pin
def attempt(fn):
    try:
        return "ran", fn()
    except Exception as e:
        return "refused: %s: %s" % (type(e).__name__, e), None
out["bad_pin"] = attempt(lambda: A.r_stage("W3", npz, "0" * 64, rdir))[0]
status, rec = attempt(lambda: A.r_stage("W1", npz, pin, rdir))
out["r_status"], out["r_record"] = status, rec
out["r_overwrite"] = attempt(lambda: A.r_stage("W1", npz, pin, rdir))[0]
out["cov2d_modules_at_exit"] = sorted(n for n, m in sys.modules.items()
                                      if "2d-unfolding/cov2d/" in (getattr(m, "__file__", None) or ""))
out["ll5d_loaded"] = "ll5d" in sys.modules or "fd_1b_c2" in sys.modules
print(json.dumps(out))
"""


class Dispatch(unittest.TestCase):
    """Run in a fresh interpreter that imports only a1_toys: the bound core's C-CLEAN covers every loaded module's
    directory, and LL5D's test fixtures load a denylisted module (2d-unfolding/cov2d/cov2d.py), which the core refuses."""

    @classmethod
    def setUpClass(cls):
        import tempfile
        cls.td = tempfile.TemporaryDirectory()
        cls.rdir = Path(cls.td.name)
        p = subprocess.run([sys.executable, "-I", "-B", "-c", DISPATCH_SCRIPT, str(MOD), str(REPO / "nd-unfolding"),
                            str(cls.rdir)], capture_output=True, text=True, timeout=600, cwd=str(HERE))
        if p.returncode != 0:
            raise AssertionError(p.stderr[-3000:])
        import json
        cls.out = json.loads(p.stdout.strip().splitlines()[-1])

    def test_adapter_routes(self):
        self.assertEqual(self.out["routes"], {"nominal": [], "W1": ["I"], "A7_gibuu": ["II"], "closure_nuwro": ["III"]})

    def test_local_truths_give_a_finite_r(self):
        head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        for t in ("nominal", "W1", "W2", "W3", "stage0c_gibuu", "A7_mnvtune"):
            rec = self.out[t]
            self.assertNotIn("error", rec, (t, rec))
            self.assertEqual((rec["shape"], rec["finite"], rec["commit"]), ([40000], True, head), t)
            # nominal is r = 1 by definition; A7_mnvtune is the tune's own null (null-mnvtune_v1-J.json: numerator and
            # denominator are the same file and every rho is 1.0), so its r is 1 too
            self.assertEqual(rec["all_ones"], t in ("nominal", "A7_mnvtune"), t)

    def test_same_law_pair_has_equal_applied_vectors(self):
        """(b1) §1/§3's premise, on synthetic inputs through the bound dispatch: nominal and A7_mnvtune apply the
        identical vector (equal canonical sha256); W1 does not."""
        self.assertEqual(self.out["nominal"]["canonical"], self.out["A7_mnvtune"]["canonical"])
        self.assertNotEqual(self.out["nominal"]["canonical"], self.out["W1"]["canonical"])

    def world(self):
        with np.load(self.out["npz"], allow_pickle=False) as z:
            return {"npz_sha": self.out["pin"], "inputs": {"MCgen": np.array(z["MCgen"]), "pass_reco": np.array(z["pass_reco"]),
                                                           "pass_truth": np.array(z["pass_truth"])}}

    def test_record_carries_the_canonical_applied_vector_sha(self):
        r, rec, _ = A.load_r(self.rdir / "r_W1.npy", self.rdir / "r_W1.json", "W1", self.world())
        import hashlib
        self.assertEqual(rec["applied_vector_sha256"], hashlib.sha256(np.ascontiguousarray(r, "<f8").tobytes()).hexdigest())
        self.assertEqual(rec["applied_vector_sha256"], self.out["W1"]["canonical"])

    def test_a_fine_ratio_is_refused_without_a0n(self):
        for t in A.FINE:
            self.assertEqual(self.out["fine"][t], "refused: Refusal: %s is a fine ratio: its rho npz is on pscratch; "
                             "pass external_npz='A0-N' on NERSC" % t, t)

    @classmethod
    def tearDownClass(cls):
        cls.td.cleanup()

    def test_r_stage_never_loads_cov2d(self):
        """the director, 2026-12-06: at the r-stage process's exit, no 2d-unfolding/cov2d module is loaded"""
        self.assertEqual(self.out["cov2d_modules_at_exit"], [])
        self.assertFalse(self.out["ll5d_loaded"])

    def test_r_stage_record(self):
        rec = self.out["r_record"]
        head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertEqual((rec["schema"], rec["truth"], rec["k"], rec["bound_commit"], rec["inputs_sha256"], rec["rows"]),
                         ("fdbias-a1-r/1", "W1", 6, head, self.out["pin"], 40000))
        self.assertEqual((rec["external_npz"], rec["rho_npz_sha256"]), (None, None))
        self.assertEqual(set(rec["code_sha256"]) >= {"fdbias_core", "adapter_i", "fd_1b_toys", "s5e_candidate",
                                                     "s5n_pseudo", "s5c_unfold", "a1_toys"}, True)
        self.assertTrue(self.out["bad_pin"].startswith("refused: Refusal: ") and "is not the pin" in self.out["bad_pin"])
        self.assertEqual(self.out["r_status"], "ran")
        self.assertRegex(rec["ratio_pin"], "^[0-9a-f]{64}$")
        self.assertTrue(rec["read_set"])
        import hashlib
        self.assertEqual(hashlib.sha256((self.rdir / "r_W1.npy").read_bytes()).hexdigest(), rec["r_sha256"])
        self.assertTrue(self.out["r_overwrite"].startswith("refused: Refusal: refusing to overwrite"))

    def test_load_r_round_trip(self):
        r, rec, rsha = A.load_r(self.rdir / "r_W1.npy", self.rdir / "r_W1.json", "W1", self.world())
        import hashlib
        self.assertEqual(rsha, hashlib.sha256((self.rdir / "r_W1.json").read_bytes()).hexdigest())
        self.assertEqual(r.shape, (40000,))
        self.assertFalse(np.allclose(r, 1.0))

    def test_load_r_refuses_a_wrong_inputs_sha_truth_or_file(self):
        """the director, 2026-12-06: the toy-stage refuses an r file whose sha or inputs sha is wrong"""
        import json
        import shutil
        import tempfile
        npy, js = self.rdir / "r_W1.npy", self.rdir / "r_W1.json"
        with self.assertRaisesRegex(A.Refusal, "made from inputs"):
            A.load_r(npy, js, "W1", dict(self.world(), npz_sha="cd" * 32))
        with self.assertRaisesRegex(A.Refusal, "not an A1 r record"):
            A.load_r(npy, js, "W3", self.world())
        with self.assertRaisesRegex(A.Refusal, "binding's"):
            A.load_r(npy, js, "W1", self.world(), expected_record_sha256="0" * 64)
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "r.npy"
            raw = bytearray(npy.read_bytes())
            raw[-1] ^= 1
            bad.write_bytes(bytes(raw))
            with self.assertRaisesRegex(A.Refusal, "r_sha256"):
                A.load_r(bad, js, "W1", self.world())
            rec = json.loads(js.read_text())
            neg = np.full(rec["rows"], -1.0)
            import io, hashlib
            buf = io.BytesIO()
            np.save(buf, neg.astype("<f8"), allow_pickle=False)
            (Path(d) / "neg.npy").write_bytes(buf.getvalue())
            (Path(d) / "neg.json").write_text(json.dumps(dict(rec, r_sha256=hashlib.sha256(buf.getvalue()).hexdigest())))
            with self.assertRaisesRegex(A.Refusal, "non-negative"):
                A.load_r(Path(d) / "neg.npy", Path(d) / "neg.json", "W1", self.world())

    def test_r_stage_refuses_where_ll5d_is_loaded(self):
        """this test process has LL5D's path loaded (through the World fixture), so the r-stage must refuse here"""
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(A.Refusal, "must not import LL5D"):
                A.r_stage("W1", Path(d) / "x.npz", "ab" * 32, Path(d))

    def test_prepare_runs_once(self):
        self.assertTrue(self.out["prepare_twice"].startswith("refused: Refusal: prepare_r() has already run"))

    def test_r_for_refuses_a_bad_shape(self):
        class S:
            def truth_weight(self, t, inputs):
                return np.ones(3)
        with self.assertRaisesRegex(A.Refusal, "shape"):
            A.r_for(S(), "W1", {"MCgen": np.zeros((5, 5))})


MANIFEST_TSV = ("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/manifest/"
                "ratio_manifest.tsv")


def manifest_row(truth: str, head: str) -> tuple:
    """(path, sha256) of ``truth``'s row in the ratio manifest at ``head``, parsed here by splitting the TSV (independent
    of readset.parse_manifest and of a1_toys.bound_ratio)."""
    raw = subprocess.run(["git", "-C", str(A.REPO), "show", f"{head}:{MANIFEST_TSV}"], capture_output=True, check=True)
    rows = dict((f[0], (f[1], f[2])) for f in (ln.split("\t") for ln in raw.stdout.decode().splitlines()[1:]))
    return rows[truth]


def fine_rho(truth: str, head: str) -> str:
    import json
    rel, _ = manifest_row(truth, head)
    blob = subprocess.run(["git", "-C", str(A.REPO), "show", f"{head}:{rel}"], capture_output=True, check=True).stdout
    return json.loads(blob)["rho_npz"]["sha256"]


def write_rec(d: Path, truth: str, r, world: dict, **over):
    """A self-consistent r file and record for `world` (bound_commit = the module's HEAD; the ratio pin from the manifest
    at HEAD; the code shas of the files now; a fine truth's rho from its ratio file); `over` then tampers fields."""
    import hashlib, io, json
    d.mkdir(parents=True, exist_ok=True)
    r = np.ascontiguousarray(np.asarray(r, float), "<f8")
    buf = io.BytesIO()
    np.save(buf, r, allow_pickle=False)
    head = subprocess.run(["git", "-C", str(A.REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    code = {n: hashlib.sha256((A.REPO / A.CODE_FILES[n]).read_bytes() if n != "a1_toys" else MOD.read_bytes()).hexdigest()
            for n in A.code_required(truth)}
    fine = truth in A.FINE
    rec = {"schema": A.R_SCHEMA, "truth": truth, "k": A.k_of(truth), "bound_commit": head,
           "ratio_pin": None if truth == "nominal" else manifest_row(truth, head)[1], "inputs_sha256": world["npz_sha"],
           "rows": int(r.shape[0]), "r_sha256": hashlib.sha256(buf.getvalue()).hexdigest(),
           "applied_vector_sha256": hashlib.sha256(r.tobytes()).hexdigest(), "read_set": ["x"],
           "rows_sha256": hashlib.sha256(np.ascontiguousarray(world["inputs"]["MCgen"], "<f8").tobytes()).hexdigest(),
           "code_sha256": code, "external_npz": "A0-N" if fine else None,
           "rho_npz_sha256": fine_rho(truth, head) if fine else None}
    rec.update(over)
    (d / f"r_{truth}.npy").write_bytes(buf.getvalue())
    (d / f"r_{truth}.json").write_text(json.dumps(rec))
    return d / f"r_{truth}.npy", d / f"r_{truth}.json"


class LoadR(unittest.TestCase):
    """Each of load_r's refusals alone (read a1-1), on a 10-row world whose first 6 rows are required."""

    def setUp(self):
        import tempfile
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        req = np.array([True] * 6 + [False] * 4)
        self.world = {"npz_sha": "ab" * 32, "inputs": {"MCgen": np.zeros((10, 5)), "pass_reco": req.copy(),
                                                      "pass_truth": np.zeros(10, bool)}}
        self.r = np.linspace(0.5, 1.5, 10)

    def tearDown(self):
        self.t.cleanup()

    def load(self, truth="W1", r=None, sub="x", **over):
        files = write_rec(self.d / sub, truth, self.r if r is None else r, self.world, **over)
        return A.load_r(files[0], files[1], truth, self.world)

    def test_good(self):
        r, rec, _ = self.load()
        np.testing.assert_array_equal(r, self.r)

    def test_coverage_required_zero_refuses_zero_elsewhere_passes(self):
        z = self.r.copy()
        z[2] = 0.0
        with self.assertRaisesRegex(A.Refusal, "A0 coverage: 1 required rows have r <= 0"):
            self.load(r=z)
        z = self.r.copy()
        z[8] = 0.0                                   # row 8 is neither reco- nor truth-passing
        np.testing.assert_array_equal(no_raise(self, self.load, r=z, sub="y")[0], z)
        z = self.r.copy()
        z[8] = -0.5                                  # read a1-2 (Sonnet): a NEGATIVE r on that non-required row still
        must_refuse(self, "non-negative", self.load, r=z, sub="n")   # refuses; coverage alone would let it pass
        z = self.r.copy()
        z[7] = 0.0
        self.world["inputs"]["pass_truth"][7] = True   # a truth-passing row is required too
        with self.assertRaisesRegex(A.Refusal, "A0 coverage"):
            self.load(r=z, sub="w")

    def test_each_record_field(self):
        cases = [({"bound_commit": "0" * 40}, "bound_commit"), ({"ratio_pin": None}, "is not a 64-hex pin"),
                 # the format check runs before bound_ratio (receipt 7)
                 ({"ratio_pin": "xyz"}, "is not a 64-hex pin"), ({"read_set": []}, "read_set is empty"),
                 ({"rows": 11}, "rows"), ({"applied_vector_sha256": "0" * 64}, "applied-vector"),
                 ({"schema": "other/1"}, "not an A1 r record"), ({"k": 7}, "not an A1 r record")]
        for i, (over, why) in enumerate(cases):
            with self.assertRaisesRegex(A.Refusal, why, msg=over):
                self.load(sub=f"c{i}", **over)
        self.assertEqual(self.load(truth="nominal", sub="n")[1]["ratio_pin"], None)

    def test_provenance_fields(self):
        """read a1-2: the actual ratio pin, code_sha256 required and current, a fine truth's external npz and rho, and the
        ordered-row digest, each refusing alone."""
        good = write_rec(self.d / "g", "W1", self.r, self.world)
        import json
        rec = json.loads(good[1].read_text())
        code = dict(rec["code_sha256"])
        short = {k: v for k, v in code.items() if k != "adapter_i"}
        cases = [({"ratio_pin": "a" * 64}, "not the bound manifest's"),
                 ({"code_sha256": short}, "lacks a required module"),
                 ({"code_sha256": {k: v for k, v in code.items() if k != "fdbias_core"}}, "lacks a required module"),
                 ({"code_sha256": None}, "lacks a required module"),
                 ({"code_sha256": dict(code, s5n_pseudo="0" * 64)}, r"not the code now for \['s5n_pseudo'\]"),
                 ({"code_sha256": dict(code, other_module="0" * 64)}, r"not the code now for \['other_module'\]"),
                 ({"rows_sha256": "0" * 64}, "ordered-row digest"),
                 ({"external_npz": "A0-N"}, "only a fine truth"), ({"rho_npz_sha256": "0" * 64}, "only a fine truth")]
        for i, (over, why) in enumerate(cases):
            must_refuse(self, why, self.load, sub=f"p{i}", **over)
        self.assertEqual(sorted(self.load(sub="ok")[1]["code_sha256"]), sorted(A.code_required("W1")))
        self.assertIn("adapter_i", A.code_required("W1"))
        self.assertNotIn("adapter_i", A.code_required("W3"))
        # a fine truth: its record needs "A0-N" and the bound ratio's rho (read from the ratio file here)
        self.assertEqual(no_raise(self, self.load, truth="A7_genie_cv", sub="f")[1]["rho_npz_sha256"],
                         fine_rho("A7_genie_cv", self.load(sub="h")[1]["bound_commit"]))
        must_refuse(self, "needs external_npz", self.load, truth="A7_genie_cv", sub="f1", external_npz=None)
        must_refuse(self, "needs external_npz", self.load, truth="A7_genie_cv", sub="f2", rho_npz_sha256="0" * 64)
        # bound_ratio's own pins: the manifest's sha, a fine ratio file's pin, and REAL_RHO
        head = self.load(sub="h2")[1]["bound_commit"]
        import fdbias_core as core
        self.assertEqual(A.bound_ratio("W1", head)[0], manifest_row("W1", head)[1])
        with mock.patch.object(core, "MANIFEST_SHA256", "0" * 64):
            must_refuse(self, "not the core's pinned manifest", A.bound_ratio, "W1", head)
        with mock.patch.object(core, "REAL_RHO", {}):
            must_refuse(self, "not one of the core's REAL_RHO", A.bound_ratio, "A7_genie_cv", head)
        real_show = A._git_show
        rel = manifest_row("A7_genie_cv", head)[0]
        with mock.patch.object(A, "_git_show", lambda c, p: real_show(c, p) + (b" " if p == rel else b"")):
            must_refuse(self, "is not its pin", A.bound_ratio, "A7_genie_cv", head)
        rows = self.world["inputs"]["MCgen"].copy()
        rows[[0, 1]] = rows[[1, 0]]
        rows[0, 0] = 1.0                                # reordered rows, same count: the digest refuses
        files = write_rec(self.d / "o", "W1", self.r, self.world)
        world = dict(self.world, inputs=dict(self.world["inputs"], MCgen=rows))
        must_refuse(self, "ordered-row digest", A.load_r, files[0], files[1], "W1", world)

    def test_dtype_and_nonfinite(self):
        with self.assertRaisesRegex(A.Refusal, "not finite"):
            self.load(r=np.r_[self.r[:9], np.inf])

    def test_dtype_alone_and_shape_alone(self):
        """read a1-2 8f: a float32 r, and a (10, 1) float64 r, each with a consistent r_sha256 and every other field
        right, refuse by their own clause."""
        import hashlib
        import io
        import json
        for i, (arr, why) in enumerate(((self.r.astype("<f4"), r"r is float32 \(10,\)"),
                                        (self.r.reshape(10, 1), r"r is float64 \(10, 1\)"))):
            npy, js = write_rec(self.d / f"t{i}", "W1", self.r, self.world)
            buf = io.BytesIO()
            np.save(buf, arr, allow_pickle=False)
            npy.write_bytes(buf.getvalue())
            rec = json.loads(js.read_text())
            rec["r_sha256"] = hashlib.sha256(buf.getvalue()).hexdigest()
            js.write_text(json.dumps(rec))
            must_refuse(self, why, A.load_r, npy, js, "W1", self.world)


class ToyItem(World):
    S1P = "staged/s1/s1_assembly.npz"   # read only through fd_1b_mc.via_noatime, which the World fixture answers with S1

    def setUp(self):
        super().setUp()
        self.n_patch = mock.patch.object(A, "N_PRIMARY", 2)       # the capture tests run 2 natures as the declared N
        self.n_patch.start()

    def tearDown(self):
        self.n_patch.stop()
        super().tearDown()
        for tag in ll5d.GEANT_BANK_TAGS:                 # the D1 cases rewrite one tdw file; restore all six
            np.save(self.w.bank / f"{tag}_tdw.npy", self.tdw_ref)
        self.write_manifest()

    def ns(self, **kw):
        """LL5D's namespace with the sf1 manifest that D1 (ll5d.load_tdw_ref) reads."""
        return super().ns(**{"manifest": self.manifest, "expect_manifest_sha256": digest(self.manifest), **kw})

    def pf(self):
        """A toy_preflight token for the writer tests, minted with the clean-tree test answered clean, so these tests
        do not depend on the worktree's state (test_toy_preflight runs the real clean-tree test)."""
        if getattr(self, "_pf", None) is None:
            real = A._git
            with mock.patch.object(A, "_git", lambda *a: "" if a[0] == "status" else real(*a)):
                self._pf = A.toy_preflight(self.ns(), self.world())["token"]
        return self._pf

    def run_a1(self, truth, reading, s, r=None, U=None):
        return A.toy_item(self.ns(), self.world(), truth, reading, s, self.r["g18"] if r is None else r,
                          self.U if U is None else U, fake_unfold)

    def test_replay_equals_ll5d_b_run_item_bitwise(self):
        """The local analogue of C-REPLAY: A1's item at a replay truth is LL5D's product, arrays and meta."""
        for reading in ll5d.READINGS:
            for s in G[:2]:
                arrays, meta = self.run_a1("g18", reading, s)
                ref_a, ref_m = b.run_item(self.ns(truth="g18"), self.world(), "toy", f"{reading}_{s}", fake_unfold)
                same(self, arrays, ref_a, f"arrays {reading} {s}")
                same(self, meta, ref_m, f"meta {reading} {s}")

    def test_central_and_seed_items_equal_ll5d_b_run_item_bitwise(self):
        for role in ("central", "seed"):
            arrays, meta = A.central_item(self.ns(), self.world(), "g18", role, self.r["g18"], fake_unfold)
            with mock.patch.object(mc, "_unfold_s1", fake_unfold):
                ref_a, ref_m = b.run_item(self.ns(truth="g18"), self.world(), role, "T")
            same(self, arrays, ref_a, role)
            same(self, meta, ref_m, role)
        with self.assertRaisesRegex(A.Refusal, "role central or seed"):
            A.central_item(self.ns(), self.world(), "g18", "block", self.r["g18"], fake_unfold)

    def test_seed_check(self):
        c, _ = A.central_item(self.ns(), self.world(), "W1", "central", self.r["g18"], lambda e, t, s: fake_unfold(e, t, 42))
        s45, _ = A.central_item(self.ns(), self.world(), "W1", "seed", self.r["g18"], lambda e, t, s: fake_unfold(e, t, 42))
        np.testing.assert_array_equal(A.seed_check(c["xsec_flat"], s45["xsec_flat"], self.U)["X_T"],
                                      np.asarray(self.U, float) @ c["xsec_flat"])
        s45b, _ = A.central_item(self.ns(), self.world(), "W1", "seed", self.r["g18"], fake_unfold)   # seed 45 differs
        with self.assertRaisesRegex(A.Refusal, "seed check failed"):
            A.seed_check(c["xsec_flat"], s45b["xsec_flat"], self.U)

    def test_seed_blocks(self):
        self.run_a1("W1", "minus2", 4_806_000)
        for truth, s in (("W1", 4_805_999), ("W1", 4_807_000), ("W1", G[0]), ("g18", 4_806_000)):
            with self.assertRaisesRegex(A.Refusal, "seed|declared", msg=(truth, s)):
                self.run_a1(truth, "minus2", s)

    def test_reading_refused(self):
        with self.assertRaisesRegex(A.Refusal, "reading"):
            self.run_a1("W1", "both", 4_806_000)

    # rev 2 §2, quoted: "minus2 drops GEANT_Neutron and GEANT_Proton". The oracle is this literal, not ll5d.REMOVED.
    REV2_REMOVED = {"GEANT_Neutron", "GEANT_Proton"}

    def test_paired_band_removal(self):
        """Both readings share the seed's draw; minus2's universes are all's less exactly the two GEANT bands that
        rev 2 §2 names (an independent oracle, read a1-2 5e), and both bands are present in all's draw."""
        _, m_all = self.run_a1("W1", "all", 4_806_003)
        _, m_m2 = self.run_a1("W1", "minus2", 4_806_003)
        same(self, m_all["draw"], m_m2["draw"], "draw")
        band = lambda tag: tag.rpartition("_")[0]  # noqa: E731
        self.assertEqual(m_m2["universes"], [t for t in m_all["universes"] if band(t) not in self.REV2_REMOVED])
        self.assertEqual({band(t) for t in m_all["universes"]} - {band(t) for t in m_m2["universes"]},
                         self.REV2_REMOVED)
        self.assertEqual(set(ll5d.REMOVED), self.REV2_REMOVED)          # LL5D's constant agrees with the text

    def test_r_enters_the_truth_only(self):
        r1 = self.r["g18"]
        a1, m1 = self.run_a1("W1", "all", 4_806_004, r=r1)
        a2, m2 = self.run_a1("W1", "all", 4_806_004, r=r1 * 1.1)
        same(self, m1["draw"], m2["draw"], "draw")
        self.assertEqual(m1["universes"], m2["universes"])
        self.assertFalse(np.array_equal(a1["xtrue_flat"], a2["xtrue_flat"]))

    def test_ut_stop_on_a_zero_cell(self):
        U = np.array(self.U, float).copy()
        U[5] = 0.0
        with self.assertRaisesRegex(A.Refusal, "STOP U·T <= 0: W1 all seed 4806006, cells \\[5\\]"):
            self.run_a1("W1", "all", 4_806_006, U=U)

    def test_ut_stop_needs_16_rows(self):
        with self.assertRaisesRegex(A.Refusal, "U has 15 rows, not the 16 reporting cells"):
            self.run_a1("W1", "all", 4_806_007, U=np.array(self.U, float)[:15])

    def test_ut_stop(self):
        U = np.array(self.U, float).copy()
        U[3] = -np.abs(U[3])
        with self.assertRaisesRegex(A.Refusal, "STOP U·T <= 0: W1 all seed 4806005, cells \\[3\\]"):
            self.run_a1("W1", "all", 4_806_005, U=U)

    def stage(self, truth, seeds, d, r_files=None, readings=None):
        replay = self.r["g18"] if truth in A.REPLAY else None
        return A.toy_stage(self.ns(), self.world(), truth, readings or ll5d.READINGS, seeds, self.U, d,
                           r_files=r_files, replay_r=replay, unfold_fn=fake_unfold, preflight=self.pf(),
                           s1_path=self.S1P)

    def r_files(self, d, truth="W1", scale=1.0):
        return write_rec(Path(d), truth, np.asarray(self.r["g18"], float) * scale, self.world())

    def surrogate_inputs(self):
        import s1_assemble as sa
        rng = np.random.default_rng(77)
        deltas = {bb: rng.normal(0, 0.02, 16) for bb in sa.LATERAL_BANDS}
        return deltas, np.asarray(self.s1["f"], float), rng.uniform(1.0, 2.0, 16)

    def applied(self, r):
        import hashlib
        return hashlib.sha256(np.ascontiguousarray(np.asarray(r, float), "<f8").tobytes()).hexdigest()

    def test_capture_equals_ll5d_b_toy_errors_bitwise(self):
        """A1's capture is ll5d_b.toy_errors' E, bit for bit, with X_T read independently from the central product's
        file and the deltas by remade's formula (three declared seeds)."""
        import math
        import tempfile
        import s1_assemble as sa
        seeds = G[:3]
        s1 = self.s1_full()
        same42 = lambda e, t, s: fake_unfold(e, t, 42)  # noqa: E731
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(ll5d.TOY_SEEDS, {"g18": range(G[0], G[0] + 3)}), \
                mock.patch.object(A, "N_PRIMARY", 3):
            self.stage("g18", seeds, d)
            A.central_stage(self.ns(), self.world(), "g18", d, replay_r=self.r["g18"], unfold_fn=same42, preflight=self.pf())
            with np.load(Path(d) / b.product_name("g18", "central", "T"), allow_pickle=False) as z:
                X_T = np.asarray(self.U, float) @ np.asarray(z["xsec_flat"], float)
            deltas = {}
            for bb in sa.LATERAL_BANDS:
                B = s1["blocks"][f"lat:{bb}"]
                k = int(np.argmax(np.diag(B)))
                deltas[bb] = 2 * (B[:, k] / math.sqrt(B[k, k]))
            for reading in ll5d.READINGS:
                cap = A.capture(Path(d), "g18", reading, 3, self.U, self.S1P, self.applied(self.r["g18"]), preflight=self.pf())
                E, draws, X_true, _ = b.toy_errors(Path(d), "g18", reading, self.U, {"deltas": deltas, "X_T": X_T},
                                                   s1["f"])
                np.testing.assert_array_equal(cap["E"], E)
                np.testing.assert_array_equal(cap["X_T"], X_T)
                self.assertEqual(cap["s1"], {"path": self.S1P, "sha256": A.load_s1(self.S1P)["sha256"]})
                np.testing.assert_array_equal(cap["X_true"], X_true)
                same(self, cap["draws"], draws, "draws")
                self.assertFalse(cap["cov_full_rank"])                 # three toys cannot span 16 cells: flagged

    def test_capture_refusals(self):
        import tempfile
        same42 = lambda e, t, s: fake_unfold(e, t, 42)  # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            f1, f2 = self.r_files(d / "r1"), self.r_files(d / "r2", scale=1.1)
            a1 = self.applied(self.r["g18"])
            seeds = [A.seed("W1", t, 2) for t in range(2)]
            A.central_stage(self.ns(), self.world(), "W1", d / "p", r_files=f1, unfold_fn=same42, preflight=self.pf())
            self.stage("W1", seeds, d / "p", r_files=f1)
            self.assertEqual(A.capture(d / "p", "W1", "all", 2, self.U, self.S1P, a1, preflight=self.pf())["E"].shape, (2, 16))
            with self.assertRaisesRegex(A.Refusal, "not this truth's central"):
                A.capture(d / "p", "W1", "all", 2, self.U, self.S1P, "0" * 64, preflight=self.pf())
            U2 = np.array(self.U, float).copy()
            U2[0, 0] += 1.0
            with self.assertRaisesRegex(A.Refusal, "not S1's functional"):
                A.capture(d / "p", "W1", "all", 2, U2, self.S1P, a1, preflight=self.pf())
            with self.assertRaisesRegex(A.Refusal, "stale product"):
                A.central_stage(self.ns(), self.world(), "W1", d / "p", r_files=f2, unfold_fn=same42, preflight=self.pf())
            # toys made under another r, beside centrals made under f1
            A.central_stage(self.ns(), self.world(), "W1", d / "q", r_files=f1, unfold_fn=same42, preflight=self.pf())
            self.stage("W1", seeds, d / "q", r_files=f2)
            with self.assertRaisesRegex(A.Refusal, "its meta is not this truth"):
                A.capture(d / "q", "W1", "all", 2, self.U, self.S1P, a1, preflight=self.pf())
            (d / "p" / f"a1_W1_toy_minus2_{seeds[0]}.npz.partial-9.npz").write_bytes(b"x")
            with self.assertRaisesRegex(A.Refusal, "partial products of W1"):
                A.capture(d / "p", "W1", "all", 2, self.U, self.S1P, a1, preflight=self.pf())
            A.central_stage(self.ns(), self.world(), "W1", d / "s", r_files=f1, unfold_fn=fake_unfold, preflight=self.pf())   # 45 != 42
            self.stage("W1", seeds, d / "s", r_files=f1)
            with self.assertRaisesRegex(A.Refusal, "seed check failed"):
                A.capture(d / "s", "W1", "all", 2, self.U, self.S1P, a1, preflight=self.pf())

    def test_toy_stage_build_truth_needs_its_r_files(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            must_refuse(self, "r-stage files", self.stage, "W1", [4_806_000], d)
            with self.assertRaisesRegex(A.Refusal, "not an A1 r record for W3"):
                self.stage("W3", [4_807_000], d, r_files=self.r_files(d, "W1"))
            with self.assertRaisesRegex(A.Refusal, "formula"):
                self.stage("W1", [4_805_999], d, r_files=self.r_files(Path(d) / "x", "W1"))
            with self.assertRaisesRegex(A.Refusal, "replay_r only"):
                A.toy_stage(self.ns(), self.world(), "g18", ["all"], [G[0]], self.U, d, r_files=("a", "b"),
                            replay_r=self.r["g18"], unfold_fn=fake_unfold, preflight=self.pf(), s1_path=self.S1P)

    def test_toy_stage_meta_and_resume(self):
        import json
        import tempfile
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            files = self.r_files(Path(d) / "r1")
            got = self.stage("W1", [4_806_000, 4_806_001], d, r_files=files, readings=("minus2",))
            self.assertEqual(got, ["a1_W1_toy_minus2_4806000.npz", "a1_W1_toy_minus2_4806001.npz"])
            with np.load(Path(d) / got[0], allow_pickle=False) as z:
                m = json.loads(str(z["meta"]))
            r = np.asarray(self.r["g18"], float)
            self.assertEqual((m["schema"], m["truth"], m["k"], m["reading"], m["seed"]),
                             ("fdbias-a1-toy/1", "W1", 6, "minus2", 4_806_000))
            self.assertEqual(m["applied_vector_sha256"], hashlib.sha256(np.ascontiguousarray(r, "<f8").tobytes()).hexdigest())
            self.assertEqual(m["record_file_sha256"], hashlib.sha256(Path(files[1]).read_bytes()).hexdigest())
            self.assertEqual(m["a1_toys_sha256"], hashlib.sha256(MOD.read_bytes()).hexdigest())
            self.assertEqual((m["input_npz_sha256"], m["bkg_dump_sha256"]), ("n", "b"))
            self.assertEqual(self.stage("W1", [4_806_000, 4_806_001], d, r_files=files, readings=("minus2",)), [])
            other = self.r_files(Path(d) / "r2", scale=1.1)
            with self.assertRaisesRegex(A.Refusal, "stale product"):
                self.stage("W1", [4_806_000, 4_806_001], d, r_files=other, readings=("minus2",))

    def test_inventory_refusals(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.stage("W1", [4_806_000, 4_806_001], d, r_files=self.r_files(Path(d) / "r"), readings=("minus2",))
            self.assertEqual(len(A.inventory(Path(d), "W1", "minus2", [4_806_000, 4_806_001])), 2)
            with self.assertRaisesRegex(A.Refusal, "missing"):
                A.inventory(Path(d), "W1", "minus2", [4_806_000, 4_806_001, 4_806_002])
            with self.assertRaisesRegex(A.Refusal, "extra"):
                A.inventory(Path(d), "W1", "minus2", [4_806_000])
            (Path(d) / "a1_W1_toy_minus2_4806009.npz.partial-1.npz").write_bytes(b"x")
            with self.assertRaisesRegex(A.Refusal, "^partial products are present"):
                A.inventory(Path(d), "W1", "minus2", [4_806_000, 4_806_001])

    def test_no_draw_norm_separates_from_the_bins(self):
        """Every bin just inside its tolerance, all deviating upward: the bins pass, the normalization does not
        (the sum's deviation is 1e-9 sum ref plus the floors)."""
        ref = np.asarray(mc.mean_experiment(self.inputs, self.bkg, self.r["g18"])[1], float)
        mx = float(np.max(np.abs(ref)))
        shifted = ref + (1e-9 * np.abs(ref) + 0.5e-15 * mx)
        orig = mc.toy_experiment
        with mock.patch.object(mc, "toy_experiment", lambda *a, **k: (orig(*a, **k)[0], shifted)):
            res = A.no_draw_check(self.inputs, self.bkg, self.r["g18"], 4_801_000)
        self.assertEqual((res["bins_out"], res["masks_equal"], res["norm_ok"], res["pass"]), (0, True, False, False))

    def test_denominator_identities(self):
        res = no_raise(self, A.denominator_identities, self.ns(), self.world())
        self.assertTrue(res["passes"])
        self.assertEqual(res["D1"].get("tags"), list(ll5d.GEANT_BANK_TAGS))    # D1 is recomputed, not the caller's
        x = self.tdw_ref.copy()
        x[17] = np.nextafter(x[17], np.inf)              # one GEANT tdw differs by one ulp: D1 fails
        np.save(self.w.bank / "GEANT_Proton_1_tdw.npy", x)
        self.write_manifest()
        must_refuse(self, "D1 False", A.denominator_identities, self.ns(), self.world())
        np.save(self.w.bank / "GEANT_Proton_1_tdw.npy", self.tdw_ref)
        self.write_manifest()
        world = self.world()
        world["tdw_ref"] = np.asarray(world["tdw_ref"], float) * (1 + 1e-12)
        must_refuse(self, "not the array D1 reads", A.denominator_identities, self.ns(), world)
        world = self.world()                             # D2: denom_nd off by 1e-3 relative in one live cell
        dn = np.asarray(world["inputs"]["denom_nd"], float).copy()
        dn[int(np.flatnonzero(dn > 0)[0])] *= 1.01
        world["inputs"] = dict(world["inputs"], denom_nd=dn)
        must_refuse(self, "D2 False", A.denominator_identities, self.ns(), world)
        tag = "GEANT_Neutron_0"
        orig = self.load

        def corrupt(t):
            out = orig(t)
            if t == tag:
                w = dict(out[1])
                w["denom_nd"] = np.asarray(w["denom_nd"], float) * 1.001
                return out[0], w
            return out
        with mock.patch.object(ll5d, "verified_weights", lambda world, a, t: corrupt(t)):
            with self.assertRaisesRegex(A.Refusal, "D3 False.*GEANT_Neutron_0"):
                A.denominator_identities(self.ns(), self.world())

    def test_no_draw_masks_separate_from_the_bins(self):
        """One bin just below the support threshold (1e-15 max) in the reference and just above it in the toy: within
        the bin tolerance and the normalization, but the support masks differ, so the check fails."""
        ref0 = np.asarray(mc.mean_experiment(self.inputs, self.bkg, self.r["g18"])[1], float)
        mx = float(np.max(np.abs(ref0)))
        j = int(np.flatnonzero(ref0.ravel() == 0)[0]) if np.any(ref0.ravel() == 0) else int(np.argmin(ref0.ravel()))
        ref, a = ref0.copy().ravel(), ref0.copy().ravel()
        ref[j], a[j] = 0.9999e-15 * mx, 1.0001e-15 * mx
        ref, a = ref.reshape(ref0.shape), a.reshape(ref0.shape)
        om, ot = mc.mean_experiment, mc.toy_experiment
        with mock.patch.object(mc, "mean_experiment", lambda *x, **k: (om(*x, **k)[0], ref)), \
                mock.patch.object(mc, "toy_experiment", lambda *x, **k: (ot(*x, **k)[0], a)):
            res = A.no_draw_check(self.inputs, self.bkg, self.r["g18"], 4_801_000)
        self.assertEqual((res["bins_out"], res["norm_ok"], res["masks_equal"], res["pass"]), (0, True, False, False))

    def test_toy_preflight(self):
        res = A.toy_preflight(self.ns(), self.world())
        self.assertEqual((res["c_blind"], res["c_allow"], res["denominator"]), ({"bound_texts": 2}, True, True))
        self.assertIsInstance(res["token"], A.Preflight)
        with self.assertRaisesRegex(A.Refusal, "bound commit"):
            A.toy_preflight(self.ns(), self.world(), bound_commit="0" * 40)
        real = A._git
        with mock.patch.object(A, "_git", lambda *a: " M nd-unfolding/ll5d_b.py\n" if a[0] == "status" else real(*a)):
            with self.assertRaisesRegex(A.Refusal, "not clean"):
                A.toy_preflight(self.ns(), self.world())
        world = self.world()
        world["tdw_ref"] = np.asarray(world["tdw_ref"], float) * (1 + 1e-12)
        with self.assertRaisesRegex(A.Refusal, "D1 reads"):
            A.toy_preflight(self.ns(), world)
        with mock.patch.dict(A.BOUND, {next(iter(A.BOUND)): "0" * 64}):
            with self.assertRaisesRegex(A.Refusal, "C-BLIND"):
                A.toy_preflight(self.ns(), self.world())

    def test_writers_and_capture_require_a_preflight_token(self):
        """read a1-2 fix 3: no product is written, and no capture runs, without a token toy_preflight issued in this
        process; a forged token, a token from before HEAD moved, and None all refuse, before any file is touched."""
        import tempfile
        tok = self.pf()
        forged = A.Preflight(tok.head)                   # the right class and head, but never issued
        real = A._git
        moved = lambda *a: "f" * 40 + "\n" if a[:2] == ("rev-parse", "HEAD") else real(*a)  # noqa: E731
        with tempfile.TemporaryDirectory() as d:
            calls = {
                "toy_stage": lambda t: A.toy_stage(self.ns(), self.world(), "g18", ["all"], [G[0]], self.U, d,
                                                   replay_r=self.r["g18"], unfold_fn=fake_unfold, preflight=t,
                                                   s1_path=self.S1P),
                "central_stage": lambda t: A.central_stage(self.ns(), self.world(), "g18", d, replay_r=self.r["g18"],
                                                           unfold_fn=fake_unfold, preflight=t),
                "capture": lambda t: A.capture(Path(d), "g18", "all", 3, self.U, self.S1P, "0" * 64,
                                               preflight=t)}
            for name, call in calls.items():
                for t in (None, forged, "token"):
                    must_refuse(self, "no toy_preflight token", call, t)
                with mock.patch.object(A, "_git", moved):
                    must_refuse(self, "moved since toy_preflight", call, tok)
                with mock.patch.object(A, "_CALLOW", []):
                    must_refuse(self, "C-ALLOW hook is not installed", call, tok)
            self.assertEqual(sorted(os.listdir(d)), [])

    def test_staleness_pins_on_resume_and_at_capture(self):
        """read a1-2: a product is resumed only if EVERY writer pin matches (threads, input digests, LL5D's code digests,
        not only the applied vector); centrals carry the same pins; capture refuses a toy or seed product whose pins are
        not the central's, and centrals made by other code than the capture's."""
        import json
        import tempfile
        import zipfile
        seeds = [A.seed("W1", t, 2) for t in range(2)]
        same42 = lambda e, t, s: fake_unfold(e, t, 42)  # noqa: E731
        a1 = self.applied(self.r["g18"])
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            f1 = self.r_files(d / "r1")
            A.central_stage(self.ns(), self.world(), "W1", d / "p", r_files=f1, unfold_fn=same42, preflight=self.pf())
            self.stage("W1", seeds, d / "p", r_files=f1)
            for role in ("central", "seed"):
                with np.load(d / "p" / A.central_name("W1", role), allow_pickle=False) as z:
                    m = json.loads(str(z["meta"]))
                self.assertEqual(set(A.PIN_KEYS) - set(m), set(), role)
            # resume under another thread count or another flux-table pin: stale, and the key is named
            must_refuse(self, r"stale product .*\['threads'\]", A.toy_stage, self.ns(threads=2), self.world(), "W1",
                        ll5d.READINGS, seeds, self.U, d / "p", r_files=f1, unfold_fn=fake_unfold, preflight=self.pf(),
                        s1_path=self.S1P)
            must_refuse(self, r"stale product .*\['flux_table_sha256'\]", A.central_stage,
                        self.ns(expect_flux_table_sha256="f" * 64), self.world(), "W1", d / "p", r_files=f1,
                        unfold_fn=same42, preflight=self.pf())
            self.assertEqual(no_raise(self, A.capture, d / "p", "W1", "all", 2, self.U, self.S1P, a1,
                                      preflight=self.pf())["E"].shape, (2, 16))
            # one toy whose stored input digest differs: capture names the pin
            name = A.product_name("W1", "all", seeds[1])
            with np.load(d / "p" / name, allow_pickle=False) as z:
                arrays = {k: np.array(z[k]) for k in z.files if k != "meta"}
                m = json.loads(str(z["meta"]))
            m["input_npz_sha256"] = "0" * 64
            (d / "p" / name).unlink()
            np.savez(d / "p" / name, meta=np.array(json.dumps(m)), **arrays)
            must_refuse(self, r"pins are not the central product's \(\['input_npz_sha256'\]\)", A.capture, d / "p",
                        "W1", "all", 2, self.U, self.S1P, a1, preflight=self.pf())
            # the seed-45 product with another input digest than the central's
            seed_p = d / "p" / A.central_name("W1", "seed")
            with np.load(seed_p, allow_pickle=False) as z:
                arrays = {k: np.array(z[k]) for k in z.files if k != "meta"}
                m = json.loads(str(z["meta"]))
            m["input_npz_sha256"] = "0" * 64
            seed_p.unlink()
            np.savez(seed_p, meta=np.array(json.dumps(m)), **arrays)
            must_refuse(self, r"_seed.*pins are not the central product's \(\['input_npz_sha256'\]\)", A.capture,
                        d / "p", "W1", "all", 2, self.U, self.S1P, a1, preflight=self.pf())
            # centrals made by other code than the capture's
            real = b.code_digests
            with mock.patch.object(b, "code_digests", lambda: dict(real(), **{"ll5d_b.py": "0" * 64})):
                must_refuse(self, r"made by other code than this capture's \(\['code_sha256'\]\)", A.capture,
                            d / "p", "W1", "all", 2, self.U, self.S1P, a1, preflight=self.pf())

    def test_capture_needs_the_declared_n_and_both_readings(self):
        """read a1-2: capture runs only at the declared N (the fallback N only with the director's ruling named), and
        only when BOTH readings hold exactly the declared products, whichever reading it captures."""
        import tempfile
        self.assertEqual((A.declared_n(2), A.declared_n(A.N_FALLBACK, "DECISION-x")), (2, A.N_FALLBACK))
        for n, ruling in ((3, None), (1, None), (A.N_FALLBACK, None), (A.N_FALLBACK, " "), (300, "DECISION-x")):
            must_refuse(self, "not the declared N", A.declared_n, n, ruling)
        with mock.patch.object(A, "N_PRIMARY", 300):
            self.assertEqual(A.declared_n(300), 300)
        seeds = [A.seed("W1", t, 2) for t in range(2)]
        same42 = lambda e, t, s: fake_unfold(e, t, 42)  # noqa: E731
        a1 = self.applied(self.r["g18"])
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            f1 = self.r_files(d / "r1")
            A.central_stage(self.ns(), self.world(), "W1", d / "p", r_files=f1, unfold_fn=same42, preflight=self.pf())
            self.stage("W1", seeds, d / "p", r_files=f1, readings=["all"])            # minus2 not made yet
            must_refuse(self, "W1/minus2: 0 products", A.capture, d / "p", "W1", "all", 2, self.U, self.S1P, a1,
                        preflight=self.pf())
            self.stage("W1", seeds[:1], d / "p", r_files=f1, readings=["minus2"])     # minus2 half made
            must_refuse(self, "W1/minus2: 1 products", A.capture, d / "p", "W1", "all", 2, self.U, self.S1P, a1,
                        preflight=self.pf())
            self.stage("W1", seeds, d / "p", r_files=f1, readings=["minus2"])
            for rd in ll5d.READINGS:
                self.assertEqual(no_raise(self, A.capture, d / "p", "W1", rd, 2, self.U, self.S1P, a1,
                                          preflight=self.pf())["n"], 2)
            must_refuse(self, "not the declared N", A.capture, d / "p", "W1", "all", 1, self.U, self.S1P, a1,
                        preflight=self.pf())
            must_refuse(self, "reading 'both' is not one of", A.capture, d / "p", "W1", "both", 2, self.U, self.S1P,
                        a1, preflight=self.pf())

    def test_inputs_are_read_once(self):
        """read a1-2 (read once): the npz is streamed once into a private copy while hashed; the loader decodes that
        copy, never the source path; a pin mismatch refuses before any decode."""
        import tempfile
        import s5c_unfold
        seen = []
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "in.npz"
            np.savez(src, x=np.arange(3.0))
            import hashlib
            pin = hashlib.sha256(src.read_bytes()).hexdigest()
            with mock.patch.object(s5c_unfold, "load_inputs", lambda path: (seen.append(Path(path)), {"ok": 1})[1]):
                self.assertEqual(A.load_inputs_pinned(src, pin), {"ok": 1})
                must_refuse(self, "is not the pin", A.load_inputs_pinned, src, "0" * 64)
        self.assertEqual(len(seen), 1)
        self.assertNotEqual(seen[0], src)
        self.assertEqual(seen[0].name, "in.npz")

    def test_s1_by_path_and_u_is_s1s_functional_in_toy_stage(self):
        """read a1-2 (1c, and S1 by path): S1 is read once from its path through fd_1b_mc.via_noatime with
        fd_1b_score.load_s1 (which checks S1_NPZ_SHA256); toy_stage and capture refuse a U that is not S1's functional
        and a missing path, and the capture record names the path and the pinned sha."""
        import tempfile
        import fd_1b_score as fs
        seen = []
        orig = mc.via_noatime
        with mock.patch.object(mc, "via_noatime", lambda reader, path: (seen.append((reader, str(path))),
                                                                         orig(reader, path))[1]):
            s1 = no_raise(self, A.load_s1, self.S1P)
        self.assertEqual(seen, [(fs.load_s1, self.S1P)])
        self.assertEqual((s1["path"], s1["sha256"]), (self.S1P, fs.S1_NPZ_SHA256))
        U2 = np.array(self.U, float).copy()
        U2[0, 0] += 1.0
        with tempfile.TemporaryDirectory() as d:
            for U, path, want in ((U2, self.S1P, "not S1's functional"), (self.U[:15], self.S1P, "not S1's functional"),
                                  (self.U, None, "only by its path")):
                must_refuse(self, want, A.toy_stage, self.ns(), self.world(), "g18", ["all"], [G[0]], U, d,
                            replay_r=self.r["g18"], unfold_fn=fake_unfold, preflight=self.pf(), s1_path=path)
            self.assertEqual(os.listdir(d), [])
            must_refuse(self, "only by its path", A.capture, Path(d), "g18", "all", 2, self.U, None, "0" * 64,
                        preflight=self.pf())

    def test_clipping_order_composite_then_clip(self):
        """Single universes each at weight 1 against a CV weight of 3: each is positive alone, but the composite
        1 + (1 - 3) = -1 must clip to 0 (LL5D §3.3-§3.4); with a CV weight of 0.5 it is 1.5 and nothing clips."""
        n, nb = self.inputs["w_truth"].shape[0], self.bkg["bkg_w"].shape[0]
        for cv, want in ((3.0, 0.0), (0.5, 1.5)):
            world = self.world()
            world["inputs"] = dict(self.inputs, w_truth=np.full(n, cv), w_reco=np.full(n, cv))
            world["bkg"] = dict(self.bkg, bkg_w=np.full(nb, cv))
            single = lambda inputs, bkg, bank_cv, tag, zero, flux: ({"wt": np.ones(n), "wr": np.ones(n),  # noqa: E731
                                                                     "bkgw": np.ones(nb)}, None)
            with mock.patch.object(mc, "_single", single):
                ui, ub, acc, _ = b.nature_inputs(world, self.load, ["MaRES_0", "Flux_0"], self.r["g18"])
            np.testing.assert_array_equal(acc["wt"], np.full(n, 1.0 + (1.0 - cv)))
            np.testing.assert_array_equal(ui["w_truth"], np.full(n, want))
            np.testing.assert_array_equal(ui["w_reco"], np.full(n, want))
            np.testing.assert_array_equal(ub["bkg_w"], np.full(nb, want))

    def test_no_draw_check(self):
        res = A.no_draw_check(self.inputs, self.bkg, self.r["g18"], 4_801_000)
        self.assertTrue(res["pass"], res)
        res = A.no_draw_check(self.inputs, self.bkg, self.r["g18"], 4_801_000, U=self.U)
        self.assertEqual((res["pass"], res["integrals_out"], res["x_t_finite_positive"]), (True, 0, True))
        U0 = np.array(self.U, float).copy()
        U0[3] = 0.0
        self.assertFalse(A.no_draw_check(self.inputs, self.bkg, self.r["g18"], 4_801_000, U=U0)["x_t_finite_positive"])
        orig = mc.toy_experiment
        with mock.patch.object(mc, "toy_experiment",
                               lambda *a, **k: (orig(*a, **k)[0], np.asarray(orig(*a, **k)[1], float) * (1 + 1e-6))):
            res = A.no_draw_check(self.inputs, self.bkg, self.r["g18"], 4_801_000)
            resU = A.no_draw_check(self.inputs, self.bkg, self.r["g18"], 4_801_000, U=self.U)
        self.assertFalse(res["pass"], res)
        self.assertGreater(res["bins_out"], 0)
        self.assertEqual(resU["pass"], False)              # read a1-2 5c: the failing direction with U given
        self.assertGreater(resU["integrals_out"], 0)

    def test_toy_truth_must_be_finite(self):
        """read a1-2 5g: a toy whose clipped truth holds +inf refuses before the U·T STOP and before any unfold."""
        orig = mc.toy_experiment
        def inf_truth(*a, **k):
            exp, x = orig(*a, **k)
            x = np.asarray(x, float).copy()
            x.ravel()[0] = np.inf
            return exp, x
        with mock.patch.object(mc, "toy_experiment", inf_truth):
            must_refuse(self, "a non-finite truth", self.run_a1, "W1", "all", 4_806_006)

    def test_capture_full_rank_is_flagged_true(self):
        """read a1-2 5j: with 17 toys the 16-cell covariance can be full rank, and capture reports it so."""
        import tempfile
        n = 17
        seeds = [A.seed("W1", t, n) for t in range(n)]
        same42 = lambda e, t, s: fake_unfold(e, t, 42)  # noqa: E731
        rng = np.random.default_rng(5)
        noisy = lambda e, t: (fake_unfold(e, t)[0] * rng.uniform(0.9, 1.1, fake_unfold(e, t)[0].shape), {})  # noqa: E731
        with tempfile.TemporaryDirectory() as d, mock.patch.object(A, "N_PRIMARY", n):
            d = Path(d)
            f1 = self.r_files(d / "r1")
            A.central_stage(self.ns(), self.world(), "W1", d / "p", r_files=f1, unfold_fn=same42, preflight=self.pf())
            A.toy_stage(self.ns(), self.world(), "W1", ll5d.READINGS, seeds, self.U, d / "p", r_files=f1,
                        unfold_fn=noisy, preflight=self.pf(), s1_path=self.S1P)
            cap = A.capture(d / "p", "W1", "all", n, self.U, self.S1P, self.applied(self.r["g18"]), preflight=self.pf())
        self.assertEqual((cap["cov_rank"], cap["cov_full_rank"]), (16, True))
        self.assertEqual(cap["seeds"].tolist(), seeds)                 # read a1-2 8i: the declared order

    def test_no_draw_poisson_at_mean(self):
        """5b (the director 2026-12-07): every Poisson at its mean through the toy path. Passing: the pseudo-data equal
        mean_experiment's exactly, and both Poisson(1) streams are all ones. Each failing direction alone: a pseudo-data
        count off by one ulp, one bootstrap weight of 2, and real Poisson draws (no mean) each fail."""
        import fd_1b_toys as toys
        import s5n_pseudo
        r, s = self.r["g18"], 4_801_000
        res = A.no_draw_check(self.inputs, self.bkg, r, s)
        self.assertEqual((res["pseudo_data_equal"], res["bootstrap_weights_one"], res["poisson1_streams"], res["pass"]),
                         (True, True, 2, True))
        orig_bf = toys.build_full

        def bumped(*a, **k):
            exp, x, info = orig_bf(*a, **k)
            if not k.get("expectation", a[-1] if len(a) > 6 else False):
                exp = dict(exp, obs_counts=np.asarray(exp["obs_counts"], float).copy())
                exp["obs_counts"][0] = np.nextafter(exp["obs_counts"][0], np.inf)
            return exp, x, info
        with mock.patch.object(toys, "build_full", bumped):
            res = A.no_draw_check(self.inputs, self.bkg, r, s)
        self.assertEqual((res["pseudo_data_equal"], res["bins_out"], res["pass"]), (False, 0, False))
        orig_bs = s5n_pseudo.bootstrap_replica

        def two(exp, b):
            rep = orig_bs(exp, b)
            rep["tmpl_w"] = np.asarray(rep["tmpl_w"], float).copy()
            rep["tmpl_w"][0] *= 2.0
            return rep
        with mock.patch.object(s5n_pseudo, "bootstrap_replica", two):
            res = A.no_draw_check(self.inputs, self.bkg, r, s)
        self.assertEqual((res["bootstrap_weights_one"], res["pseudo_data_equal"], res["pass"]), (False, True, False))
        real = np.random.Generator.poisson
        with mock.patch.object(A.MeanStream, "poisson",
                               lambda self, lam, size=None: real(np.random.Generator(np.random.PCG64(7)), lam, size)):
            res = A.no_draw_check(self.inputs, self.bkg, r, s)
        self.assertEqual((res["pseudo_data_equal"], res["bootstrap_weights_one"], res["pass"]), (False, False, False))


CALLOW_SCRIPT = r"""
import importlib.util, json, subprocess, sys
spec = importlib.util.spec_from_file_location("a1", sys.argv[1]); A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)
table, repo = sys.argv[2], sys.argv[3]
g = A.install_c_allow()
out = {}
def tries(name, fn):
    try:
        fn(); out[name] = "allowed"
    except PermissionError as e:
        out[name] = "refused" if "C-ALLOW" in str(e) else "other"
    except A.Refusal as e:
        out[name] = "refusal: " + str(e)
tries("primary_open", lambda: open(table, "rb").close())
tries("bad_hex", lambda: g.second_entry("xyz", "xyz"))
tries("absent_commit", lambda: g.second_entry("0" * 40, "0" * 40))
head = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
orphan = subprocess.run(["git", "-C", repo, "commit-tree", "-m", "x", head + "^{tree}"], capture_output=True,
                        text=True).stdout.strip()
tries("not_ancestor", lambda: g.second_entry(orphan, orphan))
out["still_closed"] = not g.open_tables
parent = subprocess.run(["git", "-C", repo, "rev-parse", "HEAD~1"], capture_output=True, text=True).stdout.strip()
tries("not_the_pin", lambda: g.second_entry(parent, head))
out["still_closed_2"] = not g.open_tables
tries("second_entry", lambda: g.second_entry(parent, parent))
tries("open_after", lambda: open(table, "rb").close())
print(json.dumps(out))
"""


PREPARE_SCRIPT = r"""
import importlib.util, sys
spec = importlib.util.spec_from_file_location("a1", sys.argv[1]); A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)
A.prepare()
try:
    A.prepare()
    print("ran")
except A.Refusal as e:
    print("refused: " + str(e))
"""


class Controls(unittest.TestCase):
    def test_prepare_runs_once(self):
        p = subprocess.run([sys.executable, "-I", "-B", "-c", PREPARE_SCRIPT, str(MOD)], capture_output=True, text=True,
                           timeout=300, env=dict(os.environ))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(p.stdout.strip().splitlines()[-1].startswith("refused: prepare() has already run"), p.stdout)

    def test_c_blind(self):
        self.assertEqual(A.c_blind(), {"bound_texts": 2})
        rel = next(iter(A.BOUND))
        with mock.patch.dict(A.BOUND, {rel: "0" * 64}):
            with self.assertRaisesRegex(A.Refusal, "C-BLIND"):
                A.c_blind()

    def test_every_tracked_copy_of_a_table_has_a_guarded_name(self):
        """Independent of the basename rule: every tracked .npz with a table's size is hashed, and each file whose
        sha256 is a table's must carry one of TABLE_NAMES."""
        import hashlib
        files = subprocess.run(["git", "-C", str(REPO), "ls-files", "*.npz"], capture_output=True, text=True,
                               check=True).stdout.split()
        sizes = {1_068_642}
        for f in files:
            p = REPO / f
            if p.name in A.TABLE_NAMES and p.is_file():
                sizes.add(p.stat().st_size)
        found = []
        for f in files:
            p = REPO / f
            if p.is_file() and p.stat().st_size in sizes:
                if hashlib.sha256(p.read_bytes()).hexdigest() in A.TABLE_SHA256:
                    found.append(f)
                    self.assertIn(p.name, A.TABLE_NAMES, f)
        self.assertGreaterEqual(len(found), 2)
        self.assertEqual({hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in found}, set(A.TABLE_SHA256))

    def test_c_allow_primary_refuses_second_entry_needs_an_ancestor_commit(self):
        import json
        table = REPO / "docs/orchestration/state/ben-b-20261124/selection-20261124/record/selection/fd_f0b_experiments.npz"
        p = subprocess.run([sys.executable, "-I", "-B", "-c", CALLOW_SCRIPT, str(MOD), str(table), str(REPO)],
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr)
        out = json.loads(p.stdout.strip().splitlines()[-1])
        self.assertEqual(out["primary_open"], "refused")
        self.assertTrue(out["bad_hex"].startswith("refusal: C-ALLOW"), out)
        self.assertTrue(out["absent_commit"].startswith("refusal: C-ALLOW"), out)
        self.assertTrue(out["not_ancestor"].startswith("refusal: C-ALLOW"), out)
        self.assertTrue(out["still_closed"])
        self.assertTrue(out["not_the_pin"].startswith("refusal: C-ALLOW") and "freeze commit" in out["not_the_pin"], out)
        self.assertTrue(out["still_closed_2"])
        self.assertEqual((out["second_entry"], out["open_after"]), ("allowed", "allowed"))

    def test_ut_stop_refuses_a_nonfinite_cell(self):
        """read a1-2 8j: U·T must be finite as well as positive (an inf cell would pass "> 0" alone)."""
        U = np.zeros((16, 32))
        U[np.arange(16), np.arange(16) * 2] = 1.0
        x = np.ones(32)
        np.testing.assert_array_equal(A.ut_stop(U, x, "W1", "all", 4_806_000), np.ones(16))
        U[3, 6] = 10.0
        x[6] = 1e308                                   # cell 3 overflows to +inf, which "> 0" alone would pass
        with np.errstate(over="ignore"):
            must_refuse(self, r"cells \[3\]$", A.ut_stop, U, x, "W1", "all", 4_806_000)

    def test_c_sign(self):
        rng = np.random.default_rng(3)
        UT = rng.uniform(1, 2, (10, 16))
        X0 = UT * rng.uniform(0.9, 1.1, (10, 16))
        Xk = X0 * rng.uniform(0.95, 1.05, (10, 16))
        X_Tk = rng.uniform(1, 2, 16)
        r = (X0 - UT) / X_Tk
        self.assertEqual(A.c_sign(Xk, X0, UT, X_Tk, r)["verdict"], "PASS")
        bad = r.copy()
        bad[3, 4] *= 1 + 1e-11
        res = A.c_sign(Xk, X0, UT, X_Tk, bad)
        self.assertEqual((res["verdict"], res["cells"]), ("INVALID", 1))
        neg = X0.copy()
        neg[0, 0] = -Xk[0, 0]
        self.assertEqual(A.c_sign(Xk, neg, UT, X_Tk, r)["reason"], "1 + sigma <= 0")
        nan = r.copy()
        nan[1, 1] = np.nan
        self.assertEqual(A.c_sign(Xk, X0, UT, X_Tk, nan)["reason"], "a non-finite operand")
        zero = X_Tk.copy()
        zero[2] = 0.0                                  # read a1-1: X_Tk = 0 gave lhs = inf and a false PASS
        self.assertEqual(A.c_sign(Xk, X0, UT, zero, r)["reason"], "UT or X_Tk is not positive")
        self.assertEqual(A.c_sign(Xk, X0, -UT, X_Tk, r)["reason"], "UT or X_Tk is not positive")
        self.assertEqual(no_raise(self, A.c_sign, Xk[:5], X0, UT, X_Tk, r)["reason"], "the operands' shapes disagree")
        X00 = X0.copy()
        X00[2, 3] = 0.0                                # read a1-2 7e: sigma = X_k/0 is not finite
        self.assertEqual(A.c_sign(Xk, X00, UT, X_Tk, r)["reason"], "a non-finite sigma or rho")
        r0 = r.copy()
        r0[4, 4] = 0.0                                 # a stored zero: the A0 floor (1e-15 max|r|) applies
        X0z = X0.copy()
        X0z[4, 4] = UT[4, 4]                           # so lhs is exactly 0 in that cell
        self.assertEqual(A.c_sign(Xk, X0z, UT, X_Tk, r0)["verdict"], "PASS")
        # the floor itself (read a1-2, Sonnet): a stored zero whose lhs is a small nonzero passes only through
        # 1e-15 max|r|. One cell with r ~ 1e6 puts the floor (~1e-9) far above round-off; the stored r elsewhere is
        # the lhs computed exactly as c_sign computes it. Half the floor PASSes, twice the floor misses; with the
        # floor off, both miss.
        def lhs_of(X0_):
            sigma = Xk / X0_ - 1.0
            rho = Xk / UT - 1.0
            return (UT / X_Tk) * ((1.0 + rho) / (1.0 + sigma) - 1.0)
        big = X0.copy()
        big[9, 9] = UT[9, 9] + 1e6 * X_Tk[9]
        fl = 1e-15 * float(np.max(np.abs(lhs_of(big))))     # the ruling's 1e-15, not the module constant
        self.assertGreater(fl, 1e-10)
        for f, want in ((0.5, "PASS"), (2.0, "INVALID")):
            X0f = big.copy()
            X0f[4, 4] = UT[4, 4] + f * fl * X_Tk[4]
            stored = lhs_of(X0f)
            self.assertTrue(0.25 * f * fl < abs(stored[4, 4]) < 4 * f * fl, (f, stored[4, 4], fl))
            stored[4, 4] = 0.0
            self.assertEqual(A.c_sign(Xk, X0f, UT, X_Tk, stored)["verdict"], want, f)
        # finite, positive operands whose UT/X_Tk overflows: lhs = -inf, which must not compare as a pass
        ones = np.ones_like(UT)
        with np.errstate(over="ignore"):
            res = A.c_sign(ones, ones, np.full_like(UT, 1e308), np.full(16, 1e-308), np.zeros_like(UT))
        self.assertEqual(res["reason"], "a non-finite lhs")


if __name__ == "__main__":
    unittest.main(verbosity=2)
