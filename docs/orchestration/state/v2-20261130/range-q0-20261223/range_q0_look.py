#!/usr/bin/env python3
"""Do MINERvA's files treat data and simulation alike, for range muons (A), for q0 (B) and for the sum behind E_avail (C)? Second look.

    python -I -B range_q0_look.py          (no arguments: the files are fixed below; needs numpy and uproot 5)

Prints counts, medians and largest differences, never a single event. Writes nothing. Every file is opened once, read only, with O_NOATIME; if that is
refused, the file is not read. A missing or changed file, a missing column or any fault in one part is reported; the other parts go on.

A. For muons in momentum bins: the median of (MINOS momentum in GeV x |raw curvature q/p| in 1/GeV). MINERvA's data-only scale of 1.036 on the momentum shows
   as data / simulation = 1.036. Curvature muons are the control. The share of muons inside the histogram is printed. Also: the momentum used divided by the
   stored range (or curvature) momentum, as medians in the same bins.
B. q0 (MasterAnaDev_recoil_E) as a function of the summed energy (MasterAnaDev_recoil_passivecorrected). Selected events only, with the cuts of
   measurement-paper/phase1/mp1/s0_inspect_q0_g2.py:119-127. The simulation's events are the table; each data event is compared with the table at its own sum.
   Control: each tenth of the simulation compared with the other nine.
C. E_avail is built from blob_recoil_E_tracker and _ecal minus the muon fuzz. Tested: blob_recoil_E as the sum of its five parts. The coefficients are fitted
   in simulation and applied to data. Only readable if the sum holds in the simulation itself. (The fuzz has no such sum in the files.)

Not shown by any of this: whether the energies themselves are calibrated alike in data and simulation.
Exit 0: every part was done. 4: at least one part is missing.
"""
import os
import stat
import sys

import numpy as np
import uproot

BASE = "/pscratch/sd/j/josephrb/minerva/minerva_large_files/"
NOV = "/pscratch/sd/j/josephrb/ibuchi-evloop-20261123/out/runEventLoopOmniFold_MEFHC.root"
NOV_ROWS = {"data": 4119797, "mc_background": 658227, "mc_signal_reco": 32849103}
TUPLES = {     # playlist: (data file, bytes, simulation file, bytes)
    "1A": ("Data/Playlist1A/MasterAnaDev_data_AnaTuple_run00006038_Playlist.root", 436527195,
           "MC/StandardMC/Playlist1A/MasterAnaDev_mc_AnaTuple_run00110000_Playlist.root", 17318473069),
    "1B": ("Data/Playlist1B/MasterAnaDev_data_AnaTuple_run00010068_Playlist.root", 557773879,
           "MC/StandardMC/Playlist1B/MasterAnaDev_mc_AnaTuple_run00111000_Playlist.root", 21456672032),
}
PBINS = np.array([0., 500., 1000., 1500., 2000., 2500., 3000., 4000., 5000., 7000., 10000., 20000., 60000., np.inf])     # MeV, MINOS momentum
FINE = np.linspace(0., 3., 6001)       # the product p x |q/p|, without unit
REL = np.linspace(1., 1.5, 5001)       # momentum used / stored momentum
GEV = 1000.                            # MINERvA stores q/p in 1/GeV and the curvature momentum in GeV, the other momenta in MeV
STEP, EVERY = 200000, 8                # of the large signal tree every 8th block is read
M = "MasterAnaDev_"
PARTS = ["blob_recoil_E_" + s for s in ("tracker", "ecal", "hcal", "od", "nucl")]
MUON = [M + s for s in ("minos_trk_p", "minos_trk_p_range", "minos_trk_p_curvature", "minos_trk_qp", "minos_used_range", "minos_used_curvature",
                        "minos_trk_is_ok")]
CUTS = ["vtx", M + "muon_theta", "isMinosMatchTrack", "phys_n_dead_discr_pair_upstream_prim_track_proj"]
missing = []


def part(name, work, *args):
    """work(*args); a fault ends this part only."""
    try:
        return work(*args)
    except Exception as e:
        missing.append(name)
        print("MISSING %s: %s %s" % (name, type(e).__name__, " ".join(str(e).split())[:160]))
        return None


class Quiet:
    """One file, opened with O_NOATIME; uproot reads through it."""

    def __init__(self, path, size=None):
        self.path, self.f = path, None
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW)
        except OSError as e:
            missing.append(path)
            print("MISSING %s: %s" % (path, e.strerror))
            return
        self.a = os.fstat(fd)
        print("FILE %s bytes %d mtime %d" % (path, self.a.st_size, int(self.a.st_mtime)))
        if not stat.S_ISREG(self.a.st_mode) or (size is not None and self.a.st_size != size):
            os.close(fd)
            missing.append(path)
            print("MISSING %s: not the recorded file (%s bytes expected)" % (path, size))
            return
        self.f = os.fdopen(fd, "rb")

    def done(self):
        b = os.fstat(self.f.fileno())
        moved = [k for k in ("st_atime_ns", "st_mtime_ns", "st_ctime_ns", "st_size") if getattr(self.a, k) != getattr(b, k)]
        print("times and size during the read: " + ("CHANGED " + " ".join(moved) if moved else "unchanged"))


class Muons:
    """Histograms of p x |q/p| by class and momentum bin, and how the momentum used relates to the two stored ones."""

    def __init__(self):
        self.h = {c: np.zeros((len(PBINS) - 1, len(FINE) + 1)) for c in ("range", "curvature")}
        self.r = {c: np.zeros((len(PBINS) - 1, len(REL) + 1)) for c in self.h}
        self.n = {c: 0 for c in self.h}
        self.lo = {c: np.inf for c in self.h}
        self.flags = np.zeros((2, 2), dtype=np.int64)

    def add(self, p, prange, pcurv, qp, urange, ucurv):
        ok = np.isfinite(p) & (p > 0) & np.isfinite(qp) & (qp < 0)
        p, prange, pcurv, qp, ur, uc = (np.asarray(x)[ok] for x in (p, prange, pcurv, qp, urange, ucurv))
        ur, uc = ur == 1, uc == 1
        for i in (0, 1):
            for j in (0, 1):
                self.flags[i, j] += int(np.sum((ur == bool(i)) & (uc == bool(j))))
        for c, sel, ref in (("range", ~uc, prange), ("curvature", uc, pcurv * GEV)):
            b = np.searchsorted(PBINS, p[sel], side="right") - 1
            k = np.searchsorted(FINE, p[sel] / GEV * -qp[sel], side="right")
            np.add.at(self.h[c], (b, k), 1)
            self.n[c] += len(b)
            good = np.isfinite(ref[sel]) & (ref[sel] > 0)
            r = p[sel][good] / ref[sel][good]
            np.add.at(self.r[c], (b[good], np.searchsorted(REL, r, side="right")), 1)
            if len(r):
                self.lo[c] = min(self.lo[c], r.min())

    def inside(self, c):
        """The share of this class's muons inside the histogram."""
        return self.h[c][:, 1:-1].sum() / self.n[c] if self.n[c] else 0.

    def median(self, c, b, which="h"):
        """(n, median, its statistical error) of one bin; the error is 1.2533 x half the central 68% / sqrt(n)."""
        h, grid = (self.h, FINE) if which == "h" else (self.r, REL)
        n = h[c][b].sum()
        if n < 200:
            return n, np.nan, np.nan
        cum = np.cumsum(h[c][b]) / n
        edge = np.append(grid, grid[-1])
        q = [np.interp(x, cum, edge) for x in (0.15865, 0.5, 0.84135)]
        return n, q[1], 1.2533 * (q[2] - q[0]) / 2 / np.sqrt(n)


def show_muons(title, data, sim):
    print("== A %s" % title)
    for name, m in (("data", data), ("simulation", sim)):
        print("%s: used_range,used_curvature = 0,0 %d | 0,1 %d | 1,0 %d | 1,1 %d" % ((name,) + tuple(m.flags.ravel())))
        for c in ("range", "curvature"):
            print("  %-9s muons %d, inside the histogram %.2f%%; smallest momentum used / stored %s momentum %.6f" % (c, m.n[c], 100 * m.inside(c), c, m.lo[c]))
    for c in ("range", "curvature"):
        if min(data.inside(c), sim.inside(c)) < 0.95:
            print("RESULT A %s %s: NOT READ, under 95%% of the muons are inside the histogram" % (title, c))
            continue
        num = den = 0.
        for b in range(len(PBINS) - 1):
            nd, md, ed = data.median(c, b)
            ns, ms, es = sim.median(c, b)
            if not (np.isfinite(md) and np.isfinite(ms) and ed > 0 and es > 0):
                continue
            r = md / ms
            e = r * np.hypot(ed / md, es / ms)
            num, den = num + r / e ** 2, den + 1 / e ** 2
            print("  %-9s %5.1f-%4.1f GeV: data %.4f (n %d), simulation %.4f (n %d), ratio %.4f +- %.4f | used / stored: data %.4f, simulation %.4f"
                  % (c, PBINS[b] / 1000, PBINS[b + 1] / 1000, md, nd, ms, ns, r, e, data.median(c, b, "r")[1], sim.median(c, b, "r")[1]))
        print("RESULT A %s %s: %s" % (title, c, "ratio %.4f +- %.4f" % (num / den, den ** -0.5) if den else "too few muons"))


def november():
    q = Quiet(NOV)
    if q.f is None:
        return
    f = uproot.open(q.f)
    names = ["mu_trk_p", "mu_trk_p_range", "mu_trk_p_curv", "mu_trk_qp", "mu_used_range", "mu_used_curv"]
    m = {"data": Muons(), "sim": Muons()}
    for tree, n in NOV_ROWS.items():
        t = f[tree]
        if t.num_entries != n:
            print("MISSING November's file: %s has %d rows, %d expected" % (tree, t.num_entries, n))
            missing.append(NOV)
            return
        for i, start in enumerate(range(0, n, STEP)):
            if tree != "mc_signal_reco" or i % EVERY == 0:
                a = t.arrays(names, entry_start=start, entry_stop=min(n, start + STEP), library="np")
                m["data" if tree == "data" else "sim"].add(*(a[k] for k in names))
    show_muons("November's file, all playlists", m["data"], m["sim"])
    q.done()


def tuples(path, size):
    """The columns of one MasterAnaDev file, or None."""
    q = Quiet(BASE + path, size)
    if q.f is None:
        return None
    t = uproot.open(q.f)["MasterAnaDev"]
    a, have = {}, set(t.keys())
    for c in MUON + PARTS + CUTS + ["blob_recoil_E", M + "recoil_E", M + "recoil_passivecorrected"]:
        if c in have:
            a[c] = t[c].array(library="np")
        else:
            print("no column %s" % c)
    print("rows %d" % t.num_entries)
    q.done()
    return a


def table(x, y, xs, ys):
    """Relative difference of y from the table (xs, ys) at x, where the table has neighbours within 2% of each other. Returns (differences, left out)."""
    good = np.isfinite(xs) & np.isfinite(ys) & (xs > 10) & (ys > 0)
    xs, first = np.unique(xs[good], return_index=True)
    ys = ys[good][first]
    ok = np.isfinite(x) & np.isfinite(y) & (x > 10)
    x, y = x[ok], y[ok]
    i = np.searchsorted(xs, x)
    inside = (i > 0) & (i < len(xs))
    i = np.clip(i, 1, len(xs) - 1)
    inside &= (xs[i] - xs[i - 1]) < 0.02 * x
    want = np.interp(x, xs, ys)
    return (y / want - 1)[inside], x[inside], int(np.sum(~inside))


def show_table(title, d, x, left):
    if not len(d):
        print("  %s: nothing to compare (left out %d)" % (title, left))
        return
    a = np.abs(d)
    print("  %s: compared %d, left out %d (%.2f%%); |difference| median %.2e, 99%% %.2e, largest %.2e; above 0.1%%: %d" %
          (title, len(d), left, 100. * left / (len(d) + left), np.median(a), np.quantile(a, 0.99), a.max(), np.sum(a > 1e-3)))
    for lo, hi in ((10, 500), (500, 2000), (2000, 10000), (10000, np.inf)):
        s = (x >= lo) & (x < hi)
        if s.any():
            print("     sum %6.0f-%6.0f MeV: n %d, median %+.2e, largest %.2e, above 0.1%% %d" % (lo, hi, s.sum(), np.median(d[s]), a[s].max(), np.sum(a[s] > 1e-3)))


def show_sum(title, columns, total, data, sim):
    def get(a):
        x = np.column_stack([a[c].astype(float) for c in columns])
        y = a[total].astype(float)
        ok = np.isfinite(x).all(axis=1) & np.isfinite(y) & (np.abs(x) < 1e6).all(axis=1) & (y > 10) & (y < 1e6)
        return x[ok], y[ok]
    (xs, ys), (xd, yd) = get(sim), get(data)
    if len(ys) < 100 or len(yd) < 100:
        print("  %s: too few rows" % title)
        return
    co = np.linalg.lstsq(xs, ys, rcond=None)[0]
    print("  %s = %s" % (title, " + ".join("%.6f %s" % (k, c) for k, c in zip(co, columns))))
    for name, x, y in (("simulation", xs, ys), ("data", xd, yd)):
        r = np.abs(x @ co / y - 1)
        print("     %-10s n %d, |difference| median %.2e, 99%% %.2e, above 0.1%% %d" % (name, len(y), np.median(r), np.quantile(r, 0.99), np.sum(r > 1e-3)))


def part_a(pl, data, sim):
    m = []
    for a in (data, sim):
        ok = a[M + "minos_trk_is_ok"] == 1
        m.append(Muons())
        m[-1].add(*(a[k][ok] for k in MUON[:6]))
    show_muons("playlist %s, one file each" % pl, *m)


def selected(a):
    """measurement-paper/phase1/mp1/s0_inspect_q0_g2.py:119-127, sha256 73d8bbb097fec618924e8d48e986e4c2550cb4617c511a1b6ef378a2c58d5451, the same cuts."""
    vtx = np.stack(a["vtx"]).astype(float)
    x, y, z = vtx[:, 0], vtx[:, 1], vtx[:, 2]
    apo = 850.0
    in_hex = (np.abs(y) < -1.0 / np.sqrt(3.0) * np.abs(x) + 2.0 * apo / np.sqrt(3.0)) & (np.abs(x) < apo)
    return ((z >= 5980) & (z <= 8422) & in_hex
            & (a["MasterAnaDev_muon_theta"] < 20.0 * np.pi / 180.0)
            & (a["isMinosMatchTrack"] == 1) & (a["MasterAnaDev_minos_trk_is_ok"] == 1)
            & (a["phys_n_dead_discr_pair_upstream_prim_track_proj"] < 1)
            & (a["MasterAnaDev_minos_trk_qp"] < 0))


def pairs(a):
    s = selected(a)
    return a[M + "recoil_passivecorrected"][s], a[M + "recoil_E"][s]


def part_b(data, sim):
    (xd, yd), (xs, ys) = pairs(data), pairs(sim)
    print("  selected: data %d of %d, simulation %d of %d" % (len(xd), len(data["vtx"]), len(xs), len(sim["vtx"])))
    k = np.arange(len(xs)) % 10
    folds = [table(xs[k == i], ys[k == i], xs[k != i], ys[k != i]) for i in range(10)]
    show_table("control, simulation against itself", np.concatenate([f[0] for f in folds]), np.concatenate([f[1] for f in folds]), sum(f[2] for f in folds))
    show_table("RESULT B data against simulation", *table(xd, yd, xs, ys))


def part_two(old, new):
    show_table("simulation 1B against simulation 1A", *table(*(pairs(new) + pairs(old))))


def main():
    print("numpy %s uproot %s" % (np.__version__, uproot.__version__))
    part("A November", november)
    sims = {}
    for pl, (dfile, dsize, sfile, ssize) in TUPLES.items():
        data, sim = part("data file " + pl, tuples, dfile, dsize), part("simulation file " + pl, tuples, sfile, ssize)
        if sim is not None:
            sims[pl] = sim
        if data is None or sim is None:
            print("== playlist %s left out" % pl)
            continue
        part("A " + pl, part_a, pl, data, sim)
        print("== B playlist %s: q0 against the summed energy" % pl)
        part("B " + pl, part_b, data, sim)
        print("== C playlist %s: the sum behind E_avail (coefficients from simulation)" % pl)
        part("C blob_recoil_E " + pl, show_sum, "blob_recoil_E", PARTS, "blob_recoil_E", data, sim)
    if len(sims) == 2:
        print("== B the two processings")
        part("B 1A against 1B", part_two, sims["1A"], sims["1B"])
    print("MISSING PARTS %d%s" % (len(missing), "".join(" | " + x for x in missing)))
    return 4 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
