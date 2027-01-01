"""The GiBUU carbon prediction of version 2 as it is now, and what the events with a negative weight add to it.

    negative_weights.py <folder with the sent files> [no other argument]

It runs nd-unfolding/fd_gencmp_rebuild.py for gibuu_C12 through gencmp139-20261222/rebuild139.py, both unchanged, as on
22 December 2026, when the numbers that the note uses were made. That program keeps weights above 0. Then it runs the same
functions again with that one condition switched: `< 0` gives the negative events alone, `!= 0` all events together.

Checks, each a fault if it fails: the nine products of today are the files we have, bit for bit (AS-NOW.json); the numbers of
events are those on record; the first file's negative events are those read on 1 January; `!= 0` is the sum of the other two in
the two variants without a random direction, and the reader agrees there with the converter's own, switched in the same way; no
event has two muon rows, and every number that is used is finite.
The same sum for the prediction with a charged-pion mass of 135 MeV, which the older joint tests use; there, today's cross
section and squared weights are compared bit for bit. The nine products have 139.57 MeV.
Nothing is made from the carbon files unless all 80 were read, in order and at their sums. Every other part stands on its own: if
it fails, the rest is still printed, and the step ends with 3.
It prints the negative events' share of every cell of the fine grid (for 135 MeV also today's values, which we don't have here),
and their entries, so that any binning or ratio can be made at home.
One process, one file after another. Each event file and each pool is opened once, without moving its access time; the small flux
file and the sent job card are read again for each pass. It writes only into its own folder.
"""
import contextlib
import hashlib
import inspect
import io
import json
import os
from pathlib import Path
import resource
import sys
import time
import types
from unittest import mock

import numpy as np

CARBON = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie"
CONDITION = "(w_e > 0)"
ON_RECORD = dict(events=1904367, positive=1893503, hydrogen=1529523)      # phase1/mp3c/out/build/mp3c_build.json
FIRST_FILE = dict(events=150, sum=-0.0153984259)                          # receipts/read-20270101T223634Z, task1
NEGATIVE = "gibuu_C12_negative"                                           # its own random directions
AT_135 = "/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz"     # today's product at 135 MeV
KEPT = ("n_entries", "n_cc", "n_in_ps", "n_W2_negative_dropped", "n_kept")
ENTRY = ("px", "py", "pz", "emu", "enu", "w", "eavail", "q3")


def switched(function, condition):
    """The function with its one condition on the weight replaced, and nothing else."""
    source = inspect.getsource(function)
    if source.count(CONDITION) != 1:
        raise SystemExit(f"REFUSED: {function.__name__} has the condition {source.count(CONDITION)} times")
    space = dict(function.__globals__)
    exec(compile(source.replace(CONDITION, f"(w_e {condition} 0)"), function.__name__, "exec"), space)
    return space[function.__name__]


@contextlib.contextmanager
def guarded(faults, what):
    """One independent part: if it fails, its reason is a fault and the other parts go on."""
    try:
        yield
    except (Exception, SystemExit) as exc:
        faults.append(f"{what}: {type(exc).__name__}: {exc}")


def odd_rows(d, whole=True):
    """What the readers would take silently: an event's second muon row, and a number that isn't finite where they use it. d's
    columns are FinalEvents.dat's, or if not whole only run, event, particle and weight."""
    pid, w = d[:, 2], d[:, 4 if whole else 3]
    muon = np.isin(pid, (901, 902, 903))
    bad = np.count_nonzero(~np.isfinite(d[:, [0, 1, 2, 3, 4] if whole else [0, 1, 2, 3]]))
    if whole:
        seen = ~muon & (w != 0) & (((pid == 1) & (d[:, 3] == 1)) | ((pid == 101) & (np.abs(d[:, 3]) <= 1)) | (pid == 999))
        bad += np.count_nonzero(~np.isfinite(d[muon][:, [8, 9, 10, 11, 14]]))+np.count_nonzero(~np.isfinite(d[seen, 8]))
    return np.array([np.count_nonzero(muon)-len(np.unique(d[muon, 0]*10_000_000+d[muon, 1])), bad])


class OneProcess:
    """In place of the driver's pool: the files one after another in this process, each read once and kept for the switch."""
    MODES = ("<", "!=", "> at 135", "< at 135", "!= at 135")

    def __init__(self, R):
        self.R, self.mode, self.kept, self.last = R, ">", {m: [] for m in self.MODES}, None
        self.positive, self.odd = 0, np.zeros(2, int)
        read = R.read_pinned

        def remember(path, want):
            buf, rec = read(path, want)
            self.last = buf
            return buf, rec
        R.read_pinned = remember

    def get_context(self, _):
        return self

    def Pool(self, _):
        return contextlib.nullcontext(self)

    def whole(self, jobs):
        """Every mode has all 80 files of the list, in its order and with its sums."""
        return len(jobs) == 80 and all([(r[0]["path"], r[0]["sha256"]) for r in self.kept[m]] == [tuple(j) for j in jobs]
                                       for m in self.MODES)

    def map(self, job, jobs):
        if self.mode != ">":
            if not self.whole(jobs):
                raise SystemExit("REFUSED: not all 80 carbon files, or another order")
            return self.kept[self.mode]
        R, g5, out = self.R, self.R._G5, []
        entries = {c: switched(R.gibuu_entries, c) for c in ("<", "!=")}
        extract = switched(g5.extract_gibuu, "!=")
        for j in jobs:
            rec, ent, ref = job(j)
            text = self.last.decode("ascii")
            self.last = None
            d = np.loadtxt(io.StringIO(text), comments="#")
            self.odd += odd_rows(d)
            self.positive += len(ent["w"])
            with mock.patch.object(g5.gib3d, "MASS_PI", 0.135):
                self.kept["> at 135"].append((rec, R.gibuu_entries(g5, d), ref))
                self.kept["< at 135"].append((rec, entries["<"](g5, d), ref))
                self.kept["!= at 135"].append((rec, entries["!="](g5, d), ref))
            both, _, _ = extract([io.StringIO(text)])
            self.kept["<"].append((rec, entries["<"](g5, d), ref))
            self.kept["!="].append((rec, entries["!="](g5, d), {k: both[k] for k in ref}))
            out.append((rec, ent, ref))
        return out


def digests(x, v, n):
    return [hashlib.sha256(np.asarray(a, np.float64).tobytes()).hexdigest() for a in (x, v, n)]


def sparse(x, v, n):
    cell = np.flatnonzero(n)
    return dict(cell=cell.tolist(), xsec=x[cell].tolist(), sumw2=v[cell].tolist(), events=n[cell].astype(int).tolist())


def extra(R, run, pool, as_now, out):
    """After the driver's own run: its checks against today's files, and the switched runs. Each part is on its own."""
    faults, ctx, name = out["faults"], run.ctx, "gibuu_C12"

    def check(ok, text):
        if not ok:
            faults.append(text)

    def good_part(what, arrays, counts, sign, like):
        x, _, n = arrays
        cell = np.flatnonzero(n)
        check(np.all(sign*x[cell] > 0) and not np.any(np.delete(x, cell)), f"{what}: a cell with the wrong sign")
        check(not counts["zero_flux_event"], f"{what}: an event without flux")
        if like is not None:                                            # the pion mass changes E_avail alone
            check([counts[k] for k in KEPT] == [like[k] for k in KEPT], f"{what}: other events than at 139.57 MeV")

    def sum_of_both(what, arrays, plus, minus):
        (x, v, n), (px, pv, pn), (nx, nv, nn) = arrays, plus, minus
        worst = [float(np.max(np.abs(a-b-c)/np.where(s > 0, s, 1))) for a, b, c, s in ((x, px, nx, px-nx), (v, pv, nv, pv+nv))]
        check(max(worst) < 1e-12 and np.array_equal(n, pn+nn), f"{what}: all events aren't the sum of both parts")
        return dict(largest_relative_difference=worst)

    check(not pool.odd.any(), f"carbon: {pool.odd[0]} muon rows too many in an event, {pool.odd[1]} numbers that aren't finite")
    now, now_counts = {}, {}
    for var in R.variants(name):
        path = run.out/f"{name}_{var.name}.npz"
        if not path.is_file():
            check(False, f"{var.name}: not made")
            continue
        with guarded(faults, var.name):
            with np.load(path, allow_pickle=False) as z:
                now[var.name] = tuple(z[k] for k in ("xsec_flat", "sumw2_flat", "nevt_flat"))
                now_counts[var.name] = json.loads(str(z["meta_json"]))["parts"]["main"]
            check(digests(*now[var.name]) == as_now[var.name], f"{var.name}: not today's file")
    out["as_now"] = {k: digests(*a) for k, a in now.items()}
    files = R.sample_files(ctx, name)
    if not pool.whole([(p, ctx.inputs.pins.get(p)) for p in files["main"]]):
        check(False, "carbon: not all 80 files were read, so nothing is made from them")
        return

    def made(mode, var, pools=None, tag=name):
        pool.mode = mode
        parts, refs, _ = R.load_gibuu(ctx, name, files, None)
        *arrays, counts, cols = R.assemble(tag, parts, var, pools, {})
        return arrays, counts["main"], lambda: R.alignment(parts, cols, refs)["main"]

    gen = R.variants(name)[0]
    pools, minus, out["negative"], out["as_without_direction"] = None, {}, {}, []
    with guarded(faults, "muon directions"):
        pools = run.load_pools()
    for var in R.variants(name):
        if var.seed is not None and pools is None:
            continue
        with guarded(faults, f"negative, {var.name}"):
            arrays, counts, _ = made("<", var, pools, NEGATIVE)
            good_part(var.name, arrays, counts, -1, None)
            if var.seed is None:
                minus[var.name] = arrays
            elif np.array_equal(arrays[0], minus["gen" if var.w == "gen" else "wonly"][0]):
                out["as_without_direction"].append(var.name)            # possible, so no fault: no event crossed an edge
            out["negative"][var.name] = dict(counts=counts, **sparse(*arrays))

    both, out["at_135"], out["sum_check"] = {}, {}, {}
    for key, sign, like in (("as_now", 1, now_counts.get("gen")), ("negative", -1, out["negative"].get("gen", {}).get("counts"))):
        with guarded(faults, f"135 MeV, {key}"):
            arrays, counts, _ = made("> at 135" if key == "as_now" else "< at 135", gen)
            good_part(f"135 MeV, {key}", arrays, counts, sign, like)
            both[key], out["at_135"][key] = arrays, sparse(*arrays)
    with guarded(faults, "135 MeV, today's product"):
        with np.load(io.BytesIO(ctx.inputs.read(AT_135)), allow_pickle=False) as z:
            check("as_now" in both and digests(*both["as_now"][:2], 0)[:2] == digests(z["xsec_flat"], z["sumw2_flat"], 0)[:2],
                  "135 MeV: not today's product")
    with guarded(faults, "135 MeV, all events"):
        out["sum_check"]["gen at 135"] = sum_of_both("135 MeV", made("!= at 135", gen)[0], both["as_now"], both["negative"])
    for var in R.variants(name)[:2]:
        with guarded(faults, f"{var.name}, all events"):
            arrays, _, alignment = made("!=", var)
            if var.name == "gen":
                same = alignment()
                check(bool(same) and all(same.values()), f"the reader and the converter differ: {same}")
            if var.name in now:
                out["sum_check"][var.name] = sum_of_both(var.name, arrays, now[var.name], minus[var.name])

    kept = [r[1] for r in pool.kept["<"]]
    with guarded(faults, "numbers of events"):
        first = kept[files["main"].index(f"{CARBON}/work_gibuu_arr/task1/FinalEvents.dat")]["w"]
        check(len(first) == FIRST_FILE["events"] and abs(first.sum()-FIRST_FILE["sum"]) < 1e-12, "task1: other events than on 1 January")
        events, negative = sum(r["n_events"] for r in kept), sum(len(r["w"]) for r in kept)
        out["events"] = dict(all=events, positive=pool.positive, negative=negative)
        check((events, pool.positive) == (ON_RECORD["events"], ON_RECORD["positive"]), "other numbers of events than on record")
        check(events == pool.positive+negative, "events without a muon or with weight zero")
    with guarded(faults, "entries"):
        out["entry_columns"] = ["file", *ENTRY, "eavail_135"]
        out["entries"] = [[i, *map(float, row)] for i, (r, o) in enumerate(zip(kept, pool.kept["< at 135"]))
                          for row in zip(*(r[k] for k in ENTRY), o[1]["eavail"])]
        out["files"] = files["main"]


def hydrogen(R, pins, out):
    """Only a count: the weights of the muon rows in the 80 hydrogen files. It needs nothing of the carbon part."""
    inputs = R.Inputs(R.read_pins([pins]))
    files = R.sample_files(types.SimpleNamespace(inputs=inputs), "gibuu_H")["main"]
    count, odd = dict(files=len(files), muon_rows=0, weight_zero=0, weight_negative=0), np.zeros(2, int)
    for p in files:
        d = np.loadtxt(io.StringIO(inputs.read(p).decode("ascii")), comments="#", usecols=(0, 1, 2, 4))
        w = d[np.isin(d[:, 2], (901, 902, 903)), 3]
        odd += odd_rows(d, False)
        count["muon_rows"] += int(w.size)
        count["weight_zero"] += int((w == 0).sum())
        count["weight_negative"] += int((w < 0).sum())
    out["hydrogen"] = count
    if (count["muon_rows"], count["weight_zero"], count["weight_negative"]) != (ON_RECORD["hydrogen"], 0, 0):
        out["faults"].append("hydrogen: other numbers than on record")
    if odd.any():
        out["faults"].append(f"hydrogen: {odd[0]} muon rows too many in an event, {odd[1]} numbers that aren't finite")
    if inputs.deviations():
        out["faults"].append(f"hydrogen: access times moved: {inputs.deviations()}")


def step(folder, out):
    faults = out["faults"]
    root = sys.modules["ROOT"] = mock.MagicMock(name="ROOT")            # the GiBUU part reads no ROOT file
    root.gROOT.GetVersion.return_value = "not loaded"
    sys.path[:0] = [folder, f"{folder}/code/nd-unfolding"]
    import rebuild139 as W
    import fd_gencmp_rebuild as R
    if Path(R.__file__).resolve() != Path(folder).resolve()/"code/nd-unfolding/fd_gencmp_rebuild.py":
        raise SystemExit(f"REFUSED: the driver is {R.__file__}")
    W.redirect(R.gfr, R.sup, R, folder)
    W.guard_mass(R.gfr)
    R.gfr.DEFAULTS["genie_dir"] = CARBON                                # the originals of the 80 files, not their copies
    R.install_memroot = lambda *a: []
    R.mp = pool = OneProcess(R)
    as_now = json.loads((Path(folder)/"AS-NOW.json").read_text())
    pins = W.pins(folder, Path(folder)/"INPUTS.sha256")
    own = R.run_samples

    def then(run, samples, after=None):
        rc = own(run, samples, after)
        for name, s in run.res["samples"].items():
            if s.get("status") != "done":
                faults.append(f"the driver stopped at {name}: {s.get('reason')}")
        with guarded(faults, "carbon"):
            extra(R, run, pool, as_now, out)
        return rc
    R.run_samples = then
    with guarded(faults, "the driver"):
        rc = R.main(["--out", f"{folder}/out", "--samples", "gibuu_C12", "--inputs", str(pins),
                     "--pool-dir", W.POOL, "--gen5d-tree-src", f"{folder}/tree139", "--nproc", "1"])
        record = Path(folder)/"out/rebuild.json"
        record = json.loads(record.read_text()) if record.is_file() else dict(error="no record")
        if rc or record.get("error") or record["atime_deviations"]:
            faults.append(f"the driver ended with {rc}: {record.get('error')}, access times moved: {record.get('atime_deviations')}")
    with guarded(faults, "hydrogen"):
        hydrogen(R, pins, out)


def main(folder):
    t0 = time.time()
    missing = [p for p in (x.split("  ", 1)[1].replace("@PW@", folder) for x in (Path(folder)/"INPUTS.sha256").read_text().splitlines())
               if not os.path.isfile(p)]
    if missing:
        print("\n".join(f"MISSING {p}" for p in missing))
        return 3                                                        # nothing has been opened
    out = dict(schema="gibuu-negative-weights/1", label="PRELIMINARY, not released; simulation only", faults=[])
    with guarded(out["faults"], "the step"):
        step(folder, out)
    out.update(seconds=round(time.time()-t0, 1), maxrss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, numpy=np.__version__)
    print("BEGIN NEGATIVE-WEIGHTS")
    print(json.dumps(out, sort_keys=True))
    print("END NEGATIVE-WEIGHTS")
    return 3 if out["faults"] else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1]))
