#!/usr/bin/env python3
"""The tables against the made-up files, calculated again from the files' own columns: check_tables.py W FILES.tsv STORETOP.  Names and units as in STEP-A-COUNTING-4.md."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import uproot

W, files, store = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
FRAG, REF, TRUE = {"run", "subrun", "pot"}, {"run", "subrun", "event"}, {"is_signal", "true_pt", "true_pz", "true_eavail", "true_q3", "true_w", "w_truth"}
CUTS = ["tracker_z", "apothem", "muon_angle", "minos_match", "deadtime", "muon_charge"]
REC = {"run", "subrun", "event", "slice", "use", "selected", *("cut_" + c for c in CUTS), "vtx_x", "vtx_y", "vtx_z", "ann_x", "ann_y", "ann_z", "in_vol_vtx", "in_vol_ann", "mu_pt", "mu_pz", "mu_theta", "minos_match",
       "recoil", "recoil_tracker", "recoil_ecal", "recoil_hcal", "recoil_nucl", "recoil_od", "recoil_fuzz_tracker", "recoil_fuzz_ecal", "eavail", "q3", "w_had"}
eq = lambda a, b: np.array_equal(np.asarray(a, float), np.asarray(b, float), equal_nan=True)
rows = [ln.rstrip("\n").split("\t") for ln in open(files)]
sums = {ln.split()[2]: ln.split()[:2] for ln in open(W / "tables.sha256")}
counts = {j["table"]: j for p in (W / "counts").iterdir() for j in map(json.loads, open(p))}
none = {p.stem: json.loads(p.read_text()) for p in (W / "no-exposure").iterdir()}
assert set(none) == {"old_data_1L_14", "old_data_1A_8"} and len(rows) == 19 and len(sums) == len(counts) == 17 and not set(none) & set(counts)
for name, version, sample, period, run, size, path, use in rows:                # an old file without exposure: no table, but its rows counted and named
    if name in none:
        a = uproot.open(path)["MasterAnaDev"]
        assert none[name]["rows"] == a.num_entries == none[name]["rows_read"]["rec"] == sum(none[name]["uses"]) and none[name]["run"] == int(run) and none[name]["file_pot"] == 0
        assert (a.num_entries > 0) == (name == "old_data_1A_8") == (none[name]["uses"][1] > 0) and not (W / "tables" / use / f"{name}.npz").exists()
rows = [r for r in rows if r[0] not in none]
nans = doubles = 0
uses = set()
for name, version, sample, period, run, size, path, use in rows:
    f = W / "tables" / use / f"{name}.npz"
    assert sums[f"{use}/{name}.npz"] == [hashlib.sha256(f.read_bytes()).hexdigest(), str(f.stat().st_size)]
    z = np.load(f, allow_pickle=False)
    src = uproot.open(path if version == "old" else store + path)
    a, mc = src["MasterAnaDev"].arrays(library="np"), sample == "mc"
    if name == "old_data_1A_1":                                                   # no rows, and these three columns aren't in the file at all
        assert not len(a["ev_run"]) and not {"blob_recoil_E_od", "dead", "slice_numbers"} & set(a)
        a.update({c: np.zeros(0) for c in ("blob_recoil_E_od", "dead", "slice_numbers")})
    want = {"file_pot", "meta", *("frag_" + c for c in FRAG), *("ref_" + c for c in REF | (TRUE if mc else set())), *("rec_" + c for c in REC | ({"w", "w_minos"} if mc else set()))}
    assert set(z.files) == want, set(z.files) ^ want
    g = {c: z["rec_" + c] for c in REC}
    assert g["run"].dtype == g["slice"].dtype == z["frag_run"].dtype == np.int64 and g["selected"].dtype == bool and g["eavail"].dtype == z["frag_pot"].dtype == np.float64
    ids = ("mc_run", "mc_subrun", "mc_nthEvtInFile") if mc else ("ev_run", "ev_subrun", "ev_gate")
    assert all(eq(g[c], a[i]) for c, i in zip(("run", "subrun", "event"), ids))
    assert eq(g["slice"], [s[0] if n else -1 for s, n in zip(a["slice_numbers"], a["n_slices"])])
    v, ann = np.stack([x[:3] for x in a["vtx"]]) if len(a["vtx"]) else np.zeros((0, 3)), np.array([x if len(x) else [np.nan] * 3 for x in a["ANN_vtx"]]).reshape(-1, 3)
    vol = lambda x: (x[:, 2] >= 5980) & (x[:, 2] <= 8422) & (abs(x[:, 0]) < 850) & (abs(x[:, 1]) + abs(x[:, 0]) / 3 ** 0.5 < 1700 / 3 ** 0.5)
    for k, c in enumerate("xyz"):
        assert eq(g["vtx_" + c], v[:, k]) and eq(g["ann_" + c], ann[:, k])
    assert eq(g["in_vol_vtx"], vol(v)) and eq(g["in_vol_ann"], vol(ann))
    cut = {"muon_angle": a["mu_c"] < 0.35, "minos_match": a["isMinosMatchTrack"] == 1, "deadtime": a["dead"] <= 1, "muon_charge": a["qp"] < 0}
    assert all(eq(g["cut_" + c], x) for c, x in cut.items()) and eq(g["minos_match"], cut["minos_match"]) and eq(g["cut_tracker_z"] & g["cut_apothem"], vol(v))
    assert eq(g["selected"], np.logical_and.reduce([vol(v), *cut.values()]))
    for c, x in {"mu_pt": a["mu_a"], "mu_pz": a["mu_b"], "mu_theta": a["mu_c"], "recoil": a["MasterAnaDev_recoil_E"] / 1000, **{f"recoil_{p}": a[f"blob_recoil_E_{p}"] / 1000 for p in ("tracker", "ecal", "hcal", "nucl", "od")},
                 "recoil_fuzz_tracker": np.full(len(v), 0.001), "recoil_fuzz_ecal": np.full(len(v), 0.002), "eavail": 1.17 * (a["blob_recoil_E_tracker"] - 1 + a["blob_recoil_E_ecal"] - 2) / 1000,
                 "q3": (a["MasterAnaDev_recoil_E"] + 7) / 1000, "w_had": (a["MasterAnaDev_recoil_E"] + 900) / 1000}.items():
        assert eq(g[c], x), c
    if mc:
        assert eq(z["rec_w_minos"], a["mw"]) and eq(z["rec_w"], a["mc_w"] * a["mw"])
        t = src["Truth"].arrays(library="np")
        assert all(eq(z["ref_" + c], x) for c, x in {"run": t["mc_run"], "subrun": t["mc_subrun"], "event": t["mc_nthEvtInFile"], "is_signal": t["mc_signal"], "true_pt": t["mc_a"], "true_pz": t["mc_b"],
                                                      "true_eavail": t["mc_c"] / 1000, "true_q3": t["mc_d"] / 1000, "true_w": t["mc_e"] / 1000, "w_truth": t["mc_w"]}.items())
        refs = list(zip(t["mc_run"], t["mc_subrun"], t["mc_nthEvtInFile"]))
    else:
        refs = list(dict.fromkeys(zip(a["ev_run"], a["ev_subrun"], a["ev_gate"])))
        assert list(zip(*(z["ref_" + c] for c in ("run", "subrun", "event")))) == refs
    assert list(zip(z["frag_run"], z["frag_subrun"])) == sorted({r[:2] for r in refs}) and np.isnan(z["frag_pot"]).all()
    assert float(z["file_pot"]) == int(run) * 1e15 + int(run) * 1e12
    m = json.loads(str(z["meta"]))
    assert set(m) == {"source_name", "source_bytes", "version", "sample", "period", "rows_read", "rows_written", "nan_counts", "program_sha256", "cuts"}
    assert (m["source_name"], m["version"], m["sample"], m["period"]) == (path.rsplit("/", 1)[1], version, sample, period) and m["source_bytes"] == Path(path if version == "old" else store + path).stat().st_size
    assert m["rows_written"] == {"frag": len(z["frag_run"]), "ref": len(refs), "rec": len(v)} and m["rows_read"] == m["rows_written"] and m["cuts"] == CUTS and all("rec_cut_" + c in z for c in m["cuts"])
    assert m["nan_counts"]["rec_ann_x"] == np.isnan(ann[:, 0]).sum() and m["nan_counts"].get("ref_true_q3", 0) == (np.isnan(t["mc_d"]).sum() if mc else 0)
    full = list(zip(*(g[c].tolist() for c in ("run", "subrun", "event", "slice"))))
    assert counts[name]["doubled_keys"] == {"ref": len(refs) - len(set(refs)), "rec": len(full) - len(set(full))} and {k: counts[name][k] for k in m} == m and counts[name]["file_pot"] == float(z["file_pot"])
    nans, doubles = nans + sum(m["nan_counts"].values()), doubles + counts[name]["doubled_keys"]["ref"]
    use = []                                                      # by hand: the first row of a signal event counts, selected or not
    true, seen = {r for r, s in zip(refs, t["mc_signal"]) if s} if mc else set(), set()
    for k, key in enumerate(full):
        sel, sig, e = bool(g["selected"][k]), bool(mc and a["mc_signal"][k]), key[:3]
        later = sig and e in true and e in seen
        if sig and e in true:
            seen.add(e)
        use.append(0 if not sel else 1 if not mc else 2 if not sig else 3 if e not in true else 4 if later else 1)
    assert g["use"].tolist() == use and counts[name]["uses"] == [use.count(k) for k in range(5)], name
    uses |= set(use)
assert nans and doubles == 6 * 12 and uses == set(range(5)), (nans, doubles, uses)
print("tables as the files say")
