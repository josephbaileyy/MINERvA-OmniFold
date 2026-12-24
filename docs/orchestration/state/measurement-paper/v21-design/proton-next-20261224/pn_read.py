"""The small proton run, program 1: read, match and check. It writes a text file with checks and counts, and one file with a row per event
for program 2, which stays on scratch (INPUTS.md of tier3-design, 4c4fe068; RULE.md, sections 2, 3 and 7).

    python3 -I -B pn_read.py --manifests DIR --selset FILE --g0 DIR --events OUT.npz --out OUT.txt       (omnifold_py310: uproot, no LightGBM)

It uses the second run's functions unchanged (g0_produce.py in --g0): the event numbers, the match, the data match by vertex, the B, V and C lines.
Order: file sums; shapes of everything read; the simulation; the data. A stop in the simulation part ends the run. A stop in the data part
leaves the simulation part valid. Exit code: 0 both parts, 3 only the simulation, 1 the simulation stopped, 2 usage.
"""
import datetime
import importlib.util
import os
import sys
import tempfile
import time

import numpy as np

SELSET_SHA = "9a16331f1c02103e3b5de5e6c00139aa39393ee11eb34881bea0b9a890344e2f"
N_SELECTED = 483266          # signal and background of 1B, as matched by the second run (U line, job 63793865)
MAX_EMPTY = 1e-3             # of the selected signal events
KEEP = 12                    # true particles, by energy: nd-unfolding/pet/dump_pointcloud_inputs.py, _pad_tokens
LEAD, LEAD_PION, LEAD_PDG = "MasterAnaDev_proton_score1", "MasterAnaDev_pion_score1", "proton_prong_PDG"
SEC, SEC_PION, SEC_PDG = "MasterAnaDev_sec_protons_proton_scores1", "MasterAnaDev_sec_protons_pion_scores1", "sec_protons_prong_PDG"
PDGS = (LEAD_PDG, SEC_PDG)
SIM5 = ("sim", "sim_pz", "sim_eavail", "sim_q3", "sim_W")
TRUE5 = ("MC", "MC_pz", "MC_eavail", "MC_q3", "MC_W")
VECTORS = {"part_gen_E": "vector:double", "part_gen_pdg": "vector:int"}
VECTOR_TYPES = {"std::vector<double>": "vector:double", "std::vector<int32_t>": "vector:int", "std::vector<int>": "vector:int"}


class Stop(Exception):
    """a check of the rule failed"""


def load_g0(folder):
    spec = importlib.util.spec_from_file_location("g0_produce", os.path.join(folder, "g0_produce.py"))
    g0 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g0)
    # the data part: the second run's branches and the two new scores
    g0.SCALARS += (LEAD_PION,)
    g0.ARRAYS += (SEC_PION,)
    return g0


def shape(g0, branch):
    return VECTOR_TYPES.get(getattr(branch, "typename", None)) or g0.shape_of(branch)


def compare(g0, emit, open_file, path, tree, want):
    """{branch: found} of the branches with another shape than expected; None if the tree has no event"""
    with open_file(path) as fh:
        t = fh[tree]
        if t.num_entries == 0:
            return None
        got = {b: shape(g0, t[b]) if b in t else "MISSING" for b in want}
    bad = {b: g for b, g in got.items() if g != want[b]}
    for b, g in bad.items():
        emit("S", os.path.basename(path), tree, b, "want=" + want[b], "got=" + g)
    return bad


def stored_protons(energy, pdg):
    """protons among the KEEP true particles with the most energy: single precision before a stable sort, as in the builder"""
    import awkward as ak
    order = ak.argsort(-ak.values_astype(energy, np.float32), axis=1, stable=True)[:, :KEEP]
    return ak.to_numpy(ak.sum(pdg[order] == 2212, axis=1)).astype(np.int32)


def varies(name, v):
    if v.size == 0 or np.all(v == v[0]):
        raise Stop("%s is the same number everywhere" % name)


def runs_of(g0, paths):
    found = [g0.RUN_IN_NAME.search(os.path.basename(p)) for p in paths]
    if not all(found):
        raise Stop("a file name without a run number")
    return {int(m.group(1)) for m in found}


def truth(g0, emit, open_file, selset, runs):
    """1B's rows of mc_signal_reco, passed and missed; the particle lists are read for these rows only"""
    import awkward as ak
    with open_file(selset) as fh:
        t = fh["mc_signal_reco"]
        mine = np.isin(t["mc_run"].array(library="np"), sorted(runs))
        if not mine.any():
            raise Stop("no row of 1B")
        at = np.flatnonzero(mine)
        lo, hi = int(at[0]), int(at[-1]) + 1
        mine = mine[lo:hi]

        def col(b, lib="np"):
            return t[b].array(library=lib, entry_start=lo, entry_stop=hi)[mine]

        ev = {b: col(b) for b in g0.IDENTITY["mc"] + ("w_truth", "w_reco", "MC_nproton") + SIM5 + TRUE5}
        ev["sim_pass"] = col("sim_pass") != 0
        energy, pdg = col("part_gen_E", "ak"), col("part_gen_pdg", "ak")
    n = ak.to_numpy(ak.num(energy, axis=1))
    if (n != ak.to_numpy(ak.num(pdg, axis=1))).any():
        raise Stop("part_gen_E and part_gen_pdg have different lengths")
    ev["stored_protons"] = stored_protons(energy, pdg)
    ok = ev["sim_pass"]
    emit("N", "rows=%d" % n.size, "read=%d" % (hi - lo), "passed=%d" % ok.sum(), "missed=%d" % (~ok).sum(),
         "empty_passed=%d" % (n[ok] == 0).sum(), "empty_missed=%d" % (n[~ok] == 0).sum(), "longer_than_%d=%d" % (KEEP, (n > KEEP).sum()))
    ev["no_particle"] = n == 0
    varies("MC_nproton", ev["MC_nproton"])
    varies("the stored protons", ev["stored_protons"])
    if not ok.any() or (n[ok] == 0).mean() >= MAX_EMPTY:
        raise Stop("%d of %d selected signal events have no stored particle" % ((n[ok] == 0).sum(), ok.sum()))
    if not np.isfinite(ev["w_reco"][ok]).all():
        raise Stop("w_reco is not finite in a selected event")
    if not np.isfinite(ev["w_truth"]).all():
        raise Stop("w_truth is not finite")
    # The event loop writes NaN where W squared is negative or q3 has no value. Such an event stays: it is in no bin (rule, section 9).
    for b in TRUE5:
        bad = ~np.isfinite(ev[b])
        emit("N", "undefined", b, "passed=%d" % (bad & ok).sum(), "missed=%d" % (bad & ~ok).sum())
    for b in SIM5:
        emit("N", "undefined", b, "passed=%d" % (~np.isfinite(ev[b][ok])).sum())
    return ev


def candidates(g0, emit, open_file, paths, key, n_expected, with_pdg):
    """the candidates of the selected events, in the order of key (signal first, then background)"""
    import awkward as ak
    ident, lists = g0.IDENTITY["mc"], (SEC, SEC_PION) + ((SEC_PDG,) if with_pdg else ())
    ones = (LEAD, LEAD_PION) + ((LEAD_PDG,) if with_pdg else ())
    names = ident + ones + lists + tuple(b + "_sz" for b in lists)
    parts = {b: [] for b in names}
    for p in paths:
        with open_file(p) as fh:
            t = fh[g0.TREE]
            for b in names:
                parts[b].append(t[b].array(library="ak"))
    col = {b: ak.concatenate(v) for b, v in parts.items()}
    ana = g0.ids([ak.to_numpy(col[b]) for b in ident])
    order = np.argsort(ana, kind="stable")
    ana = ana[order]
    pos = np.minimum(np.searchsorted(ana, key), ana.size - 1)
    n_dup, n_dup_ana, n_un = key.size - np.unique(key).size, int((ana[1:] == ana[:-1]).sum()), int((ana[pos] != key).sum())
    emit("U", "mc", "n_sel=%d" % key.size, "n_dup_sel=%d" % n_dup, "n_dup_anatuple=%d" % n_dup_ana, "n_unmatched=%d" % n_un)
    if key.size != n_expected or n_dup or n_dup_ana or n_un:
        raise Stop("the match differs from the second run: %d expected, no repeat, none unmatched" % n_expected)
    row = order[pos]
    col = {b: v[row] for b, v in col.items() if b not in ident}
    size = ak.to_numpy(ak.num(col[SEC], axis=1))
    for b in lists:
        if (ak.to_numpy(ak.num(col[b], axis=1)) != size).any() or (ak.to_numpy(col[b + "_sz"]) != size).any():
            if b == SEC_PDG:                           # the rule's control 8: only the table that needs it is left out
                emit("S", "mc", "the PDG list has another length: left out")
                with_pdg, ones, lists = False, ones[:2], lists[:2]
                break
            raise Stop("the lists of secondary candidates have different lengths (%s)" % b)
    out = {b: ak.to_numpy(col[b]) for b in ones}
    out.update({b: ak.to_numpy(ak.flatten(col[b], axis=1)) for b in lists})
    for b in (LEAD, LEAD_PION, SEC, SEC_PION):
        good = np.isfinite(out[b])                     # an undefined score is above nothing, so its candidate doesn't count
        emit("N", "undefined", b, "values=%d" % (~good).sum(), "of=%d" % good.size)
        varies(b, out[b][good])
    emit("C", "mc", "sz_hist=" + g0.sz_hist(size), "pdg=%s" % ("yes" if with_pdg else "no"))
    return out, size


def simulation(g0, emit, open_file, mdir, selset, n_expected):
    paths = g0.manifest_paths(mdir, g0.FILL_PLAYLIST, "mc")
    want = dict.fromkeys(g0.IDENTITY["mc"] + (LEAD, LEAD_PION, LEAD_PDG) + tuple(b + "_sz" for b in (SEC, SEC_PION, SEC_PDG)), "one")
    want.update({b: "var:%s_sz" % b for b in (SEC, SEC_PION, SEC_PDG)})
    sel_want = dict.fromkeys(g0.IDENTITY["mc"] + ("sim_pass", "w_truth", "w_reco", "MC_nproton") + SIM5 + TRUE5, "one")
    bad = set(compare(g0, emit, open_file, selset, "mc_signal_reco", dict(sel_want, **VECTORS)) or ())
    bad |= set(compare(g0, emit, open_file, selset, "mc_background", dict.fromkeys(g0.IDENTITY["mc"], "one")) or ())
    for p in paths:
        got = compare(g0, emit, open_file, p, g0.TREE, want)
        if got is None:
            raise Stop("a simulation file without an event: %s" % os.path.basename(p))
        bad |= set(got)
    pdg_bad = {b for b in bad if b.removesuffix("_sz") in PDGS}
    emit("S", "mc", "files=%d" % (len(paths) + 1), "differ=%d" % len(bad), "pdg_left_out=%s" % ("yes" if pdg_bad else "no"))
    if bad - pdg_bad:
        raise Stop("another shape than expected (S lines)")
    runs = runs_of(g0, paths)
    ev = truth(g0, emit, open_file, selset, runs)
    with open_file(selset) as fh:
        bkg = fh["mc_background"].arrays(list(g0.IDENTITY["mc"]), library="np")
    kb = np.isin(bkg["mc_run"], sorted(runs))
    ok = ev["sim_pass"]
    key = np.concatenate([g0.ids([ev[b][ok] for b in g0.IDENTITY["mc"]]), g0.ids([bkg[b][kb] for b in g0.IDENTITY["mc"]])])
    emit("R", "mc", "sig_pass=%d" % ok.sum(), "bkg=%d" % kb.sum())
    cand, size = candidates(g0, emit, open_file, paths, key, n_expected, not pdg_bad)
    n_sig, n_sec = int(ok.sum()), int(size[:ok.sum()].sum())        # the signal comes first; the background was only matched
    ev.update({b: v[:n_sec] if b in (SEC, SEC_PION, SEC_PDG) else v[:n_sig] for b, v in cand.items()})
    ev["n_secondary"] = size[:n_sig]
    return ev


def data(g0, emit, open_file, mdir, selset, sha):
    """the second run's data part; the one change: a file whose tree has no event is skipped and listed"""
    paths, want, used, wrong = g0.manifest_paths(mdir, g0.FILL_PLAYLIST, "data"), g0.expected_shapes("data"), [], []
    sel = {b: "one" for b in g0.IDENTITY["data"] + g0.SEL_VERTEX}
    wrong += [("selset", "data", b) for b in compare(g0, emit, open_file, selset, "data", sel) or ()]
    for p in paths:
        got = compare(g0, emit, open_file, p, g0.TREE, want)
        if got is None:
            emit("E", os.path.basename(p), "no event: skipped")
        else:
            used.append(p)
            wrong += [("data", g0.TREE, b) for b in got]
    emit("S", "data", "files=%d" % (len(paths) + 1), "differ=%d" % len(wrong), "without_event=%d" % (len(paths) - len(used)))
    if not used:
        raise Stop("no data file has an event")
    lost = runs_of(g0, paths) - runs_of(g0, used)
    with open_file(selset) as fh:
        n = int(np.isin(fh["data"]["ev_run"].array(library="np"), sorted(lost)).sum())
    if n:
        raise Stop("%d selected data events belong to a file without an event" % n)
    failed = []

    def attempt(name, step):
        try:
            step()
            return True
        except Exception as exc:
            emit("# stopped (data, %s): %s" % (name, g0.one_line(exc)))
            failed.append(name)
            return False

    with tempfile.TemporaryDirectory() as d:           # the same list without the skipped files, for the second run's own code
        with open(os.path.join(d, g0.MANIFEST["data"].format(g0.FILL_PLAYLIST)), "w", encoding="utf-8") as fh:
            fh.write("".join(p + "\n" for p in used))
        g0.g0_fill(emit, attempt, open_file, d, selset, sha, "data", wrong)
    if failed:
        raise Stop("%d data branches have no line" % len(failed))


def run(out, events, mdir, selset, g0, open_file, n_expected=N_SELECTED, selset_sha=SELSET_SHA, log=print):
    state = {}
    with open(out, "x", encoding="utf-8") as fh:       # never over an existing file
        def emit(*fields):
            fh.write("\t".join(str(f) for f in fields) + "\n")
            fh.flush()

        def part(name, step):
            t0 = time.monotonic()
            try:
                step()
                state[name] = "ok"
            except Exception as exc:                   # the text goes to the file; the log says only which part stopped
                emit("# stopped (%s): %s" % (name, g0.one_line(exc)))
                state[name] = "stopped"
            log("%s: %s, %d s" % (name, state[name], time.monotonic() - t0))

        def sums():
            got = g0.sha256_file(selset)
            emit("F", "selset", got)
            if got != selset_sha:
                raise Stop("the file of selected events has another sha256")

        def sim():
            ev = simulation(g0, emit, open_file, mdir, selset, n_expected)
            with open(events, "xb") as f:
                np.savez(f, **ev)
            emit("F", "events", g0.sha256_file(events), "bytes=%d" % os.path.getsize(events))

        emit("== PN-READ v1 %s" % datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        part("sums", sums)
        if state["sums"] == "ok":
            part("simulation", sim)
            if state["simulation"] == "ok":
                part("data", lambda: data(g0, emit, open_file, mdir, selset, lambda _: selset_sha))
        rc = 1 if state.get("simulation") != "ok" else 0 if state["data"] == "ok" else 3
        emit("== PN-READ-END rc=%d" % rc)
    return rc


def main(argv):
    names = ["--events", "--g0", "--manifests", "--out", "--selset"]
    args = dict(zip(argv[0::2], argv[1::2]))
    if len(argv) != 10 or sorted(args) != names:
        print("usage: pn_read.py " + " ".join(n + " X" for n in names), file=sys.stderr)
        return 2
    import uproot
    return run(args["--out"], args["--events"], args["--manifests"], args["--selset"], load_g0(args["--g0"]), uproot.open)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
