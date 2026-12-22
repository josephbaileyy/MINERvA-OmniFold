#!/usr/bin/env python3
"""One set of made-up inputs for two independent projection programs, and this program's outputs on it.

    python3 shared_inputs.py make   WORK      # writes WORK/shared-inputs.npz (plain arrays) and WORK/world (the same members
                                              # as files, in the layout v2_projection.py reads); prints the digests
    python3 shared_inputs.py record WORK OUT  # runs v2_projection.py's measure on WORK/world, writes OUT/ours.npz and ours.json
    python3 shared_inputs.py compare OURS.npz THEIRS.npz      # both hold the arrays named in SHARED-INPUTS.md
    python3 shared_inputs.py example OUT [full]               # every output file once, made from OTHER seeds, to test a reader on;
                                              # `full` leaves no muon bin blank

Every number is made up from fixed seeds. No version-2 file is read. The arrays are described in SHARED-INPUTS.md."""
import contextlib
import hashlib
import io
import json
import sys
from pathlib import Path
from unittest import mock

import numpy as np

ND = Path(__file__).resolve().parents[7] / "nd-unfolding"
sys.path[:0] = [str(ND), str(ND / "tests")]
import test_v2_projection as t  # noqa: E402  (the made-up version 2 of the tests)

pj, pc, uc, va, ta, vp, vc = t.pj, t.pc, t.uc, t.va, t.ta, t.vp, t.vc
REL, FLOOR, DRAWN = 1e-12, 1e-14, 1e-10                         # agreed with limitation-resolver on 2026-12-22, before any comparison


def digest(a: dict) -> str:
    """One sha256 over the arrays themselves: names, types, shapes and bytes, in name order."""
    h = hashlib.sha256()
    for k in sorted(a):
        x = np.ascontiguousarray(a[k])
        h.update(f"{k}|{x.dtype.str}|{x.shape}|".encode() + x.tobytes())
    return h.hexdigest()


def published(u224, rng):
    """Made-up published results on the 224 muon bins, near the central: values, a well-conditioned covariance, a 2D result."""
    m = np.where(u224 > 0, u224, 0) * rng.uniform(1.01, 1.11, 224)     # the added events lift f_B by a few percent
    s = np.where(m > 0, 0.05 * m, 0)
    A = rng.normal(size=(224, 224))
    c = A @ A.T / 224 + np.eye(224)
    d = np.sqrt(np.diag(c))
    return m, c / np.outer(d, d) * np.outer(s, s), m * rng.uniform(0.98, 1.02, 224)


def old_events(rng) -> dict:
    """Events as version 1 had them: a completeness per fine cell, some cells not usable, some events off the fine grid."""
    n = 40000
    pt, pz = rng.uniform(0, 4.5, n), rng.uniform(1.5, 60, n)
    pt, pz = (np.where(np.arange(n) < n // 2, lo, x) for lo, x in ((rng.uniform(0, 1, n), pt), (rng.uniform(1.5, 10, n), pz)))
    i, j = np.digitize(pt, uc.FINE_EDGES[0]) - 1, np.digitize(pz, uc.FINE_EDGES[1]) - 1
    fine = np.ravel_multi_index((i, j, *(rng.integers(0, k, n) for k in uc.FINE_SHAPE[2:])), uc.FINE_SHAPE)
    fine[rng.choice(n, 1500, replace=False)] = -1
    return {"old/pt": pt, "old/pz": pz, "old/w": rng.uniform(0, 1, n), "old/fine_index": fine, "old/flux": np.linspace(1, 2, 14) * 1e-4,
            "old/completeness": rng.uniform(0.9, 1.1, uc.FINE_SHAPE), "old/usable": rng.uniform(size=uc.FINE_SHAPE) > 0.02}


def old_values(a: dict) -> dict:
    """Control 6's arithmetic on them: the cross section per unit area in the 205 bins, and the share of left-out events."""
    fine, w, cell = a["old/fine_index"], a["old/w"], pj.muon_cell(a["old/pt"], a["old/pz"])
    inside = fine >= 0
    use = inside & a["old/usable"].ravel()[fine]
    c = np.where(use, a["old/completeness"].ravel()[fine], 1.0)
    k = uc.v2_proj_binnings()["M205"]["reported"]
    x = pj.event_sums(cell, w, pj.per_weight(a["old/pt"], a["old/flux"], float(a["n_nucleons"]), float(a["data_pot"])), use, c) / pj.AREA
    total, left = pj.event_sums(cell, w, 1.0), pj.event_sums(cell, w, 1.0, ~inside)
    return {"old/values": x[k], "old/left_out_share": np.divide(left, total, out=np.zeros(224), where=total > 0)[k]}


def make(work: Path) -> None:
    world = work / "world"
    world.mkdir(parents=True)
    with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(t, "TUNE_V1", 0):      # the set that was compared had Tune v1 = central
        m = t.Made(world)
    e, u = m.e, m.e.u
    a = {f"union_edges_{i}": x for i, x in enumerate(uc.UNION_EDGES)}
    a.update(published_pt=np.array(uc.PUBLISHED_PT), first_reported_pz=np.array(uc.FIRST_REPORTED_PZ), cell16_of_union=uc.cells16(
        "c", ta.DEFINITION.read_bytes(), ta.FINE_MAP).cell_of_union, central=u[va.CENTRAL],
        stat=np.array([u[f"data_b{b}_j{100 + b}"] for b in range(1, 25)]),
        seed=np.array([[u[f"S1seed{s}_b{b}_j{100 + b}"] for b in range(1, 21)] for s in (45, 48, 51, 54)]),
        flux_weights=e.w, minos_scale=e.scale, normalization=np.array(0.014))
    a.update({f"universe/{b}": np.array([u[f"S1_{b}_{i}"] for i in range(n)]) for b, n in ta.sa.EXPECT.items()})
    a.update({f"lateral/{b}": np.array([u[f"lat_{b}_{i}_b-_j-"] for i in (0, 1)]) for b in ta.sa.LATERAL_BANDS})
    a.update({f"cresp/{v}": m.resp[v] for s in vc.bc.PRIMARY for v in (f"{s}_m1", f"{s}_p1")})
    a.update({f"model/{v}": x for v, x in m.model.items()})
    for P in vp.PER:
        a.update({f"period/{P}": m.per[P], f"period_truth/{P}": m.truth[P], f"exposure_share/{P}": np.array(m.share[P])})
    with np.load(m.base / "infl.npz") as z:
        a.update(C_e=z["C_e"], C_e_infl=z["C_e_infl"])
    a.update(event_xyz=m.xyz, event_w=m.w, event_prior=m.prior, event_fine_index=m.fine, flux=ta.FLUX_CV,
             n_nucleons=np.array(t.NUCLEONS), data_pot=np.array(t.POT))
    c = np.ones(uc.N_FINE)                                     # a universe that must be refused: summed over events, completeness 1
    c[::7] = 1 + 1e-6
    bad = u["S1_Flux_0"]
    a.update({"refused/union_xsec": bad * c[uc.parent_fine()].reshape(uc.UNION_SHAPE), "refused/xsec_flat": ta.fine_of(bad)})
    rng = np.random.default_rng(20261223)
    muon = np.where(np.isin(np.arange(224), uc.v2_proj_binnings()["M205"]["reported"]), np.bincount(
        16 * t.PUB[t.IDX[0]] + t.IDX[1], weights=(u[va.CENTRAL] * t.VOL).ravel(), minlength=224), 0)
    a["pub/m"], a["pub/V"], a["pub/other_2d"] = published(muon, rng)
    x = rng.uniform(1, 3, 60)                                  # the shape test with both covariances: 60 bins, 2,000 replicas
    A = rng.normal(size=(60, 60)) * 0.02
    rest = A @ A.T + np.diag((0.03 * x) ** 2)
    X = x + rng.multivariate_normal(np.zeros(60), rest * 0.3, size=2000, method="cholesky")
    B = rng.normal(size=(60, 60)) * 0.02
    Vm = B @ B.T + np.diag((0.03 * x) ** 2)
    a.update({"shape/f": x, "shape/V_rest": rest, "shape/X_stat": X, "shape/m": x + np.linalg.cholesky(Vm) @ rng.normal(size=60), "shape/V_m": Vm})
    a.update(old_events(np.random.default_rng(20261224)))
    np.savez_compressed(work / "shared-inputs.npz", **a)
    (work / "digest.txt").write_text(digest(a) + "\n")
    print(json.dumps({"arrays": len(a), "arrays_sha256": digest(a), "file_sha256": t.sha(work / "shared-inputs.npz")}))
    import pickle
    (work / "made.pickle").write_bytes(pickle.dumps(m))


def stats(a: dict, z: dict) -> dict:
    """Sections 5 and 6 on the made-up published results."""
    at = z["M205/cells"]
    f, V = z["M205/f"], z["M205/V"]
    m, Vm, sm = a["pub/m"][at], a["pub/V"][np.ix_(at, at)], np.sqrt(np.diag(a["pub/V"]))[at]
    g, w = pc.agreement(f, np.sqrt(np.diag(V)), a["pub/other_2d"][at]), pc.with_minerva(f, m, sm)
    X = a["shape/X_stat"]
    S = np.cov(X, rowvar=False, ddof=1)
    s = pc.shape_test(a["shape/f"], a["shape/V_rest"] + S, S, X, a["shape/m"], a["shape/V_m"])
    drop = int(np.argmax(f))
    (y, _), (ym, Cm) = pc.shape(f, V, drop), pc.shape(m, Vm, drop)
    sums = pj.muon_views(a["pub/m"], {k: z[f"{k}/cells"] for k in pj.MUON})
    low, sec = pc.low_eavail_share(z["P-Eav/f"], z["P-Eav/V"], z["P-Eav/cells"]), s["secondary"]
    q = pc.quadrants(z["f16"], z["C16_total"], a["pub/m"], a["pub/V"])
    return {"stat/distance_per_bin": pc.chi2(f - m, Vm) / f.size, "stat/shape_chi2_M205": pc.chi2(y - ym, Cm), "stat/ratio_mean_pull": [
        w["integral_ratio"], w["share_within_10_percent"], w["difference_over_minerva_sigma"]["mean"], w["difference_over_minerva_sigma"]["spread"]],
        "stat/agreement": [g["integral_difference"], g["n_over_1_sigma"], g["n_over_2_sigma"]],
        "stat/closer_of_30": sum(pc.closer(z[f"{k}/f"], sums[k], z[f"{k}/prior"]) for k in ("P-pT", "P-pz")),
        "stat/low_eavail": [low["share"], low["sigma"]], "stat/quadrants": [[v[k] for k in ("difference", "sigma_ours", "sigma_minerva")] for v in q.values()],
        "shape/chi2_primary": s["primary"]["chi2"], "shape/chi2_plain": sec["chi2_plain"], "shape/eigenvalue_ratios": [
            s["primary"]["eigenvalue_ratio"], sec["eigenvalue_ratio"]], "drawn/rho": [sec["rho_all"], sec["rho_half"]],
        "drawn/chi2_calibrated": sec["chi2_calibrated"], "drawn/half_over_all": [1 + c for c in sec["change_with_half_the_replicas"]]}


def record(work: Path, out: Path) -> None:
    import pickle
    m = pickle.loads((work / "made.pickle").read_bytes())
    base = m.base
    with np.load(work / "shared-inputs.npz") as z:
        a = {k: z[k] for k in z.files}
    if digest(a) != (work / "digest.txt").read_text().strip():
        raise SystemExit("shared-inputs.npz is not the one that make wrote")
    run = work / "run"
    run.mkdir()
    with contextlib.ExitStack() as s:
        for p in m.patches():
            s.enter_context(p)
        pj.empty(base / "table.npz", base / "DECL.md", base / "empty")
        m.doc["empty"] = m.pin(base / "empty/empty.json")
        m.doc["replay"] = m.put("replay.json", {"schema": "v2-projection-replay/1", "pass": True, "code_sha256": pj.code_digests()})
        t.commit(base, "GO.md")
        i = m.put("in.json", m.doc)
        rc, said = pj.measure(base / "in.json", i["sha256"], run / "projection")
        if rc:
            raise SystemExit(f"a control failed: {said}")
        stem = "S1_Flux_0"                                     # the universe that must be refused
        with np.load(m.e.rows["universe"][stem]["side"]) as z:
            side = {k: z[k] for k in z.files}
        bad = t.put_npz(run / "bad.union.npz", **{**side, "union_xsec": a["refused/union_xsec"]})
        r = m.e.rows["universe"][stem]
        try:
            uc.read_member(stem, Path(r["product"]), r["product_sha256"], bad, t.sha(bad), "139")
            refusal = None
        except SystemExit as exc:
            refusal = str(exc)
    if not refusal or "C-UNION (a)" not in refusal:
        raise SystemExit("the universe summed with completeness 1 was not refused")
    with np.load(run / "projection/projection.npz") as z:
        p = {k: z[k] for k in z.files}
    doc = json.loads((run / "projection/projection.json").read_text())
    o = {k: v for k, v in p.items() if k.split("/")[-1] in ("f", "V", "g", "cells", "prior") or k in ("f16", "C16_total")}
    for k, v in doc["views"].items():
        o[f"{k}/empty"] = np.array(v["empty_bins"], dtype=int)
        for b, s in v["sigma_by_block"].items():
            o[f"{k}/sigma/{b}"] = np.array(s)
        if "neighbours" in v:
            n = v["neighbours"]
            o.update({f"{k}/neighbour_pairs": np.array(n["pairs"]), f"{k}/neighbour_correlation": np.array(n["correlation"]),
                      f"{k}/neighbour_median": np.array(n["median"])})
        if "added_share" in v:
            o[f"{k}/added_share"] = np.array(v["added_share"])
    o["left_out_share"] = np.array(doc["left_out_share_other_binnings"])
    o.update({k: np.array(v, dtype=float) for k, v in stats(a, p).items()})
    o.update(old_values(a))
    buf = io.BytesIO()
    np.savez_compressed(buf, **o)
    info = {"arrays_sha256": digest(o), "inputs_arrays_sha256": digest(a), "refused": refusal, "controls_failed": said["failed"],
            "code_sha256": {**pj.code_digests(), "v2_projection_compare.py": t.sha(ND / "v2_projection_compare.py")}}
    pj.write_dir(out, {"ours.npz": buf.getvalue(), "ours.json": pj.dump(info)})
    print(json.dumps({**info, "file_sha256": t.sha(out / "ours.npz"), "arrays": len(o)}))


def example(out: Path, full: Path | None = None) -> None:
    """The program's output files on another made-up set, so that they give away nothing about the shared one."""
    import shutil
    import tempfile
    if full not in (None, Path("full")):
        raise SystemExit(f"example OUT [full], not {full}")
    real = np.random.default_rng
    out.mkdir(parents=True)
    tmp = Path(tempfile.mkdtemp(prefix="v2ex-"))
    try:
        with contextlib.ExitStack() as s:
            s.enter_context(mock.patch.object(np.random, "default_rng", lambda n: real(n + 1000003)))
            if full:
                s.enter_context(mock.patch.multiple(t, NO_EVENT=[], ZERO=[]))
            s.enter_context(contextlib.redirect_stdout(io.StringIO()))
            m = t.Made(tmp)
        with contextlib.ExitStack() as s:
            for p in m.patches():
                s.enter_context(p)
            pj.empty(tmp / "table.npz", tmp / "DECL.md", tmp / "empty")
            m.doc["empty"] = m.pin(tmp / "empty/empty.json")
            m.doc["replay"] = m.put("replay.json", {"schema": "v2-projection-replay/1", "pass": True, "code_sha256": pj.code_digests()})
            t.commit(tmp, "GO.md")
            i = m.put("in.json", m.doc)
            rc, said = pj.measure(tmp / "in.json", i["sha256"], out / "projection")
            if rc:
                raise SystemExit(f"a control failed: {said}")
            c = out / "projection/controls.json"
            s.enter_context(mock.patch.object(pc, "committed", Path.read_bytes))        # nothing is committed for an example
            pc.run(out / "projection", t.sha(c), out / "comparison")
            four = out / "comparison/four-results.json"
            t.pf.run(four, t.sha(four), out / "figure")
        shutil.copytree(tmp / "empty", out / "empty")
        rng = real(3)                                          # the shape test when our covariance passes its conditions
        x = rng.uniform(1, 3, 12)
        X = x + rng.normal(size=(400, 12)) * 0.01
        S, V = np.cov(X, rowvar=False, ddof=1), np.diag((0.03 * x) ** 2)
        shape = pc.shape_test(x, V + S, S, X, x * rng.uniform(0.97, 1.03, 12), V)
        (out / "shape_only-when-both-are-printed.json").write_bytes(pj.dump({"status": "MADE-UP NUMBERS", "shape_only": shape}))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({str(p.relative_to(out)): t.sha(p) for p in sorted(out.rglob("*")) if p.is_file()}, indent=1))


def allowed(k: str, x: np.ndarray, y: np.ndarray, ref: dict) -> np.ndarray:
    """The allowed difference, fixed before either program's outputs were compared: 1e-12 of the larger value, or 1e-14 of the
    largest value in the array. For a covariance, and for a block's uncertainty, the scale is the total's: sqrt(V_ii V_jj)."""
    if k.startswith("drawn/"):                                  # the declaration's own limit for the drawn calibration
        return DRAWN * np.maximum(np.abs(x), np.abs(y))
    if k.split("/")[-1] == "V" or k == "C16_total":
        s = np.sqrt(np.diag(x))
        return REL * np.outer(s, s)
    if "/neighbour_" in k:
        return np.full(x.shape, REL)
    if "/sigma/" in k:
        return REL * np.sqrt(np.diag(ref[k.split("/")[0] + "/V"]))
    return np.maximum(REL * np.maximum(np.abs(x), np.abs(y)), FLOOR * np.max(np.abs(x), initial=0))


def compare(ours: Path, theirs: Path) -> int:
    with np.load(ours) as y, np.load(theirs) as z:
        a, b = {k: y[k] for k in y.files}, {k: z[k] for k in z.files}
    bad = 0
    for k in sorted(set(a) | set(b)):
        if k not in a or k not in b or a[k].shape != b[k].shape:
            bad += 1
            print(f"MISSING OR OF ANOTHER SHAPE {k}: {a[k].shape if k in a else None} {b[k].shape if k in b else None}")
            continue
        x, y = np.asarray(a[k], float), np.asarray(b[k], float)
        d, lim = np.abs(x - y), np.zeros(x.shape) if k.split("/")[-1] in ("cells", "empty", "neighbour_pairs") else allowed(k, x, y, a)
        ok = bool(np.all(d <= lim))
        bad += not ok
        worst = float(np.max(np.divide(d, np.abs(x), out=np.zeros(d.shape), where=x != 0))) if d.size else 0.0
        print(f"{'ok  ' if ok else 'DIFF'} {k}: {x.size} values, {int(np.sum(d > lim))} over the limit, largest relative difference {worst:.2e}")
    print(f"{bad} of {len(set(a) | set(b))} arrays differ")
    return 1 if bad else 0


if __name__ == "__main__":
    step, *rest = sys.argv[1:]
    raise SystemExit({"make": make, "record": record, "compare": compare, "example": example}[step](*map(Path, rest)))
