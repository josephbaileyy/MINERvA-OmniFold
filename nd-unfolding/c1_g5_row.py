#!/usr/bin/env python3
"""C1's G5: one of its seven unfolds, or the edges of its pseudo-experiment (FIX-STUDY-DECLARATION.md §1.4, §3.4).

    c1_g5_row.py prep-probe --config C1-CONFIG-1:SHA256 --npz F --bkg F --edges-out DIR
    c1_g5_row.py run --role ROLE --config C1-CONFIG-2:SHA256 --edges DIR --npz F --bkg F --out DIR

The runner's arguments come from ROLES and the frozen config alone; the command line has no option for them.
c1-config/2 is c1-config/1 plus "edges_index_sha256": {"data": ..., "probe800000": ...}. fs4_c1_data.py prep builds the
data's edges, prep-probe those of pseudo-experiment 800000, each from the unjittered, unpermuted base. Every row of an
input uses that input's one set.

The unfold is C1's as in T1: s5p_numerics (data) or s5e_candidate (pseudo-data), under fb_pilot_s's install of the
edges and the witnesses. That install checks and rebuilds one pseudo-experiment only, so this module supplies, for its
own rows: the check of the runner's arguments; J's rebuild on the data path (s5n_pseudo.build_data); the rebuild of a
row permutation; and the check that the row's base has the member digest its edges were built from.

Each product's meta gains "g5": the role, the config, the edges and the witnesses' outcome, which g5_readout.py reads.
This module prints no cross section. MEASURES: one unfold. CANNOT AUTHORIZE: a reading.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fb_pilot_edges as E  # noqa: E402
import fb_pilot_gates as G  # noqa: E402
import fb_pilot_probe as P  # noqa: E402
import fb_pilot_s as S  # noqa: E402
import fs4_c1_data as C1  # noqa: E402
import fs4_t1_members as M  # noqa: E402
import s5c_unfold  # noqa: E402
import s5e_candidate  # noqa: E402
import s5n_pseudo  # noqa: E402
import s5p_numerics  # noqa: E402

EXPERIMENT = 800000
#: role: (edge set's input, jitter, estimator seed, row permutation)
ROLES = {
    "data_base": ("data", None, 42, None), "data_jit1": ("data", 1, 42, None), "data_jit2": ("data", 2, 42, None),
    "probe_base": ("probe800000", None, 42, None), "probe_seed43": ("probe800000", None, 43, None),
    "probe_perm1": ("probe800000", None, 42, 1), "probe_perm2": ("probe800000", None, 42, 2),
}
RECEIPTS = {"data": C1.RECEIPT, "probe800000": "c1-probe-edges.json"}
GATES = {"J", "G2", "G3", "identity", "z", "seed"}  # and "order" on a permuted row


class Refusal(C1.Refusal):
    pass


def read_config2(spec: str) -> tuple[dict, str]:
    config, digest = C1.load_config(spec)
    if not isinstance(config, dict) or config.get("schema") != "c1-config/2":
        raise Refusal("run requires a c1-config/2")
    edges = config.get("edges_index_sha256")
    if not isinstance(edges, dict) or edges.keys() != RECEIPTS.keys() or \
            any(not isinstance(v, str) or not re.fullmatch(r"[0-9a-f]{64}", v) for v in edges.values()):
        raise Refusal(f"edges_index_sha256 requires one SHA256 for each of {sorted(RECEIPTS)}")
    C1.check_config({k: v for k, v in config.items() if k != "edges_index_sha256"} | {"schema": "c1-config/1"})
    if config["estimator_seed"] != ROLES["data_base"][2]:
        raise Refusal("G5's estimator seed is 42")
    return config, digest


def runner_args(role: str, config: dict, npz: Path, bkg: Path, out: Path) -> tuple[list[str], dict]:
    """The runner's command line for a role, and the values its parser must then hold."""
    source, jitter, seed, permutation = ROLES[role]
    want = {"npz": npz, "bkg": bkg, "expect_npz_sha256": config["npz_sha256"],
            "expect_bkg_sha256": config["bkg_sha256"], "iters": config["iters"], "threads": config["threads"],
            "estimator_seed": seed, "truth": "nominal", "amplitude": 0.0, "eavail_ratio": None, "pseudo_seeds": None}
    if source == "data":
        want |= {"construction": "data", "pairs": f"-:{'-' if jitter is None else jitter}",
                 "config": config["refine_config"], "capacity": None, "pseudo_seed": None, "fixed_split_seed": None,
                 "tag": role, "out": out}
    else:
        want |= {"bkg_mode": "negweight-refined", "pseudo_seed": EXPERIMENT, "permute_seed": permutation, "data": False,
                 "split_key": None, "bootstrap_seeds": None, "no_background": False, "prior_matches_truth": False,
                 "out": out / f"{role}.npz"}
    return [f"--{k.replace('_', '-')}={v}" for k, v in want.items() if v is not None and v is not False], want


def permuted_roles(exp: dict, base: dict, sim_fit: dict, seed: int) -> tuple[dict, dict, bool]:
    """fb_pilot_probe.role_matrices and the simulation masks after s5n_pseudo.unfold_negweight's two reorderings: the
    refinement's rows by ``seed``, then s5c_unfold.permute (unfolding MC and measured rows) by ``seed + 1``. The third
    value is J3's counterpart: each reordering changed the rows it was applied to."""
    feat = base["ref"][0]
    order = np.random.default_rng(seed).permutation(feat.shape[0])
    rows = {k: exp[k] for k in ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco")}
    rows |= {"measured": feat[order].astype(np.float32), "measured_weights": np.ones(feat.shape[0])}
    before = rows
    rows = s5c_unfold.permute(rows, seed + 1)
    moved = not np.array_equal(feat[order], feat) and \
        not any(np.array_equal(rows[k], before[k]) for k in ("MCgen", "MCreco", "measured"))
    pt = np.asarray(rows["pass_truth"], bool)
    reco, gen, pr = rows["MCreco"][pt], rows["MCgen"][pt], np.asarray(rows["pass_reco"], bool)[pt]
    return ({"ref": (feat[order], None), "clf1": (np.concatenate([reco[pr], rows["measured"]]), reco[pr]),
             "reg": (gen[pr], gen[~pr]), "clf2": (np.concatenate([gen, gen]), gen)},
            sim_fit | {"ref": sim_fit["ref"][order]}, moved)


def seed_arrived(meta: dict, seed: int) -> bool:
    """Every estimator the row built recorded its seed: the loop's three, and the refinement's (seed + 3)."""
    fits = [p for group in meta["estimator_params"] for p in (group if isinstance(group, list) else [group])]
    return len(fits) == 3 and all(p.get("random_state") == seed for p in fits) and \
        meta["refinement"]["classifier_params"].get("random_state") == seed + s5n_pseudo.REFINE_SEED_OFFSET


def outcome(meta: dict, role: str, reordered: bool | None = None) -> tuple[str, dict]:
    """The witnesses' outcome in FSD §1.4's words. INVALID when a role never trained, the seed or the permutation did
    not arrive, or J fails on a row without a jitter: none of these says anything about the jitter or the edges."""
    _, jitter, seed, permutation = ROLES[role]
    z = meta["pfb_s"]["z"]
    gates = {**meta["pilot_fb"]["gates_pass"], "z": z["pass"], "seed": seed_arrived(meta, seed)}
    want = GATES
    if permutation is not None:
        gates["order"], want = reordered, GATES | {"order"}
    if gates.keys() != want or z["missing_roles"] or gates["seed"] is not True or gates.get("order", True) is not True:
        return "INVALID", gates
    if gates["J"] is not True:
        return "INVALID" if jitter is None else "JITTER NOT APPLIED", gates
    return "HOLDS" if all(v is True for v in gates.values()) else "PREMISE FAILED", gates


class Row:
    """What this module rebinds around fb_pilot_s's install, for one row or one prep."""

    def __init__(self, role: str, want: dict, o3: dict, member: str | None = None, g5: dict | None = None):
        self.role, self.want, self.o3, self.member, self.g5 = role, want, o3, member, g5
        self.source, self.jitter, _, self.permutation = ROLES[role]
        self.state: dict = {}
        self.writes = 0
        self.reordered = None
        self.jittered0, self.unfold0 = s5p_numerics.jittered, s5p_numerics.unfold_one
        self.negweight0 = s5n_pseudo.unfold_negweight

    def problems(self, ns) -> str | None:
        got = vars(ns)
        bad = sorted(k for k, v in self.want.items() if k not in got or got[k] != v or type(got[k]) is not type(v))
        return f"the runner's arguments differ from {self.role}'s: {', '.join(bad)}" if bad else None

    def check_namespace(self, ns, _set):  # fb_pilot_probe calls it for s5p_numerics's parser
        return self.problems(ns)

    def parse_args(self, st, parse0):  # s5n_pseudo's parser, which fb_pilot_probe doesn't know
        def parse_args(parser, args=None, namespace=None):
            ns = parse0(parser, args, namespace)
            if hasattr(ns, "bkg_mode"):
                why = self.problems(ns)
                if why:
                    raise Refusal(why)
                st["checked"], st["ns"], self.state["ns"] = True, ns, ns
            return ns
        return parse_args

    def base(self, exp) -> tuple[dict, dict]:
        """The role matrices of an unjittered, unpermuted construction, checked against the edges' member."""
        mats = P.role_matrices(exp, np.float32)
        sim_fit = self.state["splits"][id(mats)]
        self.digest = M.member_digest(M.components(mats, sim_fit))
        if self.member is not None and self.digest != self.member:
            raise Refusal("the row's base is not the input its edges were built from")
        return mats, sim_fit

    def data_unfold(self, st):
        def unfold_one(exp, dtype, *args, **kw):
            t = time.time()
            j, inputs, bkg = st.get("seed"), st.get("inputs"), st.get("bkg")
            if j != self.jitter:
                raise Refusal(f"the runner applied jitter {j}, not {self.jitter}")
            base, _ = self.base(exp if j is None else s5n_pseudo.build_data(inputs, bkg))
            st["base_roles"] = st["rebuilt_roles"] = base
            st["j"] = {"j1": [], "j3": None}
            if j is not None:  # fb_pilot_probe's J1-J3, with the data path's selection in place of build_pseudo's
                ji, jb = self.jittered0(inputs, bkg, j)
                si, sb = st["sources"]
                pairs = [(k, si[k], ji[k], inputs[k]) for k in P.SOURCES] + \
                    [("bkg_reco", sb["bkg_reco"], jb["bkg_reco"], bkg["bkg_reco"])]
                st["j"] = {"j1": [x for x in (G.j_compare(k, a, b, base=False) for k, a, b, _ in pairs) if x],
                           "j3": {k: G.j3_moved(a, c, inputs["edges"]) for k, a, _, c in pairs}}
                st["rebuilt_roles"] = P.role_matrices(s5n_pseudo.build_data(ji, jb), dtype)
            st["gate_seconds"] += time.time() - t
            return self.unfold0(exp, dtype, *args, **kw)
        return unfold_one

    def probe_unfold(self, st):
        def unfold_negweight(exp, estimator_seed, threads, iters, permute_seed=None, **kw):
            t = time.time()
            if permute_seed != self.permutation:
                raise Refusal(f"the runner applied permutation {permute_seed}, not {self.permutation}")
            mats, sim_fit = self.base(exp)
            if permute_seed is not None:
                mats, sim_fit, self.reordered = permuted_roles(exp, mats, sim_fit, permute_seed)
                self.state["splits"][id(mats)] = sim_fit
                self.state["keep"].append(mats)
            st["base_roles"] = st["rebuilt_roles"] = mats
            st["j"] = {"j1": [], "j3": None}
            st["gate_seconds"] += time.time() - t
            return self.negweight0(exp, estimator_seed, threads, iters, permute_seed, **kw)
        return unfold_negweight

    def probe_prep(self, edges_out: Path):
        def unfold_negweight(exp, *args, **kw):
            mats, _ = self.base(exp)
            E.build_edges(mats, edges_out, {M.T1_SET: E.SETS[M.T1_SET]})
            raise P.PrepDone()
        return unfold_negweight

    def write_product(self, write0):  # under fb_pilot_s's and fb_pilot_probe's, so both blocks are there
        def write_product(out, arrays, meta):
            what, gates = outcome(meta, self.role, self.reordered)
            rc = write0(out, arrays, {**meta, "g5": {**self.g5, "member": self.digest, "code_sha256": code_digests(),
                                                     "witnesses": {"outcome": what, "gates": gates}}})
            self.writes += rc == 0
            return rc
        return write_product

    def call(self, argv: list[str], mode: str, edges: Path) -> int:
        with ExitStack() as x:
            x.enter_context(C1.rebound(P, check_namespace=self.check_namespace))
            x.enter_context(C1.rebound(s5n_pseudo, write_product=self.write_product(s5n_pseudo.write_product)))
            st = x.enter_context(S.make_install(self.state, self.o3)(mode, M.T1_SET if mode == "run" else None, edges))
            if self.source == "data":
                x.enter_context(C1.rebound(s5p_numerics, unfold_one=self.data_unfold(st)))
                return s5p_numerics.main(argv)
            x.enter_context(C1.rebound(argparse.ArgumentParser,
                                       parse_args=self.parse_args(st, argparse.ArgumentParser.parse_args)))
            x.enter_context(C1.rebound(s5n_pseudo, unfold_negweight=self.probe_unfold(st) if mode == "run"
                                       else self.probe_prep(edges)))
            return s5e_candidate.main(["--candidate", "R", "--", *argv])


def lightgbm_check(config: dict, version: str | None) -> dict:
    o3 = S.o3_check(version)
    if o3["lightgbm"] != config["lightgbm"]:
        raise Refusal("the LightGBM version differs from the C1 config")
    return o3


def prep_probe(a, version: str | None) -> int:
    config, digest = C1.read_config(a.config)
    o3 = lightgbm_check(config, version)
    if a.edges_out.exists() or a.edges_out.is_symlink():
        raise Refusal(f"{a.edges_out} exists")
    argv, want = runner_args("probe_base", config, a.npz, a.bkg, a.edges_out.with_name("never-written"))
    row = Row("probe_base", want, o3)
    try:
        rc = row.call(argv, "prep", a.edges_out)
    except P.PrepDone:
        pass
    else:
        raise Refusal(f"the runner ended with {rc} before its unfold")
    index = C1.sha256_path(a.edges_out / "INDEX.json")
    C1.write_json(a.edges_out / RECEIPTS["probe800000"], {"config_sha256": digest, "index_sha256": index,
                                                        "member": row.digest, "code_sha256": code_digests()})
    print(json.dumps({"edges": str(a.edges_out), "index_sha256": index}))
    return 0


def run(a, version: str | None) -> int:
    config, digest = read_config2(a.config)
    o3 = lightgbm_check(config, version)
    source = ROLES[a.role][0]
    try:
        index = C1.sha256_path(a.edges / "INDEX.json")
        receipt = json.loads((a.edges / RECEIPTS[source]).read_bytes(), object_pairs_hook=C1.json_object)
    except (OSError, ValueError) as exc:
        raise Refusal(f"the {source} edges are unreadable: {exc}") from None
    if index != config["edges_index_sha256"][source] or receipt.get("index_sha256") != index:
        raise Refusal(f"the edges are not the config's {source} set")
    if not isinstance(receipt.get("member"), str):
        raise Refusal("the edge receipt names no member")
    if a.out.exists() or a.out.is_symlink():
        raise Refusal(f"{a.out} exists")
    a.out.mkdir(parents=True)
    argv, want = runner_args(a.role, config, a.npz, a.bkg, a.out)
    row = Row(a.role, want, o3, receipt["member"], {
        "schema": "c1-g5-row/1", "candidate": "C1", "role": a.role, "config_sha256": digest,
        "edges_index_sha256": index})
    rc = row.call(argv, "run", a.edges)
    if rc == 0 and row.writes != 1:
        raise Refusal(f"a row writes one product; this one wrote {row.writes}")
    return rc


def code_digests() -> dict:
    """The sum of every Python file of this repository that the process has loaded by now, by its path in it."""
    files = {Path(f).resolve() for f in [__file__, *(getattr(m, "__file__", None) for m in list(sys.modules.values()))] if f}
    root = _ND.parent
    return {f.relative_to(root).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(files) if f.suffix == ".py" and f.is_relative_to(root)}


def main(argv=None, lightgbm_version: str | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    modes = ap.add_subparsers(dest="mode", required=True)
    for mode in ("prep-probe", "run"):
        p = modes.add_parser(mode, allow_abbrev=False)
        p.add_argument("--config", required=True)
        p.add_argument("--npz", type=Path, required=True)
        p.add_argument("--bkg", type=Path, required=True)
        if mode == "run":
            p.add_argument("--role", choices=ROLES, required=True)
            p.add_argument("--edges", type=Path, required=True)
            p.add_argument("--out", type=Path, required=True)
        else:
            p.add_argument("--edges-out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        return (run if a.mode == "run" else prep_probe)(a, lightgbm_version)
    except (C1.Refusal, P.Refusal) as exc:
        print(f"refusing: {exc}", file=sys.stderr)
        return 5
    except E.Infeasible as exc:
        print(f"INFEASIBLE: {exc}", file=sys.stderr)
        return 6


if __name__ == "__main__":
    sys.exit(main())
