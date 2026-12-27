"""The hadronic spectra of the five full generator truths at 139.57 MeV: the counts of FIVE-TRUTHS-AMENDMENT-2.md.

    cover_generators.py check --closure-root ROOT --out FILE
    cover_generators.py read --closure-root ROOT --half-dir HALF --shift-records FOLDER --scaled FILE --scaled-sha256 SUM --unscaled FILE --unscaled-sha256 SUM --out DIR

check: repeats the 135 MeV counts from the 222 closure files and compares them with the committed results. It opens none of the 80 files.
read:  does the same check first, then reads the 80 files once and counts three times, by the director's ruling of 27 December 2026 (RECORD.md of the closures):
       with the projection.json that the amendment names (result), and with the new covariance with the scaling (result-scaled) and without it (result-unscaled).
       Both new files must have the bins, values, starting simulation and starting-shape term of the amendment's file, number for number, and may differ from each
       other only by the scaling. RECORD.md must name both sums. It prints no result.
Run it from a checkout with python3 -I -B. The names of the spectra are those of projection.json; "first" and "second" are the two counts.
"""
import argparse, csv, hashlib, importlib.util, json, re, shutil, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
STATE = REPO/"docs/orchestration/state"
CLOSURE = STATE/"v2-20261130/closure139-20261222"
RECORD = CLOSURE/"RECORD.md"                                      # the lines SPECTRA-FILE
GRADED = CLOSURE/"generators-result-20261225/result.json"
SHIFT_SUMS = STATE/"v2-20261130/joint139-20261223/frozen/shifts.sha256"
PROJECTION = STATE/"v2-5d-20261222/projection/projection/projection.json"
SOURCE = STATE/"measurement-paper/5d-community-20261024/ensemble-20261207/copyhome-20261222/closure-source.tsv"
H2 = REPO/"nd-unfolding/pv-ladder/readouts/h2_definition.json"
GRADES = REPO/"nd-unfolding/closure139/read_grades.py"
PINS = {
    HERE/"FIVE-TRUTHS-AMENDMENT-2.md": "d6e8c223443b61719cc39fc41b0aec036023c3c010a8c703271a85f0656c8f93",
    HERE/"cover-1.json.txt": "257031ddb4626b471b2c0a270f79b9b98b4d68dbdb046d98d69cb1eb73b95d5e",
    HERE/"spectra-1.json.txt": "b87cb3e175006a39b845b27cbd52f4313459b7afe371bb31f78e3d135a9016a8",
    HERE/"second-1.json.txt": "6d36d3b4a0258df53963b8cd23e502813bcd409c8cb690372737e804839c91a1",
    HERE/"sentences-2.json.txt": "86df8e38f2306838dc912f9b29fb74203b1806bba81855d150764e6c34fcbedb",
    HERE/"share-below08-1.txt": "8e27cf3a60146a8e8f9193ede496b3b3efa51600026cd4ad91ff0ab976da33d6", HERE/"after-thin-1.txt": "336f128eb557498ed3ad2b799b2b231e6a371cee47d3830f6e1b7a4b2efd3f2e", HERE/"after-result-1.txt": "e870fad86d87b24370ca28372cb9052624a559b9cb770c247ed237b53bc5bd2c",
    PROJECTION: "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2",
    SOURCE: "b898e901b5d0a855f9d2b6c573a20c0ce05784831f94f60ab0642fbe2ab4fa2e", GRADES: "4f1f96d54a1654b8abc34c8f3c6e2000ea690a79cf018e707cf55fe48a01bd91",
    H2: "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89", GRADED: "36c51e5fa0ac2c8e4cc28a49d19c861c03056940ce71fe6d09462eb460e97a22", SHIFT_SUMS: "5eba64c334609e00088365c9f2c8dc19d59fc4c6b27a46ac49b5584b3e446166",
}

E_EDGES, Q_EDGES, W_EDGES = [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]
PZ_EDGES = [1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 6, 7, 8, 9, 10, 15, 20, 40, 60]
PT_135 = [0, .07, .075, .15, .25, .325, .33, .4, .47, .475, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5]
PT_139 = [0, .07, .15, .25, .33, .4, .47, .55, .7, .85, 1, 1.25, 1.5, 2.5, 4.5]
GRID_135, GRID_139 = ([pt, PZ_EDGES, E_EDGES, Q_EDGES, W_EDGES] for pt in (PT_135, PT_139))
SPECTRA = {"J-Eav-W": 42, "J-Eav-q3": 34, "P-Eav": 7, "P-q3": 7, "P-W": 6}
FIRST_LIMITS = {42: (13, 2), 34: (10, 1), 7: (2, 0), 6: (1, 0)}    # above sigma, above 2 sigma, at most
SECOND_LIMITS = {42: (18, 4), 34: (15, 4), 7: (4, 1), 6: (4, 1)}
THIN = {"eavail2/q30", "eavail3/q31", "eavail4/q33"}
REGION = [5, 11, 17]                                              # (E_avail, W): E_avail below 0.4 GeV, W above 3 GeV
SHARES = {                                                        # spectrum, E_avail bins, bins of the second observable
    "S1": ("P-Eav", range(0, 4), None), "S2": ("J-Eav-W", (5, 6), (3, 4, 5)),
    "S3": ("J-Eav-q3", (0, 1, 2), (2,)), "S4": ("J-Eav-q3", (0, 1, 2), (3, 4)),
}
CLOSURE_NAMES = {
    "nominal_a0_s800": "nominal", "eavail_shape_a1_s801": "stage0c_gibuu", "eavail_shape_a1_s803": "W1", "ratio_nd_a1_s804": "W2",
    "ratio_nd_a1_s805": "W3", "q3_given_eavail_w_a0.3_s802": "q3", "f4_genie_cv_half_s970": "A7_genie_cv",
    "f4_genie_mec_half_s970": "A7_genie_mec", "f4_nuwro_cv_half_s970": "A7_nuwro", "f4_gibuu_cv_half_s970": "A7_gibuu",
    "f4_mnvtune_half_s970": "A7_mnvtune", "L-5D-PV_e_closure_nuwro": "closure_nuwro", "L-5D-PV_e_closure_tune_v1": "floor"}


class Stop(Exception):
    """A sentence without any value from a result."""


def need(ok, what):
    if not ok:
        raise Stop(what)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned():
    out = {}
    for path, sha in PINS.items():
        out[path] = path.read_bytes()
        need(digest(out[path]) == sha, f"not at its pinned sha256: {path.name}")
    return out


# ---- from one file to the spectra

def sums(x, edges):
    """Cross sections integrated over the bins of each spectrum. x: per unit volume, on the grid (pT, p_par, E_avail, q3, W)."""
    need(x.shape == tuple(len(e) - 1 for e in edges), "shape of a grid")
    volume = np.ones(())
    for e in edges:
        volume = np.multiply.outer(volume, np.diff(e))
    full = x*volume
    h = full.sum((0, 1))
    return {"P-Eav": h.sum((1, 2)), "P-q3": h.sum((0, 2)), "P-W": h.sum((0, 1)), "J-Eav-q3": h.sum(2).ravel(), "J-Eav-W": h.sum(1).ravel(),
            "R16": sixteen(full, edges)}


def sixteen(full, edges):
    mid = np.meshgrid(*[(np.array(e[1:]) + np.array(e[:-1]))/2 for e in edges], indexing="ij")
    box = 0
    for m, cut in zip(mid, (.7, 4.5, .8, 2., 1.8)):
        box = 2*box + (m > cut)
    cell = np.asarray(json.loads(H2.read_bytes())["h2_to_reporting_cell"])[box].ravel()
    return np.bincount(cell[cell >= 0], full.ravel()[cell >= 0], 16)


def below_10(x):
    y = np.array(x)
    y[:, (np.array(PZ_EDGES[1:]) + np.array(PZ_EDGES[:-1]))/2 > 10] = 0
    return y


# ---- the two counts of one truth in one spectrum

def errors(pairs, S, cells):
    """Both errors in each bin with their standard errors, and the bins with a zero in one of the files."""
    u, t = (np.array([p[i][S][cells] for p in pairs]) for i in (0, 1))
    n, um, tm = len(pairs), u.mean(0), t.mean(0)
    zero = ((u <= 0) | (t <= 0)).any(0)
    no_truth, no_result = tm <= 0, (um <= 0) & (tm > 0)
    out = {"n": n, "zero": zero, "left_out": no_truth, "no_result": no_result, "u": um, "t": tm}
    with np.errstate(all="ignore"):
        for name, each, from_means in (("first", u/t - 1, um/tm - 1), ("second", 1 - t/u, 1 - tm/um)):
            e = np.where(zero, from_means, each.mean(0))
            se = np.where(zero, 0., each.std(0, ddof=1)/np.sqrt(n) if n > 1 else 0.)   # with a zero: no standard error, so not lowered
            e = np.where(no_result, -np.inf, e)                                        # above 2 sigma in both counts
            out[name] = {"e": np.where(no_truth, 0., e), "se": se}
    return out


def above(e, sigma):
    return [int((np.abs(e) > sigma).sum()), int((np.abs(e) > 2*sigma).sum())]


def within(count, limits):
    return count[0] <= limits[0] and count[1] <= limits[1]


def reading(count, n):
    return "covered" if count[0] == 0 else "as often as a normal error" if within(count, FIRST_LIMITS[n]) else "not covered"


def plain(x):
    """A number for the JSON file; a bin without any unfolded cross section has no number."""
    return float(x) if np.isfinite(x) else None


def one_spectrum(pairs, S, view, start):
    """Everything the amendment asks for in one spectrum. start: the true spectrum of the starting simulation."""
    cells, labels = np.array(view["cells"]), view["labels"]
    f = np.array(view["f_B"])
    sigma, model = np.array(view["sigma"])/f, np.array(view["sigma_by_block"]["C_model"])/f
    n = len(cells)
    r = errors(pairs, S, cells)
    share = r["t"]/r["t"].sum()
    start = start[S][cells]
    kept = ~r["left_out"]
    out = {"bins": n, "bins_from_means": [labels[i] for i in np.flatnonzero(r["zero"])], "left_out": [labels[i] for i in np.flatnonzero(r["left_out"])],
           "distance_from_start": [float(np.median(np.abs(r["t"]/start - 1))), float(.5*np.abs(r["t"]/r["t"].sum() - start/start.sum()).sum())]}
    for name in ("first", "second"):
        e, se = r[name]["e"], r[name]["se"]
        q = np.abs(e)/sigma
        worst = int(np.argmax(q))
        o = out[name] = {
            "above": above(e, sigma), "largest": plain(q[worst]), "largest_bin": labels[worst],
            "lowered": above(np.maximum(np.abs(e) - se, 0), sigma), "model_only": above(e, model), "without_model": above(e, np.sqrt(sigma**2 - model**2)),
            "share_above_2": float(share[q > 2].sum()),
            "bins_above_2": [{"bin": labels[i], "sigma": plain(e[i]/sigma[i]), "unfolded_over_true": float(r["u"][i]/r["t"][i]), "share": float(share[i])}
                             for i in np.flatnonzero(q > 2)],
            "error": [plain(x) if k else None for x, k in zip(e, kept)], "standard_error": [None if z or len(pairs) < 2 else float(x) for x, z in zip(se, r["zero"])]}
        o["beyond_second_limits"] = not within(o["above"], SECOND_LIMITS[n])
        if S == "J-Eav-q3":
            keep = [i for i, x in enumerate(labels) if x not in THIN]
            need(len(keep) == n - 3, "the three thin bins")
            o["without_thin"] = above(e[keep], sigma[keep])
    out["first"]["reading"] = reading(out["first"]["above"], n)
    return out


def region(pairs):
    u, t = (np.mean([p[i]["J-Eav-W"][REGION] for p in pairs], 0) for i in (0, 1))
    ratio = lambda a, b: float(a/b) if b > 0 else None
    return {"bins": [ratio(a, b) for a, b in zip(u, t)], "sum": ratio(u.sum(), t.sum()),
            "share": float(t.sum()/np.mean([p[1]["J-Eav-W"].sum() for p in pairs]))}


def share_mask(name):
    S, first, second = SHARES[name]
    if second is None:
        return S, np.isin(np.arange(7), list(first))
    width = 6 if S == "J-Eav-W" else 7
    return S, np.array([i//width in first and i % width in second for i in range(7*width)])


def shares(pairs, views):
    """Unfolded share - true share, over version 2's uncertainty of the share. The total in the denominator varies too."""
    out = {}
    for name in SHARES:
        S, mask = share_mask(name)
        v = views[S]
        cells, f, s = np.array(v["cells"]), np.array(v["f_B"]), np.array(v["sigma"])
        m = mask[cells]
        slope = m/f.sum() - f[m].sum()/f.sum()**2
        unc = float(np.sqrt(slope @ (np.array(v["correlation"])*np.outer(s, s)) @ slope))
        u, t = (np.mean([p[i][S] for p in pairs], 0) for i in (0, 1))
        a, b = u[mask].sum()/u.sum(), t[mask].sum()/t.sum()
        out[name] = {"unfolded": float(a), "true": float(b), "uncertainty": unc, "shift_over_uncertainty": float((a - b)/unc)}
    return out


def whole(pairs, views, start):
    return {"spectra": {S: one_spectrum(pairs, S, views[S], start) for S in SPECTRA}, "region": region(pairs), "shares": shares(pairs, views)}


# ---- the check with the 135 MeV version

def closure_135(root, data):
    """{truth: [(unfolded, true), ...]} from the 222 closure files; GiBUU also cut at 10 GeV/c."""
    runs, cut = {}, []
    for w in csv.DictReader(data[SOURCE].decode().splitlines(), delimiter="\t"):
        if w["class"].startswith("ll5d"):                          # two folders that stay closed
            continue
        m = w["member"]
        k = CLOSURE_NAMES[m if m in CLOSURE_NAMES else m[:-3]]
        path = root/w["path"].split("/josephrb/")[1]
        need(digest(path.read_bytes()) == w["sha256"], f"sha256 of {m}")
        with np.load(path, allow_pickle=False) as d:
            meta = json.loads(str(d["meta"]))
            need(meta["definition"] == "135" and meta["input_npz_sha256"].startswith("07fccc1a"), f"version of {m}")
            need(all(d[f"union_edges_{i}"].tolist() == list(map(float, e)) for i, e in enumerate(GRID_135)), f"edges of {m}")
            u, t = d["union_xsec"], d["union_xtrue"]
        runs.setdefault(k, []).append((sums(u, GRID_135), sums(t, GRID_135)))
        if k == "A7_gibuu":
            cut.append((sums(below_10(u), GRID_135), sums(below_10(t), GRID_135)))
    need(sum(map(len, runs.values())) == 222 and len(runs) == 13, "222 files in 13 groups")
    return runs, cut


def check_135(root, data):
    """Stops at the first difference from a committed 135 MeV result. Returns the number of comparisons."""
    views = json.loads(data[PROJECTION])["views"]
    runs, cut = closure_135(root, data)
    start = runs["floor"][0][1]
    load = lambda name: json.loads(data[HERE/name])
    old = load("spectra-1.json.txt")["sets"] | {"J-Eav-W": load("cover-1.json.txt")["sets"]["EW"]}
    second, sentences = load("second-1.json.txt"), load("sentences-2.json.txt")
    texts = {n: data[HERE/n].decode() for n in ("share-below08-1.txt", "after-thin-1.txt", "after-result-1.txt")}
    done = 0

    def same(got, want, what, digits=None):
        nonlocal done
        got, want = np.asarray(got, float), np.asarray(want, float)
        need(got.shape == want.shape and np.allclose(got, want, rtol=0, atol=1e-10 if digits is None else .50001*10.**-digits), f"135 MeV check: {what}")
        done += got.size

    for k in runs:
        if k == "floor":
            continue
        res = whole(runs[k], views, start)
        for S, r in res["spectra"].items():
            a, b, o = r["first"], r["second"], old[S]["truths"][k]
            what = f"{S}, {k}"
            need(not r["bins_from_means"], f"135 MeV check: a zero in {what}")
            same(a["error"], o["e"], f"first errors, {what}")
            same(a["above"], [o["n1"], o["n2"]], f"first count, {what}")
            if S != "J-Eav-W":                                     # cover-1.json holds fewer numbers
                same(a["largest"], o["worst"], f"largest error, {what}")
                for mine, theirs in (("lowered", "low"), ("without_model", "nomodel"), ("model_only", "model")):
                    same(a[mine], o[theirs], f"{mine}, {what}")
                same(r["distance_from_start"], o["dist"], f"distance, {what}")
                word = {"covered": "covered", "as often as a normal error": "normal", "not covered": "NOT"}[a["reading"]]
                need(word == o["reading"], f"135 MeV check: reading, {what}")
            p = second["sets"]["EW" if S == "J-Eav-W" else S][k]
            for mine, theirs in ((a, "first"), (b, "second")):
                same([*mine["above"], mine["largest"]], p[theirs], f"{theirs} count of cover_second.py, {what}")
            same([a["share_above_2"], b["share_above_2"]], p["share2"], f"share above 2 sigma, {what}")
            need([x["bin"] for x in b["bins_above_2"]] == [x[0] for x in p["worst"]], f"135 MeV check: bins above 2 sigma, {what}")
        g = second["region"][k]
        same([*res["region"]["bins"], res["region"]["sum"], res["region"]["share"]], [*g["bins"], g["all"], g["share"]], f"region, {k}")
        row = re.search(rf"^{re.escape(k)} .* shift \S+ points = (\S+) of", texts["share-below08-1.txt"], re.M)
        same(res["shares"]["S1"]["shift_over_uncertainty"], float(row[1]), f"S1, {k}", 2)
        if k in sentences["truths"]:
            for mine, theirs in (("S2", "A6"), ("S3", "A7a"), ("S4", "A7b")):
                s = res["shares"][mine]
                same(s["unfolded"] - s["true"], sentences["truths"][k]["error"][theirs], f"{mine}, {k}")
                same(s["uncertainty"], sentences["read"][theirs]["size"], f"uncertainty of {mine}")
        row = re.search(rf"^{re.escape(k)} +(\d+) +(\d+) of 31", texts["after-thin-1.txt"], re.M)
        same(res["spectra"]["J-Eav-q3"]["first"]["without_thin"], [int(row[1]), int(row[2])], f"without the thin bins, {k}")
    for S in SPECTRA:
        row = re.search(rf"^GiBUU, p_par<10: {S} (\d+) (\d+) worst (\S+)", texts["after-result-1.txt"], re.M)
        r = one_spectrum(cut, S, views[S], start)["first"]
        same(r["above"], [int(row[1]), int(row[2])], f"GiBUU below 10 GeV/c, {S}")
        same(r["largest"], float(row[3]), f"GiBUU below 10 GeV/c, largest, {S}", 2)
    return done


# ---- the 80 files

def grading_program():
    spec = importlib.util.spec_from_file_location("read_grades", GRADES)
    module = importlib.util.module_from_spec(spec)
    sys.modules["read_grades"] = module
    spec.loader.exec_module(module)
    return module


def permitted(rg, data, folder):
    """The four conditions of the amendment. Returns {path: sha256} of the 80 files, and what each file's meta must say."""
    line, bound, _ = rg.permission("generators")                   # condition 2: the director's line GRADE-GENERATORS
    listed = (CLOSURE/"half-80.sha256").read_bytes()
    need(digest(listed) == bound["files"], "half-80.sha256 is not the list of the director's line")
    files = dict(reversed(x.split("  ", 1)) for x in listed.decode().splitlines())
    graded = json.loads(data[GRADED])                              # condition 3: the sixteen cells are graded and recorded
    need([x["name"] for x in graded["truths"]] == list(rg.GENERATORS) and graded["inputs_sha256"]["products"] == files, "the graded files are others")
    tasks = {n: rg.rn.read_bytes(REPO/p, n) for n, (p, _) in rg.rn.PINNED.items()}
    for n, (_, sha) in rg.rn.PINNED.items():
        need(digest(tasks[n]) == sha, f"not at its pinned sha256: {n}")
    want = rg.generator_files(tasks["tasks-139.tsv"], rg.rn.load_modules()["s5c_pseudo"].split_key_for)
    need(sorted(p for w in want.values() for p in w) == sorted(files) and len(files) == 80, "the 80 names")
    records = dict(reversed(x.split("  ", 1)) for x in data[SHIFT_SUMS].decode().splitlines())
    for g, w in want.items():                                      # conditions 1 and 4: "shifts" has finished, with these files
        name = f"shifts-{g}.json"
        record = (folder/name).read_bytes()
        need(digest(record) == records[name], f"sha256 of {name}")
        used = json.loads(record)["inputs_sha256"]
        need(all(used.get(Path(p).name) == files[p] for p in w), f"{name} lists another sha256 for a file")
    return line, files, want, graded


def new_views(name, path, sha, today):
    """The views of one new projection file. Only the uncertainty may differ from today's, and of its parts not the starting-shape term."""
    what = f"--{name}"
    raw = path.read_bytes()
    need(digest(raw) == sha, f"sha256 of {what}")
    need(sha != PINS[PROJECTION], f"{what} is today's file")
    rows = re.findall(rf"^SPECTRA-FILE {name} (\S+)$", RECORD.read_text(), re.M)
    need(rows == [sha], f"RECORD.md doesn't have exactly one line SPECTRA-FILE {name} with this sum")
    views = json.loads(raw)["views"]
    for S, n in SPECTRA.items():
        need(S in views, f"{what} has no {S}")
        for k in ("cells", "labels", "f_B", "prior_tune_v1"):
            need(views[S][k] == today[S][k], f"{what}: {k} of {S} is not today's")
        s, parts, c = (np.array(x, float) for x in (views[S]["sigma"], list(views[S]["sigma_by_block"].values()), views[S]["correlation"]))
        need(s.shape == (n,) and np.isfinite(s).all() and (s > 0).all(), f"{what}: sigma of {S}")
        need(views[S]["sigma_by_block"].keys() == today[S]["sigma_by_block"].keys() and np.allclose((parts**2).sum(0), s**2, rtol=1e-9, atol=0), f"{what}: the parts of sigma of {S}")
        need(np.allclose(views[S]["sigma_by_block"]["C_model"], today[S]["sigma_by_block"]["C_model"], rtol=1e-12, atol=0), f"{what}: the starting-shape term of {S} is not today's")
        need(c.shape == (n, n) and np.allclose(c, c.T, rtol=0, atol=1e-9) and np.allclose(np.diag(c), 1, rtol=0, atol=1e-9), f"{what}: correlation of {S}")
    return views


def only_the_scaling(scaled, unscaled):
    """The two new files: the same parts except the scaling, which is zero in one of them and adds a covariance in the other."""
    for S in SPECTRA:
        a, b = scaled[S], unscaled[S]
        for part, x in a["sigma_by_block"].items():
            y = b["sigma_by_block"][part]
            need(not np.any(y) and np.any(x) if part == "inflation" else np.allclose(x, y, rtol=1e-12, atol=0), f"the two new files: {part} of {S}")
        added = [np.array(v["correlation"])*np.outer(v["sigma"], v["sigma"]) for v in (a, b)]
        added = (added[0] - added[1])/np.outer(a["sigma"], a["sigma"])
        need(np.linalg.eigvalsh((added + added.T)/2).min() > -1e-9, f"the two new files: the added covariance of {S}")


def read_80(rg, half, files, want, graded):
    """All checks on all files come first: if one fails, nothing is reported from any."""
    runs, cut, first = {}, [], None
    for g, w in want.items():
        for path, record in w.items():
            xsec, xtrue, shape, meta = rg.read_pair_product(half, path, files[path])
            rg.rn.check_arrays((xsec, xtrue), shape, path)
            same = rg.check_pair_meta(meta, record, rg.GENERATORS[g][1], path)   # with the 139.57 MeV event file and ratio file
            first = first or same
            need(same == first, f"meta differs from the first file's: {path}")
            u, t = (x.astype(float).reshape(rg.rn.SHAPE) for x in (xsec, xtrue))
            runs.setdefault(g, []).append((sums(u, GRID_139), sums(t, GRID_139)))
            if g == "gibuu_cv":
                cut.append((sums(below_10(u), GRID_139), sums(below_10(t), GRID_139)))
    for x in graded["truths"]:                                     # the grid and the order of the bins: the graded errors of the sixteen cells
        mine = np.mean([u["R16"]/t["R16"] - 1 for u, t in runs[x["name"]]], 0)
        need(np.allclose(mine, [c["mean"] for c in x["cells"]], rtol=0, atol=1e-9), f"the sixteen cells differ from the graded ones: {x['name']}")
    return runs, cut


def for_the_note(truths):
    """The facts of the amendment's last section, by its rules."""
    two = lambda r: r["first"]["above"][1] + r["second"]["above"][1] > 0
    moved = lambda x: abs(x["shift_over_uncertainty"]) > 1
    named = [k for k, r in truths.items() if any(two(s) for s in r["spectra"].values()) or any(moved(x) for x in r["shares"].values())]
    out = {"named": named, "two_dimensional": {}, "single": None, "shares": {}, "region": None, "region_left_out": []}
    ratios = []
    for k in named:
        s = truths[k]["spectra"]
        out["two_dimensional"][k] = {S: {"above_2": [s[S][c]["above"][1] for c in ("first", "second")], "largest_share": max(s[S][c]["share_above_2"] for c in ("first", "second"))}
                                     for S in ("J-Eav-W", "J-Eav-q3")}
        out["shares"][k] = {n: x["shift_over_uncertainty"] for n, x in truths[k]["shares"].items() if moved(x)}
        labels = {f"eavail{i//6}/W{i % 6}" for i in REGION}
        if any(b["bin"] in labels for c in ("first", "second") for b in s["J-Eav-W"][c]["bins_above_2"]):
            ratios += [x for x in truths[k]["region"]["bins"] if x is not None]
        else:
            out["region_left_out"].append(k)
    if ratios:
        out["region"] = [min(ratios), max(ratios)]
    singles = [(-1. if s[c]["largest"] is None else s[c]["largest"], k, S, s[c]["largest_bin"], c)
               for k in named for S in ("P-Eav", "P-q3", "P-W") for s in [truths[k]["spectra"][S]] for c in ("first", "second")]
    missing = [x[1:] for x in singles if x[0] < 0]
    if singles:
        out["single"] = {c: list(max(x for x in singles if x[4] == c)[:4]) for c in ("first", "second")} | {"without_unfolded_value": missing}
    return out


def as_text(res):
    num = lambda x, d=2: "none" if x is None else f"{x:.{d}f}"
    lines = ["PRELIMINARY. Simulation only. Closed to COVFIX and tune-generator for good.", "The hadronic spectra of five generator truths at 139.57 MeV, by FIVE-TRUTHS-AMENDMENT-2.md.",
             f"Uncertainty: projection.json, sha256 {res['projection_sha256']}.", f"135 MeV check: {res['check_135']} numbers agree.", "", "Counts: bins above sigma, bins above 2 sigma. First: unfolded / true - 1. Second: 1 - true / unfolded."]
    for k, r in res["truths"].items():
        lines += ["", f"== {k}"]
        for S, s in r["spectra"].items():
            a, b = s["first"], s["second"]
            lines.append(f"{S:9s} {s['bins']:2d} bins | first {a['above']} largest {num(a['largest'])} in {a['largest_bin']}, {a['reading']}{', beyond' if a['beyond_second_limits'] else ''}"
                         f" | second {b['above']} largest {num(b['largest'])} in {b['largest_bin']}{', beyond' if b['beyond_second_limits'] else ''} | share above 2 sigma {a['share_above_2']:.4f} {b['share_above_2']:.4f}")
            for c in ("first", "second"):
                o = s[c]
                lines.append(f"    {c}: lowered {o['lowered']}, model term only {o['model_only']}, without it {o['without_model']}" + (f", without the thin bins {o['without_thin']}" if "without_thin" in o else ""))
                lines += [f"      {x['bin']}: {num(x['sigma'])} sigma, unfolded / true {x['unfolded_over_true']:.3f}, share {100*x['share']:.3f}%" for x in o["bins_above_2"]]
            if s["bins_from_means"] or s["left_out"]:
                lines.append(f"    from the means: {s['bins_from_means']}; left out: {s['left_out']}")
            lines.append("    distance from the starting simulation: median %.4f, shape %.4f" % tuple(s["distance_from_start"]))
        g = r["region"]
        lines.append(f"E_avail below 0.4 GeV, W above 3 GeV, unfolded / true: {[num(x, 3) for x in g['bins']]}, sum {num(g['sum'], 3)}, share {100*g['share']:.3f}%")
        lines += [f"{n}: unfolded {100*x['unfolded']:.2f}%, true {100*x['true']:.2f}%, shift {x['shift_over_uncertainty']:+.2f} of the uncertainty" for n, x in r["shares"].items()]
    lines += ["", "GiBUU below 10 GeV/c in p_par, against the uncertainty of the whole range: " + "; ".join(f"{S} first {s['first']['above']} second {s['second']['above']}" for S, s in res["gibuu_below_10"].items()),
              "", "For the note, by the amendment's rules:", json.dumps(res["note"], indent=1)]
    return "\n".join(lines) + "\n"


def count(views, projection_sha256, runs, cut, start, line, check, files):
    """The whole result of the amendment with the uncertainties of one projection file."""
    res = {"schema": "closure139-generators-spectra/1", "amendment_sha256": PINS[HERE/"FIVE-TRUTHS-AMENDMENT-2.md"], "projection_sha256": projection_sha256, "permission": line,
           "check_135": check, "truths": {g: whole(r, views, start) for g, r in runs.items()}, "gibuu_below_10": {S: one_spectrum(cut, S, views[S], start) for S in SPECTRA}}
    res["note"] = for_the_note(res["truths"])
    res["inputs_sha256"] = files
    res["code_sha256"] = {p.name: digest(p.read_bytes()) for p in (Path(__file__).resolve(), GRADES)}
    return res


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    sub = ap.add_subparsers(dest="what", required=True)
    for name in ("check", "read"):
        p = sub.add_parser(name, allow_abbrev=False)
        for option in ("--closure-root", "--out") + (("--half-dir", "--shift-records") if name == "read" else ()):
            p.add_argument(option, type=Path, required=True)
        if name == "read":
            for new in ("--scaled", "--unscaled"):
                p.add_argument(new, type=Path, required=True)
                p.add_argument(new + "-sha256", required=True)
    a = ap.parse_args()
    try:
        need(not a.out.exists(), "--out exists")
        data = pinned()
        done = check_135(a.closure_root, data)
        if a.what == "check":
            a.out.write_text(f"135 MeV check: {done} numbers agree\n")
            print("135 MeV check passed")
            return 0
        rg = grading_program()
        line, files, want, graded = permitted(rg, data, a.shift_records)
        today = json.loads(data[PROJECTION])["views"]
        scaled = new_views("scaled", a.scaled, a.scaled_sha256, today)         # all of this before the 80 files are opened
        unscaled = new_views("unscaled", a.unscaled, a.unscaled_sha256, today)
        only_the_scaling(scaled, unscaled)
        runs, cut = read_80(rg, a.half_dir, files, want, graded)
        start = {S: np.mean([t[S] for _, t in runs["mnvtune_v1"]], 0) for S in SPECTRA}
        results = {name: count(views, used, runs, cut, start, line, done, files) for name, views, used in
                   (("result", today, PINS[PROJECTION]), ("result-scaled", scaled, a.scaled_sha256), ("result-unscaled", unscaled, a.unscaled_sha256))}
        part = a.out.with_name(a.out.name + ".partial")
        part.mkdir()
        try:
            for name, res in results.items():
                (part/f"{name}.json").write_text(json.dumps(res, indent=1, allow_nan=False) + "\n")
                (part/f"{name}.txt").write_text(as_text(res))
            part.rename(a.out)
        finally:
            shutil.rmtree(part, ignore_errors=True)
    except Exception as e:                                         # never a traceback: its text could hold a number of the result
        told = isinstance(e, Stop) or type(e).__name__ == "Refusal"
        print(f"STOP: {e if told else 'unexpected ' + type(e).__name__}", file=sys.stderr)
        return 2
    print("done:", *(f"{digest((a.out/n).read_bytes())}  {n}" for n in (f"{r}.{end}" for r in results for end in ("json", "txt"))), sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
