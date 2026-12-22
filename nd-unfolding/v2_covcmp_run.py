#!/usr/bin/env python3
"""V2-COVCMP, the projection half: the one run (DECLARATION V2-COVCMP, sha256 18dce403...). The arithmetic is in v2_covcmp.py.

    python3 v2_covcmp_run.py --reruns DIR --originals DIR --s1-assembly FILE --half2d DIR --out NEW_DIR [--jobs 4]

--reruns     the copied set ``covcmp``: LL5D's completeness-fix reruns, at their paths below /pscratch/sd/j/josephrb
--originals  the copied set ``covcmptape``: LL5D's 1,054 original files, for control 2 only
--half2d     cov2d's bins_G18.tsv and bins_AR23.tsv

Order: control 5 (rule (a) on made-up numbers); the class verdicts; control 2 on LL5D's originals; then the reruns, each file at its sha256
(control 1) and each union histogram against its fine one (control 3); control 4; and only then the 2D half's tables and the rules. A failure of any kind
is one STOP line and exit 3, with nothing written. The line never has a result: controls 3 and 4 give the relative size of a mismatch, and an error that the
program did not expect gives its type and place only. That the paths exist, the 2D half's two tables included, is checked by name at the start.

Standard output has counts and hashes only. The values are in the new directory: ``bins-own.tsv`` (all 205 bins on our pT edges, both results and the
rules), ``bins-published.tsv`` (the projection on MINERvA's edges, no verdict) and ``readout.json``. ``controls.json`` has the controls and every input's hash.

MEASURES, when run: bias, spread and coverage of the projection at 135 MeV, and the declared rules. CANNOT AUTHORIZE: a change to an error bar, a
central value or which result leads, or a sentence in the paper.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import multiprocessing
import subprocess
import sys
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import fd_1b_score  # noqa: E402
import ll5d  # noqa: E402
import v2_covcmp as v  # noqa: E402
from v2_covcmp import Stop, common, need, s1  # noqa: E402

STATUS = "PRELIMINARY: a test of the method at 135 MeV"
PS = "/pscratch/sd/j/josephrb/"
_S = "docs/orchestration/state/"
_5D = _S + "measurement-paper/5d-community-20261024/"
_E, _L, _HERE = _5D + "ensemble-20261207/", _5D + "fd/receipts-ll5d/", _S + "v2-20261130/v2-covcmp-20261222/"
#: every file of the repository that the run reads
PINS = {
    "declaration": (_HERE + "DECLARATION.md", v.DECLARATION_SHA256),
    "file_list": (_HERE + "FILE-LIST.md", "d058aed4700f0bdb60eeba2f0afee6419b0d2ac2a4c56e57337043b3544d6b31"),
    "union": (_HERE + "projection/COVCMP-FILES.tsv", "575d892db3987e0c2803a279d3f56a9c1875c33c3b952ff1aa0d8fa2b2a47f47"),
    "product": (_HERE + "projection/COVCMP-PRODUCTS.tsv", "c5e04fd7d6337c4ab0178422d2624903ef916e47c47b9a075b648a0b46547aa0"),
    "originals": (_HERE + "projection/COVCMP-ORIGINALS.tsv", "c76ca94811081a2d35a6581fe6ca08424317c6e75db11719d910948541b6fcb5"),
    "minerva": (_S + "precharge-20261125/inputs/replay/release.root", "6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3"),
    "flux_constraint": (_S + "ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt",
                        "e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2"),
    "cmodel_5d": ("nd-unfolding/pv-ladder/readouts/cmodel_5d.json", "3cfdc6a5b8c6cea5f99b4678e27f6ca5f7973ee57a79b9d139798f0751cfcd60"),
    "h2_definition": ("nd-unfolding/pv-ladder/readouts/h2_definition.json", "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
    "minos": (_S + "2d-closeout/c04-repair/products/minos_rescaled.npz", "8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d"),
    "f2d_inputs": (_5D + "v2-fine2d-closure-20261207/INPUTS.tsv", "e8cdd495e95721f87f27370fe172845cd23c314ee8107c28b19c86b5a1e7bb24"),
    "readout_g18": (_L + "readout/node/readout-g18.json", "7bd6d3901fa9d5b017f7c5c2335ef70a4a41be58510d31cbcae3734556d0b12d"),
    "readout_ar23": (_L + "readout/node/readout-ar23.json", "5b3fbbf5ed6fcf0b2da9cf9a3024910c27c55bbb4f84373ff453fcba88feba10"),
}
S1_ASSEMBLY = "db000707780d4d6da65389be9adedfd9a3ba6552a255f6ce81ccbdd0b8eb72a4"
HALF2D = {"g18": ("bins_G18.tsv", "b33b5ed5f178cffc49e558cb36e5c878c41d370f8e6f18ec1d2b808243cf1a16"),
          "ar23": ("bins_AR23.tsv", "a72e970ff1df000021be4bf702049f56209e1eff9920be3683e8a90dcd00e918")}
#: each class's verdict file, at its sha256, and what it must say (FILE-LIST.md, "Classes and their verdicts")
VERDICTS = {
    "rerun": (_E + "ll5d-launch-run-20261217/class-verdict.json", "a2bfeb1f48ae477cf97cf3a07a596228715f6d82bd1300b6481d22b1b7867762", {"verdict": "PASS", "failed": [], "n_members": 1657, "set": "rerun"}),
    "validation": (_E + "ll5d-launch-run-20261213/class-verdict.json", "646450bee75c33cc6dbaf1bc2e6c086a5c0b87b2646eac3746171b089cf08f12", {"verdict": "PASS", "failed": [], "n_members": 5, "set": "validation"}),
    "new": (_E + "ll5d-launch-run-20261220/end-acceptance.txt", "1198484c92074a689e23e97233bada96fba97172624119a51ec0955b6d99dd06", ['Result: rc 0, {"verdict": "PASS", "failed": 0}']),
    "datacentral135": (_E + "ll5d-datacentral-mprime-run-20261215/fetch-20261215T162557Z/VERDICT.txt", "565c9e0656f4284740339f94be6d8e37245e32515bbe4a5401f189adb28129f6", ["rc=0"]),
    "laterals135": (_E + "lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out", "daa668879b02ea9785b41ed28bd2b646dbe8f1f7ae2fe05ed99e79a347174015", ["main: PASS", "C-REPEAT PASS", "repeat: PASS"]),
    "cmodel135": (_E + "model-spread-b-20261211/receipts/fetch-20261219T233328Z/s.out", "0953bcc22e5b480c2dfff04a66fb539cf504a81cfd7f2d6f3a6a9cf1bc397dcd", ["pilot main: PASS", "C-REPEAT PASS", "pilot repeat: PASS", ' "verdict": "PASS",']),
}
SOURCES = {"rerun": "rerun", "rerun-supp": "rerun", "validation": "validation", "new": "new", "new-supp": "new", "datacentral135": "datacentral135",
           "laterals135": "laterals135", "cmodel135": "cmodel135"}
N_STAT, N_STAT_LL5D = 2000, 50
TOYS, STAT_SEED, JITTER = dict(ll5d.TOY_SEEDS), dict(ll5d.STAT_SEED), 100   # LL5D's own; a seed census allows the numbers in its files only
N_VECTORS = 2_000_000                                          # section 4 (b)
VERTICES = ("genie_mec", "gibuu", "nuwro")
PLACES = (*v.EDGE_SETS, "cells")                               # our bins, MINERvA's bins, and LL5D's sixteen cells


def sha(b) -> str:
    return hashlib.sha256(b).hexdigest()


class Files:
    """Reads files at their sha256 and remembers each one by a label: LL5D's originals and the reruns share file names."""

    def __init__(self):
        self.seen: dict[str, str] = {}

    def raw(self, path, want: str, label: str) -> bytes:
        try:
            b = Path(path).read_bytes()
        except OSError as e:
            raise Stop(f"control 1: {Path(path).name} cannot be read ({type(e).__name__})") from None
        need(sha(b) == want, f"control 1: {Path(path).name} is not at its sha256")
        need(self.seen.setdefault(label, want) == want, f"{label}: two files under one label")
        return b

    def repo(self, key: str) -> bytes:
        return self.raw(v.REPO / PINS[key][0], PINS[key][1], PINS[key][0])

    def npz(self, path, want: str, label: str) -> dict:
        with np.load(io.BytesIO(self.raw(path, want, label)), allow_pickle=False) as z:
            return {k: z[k] for k in z.files}


def rows_of(raw: bytes) -> list[dict]:
    head, *rows = [ln.split("\t") for ln in raw.decode().splitlines()]
    need(all(len(r) == len(head) for r in rows), "a table has a malformed row")
    return [dict(zip(head, r)) for r in rows]


# ------------------------------------------------------------------------------------------- what each file must be

def expected() -> dict[str, dict]:
    """member -> what its product's header must say, for every member of the two tables."""
    out = {}
    for t in v.TUNES:
        says = {"schema": "ll5d-b/1", "truth": t}
        for role, item in [("central", "T"), ("seed", "T")] + [("block", f"{b}_{i}") for b, n in s1.EXPECT.items() for i in range(n)]:
            out[f"ll5d_{t}_{role}_{item}"] = {**says, "role": role, "item": item, "estimator_seed": 45 if role == "seed" else 42}
        for b in range(1, N_STAT + 1):
            out[f"ll5d_{t}_stat_{b}"] = {**says, "role": "stat", "item": str(b), "stat_seed": STAT_SEED[t], "bootstrap_seed": b, "jitter_seed": JITTER + b}
        for s in TOYS[t]:
            out[f"ll5d_{t}_toy_all_{s}"] = {**says, "role": "toy", "item": f"all_{s}", "reading": "all"}
    data = {"schema": "s5p-numerics/1", "construction": "data", "estimator_seed": 42, "bootstrap_seed": None, "jitter_seed": None}
    out["data_b-_j-.union.npz"] = data
    out |= {f"lat_{b}_{i}_b-_j-.union.npz": data for b in s1.LATERAL_BANDS for i in (0, 1)}
    out |= {f"L-5D-PV_e_{x}.union.npz": {"schema": "pvl-unfold/1", "rung": "L-5D-PV", "arm": "e", "closure": False, "estimator_seed": 42} for x in ("tune_v1", *VERTICES)}
    return out


def members(files: Files, root: Path) -> dict[str, dict]:
    """member -> its two files, for exactly the members that the test needs."""
    tables = {k: rows_of(files.repo(k)) for k in ("union", "product")}
    want, out = expected(), {}
    for k, rows in tables.items():
        need(len(rows) == len(want) and {r["member"] for r in rows} == set(want), f"the table of {k} files does not have exactly the members that the test needs")
        for r in rows:
            need(r["path"].startswith(PS) and ".." not in Path(r["path"]).parts and r["source"] in SOURCES, f"{r['member']}: a bad row")
            out.setdefault(r["member"], {"says": want[r["member"]], "source": r["source"]})[k] = (str(root / r["path"][len(PS):]), r["sha256"], "reruns/" + r["path"][len(PS):])
    for name, m in out.items():
        u, p = Path(m["union"][0]), Path(m["product"][0])
        need(u.parent.name == "ensemble-union" and u.parent.parent == p.parent and u.name == p.stem + ".union.npz", f"{name}: its two files are not a pair")
        need(p.stem == name.removesuffix(".union.npz"), f"{name}: its files have another member's name")
    return out


def check_verdicts(files: Files) -> dict:
    out = {}
    for name, (path, want, says) in VERDICTS.items():
        raw = files.raw(v.REPO / path, want, path).decode()
        if isinstance(says, dict):
            d = json.loads(raw)
            need(all(d.get(k) == x for k, x in says.items()), f"the class {name} has no PASS verdict")
        else:
            lines = raw.splitlines()
            need(all(any(ln.strip() == x.strip() for ln in lines) for x in says), f"the class {name} has no PASS verdict")
        out[name] = {"file": path, "sha256": want}
    return out


# ----------------------------------------------------------------------------------------------- reading a member

class Place:
    """Takes a member's histograms to the three sets of bins. ``project(union, fine, scale)``: the scale is per fine pT bin."""

    def __init__(self, cells, definition: Path):
        self.cells, self.U = np.asarray(cells), s1.functional_matrix(s1.fine_map(definition))
        self.parent, self.pt = common.union_to_fine_pt(v.UNION, v.FINE), s1.pt_index()

    def project(self, union, fine, scale=None) -> dict[str, np.ndarray]:
        union, fine = np.asarray(union, float), np.asarray(fine, float)
        if scale is not None:
            union, fine = union * scale[self.parent][:, None, None, None, None], fine * scale[self.pt]
        return {**{e: v.project(union, e, self.cells) for e in v.EDGE_SETS}, "cells": self.U @ fine}


def read_member(name: str, m: dict, place: Place, scale=None) -> dict:
    """One member in the three sets of bins, after controls 1 and 3 on its two files."""
    files = Files()
    p, u = files.npz(*m["product"]), files.npz(*m["union"])
    pm, um = json.loads(str(p["meta"])), json.loads(str(u["meta"]))
    wrong = [k for k, x in m["says"].items() if k not in pm or pm[k] != x]
    need(not wrong, f"{name}: its header has other values of {wrong}")
    need((um.get("schema"), um.get("definition")) == ("ensemble-union/1", "135") and um.get("product", Path(m["product"][0]).name) == Path(m["product"][0]).name,
         f"{name}: its union file is not of this product at 135")
    need(um.get("input_npz_sha256") == pm.get("input_npz_sha256") is not None and um.get("product_identity_sha256") == common.product_identity_sha256(p),
         f"{name}: its union file was not made with this product")
    need(all(np.array_equal(u[f"union_edges_{i}"], e) for i, e in enumerate(v.UNION)), f"{name}: other bin edges")
    out, worst = {}, 0.0
    truth = m["says"]["schema"] == "ll5d-b/1" and m["says"]["role"] != "stat"
    need(("union_xtrue" in u) == ("xtrue_flat" in p) == truth, f"{name}: a truth is missing, or should not be there")
    for key, fine, union in [("X", "xsec_flat", "union_xsec")] + [("T", "xtrue_flat", "union_xtrue")] * truth:
        need(u[union].shape == v.SHAPE and p[fine].shape == (v.MUON[0] * v.VOLUME.size // v.SHAPE[0],), f"{name}: another grid")
        worst = max(worst, v.resum(u[union], p[fine]))
        out[key] = place.project(u[union], p[fine], scale)
    return out | {"resum": worst, "draw": pm.get("draw"), "input": pm["input_npz_sha256"], "flux": (um.get("normalization") or {}).get("flux_cv_sha256"), "seen": files.seen}


_WORK: dict = {}


def _task(name: str) -> tuple[str, dict]:
    try:
        return name, read_member(name, _WORK["members"][name], _WORK["place"], _WORK["scale"].get(name))
    except (Stop, KeyError, ValueError, OSError) as e:
        return name, {"stop": str(e) if isinstance(e, Stop) else f"{name}: {type(e).__name__} while it was read"}


def read_all(ms: dict, place: Place, scale: dict, jobs: int) -> dict[str, dict]:
    """Every member, read in ``jobs`` processes. The first problem in the members' order stops the run."""
    _WORK.update(members=ms, place=place, scale=scale)
    if jobs == 1:
        out = dict(map(_task, ms))
    else:
        # an executor, not a Pool: if a worker process is killed, this raises, and a Pool would wait for ever
        with ProcessPoolExecutor(jobs, mp_context=multiprocessing.get_context("fork")) as pool:
            out = dict(pool.map(_task, ms, chunksize=16))
    for name in ms:
        need("stop" not in out[name], out[name].get("stop", ""))
    return out


# --------------------------------------------------------------------------------------------------- the inputs

def minos_scales(files: Files) -> tuple[dict, str]:
    """The MINOS factors of the two muon-energy endpoints, by member name, and the digest of the flux they were made for."""
    z = files.npz(v.REPO / PINS["minos"][0], PINS["minos"][1], PINS["minos"][0])
    scale = np.asarray(z["scale"], float)
    need(scale.shape == (2, v.MUON[0]) and (scale > 0).all(), "the MINOS factors are not 2 x 14 positive numbers")
    return {f"lat_{s1.MINOS}_{i}_b-_j-.union.npz": scale[i] for i in (0, 1)}, sha(np.asarray(z["phi_cv"], "<f8").tobytes())


def saved_differences(files: Files, place: Place, scale: dict) -> dict:
    """Endpoint 1 minus endpoint 0 on the sixteen cells, from the ten endpoints saved in the repository."""
    rows = {r["file_name"]: r for r in rows_of(files.repo("f2d_inputs")) if r["ensemble"] == "laterals"}
    out = {}
    for b in s1.LATERAL_BANDS:
        x = []
        for i in (0, 1):
            r = rows[f"lat_{b}_{i}_b-_j-.npz"]
            need(r["location"].startswith("repo:"), f"{r['file_name']} is not in the repository")
            fine = np.asarray(files.npz(v.REPO / r["location"].removeprefix("repo:"), r["sha256"], r["location"])["xsec_flat"], float)
            f = scale.get(f"lat_{b}_{i}_b-_j-.union.npz")
            x.append(place.U @ (fine if f is None else fine * f[place.pt]))
        out[b] = x[1] - x[0]
    return out


def s1_blocks(files: Files, path: Path, place: Place) -> dict:
    """Version 1's sixteen data values, lateral vectors and fractional C_model."""
    z = files.npz(path, S1_ASSEMBLY, "s1_assembly.npz")
    need(np.array_equal(place.U.astype(np.float32), np.asarray(z["U"]).astype(np.float32)), "the sixteen cells are not version 1's")
    d = json.loads(files.repo("cmodel_5d"))
    frac, built = np.asarray(z["C_model_frac"], float), sum(np.outer(x, x) for x in np.asarray(d["S"], float))
    need(np.abs(built - frac).max() <= 1e-12 * np.abs(frac).max(), "the committed shifts do not give version 1's C_model")
    return {"f": np.asarray(z["f"], float), "v": v.s1_lateral_vectors({b: z[f"C_lat_{b}"] for b in s1.LATERAL_BANDS}), "C_model": frac}


def control2(files: Files, folder: Path, place: Place, one: dict, w_flux) -> dict:
    """LL5D's committed counts from LL5D's own files, by the functions that the muon bins use."""
    pins = {r["name"]: r["sha256"] for r in rows_of(files.repo("originals"))}
    out, used = {}, set()

    def get(name):
        used.add(name + ".npz")
        need(name + ".npz" in pins, f"{name} is not among LL5D's listed originals")
        z = files.npz(folder / f"{name}.npz", pins[name + ".npz"], f"originals/{name}.npz")
        return z
    for t in v.TUNES:
        def x(role, item, key="xsec_flat"):
            return place.U @ np.asarray(get(f"ll5d_{t}_{role}_{item}")[key], float)
        at = v.rebuild(x("central", "T"), x("seed", "T"), {b: np.array([x("block", f"{b}_{i}") for i in range(n)]) for b, n in s1.EXPECT.items()}, w_flux,
                       np.array([x("stat", b) for b in range(1, N_STAT_LL5D + 1)]), one["f"], one["v"], one["C_model"], N_STAT_LL5D)
        raw, T, draws = [], [], []
        for s in TOYS[t]:
            z = get(f"ll5d_{t}_toy_all_{s}")
            raw.append(place.U @ np.asarray(z["xsec_flat"], float))
            T.append(place.U @ np.asarray(z["xtrue_flat"], float))
            draws.append(json.loads(str(z["meta"]))["draw"])
        got = v.counts(v.after_the_steps(raw, draws, at["shifts"]) - np.array(T), at["C"], joint=True)
        grade = json.loads(files.repo(f"readout_{t}"))["evaluations"][f"{t}/all"]["grade"]
        need(got["bins"].tolist() == grade["counts"] and got["joint"] == grade["joint_count"], f"control 2: LL5D's committed counts are not reproduced at {t}")
        out[t] = {"counts_equal": True, "joint_count_equal": True}
    need(used == set(pins), f"control 2 used {len(used)} of LL5D's {len(pins)} listed files")
    return out


def reported(files: Files) -> np.ndarray:
    import uproot
    with uproot.open(io.BytesIO(files.repo("minerva"))) as f:
        x = f["pt_pl_cross_section"].values()
    return v.reported_cells((x if x.shape == v.MUON else x.T) != 0)


def half_2d(files: Files, folder: Path, cells) -> dict:
    """The 2D half's bias, its error and the spread, on the same bins in the same order."""
    out = {}
    for t, (name, want) in HALF2D.items():
        rows = rows_of(files.raw(folder / name, want, f"half2d/{name}"))
        need([int(r["cell"]) for r in rows] == list(cells) and all(int(r["pt_row"]) * v.MUON[1] + int(r["pz_col"]) == int(r["cell"]) for r in rows),
             f"{name}: not the 205 reported bins in order")
        out[t] = {k: np.array([float(r[k]) for r in rows]) for k in ("bias", "bias_se", "spread")}
        need(all(np.isfinite(x).all() for x in out[t].values()), f"{name}: a value is not finite")
    return out


# ------------------------------------------------------------------------------------------------ the measurement

def one_tune(t: str, where: str, got: dict, w_flux, signs: dict) -> dict:
    """The rebuilt covariance and the 300 pseudo-experiments at one tune, in one set of bins."""
    x = lambda name, key="X": got[name][key][where]  # noqa: E731
    F = x("data_b-_j-.union.npz")
    lateral = {}
    for b in s1.LATERAL_BANDS:
        d = x(f"lat_{b}_1_b-_j-.union.npz") - x(f"lat_{b}_0_b-_j-.union.npz")
        lateral[b] = np.zeros_like(d) if signs[b] is None else signs[b] * d / 2
    fraction = v.model_fraction(x("L-5D-PV_e_tune_v1.union.npz"), {k: x(f"L-5D-PV_e_{k}.union.npz") for k in VERTICES})
    at = v.rebuild(x(f"ll5d_{t}_central_T"), x(f"ll5d_{t}_seed_T"), {b: np.array([x(f"ll5d_{t}_block_{b}_{i}") for i in range(n)]) for b, n in s1.EXPECT.items()},
                   w_flux, np.array([x(f"ll5d_{t}_stat_{b}") for b in range(1, N_STAT + 1)]), F, lateral, fraction, N_STAT)
    names = [f"ll5d_{t}_toy_all_{s}" for s in TOYS[t]]
    raw, T = np.array([x(n) for n in names]), np.array([x(n, "T") for n in names])
    after = v.after_the_steps(raw, [got[n]["draw"] for n in names], at["shifts"])
    noise_free = at["X_T"] / x(f"ll5d_{t}_central_T", "T") - 1
    return {"at": at, "raw": raw, "T": T, "after": after, "sigma": np.sqrt(np.diag(at["C"])), "noise_free": noise_free}


def measure(got: dict, w_flux, signs: dict, cells, half2d) -> tuple[dict, dict]:
    """Section 3's quantities and section 4's rules. ``half2d`` is called after control 4, so that the 2D half stays closed until then."""
    st, may = v.shared_stats(), v.judged(cells)
    sets = {(t, w): one_tune(t, w, got, w_flux, signs) for t in v.TUNES for w in PLACES}
    four = {t: v.control4(*({"X": s["raw"], "T": s["T"], "sigma": s["sigma"]} for s in (sets[t, "own"], sets[t, "published"])), cells) for t in v.TUNES}
    out = {}
    for (t, w), s in sets.items():
        r: dict = {"mean_truth": s["T"].mean(axis=0), "sigma": s["sigma"] / s["T"].mean(axis=0), "noise_free_bias": s["noise_free"]}
        r["bias"], r["bias_se"] = st.bias(s["raw"], s["T"])
        r["spread"] = st.spread(s["after"], s["T"])
        r["conditioning"] = v.conditioning(s["at"]["C"], N_STAT)
        joint = r["conditioning"]["holds"]
        r["covered"] = v.counts(s["after"] - s["T"], s["at"]["C"], joint)
        if w != "cells":                                       # the sixteen cells are printed beside, with no target and no verdict
            r["target"] = v.targets(s["at"], v.SEEDS[t, w], joint, N_VECTORS)
        out.setdefault(w, {})[t] = r
    two, own = half2d(), out["own"]
    pick = lambda d, k: {t: d[t][k] for t in v.TUNES}  # noqa: E731
    a = v.rule_a(pick(own, "bias"), pick(own, "bias_se"), pick(two, "bias"), pick(two, "bias_se"), pick(own, "sigma"), may)
    covered, target = {t: own[t]["covered"] for t in v.TUNES}, {t: own[t]["target"] for t in v.TUNES}
    low = v.rule_b(pick(covered, "bins"), pick(target, "bins_used"), may)
    joint = v.rule_c(pick(covered, "joint"), pick(target, "joint_used"))
    says = v.reading(a, low, joint, {t: np.abs(own[t]["bias"]) - np.abs(two[t]["bias"]) for t in v.TUNES}, {t: covered[t]["bins"] / v.N_PSEUDO for t in v.TUNES})
    return {"bins": out, "half2d": two, "rule_a": a, "low": low, "may": may, "reading": says}, four


# ---------------------------------------------------------------------------------------------------- the output

def table(m: dict, cells, edges: str) -> str:
    """All 205 bins. On our own edges: both results, and what the rules say. On MINERvA's: the projection alone."""
    own = edges == "own"
    head = ["cell", "pt_row", "pz_col", "pt_low", "pt_high", "pz_low", "pz_high"] + (["judged", "accuracy", "coverage"] if own else [])
    each = ("bias", "bias_se", "noise_free_bias", "spread", "sigma")
    for t in v.TUNES:
        head += [f"{t}_{k}" for k in (*each, "covered", "target", "target_used")] + ([f"{t}_2d_{k}" for k in ("bias", "bias_se", "spread")] if own else [])
    lines, word = ["\t".join(head)], {1: "less accurate", 0: "no difference seen", -1: "more accurate"}
    pt, pz = v.PT[edges], v.FINE[1]
    for i, c in enumerate(cells):
        r, q = divmod(int(c), v.MUON[1])
        row = [int(c), r, q, *(repr(float(x)) for x in (pt[r], pt[r + 1], pz[q], pz[q + 1]))]
        if own:
            judged = bool(m["may"][i])
            row += ["yes" if judged else "no", word[int(m["rule_a"][i])] if judged else "not judged", ("low" if m["low"][i] else "not low") if judged else "not judged"]
        for t in v.TUNES:
            b = m["bins"][edges][t]
            row += [repr(float(b[k][i])) for k in each] + [int(b["covered"]["bins"][i]), repr(float(b["target"]["bins"][i])), repr(float(b["target"]["bins_used"][i]))]
            row += [repr(float(m["half2d"][t][k][i])) for k in ("bias", "bias_se", "spread")] if own else []
        lines.append("\t".join(map(str, row)))
    return "\n".join(lines) + "\n"


def plain(x):
    if isinstance(x, dict):
        return {k: plain(y) for k, y in x.items()}
    return x.tolist() if isinstance(x, (np.ndarray, np.generic)) else x


def readout(m: dict, cells) -> dict:
    """What the tables do not hold: section 5's facts, the joint counts, the conditioning, and the sixteen cells."""
    joint = {w: {t: {"covered": r["covered"]["joint"], "of": v.N_PSEUDO, "target": r["target"]["joint"], "target_used": r["target"]["joint_used"], "seed": r["target"]["seed"],
                     "vectors": r["target"]["vectors"], "conditioning": r["conditioning"]} for t, r in m["bins"][w].items()} for w in v.EDGE_SETS}
    sixteen = {t: {"counts": r["covered"]["bins"], "joint_count": r["covered"]["joint"], "bias": r["bias"], "bias_se": r["bias_se"], "spread": r["spread"], "sigma": r["sigma"]}
               for t, r in m["bins"]["cells"].items()}
    says = {k: ([int(cells[i]) for i in x] if isinstance(x, list) else x) for k, x in m["reading"].items()}
    return plain({"schema": "v2-covcmp/1", "status": STATUS, "bins_are": "cell = 16 x pT row + p-parallel column, on our own pT edges", "reading": says, "joint": joint,
                  "sixteen_cells_from_the_reruns_no_verdict": sixteen, "sample_shift": "not bounded (section 6)"})


def git(*a) -> list[str]:
    return subprocess.run(["git", "-C", str(v.REPO), *a], capture_output=True, text=True, check=True).stdout.split("\n")[:-1]


def code_record() -> dict:
    """The sha256 of every file of the repository that this process runs, and the commit it runs from. A checkout with changed tracked files is refused."""
    changed = git("status", "--porcelain", "--untracked-files=no")
    need(not changed, f"{len(changed)} tracked files of this checkout are changed: run from a clean one")
    loaded = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, "__file__", None)}
    loaded |= {Path(__file__).resolve(), v.REPO / v.STATS, Path(fd_1b_score._VL).resolve()}      # the last two are not loaded as modules
    code = {str(p.relative_to(v.REPO)): sha(p.read_bytes()) for p in sorted(loaded) if p.is_relative_to(v.REPO)}
    return {"code_sha256": code, "commit": git("rev-parse", "HEAD")[0]}


def run(a) -> dict:
    need(not a.out.exists(), f"{a.out} exists")
    need(a.out.parent.is_dir(), f"{a.out.parent} is not a folder, so {a.out.name} could not be written")
    for p, there in [(a.reruns, Path.is_dir), (a.originals, Path.is_dir), (a.s1_assembly, Path.is_file)] + [(a.half2d / name, Path.is_file) for name, _ in HALF2D.values()]:
        need(there(p), f"{p.name} is not there, so it cannot be read")
    code = code_record()                                       # before anything is read, so that a problem with git cannot end the run late
    files = Files()
    for k in ("declaration", "file_list"):
        files.repo(k)
    cells = reported(files)
    controls: dict = {"5": {"pass": True, "bins": v.control5(v.judged(cells))}, "classes": check_verdicts(files)}
    files.repo("h2_definition")
    place = Place(cells, v.REPO / PINS["h2_definition"][0])
    files.repo("flux_constraint")
    w_flux = s1.flux_weights(v.REPO / PINS["flux_constraint"][0])
    scale, flux = minos_scales(files)
    one = s1_blocks(files, a.s1_assembly, place)
    signs = v.lateral_signs(one["v"], saved_differences(files, place, scale))
    controls["2"] = {"pass": True, **control2(files, a.originals, place, one, w_flux)}
    ms = members(files, a.reruns)
    got = read_all(ms, place, scale, a.jobs)
    for n in ms:
        need(n.startswith("lat_") or got[n]["input"] == s1.INPUT_NPZ_SHA256, f"{n}: it was not made from the 135 MeV analysis's input")
    lateral = {got[f"lat_{b}_{i}_b-_j-.union.npz"]["input"] for b in s1.LATERAL_BANDS for i in (0, 1)}
    need(len(lateral | {s1.INPUT_NPZ_SHA256}) == 11, "two lateral endpoints share an input, or use the central's")
    need(all(got[n]["flux"] == flux for n in scale), "the MINOS factors were made for another flux")
    controls["1"] = {"pass": True, "members": len(got), "files": 2 * len(got)}
    controls["3"] = {"pass": True, "max_rel": max(g["resum"] for g in got.values())}
    m, four = measure(got, w_flux, signs, cells, lambda: half_2d(files, a.half2d, cells))
    controls["4"] = {"pass": True, **four}
    texts = {"bins-own.tsv": table(m, cells, "own"), "bins-published.tsv": table(m, cells, "published"), "readout.json": json.dumps(readout(m, cells), indent=1, allow_nan=False) + "\n"}
    seen = dict(files.seen)
    for name in ms:
        need(not set(seen) & set(got[name]["seen"]), f"{name}: two files under one label")
        seen |= got[name]["seen"]
    texts["controls.json"] = json.dumps(plain({"schema": "v2-covcmp-controls/1", "status": STATUS, "controls": controls, **code, "numpy": np.__version__,
                                               "lateral_signs": signs, "outputs_sha256": {k: sha(x.encode()) for k, x in texts.items()}, "inputs_sha256": seen}), indent=1, allow_nan=False) + "\n"
    a.out.mkdir(mode=0o700)
    try:
        for name, text in texts.items():
            with open(a.out / name, "x") as fh:
                fh.write(text)
    except BaseException:                                      # half an output is none: this run made the folder and everything in it
        for name in texts:
            (a.out / name).unlink(missing_ok=True)
        a.out.rmdir()
        raise
    return {"controls": ["1", "2", "3", "4", "5"], "files_read": len(seen), "outputs": {k: sha(x.encode()) for k, x in texts.items()}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    for k in ("--reruns", "--originals", "--s1-assembly", "--half2d", "--out"):
        p.add_argument(k, type=Path, required=True)
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args(argv)
    try:
        r = run(a)
    except Stop as e:
        print(f"STOP {e}")
        return 3
    except (Exception, SystemExit) as e:                       # a helper's own refusal, or an error nobody expected: no text of it, only where
        at = traceback.extract_tb(e.__traceback__)[-1]
        print(f"STOP {type(e).__name__} at {Path(at.filename).name}:{at.lineno}")
        return 3
    print(f"controls passed: {' '.join(r['controls'])}; files read at their sha256: {r['files_read']}")
    for k, x in r["outputs"].items():
        print(f"{x}  {k}")
    print("WRITTEN: values only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
