#!/usr/bin/env python3
"""The size of the E_avail definition difference in the note's low-recoil comparison (Sec. 5.2), at prior level.

The note compares the 4D central values with MINERvA's low-recoil measurement (arXiv:2110.13372) on two common cells,
E_avail < 0.4 GeV in q3 [0.4, 0.6) and [0.6, 1.2) GeV, pz < 20 GeV (compare_ascencio_fullcov.py; RE-1 P4 gives 9.2 %
and 6.0 %). The two analyses define true E_avail differently. This script computes both definitions on the SAME
simulated events, the 4D's prior rows (MCgen, MnvTune-v1 w_truth), and reports the ratio of the two definitions'
predicted cross sections in those cells. There is no unfolding.

Definitions, in MeV per final-state particle (README.md section 1 cites each):
- v1 (ours as printed): CVUniverse::GetEAvailableTrue with 135 MeV for charged pions. Recomputed from the particle list
  and required to equal the stored MC_eavail numerically on every row (control K3; == treats +-0 alike).
- v2 (139.57): MC_eavail - 0.00457 GeV x n_pi+-, binding 1's expression (eavail_pion_mass.shift_eavail_gev, inlined
  so the script runs alone; a test holds the two equal).
- asc (Ascencio Eq. (1)): proton and charged-pion kinetic energy, plus the total energy of every other final-state
  particle except neutrons, with a nucleon mass taken from strange baryons. Choices the paper leaves open are declared
  in ASC_RULES and bracketed by the variants asc_anti (antibaryons at E + m_N, as kEAvail) and asc_clamp (max(0, .)).
- one-at-a-time: v2 plus a single species class of asc's extra terms, so the ratio splits into the pion-mass term and
  each species.

Usage: asc_defratio.py S1_DIR OUT_JSON [--allow-atime]
  S1_DIR    MP-2's S1 dumps, s1_<pl>.npz for the 12 playlists, each checked against its pinned sha256 and row count.
  OUT_JSON  a new file; the script refuses an existing path.
  --allow-atime  tests only: open without O_NOATIME (macOS has none). The connect's command line never carries it.
Exit: 0 written; 2 usage; 3 an input or control refused (nothing written); 4 an input's atime or identity changed
after a complete read (nothing written).

MEASURES: the prior-level ratios above, with MC-statistics errors, and the controls. CANNOT AUTHORIZE: any change to
the note or to a product. NOT CITABLE FOR: an unfolded effect; the ratios hold under MnvTune-v1's final states.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SCHEMA = "eav139-asc-defratio/1"

# MP-2's S1 dumps (docs/orchestration/state/measurement-paper/phase1/mp2/s1_receipt.json): sha256, rows, first MCgen row.
PINS = {
    "1A": ("edb1f615f92585f4fbd3a14e3466d567db5a7008ef2ea83d90d08772e39b8ec0", 2682267, 0),
    "1B": ("3ea17d2a3021ad342f8c3ed25c247bb70eb27b0a2e718981511986a660902289", 721082, 2682267),
    "1C": ("4259429e6ad57744ff130187d008b6c62659774af208d6f4c518b223159b32d8", 1376832, 3403349),
    "1D": ("d0dc1ec9b4f886552affe40603cb5cf54c8b7a59447ee59e750a290ce5750472", 4003632, 4780181),
    "1E": ("a478cb735fe94ca02d6723d08796effd5727ee0519dcd1a33437c6f41539984d", 3350021, 8783813),
    "1F": ("00429926be14dc168415bda72dbb673012439cf523421bfb2862df33bb294dff", 4660210, 12133834),
    "1G": ("8993ecfc1786dd2ac0acbe4a6e999be425a91217bbf122416e5952f232f977dd", 3922748, 16794044),
    "1L": ("a8082a81e09697ee1d163632cf568c3c1247efec9f86009a2a9c38e04bd43939", 383848, 20716792),
    "1M": ("af0dbe66c4aa28c9b04900c05596d45baf9f95468bd978c1bc01ffacfc78848a", 5917406, 21100640),
    "1N": ("91ee119ec868ff5e1161063b1b206782a4e52c0ae43087592722bf77451436c7", 3416266, 27018046),
    "1O": ("84056acb11fb59cbe5988eed771a40f3dc72a60414c6feeb9112747842f0e935", 1042088, 30434312),
    "1P": ("bb333f5def7b92aa180eb88d15540ee66592d255e33bdfbb47d311bae414c248", 1372703, 31476400),
}
PLAYLISTS = ["1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P"]
N_MCGEN = 32849103

M_P = 938.27          # MeV, CVUniverse.h's proton term; also the nucleon mass for strange baryons and antibaryons
MPI_V1 = 135.0        # MeV, v1's charged-pion constant
MPI_PM = 139.57       # MeV
D_V2 = (MPI_PM - MPI_V1) / 1000.0   # GeV per pion: eavail_pion_mass.per_pion_shift_gev(135, 139.57) (test holds it)
DM_STEP0 = 0.00457    # GeV, the exact literal step0 used (control K5 reproduces its numbers)

# The 4D's grid (unfold_nd_omnifold_unbinned.EXTRA_AXES; u2d PT/PZ edges) and the comparison's two super-cells.
PT_BOX = (0.0, 4.5)
PZ_BOX = (1.5, 60.0)
PZ_MU_MAX = 20.0      # compare_ascencio_fullcov.PZ_MU_MAX: pz bins whose upper edge is <= 20
MAX_THETA = math.radians(20.0)
EA_CELL = (0.0, 0.4)
CELLS = {"q3_0.4_0.6": (0.4, 0.6), "q3_0.6_1.2": (0.6, 1.2)}
# step0's 7 fine E_avail bins (eavail_step0.FINE[2]) and its grid for the K5 control
FINE = [
    [0.0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5],
    [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0],
    [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0],
    [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0],
    [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0],
]
# step0.json (eavail-switch-pricing-20261031/step0) signal_reco_truth_phase_space: the same rows, read from the 5D
# omnifile. K5 must reproduce these; the tolerances are declared in README.md section 3.
STEP0 = {
    "rows_kept": 32846302,
    "sum_w": 5778936.126366271,
    "npip_mean_w": 1.1262870908458826,
    "ebins_all_rel_change": [0.009674593978420387, 0.008825171089385467, 0.0024273936253607583,
                             -0.0007283604647835741, -0.0018171488434614708, -0.001970982830805071,
                             -0.0035226092691343453],
}
TOL_SUM_REL = 1e-9
TOL_REL_CHANGE_ABS = 2e-6
TOL_K7_GEV = 1e-4     # 0.1 MeV per row: 1000x below the 100 MeV bins and 45x below one pion's 4.57 MeV shift, which
                      # K7 exists to catch; above the float32 rounding of one stored energy below 2 TeV, though a row
                      # of many float32 energies can sum past it (read r2 MAJOR 1, r3 MINOR); fs_E_dtype is recorded

# asc's species classes. Each particle falls in exactly one; "ours" holds the species v1 and v2 already count.
CLASSES = ["kaon", "eta_other_meson", "strange_baryon", "e_pm", "antibaryon", "other"]
ASC_RULES = {
    "proton (2212)": "E - 938.27 (kinetic)",
    "charged pion (+-211)": "E - 139.57 (kinetic)",
    "pi0 (111), photon (22)": "E (total)",
    "neutron, antineutron (+-2112)": "excluded",
    "primary muon (13, E == mc_primFSLepton E)": "excluded (the lepton, not hadronic)",
    "neutrinos (+-12, 14, 16)": "excluded (declared; Eq. (1) is silent)",
    "nuclei and GENIE pseudo-particles (|pdg| >= 1e9)": "excluded (declared; Eq. (1) is silent; kEAvail excludes them)",
    "strange baryons (PDG digits of |pdg| % 10000: n_q1 = 3, n_q3 > 0; pdg > 0)": "E - 938.27",
    "antibaryons (n_q1 > 0, n_q3 > 0, pdg < 0; not -2112)": "E (total; asc_anti: E + 938.27)",
    "everything else (kaons, eta, e+-, other mesons, charm baryons, diquarks)": "E (total)",
    "negative sum": "kept (asc_clamp: max(0, .))",
}


class Refused(RuntimeError):
    pass


def classify(pdg: np.ndarray, E: np.ndarray, is_primary_mu: np.ndarray):
    """Per particle: (class index into ['ours'] + CLASSES + ['excluded'], asc contribution MeV, asc_anti MeV)."""
    a = np.abs(pdg)
    # PDG numbering: the quark digits n_q1 n_q2 n_q3 are |pdg| % 10000's thousands, hundreds and tens, so excited
    # states (13122, 100221) classify as their ground states. Three quarks (n_q1 > 0, n_q3 > 0) is a baryon, whose
    # heaviest quark is n_q1; n_q1 = 0 with n_q2, n_q3 > 0 is a meson; a diquark (n_q3 = 0) is neither.
    hadron = a < 1000000000
    q = a % 10000
    nq1, nq2, nq3 = q // 1000, (q // 100) % 10, (q // 10) % 10
    baryon = hadron & (nq1 > 0) & (nq3 > 0)
    meson = hadron & (nq1 == 0) & (nq2 > 0) & (nq3 > 0)
    strange_b = baryon & (nq1 == 3) & (pdg > 0)
    anti_b = baryon & (pdg < 0) & (pdg != -2112)
    excluded = (a == 2112) | is_primary_mu | (a == 12) | (a == 14) | (a == 16) | (a >= 1000000000)
    ours = (pdg == 2212) | (a == 211) | (pdg == 111) | (pdg == 22)
    kaon = (a == 321) | (a == 311) | (pdg == 130) | (pdg == 310)
    e_pm = a == 11
    other_meson = meson & ~ours & ~kaon & ~excluded
    cls = np.full(pdg.size, -1, np.int64)
    order = [("ours", ours & ~excluded), ("kaon", kaon & ~excluded), ("eta_other_meson", other_meson),
             ("strange_baryon", strange_b & ~excluded), ("e_pm", e_pm & ~excluded),
             ("antibaryon", anti_b & ~excluded)]
    names = ["ours"] + CLASSES + ["excluded"]
    for name, m in order:
        cls = np.where((cls < 0) & m, names.index(name), cls)
    cls = np.where(excluded, names.index("excluded"), cls)
    cls = np.where(cls < 0, names.index("other"), cls)
    contrib = np.where(pdg == 2212, E - M_P, E)
    contrib = np.where(a == 211, E - MPI_PM, contrib)
    contrib = np.where(strange_b, E - M_P, contrib)
    contrib = np.where(excluded, 0.0, contrib)
    anti = np.where(anti_b & ~excluded, E + M_P, contrib)
    return cls, contrib, anti, names


def seqsum(contrib: np.ndarray, off: np.ndarray) -> np.ndarray:
    """Row sums in particle order (a sequential double sum, as CVUniverse::GetEAvailableTrue adds)."""
    n = np.diff(off)
    rec = np.zeros(n.size)
    for k in range(int(n.max()) if n.size else 0):
        m = n > k
        rec[m] = rec[m] + contrib[off[:-1][m] + k]
    return rec


def eavail_v1(pdg, E, off, mpi):
    """CVUniverse::GetEAvailableTrue (mp2_s1_dump.eavail_mat's body), MeV."""
    c = np.where(pdg == 22, E, 0.0)
    c = np.where(np.abs(pdg) == 211, E - mpi, c)
    c = np.where(pdg == 111, E, c)
    c = np.where(pdg == 2212, E - 938.27, c)
    return seqsum(c, off)


def primary_muon(pdg, E, off, lepE):
    """The first particle per row with pdg 13 and E equal to mc_primFSLepton's E; refuses a row without one."""
    rowid = np.repeat(np.arange(off.size - 1), np.diff(off))
    cand = (pdg == 13) & (E == lepE[rowid])
    idx = np.nonzero(cand)[0]
    first = np.full(off.size - 1, -1, np.int64)
    r = rowid[idx]
    uniq, pos = np.unique(r, return_index=True)
    first[uniq] = idx[pos]
    if np.any(first < 0):
        raise Refused(f"K4: {int((first < 0).sum())} rows have no primary muon in the particle list")
    is_mu = np.zeros(pdg.size, bool)
    is_mu[first] = True
    return is_mu, int(idx.size - uniq.size)


def open_input(path: Path, allow_atime: bool):
    flags = os.O_RDONLY
    noatime = getattr(os, "O_NOATIME", None)
    if noatime is None and not allow_atime:
        raise Refused("this platform has no O_NOATIME; only tests may pass --allow-atime")
    if noatime is not None:
        flags |= noatime
    return os.fdopen(os.open(path, flags), "rb")


def sha256_fh(fh) -> str:
    h = hashlib.sha256()
    for b in iter(lambda: fh.read(1 << 24), b""):
        h.update(b)
    return h.hexdigest()


def ident(st):
    """The file's identity and content stamps; not ctime, which a chmod or chgrp moves with the bytes unchanged
    (read defratio-r2 MINOR 2). The bytes themselves are pinned by K1's sha256."""
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def fine_index(cols):
    """eavail_step0.fine_index: flat C-order fine index, -1 outside (np.histogramdd's rule)."""
    idx = []
    for c, e in zip(cols, FINE):
        e = np.asarray(e)
        k = np.searchsorted(e, c, side="right") - 1
        k = np.where(c == e[-1], len(e) - 2, k)
        idx.append(np.where((c >= e[0]) & (c <= e[-1]), k, -1))
    ok = np.all([k >= 0 for k in idx], axis=0)
    flat = np.full(cols[0].size, -1, np.int64)
    flat[ok] = np.ravel_multi_index([k[ok] for k in idx], [len(e) - 1 for e in FINE])
    return flat


def ebins_all(flat, w):
    n = int(np.prod([len(e) - 1 for e in FINE]))
    fine = np.bincount(flat[flat >= 0], weights=w[flat >= 0], minlength=n)
    ea = np.unravel_index(np.arange(n), [len(e) - 1 for e in FINE])[2]
    return np.bincount(ea, weights=fine, minlength=7)


def f32(x):
    """The float32 value MCgen holds (nn_dump_inputs' cast), compared as float64, as np.histogramdd does."""
    return np.asarray(x).astype(np.float32).astype(np.float64)


def in_cell(ea, q3, lo_hi):
    with np.errstate(invalid="ignore"):
        return (ea >= EA_CELL[0]) & (ea < EA_CELL[1]) & (q3 >= lo_hi[0]) & (q3 < lo_hi[1])


class Acc:
    """Float64 sums, added playlist by playlist in a fixed order."""

    def __init__(self):
        self.d = {}

    def add(self, key, v):
        self.d[key] = self.d.get(key, 0.0) + float(v)

    def get(self, key):
        return self.d.get(key, 0.0)


def process(p, z, acc, ctl):
    pdg = np.asarray(z["fs_pdg"]).astype(np.int64)
    E = np.asarray(z["fs_E"])
    off = np.asarray(z["fs_offsets"]).astype(np.int64)
    n = int(z["n_rows"])
    if off.size != n + 1 or off[0] != 0 or off[-1] != pdg.size or E.size != pdg.size or np.any(np.diff(off) < 0):
        raise Refused(f"K2: {p} particle offsets are inconsistent")
    pt, pz = np.asarray(z["g2_MC"], np.float64), np.asarray(z["g2_MC_pz"], np.float64)
    q3, W = np.asarray(z["g2_MC_q3"], np.float64), np.asarray(z["g2_MC_W"], np.float64)
    ea_stored = np.asarray(z["g2_MC_eavail"])
    wr = np.asarray(z["w_truth_raw"], np.float64)          # the cut is on the raw weight, as step0 and the producers
    w = np.asarray(z["w_truth_raw"]) * z["pot_scale"]       # (read defratio-r1 BLOCKER); sums use w x pot_scale
    lep = np.asarray(z["mc_primFSLepton"]).reshape(-1, 4)
    for name, arr in (("g2_MC", pt), ("g2_MC_pz", pz), ("g2_MC_q3", q3), ("g2_MC_W", W), ("g2_MC_eavail", ea_stored),
                      ("w", w), ("mc_primFSLepton", lep)):
        if arr.shape[0] != n:
            raise Refused(f"K2: {p} {name} has {arr.shape[0]} rows, not {n}")
    ctl["fs_E_dtype"] = str(E.dtype)

    # K3: v1 recomputed from the particles, in the producer's own arithmetic (the stored dtype), equals the stored
    # MC_eavail on every row
    v1 = eavail_v1(pdg, E, off, MPI_V1) / 1000.0
    nbit = int(np.sum(v1 == ea_stored))
    ctl["K3_rows_equal"] += nbit
    if nbit != n:
        raise Refused(f"K3: {p} v1 recompute differs from stored MC_eavail on {n - nbit} rows")
    v1 = np.asarray(ea_stored, np.float64)

    # n_pi+- as the event loop's MC_npip counts them (E - 139.57 > 0); step0 measured none at or below
    rowid = np.repeat(np.arange(n), np.diff(off))
    pion = np.abs(pdg) == 211
    E64 = E.astype(np.float64)       # thresholds and the new sums in double whatever the stored dtype (read r2 MAJOR 1)
    low = int(np.sum(pion & (E64 - MPI_PM <= 0)))
    ctl["K6_pions_at_or_below_139p57"] += low
    if low:
        raise Refused(f"K6: {p} has {low} charged pions at or below 139.57 MeV (the v2 shift would not be exact)")
    npip = np.bincount(rowid[pion & (E64 - MPI_PM > 0)], minlength=n).astype(np.float64)
    v2 = v1 - D_V2 * npip

    is_mu, extra_mu = primary_muon(pdg, E, off, lep[:, 3])
    ctl["K4_extra_primary_muon_matches"] += extra_mu
    cls, contrib, anti, names = classify(pdg, E64, is_mu)
    # K8: every particle a definition counts has a finite energy (a NaN would silently drop a row from a cell); an
    # excluded particle's energy enters no sum, so a non-finite one is counted, not refused (read r2 MAJOR 2)
    fin_e = np.isfinite(E64)
    used = cls != names.index("excluded")
    if not np.all(fin_e[used]):
        raise Refused(f"K8: {p} has {int((~fin_e & used).sum())} non-finite energies on counted particles")
    ctl["K8_nonfinite_excluded_particles"] += int((~fin_e & ~used).sum())
    asc = seqsum(contrib, off) / 1000.0
    asc_anti = seqsum(anti, off) / 1000.0
    asc_clamp = np.maximum(asc, 0.0)
    ours139 = eavail_v1(pdg, E64, off, MPI_PM) / 1000.0
    defs = {"v1": v1, "v2": v2, "asc": asc, "asc_anti": asc_anti, "asc_clamp": asc_clamp, "ours139_particles": ours139}
    for c in CLASSES:
        part = np.where(cls == names.index(c), contrib, 0.0)
        defs["v2+" + c] = v2 + seqsum(part, off) / 1000.0
    # K7: v2 equals the particle recompute at 139.57 to rounding, and asc = ours139 + the class terms; every
    # definition finite on every row (read defratio-r1 MAJOR 2: a NaN must refuse, never vanish from a max)
    allx = np.where((cls >= 1) & (cls <= len(CLASSES)), contrib, 0.0)
    recon = ours139 + seqsum(allx, off) / 1000.0
    d_v2, d_asc = np.abs(v2 - ours139), np.abs(asc - recon)
    if not (np.all(np.isfinite(d_v2)) and np.all(np.isfinite(d_asc))
            and all(np.all(np.isfinite(v)) for v in defs.values())):
        raise Refused(f"K7: {p} a definition is non-finite on some row")
    ctl["K7_v2_vs_particles_maxabs_GeV"] = max(ctl["K7_v2_vs_particles_maxabs_GeV"], float(d_v2.max(initial=0.0)))
    ctl["K7_asc_vs_sum_maxabs_GeV"] = max(ctl["K7_asc_vs_sum_maxabs_GeV"], float(d_asc.max(initial=0.0)))

    # K5: step0's selection and fine bins on the same rows, v1 against step0's v2 expression
    fin = np.isfinite(pt) & np.isfinite(pz) & np.isfinite(v1) & np.isfinite(q3) & np.isfinite(W) & np.isfinite(wr)
    box = (pt >= PT_BOX[0]) & (pt <= PT_BOX[1]) & (pz >= PZ_BOX[0]) & (pz <= PZ_BOX[1])
    with np.errstate(invalid="ignore"):
        th = np.arctan2(pt, pz) < MAX_THETA
        keep5 = fin & (wr >= 0) & (wr < 1e4) & box & th
    acc.add("K5_rows_kept", keep5.sum())
    acc.add("K5_sum_w", w[keep5].sum())
    acc.add("K5_npip_w", (w[keep5] * npip[keep5]).sum())
    for tag, ea in (("135", v1), ("139p57", v1 - DM_STEP0 * npip)):
        eb = ebins_all(fine_index([pt[keep5], pz[keep5], ea[keep5], q3[keep5], W[keep5]]), w[keep5])
        for j in range(7):
            acc.add(f"K5_ebin_{tag}_{j}", eb[j])

    # the comparison's gate: the 4D phase space (row admission in float64, as the producer admitted MCgen rows) with
    # pz < 20, and the cell edges on MCgen's float32 values (read defratio-r1 MINOR 1); and theirs, 1.5 < p_mu < 20,
    # on the physical momentum (only rows inside our box exist)
    with np.errstate(invalid="ignore"):
        base = (np.isfinite(pt) & np.isfinite(pz) & np.isfinite(q3) & np.isfinite(wr) & (wr >= 0) & (wr < 1e4) & box
                & (np.arctan2(pt, pz) < MAX_THETA))
        pmu = np.hypot(pt, pz)
        gates = {"pz_lt_20": base & (f32(pz) < PZ_MU_MAX), "pmu_lt_20": base & (pmu > 1.5) & (pmu < PZ_MU_MAX)}
    ctl["rows_nonfinite_q3"] += int(np.sum(~np.isfinite(q3)))
    q3c = f32(q3)
    defs32 = {d: f32(ea) for d, ea in defs.items()}
    w2 = w * w
    masks = {}
    for g, gm in gates.items():
        for cname, lo_hi in CELLS.items():
            for d, ea in defs32.items():
                m = gm & in_cell(ea, q3c, lo_hi)
                masks[(g, cname, d)] = m
                acc.add(f"S|{g}|{cname}|{d}", w[m].sum())
                acc.add(f"S2|{g}|{cname}|{d}", w2[m].sum())
                acc.add(f"N|{g}|{cname}|{d}", m.sum())
    for cname in CELLS:                                     # the muon-gate term, per definition
        for d in GATE_DEFS:
            ma, mb = masks[("pz_lt_20", cname, d)], masks[("pmu_lt_20", cname, d)]
            acc.add(f"GA2|{cname}|{d}", w2[ma & ~mb].sum())
            acc.add(f"GB2|{cname}|{d}", w2[mb & ~ma].sum())
    for g in gates:
        for cname in CELLS:
            for a, b in PAIRS:
                ma, mb = masks[(g, cname, a)], masks[(g, cname, b)]
                acc.add(f"OA2|{g}|{cname}|{a}|{b}", w2[ma & ~mb].sum())
                acc.add(f"OB2|{g}|{cname}|{a}|{b}", w2[mb & ~ma].sum())
                acc.add(f"OA|{g}|{cname}|{a}|{b}", w[ma & ~mb].sum())
                acc.add(f"OB|{g}|{cname}|{a}|{b}", w[mb & ~ma].sum())
    # census: particles by asc class, all rows and the rows in v1's cells (pz < 20 gate)
    inany = np.zeros(n, bool)
    for cname in CELLS:
        inany |= masks[("pz_lt_20", cname, "v1")]
    for i, nm in enumerate(names):
        m = cls == i
        acc.add(f"census_particles|all|{nm}", m.sum())
        acc.add(f"census_particles|v1_cells|{nm}", (m & inany[rowid]).sum())
        acc.add(f"census_rows_w|v1_cells|{nm}", w[np.unique(rowid[m & inany[rowid]])].sum())
    # census: every (PDG code, class) pair with its particle count; key = 16 pdg + class decodes by floor division
    key = pdg.astype(np.int64) * 16 + cls
    for k, cnt in zip(*np.unique(key, return_counts=True)):
        tag = f"{int(k) // 16}|{names[int(k) % 16]}"
        ctl["census_pdg"][tag] = ctl["census_pdg"].get(tag, 0) + int(cnt)


GATE_DEFS = ["v1", "v2", "asc"]
BASE_PAIRS = [("v1", "asc"), ("v2", "asc"), ("v1", "v2"), ("v1", "asc_anti"), ("v1", "asc_clamp")]
PAIRS = BASE_PAIRS + [("v1", "v2+" + c) for c in CLASSES]


def ratio(acc, g, cname, a, b):
    """S_a / S_b and its MC-statistics error. With S_a = S + A and S_b = S + B (S the rows in both cells, A and B the
    rows in one only; rows independent, Var = sum w^2): Var(R) = (Var A + R^2 Var B + (1 - R)^2 Var S) / S_b^2."""
    q = quotient(acc.get(f"S|{g}|{cname}|{a}"), acc.get(f"S|{g}|{cname}|{b}"), acc.get(f"OA2|{g}|{cname}|{a}|{b}"),
                 acc.get(f"OB2|{g}|{cname}|{a}|{b}"), acc.get(f"S2|{g}|{cname}|{a}"))
    q.update(only_a_w=acc.get(f"OA|{g}|{cname}|{a}|{b}"), only_b_w=acc.get(f"OB|{g}|{cname}|{a}|{b}"))
    return q


def quotient(sa, sb, oa2, ob2, s2a):
    """R = S_a / S_b with Var(R) = (sum_{a only} w^2 + R^2 sum_{b only} w^2 + (1 - R)^2 sum_{both} w^2) / S_b^2; a zero
    denominator gives None, never a division."""
    if not sb > 0:
        return {"S_a": sa, "S_b": sb, "ratio": None, "pct": None, "mc_stat_pct": None}
    r = sa / sb
    vs = s2a - oa2
    err = math.sqrt(oa2 + r * r * ob2 + (1.0 - r) ** 2 * vs) / sb
    return {"S_a": sa, "S_b": sb, "ratio": r, "pct": 100.0 * (r - 1.0), "mc_stat_pct": 100.0 * err}


def gate_ratio(acc, cname, d):
    """S(pz < 20) / S(1.5 < p_mu < 20) for one definition, with the same delta-method error as ratio()."""
    return quotient(acc.get(f"S|pz_lt_20|{cname}|{d}"), acc.get(f"S|pmu_lt_20|{cname}|{d}"),
                    acc.get(f"GA2|{cname}|{d}"), acc.get(f"GB2|{cname}|{d}"), acc.get(f"S2|pz_lt_20|{cname}|{d}"))


def atime_report(pre):
    """On a refusal, re-stat every input stat-ed so far and name any whose atime moved (read defratio-r1 MINOR 4:
    the exit stays 3, but the purge exposure is still reported)."""
    for path, at in pre.items():
        try:
            now = os.stat(path).st_atime_ns
        except OSError as e:
            print(f"ATIME UNKNOWN: {path}: {e}", file=sys.stderr)
            continue
        if now != at:
            print(f"ATIME CHANGED: {path} {at} -> {now}", file=sys.stderr)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = [a for a in argv if a.startswith("--")]
    if len(args) != 2 or any(f != "--allow-atime" for f in flags):
        print(__doc__, file=sys.stderr)
        return 2
    s1, out = Path(args[0]), Path(args[1])
    allow_atime = "--allow-atime" in flags
    if out.exists():
        print(f"REFUSED: {out} exists", file=sys.stderr)
        return 2
    t0 = time.time()
    code_sha = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    res = {"schema": SCHEMA, "host": os.uname().nodename, "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "code_sha256": code_sha, "numpy": np.__version__, "inputs": {}, "asc_rules": ASC_RULES}
    ctl = {"K3_rows_equal": 0, "K4_extra_primary_muon_matches": 0, "K6_pions_at_or_below_139p57": 0,
           "K8_nonfinite_excluded_particles": 0,
           "K7_v2_vs_particles_maxabs_GeV": 0.0, "K7_asc_vs_sum_maxabs_GeV": 0.0, "rows_nonfinite_q3": 0,
           "census_pdg": {}}
    acc = Acc()
    pre = {}
    try:
        if sorted(PINS) != sorted(PLAYLISTS):
            raise Refused(f"K1: pins cover {sorted(PINS)}, not the 12 playlists")
        row0 = 0
        for p in PLAYLISTS:
            sha, nrows, r0 = PINS[p]
            if r0 != row0:
                raise Refused(f"K2: {p} pinned mcgen_row0 {r0} != {row0}")
            row0 += nrows
        if row0 != N_MCGEN:
            raise Refused(f"K2: pinned rows sum to {row0}, not {N_MCGEN}")
        for p in PLAYLISTS:
            path = s1 / f"s1_{p}.npz"
            st0 = os.stat(path)
            pre[path] = st0.st_atime_ns
            # K1 on the descriptor that is then loaded (read defratio-r1 MAJOR 3): hash, rewind, load; the path and
            # the descriptor must name the same unchanged file before and after
            with open_input(path, allow_atime) as fh:
                if ident(os.fstat(fh.fileno())) != ident(st0):
                    raise Refused(f"K1: {path} changed between stat and open")
                got = sha256_fh(fh)
                res["inputs"][p] = {"path": str(path), "sha256": got, "bytes": st0.st_size}
                if got != PINS[p][0]:
                    raise Refused(f"K1: {path} sha256 {got} != pinned {PINS[p][0]}")
                fh.seek(0)
                z = np.load(fh)
                if int(z["n_rows"]) != PINS[p][1] or int(z["mcgen_row0"]) != PINS[p][2]:
                    raise Refused(f"K2: {p} rows/row0 {int(z['n_rows'])}/{int(z['mcgen_row0'])} != pinned")
                process(p, z, acc, ctl)
                z.close()
                if ident(os.fstat(fh.fileno())) != ident(st0):
                    raise Refused(f"K1: {path} changed while it was read")
            st1 = os.stat(path)
            if (st1.st_atime_ns, *ident(st1)) != (st0.st_atime_ns, *ident(st0)):
                print(f"STOP: {path} atime/identity changed", file=sys.stderr)
                return 4
            res["inputs"][p]["atime_ns"] = st1.st_atime_ns
            print(p, "done", round(time.time() - t0, 1), "s", flush=True)
        k5 = {"rows_kept": int(acc.get("K5_rows_kept")), "sum_w": acc.get("K5_sum_w"),
              "npip_mean_w": acc.get("K5_npip_w") / acc.get("K5_sum_w")}
        b135 = np.array([acc.get(f"K5_ebin_135_{j}") for j in range(7)])
        b139 = np.array([acc.get(f"K5_ebin_139p57_{j}") for j in range(7)])
        k5["ebins_all_rel_change"] = ((b139 - b135) / b135).tolist()
        k5["pass"] = bool(                                   # all(... <= tol) is False on a NaN; max() was not
            k5["rows_kept"] == STEP0["rows_kept"]
            and abs(k5["sum_w"] / STEP0["sum_w"] - 1) <= TOL_SUM_REL
            and abs(k5["npip_mean_w"] / STEP0["npip_mean_w"] - 1) <= TOL_SUM_REL
            and len(k5["ebins_all_rel_change"]) == len(STEP0["ebins_all_rel_change"])
            and all(abs(a - b) <= TOL_REL_CHANGE_ABS
                    for a, b in zip(k5["ebins_all_rel_change"], STEP0["ebins_all_rel_change"])))
        ctl["K5_step0"] = k5
        ctl["K3_pass"] = ctl["K3_rows_equal"] == N_MCGEN
        ctl["K6_pass"] = ctl["K6_pions_at_or_below_139p57"] == 0
        ctl["K7_pass"] = (ctl["K7_v2_vs_particles_maxabs_GeV"] <= TOL_K7_GEV
                          and ctl["K7_asc_vs_sum_maxabs_GeV"] <= TOL_K7_GEV)
        bad = [k for k, ok in (("K3", ctl["K3_pass"]), ("K5", k5["pass"]), ("K6", ctl["K6_pass"]),
                               ("K7", ctl["K7_pass"])) if ok is not True]
        if bad:
            raise Refused(f"{','.join(bad)} failed: {json.dumps(ctl)}")
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        atime_report(pre)
        return 3
    except Exception as e:                                   # an unreadable input or member also writes nothing
        print(f"REFUSED: {type(e).__name__}: {e}", file=sys.stderr)
        atime_report(pre)
        return 3
    res["controls"] = ctl
    res["ratios"] = {g: {c: {f"{a}/{b}": ratio(acc, g, c, a, b) for a, b in PAIRS} for c in CELLS}
                     for g in ("pz_lt_20", "pmu_lt_20")}
    res["gate"] = {c: {d: gate_ratio(acc, c, d) for d in GATE_DEFS} for c in CELLS}
    res["sums"] = {k: v for k, v in sorted(acc.d.items()) if k.startswith(("S|", "N|", "census"))}
    res["wall_s"] = round(time.time() - t0, 1)
    res["maxrss_kb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    tmp = out.with_name(out.name + ".partial")
    try:
        tmp.write_text(json.dumps(res, indent=1, sort_keys=True, allow_nan=False) + "\n")
        os.replace(tmp, out)
    except (OSError, ValueError) as e:                       # a NaN in a reading, or a write failure: no output
        print(f"REFUSED: output: {type(e).__name__}: {e}", file=sys.stderr)
        try:
            tmp.unlink(missing_ok=True)
        except OSError as e2:
            print(f"REFUSED: output: {tmp} could not be removed: {e2}", file=sys.stderr)
        return 3
    print(json.dumps({c: {k: v["pct"] for k, v in res["ratios"]["pz_lt_20"][c].items()} for c in CELLS}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
