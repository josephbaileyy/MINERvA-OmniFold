#!/usr/bin/env python3
"""EAVAIL139 D3: re-express an existing v1 dump's truth E_avail at 139.57 MeV, changing nothing else.

Design: docs/orchestration/state/v2-20261130/eavail139/EAVAIL139-CODE-DESIGN.md (D3, approved 2026-11-30).

Each mode reads the dump's source omnifile once, through a row reader that reproduces how the dump was made,
and collects MC_eavail and MC_npip per row. Then:
1. **C-NULL.** Every column the reader reproduces must equal the dump bitwise, on every row, and every truth
   histogram recomputed at 135 MeV must equal the stored one bitwise. Any miss refuses, and nothing is
   written.
2. Only then is a new dump written. In it, only the truth E_avail column(s) and the truth histograms differ,
   shifted by eavail_pion_mass.shift_eavail_gev. It records eavail_pion_mass.DUMP_KEY = 139.57 and the source
   sha256. A ``<out>.eavail139.json`` receipt sits beside it.

Modes:
- ``npz``: an ``nn_dump_inputs.py`` or ``s5p_input_dumps.py lateral`` npz.
  - ``--rows legacy`` is the signal collector before 07c18aee0 (2026-07-14). It kept non-finite truth
    values as -9999 rows (KNOWN_ISSUES 76's 2,801 rows in of_inputs_5d.npz).
  - ``--rows current`` is today's collector (unfold_nd_omnifold_unbinned.collect_signal_nd).
- ``detector``: an ``s5p_input_dumps.py detector`` directory. Each universe's ``{tag}_denom_nd.npy`` is
  recomputed. The weight files are hard-linked unchanged.
- ``bank``: a ``sweep_bank_5d.py --dump`` directory. ``cv.npz``'s MCgen E_avail column and ``td_ea`` are
  recomputed. Every other file is hard-linked unchanged.
- ``size``: C-SIZE. A patched npz's prior-level change per fine E_avail bin must match #622 sec. 7.2.
- ``check``: D5's preflight. It refuses any dump that is not at the required constant.

MEASURES: nothing scientific. CANNOT AUTHORIZE: any run or connect (the binding does), or any change to a v1
product (v1 dumps are only read).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
import time
from array import array
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
for _p in (str(_ND.parent / "2d-unfolding"), str(_ND)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import eavail_pion_mass as epm  # noqa: E402

SCHEMA = "eavail139-patch/1"
V1, V2 = epm.LOOP_MPI_MEV_V1, epm.MPI_PM_MEV
AXES_5D = ("eavail", "q3", "W")


class PatchRefused(RuntimeError):
    """A refusal; nothing has been written."""


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def same(name, got, ref) -> None:
    """C-NULL: bitwise equality, shape and dtype included."""
    got, ref = np.asarray(got), np.asarray(ref)
    if got.shape != ref.shape:
        raise PatchRefused(f"C-NULL {name}: shape {got.shape} != the dump's {ref.shape}")
    if got.dtype != ref.dtype:
        raise PatchRefused(f"C-NULL {name}: dtype {got.dtype} != the dump's {ref.dtype}")
    if not np.array_equal(got, ref, equal_nan=np.issubdtype(ref.dtype, np.floating)):
        raise PatchRefused(f"C-NULL {name}: differs from the dump (the reader does not reproduce it)")


def source_sha(z, name) -> str:
    """The sha256 of the v1 dump a patched dump was made from; refuses a dump that records none."""
    if "eavail139_source_sha256" not in z:
        raise PatchRefused(f"{name} records no eavail139_source_sha256: it was not made by this tool")
    return str(np.asarray(z["eavail139_source_sha256"]).item())


def partial(p) -> Path:
    """Where an output is built. It is renamed to its real path only when complete, so a failure (an exception,
    or an OSError from a hard link on another device) never leaves a partial output at the path a caller reads
    (Grok read 1, NIT 4)."""
    p = Path(p)
    return p.with_name(p.name + ".eavail139-partial")


def refuse_existing(*paths) -> None:
    for p in paths:
        if Path(p).exists() or Path(p).is_symlink():
            raise PatchRefused(f"refusing to overwrite {p}")


def open_source(omnifile):
    """Open the source omnifile and require that a 135 MeV loop built it (strict D2 rule)."""
    import ROOT
    f = ROOT.TFile.Open(str(omnifile), "READ")
    if not f or f.IsZombie():
        raise PatchRefused(f"cannot open {omnifile}")
    loop = epm.loop_mass_from_tfile(f, os.stat(omnifile).st_mtime)
    if loop != V1:
        raise PatchRefused(f"{omnifile} was built with {loop} MeV; only a {V1} MeV loop's dump is patched")
    return f


def require_v1_dump(z, name) -> None:
    if epm.dump_mass(z) != V1:
        raise PatchRefused(f"{name} is already at {epm.dump_mass(z)} MeV")


def shifted32(raw, npip, name):
    """The shifted float32 column, refusing a sentinel row that carries charged pions."""
    raw = np.asarray(raw, np.float64)
    npip = np.asarray(npip, np.int64)
    sent = ~np.isfinite(raw) | (raw <= epm.SENTINEL_BELOW)
    if np.any(npip[sent] > 0):
        raise PatchRefused(f"{name}: {int(np.sum(npip[sent] > 0))} sentinel E_avail rows carry charged pions")
    out, n_sent = epm.shift_eavail_gev(raw, npip, V1, V2)
    return out, n_sent


# ---------------------------------------------------------------------------------------------- row readers
def read_signal_legacy(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, u2d, und):
    """collect_signal_nd as it stood before 07c18aee0 (CV, use_weights=True), plus MC_npip.

    It is reproduced here because that code no longer exists in the tree; C-NULL is what certifies it."""
    mc_pt, mc_pz = und._addr(t, "MC"), und._addr(t, "MC_pz")
    sim_pt, sim_pz = und._addr(t, "sim"), und._addr(t, "sim_pz")
    mc_ex = [und._addr(t, ax["truth"]) for ax in extras]
    sim_ex = [und._addr(t, ax["reco"]) for ax in extras]
    sim_pass = array("B", [0]); t.SetBranchAddress("sim_pass", sim_pass)
    wt_a, wr_a = array("d", [1.0]), array("d", [1.0])
    und._addr_weight(t, "w_truth", wt_a); und._addr_weight(t, "w_reco", wr_a)
    np_a = und._addr_int(t, "MC_npip")
    cols = {k: [] for k in ("tpt", "tpz", "rpt", "rpz", "pr", "ptr", "wt", "wr", "npip")}
    tex = [[] for _ in extras]; rex = [[] for _ in extras]
    for i in range(t.GetEntries()):
        t.GetEntry(i)
        a_pt, a_pz = float(mc_pt[0]), float(mc_pz[0])
        b_pt, b_pz = float(sim_pt[0]), float(sim_pz[0])
        passed = sim_pass[0] != 0
        wt, wr = float(wt_a[0]), float(wr_a[0])
        if not (math.isfinite(wt) and math.isfinite(wr) and 0 <= wt < 1e4 and 0 <= wr < 1e4):
            continue
        wt *= pot_scale; wr *= pot_scale
        tru_ok = u2d.in_truth_phase_space(a_pt, a_pz, pt_lo, pt_hi, pz_lo, pz_hi)
        rec_ok = (math.isfinite(b_pt) and math.isfinite(b_pz)
                  and pt_lo <= b_pt <= pt_hi and pz_lo <= b_pz <= pz_hi)
        if not (tru_ok or (passed and rec_ok)):
            continue
        cols["tpt"].append(a_pt if math.isfinite(a_pt) else -9999.0)
        cols["tpz"].append(a_pz if math.isfinite(a_pz) else -9999.0)
        cols["rpt"].append(b_pt if (passed and rec_ok) else -9999.0)
        cols["rpz"].append(b_pz if (passed and rec_ok) else -9999.0)
        for k in range(len(extras)):
            tv = float(mc_ex[k][0])
            tex[k].append(tv if math.isfinite(tv) else -9999.0)
            rv = float(sim_ex[k][0])
            rex[k].append(rv if (passed and rec_ok and math.isfinite(rv)) else -9999.0)
        cols["pr"].append(passed and rec_ok); cols["ptr"].append(tru_ok)
        cols["wt"].append(wt); cols["wr"].append(wr)
        cols["npip"].append(int(np_a[0]))
    return {
        "truth_pt": np.asarray(cols["tpt"]), "truth_pz": np.asarray(cols["tpz"]),
        "reco_pt": np.asarray(cols["rpt"]), "reco_pz": np.asarray(cols["rpz"]),
        "truth_extras": [np.asarray(c) for c in tex], "reco_extras": [np.asarray(c) for c in rex],
        "pass_reco": np.asarray(cols["pr"], bool), "pass_truth": np.asarray(cols["ptr"], bool),
        "w_truth": np.asarray(cols["wt"]), "w_reco": np.asarray(cols["wr"]),
        "npip": np.asarray(cols["npip"], np.int64),
    }


def read_signal_current(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und, extra_wbranches=None):
    """Today's collector, with MC_npip read beside it (a zero shift: 135 -> 135)."""
    sig = und.collect_signal_nd(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, use_weights=True,
                                extra_wbranches=extra_wbranches, eavail_pion=(V1, V1))
    return sig


def read_denom(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und, extra_wbranches=None):
    """collect_truth_denom_nd (unchanged since before 07c18aee0), with MC_npip (a zero shift)."""
    return und.collect_truth_denom_nd(t, extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, use_weights=True,
                                      extra_wbranches=extra_wbranches, eavail_pion=(V1, V1))


def write_receipt(out_json, body) -> None:
    body = dict(body, schema=SCHEMA, code_sha256={
        "eavail139_patch.py": sha256(Path(__file__).resolve()),
        "eavail_pion_mass.py": sha256(Path(epm.__file__).resolve()),
        "unfold_nd_omnifold_unbinned.py": sha256(_ND / "unfold_nd_omnifold_unbinned.py")})
    Path(out_json).write_text(json.dumps(body, indent=1, sort_keys=True) + "\n")


# ------------------------------------------------------------------------------------------------------ npz
def patch_npz(a) -> dict:
    import unfold_2d_omnifold_unbinned as u2d
    import unfold_nd_omnifold_unbinned as und
    out, out_json = Path(a.out), Path(str(a.out) + ".eavail139.json")
    refuse_existing(out, out_json, partial(out), partial(out_json))
    t0 = time.time()
    src_sha = sha256(a.dump)
    z = np.load(a.dump, allow_pickle=True)
    require_v1_dump(z, a.dump)
    names = [str(x) for x in np.asarray(z["axes"]).tolist()]
    if names.count("eavail") != 1:
        raise PatchRefused(f"{a.dump} axes {names}: need exactly one eavail axis")
    k_ea = names.index("eavail")
    extras = [dict(und.EXTRA_AXES[n], name=n) for n in names]
    edges = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
    if a.full_phase_space:
        u2d.MAX_MUON_THETA_RAD = math.pi
    pt_lo, pt_hi, pz_lo, pz_hi = edges[0][0], edges[0][-1], edges[1][0], edges[1][-1]
    f = open_source(a.omnifile)
    _, _, pot_scale = u2d.get_pot_scales(f)
    if a.rows == "legacy":
        sig = read_signal_legacy(f.Get("mc_signal_reco"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, u2d, und)
        sig_raw = sig["truth_extras"][k_ea]
    else:
        sig = read_signal_current(f.Get("mc_signal_reco"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und)
        sig_raw = sig["eavail_raw"]
    td = read_denom(f.Get("mc_truth_denom"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und)
    f.Close()
    # C-NULL on everything the reader reproduces
    MCgen = np.column_stack([sig["truth_pt"], sig["truth_pz"], *sig["truth_extras"]]).astype(np.float32)
    same("MCgen", MCgen, z["MCgen"])
    same("MCreco", np.column_stack([sig["reco_pt"], sig["reco_pz"], *sig["reco_extras"]]).astype(np.float32),
         z["MCreco"])
    for key in ("pass_reco", "pass_truth", "w_truth", "w_reco"):
        same(key, sig[key], z[key])
    denom_v1, _ = und.histnd([td["pt"], td["pz"]] + td["extras"], td["w"], edges)
    same("denom_nd", denom_v1, z["denom_nd"])
    # the shift
    ea_sig, n_sent_sig = shifted32(sig_raw, sig["npip"], "MCgen")
    ea_td, n_sent_td = shifted32(td["eavail_raw"], td["npip"], "truth_denom")
    MCgen_v2 = MCgen.copy()
    MCgen_v2[:, 2 + k_ea] = ea_sig.astype(np.float32)
    td_ex = list(td["extras"]); td_ex[k_ea] = ea_td
    denom_v2, _ = und.histnd([td["pt"], td["pz"]] + td_ex, td["w"], edges)
    arrays = {k: z[k] for k in z.files}
    arrays.update(MCgen=MCgen_v2, denom_nd=denom_v2, **{epm.DUMP_KEY: np.float64(V2)},
                  eavail139_source_sha256=np.array(src_sha))
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(partial(out), "xb") as fh:                 # a file object: np.savez adds no ".npz" to the name
        np.savez_compressed(fh, **arrays)
    body = {"mode": "npz", "rows": a.rows, "full_phase_space": bool(a.full_phase_space),
            "source": str(a.dump), "source_sha256": src_sha, "omnifile": str(a.omnifile),
            "omnifile_bytes": os.stat(a.omnifile).st_size, "out": str(out), "out_sha256": sha256(partial(out)),
            "c_null": ["MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco", "denom_nd"],
            "changed": ["MCgen[:, eavail]", "denom_nd"], "rows_signal": int(MCgen.shape[0]),
            "rows_truth_denom": int(td["pt"].size), "sentinel_signal": n_sent_sig, "sentinel_truth_denom": n_sent_td,
            "charged_pions_signal": int(np.sum(sig["npip"])), "seconds": round(time.time() - t0, 1)}
    write_receipt(partial(out_json), body)
    os.rename(partial(out), out)
    os.rename(partial(out_json), out_json)
    return body


# ------------------------------------------------------------------------------------------------- detector
def patch_detector(a) -> dict:
    import unfold_2d_omnifold_unbinned as u2d
    import unfold_nd_omnifold_unbinned as und
    src, out = Path(a.detector_dir), Path(a.out_dir)
    refuse_existing(out, partial(out))
    t0 = time.time()
    rec = json.loads((src / "detector-dump.json").read_text())
    if rec.get("schema") != "s5p-detector-dump/1":
        raise PatchRefused(f"{src}: receipt schema {rec.get('schema')!r}")
    for name, digest in rec["files_sha256"].items():
        if sha256(src / name) != digest:
            raise PatchRefused(f"{src / name}: sha256 differs from its receipt")
    if sha256(a.npz_v1) != rec["npz_sha256"]:
        raise PatchRefused(f"{a.npz_v1} is not the npz the detector dump was made against")
    zv2 = np.load(a.npz_v2, allow_pickle=True)
    epm.require_dump_mass(zv2, V2, str(a.npz_v2))
    if source_sha(zv2, a.npz_v2) != rec["npz_sha256"]:
        raise PatchRefused(f"{a.npz_v2} was not patched from {a.npz_v1}")
    san = u2d._sanitize_band_for_branch
    unis = [(b, int(i)) for b, _, i in (u.partition(":") for u in rec["universes"])]
    extras = [dict(und.EXTRA_AXES[n], name=n) for n in AXES_5D]
    edges = [u2d.PT_EDGES, u2d.PZ_EDGES] + [ax["edges"] for ax in extras]
    pt_lo, pt_hi, pz_lo, pz_hi = edges[0][0], edges[0][-1], edges[1][0], edges[1][-1]
    f = open_source(a.omnifile)
    if str(a.omnifile) != rec["omnifile"] and not a.omnifile_moved:
        raise PatchRefused(f"{a.omnifile} is not the receipt's omnifile {rec['omnifile']} (pass --omnifile-moved)")
    _, _, pot_scale = u2d.get_pot_scales(f)
    td = read_denom(f.Get("mc_truth_denom"), extras, pt_lo, pt_hi, pz_lo, pz_hi, pot_scale, und,
                    extra_wbranches=[f"w_truth_{san(b)}_{i}" for b, i in unis])
    f.Close()
    k_ea = AXES_5D.index("eavail")
    ea_td, n_sent = shifted32(td["eavail_raw"], td["npip"], "truth_denom")
    td_ex = list(td["extras"]); td_ex[k_ea] = ea_td
    new = {}
    for k, (b, i) in enumerate(unis):
        tag = f"{b}_{i}"
        dn_v1, _ = und.histnd([td["pt"], td["pz"]] + td["extras"], td["extra_w"][k], edges)
        same(f"{tag}_denom_nd", np.asarray(dn_v1, np.float64), np.load(src / f"{tag}_denom_nd.npy"))
        dn_v2, _ = und.histnd([td["pt"], td["pz"]] + td_ex, td["extra_w"][k], edges)
        new[f"{tag}_denom_nd.npy"] = np.asarray(dn_v2, np.float64)
    work = partial(out)
    work.mkdir(parents=True)
    written = {}
    for name in sorted(rec["files_sha256"]):
        if name in new:
            np.save(work / name, new[name])
        else:
            os.link(src / name, work / name)         # unchanged weights: a hard link, no copy
        written[name] = sha256(work / name)
    receipt = dict(rec, npz=str(a.npz_v2), npz_sha256=sha256(a.npz_v2), files_sha256=written,
                   eavail139={"source_dir": str(src), "source_receipt_sha256": sha256(src / "detector-dump.json"),
                              "changed": sorted(new), "linked": sorted(set(written) - set(new)),
                              epm.DUMP_KEY: V2, "sentinel_truth_denom": n_sent,
                              "seconds": round(time.time() - t0, 1)})
    (work / "detector-dump.json").write_text(json.dumps(receipt, indent=1) + "\n")
    write_receipt(work / "detector-dump.json.eavail139.json", {"mode": "detector", **receipt["eavail139"]})
    os.rename(work, out)
    return receipt["eavail139"]



# ----------------------------------------------------------------------------------------------------- bank
def read_bank(f, u2d, und):
    """sweep_bank_5d.py do_dump's group-0 CV rows (signal and truth_denom), plus MC_npip and the float64
    E_avail before do_dump's float32 rounding (the shift is applied in float64, then rounded the same way)."""
    pt_e, pz_e = u2d.PT_EDGES, u2d.PZ_EDGES
    pt_lo, pt_hi, pz_lo, pz_hi = pt_e[0], pt_e[-1], pz_e[0], pz_e[-1]
    t, td = f.Get("mc_signal_reco"), f.Get("mc_truth_denom")
    names = ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W",
             "w_truth", "w_reco")
    sc = {b: und._addr(t, b) for b in names}
    sp = array("B", [0]); t.SetBranchAddress("sim_pass", sp)
    snp = und._addr_int(t, "MC_npip")
    k = {n: array("f") for n in ("pt", "pz", "ea", "q3", "w", "rpt", "rpz", "rea", "rq3", "rw")}
    k_pr, k_ptru, k_np, k_ea64 = array("b"), array("b"), [], []
    for e in range(t.GetEntries()):
        t.GetEntry(e)
        a_pt, a_pz = float(sc["MC"][0]), float(sc["MC_pz"][0])
        b_pt, b_pz = float(sc["sim"][0]), float(sc["sim_pz"][0])
        passed = sp[0] != 0
        wt, wr = float(sc["w_truth"][0]), float(sc["w_reco"][0])
        if not (math.isfinite(wt) and math.isfinite(wr) and 0 <= wt < 1e4 and 0 <= wr < 1e4):
            continue
        tru = u2d.in_truth_phase_space(a_pt, a_pz, pt_lo, pt_hi, pz_lo, pz_hi)
        rec = (math.isfinite(b_pt) and math.isfinite(b_pz) and pt_lo <= b_pt <= pt_hi and pz_lo <= b_pz <= pz_hi)
        if not (tru or (passed and rec)):
            continue
        k["pt"].append(a_pt if math.isfinite(a_pt) else -9999.0)
        k["pz"].append(a_pz if math.isfinite(a_pz) else -9999.0)
        k["ea"].append(float(sc["MC_eavail"][0])); k_ea64.append(float(sc["MC_eavail"][0]))
        k["q3"].append(float(sc["MC_q3"][0]))
        k["w"].append(float(sc["MC_W"][0]))
        k["rpt"].append(b_pt if (passed and rec) else -9999.0)
        k["rpz"].append(b_pz if (passed and rec) else -9999.0)
        k["rea"].append(float(sc["sim_eavail"][0]) if (passed and rec) else -9999.0)
        k["rq3"].append(float(sc["sim_q3"][0]) if (passed and rec) else -9999.0)
        k["rw"].append(float(sc["sim_W"][0]) if (passed and rec) else -9999.0)
        k_pr.append(passed and rec); k_ptru.append(tru); k_np.append(int(snp[0]))
    dc = {b: und._addr(td, b) for b in ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W", "w_truth")}
    dnp = und._addr_int(td, "MC_npip")
    d = {n: array("f") for n in ("pt", "pz", "ea", "q3", "w")}
    d_np, d_ea64 = [], []
    for e in range(td.GetEntries()):
        td.GetEntry(e)
        pt, pz, w = float(dc["MC"][0]), float(dc["MC_pz"][0]), float(dc["w_truth"][0])
        if not (math.isfinite(pt) and math.isfinite(pz) and math.isfinite(w) and 0 <= w < 1e4):
            continue
        if not u2d.in_truth_phase_space(pt, pz, pt_lo, pt_hi, pz_lo, pz_hi):
            continue
        d["pt"].append(pt); d["pz"].append(pz)
        d["ea"].append(float(dc["MC_eavail"][0])); d_ea64.append(float(dc["MC_eavail"][0]))
        d["q3"].append(float(dc["MC_q3"][0])); d["w"].append(float(dc["MC_W"][0]))
        d_np.append(int(dnp[0]))
    return {"k": k, "pass_reco": np.asarray(k_pr, bool), "pass_truth": np.asarray(k_ptru, bool),
            "k_npip": np.asarray(k_np, np.int64), "k_ea64": np.asarray(k_ea64, np.float64),
            "d": d, "d_npip": np.asarray(d_np, np.int64), "d_ea64": np.asarray(d_ea64, np.float64)}


def f32_like_array_f(values) -> np.ndarray:
    """float64 -> float32 exactly as array("f").append rounds (C double-to-float, round to nearest)."""
    return np.asarray(array("f", np.asarray(values, np.float64).tolist()))


def patch_bank(a) -> dict:
    import unfold_2d_omnifold_unbinned as u2d
    import unfold_nd_omnifold_unbinned as und
    src, out = Path(a.bankdir), Path(a.out_dir)
    refuse_existing(out, partial(out))
    t0 = time.time()
    cv_path = src / "cv.npz"
    cv_sha = sha256(cv_path)
    cv = np.load(cv_path, allow_pickle=True)
    require_v1_dump(cv, cv_path)
    f = open_source(a.omnifile)
    r = read_bank(f, u2d, und)
    f.Close()
    k, d = r["k"], r["d"]
    col = lambda arr: np.asarray(arr)  # noqa: E731  (array("f") -> float32)
    MCgen = np.column_stack([col(k[n]) for n in ("pt", "pz", "ea", "q3", "w")]).astype(np.float32)
    same("cv MCgen", MCgen, cv["MCgen"])
    same("cv MCreco", np.column_stack([col(k[n]) for n in ("rpt", "rpz", "rea", "rq3", "rw")]).astype(np.float32),
         cv["MCreco"])
    same("cv pass_reco", r["pass_reco"], cv["pass_reco"])
    same("cv pass_truth", r["pass_truth"], cv["pass_truth"])
    for n in ("pt", "pz", "ea", "q3", "w"):
        same(f"cv td_{n}", col(d[n]), cv[f"td_{n}"])
    ea_sig, n_sent_sig = shifted32(r["k_ea64"], r["k_npip"], "cv MCgen")
    ea_td, n_sent_td = shifted32(r["d_ea64"], r["d_npip"], "cv td_ea")
    arrays = {n: cv[n] for n in cv.files}
    mc = MCgen.copy(); mc[:, 2] = f32_like_array_f(ea_sig)
    arrays.update(MCgen=mc, td_ea=f32_like_array_f(ea_td),
                  **{epm.DUMP_KEY: np.float64(V2)}, eavail139_source_sha256=np.array(cv_sha))
    same("td_ea dtype/shape (v2 vs v1)", np.zeros_like(arrays["td_ea"]), np.zeros_like(cv["td_ea"]))
    linked = []
    for p in sorted(src.iterdir()):
        if p.name != "cv.npz" and (not p.is_file() or p.is_symlink()):
            raise PatchRefused(f"{p}: the bank holds only regular files")
    work = partial(out)
    work.mkdir(parents=True)
    np.savez(work / "cv.npz", **arrays)
    for p in sorted(src.iterdir()):
        if p.name == "cv.npz":
            continue
        os.link(p, work / p.name)                    # unchanged universe weights: a hard link, no copy
        linked.append(p.name)
    body = {"mode": "bank", "source_dir": str(src), "source_cv_sha256": cv_sha, "omnifile": str(a.omnifile),
            "out_dir": str(out), "cv_sha256": sha256(work / "cv.npz"), "linked": len(linked),
            "c_null": ["MCgen", "MCreco", "pass_reco", "pass_truth", "td_pt", "td_pz", "td_ea", "td_q3", "td_w"],
            "changed": ["cv.npz MCgen[:, 2]", "cv.npz td_ea"], "rows_signal": int(MCgen.shape[0]),
            "rows_truth_denom": int(r["d_ea64"].size), "sentinel_signal": n_sent_sig,
            "sentinel_truth_denom": n_sent_td, "seconds": round(time.time() - t0, 1)}
    write_receipt(work / "cv.npz.eavail139.json", body)
    os.rename(work, out)
    return body


# ----------------------------------------------------------------------------------------------------- size
# C-SIZE: #622 sec. 7.2's measured prior-level change of the completeness denominator per fine E_avail bin, in
# percent (ASSESSMENT-20261031-eavail-charged-pion-mass-switch-pricing.md, "The 7 fine E_avail bins", the "prior"
# column). That population is exactly of_inputs_5d.npz's denom_nd (its control C1). test_eavail139_patch.py
# re-reads the committed table and requires these values to equal it.
SIZE_622_PRIOR_PCT = (0.967, 0.883, 0.243, -0.073, -0.182, -0.197, -0.352)
SIZE_TOL_PCT = 0.0005          # half the last printed digit


def size(a) -> dict:
    z1 = np.load(a.v1, allow_pickle=True)
    z2 = np.load(a.v2, allow_pickle=True)
    epm.require_dump_mass(z1, V1, str(a.v1))
    epm.require_dump_mass(z2, V2, str(a.v2))
    if source_sha(z2, a.v2) != sha256(a.v1):
        raise PatchRefused(f"{a.v2} was not patched from {a.v1}")
    names = [str(x) for x in np.asarray(z1["axes"]).tolist()]
    k = 2 + names.index("eavail")
    e1, e2 = np.asarray(z1["edges_%d" % k], float), np.asarray(z2["edges_%d" % k], float)
    if e1.tolist() != e2.tolist() or len(e1) - 1 != len(SIZE_622_PRIOR_PCT):
        raise PatchRefused(f"E_avail edges {e1.tolist()} are not #622's 7 fine bins")
    other = tuple(i for i in range(np.asarray(z1["denom_nd"]).ndim) if i != k)
    m1 = np.asarray(z1["denom_nd"], np.float64).sum(axis=other)
    m2 = np.asarray(z2["denom_nd"], np.float64).sum(axis=other)
    if not np.isclose(m1.sum(), m2.sum(), rtol=1e-12, atol=0.0):
        raise PatchRefused(f"C-SIZE: the denominator's total moved ({m1.sum()!r} -> {m2.sum()!r}); a shift only relabels")
    rel = 100.0 * (m2 / m1 - 1.0)
    dev = rel - np.asarray(SIZE_622_PRIOR_PCT)
    body = {"mode": "size", "v1": str(a.v1), "v2": str(a.v2), "prior_change_pct": [round(float(x), 6) for x in rel],
            "expected_622_pct": list(SIZE_622_PRIOR_PCT), "max_abs_dev_pct": float(np.max(np.abs(dev))),
            "tol_pct": SIZE_TOL_PCT}
    if not np.all(np.abs(dev) <= SIZE_TOL_PCT):
        raise PatchRefused(f"C-SIZE: prior change {body['prior_change_pct']} differs from #622 sec. 7.2's "
                           f"{list(SIZE_622_PRIOR_PCT)} by up to {body['max_abs_dev_pct']:.6f} %")
    return body


# ---------------------------------------------------------------------------------------------------- check
def check(a) -> dict:
    target = epm.check_mass(a.target_mev)
    for p in a.dumps:
        z = np.load(p, allow_pickle=True)
        epm.require_dump_mass(z, target, str(p))
    return {"mode": "check", "target_mev": target, "dumps": [str(p) for p in a.dumps]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    n = sub.add_parser("npz")
    n.add_argument("--dump", type=Path, required=True)
    n.add_argument("--omnifile", type=Path, required=True)
    n.add_argument("--rows", choices=("legacy", "current"), required=True)
    n.add_argument("--full-phase-space", action="store_true")
    n.add_argument("--out", type=Path, required=True)
    d = sub.add_parser("detector")
    d.add_argument("--detector-dir", type=Path, required=True)
    d.add_argument("--omnifile", type=Path, required=True)
    d.add_argument("--omnifile-moved", action="store_true")
    d.add_argument("--npz-v1", type=Path, required=True)
    d.add_argument("--npz-v2", type=Path, required=True)
    d.add_argument("--out-dir", type=Path, required=True)
    b = sub.add_parser("bank")
    b.add_argument("--bankdir", type=Path, required=True)
    b.add_argument("--omnifile", type=Path, required=True)
    b.add_argument("--out-dir", type=Path, required=True)
    z = sub.add_parser("size")
    z.add_argument("--v1", type=Path, required=True)
    z.add_argument("--v2", type=Path, required=True)
    c = sub.add_parser("check")
    c.add_argument("--target-mev", type=float, required=True)
    c.add_argument("dumps", type=Path, nargs="+")
    a = ap.parse_args(argv)
    try:
        body = {"npz": patch_npz, "detector": patch_detector, "bank": patch_bank, "size": size,
                "check": check}[a.mode](a)
    except (PatchRefused, epm.EavailMassError) as e:
        print(f"[REFUSED] {e}", file=sys.stderr)
        return 3
    except OSError as e:
        print(f"[REFUSED] I/O error; nothing is at the output path (anything written is under its "
              f"*.eavail139-partial name): {e}", file=sys.stderr)
        return 3
    print(json.dumps(body, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
