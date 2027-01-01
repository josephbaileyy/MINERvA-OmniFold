"""The GiBUU carbon prediction of version 2 as it is now, and what the events with a negative weight add to it.

    negative_weights.py <folder with the sent files> [no other argument]

It runs nd-unfolding/fd_gencmp_rebuild.py for gibuu_C12 through gencmp139-20261222/rebuild139.py, both unchanged, as on
22 December 2026, when the numbers that the note uses were made. That program keeps weights above 0. Then it runs the same
functions again with that one condition switched: `< 0` gives the negative events alone, `!= 0` all events together.

Checks, each a fault if it fails: the nine products of today are the files we have, bit for bit (AS-NOW.json); the numbers of
events are those on record; the first file's negative events are those read on 1 January; `!= 0` is the sum of the other two in
the two variants without a random direction, and the reader agrees there with the converter's own, switched in the same way.
The same for the prediction with a charged-pion mass of 135 MeV, which the muon-only result and the older joint tests use; the
nine products have 139.57 MeV. It prints the negative events' share of every cell of the fine grid (for 135 MeV also today's
values, which we don't have here), and their entries, so that any binning or ratio can be made at home.
One process, one file after another, each opened once without moving its access time. It writes only into its own folder.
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
from unittest import mock

import numpy as np

CARBON = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie"
CONDITION = "(w_e > 0)"
ON_RECORD = dict(events=1904367, positive=1893503, hydrogen=1529523)      # phase1/mp3c/out/build/mp3c_build.json
FIRST_FILE = dict(events=150, sum=-0.0153984259)                          # receipts/read-20270101T223634Z, task1
NEGATIVE = "gibuu_C12_negative"                                           # its own random directions
AT_135 = "/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix/gibuu_cv_xsec5d_fluxfix.npz"     # today's product at 135 MeV
ENTRY = ("px", "py", "pz", "emu", "enu", "w", "eavail", "q3")


def switched(function, condition):
    """The function with its one condition on the weight replaced, and nothing else."""
    source = inspect.getsource(function)
    if source.count(CONDITION) != 1:
        raise SystemExit(f"REFUSED: {function.__name__} has the condition {source.count(CONDITION)} times")
    space = dict(function.__globals__)
    exec(compile(source.replace(CONDITION, f"(w_e {condition} 0)"), function.__name__, "exec"), space)
    return space[function.__name__]


class OneProcess:
    """In place of the driver's pool: the files one after another in this process, each read once and kept for the switch."""

    def __init__(self, R):
        self.R, self.mode, self.kept, self.last = R, ">", {"<": [], "!=": [], "> at 135": [], "< at 135": []}, None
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

    def map(self, job, jobs):
        if self.mode != ">":
            return self.kept[self.mode]
        R, g5, out = self.R, self.R._G5, []
        entries = {c: switched(R.gibuu_entries, c) for c in ("<", "!=")}
        extract = switched(g5.extract_gibuu, "!=")
        for j in jobs:
            rec, ent, ref = job(j)
            text = self.last.decode("ascii")
            self.last = None
            d = np.loadtxt(io.StringIO(text), comments="#")
            with mock.patch.object(g5.gib3d, "MASS_PI", 0.135):
                self.kept["> at 135"].append((rec, R.gibuu_entries(g5, d), ref))
                self.kept["< at 135"].append((rec, entries["<"](g5, d), ref))
            both, _, _ = extract([io.StringIO(text)])
            self.kept["<"].append((rec, entries["<"](g5, d), ref))
            self.kept["!="].append((rec, entries["!="](g5, d), {k: both[k] for k in ref}))
            out.append((rec, ent, ref))
        return out


def digests(x, v, n):
    return [hashlib.sha256(np.asarray(a, np.float64).tobytes()).hexdigest() for a in (x, v, n)]


def extra(R, run, pool, as_now, out):
    """After the driver's own run: its checks against today's files, and the switched runs."""
    faults, ctx, name = out["faults"], run.ctx, "gibuu_C12"

    def check(ok, text):
        if not ok:
            faults.append(text)
    now = {}
    for var in R.variants(name):
        path = run.out/f"{name}_{var.name}.npz"
        if not path.is_file():
            check(False, f"{var.name}: not made")
            continue
        with np.load(path, allow_pickle=False) as z:
            now[var.name] = tuple(z[k] for k in ("xsec_flat", "sumw2_flat", "nevt_flat"))
        check(digests(*now[var.name]) == as_now[var.name], f"{var.name}: not today's file")
    out["as_now"] = {k: digests(*a) for k, a in now.items()}
    files = R.sample_files(ctx, name)

    def loaded(mode):
        pool.mode = mode
        return R.load_gibuu(ctx, name, files, None)
    parts, _, _ = loaded("<")
    out["negative"] = {}
    for var in R.variants(name):
        if var.name not in now:
            continue
        pools = run.load_pools() if var.seed is not None else None
        x, v, n, counts, _ = R.assemble(NEGATIVE, parts, var, pools, {})
        cell = np.flatnonzero(n)
        check(np.all(x[cell] < 0) and not np.any(np.delete(x, cell)), f"{var.name}: a cell that isn't negative")
        check(not counts["main"]["zero_flux_event"], f"{var.name}: an event without flux")
        out["negative"][var.name] = dict(counts=counts["main"], cell=cell.tolist(), xsec=x[cell].tolist(), sumw2=v[cell].tolist(),
                                         events=n[cell].astype(int).tolist())
        if var.name in ("gen", "wonly"):
            out["negative"][var.name]["arrays"] = (x, v, n)
    out["at_135"] = {}
    gen = R.variants(name)[0]
    for key, mode in (("as_now", "> at 135"), ("negative", "< at 135")):
        arrays = R.assemble(name, loaded(mode)[0], gen, None, {})[:3]
        cell = np.flatnonzero(arrays[2])
        out["at_135"][key] = dict(cell=cell.tolist(), xsec=arrays[0][cell].tolist(), sumw2=arrays[1][cell].tolist(),
                                  events=arrays[2][cell].astype(int).tolist())
        if key == "as_now":
            with np.load(io.BytesIO(ctx.inputs.read(AT_135)), allow_pickle=False) as z:
                check(digests(*arrays[:2], 0)[:2] == digests(z["xsec_flat"], z["sumw2_flat"], 0)[:2], "135 MeV: not today's product")
    kept = [r[1] for r in pool.kept["<"]]
    first = kept[files["main"].index(f"{CARBON}/work_gibuu_arr/task1/FinalEvents.dat")]["w"]
    check(len(first) == FIRST_FILE["events"] and abs(first.sum()-FIRST_FILE["sum"]) < 1e-12, "task1: other events than on 1 January")
    events, negative = sum(r["n_events"] for r in kept), sum(len(r["w"]) for r in kept)
    positive = ctx_count(run, name)
    out["events"] = dict(all=events, positive=positive, negative=negative)
    check((events, positive) == (ON_RECORD["events"], ON_RECORD["positive"]), "other numbers of events than on record")
    check(events == positive+negative, "events without a muon or with weight zero")
    parts, refs, _ = loaded("!=")
    out["sum_check"] = {}
    for var in R.variants(name)[:2]:
        if var.name not in now:
            continue
        x, v, n, _, cols = R.assemble(name, parts, var, None, {})
        if var.name == "gen":
            same = R.alignment(parts, cols, refs)["main"]
            check(bool(same) and all(same.values()), f"the reader and the converter differ: {same}")
        nx, nv, nn = out["negative"][var.name].pop("arrays")
        px, pv, pn = now[var.name]
        worst = [float(np.max(np.abs(a-b-c)/np.where(s > 0, s, 1))) for a, b, c, s in
                 ((x, px, nx, px-nx), (v, pv, nv, pv+nv))]
        out["sum_check"][var.name] = dict(largest_relative_difference=worst)
        check(max(worst) < 1e-12 and np.array_equal(n, pn+nn), f"{var.name}: all events aren't the sum of both parts")
    out["entry_columns"] = ["file", *ENTRY, "eavail_135"]
    out["entries"] = [[i, *map(float, row)] for i, (r, o) in enumerate(zip(kept, pool.kept["< at 135"]))
                      for row in zip(*(r[k] for k in ENTRY), o[1]["eavail"])]
    out["files"] = files["main"]


def ctx_count(run, name):
    """Events that the driver itself kept, from its own file."""
    with np.load(run.out/f"{name}_gen.npz", allow_pickle=False) as z:
        return json.loads(str(z["meta_json"]))["parts"]["main"]["n_entries"]


def hydrogen(R, run, out):
    """Only a count: the weights of the muon rows in the 80 hydrogen files."""
    files = R.sample_files(run.ctx, "gibuu_H")["main"]
    count = dict(files=len(files), muon_rows=0, weight_zero=0, weight_negative=0)
    for p in files:
        d = np.loadtxt(io.StringIO(run.ctx.inputs.read(p).decode("ascii")), comments="#", usecols=(2, 4))
        w = d[np.isin(d[:, 0], (901, 902, 903)), 1]
        count["muon_rows"] += int(w.size)
        count["weight_zero"] += int((w == 0).sum())
        count["weight_negative"] += int((w < 0).sum())
    out["hydrogen"] = count
    if (count["muon_rows"], count["weight_zero"], count["weight_negative"]) != (ON_RECORD["hydrogen"], 0, 0):
        out["faults"].append("hydrogen: other numbers than on record")


def main(folder):
    t0 = time.time()
    missing = [p for p in (x.split("  ", 1)[1].replace("@PW@", folder) for x in (Path(folder)/"INPUTS.sha256").read_text().splitlines())
               if not os.path.isfile(p)]
    if missing:
        print("\n".join(f"MISSING {p}" for p in missing))
        return 3                                                        # nothing has been opened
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
    out = dict(schema="gibuu-negative-weights/1", label="PRELIMINARY, not released; simulation only", faults=[])
    as_now = json.loads((Path(folder)/"AS-NOW.json").read_text())
    own = R.run_samples

    def then(run, samples, after=None):
        rc = own(run, samples, after)
        for part in (lambda: extra(R, run, pool, as_now, out), lambda: hydrogen(R, run, out)):
            try:
                part()
            except (Exception, SystemExit) as exc:  # what is there is printed either way
                out["faults"].append(f"{type(exc).__name__}: {exc}")
        return rc
    R.run_samples = then
    rc = R.main(["--out", f"{folder}/out", "--samples", "gibuu_C12", "--inputs", str(W.pins(folder, Path(folder)/"INPUTS.sha256")),
                 "--pool-dir", W.POOL, "--gen5d-tree-src", f"{folder}/tree139", "--nproc", "1"])
    record = json.loads((Path(folder)/"out/rebuild.json").read_text())
    if rc or record["atime_deviations"]:
        out["faults"].append(f"the driver ended with {rc}: {record.get('error')}, access times moved: {record['atime_deviations']}")
    for v in out.get("negative", {}).values():
        v.pop("arrays", None)
    out.update(seconds=round(time.time()-t0, 1), maxrss_kb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, numpy=np.__version__)
    print("BEGIN NEGATIVE-WEIGHTS")
    print(json.dumps(out, sort_keys=True))
    print("END NEGATIVE-WEIGHTS")
    return 3 if out["faults"] else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1]))
