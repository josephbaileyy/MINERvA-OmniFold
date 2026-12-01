#!/usr/bin/env python3
"""IBUCOV-F readout (IBUCOV-F-DECLARATION.md sections 2-4 and 7): IBU's covariance at each tune from the verified unit
products, IBU's nulls, grades R (reduced matrix, primary) and F (full, C_model carried), the labels and the comparison;
and the OmniFold side (C-OF-E, C-OF-S, C-RECON-OF, C-FLUX, and grade R frozen at the binding).

Local only. Like IBUCOV-P's amendment 1, it runs with none of the four thread variables set (the environment of
OmniFold's committed records), and refuses otherwise. ``re2c_rollup.flux_weights``/``x01`` are never called.

    env -u OMP_NUM_THREADS -u OPENBLAS_NUM_THREADS -u MKL_NUM_THREADS -u VECLIB_MAXIMUM_THREADS \\
        python3 -I -B ibucov_f_readout.py freeze --repo R --blocks-dir D --out of_grade_r.json
    ... ibucov_f_readout.py readout --repo R --blocks-dir D --units U --scale S --frozen F --bound B --out ibucov_f.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ibucov_f_core as core  # noqa: E402

FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
TUNES = ("AR23", "G18")
KS = (10, 5)
MINOS = "Muon_Energy_MINOS"
X01_TOL = 1e-15            # re2c_rollup.py:103
TOL_OF = 1e-12
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
SCALE_SHA = "8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d"   # minos_rescaled.npz
MAP_SHA = "956531e3b761aaf08d40c6ab8d917ba5f19dab5947b72607e6a34d0d3f7f83ae"     # g2r_prepare.json map_npz_sha256
DATA_SHA = {"G18": "82c33320ceb9ce96967850148f97cbf873654609f0f8e1ac31b1491d5dd72eee",    # pseudo_b.json realization
            "AR23": "7f2b1e7165ce2e0f3433fdcc3ccfb9e27d05d29bbe7e3cbca879efc6d6fad645"}
UNIT_CONTROLS = {"central": {"C-G2R", "C-FILL", "C-ROO", "C-SIM", "C-DATA", "C-CELLS"},     # ibucov_f_unit.CONTROLS
                 "universe": {"C-G2R", "C-FILL", "C-ROO", "C-DATA", "C-MAP", "C-CELLS"},
                 "lateral": {"C-G2R", "C-FILL", "C-ROO", "C-DATA", "C-CELLS"},
                 "replica": {"C-G2R", "C-FILL", "C-ROO", "C-DATA", "C-SEED", "C-CELLS"}}
TOL_NULLU = 1e-8           # RE-2's null-universe rule (declaration section 5, C-NULLU)
CMODEL = ("2d-unfolding/pv2d/cmodel/cmodel_2d.json",
          "aabc66d106a49484d486fb055bfb4280187898f98ca406e010f153af57702dd0")
C_MODEL_SHA = "11fe68188bd31a35103f5eb4708bd6a7cdab8965164680caa6671c509dcd3470"
IBUCOV_P = (FD + "/ibu-coverage-p-20261128/ibucov_p.py",
            "c3ea238a4d732e4e6b29811f000e7f622181e14b404b38085e529ed9ed23051c")
MODULES = {
    "2d-unfolding/cov2d/cov2d.py": "76cbceba395bc6bbf8fc5cce9cf44fc0f21354dff8591cbdee578e0fddcaf8ed",
    "2d-unfolding/cov2d/cov2d_score.py": "6616e14ef32699ac38297382372cb697185212449963b96aed4f40be0b21fe8c",
    "2d-unfolding/cov2d/cov2d_readouts.py": "a288592ff0a726d6a726809f18c50fbadbfdbc1c9e1f10d22e560122f712474b",
    "2d-unfolding/cov2d/cov2d_readout.py": "0c3ad137be128691cce7bbe3ec72493b76791e761e6cd897f75aaf0a4fc7444f",
    "2d-unfolding/cov2d/cov2d_null.py": "a92c0506d1ff86f497ee9d2c5bbb884aaed93320d2b7d5551f84885ad8a561b2",
    "nd-unfolding/fd_1b_null.py": "ec1402db5cbb5ca3002d7e45a714319d90a8b93654005d688b304a69caab4d38",
    "nd-unfolding/fd_1b_mc.py": "936e1957d330e24d3eaab5f6c53d30b5be42a96f76daac07d527be97c0af30e2",
    "2d-unfolding/pv2d/cmodel/build_cmodel.py": "caba2265675a8097b5dd06a055124ec988a3b83e34eb7deebdc7b8ac4b397eae",
}


class Stop(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pinned(path: Path, want: str) -> bytes:
    b = path.read_bytes()
    if sha(b) != want:
        raise Stop(f"C-PIN: {path} is {sha(b)[:12]}..., not {want[:12]}...")
    return b


def load(repo: Path) -> dict:
    """The imported modules, each checked by sha before import and tied to its file after; IBUCOV-P's module for
    the shared inputs, pins and the T2A split."""
    pins = dict(MODULES)
    for rel, want in pins.items():
        pinned(repo / rel, want)
    for p in (repo / "nd-unfolding", repo / "2d-unfolding" / "cov2d", repo / "2d-unfolding" / "pv2d" / "cmodel"):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    import build_cmodel as bc     # noqa: E402
    import cov2d as c             # noqa: E402
    import cov2d_null as cn       # noqa: E402
    import cov2d_readout as crd   # noqa: E402
    import cov2d_readouts as cr   # noqa: E402
    import cov2d_score as cs      # noqa: E402
    import fd_1b_mc as mc         # noqa: E402
    import fd_1b_null as nl       # noqa: E402
    for mod in (bc, c, cn, crd, cr, cs, mc, nl):
        rel = next(r for r in pins if r.endswith("/" + Path(mod.__file__).name))
        if Path(mod.__file__).resolve() != (repo / rel).resolve():
            raise Stop(f"C-PIN: {mod.__name__} imported from {mod.__file__}, not {repo / rel}")
    src = pinned(repo / IBUCOV_P[0], IBUCOV_P[1])
    spec = importlib.util.spec_from_loader("ibucov_p", loader=None)
    ip = importlib.util.module_from_spec(spec)
    exec(compile(src, str(repo / IBUCOV_P[0]), "exec"), ip.__dict__)
    return {"bc": bc, "c": c, "cn": cn, "crd": crd, "cr": cr, "cs": cs, "nl": nl, "ip": ip}


def c_model(repo: Path, bc) -> np.ndarray:
    """cov2d_blocks.c_model's matrix, read locally (os.O_NOATIME is unavailable on macOS; this is a committed file)."""
    M = json.loads(pinned(repo / CMODEL[0], CMODEL[1]))
    C = bc.cmodel(np.asarray(M["S"], np.float64))
    if bc.matrix_sha256(C) != C_MODEL_SHA:
        raise Stop(f"C-CMODEL: C_model's matrix sha256 is {bc.matrix_sha256(C)[:12]}..., not {C_MODEL_SHA[:12]}...")
    return C


def canonical(o) -> bytes:
    return json.dumps(o, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


# ------------------------------------------------------------------------------------------- the OmniFold side
def of_side(T: str, d: dict, m: dict, n_mc: int | None = None) -> dict:
    """C-OF-E, C-OF-S, C-RECON-OF, C-FLUX, C-IBUB-ID, C-SEEDS and OmniFold's grade R at one tune. ``d`` is IBUCOV-P's
    read_tune output (it pins every committed input and the blocks_g2r copy)."""
    c, cn, crd, cr, cs = (m[k] for k in ("c", "cn", "crd", "cr", "cs"))
    B, I = d["blocks"], d["ibub"]
    ctl = {}

    def check(name, ok, **detail):
        ctl[name] = {"pass": bool(ok), **detail}
        if not ok:
            raise Stop(f"{name} failed at {T}: {detail}")

    seeds = [int(s) for s in I["seeds"]]
    check("C-SEEDS", seeds == list(c.TOY_SEEDS[T]) and d["E_seeds"] == list(c.TOY_SEEDS[T]))
    x_true, x_of = np.asarray(I["x_true"], np.float64), np.asarray(I["x_of"], np.float64)
    check("C-IBUB-ID", np.array_equal(x_true + np.asarray(I["E_of"], np.float64), x_of))
    fc = core.flux_check(B["w_flux"])
    check("C-FLUX", fc.pop("pass"), **fc)
    rec = core.recon_of(B, c.ORDER, c.LATERAL_BANDS, c.FLUX, MINOS)
    check("C-RECON-OF", rec.pop("pass"), **rec)
    bands = {k[len("band__"):]: v for k, v in B.items() if k.startswith("band__")}
    D = cs.lateral_deltas(bands, B["minos_x"])
    C = np.asarray(B["C_T"], np.float64)
    E_of = np.asarray(cs.errors(x_of, x_true, d["pseudo_a"]["natures"], D, C)[0])
    check("C-OF-E", m["ip"].rel_close(E_of, d["E_committed"], TOL_OF), tol=TOL_OF)
    sa = crd.jsonable(cr.spread_alone(E_of, C, B["C_model_abs"]))
    ref = d["score"]["readouts"]["spread_alone"]
    check("C-OF-S", all(m["ip"].rel_close(sa[k], ref[k], 1e-12) for k in ("p_hat", "pull_mean", "pull_sd")))
    red = core.reduced({k: B[k] for k in ("C_T", "C_stat", "C_norm", "C08", "C_model_abs")})
    kw = {} if n_mc is None else {"n_mc": n_mc}            # tests only; the declared 2,000,000 otherwise
    nr = cn.null_at_T(red, bands, B["minos_x"], B["w_flux"], **kw)
    weak = np.asarray(d["clip"]["b"][T]["variance_ratio"]["option_1_clipped"], np.float64)
    flat = [int(i) for i in np.flatnonzero(B["rep"])]
    g = cs.score(E_of, red["C_T"], nr["null"], T, flat, weak, [], chol_tol=crd.cholesky_tol(red["C_T"])["tol"])
    return {"controls": ctl, "E_of": E_of, "flat": flat, "weak": weak,
            "grade_R": {"null": crd.jsonable(nr), "grade": crd.jsonable(g)},
            "R3_R": m["ip"].t2a_split(E_of, red["C_T"], m["nl"])}


def freeze(repo: Path, blocks_dir: Path, m: dict, n_mc: int | None = None) -> dict:
    """OmniFold's grade R at both tunes, before any IBU unit runs (declaration section 3); its sha256 is committed."""
    out = {"schema": "ibucov-f-of-grade-r/1", "tunes": {}}
    for T in TUNES:
        r = of_side(T, m["ip"].read_tune(T, repo, blocks_dir), m, n_mc)
        out["tunes"][T] = {"controls": r["controls"], "grade_R": r["grade_R"], "R3_R": r["R3_R"]}
    return out


# ------------------------------------------------------------------------------------------- the IBU side
def unit_names(T: str, c) -> dict:
    """Every declared unit of tune T (declaration section 2): 566 names, by role."""
    uni = {b: [f"uni_{T}_{b}_{i}" for i in range(c.BANDS[b])] for b in c.ORDER}
    lat = {b: [f"lat_{T}_{b}_{u}" for u in (0, 1)] for b in c.LATERAL_BANDS}
    rep = [f"rep_{T}_s42_{n}" for n in range(1, 301)]
    c08 = {s: [f"rep_{T}_s{s}_{n}" for n in range(1, core.C08_REPLICAS + 1)] for s in core.C08_SEEDS[1:]}
    return {"central": f"central_{T}", "universe": uni, "lateral": lat, "replica": rep, "c08": c08}


def all_names(names: dict) -> list:
    out = [names["central"], *names["replica"]]
    out += [n for v in names["universe"].values() for n in v]
    out += [n for v in names["lateral"].values() for n in v]
    out += [n for v in names["c08"].values() for n in v]
    return out


def read_nofollow(path: Path) -> bytes:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        with os.fdopen(fd, "rb") as fh:
            return fh.read()
    except BaseException:
        raise


def verify_fetch(units: Path, declared: set) -> dict:
    """The fetched products against the node SHA256SUMS (declaration section 7): every listed file present, regular,
    read O_NOFOLLOW and at its digest; every product file listed; the .done names exactly the declared units."""
    sums = {}
    for ln in read_nofollow(units / "SHA256SUMS").decode().splitlines():
        if ln.strip():
            digest, name = ln.split(None, 1)
            if "/" in name or name in sums:
                raise Stop(f"C-FETCH: SHA256SUMS line {ln!r} is not one plain, new file name")
            sums[name] = digest
    present = {p.name for p in units.iterdir() if p.name != "SHA256SUMS"}
    if present != set(sums):
        raise Stop(f"C-FETCH: files and SHA256SUMS differ: {sorted(present ^ set(sums))[:5]}")
    for name, digest in sums.items():
        if (units / name).is_symlink() or sha(read_nofollow(units / name)) != digest:
            raise Stop(f"C-FETCH: {name} is a link or not at its SHA256SUMS digest")
    done = {n[:-len(".done")] for n in present if n.endswith(".done")}
    if done != declared:
        raise Stop(f"C-COMPLETE: the markers are not exactly the declared units: {sorted(done ^ declared)[:5]}")
    return {"pass": True, "files": len(sums)}


def read_unit(units: Path, name: str, bound: dict) -> dict:
    """One unit: its marker PASS by this campaign's job and deploy, its npz at the marker's digest, its controls all
    pass. Returns {"ks", "xsec" (K x 224), "meta"}."""
    mk, npz_p = units / f"{name}.done", units / f"{name}.npz"
    for p in (mk, npz_p):
        if p.is_symlink() or not p.is_file():
            raise Stop(f"C-COMPLETE: {p.name} is missing or not a regular file")
    marker = json.loads(mk.read_text())
    if marker.get("unit") != name or marker.get("verdict") != "PASS":
        raise Stop(f"C-COMPLETE: {name}'s marker is not this unit's PASS ({marker.get('verdict')})")
    if marker.get("job") not in bound["jobs"] or marker.get("deploy_head") != bound["deploy_head"]:
        raise Stop(f"C-COMPLETE: {name} was not written by this campaign's jobs at its deploy")
    b = read_nofollow(npz_p)
    if sha(b) != marker.get("sha256"):
        raise Stop(f"C-COMPLETE: {name}.npz is not at its marker's digest")
    root_p = units / f"{name}.root"
    if root_p.is_symlink() or not root_p.is_file() or sha(read_nofollow(root_p)) != marker.get("root_sha256"):
        raise Stop(f"C-COMPLETE: {name}.root is missing or not at its marker's digest")
    with np.load(io.BytesIO(b), allow_pickle=False) as z:
        ks, xs, meta = [int(k) for k in z["ks"]], np.asarray(z["xsec"], np.float64), json.loads(str(z["meta"]))
    ctl = meta.get("controls") or {}
    kind = {"central": "central", "uni": "universe", "lat": "lateral", "rep": "replica"}[name.split("_", 1)[0]]
    if meta.get("unit") != name or set(ctl) != UNIT_CONTROLS[kind] or not all(v.get("pass") is True
                                                                               for v in ctl.values()):
        raise Stop(f"C-COMPLETE: {name}'s meta names another unit, or its controls are not the declared set, all pass")
    tune = name.split("_")[1]
    if (ctl["C-DATA"].get("dataFileSha256") != DATA_SHA[tune]
            or meta.get("job") != marker.get("job") or meta.get("deploy_head") != bound["deploy_head"]):
        raise Stop(f"C-COMPLETE: {name} read another realization, or its meta's job/deploy differ from its marker")
    if not all(k in ks for k in KS) or xs.shape != (len(ks), core.NX * core.NY):
        raise Stop(f"C-COMPLETE: {name} lacks K in {KS} or has xsec {xs.shape}")
    return {"ks": ks, "xsec": xs, "meta": meta}


def at_k(u: dict, K: int) -> np.ndarray:
    return u["xsec"][u["ks"].index(K)]


PILOT = ("uni_G18_MaRES_0", "uni_G18_NormDISCC_0", "lat_G18_Muon_Energy_MINOS_0", "central_G18", "rep_G18_s42_1",
         "rep_G18_s45_1")


def map_link(meta: dict) -> dict:
    """A universe unit's C-MAP map_check (ibucov_f_unit.map_check), or {}."""
    return ((meta.get("controls") or {}).get("C-MAP") or {}).get("map_check") or {}


def cmap_ok(meta: dict, universe: str) -> bool:
    """C-MAP for one universe unit (BINDING-3): its map check passed, the bound map is G2R's (MAP_SHA), the map the
    driver read is the re-pathed map that check hashed, and the driver ran the unit's universe."""
    mm, mc = meta.get("miss_map") or {}, map_link(meta)
    return bool(mc.get("pass") is True and mc.get("bound_sha256") == MAP_SHA
                and mm.get("sha256") == mc.get("staged_sha256") and mm.get("universe") == universe)


def universe_of(name: str) -> str:
    """uni_<T>_<BAND>_<IDX> -> BAND:IDX."""
    band, idx = name.split("_", 2)[2].rsplit("_", 1)
    return f"{band}:{idx}"


def pilot_check(units: Path, bound: dict, rep: np.ndarray) -> dict:
    """The pilot's controls (declaration section 5): the six units verified as any unit (C-FETCH, C-COMPLETE with
    their declared controls, C-MAP and C-SEED45 inside them), C-X01 against the central, and C-NULLU: NormDISCC:0's
    cross section equals the central's to 1e-8 per cell at K = 10 and K = 5. Any failure is reprice rule 3."""
    verify_fetch(units, set(PILOT))
    U = {n: read_unit(units, n, bound) for n in PILOT}
    rep = np.asarray(rep, bool)
    nullu = {}
    for K in KS:
        a, b = at_k(U["uni_G18_NormDISCC_0"], K)[rep], at_k(U["central_G18"], K)[rep]
        nullu[str(K)] = float(np.max(np.abs(a - b) / np.abs(b)))
    f_c = np.asarray(U["central_G18"]["meta"]["hflux_pt"], np.float64)
    f_m = np.asarray(U["lat_G18_Muon_Energy_MINOS_0"]["meta"]["hflux_pt"], np.float64)
    x01 = float(np.abs(f_m - f_c).max() / np.abs(f_c).max())
    seeds = {n: U[n]["meta"].get("refinement_random_state") for n in ("rep_G18_s42_1", "rep_G18_s45_1")}
    mm = U["uni_G18_MaRES_0"]["meta"].get("miss_map") or {}
    unis = [n for n in PILOT if n.startswith("uni_")]
    staged = sorted({str(map_link(U[n]["meta"]).get("staged_sha256")) for n in unis})
    out = {"C-NULLU": {"max_rel": nullu, "tol": TOL_NULLU, "pass": all(v <= TOL_NULLU for v in nullu.values())},
           "C-X01": {"max_rel": x01, "pass": x01 <= X01_TOL},
           "C-SEED45": {"random_state": seeds, "pass": seeds == {"rep_G18_s42_1": 45, "rep_G18_s45_1": 48}},
           "C-MAP": {"miss_map": mm, "staged_sha256": staged,
                     "pass": all(cmap_ok(U[n]["meta"], universe_of(n)) for n in unis) and len(staged) == 1},
           "seconds": {n: U[n]["meta"].get("seconds") for n in PILOT}}
    out["pass"] = all(v["pass"] for k, v in out.items() if k.startswith("C-"))
    return out


def ibu_tune(T: str, units: Path, bound: dict, scale: np.ndarray, C_model: np.ndarray, d: dict, of: dict,
             m: dict, n_mc: int | None = None, null_sink=None) -> dict:
    """IBU's blocks, nulls, grades R and F, and labels at one tune, for each K."""
    c, cn, crd, cs = (m[k] for k in ("c", "cn", "crd", "cs"))
    names = unit_names(T, c)
    B = d["blocks"]
    rep = np.asarray(B["rep"], bool)
    U = {n: read_unit(units, n, bound) for n in all_names(names)}
    ctl = {"C-COMPLETE": {"pass": True, "units": len(U)}}
    staged = set()
    for b, labs in names["universe"].items():                    # C-MAP on every universe unit
        for i, n in enumerate(labs):
            if not cmap_ok(U[n]["meta"], f"{b}:{i}"):
                raise Stop(f"C-MAP failed at {T}: {n} names {U[n]['meta'].get('miss_map')} with {map_link(U[n]['meta'])}")
            staged.add(map_link(U[n]["meta"]).get("staged_sha256"))
    if len(staged) != 1:
        raise Stop(f"C-MAP failed at {T}: the universe units read {len(staged)} re-pathed maps, not one")
    for n in all_names(names):                                    # --miss-map only on universe units
        if not n.startswith("uni_") and U[n]["meta"].get("miss_map") is not None:
            raise Stop(f"C-MAP failed at {T}: {n} is not a universe unit and carries a miss-map")
    ctl["C-MAP"] = {"pass": True}
    for s, labs in [(42, names["replica"][:core.C08_REPLICAS])] + list(names["c08"].items()):   # C-SEED45, per seed
        for n in labs:
            rs = U[n]["meta"].get("refinement_random_state")
            if rs != s + 3:
                raise Stop(f"C-SEED45 failed at {T}: {n} refinement random_state {rs}, want {s + 3}")
    ctl["C-SEED45"] = {"pass": True}
    flux_c = np.asarray(U[names["central"]]["meta"]["hflux_pt"], np.float64)
    for n in names["lateral"][MINOS]:                             # C-X01
        f = np.asarray(U[n]["meta"]["hflux_pt"], np.float64)
        rel = float(np.abs(f - flux_c).max() / np.abs(flux_c).max())
        if not rel <= X01_TOL:
            raise Stop(f"C-X01 failed at {T}: {n} hFlux_pt differs from the central's by {rel}")
    ctl["C-X01"] = {"pass": True, "tol": X01_TOL}
    natures = d["pseudo_a"]["natures"]
    I = d["ibub"]
    x_true = np.asarray(I["x_true"], np.float64)
    out = {"controls": ctl, "K": {}}
    for K in KS:
        vec = lambda n: at_k(U[n], K)[rep]                       # noqa: E731
        bad = [n for n in U if not np.all(np.isfinite(at_k(U[n], K)[rep]))]
        if bad:
            raise Stop(f"C-CELLS failed at {T}, K={K}: {bad[:5]}")
        x_T = vec(names["central"])
        bands = {b: np.stack([vec(n) for n in labs]) for b, labs in names["universe"].items()}
        bands.update({b: np.stack([vec(n) for n in labs]) for b, labs in names["lateral"].items()})
        minos_x = core.x01(np.stack([at_k(U[n], K) for n in names["lateral"][MINOS]]), scale, rep)
        X_rep = np.stack([vec(n) for n in names["replica"]])
        Y = np.stack([X_rep[:core.C08_REPLICAS]] + [np.stack([vec(n) for n in names["c08"][s]])
                                                     for s in core.C08_SEEDS[1:]])
        blocks = core.assemble(x_T, bands, minos_x, B["w_flux"], X_rep, Y, C_model, c.ORDER, c.LATERAL_BANDS,
                               c.FLUX, MINOS)
        p = core.psd(blocks["C_T"])
        if not p["pass"]:
            raise Stop(f"C-PSD failed at {T}, K={K}: {p}")
        kw = {} if n_mc is None else {"n_mc": n_mc}
        nf = cn.null_at_T(blocks, bands, minos_x, B["w_flux"], **kw)
        red = core.reduced(blocks)
        nr = cn.null_at_T(red, bands, minos_x, B["w_flux"], **kw)
        nulls = {"full": crd.jsonable(nf), "red": crd.jsonable(nr)}
        null_shas = {k: sha(canonical(v)) for k, v in nulls.items()}
        if null_sink is not None:          # each null written, and its sha256 printed, before any error is graded
            null_sink(T, K, nulls, null_shas)
        D = cs.lateral_deltas(bands, minos_x)
        E = np.asarray(cs.errors(x_true + np.asarray(I[f"E_ibu{K}"], np.float64), x_true, natures, D,
                                 blocks["C_T"])[0])
        gF = cs.score(E, blocks["C_T"], nf["null"], T, of["flat"], of["weak"], [],
                      chol_tol=crd.cholesky_tol(blocks["C_T"])["tol"])
        gR = cs.score(E, red["C_T"], nr["null"], T, of["flat"], of["weak"], [],
                      chol_tol=crd.cholesky_tol(red["C_T"])["tol"])
        out["K"][str(K)] = {
            "blocks_sha256": {k: hashlib.sha256(np.ascontiguousarray(v, "<f8").tobytes()).hexdigest()
                              for k, v in blocks.items()},
            "psd": p, "null_full": nulls["full"], "null_red": nulls["red"],
            "null_full_sha256": null_shas["full"], "null_red_sha256": null_shas["red"],
            "grade_F": crd.jsonable(gF), "grade_R": crd.jsonable(gR),
            "R3_F": m["ip"].t2a_split(E, blocks["C_T"], m["nl"]), "R3_R": m["ip"].t2a_split(E, red["C_T"], m["nl"]),
            "labels": {"R": core.label(f"IBU{K}", "R", gR), "F": core.label(f"IBU{K}", "F", gF)}}
    return out


def readout(repo: Path, blocks_dir: Path, units: Path, scale_p: Path, frozen_p: Path, frozen_sha: str,
            bound: dict, m: dict, n_mc: int | None = None, null_sink=None) -> dict:
    scale = np.load(io.BytesIO(pinned(scale_p, SCALE_SHA)), allow_pickle=False)["scale"]
    frozen = json.loads(pinned(frozen_p, frozen_sha))
    C_model = c_model(repo, m["bc"])
    rec = {"schema": "ibucov-f/1", "tunes": {}, "frozen_of_grade_r_sha256": frozen_sha,
           "n_mc_override": n_mc}
    per = {}
    declared = {n for T in TUNES for n in all_names(unit_names(T, m["c"]))}
    try:
        rec["fetch"] = verify_fetch(units, declared)
    except Exception as e:    # noqa: BLE001
        rec["fetch"] = {"pass": False, "why": f"{type(e).__name__}: {e}"}
    for T in TUNES:
        ofrec = None
        try:
            if not rec["fetch"]["pass"]:
                raise Stop(f"C-FETCH/C-COMPLETE: {rec['fetch']['why']}")
            d = m["ip"].read_tune(T, repo, blocks_dir)
            of = of_side(T, d, m, n_mc)
            now = {"controls": of["controls"], "grade_R": of["grade_R"], "R3_R": of["R3_R"]}
            if canonical(now) != canonical(frozen["tunes"][T]):
                raise Stop(f"C-OF-R failed at {T}: OmniFold's grade R does not reproduce the frozen record")
            of["controls"]["C-OF-R"] = {"pass": True}
            g_full = d["score"]["grade"]
            ofrec = {"of_controls": of["controls"], "of_grade_R": of["grade_R"]["grade"], "of_R3_R": of["R3_R"],
                     "of_label_R": core.label("OF", "R", of["grade_R"]["grade"]),
                     "of_grade_F_committed": {k: g_full.get(k) for k in ("verdict", "joint_count", "k_joint", "ndf",
                                                                          "flagged_cells", "chi2_mean_over_ndf")},
                     "of_label_F": core.label("OF", "F", g_full)}
            ib = ibu_tune(T, units, bound, scale, C_model, d, of, m, n_mc, null_sink=null_sink)
            rec["tunes"][T] = {"status": "OK", **ofrec, **ib}
            per[T] = {"OF": of["grade_R"]["grade"], **{f"IBU{K}": ib["K"][str(K)]["grade_R"] for K in KS},
                      "invalid": False}
        except Exception as e:     # noqa: BLE001  any failure: INVALID at that tune, never a traceback without a record
            rec["tunes"][T] = {"status": "INVALID", "why": f"{type(e).__name__}: {e}", **(ofrec or {})}
            per[T] = {"OF": {"verdict": "INVALID"}, **{f"IBU{K}": {"verdict": "INVALID"} for K in KS}, "invalid": True}
    rec["comparison"] = {f"IBU{K}": core.comparison({T: {"OF": per[T]["OF"], f"IBU{K}": per[T][f"IBU{K}"],
                                                         "invalid": per[T]["invalid"]} for T in TUNES}, f"IBU{K}")
                         for K in KS}
    rec["status"] = "OK" if all(rec["tunes"][T]["status"] == "OK" for T in TUNES) else "STOP"
    return rec


def write(rec: dict, out: Path) -> int:
    """A tune that cannot be serialized finitely becomes INVALID (C-FINITE) on its own; the rest of the record stays."""
    for T, t in list((rec.get("tunes") or {}).items()):
        try:
            json.dumps(t, allow_nan=False)
        except (TypeError, ValueError) as e:
            rec["tunes"][T] = {"status": "INVALID", "why": f"C-FINITE: {e}"}
            rec["status"] = "STOP"
    try:
        text = json.dumps(rec, indent=1, allow_nan=False) + "\n"
    except (TypeError, ValueError) as e:
        rec = {"status": "STOP", "why": f"C-FINITE: {e}"}
        text = json.dumps(rec, indent=1) + "\n"
    out.write_text(text)
    print(f"IBUCOV-F {rec.get('status')} -> {out} sha256 {sha(text.encode())}")
    return 0 if rec.get("status") == "OK" else 8


def blas_env() -> dict:
    import scipy
    deps = np.show_config(mode="dicts")["Build Dependencies"]
    keep = ("name", "version", "openblas configuration")
    return {"python": sys.version.split()[0], "numpy": np.__version__, "scipy": scipy.__version__,
            "blas": {k: deps["blas"].get(k) for k in keep}, "lapack": {k: deps["lapack"].get(k) for k in keep},
            "thread_vars": {k: os.environ.get(k) for k in THREAD_VARS}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    for name in ("freeze", "readout"):
        p = sub.add_parser(name)
        p.add_argument("--repo", required=True, type=Path)
        p.add_argument("--blocks-dir", required=True, type=Path)
        p.add_argument("--out", required=True, type=Path)
    r = sub.choices["readout"]
    r.add_argument("--units", required=True, type=Path)
    r.add_argument("--scale", required=True, type=Path)
    r.add_argument("--frozen", required=True, type=Path)
    r.add_argument("--frozen-sha", required=True)
    r.add_argument("--bound", required=True, type=Path, help="JSON: jobs (from sacct and the submission log), deploy_head")
    a = ap.parse_args(argv)
    env = blas_env()
    if any(v is not None for v in env["thread_vars"].values()):
        return write({"status": "STOP", "why": "a thread variable is set (the readout runs in the committed records' "
                      "environment)", "env": env}, a.out)
    try:
        m = load(a.repo)
        if a.mode == "freeze":
            rec = {**freeze(a.repo, a.blocks_dir, m), "status": "OK"}
        else:
            def null_sink(T, K, nulls, shas):        # written, and its sha256 printed, before any error is graded
                for kind, rec_ in nulls.items():
                    p = a.out.with_name(f"{a.out.stem}.null_{T}_K{K}_{kind}.json")
                    p.write_bytes(canonical(rec_))
                    print(f"NULL {T} K={K} {kind} sha256 {shas[kind]} -> {p}", flush=True)
            rec = readout(a.repo, a.blocks_dir, a.units, a.scale, a.frozen, a.frozen_sha,
                          json.loads(a.bound.read_text()), m, null_sink=null_sink)
    except Exception as e:      # noqa: BLE001
        rec = {"status": "STOP", "why": f"{type(e).__name__}: {e}"}
    rec["env"] = env
    return write(rec, a.out)


if __name__ == "__main__":
    sys.exit(main())
