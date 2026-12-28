#!/usr/bin/env python3
"""Tests of the step (iv) T1 manifest (fs4t1_manifest.py) and readout (fs4t1_readout.py): W-T1e.

STEP4-T1-INTERFACE-SPEC.md §7 test 3 (step (iii)'s credit) and test 5 (G4(c)'s set), and the readout's G3/G4 rules.
The products are stand-ins written with the bound writers' meta layouts, built on T0's test fixtures
(tests/test_fs4_readout.py, imported, not changed). T0's manifest and readout are built from T0's own template by
T0's own code, so T1 reads real T0 outputs of the stand-ins. No unfold runs here.

    python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4t1_readout.py
"""
import functools
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for p in (str(ND), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import estimator_stability_analyze as esa  # noqa: E402
import fs4_manifest as M  # noqa: E402
import fs4_t0_entry as T0E  # noqa: E402
import fs4_readout as R  # noqa: E402
import fs4t1_manifest as T  # noqa: E402
import fs4t1_readout as Rd  # noqa: E402
import s5e_analyze_candidate as sac  # noqa: E402
import test_fs4_readout as T0T  # noqa: E402

probe = esa.probe
K = np.arange(T0T.NCELL)
X0 = T0T.X0
CODE = Rd.bound_code(REPO)
O3 = {"lightgbm": "4.6.0", "receipt": "docs/x/tests_lightgbm.txt", "receipt_sha256": "e" * 64}
ROLES4 = T.EDGE_ROLES
CREDIT = [T.s_name(s) for s in T.CREDIT_SEEDS]
JIT_NAMES = [T.s_name(s) for s in (None,) + probe.JITTER_SEEDS]
AMENDMENT = json.loads((REPO / Rd.AMENDMENT3).read_text())
DIAG = json.loads((REPO / R.DIAG_RECEIPT).read_text())
STEP3_READ = {"outcome": {"outcome": "OPTION B"}, "statistics": {"S3": {"median": 0.784, "max": 6.06}}}
h = T0T.h
# step (iii)'s root is named by absolute path inside the products (the reused set's edges): one fixed link per process,
# re-pointed at each test's private copy, keeps those strings equal across copies.
STEP3_LINK = Path(tempfile.gettempdir()) / f"fs4t1-step3-{os.getpid()}"
# the T1 root as the entry's resolve() names it inside meta["fs4"]["edges"]: absolute, here through a second link that
# is re-pointed the same way (the manifest compares the two by their resolved paths)
ROOT_LINK = Path(tempfile.gettempdir()) / f"fs4t1-root-{os.getpid()}"


def point(link: Path, real: Path) -> Path:
    if link.is_symlink():
        link.unlink()
    link.symlink_to(real, target_is_directory=True)
    return link


def point_step3(real: Path) -> Path:
    return point(STEP3_LINK, real)


# ------------------------------------------------------------------------------------------------ the members
def member_of(family, name):
    """The member key of a row: S is one member; nominal and A7_mnvtune are one closure; each C3 seed its own."""
    if family == "S":
        return "S"
    if family == "B":
        return "B-nominal" if name in M.DETERMINISM_PAIR else f"B-{name}"
    return "E" if family == "E" else f"C3-{name}"


def member_parts(key):
    sim = {r: h(f"{key}-sim-{r}") for r in ROLES4}
    return sim, h(f"{key}-obs")


def member_digest(key):
    return T.member_digest(*member_parts(key))


def member_inputs(key):
    if key == "S":
        return {"npz_sha256": T0T.NPZ_SHA, "bkg_sha256": T0T.BKG_SHA, "pseudo_seed": probe.STABILITY_PSEUDO_SEED,
                "truth": probe.STABILITY_TRUTH["truth"]}
    seed = int(key[4:]) if key.startswith("C3-s") else probe.CLOSURE_SEED
    return {"npz_sha256": T0T.NPZ_SHA, "bkg_sha256": T0T.BKG_SHA, "pseudo_seed": seed}


def write_set(d: Path, key: str, reused: bool) -> str:
    """One member's edges directory (E1's four role files and INDEX.json); returns INDEX.json's sha256."""
    d.mkdir(parents=True, exist_ok=True)
    sim, _ = member_parts(key)
    roles = {}
    for r in (T.LOOP_ROLES if key == "E" else ROLES4):
        body = json.dumps({"edges": [[0.0, 1.0]] * 5, "member": key, "role": r}).encode()
        (d / f"E1_{r}.json").write_bytes(body)
        roles[r] = {"file": f"E1_{r}.json", "sha256": M.sha256_bytes(body), "features": [],
                    "reference": {"rule": "r", "n_rows": 10, "sha256_float64": sim[r]}}
    index = {"schema": T.INDEX_SCHEMA, "variant": T.INDEX_VARIANT, "K": 1e-35, "placement": "simulation",
             "sets": {"E1": {"max_bin": 255, "offset": 0.0, "roles": roles},
                      "E2": {"max_bin": 255, "offset": 0.5, "roles": {}}},
             "inputs": member_inputs(key)}
    if not reused:
        index.update(member=member_digest(key), sim=sim, obs=member_parts(key)[1])
    if key == "E":  # spec erratum 1: E_sig's ref role has no reference population
        index["roles_not_fitted"] = {"ref": T.ESIG_REF}
    data = json.dumps(index).encode()
    (d / "INDEX.json").write_bytes(data)
    return M.sha256_bytes(data)


# -------------------------------------------------------------------------------------------- the products
def gates(seed):
    return {"J": True, "G2": True, "G3": True, "identity": True}


def pilot_fb(seed, index_sha):
    return {"schema": "pilot-fb/1", "set": "E1", "jitter_seed": seed, "edges_index_sha256": index_sha,
            "code_sha256": {k: CODE[k] for k in Rd.BOUND_CODE}, "gates_pass": gates(seed), "gate_seconds": 151.25}


def pfb_s(seed):
    return {"schema": Rd.WITNESS_SCHEMA, "variant": Rd.WITNESS_VARIANT, "set": "E1", "jitter_seed": seed,
            "z": {"pass": True, "outcome": None, "missing_roles": [], "fits": []},
            "d_strad": {"potential": {"clf1": 0}, "realized": None if seed is None else {"clf1": 0}}, "o3": O3,
            "code_sha256": {"fb_pilot_s.py": CODE["fb_pilot_s.py"]}}


def gates_t1(seed, signal_only):
    """fs4_t1_entry.gates_t1's record: the bound gates, the roles missing from the four, erratum E1's acceptance."""
    erratum = {"rule": "T1 erratum E1", "problems": [], "ref": T.ESIG_REF, "accepted": True} if signal_only else None
    return {"bound": {**gates(seed), "z": True}, "missing_roles": ["ref"] if signal_only else [], "erratum_e1": erratum,
            "pass": True}


def task_of(cell, family, name, witness=False):
    return f"fs4t1_{cell}_{family}_{name}" + ("_w" if witness else "")


def fs4_t1(cell, B, family, key, edges, index_sha, signal_only=False, task_id=None, seed=None):
    entry = M.ENTRY_OF[family]
    return {"schema": T.PRODUCT_SCHEMA, "install": B, "install_calls": 1, "entry": entry, "signal_only": signal_only,
            "refine_fits": [] if signal_only else [{**T0T.REFINE[B], "random_state": 45}],
            "opened": [T0T.PINNED[0], T0T.PINNED[1]] if family in ("B", "E") else [],
            "opened_roots": {"bank": T0T.BANK, "detector_dir": T0T.DET, "ratios": T0T.RATIOS},
            "code_sha256": {"fs4_t0_entry.py": h("entry")},
            "cell": f"T1,{B}", "chain": T.CHAIN_OF[family], "task_id": task_id, "member": member_digest(key),
            "edges": edges, "edges_index_sha256": index_sha, "gates_t1": gates_t1(seed, signal_only)}


def save_with_sidecar(path: Path, arrays: dict, meta: dict, sidecar=True) -> None:
    T0T.save(path, arrays, meta)
    if sidecar:
        write_sidecar(path, meta)


def write_sidecar(path: Path, meta: dict) -> None:
    blk = meta["pilot_fb"]
    side = {**blk, "product": path.name, "product_sha256": M.sha256_bytes(path.read_bytes()),
            "gates": {g: {"pass": v} for g, v in blk["gates_pass"].items()}}
    Path(T.sidecar_of(str(path))).write_text(json.dumps(side))


def s_arrays(B, seed):
    amp = 1e-6 if B == "R" else 0.08
    return {"xsec_flat": T0T.s_array(B, seed, amp), "shape": np.array([T0T.NCELL]), "xtrue_flat": X0.copy()}


def c3_t1_array(B, seed):
    return X0 * (1.0 + 0.001 * (-1) ** (seed % 2)) * (1.03 if B == "B0" else 1.0)


def step3_meta(seed, index_sha):
    m = T0T.s_meta("R", seed)
    m.update(slurm_job="62950872", slurm_step="0", pilot_fb=pilot_fb(seed, index_sha), pfb_s=pfb_s(seed))
    return m


def t1_rel(cell, family, name, witness=False):
    return f"runs/{cell}/witness/S/base.npz" if witness else f"runs/{cell}/{family}/{name}.npz"


# -------------------------------------------------------------------------------------------- the template
class _Cleanups:
    def __init__(self):
        self.calls = []

    def addCleanup(self, fn, *a):
        self.calls.append((fn, a))


_T, _CLEAN = None, None


def build_template():
    """T0's world (a T0 test fixture), T0's manifest and readout from T0's code, then the T1 world beside it."""
    global _CLEAN
    _CLEAN = _Cleanups()
    f0 = T0T.Fx(_CLEAN)
    base = f0.base
    t0m = f0.manifest()
    (base / "t0-manifest.json").write_text(json.dumps(t0m))
    with mock.patch.object(esa, "functionals", lambda contract: (T0T.U_SMALL, list(T0T.NAMES))), \
            mock.patch.object(esa, "cell_matrix", lambda h2: T0T.M16_SMALL):
        t0r = R.t0(t0m, T0T.staged(), REPO, esa, {}, T0T.SIGMA_RECEIPT, "h2", DIAG,
                   json.loads((REPO / R.FD_READOUT).read_text()))
    assert t0r["verdict"] == "T0-READ", t0r.get("why")
    t0r.update(schema=R.SCHEMA, mode="t0", manifest={"sha256": M.sha256_bytes((base / "t0-manifest.json").read_bytes())})
    t0r.pop("rc")
    (base / "t0-readout.json").write_text(json.dumps(t0r))

    (base / "step3").mkdir()
    step3, t1 = point_step3(base / "step3"), base / "t1"
    t1.mkdir()
    root_link = point(ROOT_LINK, t1)
    s3_index = write_set(step3 / "edges", "S", reused=True)
    for seed in T.CREDIT_SEEDS:
        save_with_sidecar(step3 / T.step3_rel(seed), s_arrays("R", seed), step3_meta(seed, s3_index))
    index = {"S": s3_index}
    for key in sorted({member_of(f, n) for f, n in [("B", c) for c in T0T.CLOSURES] + [("E", "E_sig")]
                       + [("C3", f"s{s}") for s in M.C3_SEEDS]}):
        index[key] = write_set(t1 / "edges" / key, key, reused=False)

    def edges_of(key):
        return str(step3 / "edges") if key == "S" else f"edges/{key}"

    def block_edges(key):  # as the entry writes it: the set's directory, absolute
        return str(step3 / "edges") if key == "S" else f"{root_link}/edges/{key}"

    def put(cell, family, name, witness=False):
        B = T.CELLS[cell][1]
        key = member_of(family, name)
        if family == "S":
            seed = None if name == "base" else int(name[1:])
            arrays, meta = s_arrays(B, seed), T0T.s_meta(B, seed)
        elif family == "B":
            arrays, meta = {"xsec_flat": T0T.closure_array(B, name), "xtrue_flat": X0.copy()}, T0T.closure_meta(B, name)
        elif family == "E":
            arrays, meta = {"xsec_flat": X0.copy(), "xtrue_flat": X0.copy()}, T0T.closure_meta(B, "nominal", signal_only=True)
        else:
            seed = int(name[1:])
            arrays = {"xsec_flat": c3_t1_array(B, seed), "shape": np.array([T0T.NCELL]), "xtrue_flat": X0.copy()}
            meta = T0T.c3_meta(B, seed)
        seed = meta.get("jitter_seed")
        meta.update(slurm_job="63000001", fs4=fs4_t1(cell, B, family, key, block_edges(key), index[key], family == "E",
                                                     task_of(cell, family, name), seed),
                    pilot_fb=pilot_fb(seed, index[key]), pfb_s=pfb_s(seed))
        if witness:  # step (iii)'s base, rerun at the T1 code: other run fields and timings
            meta = step3_meta(None, index["S"])
            meta.update(slurm_job="63000002", seconds_unfold=377.5,
                        fs4=fs4_t1(cell, B, family, key, block_edges(key), index[key], False, task_of(cell, family, name, True)))
            meta["refinement"]["seconds"] = 9.5
            meta["pilot_fb"]["gate_seconds"] = 160.0
        save_with_sidecar(t1 / t1_rel(cell, family, name, witness), arrays, meta)

    for cell in T.CELLS:
        for name in JIT_NAMES:
            put(cell, "S", name)
        for name in T0T.CLOSURES:
            put(cell, "B", name)
        for seed in M.C3_SEEDS:
            put(cell, "C3", f"s{seed}")
        put(cell, "E", "E_sig")
    put("T1R", "S", "base", witness=True)

    members = {"schema": T.MEMBERS_SCHEMA, "members": {}, "rows": {}}
    for key, sha in index.items():
        sim, obs = member_parts(key)
        members["members"][member_digest(key)] = {"edges": edges_of(key), "index_sha256": sha, "sim": sim, "obs": obs,
                                                  "reused_from": str(step3 / "edges") if key == "S" else None}
    (t1 / "members-all.json").write_text(json.dumps(members))

    sig_dir = base / "sigma"
    for b in range(1, 101):
        T0T.save(sig_dir / f"boot_b{b}.npz", {"xsec_flat": X0 * (1.0 + 0.01 * np.sin(b * (K + 1)))}, {"boot": b})
    sig, reps = sac.sigma_from(sig_dir, T0T.U_SMALL, 1, 100)
    receipt = {"functional_names": list(T0T.NAMES), "sigma_rel_pct": (100 * sig / np.abs(reps.mean(0))).tolist(),
               "A1": {"n_abs_t_gt_crit": 0, "n_pull_and_t": 0, "pass": True}}
    (base / "sigma-receipt.json").write_text(json.dumps(receipt))
    write_sums(base)
    return base


def write_sums(base: Path) -> None:
    s3 = (base / "step3").resolve()
    lines = [f"{M.sha256_bytes(p.read_bytes())}  {p.relative_to(s3).as_posix()}" for p in sorted(s3.rglob("*")) if p.is_file()]
    p = base / "repo" / T.STEP3_SUMS
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n")


def setUpModule():
    global _T
    T0T.setUpModule()
    _T = build_template()


def tearDownModule():
    for fn, a in _CLEAN.calls:
        fn(*a)
    T0T.tearDownModule()
    for link in (STEP3_LINK, ROOT_LINK):
        if link.is_symlink():
            link.unlink()


class Fx:
    """A private copy of the template (product files hard-linked; ``change`` unlinks before writing)."""

    def __init__(self, case):
        tmp = tempfile.TemporaryDirectory(prefix="fs4t1")
        case.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "fx"
        shutil.copytree(_T, self.base, copy_function=T0T.link_products)
        self.t1, self.repo = self.base / "t1", self.base / "repo"
        self.step3 = point_step3(self.base / "step3")
        point(ROOT_LINK, self.t1)
        self.members = json.loads((self.t1 / "members-all.json").read_text())
        self.t0m = json.loads((self.base / "t0-manifest.json").read_text())
        self.t0r = json.loads((self.base / "t0-readout.json").read_text())
        self.receipt = json.loads((self.base / "sigma-receipt.json").read_text())

    def patches(self):
        sums = self.repo / T.STEP3_SUMS
        sums_sha = M.sha256_bytes(sums.read_bytes()) if sums.is_file() else "0" * 64
        return [mock.patch.object(T, "STEP3_ROOT", str(self.step3)),
                mock.patch.object(T, "STEP3_EDGES", str(self.step3 / "edges")),
                mock.patch.object(T, "STEP3_SUMS_SHA256", sums_sha)]

    def new(self, cell, family, name, witness=False) -> Path:
        return self.t1 / t1_rel(cell, family, name, witness)

    def credited(self, name) -> Path:
        return self.step3 / T.step3_rel(None if name == "base" else int(name[1:]))

    def change(self, path: Path, meta=None, arrays=None, sidecar=True) -> None:
        a, m = T0T.load(path)
        if meta:
            meta(m)
        if arrays:
            arrays(a)
        path.unlink()
        T0T.save(path, a, m)
        side = Path(T.sidecar_of(str(path)))
        if sidecar and side.exists():
            side.unlink()
            write_sidecar(path, m)

    def resum(self):
        write_sums(self.base)

    def lines(self, credit=True, witness=True, drop=(), extra=()):
        out = []

        def add(cell, family, name, w=False):
            if (cell, family, name, w) in drop:
                return
            key = member_of(family, name)
            d = member_digest(key)
            edges = self.members["members"][d]["edges"]
            role = "witness" if w else "E_bkg" if (family, name) == ("B", "nominal") else "E_sig" if family == "E" else ""
            task = task_of(cell, family, name, w)
            reuses = f"{self.step3}/{T.step3_rel(None)}" if w else ""
            out.append("\t".join([cell, family, name, role, task, t1_rel(cell, family, name, w), reuses, d, edges]))

        for cell in T.CELLS:
            for name in JIT_NAMES:
                if cell == "T1R" and credit and name in CREDIT:
                    continue
                add(cell, "S", name)
            for name in T0T.CLOSURES:
                add(cell, "B", name)
            for seed in M.C3_SEEDS:
                add(cell, "C3", f"s{seed}")
            add(cell, "E", "E_sig")
        if witness:
            add("T1R", "S", "base", True)
        return out + list(extra)

    def products_file(self, **kw) -> Path:
        p = self.t1 / "products.tsv"
        p.write_text("# T1\n" + "\n".join(self.lines(**kw)) + "\n")
        return p

    def members_file(self, products: Path, edit=None) -> Path:
        doc = json.loads(json.dumps(self.members))
        doc["rows"] = {line.split("\t")[4]: line.split("\t")[7] for line in products.read_text().splitlines()
                       if line and not line.startswith("#")}
        if not any(line.startswith("T1R\tS\tj1\t") for line in products.read_text().splitlines()):
            # the real file maps the whole queue: beside the main list's 202 rows, the 20 fallback rows
            doc["rows"].update({t: member_digest("S") for t in T.FALLBACK_TASKS})
        if edit:
            edit(doc)
        p = self.t1 / "members.json"
        p.write_text(json.dumps(doc))
        return p

    def manifest(self, members_edit=None, **kw) -> dict:
        with ExitStack() as st:
            for p in self.patches():
                st.enter_context(p)
            prod = self.products_file(**kw)
            products = T.read_products(prod)
            return T.build(self.t1, products, self.members_file(prod, members_edit), self.t0m, self.repo,
                           fd_root=str(self.base / "fd"))

    def readout(self, man=None, t0r=None, receipt=None, sigma_dir=None, o3=O3, **kw) -> dict:
        man = man if man is not None else self.manifest(**kw)
        man.setdefault("t0_manifest", {"sha256": self.t0r["manifest"]["sha256"]})
        with mock.patch.object(esa, "functionals", lambda contract: (T0T.U_SMALL, list(T0T.NAMES))), \
                mock.patch.object(esa, "cell_matrix", lambda h2: T0T.M16_SMALL):
            return Rd.t1(man, t0r or self.t0r, self.t0m, T0T.staged(), REPO, esa, sac, {}, receipt or self.receipt, "h2",
                         DIAG, AMENDMENT, STEP3_READ, sigma_dir=str(sigma_dir or self.base / "sigma"), code=CODE, o3_want=o3)


def row(man, cell, family, name, origin=None):
    return next(r for r in man["rows"] if r["key"] == [cell, family, name] and (origin is None or r["origin"] == origin))


class Base(unittest.TestCase):
    maxDiff = None

    def fx(self) -> Fx:
        return Fx(self)

    def built(self, man):
        self.assertEqual((man["verdict"], man["refusals"], man["missing"]), ("BUILT", [], []))


# ------------------------------------------------------------------------------------------------- the list
class L1List(Base):
    def test_a_seven_column_line_refuses(self):
        f = self.fx()
        p = f.t1 / "p.tsv"
        p.write_text("\t".join(["T1R", "S", "j21", "", "t", "runs/a.npz", ""]) + "\n")
        with self.assertRaisesRegex(M.Refusal, "7 columns, not 9"):
            T.read_products(p)

    def test_a_t0_cell_or_an_unknown_role_refuses(self):
        f = self.fx()
        good = f.lines()[0].split("\t")
        for i, bad in ((0, "T0R"), (3, "witness;E_bkg"), (7, "z" * 64), (8, "../x")):
            cols = list(good)
            cols[i] = bad
            p = f.t1 / "p.tsv"
            p.write_text("\t".join(cols) + "\n")
            with self.assertRaises(M.Refusal, msg=bad):
                T.read_products(p)

    def test_the_witness_is_only_the_t1r_s_base_rerunning_step3s_base(self):
        f = self.fx()
        w = [ln for ln in f.lines() if "\twitness\t" in ln][0].split("\t")
        for i, bad in ((2, "j21"), (6, "/elsewhere/pfb_E1_b-_j-.npz")):
            cols = list(w)
            cols[i] = bad
            p = f.t1 / "p.tsv"
            p.write_text("\t".join(cols) + "\n")
            with ExitStack() as st:
                for q in f.patches():
                    st.enter_context(q)
                with self.assertRaisesRegex(M.Refusal, "the one witness"):
                    T.read_products(p)

    def test_a_duplicate_task_refuses(self):
        f = self.fx()
        lines = f.lines()
        cols = lines[0].split("\t")
        cols[2], cols[5] = "j99", "runs/T1R/S/j99.npz"  # another product, the same task id
        p = f.t1 / "p.tsv"
        p.write_text("\n".join(lines + ["\t".join(cols)]) + "\n")
        with ExitStack() as st:
            for q in f.patches():
                st.enter_context(q)
            with self.assertRaisesRegex(M.Refusal, "listed twice"):
                T.read_products(p)


# --------------------------------------------------------------------------------------------- the members
class L2Members(Base):
    def test_the_template_builds_and_credits(self):
        man = self.fx().manifest()
        self.built(man)
        self.assertEqual(man["credit"]["credited"], True)
        self.assertEqual(man["credit"]["why"], [])
        self.assertEqual(man["counts"], {c: {"S": 52, "B": 18, "C3": 40, "E": 1} for c in T.CELLS})
        self.assertEqual(sum(1 for r in man["rows"] if r["origin"] == "credited"), 21)
        self.assertEqual(len(man["t0_pairs"]), 2 * 111)
        self.assertTrue(all(p["match"] for p in man["t0_pairs"] + man["pairs"]))

    def test_a_member_digest_not_of_its_parts_refuses(self):
        d = member_digest("E")
        man = self.fx().manifest(members_edit=lambda doc: doc["members"][d]["sim"].update(clf1="0" * 64))
        self.assertTrue(any("not sha256 of its sim and obs" in r for r in man["refusals"]), man["refusals"])

    def test_an_index_at_another_sha_refuses(self):
        d = member_digest("C3-s800003")
        man = self.fx().manifest(members_edit=lambda doc: doc["members"][d].update(index_sha256="1" * 64))
        self.assertTrue(any("not at the sha256 members.json records" in r for r in man["refusals"]), man["refusals"])

    def test_a_role_reference_that_is_not_the_members_sim_refuses(self):
        f = self.fx()
        p = f.t1 / "edges" / "E" / "INDEX.json"
        idx = json.loads(p.read_text())
        idx["sets"]["E1"]["roles"]["reg"]["reference"]["sha256_float64"] = "2" * 64
        p.unlink()
        p.write_text(json.dumps(idx))
        d = member_digest("E")
        sha = M.sha256_bytes(p.read_bytes())
        man = f.manifest(members_edit=lambda doc: doc["members"][d].update(index_sha256=sha))
        self.assertTrue(any("reference digest is not the member's sim" in r for r in man["refusals"]), man["refusals"])

    def test_an_edge_file_not_at_its_recorded_sha_refuses(self):
        f = self.fx()
        (f.t1 / "edges" / "B-A7_gibuu" / "E1_clf2.json").write_text("{}")
        man = f.manifest()
        self.assertTrue(any("E1_clf2.json is not the file INDEX.json records" in r for r in man["refusals"]), man["refusals"])

    def test_a_rebuilt_index_must_name_its_member_and_hold_e1_at_255_and_0(self):
        f = self.fx()
        p = f.t1 / "edges" / "E" / "INDEX.json"
        for edit, want in ((lambda i: i.pop("member"), "rebuilt set's INDEX names member"),
                           (lambda i: i["sets"]["E1"].update(offset=0), "offset is 0, not 0.0"),
                           (lambda i: i["sets"]["E1"].update(max_bin=127), "max_bin is 127")):
            idx = json.loads((_T / "t1" / "edges" / "E" / "INDEX.json").read_text())
            edit(idx)
            p.unlink()
            p.write_text(json.dumps(idx))
            sha = M.sha256_bytes(p.read_bytes())
            d = member_digest("E")
            man = f.manifest(members_edit=lambda doc: doc["members"][d].update(index_sha256=sha))
            self.assertTrue(any(want in r for r in man["refusals"]), (want, man["refusals"]))

    def test_a_reused_set_must_be_step3s_in_place(self):
        d = member_digest("S")
        man = self.fx().manifest(members_edit=lambda doc: doc["members"][d].update(reused_from="/elsewhere/edges"))
        self.assertTrue(any("step (iii)'s, in place" in r for r in man["refusals"]), man["refusals"])

    def test_a_row_whose_inputs_are_not_its_member_indexs_refuses(self):
        f = self.fx()
        f.change(f.new("T1B0", "C3", "s800007"), meta=lambda m: m.update(input_npz_sha256="9" * 64))
        man = f.manifest()
        self.assertTrue(any("C3/s800007: its inputs ['npz_sha256']" in r for r in man["refusals"]), man["refusals"])

    def test_the_s_family_is_one_member(self):
        f = self.fx()
        lines = f.lines()
        i = next(k for k, ln in enumerate(lines) if ln.startswith("T1B0\tS\tj7\t"))
        cols = lines[i].split("\t")
        cols[7] = member_digest("E")
        cols[8] = "edges/E"
        lines[i] = "\t".join(cols)
        p = f.t1 / "products.tsv"
        p.write_text("\n".join(lines) + "\n")
        with ExitStack() as st:
            for q in f.patches():
                st.enter_context(q)
            man = T.build(f.t1, T.read_products(p), f.members_file(p), f.t0m, f.repo, fd_root=str(f.base / "fd"))
        self.assertTrue(any("the S family is one member" in r for r in man["refusals"]), man["refusals"])

    def test_the_fs4_block_must_name_the_rows_member_and_chain(self):
        for key, val in (("member", "3" * 64), ("chain", "s5e_candidate"), ("cell", "T1R"), ("edges_index_sha256", "4" * 64)):
            g = self.fx()
            g.change(g.new("T1B0", "B", "A7_gibuu"), meta=lambda m, k=key, v=val: m["fs4"].update({k: v}))
            man = g.manifest()
            self.assertTrue(any("T1B0/B/A7_gibuu: the fs4 block's" in r and key in r for r in man["refusals"]), (key, man["refusals"]))


# ------------------------------------------------------------------------------------- §7 test 3: the credit
class L3Credit(Base):
    def not_credited(self, man, why):
        self.assertEqual((man["verdict"], man["credit"]["credited"], man["credit"]["fallback_required"]),
                         ("BUILT", False, True), man["refusals"])
        self.assertTrue(any(why in w for w in man["credit"]["why"]), man["credit"]["why"])

    def test_the_jitter_definition_is_shown_per_seed(self):
        man = self.fx().manifest()
        seeds = man["credit"]["seeds"]
        self.assertEqual(sorted(seeds), sorted(CREDIT))
        for name, rec in seeds.items():
            jd = rec["jitter_definition"]
            self.assertEqual((jd["equal"], jd["differ"]), (True, []))
            self.assertEqual(sorted(jd["step3"]), sorted(T.JITTER_FIELDS))
            self.assertEqual(jd["step3"], jd["fd_stab"])
            self.assertEqual(jd["step3"]["jitter_seed"], None if name == "base" else int(name[1:]))
            self.assertTrue(jd["fd_stab_path"].endswith(f"stab_control_b-_j{'-' if name == 'base' else name[1:]}.npz"))

    def test_a_jitter_code_digest_that_differs_from_fd_stabs_blocks_the_credit(self):
        for field in ("s5e_trace.py", "s5p_numerics.py"):
            f = self.fx()
            f.change(f.credited("j5"), meta=lambda m, k=field: m["code_sha256"].update({k: h("another jitter code")}))
            f.resum()
            man = f.manifest()
            self.not_credited(man, "jitter definition not shown equal to FD-STAB's: ['j5']")
            self.assertEqual(man["credit"]["seeds"]["j5"]["jitter_definition"]["differ"], [f"code_sha256.{field}"])

    def test_a_jitter_mode_or_coords_change_blocks_the_credit_by_the_jitter_check(self):
        for key, val in (("jitter_mode", "plain"), ("coords", "float32")):
            f = self.fx()
            f.change(f.credited("j9"), meta=lambda m, k=key, v=val: m.update({k: v}))
            f.resum()
            man = f.manifest()
            self.assertEqual(man["credit"]["seeds"]["j9"]["jitter_definition"]["differ"], [key])
            self.assertFalse(man["credit"]["credited"])

    def test_a_product_not_at_its_sums_line_blocks_the_credit(self):
        f = self.fx()
        f.change(f.credited("j12"), meta=lambda m: m.update(note="rewritten"), sidecar=False)  # its sidecar still pinned
        man = f.manifest()
        self.not_credited(man, "not the committed SUMS line: ['j12']")

    def test_a_sidecar_not_at_its_sums_line_blocks_the_credit(self):
        f = self.fx()
        side = Path(T.sidecar_of(str(f.credited("j3"))))
        data = side.read_text()
        side.unlink()
        side.write_text(data + " ")
        self.not_credited(f.manifest(), "['j3']")

    def test_a_missing_credited_product_is_a_failed_credit_not_a_gap(self):
        f = self.fx()
        f.credited("j20").unlink()
        man = f.manifest()
        self.not_credited(man, "j20: missing")
        self.assertEqual(man["missing"], [])

    def test_a_witness_that_differs_in_an_array_blocks_the_credit(self):
        f = self.fx()
        f.change(f.new("T1R", "S", "base", witness=True), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * (1 + 1e-15)))
        man = f.manifest()
        self.not_credited(man, "the witness is not equal to step (iii)'s base")
        self.assertEqual(man["credit"]["witness"]["arrays_differ"], ["xsec_flat"])

    def test_the_witness_meta_compare_excludes_only_q2_the_timing_keys_and_fs4(self):
        man = self.fx().manifest()
        w = man["credit"]["witness"]
        self.assertEqual((w["equal"], w["meta_differ"], w["reused_is_pinned"]), (True, [], True))
        self.assertIn("pilot_fb.gate_seconds", w["excluded"])
        self.assertIn("refinement.seconds", w["excluded"])
        self.assertIn("fs4", w["excluded"])
        for path, val in ((("pilot_fb", "edges_index_sha256"), "5" * 64),
                          (("estimator_params", "forcedbins_filename"), "/pscratch/other/edges/E1_clf1.json"),
                          (("pfb_s", "o3"), {"lightgbm": "4.5.0"}), (("code_sha256", "candidate"), "B0")):
            f = self.fx()

            def edit(m, p=path, v=val):
                m.setdefault(p[0], {})[p[1]] = v

            f.change(f.new("T1R", "S", "base", witness=True), meta=edit)
            man = f.manifest()
            if path == ("code_sha256", "candidate"):  # a row of the wrong cell refuses before any compare
                self.assertTrue(any("candidate is 'B0'" in r for r in man["refusals"]), man["refusals"])
                continue
            self.assertTrue(any(d.startswith(".".join(path)) for d in man["credit"]["witness"]["meta_differ"]), path)
            self.assertFalse(man["credit"]["credited"])

    def test_the_s_set_not_reused_in_place_blocks_the_credit(self):
        f = self.fx()
        d = member_digest("S")
        rebuilt = f.t1 / "edges" / "S"
        sha = write_set(rebuilt, "S", reused=False)
        lines = [ln.replace(str(f.step3 / "edges"), "edges/S") for ln in f.lines()]
        p = f.t1 / "products.tsv"
        p.write_text("\n".join(lines) + "\n")
        for cell in T.CELLS:  # the rows that trained on the rebuilt set record it
            for name in JIT_NAMES:
                if cell == "T1R" and name in CREDIT:
                    continue
                f.change(f.new(cell, "S", name), meta=lambda m: (m["fs4"].update(edges=f"{ROOT_LINK}/edges/S", edges_index_sha256=sha),
                                                                 m["pilot_fb"].update(edges_index_sha256=sha)))
        f.change(f.new("T1R", "S", "base", witness=True),
                 meta=lambda m: (m["fs4"].update(edges=f"{ROOT_LINK}/edges/S", edges_index_sha256=sha),
                                 m["pilot_fb"].update(edges_index_sha256=sha)))

        def edit(doc):
            doc["members"][d].update(edges="edges/S", index_sha256=sha, reused_from=None)

        with ExitStack() as st:
            for q in f.patches():
                st.enter_context(q)
            man = T.build(f.t1, T.read_products(p), f.members_file(p, edit), f.t0m, f.repo, fd_root=str(f.base / "fd"))
        self.not_credited(man, "not step (iii)'s set in place")

    def test_a_credited_row_that_does_not_pair_with_t1b0_blocks_the_credit(self):
        f = self.fx()
        f.change(f.credited("j14"), meta=lambda m: m.update(estimator_seed=43))
        f.resum()
        man = f.manifest()
        self.not_credited(man, "do not pair with (T1,B0)'s: ['j14']")
        self.not_credited(man, "j14: the credited row differs from T0R's in ['settings']")

    def test_the_fallback_reads_no_step3_product_and_takes_no_witness(self):
        f = self.fx()  # the template holds (T1,R) S products for all 52, so the fallback list has its 21 rows
        man = f.manifest(credit=False, witness=False)
        self.built(man)
        self.assertEqual((man["credit"]["source"], man["credit"]["credited"]), ("rerun", None))
        self.assertFalse(any(r["origin"] == "credited" for r in man["rows"]))
        man = f.manifest(credit=False, witness=True)
        self.assertTrue(any("the 222 line has no witness" in r for r in man["refusals"]), man["refusals"])
        man = f.manifest(credit=False, witness=False, drop={("T1R", "S", "j7", False)})
        self.assertTrue(any("T1R/S: 51 rows, not the declared 52" in r for r in man["refusals"]), man["refusals"])
        self.assertTrue(any("T1B0/S/j7: no (T1,R) partner" in r for r in man["refusals"]), man["refusals"])

    def test_without_the_committed_step3_sums_nothing_is_built(self):
        f = self.fx()
        (f.repo / T.STEP3_SUMS).unlink()
        with self.assertRaisesRegex(M.Refusal, "PR #1970"):
            f.manifest()

    def test_the_sums_file_is_held_to_its_sha(self):
        f = self.fx()
        p = f.repo / T.STEP3_SUMS
        p.write_text(p.read_text() + "\n")
        with ExitStack() as st:
            st.enter_context(mock.patch.object(T, "STEP3_ROOT", str(f.step3)))
            st.enter_context(mock.patch.object(T, "STEP3_EDGES", str(f.step3 / "edges")))
            st.enter_context(mock.patch.object(T, "STEP3_SUMS_SHA256", "0" * 64))
            with self.assertRaisesRegex(M.Refusal, "not the pinned file"):
                T.build(f.t1, T.read_products(f.products_file()), f.t1 / "members-all.json", f.t0m, f.repo)


# ------------------------------------------------------------------------------------------------- pairing
class L4Pairing(Base):
    def test_a_t1_row_that_differs_from_t0s_row_refuses(self):
        f = self.fx()
        f.change(f.new("T1B0", "B", "A7_gibuu"), meta=lambda m: m.update(split_key=1))
        f.change(f.new("T1R", "B", "A7_gibuu"), meta=lambda m: m.update(split_key=1))
        man = f.manifest()
        self.assertTrue(any("T-pair T1R/B/A7_gibuu" in r and "split" in r for r in man["refusals"]), man["refusals"])

    def test_the_t1_cells_rows_must_pair(self):
        f = self.fx()
        f.change(f.new("T1B0", "C3", "s800011"), meta=lambda m: m.update(permute_seed=3))
        man = f.manifest()
        self.assertTrue(any("pair C3/s800011: the T1 cells' rows differ in ['settings']" in r for r in man["refusals"]))

    def test_a_t0_manifest_that_is_not_built_refuses(self):
        f = self.fx()
        f.t0m["verdict"] = "INCOMPLETE"
        with self.assertRaisesRegex(M.Refusal, "BUILT full"):
            f.manifest()

    def test_a_missing_new_product_is_incomplete(self):
        f = self.fx()
        f.new("T1B0", "C3", "s800021").unlink()
        man = f.manifest()
        self.assertEqual(man["verdict"], "INCOMPLETE")
        self.assertEqual(len(man["missing"]), 1)


# -------------------------------------------------------------------------------------------- the readout
class L5Reading(Base):
    def test_the_template_reads_g4_pass(self):
        f = self.fx()
        out = f.readout()
        self.assertEqual((out["verdict"], out["rc"], out["route"]), ("G4-PASS", 0, "to G5"), out.get("why"))
        self.assertEqual({k: c["pass"] for k, c in out["checks"].items()}, {k: True for k in out["checks"]})
        self.assertEqual((out["g3"]["c"]["reading"], out["g4"]["a"]["reading"], out["g4"]["b"]["reading"],
                          out["g4"]["c"]["reading"]), ("PASS", "PASS", "PASS", "PASS"))
        self.assertEqual(out["g4"]["a"]["n_truths"], 17)
        self.assertEqual(out["g4"]["c"]["union_22"]["n"], 22)

    def test_g3c_is_the_bound_statistic_on_t1rs_52(self):
        f = self.fx()
        out = f.readout()
        base = T0T.s_array("R", None)
        rel = np.array([(T0T.U_SMALL @ T0T.s_array("R", j, 1e-6)) / (T0T.U_SMALL @ base) - 1.0 for j in probe.JITTER_SEEDS])
        sigma = np.asarray(f.receipt["sigma_rel_pct"]) / 100.0
        self.assertEqual(out["g3"]["c"]["stability"], {**esa.stability_stats(rel, sigma), "functionals_used": 153})

    def test_stability_set_checks_the_declared_input(self):
        man = self.fx().manifest()
        rows = Rd.cell_rows(man, "T1R", "S")
        for edit in (lambda r: r.update(pseudo_seed=990001), lambda r: r["settings"].update(bootstrap_seed=3),
                     lambda r: r["truth"].update(eavail_ratio_sha256="0" * 64)):
            bad = json.loads(json.dumps(rows))
            edit(bad[5])
            with self.assertRaises(R.Stop):
                Rd.stability_set(esa, bad)
        with self.assertRaisesRegex(R.Stop, "incomplete"):
            Rd.stability_set(esa, rows[:-1])

    def test_g3c_fails_when_t1r_jitters_move(self):
        f = self.fx()
        for name in ("j30", "j31", "j40"):
            f.change(f.new("T1R", "S", name), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * 1.5))
        out = f.readout()
        self.assertEqual((out["verdict"], out["rc"], out["route"]), ("G3-FAIL", 0, "C1 stops"))

    def test_g3b_comes_from_t0s_readout(self):
        f = self.fx()
        t0r = json.loads(json.dumps(f.t0r))
        t0r["g3b"]["informative"] = False
        t0r["verdict"] = "UNINFORMATIVE"
        out = f.readout(t0r=t0r)
        self.assertEqual((out["verdict"], out["rc"]), ("UNINFORMATIVE", 4))

    def test_a_t0_readout_of_another_manifest_stops(self):
        f = self.fx()
        man = f.manifest()
        man["t0_manifest"] = {"sha256": "6" * 64}
        out = f.readout(man=man)
        self.assertEqual(out["verdict"], "STOP")

    def test_g4a_fails_when_a_t1r_closure_is_worse(self):
        f = self.fx()
        f.change(f.new("T1R", "B", "A7_gibuu"), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * 1.2))
        f.change(f.new("T1B0", "B", "A7_gibuu"), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * 1.2))
        out = f.readout()
        self.assertEqual((out["verdict"], out["g4"]["a"]["not_no_worse"]), ("G4-FAIL-A", ["A7_gibuu"]))

    def test_g4a_uses_t0s_s_control_and_t1rs_own_cell_sd(self):
        f = self.fx()
        out = f.readout()
        self.assertEqual(out["g4"]["a"]["s_control"], f.t0r["s_control"]["T0R"])
        base = T0T.s_array("R", None)
        sd = esa.cell_sd(T0T.M16_SMALL @ base, [T0T.M16_SMALL @ T0T.s_array("R", j, 1e-6) for j in probe.JITTER_SEEDS])
        self.assertEqual(out["g4"]["a"]["s_c"], sd.tolist())

    def test_g4a_refuses_t0_closures_that_do_not_give_t0s_printed_numbers(self):
        f = self.fx()
        t0r = json.loads(json.dumps(f.t0r))
        t0r["closures_for_T1"]["T0R"]["A7_gibuu"]["rms"] += 1e-12
        with self.assertRaisesRegex(R.Stop, "T0's printed RMS and MAX"):
            f.readout(t0r=t0r)

    def test_g4b_is_s5es_a1_with_the_recomputed_sigma(self):
        f = self.fx()
        out = f.readout()
        b = out["g4"]["b"]
        self.assertEqual((b["reading"], b["sigma_rel_pct_equals_receipt"], b["n"]), ("PASS", True, 40))
        self.assertEqual(len(b["sigma_files"]), 100)
        self.assertEqual(b["criterion"], AMENDMENT["criteria"]["C3"])
        sig, _ = sac.sigma_from(f.base / "sigma", T0T.U_SMALL, 1, 100)
        self.assertEqual(b["sigma_abs"], sig.tolist())

    def test_g4b_fails_on_a_biased_family(self):
        f = self.fx()
        for seed in M.C3_SEEDS:
            f.change(f.new("T1R", "C3", f"s{seed}"), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * 1.01))
        out = f.readout()
        self.assertEqual((out["verdict"], out["g4"]["b"]["reading"]), ("G4-FAIL-BC", "FAIL"))

    def test_g4b_reads_invalid_on_a_missing_replica_or_a_sigma_mismatch(self):
        f = self.fx()
        (f.base / "sigma" / "boot_b57.npz").unlink()
        out = f.readout()
        self.assertEqual((out["verdict"], out["g4"]["b"]["reading"], out["rc"]), ("G4-INVALID", "INVALID", 4))
        g = self.fx()
        rec = json.loads(json.dumps(g.receipt))
        rec["sigma_rel_pct"][40] = np.nextafter(rec["sigma_rel_pct"][40], 9.0)
        out = g.readout(receipt=rec)
        self.assertEqual((out["g4"]["b"]["reading"], out["g4"]["b"]["sigma_rel_pct_equals_receipt"]), ("INVALID", False))

    def test_an_invalid_g4b_does_not_hide_a_g4a_failure(self):
        f = self.fx()
        (f.base / "sigma" / "boot_b1.npz").unlink()
        f.change(f.new("T1R", "B", "A7_gibuu"), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * 1.2))
        f.change(f.new("T1B0", "B", "A7_gibuu"), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * 1.2))
        self.assertEqual(f.readout()["verdict"], "G4-FAIL-A")


# ------------------------------------------------------------------------------- §7 test 5: G4(c)'s set
class L6RepairSet(Base):
    def scaled(self, f, factors: dict):
        """(T1,R)'s E_bkg such that b_bkg(T1,R) / b_bkg(T1,B0) is the given ratio at the named functionals."""
        out = f.readout()
        names = out["functional_names"]
        b_r = np.array(out["b_bkg"]["T1R"])
        b_b0 = np.array(out["b_bkg"]["T1B0"])
        return names, b_r, b_b0

    def run_with_ratio(self, f, name, ratio):
        out = f.readout()
        names = out["functional_names"]
        b_b0 = np.array(out["b_bkg"]["T1B0"])
        b_r = np.array(out["b_bkg"]["T1R"])
        target = b_r.copy()
        target[names.index(name)] = ratio * b_b0[names.index(name)]
        with mock.patch.object(R, "b_bkg", side_effect=[target, b_b0]):
            return f.readout()

    def test_the_set_is_erratum_1s_22_and_each_source_is_reported(self):
        out = self.fx().readout()
        c = out["g4"]["c"]
        self.assertEqual(c["union_22"]["names"], list(R.J_SUPPORTED) + [n for n in
                         [r["name"] for r in DIAG["D7"]["refcap_effect_on_b0_worst_cells"]] if n not in R.J_SUPPORTED])
        self.assertEqual((c["J85_J107_supported_11"]["n"], c["s5e_worst_12"]["n"], c["union_22"]["n"]), (11, 12, 22))
        self.assertEqual(c["cells_in_85_107_with_no_functional"], list(R.J_UNSUPPORTED))
        for n in c["union_22"]["names"]:
            self.assertIn(n, out["functional_names"])

    def test_one_functional_over_the_bound_fails_from_either_source(self):
        s5e_only = next(n for n in [r["name"] for r in DIAG["D7"]["refcap_effect_on_b0_worst_cells"]] if n not in R.J_SUPPORTED)
        for name in ("J106", s5e_only):
            out = self.run_with_ratio(self.fx(), name, 0.25)
            c = out["g4"]["c"]
            self.assertEqual((out["verdict"], c["reading"], c["union_22"]["over_bound"]), ("G4-FAIL-BC", "FAIL", [name]), name)
            self.assertLessEqual(float(np.median([v for v in c["union_22"]["ratio"]])), 0.2)  # "every", not a median

    def test_a_functional_outside_the_set_decides_nothing(self):
        outside = next(n for n in self.fx().readout()["functional_names"] if n not in self.fx().readout()["g4"]["c"]["union_22"]["names"])
        out = self.run_with_ratio(self.fx(), outside, 5.0)
        self.assertEqual((out["verdict"], out["g4"]["c"]["all_153_no_criterion"]["over_bound"]), ("G4-PASS", [outside]))

    def test_a_ratio_exactly_at_the_bound_passes(self):
        f = self.fx()
        out = f.readout()
        i = out["functional_names"].index("J93")
        b_r, b_b0 = np.array(out["b_bkg"]["T1R"]), np.array(out["b_bkg"]["T1B0"])
        b_r[i], b_b0[i] = 0.2, -1.0
        with mock.patch.object(R, "b_bkg", side_effect=[b_r, b_b0]):
            out = f.readout()
        self.assertEqual((out["g4"]["c"]["by_name"]["J93"], out["g4"]["c"]["reading"]), (0.2, "PASS"))

    def test_a_zero_denominator_reads_invalid(self):
        f = self.fx()
        out = f.readout()
        b_b0 = np.array(out["b_bkg"]["T1B0"])
        b_r = np.array(out["b_bkg"]["T1R"])
        b_b0[out["functional_names"].index("J89")] = 0.0
        with mock.patch.object(R, "b_bkg", side_effect=[b_r, b_b0]):
            out = f.readout()
        self.assertEqual((out["verdict"], out["g4"]["c"]["reading"], out["g4"]["c"]["union_22"]["zero_denominator"]),
                         ("G4-INVALID", "INVALID", ["J89"]))


# --------------------------------------------------------------------------------------- G3(a): the witnesses
class L7Witnesses(Base):
    def premise(self, f, why, product_label, feeds):
        out = f.readout()
        self.assertEqual((out["verdict"], out["rc"]), ("INVALID", 4), out.get("why"))
        self.assertIn(product_label, out["premise_failed"])
        self.assertEqual(out["premise_failed"][product_label]["feeds"], feeds)
        self.assertTrue(any(why in p for p in out["premise_failed"][product_label]["problems"]), out["premise_failed"])

    def test_a_missing_sidecar_is_premise_failed(self):
        f = self.fx()
        Path(T.sidecar_of(str(f.new("T1R", "C3", "s800002")))).unlink()
        self.premise(f, "no gate sidecar", "T1R/C3/s800002", "G4(b)")

    def test_a_failed_gate_is_premise_failed(self):
        for g in ("G2", "G3", "identity"):
            f = self.fx()
            f.change(f.new("T1B0", "B", "nominal"), meta=lambda m, g=g: m["pilot_fb"]["gates_pass"].update({g: False}))
            self.premise(f, f"gate {g} did not pass", "T1B0/B/nominal", "G4(c)")

    def test_j_is_required_on_jittered_products_only(self):
        f = self.fx()
        f.change(f.new("T1R", "S", "j33"), meta=lambda m: m["pilot_fb"]["gates_pass"].update(J=False))
        self.premise(f, "gate J did not pass", "T1R/S/j33", "G3(c)")
        g = self.fx()
        # the bound J bit off on a closure, its gate record kept consistent: J alone decides nothing there
        g.change(g.new("T1R", "B", "A7_gibuu"), meta=lambda m: (m["pilot_fb"]["gates_pass"].update(J=False),
                                                                m["fs4"]["gates_t1"]["bound"].update(J=False)))
        self.assertEqual(g.readout()["verdict"], "G4-PASS")

    def test_the_credited_products_are_held_to_the_witnesses_too(self):
        f = self.fx()
        f.change(f.credited("j6"), meta=lambda m: m["pfb_s"]["z"].update({"pass": False}))
        f.resum()
        self.premise(f, "PREMISE FAILED (z)", "T1R/S/j6(step iii)", "G3(c)")

    def test_a_sidecar_that_names_another_product_or_index_or_code(self):
        for edit, why in ((lambda s: s.update(product_sha256="7" * 64), "does not name this product"),
                          (lambda s: s.update(edges_index_sha256="7" * 64), "another edges INDEX"),
                          (lambda s: s.update(code_sha256={"fb_pilot_probe.py": "7" * 64}), "fb_pilot code other"),
                          (lambda s: s["gates"].update(G2={"pass": False}), "gate bits")):
            f = self.fx()
            p = Path(T.sidecar_of(str(f.new("T1B0", "C3", "s800009"))))
            side = json.loads(p.read_text())
            edit(side)
            p.unlink()
            p.write_text(json.dumps(side))
            self.premise(f, why, "T1B0/C3/s800009", "pairing")

    def test_pfb_s_must_carry_z_dstrad_o3_and_the_bound_code(self):
        for edit, why in ((lambda m: m["pfb_s"].pop("d_strad"), "D-STRAD"),
                          (lambda m: m["pfb_s"].update(o3={"lightgbm": "4.5.0"}), "O3"),
                          (lambda m: m["pfb_s"].update(variant="pfb-edges/1"), "pfb-s-edges/1 witness"),
                          (lambda m: m["pfb_s"].update(code_sha256={"fb_pilot_s.py": "8" * 64}), "fb_pilot_s code"),
                          (lambda m: m["pilot_fb"].update(set="E2"), "not E1/")):
            f = self.fx()
            f.change(f.new("T1R", "E", "E_sig"), meta=edit)
            self.premise(f, why, "T1R/E/E_sig", "G4(c)")

    def test_another_cells_refinement_parameters_are_invalid(self):
        f = self.fx()
        f.change(f.new("T1B0", "B", "A7_gibuu"), meta=lambda m: m["fs4"]["refine_fits"][0].update(n_estimators=400))
        out = f.readout()
        self.assertEqual(out["verdict"], "INVALID")
        self.assertFalse(out["checks"]["refinement_identity"]["pass"])

    def test_e_sig_must_be_equal_across_the_t1_cells(self):
        f = self.fx()
        f.change(f.new("T1B0", "E", "E_sig"), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * (1 + 1e-12)))
        out = f.readout()
        self.assertEqual(out["verdict"], "INVALID")
        self.assertFalse(out["checks"]["esig_equal"]["pass"])

    def test_the_determinism_pair_must_be_bitwise(self):
        f = self.fx()
        f.change(f.new("T1R", "B", "A7_mnvtune"), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * (1 + 1e-15)))
        out = f.readout()
        self.assertFalse(out["checks"]["determinism_pair"]["pass"])

    def test_a_failed_credit_reads_fallback_required(self):
        f = self.fx()
        f.change(f.new("T1R", "S", "base", witness=True), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * 2))
        out = f.readout()
        self.assertEqual((out["verdict"], out["rc"]), ("FALLBACK-REQUIRED", 4))
        f.change(f.new("T1B0", "E", "E_sig"), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * 2))
        self.assertEqual(f.readout()["verdict"], "INVALID")

    def test_a_non_positive_sigma_is_invalid(self):
        f = self.fx()
        rec = json.loads(json.dumps(f.receipt))
        rec["sigma_rel_pct"][3] = 0.0
        self.assertEqual(f.readout(receipt=rec)["verdict"], "INVALID")


# ------------------------------------------------------------------------------------------------ contrasts
class L8Contrasts(Base):
    def test_the_contrasts_carry_no_criterion_and_their_inputs(self):
        f = self.fx()
        out = f.readout()
        c = out["contrasts"]
        self.assertIsNone(c["criterion"])
        self.assertEqual(c["repair"]["T0"], f.t0r["repair_at_T0"]["all_153"]["ratio"])
        self.assertEqual(c["repair"]["T1"], [out["g4"]["c"]["by_name"][n] for n in out["functional_names"]])
        self.assertEqual(c["repair"]["T1_minus_T0"][0], c["repair"]["T1"][0] - c["repair"]["T0"][0])
        self.assertEqual(c["stability_gain"]["R"]["T0"], f.t0r["g3b"]["stability"])
        self.assertEqual(c["stability_gain"]["B0"]["T0"], f.t0r["t0b0_informativeness"]["stability"])
        self.assertEqual(c["stability_gain"]["R"]["T1"], out["g3"]["c"]["stability"])
        self.assertEqual(c["base_shift_T1_from_T0"]["T1R"], {"median": 0.0, "max": 0.0, "units": "pseudo-data sigma"})
        self.assertGreater(c["base_shift_T1_from_T0"]["T1B0"]["max"], -1)
        self.assertEqual((c["s3_option_b"]["outcome"], c["s3_option_b"]["S3"]), ("OPTION B", STEP3_READ["statistics"]["S3"]))

    def test_t1b0s_stability_is_reported_only(self):
        f = self.fx()
        for name in ("j2", "j3"):
            f.change(f.new("T1B0", "S", name), arrays=lambda a: a.update(xsec_flat=a["xsec_flat"] * 3))
        out = f.readout()
        self.assertEqual(out["verdict"], "G4-PASS")
        self.assertFalse(out["g3_b0_reported_only"]["passes"])


# ------------------------------------------------------------------------------------------------------ CLI
class L9Cli(Base):
    def test_the_manifest_cli_writes_and_does_not_overwrite(self):
        f = self.fx()
        prod = f.products_file()
        members = f.members_file(prod)
        out = f.t1 / "read" / "m.json"
        t0m = f.base / "t0-manifest.json"
        buf = io.StringIO()
        with ExitStack() as st:
            for q in f.patches():
                st.enter_context(q)
            st.enter_context(mock.patch.object(M, "FD_ROOT", str(f.base / "fd")))
            st.enter_context(redirect_stdout(buf))
            st.enter_context(redirect_stderr(buf))
            argv = ["build", "--root", str(f.t1), "--products", str(prod), "--members", str(members),
                    "--t0-manifest", str(t0m), "--repo", str(f.repo), "--out", str(out)]
            rc = T.main(argv)
            rc2 = T.main(argv)
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"], rc2), (0, "BUILT", 4))
        self.assertEqual(doc["t0_manifest"], {"path": str(t0m), "sha256": M.sha256_bytes(t0m.read_bytes())})
        self.assertEqual(doc["code_sha256"], {n: M.sha256_bytes((ND / n).read_bytes()) for n in ("fs4t1_manifest.py", "fs4_manifest.py")})

    def test_the_cli_checks_opened_files_against_the_roots_the_entry_records(self):
        """The CLI's own staged map, from the committed records, against the roots every T1 row writes
        (fs4_t0_entry.opened_roots, which fs4_t1_entry's rows go through). With a map of two roots every new product
        failed opened_files and the readout read INVALID."""
        f = self.fx()
        man = f.manifest()
        t0m = f.base / "t0-manifest.json"
        man["t0_manifest"] = {"path": str(t0m), "sha256": M.sha256_bytes(t0m.read_bytes())}
        mp = f.t1 / "m.json"
        mp.write_text(json.dumps(man))
        out, got = f.t1 / "r.json", {}

        def spy(man, t0r, t0_manifest, staged, *a, **k):
            got.update(staged)
            return {"verdict": "SPY", "rc": 0}
        with mock.patch.object(Rd, "t1", spy), redirect_stdout(io.StringIO()):
            rc = Rd.main(["t1", "--manifest", str(mp), "--t0-readout", str(f.base / "t0-readout.json"), "--repo", str(REPO),
                          "--out", str(out)])
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"]), (0, "SPY"), doc.get("why"))
        row = T0E.opened_roots(T0E.roots(REPO))
        self.assertEqual(sorted(row), ["bank", "detector_dir", "ratios"])
        self.assertTrue(got["roots"] == row, "the CLI's staged roots are not the ones a row records")
        self.assertIn(R.RATIO_RELOCATION, doc["pins"])

    def test_a_whole_cli_pass_on_rows_with_the_real_staged_roots(self):
        """main() from its arguments to its verdict: made-up products whose rows record the real three roots and open real
        staged files. Read from this checkout as committed: both relocation maps and pins, the contract, the h2
        definition, diag, amendment 3, step (iii)'s reading, the LightGBM record and the code. The fixture has a few cells,
        so the sigma receipt and directory and the functionals are the fixture's."""
        f = self.fx()
        man = f.manifest()
        roots, real = T0E.opened_roots(T0E.roots(REPO)), R.readout_staged(REPO)
        files = {k: next(p for p in sorted(real["digest"]) if real["digest"][p] and p.startswith(v + "/"))
                 for k, v in roots.items()}
        o3, n = Rd.o3_record(REPO), 0
        for r in man["rows"]:
            r["pfb_s"]["o3"] = o3
            if r["origin"] in ("new", "witness"):
                r["fs4"].update(opened_roots=dict(roots), opened=sorted(files.values()) if r["fs4"]["opened"] else [])
                n += 1
        self.assertGreater(n, 100)
        t0m = f.base / "t0-manifest.json"
        man["t0_manifest"] = {"path": str(t0m), "sha256": M.sha256_bytes(t0m.read_bytes())}
        mp, out = f.t1 / "m.json", f.t1 / "r.json"
        mp.write_text(json.dumps(man))
        read = R.read_pinned
        with ExitStack() as st:
            for q in (mock.patch.object(esa, "functionals", lambda contract: (T0T.U_SMALL, list(T0T.NAMES))),
                      mock.patch.object(esa, "cell_matrix", lambda h2: T0T.M16_SMALL),
                      mock.patch.object(Rd, "t1", functools.partial(Rd.t1, sigma_dir=str(f.base / "sigma"))),
                      mock.patch.object(R, "read_pinned", lambda repo, rel, sha: f.receipt if rel == R.SIGMA_RECEIPT
                                        else read(repo, rel, sha)),
                      redirect_stdout(io.StringIO())):
                st.enter_context(q)
            rc = Rd.main(["t1", "--manifest", str(mp), "--t0-readout", str(f.base / "t0-readout.json"), "--repo", str(REPO),
                          "--out", str(out)])
        doc = json.loads(out.read_text())
        self.assertEqual({k: c["problems"][:2] for k, c in doc.get("checks", {}).items() if not c["pass"]}, {})
        self.assertEqual((rc, doc["verdict"], doc["route"]), (0, "G4-PASS", "to G5"), doc.get("why"))

    def test_the_readout_refuses_a_t0_manifest_whose_bytes_changed(self):
        f = self.fx()
        man = f.manifest()
        t0m = f.base / "t0-manifest.json"
        man["t0_manifest"] = {"path": str(t0m), "sha256": "0" * 64}
        mp = f.t1 / "m.json"
        mp.write_text(json.dumps(man))
        out = f.t1 / "r.json"
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            rc = Rd.main(["t1", "--manifest", str(mp), "--t0-readout", str(f.base / "t0-readout.json"), "--repo", str(REPO),
                          "--out", str(out)])
        doc = json.loads(out.read_text())
        self.assertEqual((rc, doc["verdict"]), (4, "STOP"))
        self.assertIn("not the file the T1 manifest paired with", doc["why"])
        before = out.read_bytes()
        with redirect_stdout(buf), redirect_stderr(buf):
            rc2 = Rd.main(["t1", "--manifest", str(mp), "--t0-readout", str(f.base / "t0-readout.json"), "--repo", str(REPO),
                           "--out", str(out)])
        self.assertEqual((rc2, out.read_bytes()), (4, before))
        self.assertIn(f"refusing to overwrite {out}", buf.getvalue())



# ----------------------------------------------------------------------------------- the fail-closed branches
def has(test, items, want):
    test.assertTrue(any(want in x for x in items), (want, items))


class L11Refusals(Base):
    def build_lines(self, f, lines, members_edit=None):
        p = f.t1 / "products.tsv"
        p.write_text("\n".join(lines) + "\n")
        with ExitStack() as st:
            for q in f.patches():
                st.enter_context(q)
            return T.build(f.t1, T.read_products(p), f.members_file(p, members_edit), f.t0m, f.repo,
                           fd_root=str(f.base / "fd"))

    def edit_line(self, f, prefix, col, value):
        lines = f.lines()
        i = next(k for k, ln in enumerate(lines) if ln.startswith(prefix))
        cols = lines[i].split("\t")
        cols[col] = value
        lines[i] = "\t".join(cols)
        return lines

    def test_a_list_line_out_of_the_spec_refuses(self):
        f = self.fx()
        for prefix, col, value, want in (("T1B0\tS\tj7\t", 5, "/abs/runs/j7.npz", "is not a product path under the root"),
                                         ("T1B0\tS\tj7\t", 5, "runs/T1B0/S/j7.txt", "is not a product path under the root"),
                                         ("T1B0\tS\tj7\t", 6, "/elsewhere/j7.npz", "only the witness names a product it reruns"),
                                         ("T1B0\tE\tE_sig\t", 2, "E_two", "family E is the signal-only closure"),
                                         ("T1B0\tS\tj7\t", 3, "E_sig", "family E is the signal-only closure"),
                                         ("T1B0\tS\tj7\t", 3, "E_bkg", "E_bkg is the cell's B nominal row")):
            p = f.t1 / "p.tsv"
            p.write_text("\n".join(self.edit_line(f, prefix, col, value)) + "\n")
            with ExitStack() as st:
                for q in f.patches():
                    st.enter_context(q)
                with self.assertRaisesRegex(M.Refusal, want, msg=(col, value)):
                    T.read_products(p)

    def test_a_members_document_out_of_the_spec_refuses(self):
        for edit, want in ((lambda doc: doc.update(schema="fs4-t1-members/0"), "not a fs4-t1-members/1 document"),
                           (lambda doc: doc.update(members=[]), "members and rows must be objects")):
            with self.assertRaisesRegex(M.Refusal, want):
                self.fx().manifest(members_edit=edit)
        d = member_digest("E")
        for edit, want in ((lambda doc: doc["members"].update(xyz={}), "not a sha256 key with an object"),
                           (lambda doc: doc["members"][d]["sim"].pop("clf1"), "sim must hold the four roles' sha256"),
                           (lambda doc: doc["members"][d].update(edges="/abs/edges/E"), "a rebuilt set lies under the root"),
                           (lambda doc: doc["members"].update({"f" * 64: dict(doc["members"][d])}), "edges directory edges/E is also member"),
                           (lambda doc: doc["members"][d].update(edges="edges/none"), "edges/none/INDEX.json is missing")):
            man = self.fx().manifest(members_edit=edit)
            has(self, man["refusals"], want)
        man = self.fx().manifest(members_edit=lambda doc: doc["members"][d].update(edges="edges/none"))
        has(self, man["refusals"], "T1B0/E/E_sig: edges 'edges/E' are not member")

    def test_an_index_out_of_the_policy_refuses(self):
        d = member_digest("E")
        for edit, want in ((lambda i: i.update(schema="pfb-edges/0"), "INDEX schema/variant 'pfb-edges/0'"),
                           (lambda i: i.update(variant="pfb-edges/1"), "INDEX schema/variant"),
                           (lambda i: i["sets"].pop("E1"), "INDEX has no set E1"),
                           (lambda i: i["sets"]["E1"]["roles"].pop("clf2"), "E1 lists roles"),
                           (lambda i: i["sets"]["E1"]["roles"]["clf2"].update(file="../E1_clf2.json"), "E1/clf2 names the file")):
            f = self.fx()
            p = f.t1 / "edges" / "E" / "INDEX.json"
            idx = json.loads(p.read_text())
            edit(idx)
            p.unlink()
            p.write_text(json.dumps(idx))
            sha = M.sha256_bytes(p.read_bytes())
            man = f.manifest(members_edit=lambda doc: doc["members"][d].update(index_sha256=sha))
            has(self, man["refusals"], want)

    def test_a_row_and_its_member_must_agree_with_members_json(self):
        d = member_digest("C3-s800007")
        man = self.fx().manifest(members_edit=lambda doc: doc["members"].pop(d))
        has(self, man["refusals"], f"member {d[:12]} is not in members.json")
        man = self.fx().manifest(members_edit=lambda doc: doc["rows"].update(fs4t1_T1B0_C3_s800007=member_digest("E")))
        has(self, man["refusals"], "members.json maps task fs4t1_T1B0_C3_s800007 to")
        man = self.fx().manifest(members_edit=lambda doc: doc["rows"].update(ghost=member_digest("E")))
        has(self, man["refusals"], "members.json maps tasks with no product line: ['ghost']")
        f = self.fx()
        man = self.build_lines(f, self.edit_line(f, "T1B0\tC3\ts800007\t", 8, "edges/other"))
        has(self, man["refusals"], "T1B0/C3/s800007: edges 'edges/other' are not member")

    def test_the_main_list_leaves_out_exactly_the_20_fallback_rows(self):
        """The readout job 63818826 stopped here: members.json maps all 222 rows, the main list has 202."""
        self.assertEqual(len(T.FALLBACK_TASKS), 20)
        self.built(self.fx().manifest())
        one = T.FALLBACK_TASKS[6]
        man = self.fx().manifest(members_edit=lambda doc: doc["rows"].pop(one))
        self.assertEqual(man["refusals"], ["the main list must leave out exactly the 20 fallback rows of members.json; "
                                           f"not so for: {[one]}"])
        def swap(doc):  # still 20 unlisted tasks, one of them another: the names decide, not the number
            doc["rows"]["fs4_T1R_stability_j21"] = doc["rows"].pop(one)
        man = self.fx().manifest(members_edit=swap)
        self.assertEqual((man["verdict"], len(man["refusals"])), ("STOP", 2))
        has(self, man["refusals"], "members.json maps tasks with no product line: ['fs4_T1R_stability_j21']")
        has(self, man["refusals"], f"not so for: {[one]}")

    def test_the_fallback_list_leaves_no_row_out(self):
        man = self.fx().manifest(credit=False, witness=False,
                                 members_edit=lambda doc: doc["rows"].update({T.FALLBACK_TASKS[0]: member_digest("S")}))
        self.assertEqual(man["refusals"], [f"members.json maps tasks with no product line: {[T.FALLBACK_TASKS[0]]}"])

    def test_the_wrapper_block_is_checked_key_by_key(self):
        for edit, want in ((lambda m: m.pop("fs4"), "no meta['fs4'] block of schema fs4-t1-product/1"),
                           (lambda m: m["fs4"].update(schema="fs4-t0-product/1"), "no meta['fs4'] block of schema fs4-t1-product/1"),
                           (lambda m: m["fs4"].update(install_calls=1.0), "the bound install ran 1.0 times"),
                           (lambda m: m["fs4"].update(install_calls=2), "the bound install ran 2 times"),
                           (lambda m: m["fs4"].update(signal_only=True), "signal_only is True on a row of role ''"),
                           (lambda m: m["fs4"].update(refine_fits={}), "the fs4 block's refine_fits is not a list"),
                           (lambda m: m["fs4"].update(opened=None), "the fs4 block's opened is not a list"),
                           (lambda m: m["fs4"].update(opened_roots=[]), "the fs4 block's opened_roots is not a dict"),
                           (lambda m: m["fs4"].update(code_sha256=None), "the fs4 block's code_sha256 is not a dict")):
            f = self.fx()
            f.change(f.new("T1B0", "B", "A7_gibuu"), meta=edit)
            has(self, f.manifest()["refusals"], want)
        f = self.fx()
        f.change(f.new("T1R", "E", "E_sig"), meta=lambda m: m["fs4"].update(signal_only=False))
        has(self, f.manifest()["refusals"], "signal_only is False on a row of role 'E_sig'")

    def test_a_product_is_held_to_its_writer_and_its_name(self):
        for target, edit, want in ((("T1B0", "B", "A7_gibuu"), lambda m: m.pop("code_sha256"), "no code_sha256 in meta"),
                                   (("T1B0", "B", "A7_gibuu"), lambda m: m.update(schema="s5p-numerics/1"), "writer schema"),
                                   (("T1B0", "S", "j7"), lambda m: m.update(jitter_seed=8), "named 'j7', but its seeds say 'j8'"),
                                   (("T1B0", "C3", "s800007"), lambda m: m.update(pseudo_seed=800008), "named 's800007', but its seeds say 's800008'")):
            f = self.fx()
            f.change(f.new(*target), meta=edit)
            has(self, f.manifest()["refusals"], want)

    def test_a_credited_product_with_the_wrapper_block_is_a_failed_credit(self):
        f = self.fx()
        f.change(f.credited("j3"), meta=lambda m: m.update(fs4={"schema": T.PRODUCT_SCHEMA}))
        f.resum()
        man = f.manifest()
        self.assertEqual((man["verdict"], man["credit"]["credited"], man["credit"]["fallback_required"]), ("BUILT", False, True))
        has(self, man["credit"]["why"], "j3: a credited step (iii) product carries the step (iv) wrapper's block")

    def test_fd_stabs_control_product_must_be_at_its_pin(self):
        f = self.fx()
        f.change(f.base / "fd" / T.FD_STAB_S / "stab_control_b-_j3.npz", meta=lambda m: m.update(note=1), sidecar=False)
        man = f.manifest()
        self.assertEqual(man["credit"]["credited"], False)
        has(self, man["credit"]["why"], "stab_control_b-_j3.npz is not at its committed pin")

    def test_no_witness_line_is_a_failed_credit(self):
        man = self.fx().manifest(witness=False)
        self.assertEqual((man["verdict"], man["credit"]["credited"]), ("BUILT", False))
        has(self, man["credit"]["why"], "0 witness reruns of step (iii)'s base, not 1")

    def test_a_witness_equal_to_a_base_off_its_pin_is_a_failed_credit(self):
        f = self.fx()
        for path in (f.credited("base"), f.new("T1R", "S", "base", witness=True)):
            f.change(path, meta=lambda m: m.update(note=1))
        man = f.manifest()
        self.assertEqual((man["credit"]["witness"]["equal"], man["credit"]["credited"]), (True, False))
        has(self, man["credit"]["why"], "the witness was compared with a base that is not at its committed pin")

    def test_a_t1_row_with_no_t0_row_refuses(self):
        f = self.fx()
        f.t0m["rows"] = [r for r in f.t0m["rows"] if r["key"] != ["T0B0", "C3", "s800007"]]
        has(self, f.manifest()["refusals"], "T1B0/C3/s800007: no row of T0B0 in the T0 manifest")

    def test_two_rows_with_one_identity_refuse(self):
        f = self.fx()
        _, src = T0T.load(f.new("T1B0", "B", "A7_gibuu"))
        def same_content(m):  # A7_gibuu's content; A7_nuwro's own member blocks
            own = {k: m[k] for k in ("fs4", "pilot_fb", "pfb_s")}
            m.clear()
            m.update(json.loads(json.dumps(src)), **own)
        f.change(f.new("T1B0", "B", "A7_nuwro"), meta=same_content)
        has(self, f.manifest()["refusals"], "T1B0: one row identity on [('B', 'A7_gibuu'), ('B', 'A7_nuwro')]")

    def test_the_determinism_pair_must_share_one_identity(self):
        f = self.fx()
        f.change(f.new("T1B0", "B", "A7_mnvtune"), meta=lambda m: m.update(split_key=[9, 9]))
        has(self, f.manifest()["refusals"], "T1B0: the determinism pair ('nominal', 'A7_mnvtune') has two row identities")

    def test_b_nominal_must_carry_the_e_bkg_role(self):
        f = self.fx()
        man = self.build_lines(f, self.edit_line(f, "T1R\tB\tnominal\t", 3, ""))
        has(self, man["refusals"], "T1R/B/nominal: the list does not give it the E_bkg role")

    def test_a_missing_witness_rerun_is_a_gap_and_a_missing_base_a_failed_credit(self):
        f = self.fx()
        w = f.new("T1R", "S", "base", witness=True)
        w.unlink()
        man = f.manifest()
        self.assertEqual((man["verdict"], man["missing"], man["credit"]["credited"]), ("INCOMPLETE", [M.norm(w)], False))
        self.assertFalse(any("witness: missing" in y for y in man["credit"]["why"]), man["credit"]["why"])
        g = self.fx()
        g.credited("base").unlink()
        man = g.manifest()
        self.assertEqual((man["verdict"], man["missing"], man["credit"]["credited"]), ("BUILT", [], False))
        has(self, man["credit"]["why"], "witness: missing")

    def test_a_sums_without_the_index_line_refuses(self):
        f = self.fx()
        p = f.repo / T.STEP3_SUMS
        body = "".join(ln for ln in p.read_text().splitlines(True) if not ln.rstrip().endswith("  edges/INDEX.json"))
        p.unlink()
        p.write_text(body)
        with self.assertRaisesRegex(M.Refusal, "has no edges/INDEX.json line"):
            f.manifest()

    def test_a_missing_role_file_or_an_index_that_is_not_json_refuses(self):
        f = self.fx()
        (f.t1 / "edges" / "E" / "E1_clf2.json").unlink()
        has(self, f.manifest()["refusals"], "E1_clf2.json is missing")
        g = self.fx()
        p = g.t1 / "edges" / "E" / "INDEX.json"
        p.unlink()
        p.write_text("{not json")
        sha = M.sha256_bytes(p.read_bytes())
        d = member_digest("E")
        man = g.manifest(members_edit=lambda doc: doc["members"][d].update(index_sha256=sha))
        has(self, man["refusals"], f"member {d[:12]}: ")
        has(self, man["refusals"], "INDEX.json: not JSON")

    def test_a_sidecar_that_is_not_an_object_is_premise_failed(self):
        f = self.fx()
        side = Path(T.sidecar_of(str(f.new("T1R", "C3", "s800002"))))
        side.unlink()
        side.write_text("[]")
        L7Witnesses.premise(self, f, "the sidecar or its gates is not a JSON object", "T1R/C3/s800002", "G4(b)")

    # the readout's own refusals
    def test_the_readout_reads_only_a_built_t1_manifest(self):
        f = self.fx()
        for man, want in (({"schema": "fs4-t1-manifest/0"}, ("STOP", 4)),
                          ({"schema": T.SCHEMA, "verdict": "INCOMPLETE", "missing": ["x"]}, ("INCOMPLETE", 3)),
                          ({"schema": T.SCHEMA, "verdict": "STOP", "refusals": ["y"]}, ("STOP", 4))):
            out = f.readout(man=man)
            self.assertEqual((out["verdict"], out["rc"]), want, man)
        built = f.manifest()
        built["schema"] = M.SCHEMA  # a BUILT manifest of T0's schema
        out = f.readout(man=built)
        self.assertEqual((out["verdict"], out["rc"], out["why"]), ("STOP", 4, "not an fs4-t1-manifest/1 document"))

    def test_the_t0_readout_must_be_a_t0_reading(self):
        f = self.fx()
        man = f.manifest()
        for edit, want in ((lambda t: t.update(schema="fs4-t0-readout/0"), "not an fs4-t0-readout/1 t0 document"),
                           (lambda t: t.update(mode="smoke"), "not an fs4-t0-readout/1 t0 document"),
                           (lambda t: t.update(verdict="INVALID"), "reads 'INVALID': T0 has no reading to build on")):
            t0r = json.loads(json.dumps(f.t0r))
            edit(t0r)
            out = f.readout(man=json.loads(json.dumps(man)), t0r=t0r)
            self.assertEqual(out["verdict"], "STOP")
            has(self, out["why"], want)

    def test_an_unreadable_sidecar_or_a_missing_witness_block_is_premise_failed(self):
        f = self.fx()
        side = Path(T.sidecar_of(str(f.new("T1R", "C3", "s800002"))))
        side.unlink()
        side.write_text("not json")
        L7Witnesses.premise(self, f, "the sidecar is unreadable", "T1R/C3/s800002", "G4(b)")
        g = self.fx()
        g.change(g.new("T1R", "C3", "s800002"), meta=lambda m: m.pop("pfb_s"))
        L7Witnesses.premise(self, g, "the product's meta has no pilot_fb or no pfb_s block", "T1R/C3/s800002", "G4(b)")

    def test_a_sigma_receipt_of_other_functionals_stops(self):
        f = self.fx()
        receipt = json.loads(json.dumps(f.receipt))
        receipt["functional_names"] = list(reversed(receipt["functional_names"]))
        with self.assertRaisesRegex(Rd.Stop, "the sigma receipt's functionals are not s5c's"):
            f.readout(receipt=receipt)

    def test_the_rebound_load_reads_only_named_files_at_their_digests(self):
        f = self.fx()
        p = f.t1 / "x.npz"
        np.savez(p, a=np.arange(3))
        sha = M.sha256_bytes(p.read_bytes())
        rec, orig = {}, np.load
        with Rd.recorded_load({M.norm(p): sha}, rec):
            self.assertIsNot(np.load, orig)
            self.assertEqual(np.load(p)["a"].tolist(), [0, 1, 2])
        self.assertEqual(rec, {M.norm(p): sha})
        with self.assertRaisesRegex(Rd.Stop, "which this readout does not name"):
            with Rd.recorded_load({}, {}):
                np.load(p)
        with self.assertRaisesRegex(Rd.Stop, "changed after the manifest was built"):
            with Rd.recorded_load({M.norm(p): "0" * 64}, {}):
                np.load(p)
        self.assertIs(np.load, orig)



# ----------------------------------------------------------------- spec erratum 1 (E_sig's set) and tier3's block
def premise_problems(test, f, label):
    out = f.readout()
    test.assertEqual((out["verdict"], out["rc"]), ("INVALID", 4), out.get("why"))
    test.assertIn(label, out["premise_failed"])
    return out["premise_failed"][label]["problems"]


class L12ErratumE1(Base):
    def edit_index(self, f, key, edit):
        p = f.t1 / "edges" / key / "INDEX.json"
        idx = json.loads(p.read_text())
        edit(idx)
        p.unlink()
        p.write_text(json.dumps(idx))
        sha = M.sha256_bytes(p.read_bytes())
        d = member_digest(key)
        return f.manifest(members_edit=lambda doc: doc["members"][d].update(index_sha256=sha))

    def test_the_e_sig_member_holds_the_three_loop_roles_and_the_run_reads(self):
        f = self.fx()
        idx = json.loads((f.t1 / "edges" / "E" / "INDEX.json").read_text())
        self.assertEqual((sorted(idx["sets"]["E1"]["roles"]), idx["roles_not_fitted"]), (sorted(T.LOOP_ROLES), {"ref": T.ESIG_REF}))
        man = f.manifest()
        self.built(man)
        for cell in T.CELLS:
            self.assertEqual(row(man, cell, "E", "E_sig")["fs4"]["gates_t1"]["missing_roles"], ["ref"])
        self.assertEqual(f.readout(man=man)["verdict"], "G4-PASS")

    def test_the_three_role_shape_on_any_other_member_refuses(self):
        def three(i):
            i["sets"]["E1"]["roles"].pop("ref")
            i["roles_not_fitted"] = {"ref": T.ESIG_REF}
        man = self.edit_index(self.fx(), "B-A7_gibuu", three)
        has(self, man["refusals"], "on a member that is not E_sig's alone")
        has(self, man["refusals"], "E1 lists roles ['clf1', 'clf2', 'reg'], not ['clf1', 'clf2', 'ref', 'reg']")
        # E_sig's member shared with a closure line is not E_sig's alone
        f = self.fx()
        lines = f.lines()
        i = next(k for k, ln in enumerate(lines) if ln.startswith("T1B0\tB\tA7_gibuu\t"))
        cols = lines[i].split("\t")
        cols[7], cols[8] = member_digest("E"), "edges/E"
        lines[i] = "\t".join(cols)
        man = L11Refusals.build_lines(self, f, lines)
        has(self, man["refusals"], "on a member that is not E_sig's alone")

    def test_the_e_sig_set_must_record_ref_exactly_as_not_fitted(self):
        for edit, want in ((lambda i: i.pop("roles_not_fitted"), "E_sig's set records roles_not_fitted None"),
                           (lambda i: i.update(roles_not_fitted={"ref": "skipped"}), "E_sig's set records roles_not_fitted {'ref': 'skipped'}"),
                           (lambda i: i.update(roles_not_fitted={"ref": T.ESIG_REF, "reg": T.ESIG_REF}), "E_sig's set records roles_not_fitted"),
                           (lambda i: i["sets"]["E1"]["roles"].pop("reg"), "E1 lists roles ['clf1', 'clf2'], not ['clf1', 'clf2', 'reg']")):
            has(self, self.edit_index(self.fx(), "E", edit)["refusals"], want)
        # all four roles on E_sig (no marker) is not erratum E1's set either
        f = self.fx()
        man = self.edit_index(f, "E", lambda i: (i.pop("roles_not_fitted"),
                                                 i["sets"]["E1"]["roles"].update(ref=dict(i["sets"]["E1"]["roles"]["clf1"]))))
        has(self, man["refusals"], "E1 lists roles ['clf1', 'clf2', 'ref', 'reg'], not ['clf1', 'clf2', 'reg']")

    def test_the_readout_requires_the_t1_gate_record(self):
        for target, edit, want in (
                (("T1R", "B", "A7_gibuu"), lambda g: g.clear(), "fs4.gates_t1 does not pass (None)"),
                (("T1R", "B", "A7_gibuu"), lambda g: g.pop("pass"), "fs4.gates_t1 does not pass (None)"),
                (("T1R", "B", "A7_gibuu"), lambda g: g.update({"pass": False}), "fs4.gates_t1 does not pass (False)"),
                (("T1R", "B", "A7_gibuu"), lambda g: g.update({"pass": 1}), "fs4.gates_t1 does not pass (1)"),
                (("T1R", "C3", "s800002"), lambda g: g["bound"].update(z=False), "is not the product's gates"),
                (("T1R", "B", "A7_gibuu"), lambda g: g.update(missing_roles=["ref"]), "on a row that is not E_sig"),
                (("T1R", "B", "A7_gibuu"), lambda g: g.update(erratum_e1={"accepted": True}), "an erratum E1 record on a row that is not E_sig"),
                (("T1B0", "S", "base"), lambda g: g.update(missing_roles=["ref"], erratum_e1={"accepted": True}), "on a row that is not E_sig"),
                (("T1B0", "E", "E_sig"), lambda g: g.update(missing_roles=["ref", "reg"]), "not exactly ['ref'] (erratum E1)"),
                (("T1B0", "E", "E_sig"), lambda g: g.update(missing_roles=[]), "not exactly ['ref'] (erratum E1)"),
                (("T1B0", "E", "E_sig"), lambda g: g.update(erratum_e1=None), "erratum E1 acceptance is not recorded"),
                (("T1B0", "E", "E_sig"), lambda g: g["erratum_e1"].update(accepted=False), "erratum E1 acceptance is not recorded")):
            f = self.fx()
            f.change(f.new(*target), meta=lambda m, e=edit: e(m["fs4"]["gates_t1"]))
            label = "/".join(target)
            has(self, premise_problems(self, f, label), want)
        f = self.fx()
        f.change(f.new("T1R", "B", "A7_gibuu"), meta=lambda m: m["fs4"].pop("gates_t1"))
        has(self, premise_problems(self, f, "T1R/B/A7_gibuu"), "no fs4.gates_t1")
        f = self.fx()
        f.change(f.new("T1R", "S", "base", witness=True), meta=lambda m: m["fs4"]["gates_t1"].update({"pass": False}))
        has(self, premise_problems(self, f, "T1R/S/base(witness)"), "fs4.gates_t1 does not pass (False)")

    def test_t0s_signal_only_witness_is_rechecked_on_e_sig(self):
        # (pseudo_background_events is in the row identity: a change there refuses as an unpaired row first)
        for edit in (lambda m: m["refinement"].update(ran=True), lambda m: m["refinement"].update(n_template_rows=3),
                     lambda m: m["fs4"].update(signal_only=1)):
            f = self.fx()
            f.change(f.new("T1R", "E", "E_sig"), meta=edit)
            man = f.manifest()
            if man["verdict"] != "BUILT":  # signal_only typed: the block check refuses first
                has(self, man["refusals"], "signal_only is 1 on a row of role 'E_sig'")
                continue
            out = f.readout(man=man)
            self.assertEqual(out["verdict"], "INVALID")
            self.assertFalse(out["checks"]["esig_fields"]["pass"], out["checks"]["esig_fields"])

    def test_the_fs4_block_is_the_entrys_cell_chain_task_and_edges(self):
        for target, edit, want in ((("T1B0", "C3", "s800007"), lambda b: b.update(chain="s5e_candidate"), "['chain']"),
                                   (("T1B0", "B", "A7_gibuu"), lambda b: b.update(cell="T1B0"), "['cell']"),
                                   (("T1R", "B", "A7_gibuu"), lambda b: b.update(cell="T1,B0"), "['cell']"),
                                   (("T1R", "B", "A7_gibuu"), lambda b: b.update(task_id="fs4t1_T1R_B_A7_nuwro"), "['task_id']"),
                                   (("T1R", "B", "A7_gibuu"), lambda b: b.update(edges="edges/B-A7_gibuu"), "the fs4 block's edges"),
                                   (("T1R", "B", "A7_gibuu"), lambda b: b.update(edges=f"{ROOT_LINK}/edges/B-A7_nuwro"), "the fs4 block's edges"),
                                   (("T1R", "B", "A7_gibuu"), lambda b: b.update(edges=None), "the fs4 block's edges")):
            f = self.fx()
            f.change(f.new(*target), meta=lambda m, e=edit: e(m["fs4"]))
            has(self, f.manifest()["refusals"], want)
        # a relative path refuses even where it would resolve to the set from the working directory
        f = self.fx()
        rel = os.path.relpath(f.t1 / "edges" / "B-A7_gibuu")
        self.assertEqual(os.path.realpath(rel), os.path.realpath(f.t1 / "edges" / "B-A7_gibuu"))
        f.change(f.new("T1R", "B", "A7_gibuu"), meta=lambda m: m["fs4"].update(edges=rel))
        has(self, f.manifest()["refusals"], "the fs4 block's edges")
        self.assertEqual(T.CHAIN_OF, {"S": "s5p_numerics", "B": "s5p_nullexp", "E": "s5p_nullexp", "C3": "s5n_pseudo"})

    def test_a_non_finite_ratio_reads_invalid(self):
        f = self.fx()
        out = f.readout()
        names = out["functional_names"]
        b_r0, b_b00 = np.array(out["b_bkg"]["T1R"]), np.array(out["b_bkg"]["T1B0"])
        for name, r_val, b0_val in (("J89", np.nan, 0.5), ("J89", 0.001, np.inf), ("J89", np.inf, np.inf),
                                    ("J89", 1e300, 1e-300)):
            b_r, b_b0 = b_r0.copy(), b_b00.copy()
            b_r[names.index(name)], b_b0[names.index(name)] = r_val, b0_val
            with mock.patch.object(R, "b_bkg", side_effect=[b_r, b_b0]):
                got = f.readout()
            c = got["g4"]["c"]
            self.assertEqual((got["verdict"], c["reading"], c["union_22"]["non_finite"], c["union_22"]["zero_denominator"]),
                             ("G4-INVALID", "INVALID", [name], []), (r_val, b0_val))

    def test_the_o3_record_is_derived_when_not_given_and_never_none(self):
        f = self.fx()
        man = f.manifest()
        with mock.patch.object(Rd, "o3_record", return_value=O3) as o3:
            self.assertEqual(f.readout(man=json.loads(json.dumps(man)), o3=None)["verdict"], "G4-PASS")
        self.assertEqual(o3.call_count, 1)
        for bad in ({}, {"lightgbm": None}, "4.6.0"):
            with self.assertRaisesRegex(Rd.Stop, "is not a LightGBM record"):
                f.readout(man=json.loads(json.dumps(man)), o3=bad)
        with mock.patch.object(Rd, "o3_record", return_value=None):
            with self.assertRaisesRegex(Rd.Stop, "is not a LightGBM record"):
                f.readout(man=json.loads(json.dumps(man)), o3=None)


class L10Paths(Base):
    def test_no_module_names_an_input_original(self):
        """T0's test 3 over the T1 files: no original bank, detector or input root is named."""
        queue = (REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/connect/queue.tsv").read_text()
        cols = queue.splitlines()[1].split("\t")
        forbidden = {cols[cols.index(flag) + 1] for flag in ("--npz", "--bkg")}
        self.assertEqual(len(forbidden), 2)
        forbidden |= {os.path.dirname(x) for x in forbidden}
        reloc = json.loads((REPO / R.RELOCATION).read_text())
        forbidden |= {reloc["bank"][0], reloc["detector_dir"][0]}
        for name in ("fs4t1_manifest.py", "fs4t1_readout.py", "tests/test_fs4t1_readout.py"):
            text = (ND / name).read_text()
            for x in forbidden:
                self.assertNotIn(x, text, (name, x))

    def test_the_new_read_roots_are_the_declared_ones(self):
        self.assertEqual((T.STEP3_ROOT, Rd.SIGMA_DIR), ("/pscratch/sd/j/josephrb/pfbs-20261210",
                                                        "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/dev/sigma"))


if __name__ == "__main__":
    unittest.main()
