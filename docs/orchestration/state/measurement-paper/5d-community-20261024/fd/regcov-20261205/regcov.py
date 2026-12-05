#!/usr/bin/env python3
"""REGCOV: a field-standard covariance for unions of fine cells (DESIGN.md in this directory, sha256 45a9aa90…,
approved by the director on 2026-12-05 with choices (b) = E_avail >= 1.5 x W >= 1.8, the fetch, and Tune v1 + NuWro CH).

Two stages, run separately, each writing to a fresh directory:
  --stage crep     C-REP: S1's recipe on S1's own 16-cell functional matrix, against s1_assembly.json's recorded
                   per-group relative sigma (and U16 x_central against DP's f). Prints no region number.
  --stage regions  refuses unless --crep names a C-REP record that passed and is committed and unmodified in git.
                   Then V_field, f_R and z on the regions (a), (b), (a1), (a2).

v1.1 (2026-12-05, after the two-family read r1, with the director's order): the regions stage binds to the approved
C-REP record (its sha256 given by the launcher, schema, stage, pass, the same code sha and the same input pins); C-PSD
is scale-relative (eigenvalues >= -1e-12 lambda_max, rank and lambda_min recorded, no repair; the 4x4 has rank 3 by
construction since (a) = (a1) + (a2)); prediction() checks the edges, shape, finiteness and sumw2 >= 0; C-REGION's
expected cell counts are literals. The computation is unchanged.

Every input is checked against a sha256 before it is read: committed files by PINS, S1's products by their FILES.tsv
row, and the fetched files by fetch/fetch-list.sha256 (basename -> pin). S1's own functions are used unchanged.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

FD = "docs/orchestration/state/measurement-paper/5d-community-20261024"
HERE_REL = f"{FD}/fd/regcov-20261205"
PINS = {
    "S1J": (f"{FD}/s1/readout/s1_assembly.json",
            "81e5ef3fe8e7b055360dc43b8a8240c9b5c39c8aa6e7c507b3211d305b326b21"),
    "S1F": (f"{FD}/s1/readout/s1_assembly/FILES.tsv",
            "a44b5ed36369ead2a7170a4217ea421938a335d31656ab2026128fcb00e893f7"),
    "S1A": ("nd-unfolding/s1_assemble.py",
            "b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7"),
    "S5P": ("nd-unfolding/s5p_stage1_inspect.py",
            "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71"),
    "X01": ("docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz",
            "8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d"),
    "CONS": ("docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt",
            "e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2"),
    "NUWRO": ("docs/orchestration/state/measurement-paper/phase1/mp3b/runA/out_r2/build_k1/nuwro_CH_xsec5d_full.npz",
            "b1f2bbf50d79835ac5782a9a1170a068227ae77aa1c391c17572482cd32f3f2a"),
    "DP": (f"{FD}/fd/with-vf/data-product/fd_data_product_vf.json",
            "1a37b0820017f9e515f6e46dbf4009d0a76ef8f542975654d0c61e0a015d84e8"),
    "H2": ("nd-unfolding/pv-ladder/readouts/h2_definition.json",
            "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
    "FLIST": (f"{FD}/fd/regcov-20261205/fetch/fetch-list.sha256",
            "cf640a3f9cc5c3797dc232c6990aa41503c617eb1735bd5dba645323e17b352f"),
}
REGIONS = {   # axis -> [lo, hi) in the FINE grid's units; unnamed axes span everything
    "a": {"eavail": (0.0, 0.4), "q3": (0.4, 1.2)},
    "b": {"eavail": (1.5, 100.0), "W": (1.8, 100.0)},
    "a1": {"eavail": (0.0, 0.4), "q3": (0.4, 0.6)},
    "a2": {"eavail": (0.0, 0.4), "q3": (0.6, 1.2)},
}
REGION_ORDER = ("a", "b", "a1", "a2")
REGION_CELLS = {"a": 12096, "b": 9408, "a1": 4032, "a2": 8064}   # 224 x (3x3x6), (2x7x3), (3x1x6), (3x2x6), by hand
PSD_REL = 1e-12
GROUPS = ("stat", "flux", "interaction", "detector", "lateral", "normalization", "seed")
REL_CREP = 1e-9
REL_F = 1e-12
N_STAT = 50


class Stop(Exception):
    pass


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def need(p: Path, want: str, what: str) -> Path:
    if not p.is_file():
        raise Stop(f"C-IN {what}: missing {p}")
    got = sha256(p)
    if got != want:
        raise Stop(f"C-IN {what}: sha256 {got} != {want}")
    return p


class Inputs:
    """Pinned access to every file the build reads."""

    def __init__(self, repo: Path, fetched: Path):
        self.repo = repo
        self.p = {k: need(repo / rel, sha, k) for k, (rel, sha) in PINS.items()}
        sys.path.insert(0, str(repo / "nd-unfolding"))
        import s1_assemble  # noqa: E402  (pinned above as S1A, with s5p_stage1_inspect as S5P)
        self.s1a = s1_assemble
        self.s5p = s1_assemble.s1
        self.files = {}
        for line in self.p["S1F"].read_text().splitlines():
            if line.startswith("#") or not line.strip():
                continue
            name, sha = line.split("\t")[:2]
            self.files[name] = sha
        self.adir = self.p["S1F"].parent
        self.fetched = fetched
        self.fpins = {}
        for line in self.p["FLIST"].read_text().splitlines():
            sha, path = line.split()
            self.fpins[path.rsplit("/", 1)[1]] = sha

    def s1(self, name: str) -> np.ndarray:
        if name not in self.files:
            raise Stop(f"C-IN: {name} is not in FILES.tsv")
        return self.s1a.xs(need(self.adir / name, self.files[name], name))

    def got(self, name: str) -> Path:
        if name not in self.fpins:
            raise Stop(f"C-IN: {name} is not in fetch-list.sha256")
        return need(self.fetched / name, self.fpins[name], name)


def universe_names(inp: Inputs) -> dict[str, list[str]]:
    """The 175 universe products by band, in universe order, from FILES.tsv's S1_<band>_<i>.npz names."""
    bands: dict[str, dict[int, str]] = {}
    for name in inp.files:
        if name.startswith("S1_") and name.endswith(".npz") and not name.startswith("S1seed"):
            band, _, idx = name[3:-4].rpartition("_")
            bands.setdefault(band, {})[int(idx)] = name
    got = {b: len(v) for b, v in bands.items()}
    if got != inp.s1a.EXPECT or any(sorted(v) != list(range(len(v))) for v in bands.values()):
        raise Stop(f"C-IN: universe products {got} != {inp.s1a.EXPECT}")
    if sum(got.values()) != 175:
        raise Stop("C-IN: not 175 universes")
    return {b: [v[i] for i in sorted(v)] for b, v in sorted(bands.items())}


def region_matrix(s5p) -> np.ndarray:
    """C-REGION: one row per region, the fine volume on its cells and 0 elsewhere."""
    shape = s5p.fine_shape()
    idx = np.unravel_index(np.arange(int(np.prod(shape))), shape)
    vol = s5p.fine_volume()
    rows = []
    for r in REGION_ORDER:
        m = np.ones(vol.size, bool)
        expect = 1
        for k, ax in enumerate(s5p.AXES):
            e = np.asarray(s5p.FINE[ax], float)
            lo, hi = REGIONS[r].get(ax, (e[0], e[-1]))
            if lo not in e or hi not in e:
                raise Stop(f"C-REGION: {r} {ax} edge {lo} or {hi} is not a FINE edge")
            sel = (e[:-1] >= lo) & (e[1:] <= hi)
            m &= sel[idx[k]]
            expect *= int(sel.sum())
        if int(m.sum()) != expect or expect != REGION_CELLS[r]:
            raise Stop(f"C-REGION: {r} has {int(m.sum())} cells (selectors {expect}), expected {REGION_CELLS[r]}")
        rows.append(np.where(m, vol, 0.0))
    U = np.vstack(rows)
    if not np.array_equal(U[2] + U[3], U[0]):
        raise Stop("C-REGION: (a1) + (a2) != (a)")
    return U


def blocks_on(U: np.ndarray, inp: Inputs, stat_names: list[tuple[str, str]], central: np.ndarray | None) -> dict:
    """S1's recipe (s1_assemble.py main) on the functional matrix U, from pinned products."""
    s1a = inp.s1a
    R = np.array([U @ (inp.s1(n) if src == "s1" else s1a.xs(inp.got(n))) for src, n in stat_names])
    blocks = {"stat": np.cov(R, rowvar=False, ddof=1)}
    w = s1a.flux_weights(inp.p["CONS"])
    for b, names in universe_names(inp).items():
        X = np.array([U @ inp.s1(n) for n in names])
        blocks[f"band:{b}"] = s1a.mat_cov(X, w if b == s1a.FLUX else None)
    z = np.load(inp.p["X01"], allow_pickle=False)
    scale = np.asarray(z["scale"], float)
    pti = s1a.pt_index()
    if scale.ndim != 2 or scale.shape[0] != 2 or scale.shape[1] <= int(pti.max()):
        raise Stop(f"C-IN: X01 scale shape {scale.shape}")
    for b in s1a.LATERAL_BANDS:
        X = []
        for i in (0, 1):
            x = inp.s1(f"lat_{b}_{i}_b-_j-.npz")
            X.append(U @ (x * scale[i][pti] if b == s1a.MINOS else x))
        blocks[f"lat:{b}"] = s1a.mat_cov(np.array(X))
    if central is not None:
        f = U @ central
        blocks["normalization"] = np.outer(s1a.NORM_FRACTION * f, s1a.NORM_FRACTION * f)
    means = []
    for s in s1a.SEEDS:
        names = ([f"data_b{b}_j{100 + b}.npz" for b in s1a.SEED_REPLICAS] if s == 42 else
                 [f"S1seed{s}_b{b}_j{100 + b}.npz" for b in s1a.SEED_REPLICAS])
        means.append(np.mean([U @ inp.s1(n) for n in names], axis=0))
    blocks["seed"] = s1a.seed_block(np.array(means))
    return blocks


def grouped(blocks: dict, group_of) -> dict:
    g: dict = {}
    for k, v in blocks.items():
        g[group_of(k)] = g.get(group_of(k), 0) + v
    return g


def stat_list() -> list[tuple[str, str]]:
    return [("s1" if b <= 20 else "got", f"data_b{b}_j{100 + b}.npz") for b in range(1, N_STAT + 1)]


def stage_crep(inp: Inputs) -> dict:
    s1a = inp.s1a
    U16 = s1a.functional_matrix(s1a.fine_map(inp.p["H2"]))
    dp = json.loads(inp.p["DP"].read_text())
    f = np.asarray(dp["f"], float)
    rec = json.loads(inp.p["S1J"].read_text())["relative_sigma"]
    central = s1a.xs(inp.got("data_b-_j-.npz"))
    fc = U16 @ central
    out = {"f_central_vs_DP_max_rel": float(np.max(np.abs(fc / f - 1)))}
    ok = out["f_central_vs_DP_max_rel"] <= REL_F
    g = grouped(blocks_on(U16, inp, stat_list(), central), s1a.group_of)
    C_e = sum(g.values())
    dev = {}
    for name, C in {**g, "C_e": C_e}.items():
        if name not in rec:
            dev[name] = None
            ok = False
            continue
        mine = np.sqrt(np.clip(np.diag(C), 0, None)) / f
        want = np.asarray(rec[name], float)
        d = np.abs(mine - want) / np.where(want > 0, want, 1.0)
        dev[name] = float(np.max(np.where(want > 0, d, np.abs(mine))))
        ok &= dev[name] <= REL_CREP
    out.update({"max_rel_dev": dev, "tolerance": REL_CREP, "pass": bool(ok),
                "compared": sorted(dev), "groups_expected": sorted(list(GROUPS) + ["C_e"])})
    if sorted(dev) != out["groups_expected"]:
        out["pass"] = False
    return out


def committed_unmodified(repo: Path, p: Path) -> bool:
    rel = str(p.resolve().relative_to(repo.resolve()))
    a = subprocess.run(["git", "-C", str(repo), "ls-files", "--error-unmatch", rel], capture_output=True)
    b = subprocess.run(["git", "-C", str(repo), "diff", "--quiet", "HEAD", "--", rel], capture_output=True)
    return a.returncode == 0 and b.returncode == 0


def prediction(inp: Inputs, U: np.ndarray, key: str) -> tuple[np.ndarray, np.ndarray]:
    path = inp.got("mnvtune_v1_xsec5d.npz") if key == "tune" else inp.p["NUWRO"]
    z = np.load(path, allow_pickle=False)
    x = np.asarray(z["xsec_flat"], float)
    s2 = np.asarray(z["sumw2_flat"], float)
    if x.shape != (U.shape[1],) or s2.shape != x.shape:
        raise Stop(f"C-IN: prediction {key} shapes {x.shape} {s2.shape}")
    s5p = inp.s5p
    if tuple(int(v) for v in np.asarray(z["shape"]).ravel()) != tuple(s5p.fine_shape()):
        raise Stop(f"C-IN: prediction {key} shape field differs from the fine grid")
    for ax in s5p.AXES:
        if not np.array_equal(np.asarray(z[f"edges_{ax}"], float), np.asarray(s5p.FINE[ax], float)):
            raise Stop(f"C-IN: prediction {key} edges_{ax} differ from FINE")
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(s2)) and np.all(s2 >= 0)):
        raise Stop(f"C-IN: prediction {key} has non-finite values or negative sumw2")
    return U @ x, (U ** 2) @ s2   # sumw2_flat is per-cell variance of xsec_flat (gen5d_flux_reweight.py:679)


def check_crep(inp: Inputs, crep_path: Path, crep_sha: str) -> dict:
    """The regions stage runs only on the approved C-REP record: its sha256, committed and unmodified, schema regcov/1,
    stage crep, pass true, made by this same code from these same pinned inputs."""
    if not committed_unmodified(inp.repo, crep_path):
        raise Stop("C-REP: the record is not committed and unmodified")
    need(crep_path, crep_sha, "C-REP record")
    crep = json.loads(crep_path.read_text())
    if (crep.get("schema"), crep.get("stage")) != ("regcov/1", "crep") or crep.get("crep", {}).get("pass") is not True:
        raise Stop("C-REP: the record is not a passing regcov/1 crep record")
    if crep.get("code_sha256") != sha256(Path(__file__)):
        raise Stop("C-REP: the record was made by different code")
    if crep.get("inputs_sha256") != {k: v[1] for k, v in PINS.items()}:
        raise Stop("C-REP: the record was made from different inputs")
    return crep


def psd_check(V: np.ndarray) -> dict:
    """C-PSD, scale-relative and without repair."""
    scale = float(np.max(np.abs(V)))
    if float(np.max(np.abs(V - V.T))) > PSD_REL * scale:
        raise Stop("C-PSD: V_field not symmetric")
    ev = np.linalg.eigvalsh(V)
    if ev.min() < -PSD_REL * ev.max():
        raise Stop(f"C-PSD: V_field eigenvalue {ev.min()} below -{PSD_REL} x {ev.max()}")
    return {"eigenvalues": ev.tolist(), "lambda_min": float(ev.min()), "lambda_max": float(ev.max()),
            "rank_rel_1e-12": int(np.sum(ev > PSD_REL * ev.max())), "tolerance_rel": PSD_REL,
            "rank_note": "rank 3 by construction: (a) = (a1) + (a2); at most three of the four regions may enter an inversion"}


def stage_regions(inp: Inputs, crep_path: Path, crep_sha: str) -> dict:
    check_crep(inp, crep_path, crep_sha)
    s1a = inp.s1a
    U = region_matrix(inp.s5p)
    central = s1a.xs(inp.got("data_b-_j-.npz"))
    f = U @ central
    blocks = blocks_on(U, inp, stat_list(), central)
    g = grouped(blocks, s1a.group_of)
    V = sum(g.values())
    psd = psd_check(V)
    sig = np.sqrt(np.diag(V))
    out = {"regions": {}, "psd": psd, "V_field": V.tolist(),
           "correlation": (V / np.outer(sig, sig)).tolist(), "order": list(REGION_ORDER),
           "stat_replicas": N_STAT, "stat_variance_rel_scatter": math.sqrt(2 / (N_STAT - 1))}
    preds = {k: prediction(inp, U, k) for k in ("tune", "nuwro_ch")}
    for i, r in enumerate(REGION_ORDER):
        row = {"definition": REGIONS[r], "f": float(f[i]), "sigma": float(sig[i]), "rel_sigma": float(sig[i] / f[i]),
               "group_share_of_variance": {k: float(g[k][i, i] / V[i, i]) for k in GROUPS}}
        for k, (gp, vg) in preds.items():
            row[f"z_{k}"] = float((f[i] - gp[i]) / math.sqrt(V[i, i] + vg[i]))
            row[f"g_{k}"] = float(gp[i])
            row[f"Vg_{k}"] = float(vg[i])
        out["regions"][r] = row
    out["caveat"] = ("field-standard uncertainty: statistical and systematic universes, without the inflation, bias, "
                     "response or run-period terms of the reported covariance, and without a coverage test")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--fetched", type=Path, required=True, help="the committed fetch record's files/ directory")
    ap.add_argument("--stage", choices=("crep", "regions"), required=True)
    ap.add_argument("--crep", type=Path, help="the committed C-REP record (regions stage)")
    ap.add_argument("--crep-sha", help="the approved C-REP record's sha256 (regions stage)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.out.exists() and any(a.out.iterdir()):
        print("out directory is not empty", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True, exist_ok=True)
    res = {"schema": "regcov/1", "stage": a.stage, "code_sha256": sha256(Path(__file__)), "argv": sys.argv}
    try:
        inp = Inputs(a.repo.resolve(), a.fetched.resolve())
        res["inputs_sha256"] = {k: v[1] for k, v in PINS.items()}
        if a.stage == "crep":
            res["crep"] = stage_crep(inp)
            rc = 0 if res["crep"]["pass"] else 3
        else:
            if a.crep is None or a.crep_sha is None:
                raise Stop("C-REP: --crep and --crep-sha are required")
            res["regions"] = stage_regions(inp, a.crep.resolve(), a.crep_sha)
            rc = 0
    except Stop as e:
        res["stop"] = str(e)
        rc = 3
    (a.out / f"{a.stage}.json").write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    (a.out / "stdout.txt").write_text(f"REGCOV-{a.stage.upper()} rc={rc}" + (f" STOP {res['stop']}" if "stop" in res else "") + "\n")
    return rc


if __name__ == "__main__":
    sys.exit(main())
