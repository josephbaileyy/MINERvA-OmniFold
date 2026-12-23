#!/usr/bin/env python3
"""Do MINERvA's files treat data and simulation alike, for range muons (A), for q0 (B) and for the sums behind E_avail (C)?

    python -I -B range_q0_look.py          (no arguments: the files are fixed below; needs numpy and uproot 5)

Prints counts, medians and largest differences, never a single event. Writes nothing. Every file is opened once, read only, with O_NOATIME; if that is
refused, the file is not read. A missing or changed file, a missing column or any fault in one part is reported; the other parts go on.

A. For muons in momentum bins: the median of (MINOS momentum x |raw curvature q/p|). MINERvA's data-only scale of 1.036 on the momentum shows as data /
   simulation = 1.036. Curvature muons are the control. Also: the momentum used divided by the stored range (or curvature) momentum.
B. q0 (MasterAnaDev_recoil_E) as a function of the summed energy (MasterAnaDev_recoil_passivecorrected). The simulation's events are the table; each data event is
   compared with the table at its own sum. Control: half of the simulation compared with the other half.
C. E_avail is built from blob_recoil_E_tracker and _ecal minus the muon fuzz. Two sums are tested: blob_recoil_E from its five parts, and muon_fuzz_energy from
   the energies per plane. The coefficients are fitted in simulation and applied to data. Only readable if the sum holds in the simulation itself.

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
PBINS = np.array([1000., 1500., 2000., 2500., 3000., 4000., 5000., 7000., 10000., 20000., 60000.])     # MeV, MINOS momentum
FINE = np.linspace(0., 3., 6001)       # the product p x |q/p|
STEP, EVERY = 200000, 8                # of the large signal tree every 8th block is read
M = "MasterAnaDev_"
PARTS = ["blob_recoil_E_" + s for s in ("tracker", "ecal", "hcal", "od", "nucl")]
MUON = [M + s for s in ("minos_trk_p", "minos_trk_p_range", "minos_trk_p_curvature", "minos_trk_qp", "minos_used_range", "minos_used_curvature",
                        "minos_trk_is_ok")]
FUZZ = "muon_fuzz_per_plane_r80_energies"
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
        self.flags = np.zeros((2, 2), dtype=np.int64)
        self.rel = {c: np.zeros(4, dtype=np.int64) for c in self.h}
        self.lo = {c: np.inf for c in self.h}
        self.hi = {c: -np.inf for c in self.h}

    def add(self, p, prange, pcurv, qp, urange, ucurv):
        ok = np.isfinite(p) & (p > 0) & np.isfinite(qp) & (qp < 0)
        p, prange, pcurv, qp, ur, uc = (np.asarray(x)[ok] for x in (p, prange, pcurv, qp, urange, ucurv))
        ur, uc = ur == 1, uc == 1
        for i in (0, 1):
            for j in (0, 1):
                self.flags[i, j] += int(np.sum((ur == bool(i)) & (uc == bool(j))))
        for c, sel, ref in (("range", ~uc, prange), ("curvature", uc, pcurv)):
            b = np.searchsorted(PBINS, p[sel], side="right") - 1
            k = np.searchsorted(FINE, p[sel] * -qp[sel], side="right")
            use = (b >= 0) & (b < len(PBINS) - 1)
            np.add.at(self.h[c], (b[use], k[use]), 1)
            good = np.isfinite(ref[sel]) & (ref[sel] > 0)
            r = p[sel][good] / ref[sel][good]
            self.rel[c] += [len(r), int(np.sum(np.abs(r - 1) < 1e-6)), int(np.sum(np.abs(r - 1.036) < 2e-3)), int(np.sum(~good))]
            if len(r):
                self.lo[c], self.hi[c] = min(self.lo[c], r.min()), max(self.hi[c], r.max())

    def median(self, c, b):
        """(n, median, its statistical error) of one bin; the error is 1.2533 x half the central 68% / sqrt(n)."""
        n = self.h[c][b].sum()
        if n < 200:
            return n, np.nan, np.nan
        cum = np.cumsum(self.h[c][b]) / n
        edge = np.append(FINE, FINE[-1])
        q = [np.interp(x, cum, edge) for x in (0.15865, 0.5, 0.84135)]
        return n, q[1], 1.2533 * (q[2] - q[0]) / 2 / np.sqrt(n)


def show_muons(title, data, sim):
    print("== A %s" % title)
    for name, m in (("data", data), ("simulation", sim)):
        print("%s: used_range,used_curvature = 0,0 %d | 0,1 %d | 1,0 %d | 1,1 %d" % ((name,) + tuple(m.flags.ravel())))
        for c in ("range", "curvature"):
            n, one, scale, bad = m.rel[c]
            print("  %-9s momentum used / stored %s momentum: rows %d, equal %d, 1.036 +- 0.002 %d, smallest %.6f, largest %.6f; no stored value %d"
                  % (c, c, n, one, scale, m.lo[c], m.hi[c], bad))
    for c in ("range", "curvature"):
        num = den = 0.
        for b in range(len(PBINS) - 1):
            nd, md, ed = data.median(c, b)
            ns, ms, es = sim.median(c, b)
            if not (np.isfinite(md) and np.isfinite(ms) and ed > 0 and es > 0):
                continue
            r = md / ms
            e = r * np.hypot(ed / md, es / ms)
            num, den = num + r / e ** 2, den + 1 / e ** 2
            print("  %-9s %5.1f-%4.1f GeV: data %.4f (n %d), simulation %.4f (n %d), ratio %.4f +- %.4f"
                  % (c, PBINS[b] / 1000, PBINS[b + 1] / 1000, md, nd, ms, ns, r, e))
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
    for c in MUON + PARTS + ["blob_recoil_E", "muon_fuzz_energy", M + "recoil_E", M + "recoil_passivecorrected", "recoil_E_nopolyline",
                             "recoil_E_polylinecorrected", FUZZ]:
        if c in have:
            a[c] = t[c].array(library="np")
        else:
            print("no column %s" % c)
    if FUZZ in a:
        a["fuzz_sum"] = np.array([float(np.sum(x)) for x in a.pop(FUZZ)])
    print("rows %d" % t.num_entries)
    q.done()
    return a


def table(x, y, xs, ys):
    """Relative difference of y from the table (xs, ys) at x, where the table has neighbours within 0.5% of each other. Returns (differences, left out)."""
    good = np.isfinite(xs) & np.isfinite(ys) & (xs > 10) & (ys > 0)
    xs, first = np.unique(xs[good], return_index=True)
    ys = ys[good][first]
    ok = np.isfinite(x) & np.isfinite(y) & (x > 10)
    x, y = x[ok], y[ok]
    i = np.searchsorted(xs, x)
    inside = (i > 0) & (i < len(xs))
    i = np.clip(i, 1, len(xs) - 1)
    inside &= (xs[i] - xs[i - 1]) < 0.005 * x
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


def part_b(data, sim):
    x, y = M + "recoil_passivecorrected", M + "recoil_E"
    show_table("control, simulation against itself", *table(sim[x][::2], sim[y][::2], sim[x][1::2], sim[y][1::2]))
    show_table("RESULT B data against simulation", *table(data[x], data[y], sim[x], sim[y]))


def part_pair(data, sim):
    u, v = "recoil_E_nopolyline", "recoil_E_polylinecorrected"
    show_table("the file's own pair, data against simulation", *table(data[u], data[v], sim[u], sim[v]))


def part_two(old, new):
    x, y = M + "recoil_passivecorrected", M + "recoil_E"
    show_table("simulation 1B against simulation 1A", *table(new[x], new[y], old[x], old[y]))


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
        part("B own pair " + pl, part_pair, data, sim)
        print("== C playlist %s: the sums behind E_avail (coefficients from simulation)" % pl)
        part("C blob_recoil_E " + pl, show_sum, "blob_recoil_E", PARTS, "blob_recoil_E", data, sim)
        part("C muon_fuzz_energy " + pl, show_sum, "muon_fuzz_energy", ["fuzz_sum"], "muon_fuzz_energy", data, sim)
    if len(sims) == 2:
        print("== B the two processings")
        part("B 1A against 1B", part_two, sims["1A"], sims["1B"])
    print("MISSING PARTS %d%s" % (len(missing), "".join(" | " + x for x in missing)))
    return 4 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
