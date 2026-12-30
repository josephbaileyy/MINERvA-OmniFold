"""Pions and protons, step 1, program 1 of 3: what the true particle lists hold, and which definition of "no pion" is used.
(RULE-STEP1 of tier3-design, section 2.)

    python3 -I -B pp_lists.py --folder DIR --sums s1_npz_sha256.txt --out OUT.txt [--processes N]        (numpy only)

DIR holds the twelve particle files s1_<period>.npz. No detector quantity is opened here. The last lines of OUT.txt are
"DEFINITION A" or "DEFINITION B", which programs 2 and 3 read, and the end line. Exit code: 0 done, 1 stopped, 2 usage.
"""
import hashlib
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

PERIODS = ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P")
N_ROWS = 32849103
FINE = ([0., .07, .15, .25, .33, .4, .47, .55, .7, .85, 1., 1.25, 1.5, 2.5, 4.5],
        [1.5, 2., 2.5, 3., 3.5, 4., 4.5, 5., 6., 7., 8., 9., 10., 15., 20., 40., 60.],
        [0., .1, .2, .4, .8, 1.5, 3., 100.], [0., .2, .4, .6, .8, 1.2, 2., 100.], [0., 1.1, 1.4, 1.8, 2.2, 3., 100.])
KEYS = ("fs_pdg", "fs_E", "fs_offsets", "n_rows", "g2_MC", "g2_MC_pz", "g2_MC_eavail", "g2_MC_q3", "g2_MC_W", "w_truth_raw", "pot_scale", "mc_intType")
M_P, M_PI = 938.272, 139.57             # MeV; the event loop's numbers for MC_nproton and MC_npip
SHIFT = 0.00457                         # GeV for each charged pion: 139.57 - 135 MeV
PROTON, PROTON_OTHER = 110., 100.       # MeV of kinetic energy: ours and bias-plan's
PHOTON = 10.                            # MeV: above it a photon counts like a meson
SHARE, FEW, KEEP, MAX_EMPTY = 0.05, 1000, 12, 1e-3
ROWS = ("events", "weight", "pion", "pi+", "pi-", "pi0", "proton", "no_pion_events", "no_pion", "meson", "heavy", "photon", "other", "photon_only",
        "qe", "2p2h", "absorbed", "rest", "pion_class_changed", "proton_class_changed")


class Stop(Exception):
    """a control failed: no definition is chosen"""


def kinds(pdg, energy):
    """{class: bool per particle}, by the digits of the PDG code: thousands, hundreds and tens hold the quarks"""
    a = np.abs(pdg)
    q = np.where(a < 10**9, a % 10000, 0)                     # nuclei and pseudo-particles are nothing here
    n1, n2, n3 = q // 1000, q // 100 % 10, q // 10 % 10
    charged, neutral = a == 211, pdg == 111
    return {"pi+": pdg == 211, "pi-": pdg == -211, "pi0": neutral, "pion": charged | neutral,
            "meson": (n1 == 0) & (n2 > 0) & (n3 > 0) & ~charged & ~neutral,
            "heavy": (n1 >= 3) & (n2 > 0) & (n3 > 0),         # a baryon whose heaviest quark is strange or heavier; antibaryons too
            "photon": (pdg == 22) & (energy > PHOTON),
            "proton": (pdg == 2212) & (energy - M_P > PROTON)}


def kept(pdg, energy, row, n):
    """bool per particle: among the KEEP of the event with the most energy, muon and neutrinos left out (bias-plan's lists)"""
    use = np.flatnonzero(~np.isin(np.abs(pdg), (12, 13, 14, 16)))
    order = use[np.lexsort((-energy[use].astype(np.float32), row[use]))]    # stable: equal energies stay in their order
    r = row[order]
    first = np.searchsorted(r, np.arange(n))
    out = np.zeros(pdg.size, bool)
    out[order[np.arange(r.size) - first[r] < KEEP]] = True
    return out


def fine_eavail(cols):
    """the E_avail bin of each event, -1 outside the fine grid; single precision against double edges, the last edge closed"""
    inside, k = True, None
    for i, (c, e) in enumerate(zip(cols, FINE)):
        c = np.asarray(c).astype(np.float32).astype(float)
        inside = inside & (c >= e[0]) & (c <= e[-1])          # nan is outside
        if i == 2:
            k = np.minimum(np.searchsorted(e, c, side="right") - 1, len(e) - 2)
    return np.where(inside, k, -1)


def one_file(z):
    """(table with ROWS x 7 sums, rows, rows in the grid, rows in the grid without a particle) of one period"""
    n = int(z["n_rows"])
    pdg, energy, off = z["fs_pdg"].astype(np.int64), z["fs_E"].astype(float), z["fs_offsets"].astype(np.int64)
    if off.size != n + 1 or off[0] != 0 or off[-1] != pdg.size or energy.size != pdg.size or (np.diff(off) < 0).any():
        raise Stop("the offsets don't fit the lists")
    cols = {k: np.asarray(z[k]) for k in KEYS[4:10]}
    kind = np.asarray(z["mc_intType"])
    if any(c.shape != (n,) for c in (*cols.values(), kind)):
        raise Stop("a column has another length")
    size = np.diff(off)
    row = np.repeat(np.arange(n), size)
    has = lambda flag: np.bincount(row[flag], minlength=n) > 0
    k = kinds(pdg, energy)
    if not np.isfinite(energy[k["pion"] | k["proton"] | (pdg == 22) | (pdg == 2212)]).all():
        raise Stop("an energy that is needed isn't finite")
    charged = k["pi+"] | k["pi-"]
    if (energy[charged] - M_PI <= 0).any():
        raise Stop("a charged pion at or below 139.57 MeV: the stored E_avail can't be moved exactly")
    ev = {name: has(flag) for name, flag in k.items()}
    eavail = cols["g2_MC_eavail"].astype(float) - SHIFT * np.bincount(row[charged], minlength=n)
    at = fine_eavail([cols["g2_MC"], cols["g2_MC_pz"], eavail, cols["g2_MC_q3"], cols["g2_MC_W"]])
    w = cols["w_truth_raw"].astype(float) * float(z["pot_scale"])
    empty, ok = size == 0, at >= 0
    n_empty = int((empty & ok).sum())
    ok = ok & ~empty                                          # an event with an empty list has no known answer: left out, counted
    if not np.isfinite(w[ok]).all():
        raise Stop("a weight isn't finite")
    top = kept(pdg, energy, row, n)
    ev["pion_class_changed"] = has(charged & top) != ev["pion"]
    ev["proton_class_changed"] = has((pdg == 2212) & (energy - M_P > PROTON_OTHER) & top) != ev["proton"]
    none = ~ev["pion"]
    ev["other"] = none & (ev["meson"] | ev["heavy"] | ev["photon"])
    ev["photon_only"] = none & ev["photon"] & ~ev["meson"] & ~ev["heavy"]
    ev["qe"], ev["2p2h"], ev["absorbed"] = none & (kind == 1), none & (kind == 8), none & np.isin(kind, (2, 3, 4))
    ev["rest"] = none & ~np.isin(kind, (1, 2, 3, 4, 8))
    for name in ("meson", "heavy", "photon"):
        ev[name] = none & ev[name]
    total = lambda flag, weight=None: np.bincount(at[ok & flag], None if weight is None else weight[ok & flag], 7).astype(float)
    every = np.ones(n, bool)
    table = {"events": total(every), "weight": total(every, w), "no_pion_events": total(none), "no_pion": total(none, w)}
    table.update({name: total(ev[name], w) for name in ROWS if name not in table})
    return np.stack([table[name] for name in ROWS]), n, int((at >= 0).sum()), n_empty


def choose(table):
    """("A" or "B", share of the events without a pion that hold something else in each bin, bins with too few events to decide)"""
    t = dict(zip(ROWS, table))
    if not (t["weight"] > 0).all():
        raise Stop("an E_avail bin without an event")
    few = t["no_pion_events"] < FEW
    if few.all():
        raise Stop("no bin has enough events without a pion")
    share = np.divide(t["other"], t["no_pion"], out=np.zeros(7), where=t["no_pion"] > 0)
    return ("B" if (share[~few] > SHARE).any() else "A"), share, few


def read_period(job):
    folder, period, want = job
    path = os.path.join(folder, "s1_%s.npz" % period)
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    if h.hexdigest() != want:
        raise Stop("s1_%s.npz has another sha256" % period)
    with np.load(path, allow_pickle=False) as z:
        missing = [k for k in KEYS if k not in z.files]
        if missing:
            raise Stop("s1_%s.npz lacks %s" % (period, missing[0]))
        return one_file({k: z[k] for k in KEYS})


def report(emit, results, n_rows):
    for p, (_, n, inside, empty) in zip(PERIODS, results):
        emit("N", p, "rows=%d" % n, "in_the_grid=%d" % inside, "empty=%d" % empty)
    rows, inside, empty = (sum(r[i] for r in results) for i in (1, 2, 3))
    if rows != n_rows:
        raise Stop("%d rows, not %d" % (rows, n_rows))
    if empty > MAX_EMPTY * inside:
        raise Stop("%d of %d events have an empty list" % (empty, inside))
    table = np.sum([r[0] for r in results], axis=0)
    t = dict(zip(ROWS, table))
    letter, share, few = choose(table)
    line = lambda name, values: emit("T", name, *("%.6g" % v for v in values))
    emit("T", "E_avail_bin", *("%g-%g" % (a, b) for a, b in zip(FINE[2], FINE[2][1:])))
    line("simulated_events", t["events"])
    line("share_of_the_cross_section", t["weight"] / t["weight"].sum())
    for name in ("pion", "pi+", "pi-", "pi0", "proton", "no_pion", "pion_class_changed", "proton_class_changed"):
        line("of_all:" + name, t[name] / t["weight"])
    line("simulated_events_without_a_pion", t["no_pion_events"])
    safe = np.where(t["no_pion"] > 0, t["no_pion"], np.nan)
    for name in ("qe", "2p2h", "absorbed", "rest", "meson", "heavy", "photon", "photon_only", "other"):
        line("of_no_pion:" + name, t[name] / safe)
    emit("T", "decides", *("no: too few" if f else "yes" for f in few))
    emit("T", "largest_share", "%.6g" % share[~few].max(), "limit", SHARE)
    emit("DEFINITION " + letter)


def run(out, folder, sums, processes=12, n_rows=N_ROWS):
    with open(sums, encoding="utf-8") as fh:
        want = {name: sha for sha, name in (line.split() for line in fh if line.strip())}
    with open(out, "x", encoding="utf-8") as fh:
        def emit(*fields):
            fh.write("\t".join(str(f) for f in fields) + "\n")
            fh.flush()

        emit("== PP-LISTS v1")
        try:
            jobs = [(folder, p, want["s1_%s.npz" % p]) for p in PERIODS]
            if processes == 1:
                results = [read_period(j) for j in jobs]
            else:
                with ProcessPoolExecutor(processes) as ex:
                    results = list(ex.map(read_period, jobs))
            report(emit, results, n_rows)
            rc = 0
        except Exception as exc:                              # also a missing file or period
            emit("# stopped: %s: %s" % (type(exc).__name__, " ".join(str(exc).split())))
            rc = 1
        emit("== PP-LISTS-END rc=%d" % rc)
    return rc


def main(argv):
    args = dict(zip(argv[0::2], argv[1::2]))
    if len(argv) % 2 or not {"--folder", "--sums", "--out"} <= set(args) <= {"--folder", "--sums", "--out", "--processes"}:
        print("usage: pp_lists.py --folder DIR --sums FILE --out FILE [--processes N]", file=sys.stderr)
        return 2
    return run(args["--out"], args["--folder"], args["--sums"], int(args.get("--processes", 12)))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
