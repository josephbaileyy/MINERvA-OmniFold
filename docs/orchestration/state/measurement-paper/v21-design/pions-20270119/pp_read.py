"""Pions and protons, step 1, program 2 of 3: read period 1B's simulated events, match them, check them. (RULE-STEP1 of tier3-design, sections 3 and 6.)

    python3 -I -B pp_read.py --lists LISTS.txt --manifests DIR --selset FILE --g0 DIR --events OUT.npz --out OUT.txt      (omnifold_py310: uproot, awkward)

LISTS.txt is pp_lists.py's output; its line "DEFINITION A|B" says what "a pion" is, and it is read before any detector branch. The event numbers, the match
and the shapes come from the second proton run's g0_produce.py (--g0), unchanged. No data are read. OUT.npz has a row per signal event in the
fine grid, detected or missed, and stays on scratch. Exit code: 0 done, 1 stopped, 2 usage.
"""
import importlib.util
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pp_lists as L  # noqa: E402

SELSET_SHA = "9a16331f1c02103e3b5de5e6c00139aa39393ee11eb34881bea0b9a890344e2f"
N_SELECTED = 483266                     # detected signal and background of 1B, as matched by both proton runs
N_PHASE_SPACE = 721082                  # 1B's true events in the phase space: the rows of s1_1B.npz
MAX_ANGLE = np.radians(20.0)            # the file also holds events outside the phase space of the result
BOX = ((0., 4.5), (1.5, 60.))           # p_T, p_parallel in GeV
MAX_WEIGHT, NEAR, NONE = 1e4, 0.01, -1.0
SIM5 = ("sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W")
TRUE5 = ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W")
STORED = ("MC_nproton", "MC_npip")
VECTORS = {"part_gen_E": "std::vector<double>", "part_gen_pdg": ("std::vector<int32_t>", "std::vector<int>")}
# sign: (branch, what is taken, set). "one": the number itself; "ones": how many entries are 1; "largest": the largest entry
SIGNS = {"improved_nmichel": ("improved_nmichel", "one", "pion"),
         "n_matched_michel": ("matched_michel_fitPass", "ones", "pion"),
         "n_fitted_michel": ("FittedMichel_michel_fitPass", "ones", "pion"),
         "pion_score": ("MasterAnaDev_pion_score1", "one", "pion"),
         "largest_pion_fit_score": ("MasterAnaDev_hadron_piFit_score1", "largest", "pion"),
         "n_blobs": ("n_nonvtx_iso_blobs", "one", "pion"),
         "blob_energy": ("nonvtx_iso_blobs_energy", "one", "pion"),
         "proton_score": ("MasterAnaDev_proton_score1", "one", "proton"),
         "largest_second_proton_score": ("MasterAnaDev_sec_protons_proton_scores1", "largest", "proton")}
FREE = "MasterAnaDev_hadron_piFit_score1"        # the survey names no length branch for it: any list is accepted, and its shape is written down


class Stop(Exception):
    """a control failed: nothing is read"""


def load_g0(folder):
    spec = importlib.util.spec_from_file_location("g0_produce", os.path.join(folder, "g0_produce.py"))
    g0 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g0)
    return g0


def definition(path):
    """"A" or "B" from a finished output of pp_lists.py"""
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    said = [line.split()[1:] for line in lines if line.startswith("DEFINITION")]
    if not lines or lines[0] != "== PP-LISTS v1" or lines[-1] != "== PP-LISTS-END rc=0" or said not in ([["A"]], [["B"]]):
        raise Stop("the first program didn't finish with one definition")
    return said[0][0]


# ---- shapes, from the files' own description

def shape(g0, branch):
    name = getattr(branch, "typename", "")
    return name if name.startswith("std::vector") else g0.shape_of(branch)


def compare(g0, emit, open_file, path, tree, want):
    """names of the branches with another shape than in want ({branch: shape or tuple of shapes}); an empty tree stops"""
    with open_file(path) as fh:
        t = fh[tree]
        if t.num_entries == 0:
            raise Stop("no event in %s" % os.path.basename(path))
        got = {b: shape(g0, t[b]) if b in t else "MISSING" for b in want}
    bad = [b for b, g in got.items() if g not in ((want[b],) if isinstance(want[b], str) else want[b])
           and not (want[b] == "list" and g.startswith(("var:", "fixed:")) and "*" not in g)]
    for b in bad:
        emit("S", os.path.basename(path), tree, b, "got=" + got[b])
    return bad, {b: got[b] for b in want if want[b] == "list"}


def wanted(g0):
    """{branch: shape} of the AnaTuples"""
    want = dict.fromkeys(g0.IDENTITY["mc"], "one")
    for branch, how, _ in SIGNS.values():
        if how == "one":
            want[branch] = "one"
        elif branch == FREE:
            want[branch] = "list"
        else:
            want[branch], want[branch + "_sz"] = "var:%s_sz" % branch, "one"
    return want


# ---- the true side

def in_phase_space(pt, pz):
    with np.errstate(invalid="ignore"):
        ok = (pt >= BOX[0][0]) & (pt <= BOX[0][1]) & (pz >= BOX[1][0]) & (pz <= BOX[1][1])
        angle = np.arctan2(pt, pz)
        if (np.abs(angle[ok] - MAX_ANGLE) < 1e-12).any():
            raise Stop("an event within 1e-12 of the angle's limit")
        return ok & (angle < MAX_ANGLE)


def answers(pdg, energy, size, letter):
    """{name: bool per event}: what is asked, the pions by charge, and the stored counts recalculated; energies in MeV"""
    n = size.size
    row = np.repeat(np.arange(n), size)
    k = L.kinds(pdg, energy)
    if not np.isfinite(energy[k["pion"] | (pdg == 2212) | (pdg == 22)]).all():
        raise Stop("an energy that is needed isn't finite")
    charged = k["pi+"] | k["pi-"]
    if (energy[charged] - L.M_PI <= 0).any():
        raise Stop("a charged pion at or below 139.57 MeV: the stored E_avail can't be moved exactly")
    count = lambda flag: np.bincount(row[flag], minlength=n)
    has = {name: count(flag) > 0 for name, flag in k.items()}
    pion = has["pion"] if letter == "A" else has["pion"] | has["meson"] | has["heavy"] | has["photon"]
    near = ((pdg == 2212) & (np.abs(energy - L.M_P - L.PROTON) < NEAR), charged & (energy - L.M_PI < NEAR))
    return {"pion": pion, "proton": has["proton"], "neutral_only": has["pi0"] & ~has["pi+"] & ~has["pi-"], "positive": has["pi+"],
            "negative_only": has["pi-"] & ~has["pi+"], "n_charged": count(charged), "n_proton": count(k["proton"]),
            "near_proton": count(near[0]) > 0, "near_pion": count(near[1]) > 0}


def truth(g0, emit, open_file, selset, runs, letter, n_phase_space):
    """1B's signal events in the fine grid, and the identity of all its detected ones, for the match"""
    import awkward as ak
    ident = g0.IDENTITY["mc"]
    with open_file(selset) as fh:
        t = fh["mc_signal_reco"]
        mine = np.isin(t["mc_run"].array(library="np"), sorted(runs))
        if not mine.any():
            raise Stop("no signal event of 1B")
        at = np.flatnonzero(mine)
        lo, hi = int(at[0]), int(at[-1]) + 1
        mine = mine[lo:hi]
        col = lambda b, lib="np": t[b].array(library=lib, entry_start=lo, entry_stop=hi)[mine]
        ev = {b: col(b) for b in ident + ("w_truth", "w_reco") + STORED + SIM5 + TRUE5}
        passed = col("sim_pass") != 0
        energy, pdg = col("part_gen_E", "ak"), col("part_gen_pdg", "ak")
    size = ak.to_numpy(ak.num(energy, axis=1))
    if (size != ak.to_numpy(ak.num(pdg, axis=1))).any():
        raise Stop("part_gen_E and part_gen_pdg have different lengths")
    detected = g0.ids([ev[b][passed] for b in ident])
    inside = in_phase_space(ev["MC"].astype(float), ev["MC_pz"].astype(float))
    emit("N", "signal=%d" % size.size, "detected=%d" % passed.sum(), "phase_space=%d" % inside.sum())
    if inside.sum() != n_phase_space:
        raise Stop("%d events in the phase space, not %d" % (inside.sum(), n_phase_space))
    a = answers(ak.to_numpy(ak.flatten(pdg)).astype(np.int64), ak.to_numpy(ak.flatten(energy)).astype(float), size, letter)
    # control 2: the lists give the stored counts, in every event that has a list
    has_list = inside & (size > 0)
    for name, mine_, near in (("MC_nproton", a["n_proton"], a["near_proton"]), ("MC_npip", a["n_charged"], a["near_pion"])):
        use = has_list & ~near
        wrong = int((mine_[use] != ev[name][use]).sum())
        emit("K", "2", name, "compared=%d" % use.sum(), "near_the_limit=%d" % (has_list & near).sum(), "differ=%d" % wrong)
        if wrong:
            raise Stop("control 2: %s differs in %d events" % (name, wrong))
        if (ev[name][use] == 0).all():
            raise Stop("control 2: %s is 0 everywhere" % name)
    ev["MC_eavail"] = ev["MC_eavail"].astype(float) - L.SHIFT * a["n_charged"]
    grid = inside & (L.fine_eavail([ev[b] for b in TRUE5]) >= 0)
    empty = grid & (size == 0)
    emit("N", "in_the_grid=%d" % grid.sum(), "empty=%d" % empty.sum())
    if empty.sum() > L.MAX_EMPTY * grid.sum():
        raise Stop("%d of %d events have an empty list" % (empty.sum(), grid.sum()))
    keep = grid & ~empty
    # an event counts as detected as in the project: measured values finite, p_T and p_parallel inside the grid; otherwise it is a missed one
    with np.errstate(invalid="ignore"):
        seen = passed & np.all([np.isfinite(ev[b]) for b in SIM5], axis=0) & (ev["sim"] >= BOX[0][0]) & (ev["sim"] <= BOX[0][1]) \
            & (ev["sim_pz"] >= BOX[1][0]) & (ev["sim_pz"] <= BOX[1][1])
    for name, use in (("w_truth", keep), ("w_reco", keep & seen)):
        w = ev[name][use]
        if not ((w >= 0) & (w < MAX_WEIGHT)).all():                # also false for an undefined one
            raise Stop("%s isn't a number from 0 to %g in an event that is used" % (name, MAX_WEIGHT))
    emit("N", "used=%d" % keep.sum(), "detected=%d" % (keep & seen).sum(), "detected_outside=%d" % (keep & passed & ~seen).sum())
    out = {b: ev[b][keep] for b in ident}
    out["w_truth"], out["w_reco"] = ev["w_truth"][keep].astype(float), np.where(seen, ev["w_reco"], 0.0)[keep].astype(float)
    out["true"] = np.stack([ev[b][keep] for b in TRUE5], axis=1).astype(np.float32)
    out["measured"] = np.stack([np.where(seen, ev[b], -9999.0)[keep] for b in SIM5], axis=1).astype(np.float32)
    out["detected"] = seen[keep]
    out.update({k: a[k][keep] for k in ("pion", "proton", "neutral_only", "positive", "negative_only")})
    for k in ("pion", "proton", "neutral_only", "positive", "negative_only"):
        emit("N", k, "events=%d" % out[k].sum(), "of=%d" % keep.sum())
    return out, detected, np.flatnonzero(keep[passed]), np.flatnonzero(passed[keep])


# ---- the detector's signs

def one_sign(values, how):
    """a number per event; undefined, negative or an empty list: NONE"""
    import awkward as ak
    if how == "ones":
        return ak.to_numpy(ak.sum(values == 1, axis=1)).astype(float)
    if how == "largest":
        entries = ak.values_astype(values, np.float64)
        values = ak.to_numpy(ak.fill_none(ak.max(ak.where(np.isfinite(entries), entries, NONE), axis=1), NONE))
    v = np.asarray(values, float)
    return np.where(np.isfinite(v) & (v >= 0), v, NONE)


def match(g0, emit, open_file, paths, key, n_expected):
    """{sign: value} in the order of key (all detected events of 1B, signal first)"""
    import awkward as ak
    ident = g0.IDENTITY["mc"]
    parts = {b: [] for b in ident + tuple(SIGNS)}
    for p in paths:
        with open_file(p) as fh:
            t = fh[g0.TREE]
            for b in ident:
                parts[b].append(t[b].array(library="np"))
            for name, (branch, how, _) in SIGNS.items():
                v = t[branch].array(library="np" if how == "one" else "ak")
                if how != "one" and branch != FREE:
                    if (ak.to_numpy(ak.num(v, axis=1)) != t[branch + "_sz"].array(library="np")).any():
                        raise Stop("%s: another length than its own count" % branch)
                parts[name].append(one_sign(v, how))
    col = {b: np.concatenate(v) for b, v in parts.items()}
    ana = g0.ids([col[b] for b in ident])
    order = np.argsort(ana, kind="stable")
    ana = ana[order]
    pos = np.minimum(np.searchsorted(ana, key), ana.size - 1)
    twice, twice_ana, none = key.size - np.unique(key).size, int((ana[1:] == ana[:-1]).sum()), int((ana[pos] != key).sum())
    emit("U", "selected=%d" % key.size, "twice=%d" % twice, "twice_in_the_anatuples=%d" % twice_ana, "unmatched=%d" % none)
    if key.size != n_expected or twice or twice_ana or none:
        raise Stop("control 1: %d events expected, none twice, none unmatched" % n_expected)
    return {name: col[name][order[pos]] for name in SIGNS}


def simulation(g0, emit, open_file, mdir, selset, letter, n_expected, n_phase_space):
    paths = g0.manifest_paths(mdir, g0.FILL_PLAYLIST, "mc")
    if len(set(paths)) != len(paths):
        raise Stop("a file stands twice in the list")
    scalars = g0.IDENTITY["mc"] + ("sim_pass", "w_truth", "w_reco") + STORED + SIM5 + TRUE5
    bad, _ = compare(g0, emit, open_file, selset, "mc_signal_reco", {**dict.fromkeys(scalars, "one"), **VECTORS})
    bad += compare(g0, emit, open_file, selset, "mc_background", dict.fromkeys(g0.IDENTITY["mc"], "one"))[0]
    lists = set()
    for p in paths:
        b, got = compare(g0, emit, open_file, p, g0.TREE, wanted(g0))
        bad += b
        lists |= set(got.items())
    emit("S", "files=%d" % (len(paths) + 1), "differ=%d" % len(bad), *["%s=%s" % x for x in sorted(lists)])
    if bad:
        raise Stop("another shape than expected (S lines)")
    found = [g0.RUN_IN_NAME.search(os.path.basename(p)) for p in paths]
    if not all(found):
        raise Stop("a file name without a run number")
    runs = {int(m.group(1)) for m in found}
    ev, detected, from_, to = truth(g0, emit, open_file, selset, runs, letter, n_phase_space)
    with open_file(selset) as fh:
        bkg = fh["mc_background"].arrays(list(g0.IDENTITY["mc"]), library="np")
    mine = np.isin(bkg["mc_run"], sorted(runs))
    emit("N", "background=%d" % mine.sum())
    signs = match(g0, emit, open_file, paths, np.concatenate([detected, g0.ids([bkg[b][mine] for b in g0.IDENTITY["mc"]])]), n_expected)
    left_out = []
    for name, v in signs.items():
        ev[name] = np.full(ev["detected"].size, NONE)
        ev[name][to] = v[from_]
        ev[name][~ev["detected"]] = NONE
        used = ev[name][ev["detected"]]
        same = bool((used == used[0]).all())
        emit("V", name, SIGNS[name][2], "none=%.4f" % (used == NONE).mean(), "smallest=%.6g" % used.min(), "largest=%.6g" % used.max(),
             "LEFT OUT: the same number everywhere" if same else "used")
        if same:
            left_out.append(name)
    for s in ("pion", "proton"):
        names = [n for n, x in SIGNS.items() if x[2] == s and n not in left_out]
        ev["signs_" + s] = np.array(names, dtype="U40")
        emit("V", "set", s, ",".join(names) or "EMPTY: no verdict for it")
    ev["definition"] = np.array(letter)
    return ev


def run(out, events, lists, mdir, selset, g0, open_file, n_expected=N_SELECTED, n_phase_space=N_PHASE_SPACE, selset_sha=SELSET_SHA):
    with open(out, "x", encoding="utf-8") as fh:
        def emit(*fields):
            fh.write("\t".join(str(f) for f in fields) + "\n")
            fh.flush()

        emit("== PP-READ v1")
        try:
            letter = definition(lists)
            emit("DEFINITION " + letter)
            got = g0.sha256_file(selset)
            emit("F", "selset", got)
            if got != selset_sha:
                raise Stop("control 1: the file of selected events has another sha256")
            ev = simulation(g0, emit, open_file, mdir, selset, letter, n_expected, n_phase_space)
            with open(events, "xb") as f:
                np.savez(f, **ev)
            emit("F", "events", g0.sha256_file(events), "bytes=%d" % os.path.getsize(events))
            rc = 0
        except Exception as exc:
            emit("# stopped: " + g0.one_line(exc))
            rc = 1
        emit("== PP-READ-END rc=%d" % rc)
    return rc


def main(argv):
    names = ["--events", "--g0", "--lists", "--manifests", "--out", "--selset"]
    args = dict(zip(argv[0::2], argv[1::2]))
    if len(argv) != 12 or sorted(args) != names:
        print("usage: pp_read.py " + " ".join(n + " X" for n in names), file=sys.stderr)
        return 2
    import uproot
    return run(args["--out"], args["--events"], args["--lists"], args["--manifests"], args["--selset"], load_g0(args["--g0"]), uproot.open)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
