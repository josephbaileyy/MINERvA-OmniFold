#!/usr/bin/env python3
"""Binned IBU in the note's tests with added features: run B (Sec. 4.2) and run C (Sec. 4.1). Rules: docs/orchestration/state/ibu-limits-bc-20261224/RULES.md

    python3 -B ibu_limits/ibu_limits.py b       --npz of_inputs_5d.npz --out NEW_FILE.json
    python3 -B ibu_limits/ibu_limits.py b139    --npz of_inputs_5d_v2.npz --out NEW_FILE.json      run B at 139.57 MeV: RULES-B139.md, same folder
    python3 -B ibu_limits/ibu_limits.py c-check --npz lat_1A.npz       --out NEW_FILE.json
    python3 -B ibu_limits/ibu_limits.py c       --npz lat_1A.npz --check C_CHECK.json --out NEW_FILE.json

SIMULATION ONLY. All three files also hold real data. Only the six arrays in ``ARRAYS`` are read, each by its name; no other array is opened and none is listed.
The whole file is read once as bytes for its sha256. Files are opened with O_NOATIME (joint139/noatime139.py).

The IBU here is made for these two tests. It gives no result of ours.

MEASURES: a property of the method. CANNOT AUTHORIZE: a sentence of the note.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy import sparse

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
for _p in (ND / "winj139", ND / "joint139"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import noatime139  # noqa: E402
import w_injection_139 as W  # noqa: E402

ARRAYS = W.ARRAYS                                                              # MCgen MCreco pass_reco pass_truth w_reco w_truth
SHA_B = W.SHA["135"]
SHA_B139 = W.SHA["139.57"]
SHA_C = "ed08f44d02a1b5c8219c91864924d7d6251925ba1e13884d8dae478c7b0403d7"
OLD_B = REPO / "docs/orchestration/state/wclosure-5d-20261012/closure_5d_w_bottom_line.json"
OLD_B139 = REPO / "docs/orchestration/state/v2-20261130/w-injection-139-result-20261224/result_139.json.txt"
NOTE_B = [-4.2, -9.4, -2.2]                                                    # OmniFold in the note: W's peak bin, the lowest and the highest of the seven cells
NOTE_B139 = REPO / "docs/orchestration/state/ibu-limits-bc-20261224/note139.json.txt"   # the same at 139.57 MeV; some lanes must not see these, so they aren't here
PEAK = 1                                                                       # the W bin 1.1 to 1.4 GeV
KS = (5, 10)
PRINTED = {"b": 5, "b139": 5, "c": 10}
IDENTITY = 1e-9
MAP_WITHIN = 1e-3

# The old test's numbers for playlist ME1A: 2D_OMNIFOLD_RUN_LOG_ARCHIVE.md at the tag evidence/prepublication-2026-08-20-0b329e8a, lines 1060-1069 and 2551-2663
OLD_C = {"rows": 2_682_267, "pass_reco": 1_729_050, "pseudo_data": 311_638.0, "pseudo_data_dpt030": 322_224.0, "truth_gauss_pt": 502_311.0,
         "dpt030_over_plain": 322_224 / 311_638, "tilt_over_plain_xsec": 3.268123 / 3.359}
WITHIN_C = {"rows": 5e-4, "pass_reco": 5e-4, "pseudo_data": 5e-4, "pseudo_data_dpt030": 5e-4, "truth_gauss_pt": 5e-4, "dpt030_over_plain": 5e-5, "tilt_over_plain_xsec": 3e-4}
BINS_C = 205


class Stop(Exception):
    pass


def bins(x: np.ndarray, edges) -> np.ndarray:
    """The flat bin number of each row, -1 outside. As in w_injection_139.Sample: the last bin holds its upper edge."""
    flat, inside = np.zeros(len(x), np.int64), np.ones(len(x), bool)
    for k, e in enumerate(edges):
        v = x[:, k].astype(float)
        i = np.searchsorted(e, v, side="right") - 1
        i[v == e[-1]] = len(e) - 2
        inside &= (i >= 0) & (i < len(e) - 1)
        flat = flat * (len(e) - 1) + i
    return np.where(inside, flat, -1)


class IBU:
    """D'Agostini's update without smoothing. The starting point is the simulated truth; a true bin without any reconstructed event keeps it.

    ``t``, ``r``: each event's true and reconstructed bin, -1 outside. ``seen``: it passes the reconstruction."""

    def __init__(self, t, r, seen, w_truth, w_reco, n: int):
        ok = seen & (r >= 0)
        self.n, self.r, self.ok = n, r, ok
        self.prior = np.bincount(t[t >= 0], weights=w_truth[t >= 0], minlength=n)
        both, stray = ok & (t >= 0), ok & (t < 0)
        self.m = sparse.csr_matrix((w_reco[both], (r[both], t[both])), shape=(n, n))
        self.fixed = np.bincount(r[stray], weights=w_reco[stray], minlength=n)  # true bin outside the grid: a known term
        if np.any(self.m.data < 0) or np.any(self.prior < 0) or np.any(self.prior[np.unique(self.m.indices)] <= 0):
            raise Stop("a negative weight sum, or reconstructed events in a true bin without truth")
        self.res = self.m @ sparse.diags(np.divide(1.0, self.prior, out=np.zeros(n), where=self.prior > 0))
        self.eff = np.asarray(self.res.sum(axis=0)).ravel()
        self.info = {"events_outside_the_true_bins": int(stray.sum()), "seen_events_outside_the_reconstructed_bins": int((seen & (r < 0)).sum()),
                     "true_bins_filled": int((self.prior > 0).sum()), "reconstructed_bins_filled": int((np.asarray(self.m.sum(axis=1)).ravel() > 0).sum()),
                     "truth_share_without_reconstructed_events": float(self.prior[self.eff <= 0].sum() / self.prior.sum())}

    def counts(self, w) -> np.ndarray:
        """The pseudo-data in the reconstructed bins, one weight per event."""
        return np.bincount(self.r[self.ok], weights=w[self.ok], minlength=self.n)

    def unfold(self, y, ks=KS) -> dict:
        u, on, back, out = self.prior.copy(), self.eff > 0, self.res.T.tocsr(), {}
        for k in range(1, max(ks) + 1):
            f = self.res @ u + self.fixed
            u[on] = (u * (back @ np.divide(y, f, out=np.zeros(self.n), where=f > 0)))[on] / self.eff[on]
            if k in ks:
                out[k] = u.copy()
        return out

    def identity(self, w_reco) -> float:
        """Unchanged pseudo-data must give the simulated truth back. The largest relative difference."""
        full = self.prior > 0
        return max(float(np.max(np.abs(u[full] / self.prior[full] - 1))) for u in self.unfold(self.counts(w_reco)).values())


# ---------------------------------------------------------------------------------------------- run B
def percent(ratios) -> dict:
    """What the sentences need: how far the W spectrum's peak bin and the seven cells below it are from the truth, in percent."""
    cells = [100 * (row[PEAK] - 1) for row in ratios["cells"]]
    return {"W_peak_bin": 100 * (ratios["W"][PEAK] - 1), "cells_lowest": min(cells), "cells_highest": max(cells), "cells": cells}


def differs_139(u: dict, old: dict) -> list:
    """The numbers without training, against those that OmniFold's test at 139.57 MeV recorded with the same class ``Sample``."""
    was = old["untrained"]
    wrong = [f"{k}: {u[k]}, not {was[k]}" for k in ("rows", "rows_with_truth", "rows_dropped", "pseudo_data_rows", "feature_bins") if u[k] != was[k]]
    wrong += [f"{k}: {u[k]}, not {was[k]}" for k in ("mean_factor", "feature") if not abs(u[k] / was[k] - 1) <= IDENTITY]
    return wrong + ([] if old["events_sha256"]["139.57"] == SHA_B139 and old["fits"][0]["seed"] == 42 else ["the record is of other events or another seed"])


def run_b(npz: Path, what: str = "b") -> dict:
    s, old = W.Sample(npz), json.loads((OLD_B if what == "b" else OLD_B139).read_text())
    u = s.untrained()
    ref, nom = s.spectrum(s.w_truth * s.f), s.spectrum(s.w_truth)
    if what == "b":
        recorded = np.array(old["secondary_eavail_w"]["injected_map"])
        apart = float(np.max(np.abs(ref / nom - recorded)))
        omnifold = percent({"W": old["w_marginal"]["unfolded_over_reference_per_bin"], "cells": old["secondary_eavail_w"]["ratio_map"]})
        wrong = W.untrained_wrong(u)
    else:                                                                      # this record has the feature in the six W bins only, not in the 42 cells
        apart = float(np.max(np.abs(ref.sum(0) / nom.sum(0) - 1 - old["untrained"]["injected_minus_1_W"])))
        omnifold = percent({"W": old["fits"][0]["unfolded_over_reference_W"], "cells": old["fits"][0]["unfolded_over_reference_eavail_W"]})
        wrong = differs_139(u, old)
    note = [round(omnifold[k], 1) for k in ("W_peak_bin", "cells_lowest", "cells_highest")]
    wrong += [] if apart <= (MAP_WITHIN if what == "b" else IDENTITY) else [f"the injected feature differs from the record by up to {apart:.2e}"]
    wrong += [] if note == (NOTE_B if what == "b" else json.loads(NOTE_B139.read_text())["omnifold_percent"]) else [f"the recorded OmniFold numbers give {note}, not the note's"]
    out = {"untrained": u, "map_apart": apart, "omnifold_as_recorded": omnifold}
    if not wrong:
        n = int(np.prod([len(e) - 1 for e in W.EDGES]))
        ibu = IBU(bins(s.gen, W.EDGES), bins(s.reco, W.EDGES), s.pseudo, s.w_truth, s.w_reco, n)
        out |= {"true_bins": n, "ibu": ibu.info, "identity": ibu.identity(s.w_reco)}
        wrong += [] if out["identity"] <= IDENTITY else [f"unchanged pseudo-data come back {out['identity']:.2e} off"]
    if not wrong:
        out["results"] = {}
        for k, x in ibu.unfold(ibu.counts(s.w_reco * s.f)).items():
            m = x.reshape([len(e) - 1 for e in W.EDGES]).sum(axis=(0, 1, 3))     # E_avail, W
            r = {"W": (m.sum(0) / ref.sum(0)).tolist(), "cells": (m / ref).tolist()}
            out["results"][str(k)] = r | {"percent": percent(r)}
    return out | {"wrong": wrong, "pass": not wrong}


# ---------------------------------------------------------------------------------------------- run C
class Muon:
    """The simulated events of playlist ME1A in the two muon momenta."""

    def __init__(self, npz: Path):
        with np.load(npz, allow_pickle=False) as z:
            a = {k: z[k] for k in ARRAYS}
        self.gen, self.reco = a["MCgen"][:, :2].astype(float), a["MCreco"][:, :2].astype(float)
        self.pass_truth = a["pass_truth"].astype(bool)
        self.pass_reco = a["pass_reco"].astype(bool)
        self.seen = self.pass_reco & self.pass_truth
        self.w_truth, self.w_reco = a["w_truth"].astype(float), a["w_reco"].astype(float)
        self.edges = W.EDGES[:2]
        self.t, self.r = np.where(self.pass_truth, bins(self.gen, self.edges), -1), bins(self.reco, self.edges)
        self.n = int(np.prod([len(e) - 1 for e in self.edges]))
        self.width = np.outer(*(np.diff(e) for e in self.edges)).ravel()

    def gauss_pt(self):
        return 1 + 0.2 * np.exp(-((self.gen[:, 0] - 0.4) / 0.1) ** 2)

    def tilt_pz(self):
        return (np.clip(self.gen[:, 1], 1e-6, None) / 5.0) ** 0.1

    def dpt(self, a):
        return 1 + a * np.exp(-((self.reco[:, 0] - self.gen[:, 0] - 0.1) / 0.05) ** 2)

    def truth(self, f=1.0):
        w, ok = self.w_truth * f, self.t >= 0
        return np.bincount(self.t[ok], weights=w[ok], minlength=self.n)

    def seen_sum(self, f=1.0) -> float:
        return float((self.w_reco * f)[self.seen & (self.r >= 0)].sum())


def compare_c(m: Muon) -> dict:
    plain, bumped = m.seen_sum(), m.seen_sum(m.dpt(0.3))
    got = {"rows": len(m.gen), "pass_reco": int(m.pass_reco.sum()), "pseudo_data": plain, "pseudo_data_dpt030": bumped, "truth_gauss_pt": float(m.truth(m.gauss_pt()).sum()),
           "dpt030_over_plain": bumped / plain, "tilt_over_plain_xsec": float((m.truth(m.tilt_pz()) / m.width).sum() / (m.truth() / m.width).sum())}
    apart = {k: got[k] / OLD_C[k] - 1 for k in OLD_C}
    filled = int((m.truth() > 0).sum())
    wrong = [f"{k}: {got[k]}, recorded {OLD_C[k]}, apart {v:+.1e}, limit {WITHIN_C[k]}" for k, v in apart.items() if not abs(v) <= WITHIN_C[k]]
    wrong += [] if filled == BINS_C else [f"{filled} bins hold events, not {BINS_C}"]
    return {"got": got, "recorded": OLD_C, "relative_difference": apart, "limits": WITHIN_C, "bins": filled, "truth_sum": float(m.truth().sum()), "wrong": wrong, "pass": not wrong}


def residual(x, ref) -> float:
    """The old test's measure: the median over the bins of |unfolded - truth| / truth, in percent. Bin widths and flux cancel."""
    ok = ref > 0
    return 100 * float(np.median(np.abs(x[ok] / ref[ok] - 1)))


def run_c(m: Muon) -> dict:
    ibu = IBU(m.t, m.r, m.seen, m.w_truth, m.w_reco, m.n)
    out = {"true_bins": m.n, "ibu": ibu.info, "identity": ibu.identity(m.w_reco)}
    wrong = [] if out["identity"] <= IDENTITY else [f"unchanged pseudo-data come back {out['identity']:.2e} off"]
    if not wrong:
        tests = {"dpt_0.05": (m.dpt(0.05), 1.0), "dpt_0.10": (m.dpt(0.10), 1.0), "dpt_0.30": (m.dpt(0.30), 1.0),
                 "gauss_pt": (m.gauss_pt(),) * 2, "tilt_pz": (m.tilt_pz(),) * 2}  # the change of the pseudo-data, and of the truth it's compared with
        out["omnifold_as_recorded"] = {"dpt_0.05": 0.570, "dpt_0.10": 1.144, "dpt_0.30": 3.425, "gauss_pt": 0.046, "tilt_pz": 0.013}
        out["results"] = {str(k): {} for k in KS}
        for name, (f, g) in tests.items():
            for k, x in ibu.unfold(ibu.counts(m.w_reco * f)).items():
                out["results"][str(k)][name] = residual(x, m.truth(g))
    return out | {"wrong": wrong, "pass": not wrong}


# ---------------------------------------------------------------------------------------------- both
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("what", choices=("b", "b139", "c-check", "c"))
    ap.add_argument("--npz", type=Path, required=True)
    ap.add_argument("--check", type=Path, help="run C only: c-check's own output")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        if a.out.exists():
            raise Stop(f"{a.out} exists; a run is never repeated over its own output")
        want = {"b": SHA_B, "b139": SHA_B139}.get(a.what, SHA_C)
        if a.what == "c":
            c = json.loads(a.check.read_text()) if a.check else {}
            if c.get("what") != "c-check" or c.get("pass") is not True or c.get("events_sha256") != want or c.get("code_sha256") != code():
                raise Stop("run C needs a passed c-check of this file by this program")
        if (got := W.file_sha(a.npz)) != want:
            raise Stop(f"{a.npz}: sha256 {got}, not {want}")
        res = run_b(a.npz, a.what) if a.what in ("b", "b139") else compare_c(Muon(a.npz)) if a.what == "c-check" else run_c(Muon(a.npz))
        head = {"schema": "ibu-limits/1", "what": a.what, "printed_iterations": PRINTED.get(a.what), "events_sha256": want, "code_sha256": code()}
        with open(a.out, "x") as f:
            f.write(json.dumps(head | res, indent=1, allow_nan=False) + "\n")
    except (Stop, OSError, KeyError, ValueError) as e:
        print(f"STOP {type(e).__name__}: {e}")
        return 3
    print(f"{a.what}: {'PASS' if res['pass'] else 'STOP ' + '; '.join(res['wrong'])}")   # no result on the screen
    return 0 if res["pass"] else 3


def code() -> dict:
    return {str(p.relative_to(REPO)): W.file_sha(p) for p in (Path(__file__).resolve(), Path(W.__file__).resolve(), Path(noatime139.__file__).resolve(), W.SCORE)}


if __name__ == "__main__":
    noatime139.install()                                                       # before any file is read
    raise SystemExit(main())
