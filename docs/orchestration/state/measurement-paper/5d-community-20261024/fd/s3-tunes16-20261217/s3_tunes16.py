#!/usr/bin/env python3
"""S3 ruling 1 producer: each GENIE v3.04.00 tune's own absolute prediction on the sixteen reporting cells R00-R15,
from its gen5d/v1 npz. Rulings: DIR-RULING-S3-TUNES-VS-DATA-20261214 (ruling 1), DIR-RULING-S3-ROWS-OWNER-20261217
(tier3-design owns steps 1-3), DIR-RULING-S3-ROWS-DEFS-20261217 (option (i): "generator definitions").

NO DATA INPUT. This file opens the two tune npz, their committed meta and sums records, the H2 definition and Python's
own modules, nothing else. test_s3_tunes16.py traces every open of a run and fails on any other path. Its output is a
generator prediction only. GATE: until (a) B4's tune is named in a committed record and (b) the held-out-tune replica
binding is committed, nobody puts this output beside data values (step 4 is CLOSED).

LABEL: generator definitions. gen5d_v3.py convert runs gen_to_xsec5d.py's GENIE extraction with genie_cv binning.
Table IV's corner is "CH, analysis definitions". The measured definition shift for the same GENIE extraction
(FD-GENCMP-REPORT.md:89-92) is at most 0.062 sigma per cell for GENIE CV and 0.063 for GENIE + MEC. That was measured
for those two predictions, not for AR23 or G18.

CHECKS (each refusal exits 2 and writes nothing):
- each npz's size and sha256 equal the pins, which also appear in the committed f1b3-SHA256SUMS;
- npz members are exactly the gen5d/v1 set, loaded with allow_pickle=False;
- shape and every edge equal s5p_stage1_inspect.FINE (the note's fine grid), and the npz's embedded meta agrees with
  the committed .meta.json on the fields used here;
- phase space: the meta's phase-space string is gen_to_xsec5d.py's (truth muon pT [0,4.5], p|| [1.5,60],
  theta_mu < 20 deg, CC), and the grid spans exactly pT [0,4.5] and p|| [1.5,60];
- per nucleon: the quantity is d5sigma in cm^2/nucleon, and the normalisation is the GENIE CV convention
  "sigma_totcc/13 x N_bin/N_cc", with sigma_totcc per nucleon = <sigmaCC>_CH / 13;
- closure: sum over the grid of density x fine volume = sigma_totcc_per_nucleon x n_events_in_grid / N_cc, to 1e-9
  relative; sum(nevt) = n_events = n_events_in_grid.
Cell values = sum of density x fine volume over each cell's fine bins (s1_assemble.fine_map, which checks the H2
definition's digest and its fine-map digest). stat_err = sqrt(sum sumw2 x volume^2).

usage: python3 -I -B s3_tunes16.py --repo R --npz ar23=PATH --npz g18=PATH --out OUT.json
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np

FD = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
SUMS = f"{FD}/receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS"
H2 = "nd-unfolding/pv-ladder/readouts/h2_definition.json"
# --- pins (the tests rewrite only this block)
TUNES = {
    "ar23": {"tune": "AR23_20i_00_000", "name": "genie_v3_ar23_xsec5d.npz", "size": 1619792,
             "sha256": "8105f5b28073e5b34880d31b0908397a4afd53aa8d8b66821f3419f9096d56fe",
             "meta": f"{FD}/receipts-f1/run/cluster/f1b3/gen5d/genie_v3_ar23_xsec5d.meta.json"},
    "g18": {"tune": "G18_10a_02_11b", "name": "genie_v3_g18_xsec5d.npz", "size": 1620024,
            "sha256": "218832c68faedba958efaa4c50de5754f9d37d5b15e0d028839dc0ad82577a8a",
            "meta": f"{FD}/receipts-f1/run/cluster/f1b3/gen5d/genie_v3_g18_xsec5d.meta.json"},
}
# --- end pins
MEMBERS = {"xsec_flat", "sumw2_flat", "nevt_flat", "n_events", "shape", "meta_json",
           "edges_pt", "edges_pz", "edges_eavail", "edges_q3", "edges_W"}
PHASE_SPACE = "as gen_to_xsec5d.py (truth muon pT in [0,4.5], p|| in [1.5,60], theta_mu < 20 deg, CC)"
QUANTITY = "d5sigma/(dpT dp|| dEavail dq3 dW), cm^2/nucleon/(GeV/c)^2/GeV^3"
CONVENTION = "genie_to_xsec3d.py / gen_to_xsec_eavailW.py: sigma_totcc/13 x N_bin/N_cc"
LABEL = "generator definitions (gen_to_xsec5d.py GENIE extraction, genie_cv binning)"
SHIFT_NOTE = ("the measured definition shift for the same GENIE extraction (FD-GENCMP-REPORT.md:89-92): max "
              "|delta/sigma| per cell 0.062 (GENIE CV) and 0.063 (GENIE + MEC); not measured for AR23 or G18")
META_FIELDS = ("schema", "generator", "quantity", "axes", "shape", "edges", "phase_space", "normalisation",
               "n_events_in_grid")


class Refusal(Exception):
    pass


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_tune(repo: Path, key: str, path: Path, s1) -> dict:
    pin = TUNES[key]
    if path.name != pin["name"]:
        raise Refusal(f"{key}: file name {path.name} is not {pin['name']}")
    rel = os.path.relpath(os.path.realpath(path), repo)   # the committed copy inside --repo, cited by path in the output
    if rel == os.pardir or rel.startswith(os.pardir + os.sep) or os.path.isabs(rel):
        raise Refusal(f"{key}: {path} is not inside --repo; name the committed copy")
    st = os.stat(path)
    if st.st_size != pin["size"]:
        raise Refusal(f"{key}: size {st.st_size} is not the pinned {pin['size']}")
    got = sha256(path)
    if got != pin["sha256"]:
        raise Refusal(f"{key}: sha256 {got} is not the pinned {pin['sha256']}")
    sums = (repo / SUMS).read_text().split("\n")
    if not any(ln.split()[:1] == [pin["sha256"]] and ln.rstrip().endswith("/" + pin["name"]) for ln in sums if ln.strip()):
        raise Refusal(f"{key}: the pin is not the committed f1b3-SHA256SUMS line for {pin['name']}")
    with np.load(path, allow_pickle=False) as z:
        if set(z.files) != MEMBERS:
            raise Refusal(f"{key}: npz members {sorted(z.files)} are not the gen5d/v1 set")
        d = {k: z[k] for k in z.files}
    meta = json.loads((repo / pin["meta"]).read_text())
    emb = json.loads(str(d["meta_json"]))
    for f in META_FIELDS:
        if emb.get(f) != meta.get(f):
            raise Refusal(f"{key}: the npz's embedded meta differs from the committed meta on {f}")
    if meta["schema"] != "gen5d/v1" or meta["generator"] != f"genie_v3_{pin['tune']}":
        raise Refusal(f"{key}: schema/generator {meta['schema']}/{meta['generator']}")
    shape = tuple(int(x) for x in d["shape"])
    if shape != s1.fine_shape() or list(meta["axes"]) != list(s1.AXES):
        raise Refusal(f"{key}: shape {shape} / axes {meta['axes']} are not the note's fine grid")
    for a in s1.AXES:
        fine = np.asarray(s1.FINE[a], float)
        if not (np.array_equal(np.asarray(d[f"edges_{a}"], float), fine)
                and np.array_equal(np.asarray(meta["edges"][a], float), fine)):
            raise Refusal(f"{key}: the {a} edges are not the note's fine grid")
    if meta["phase_space"] != PHASE_SPACE:
        raise Refusal(f"{key}: phase space {meta['phase_space']!r}")
    if (s1.FINE["pt"][0], s1.FINE["pt"][-1], s1.FINE["pz"][0], s1.FINE["pz"][-1]) != (0.0, 4.5, 1.5, 60.0):
        raise Refusal("the fine grid does not span pT [0,4.5] x p|| [1.5,60]")
    if meta["quantity"] != QUANTITY:
        raise Refusal(f"{key}: quantity {meta['quantity']!r} is not per nucleon as expected")
    norm = meta["normalisation"]
    if norm.get("convention") != CONVENTION:
        raise Refusal(f"{key}: normalisation convention {norm.get('convention')!r}")
    n = int(np.prod(shape))
    for k in ("xsec_flat", "sumw2_flat", "nevt_flat"):
        if d[k].shape != (n,) or not np.all(np.isfinite(d[k])) or np.any(d[k] < 0):
            raise Refusal(f"{key}: {k} is not {n} finite non-negative values")
    nev = int(d["n_events"])
    if int(round(float(d["nevt_flat"].sum()))) != nev or nev != int(meta["n_events_in_grid"]):
        raise Refusal(f"{key}: event counts disagree (nevt sum, n_events, meta n_events_in_grid)")
    sig, ncc = float(norm["sigma_totcc_flux_avg_per_nucleon_cm2"]), int(norm["N_cc"])
    vol = s1.fine_volume()
    total = float(np.sum(d["xsec_flat"] * vol))
    want = sig * nev / ncc
    if not (want > 0 and abs(total - want) <= 1e-9 * want):
        raise Refusal(f"{key}: closure: sum(density x volume) = {total!r}, sigma x n_in_grid / N_cc = {want!r}")
    return {"d": d, "meta": meta, "sha256": got, "vol": vol, "total": total, "path": rel}


def cells(t: dict, fm: np.ndarray) -> dict:
    x = t["d"]["xsec_flat"] * t["vol"]
    w2 = t["d"]["sumw2_flat"] * t["vol"] ** 2
    nv = t["d"]["nevt_flat"]
    v, e2, nn = np.zeros(16), np.zeros(16), np.zeros(16)
    ok = fm >= 0
    np.add.at(v, fm[ok], x[ok])
    np.add.at(e2, fm[ok], w2[ok])
    np.add.at(nn, fm[ok], nv[ok])
    return {"cells": {f"R{i:02d}": {"value_cm2_per_nucleon": float(v[i]), "stat_err": float(np.sqrt(e2[i])),
                                    "nevt": int(round(nn[i]))} for i in range(16)},
            "unreported_cm2_per_nucleon": float(x[~ok].sum()), "grid_total_cm2_per_nucleon": t["total"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--npz", action="append", required=True, help="KEY=PATH, KEY in " + ",".join(TUNES))
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    repo, out = Path(a.repo).resolve(), Path(a.out)
    try:
        pairs = dict(s.split("=", 1) for s in a.npz)
        if sorted(pairs) != sorted(TUNES) or len(a.npz) != len(TUNES):
            raise Refusal(f"--npz must name each of {sorted(TUNES)} exactly once")
        if os.path.lexists(out):
            raise Refusal(f"{out} exists; nothing is overwritten")
        sys.path.insert(0, str(repo / "nd-unfolding"))
        import s1_assemble as sa
        import s5p_stage1_inspect as s1
        fm = sa.fine_map(repo / H2)
        tunes = {k: load_tune(repo, k, Path(pairs[k]), s1) for k in sorted(TUNES)}
    except (Refusal, ValueError, KeyError, OSError) as e:
        print(f"S3-TUNES16 REFUSED: {e}", file=sys.stderr)
        return 2
    except SystemExit as e:                       # s1_assemble's digest checks raise SystemExit(message)
        print(f"S3-TUNES16 REFUSED: {e}", file=sys.stderr)
        return 2
    me = Path(__file__).resolve()
    rec = {
        "schema": "s3-tunes16/1", "label": LABEL, "definition_shift_note": SHIFT_NOTE,
        "gate": "step 4 CLOSED until (a) B4's tune is named and (b) the held-out-tune replica binding is committed",
        "phase_space": PHASE_SPACE, "units": "cm^2/nucleon per cell (density x fine volume, summed)",
        "tunes": {k: {"tune": TUNES[k]["tune"], "npz": TUNES[k]["name"], "npz_path": t["path"], "npz_sha256": t["sha256"],
                      **cells(t, fm)} for k, t in tunes.items()},
        "code": {p.name: sha256(p) for p in (me, repo / "nd-unfolding/s1_assemble.py",
                                             repo / "nd-unfolding/s5p_stage1_inspect.py")},
        "h2_definition_sha256": sha256(repo / H2),
    }
    tmp = out.with_name(out.name + f".partial.{os.getpid()}")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
        f.write("\n")
    os.link(tmp, out)                             # never replaces an existing name
    os.unlink(tmp)
    print(f"S3-TUNES16 DONE {out} tunes={','.join(sorted(tunes))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
