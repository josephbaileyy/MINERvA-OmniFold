#!/usr/bin/env python3
"""Measured against simulated events: do both carry the same energy constants? The rules' sha256 is given in the configuration.

    python -I compare_constants.py CONFIG.json OUT_FOLDER          OUT_FOLDER must not exist

CONFIG.json: {"root", "list", "list_sha256", "data_files", "workers", "max_node_hours": as for read_constants.py; "rules_sha256": ..., "reference": result.json of the first job, "reference_sha256": ...}

Order: one measured file for the time only; the simulated files of the first job; what varies in three of them; four controls; only then the measured files.
Uses read_constants.py (the first job's program, unchanged) for the list, for opening files without touching their access time, and for the choice of deposits.
OUT_FOLDER gets result.json. The printed log holds steps, numbers of files and times, no ratio and not which number was used.
Exit: 0 finished (also when a control stopped it before the measured files), 3 too slow, 4 an error.
"""
import hashlib, importlib.util, itertools, json, os, sys, time
from multiprocessing import get_context
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FIRST_PROGRAM = "2f11e7c48d93c8353d26540ee92bacc88e4d28058eedd3ef3a4c6f2933051af9"
if hashlib.sha256(open(os.path.join(HERE, "read_constants.py"), "rb").read()).hexdigest() != FIRST_PROGRAM:
    sys.exit("STOP read_constants.py: another sha256")
_s = importlib.util.spec_from_file_location("read_constants", os.path.join(HERE, "read_constants.py"))
rc = importlib.util.module_from_spec(_s)
sys.modules["read_constants"] = rc
_s.loader.exec_module(rc)

PARTS, NEED, Stop, say = rc.PARTS, rc.NEED, rc.Stop, rc.say
EVENTS, HALF = 300, 150
WINDOW, SHARED, SAME, HOLDS = 1e-6, .05, 1e-5, .90                       # commonest value; "there is a shared value"; "explained"
LIMIT, SHAPE, STEADY, AGREE, MANY = .002, .01, .001, .0005, .10
EXPECTED = {"data's constants": [tuple(a / b for a, b in zip(rc.CONST["data"][:2] + (h,), rc.CONST["simulation"])) for h in rc.HCAL_DATA], "simulation's constants": [(1., 1., 1.)]}
LOOK = ("1A", "1L", "1P")                                               # part 1: the first run of each
FIELDS = ("cluster_pos", "cluster_z", "cluster_view", "cluster_energy", "cluster_time", "cluster_isMuontrack")
SMALL, COVER = 20, .5                                                   # deposits in a group; share of the deposits that groups of this size have to hold
EPS = 1e-12


# ---------- one part of one file
def commonest(r):
    """(value, share): the window of relative width 1e-6 with the most deposits, the lowest if several hold as many; its middle deposit"""
    r = np.sort(np.asarray(r, float))
    n = np.searchsorted(r, r * (1 + WINDOW), side="right") - np.arange(len(r))
    i = int(np.argmax(n))
    return float(r[i + (n[i] - 1) // 2]), float(n[i] / len(r)), (r[i], r[i] * (1 + WINDOW))


def ten(r):
    out, left, n = [], np.asarray(r, float), len(r)
    while len(left) and len(out) < 10:
        v, s, (a, b) = commonest(left)
        out.append([v, s * len(left) / n])
        left = left[(left < a) | (left > b)]
    return out


def groups(name, x):
    """the group of each deposit in one variable"""
    if name == "cluster_pos":
        return np.floor(x / 40).astype(int)                             # mm
    if name in ("cluster_energy", "cluster_time"):
        return np.searchsorted(np.quantile(x, np.arange(1, 10) / 10), x)  # ten with equally many
    return np.unique(x, return_inverse=True)[1].reshape(-1)             # every value: a plane (its z), a view, on or off the muon track


def explained(r, fields):
    """for every variable and pair: [share of the deposits that lie in groups of at least 20, share of these within 0.2% of their group's median]"""
    g, out = {k: groups(k, np.asarray(v, float)) for k, v in fields.items()}, {}
    for names in [c for n in (1, 2) for c in itertools.combinations(g, n)]:
        key = np.unique(np.column_stack([g[k] for k in names]), axis=0, return_inverse=True)[1].reshape(-1)
        order = np.argsort(key, kind="stable")
        inside = near = 0
        for x in np.split(r[order], np.flatnonzero(np.diff(key[order])) + 1):
            if len(x) >= SMALL:
                inside += len(x)
                near += int((np.abs(x / np.median(x) - 1) <= LIMIT).sum())
        out[" and ".join(names)] = [inside / len(r), near / inside if inside else 0.]
    return out


def summary(r, first):
    q = np.percentile(r, (50, 16, 84))
    v, s, _ = commonest(r)
    return {"median": float(q[0]), "p16": float(q[1]), "p84": float(q[2]), "value": v, "share": s, "halves": [float(np.median(x)) if len(x) else 0. for x in (r[first], r[~first])]}


# ---------- one file
def read_file(job):
    """job["kind"]: "time" reads the same columns and calculates nothing; "look" adds part 1; "compare" the summary only"""
    import uproot
    t0 = time.monotonic()
    out = {"name": os.path.basename(job["path"]), "playlist": job["playlist"], "run": job["run"], "state": "read"}
    still = None
    try:
        f, still, atime = rc.open_quietly(job["path"], job["size"])
        with f, uproot.open(f) as u:
            here = "MasterAnaDev" in {k.split(";")[0] for k in u.keys(recursive=False)}
            t = u["MasterAnaDev"] if here else None
            have = set(t.keys(recursive=False)) if here else set()
            if not set(rc.MUST) <= have:
                out.update(state="not in the file", events=0)
            else:
                want = set(rc.MUST) | (set(FIELDS) & have if job["kind"] == "look" else set())
                N = min(EVENTS, int(t.num_entries))
                ev = {k: t[k].array(library="np", entry_start=0, entry_stop=N) for k in sorted(want)}
                out["events"] = N
        if os.fstat(still).st_atime_ns != atime:
            raise Stop("the access time changed")
        if out["state"] == "read" and job["kind"] != "time":
            size = [len(x) for x in ev["cluster_energy"]]
            if any([len(x) for x in v] != size for v in ev.values()):
                raise Stop("columns of different length")
            number = np.repeat(np.arange(N), size)
            a = {k: np.concatenate(v).astype(float) if N else np.zeros(0) for k, v in ev.items()}
            e, c = a["cluster_energy"], a["cluster_ecalo"]
            ok = (e > rc.E_MIN) & (np.abs(a["cluster_pos"]) < rc.POS_MAX) & np.isfinite(c) & (c > 0)
            on = [ok & (a["cluster_subdet"] == d) for d in rc.SUBDET]
            out["deposits"] = [int(k.sum()) for k in on]
            if any(n < m for n, m in zip(out["deposits"], NEED)):
                out["state"] = "too few deposits"
            else:
                R = [c[k] / e[k] for k in on]
                out["parts"] = [summary(r, number[k] < HALF) for r, k in zip(R, on)]
                if job["kind"] == "look":
                    out["look"] = [{"the ten commonest": ten(r), "share within 0.2% of the median": float((np.abs(r / np.median(r) - 1) <= LIMIT).mean()),
                                    "with variables fixed": explained(r, {n: a[n][k] for n in FIELDS if n in a})} for r, k in zip(R, on)]
    except Stop as x:
        out.update(state="error", why=str(x))
    except Exception as x:                                              # its text could hold a value: only its kind goes out
        out.update(state="error", why=type(x).__name__)
    finally:
        if still is not None:
            os.close(still)
    out["seconds"] = time.monotonic() - t0
    return out


# ---------- readings
def get(f, key):
    return np.array([p[key] for p in f["parts"]])


def steady(f):
    """the medians of the first and the next 150 events agree within 0.1%, per part"""
    h = get(f, "halves")
    return (h > 0).all(1) & (np.abs(h[:, 1] / np.where(h[:, 0] > 0, h[:, 0], 1) - 1) <= STEADY + EPS)


def is_shared(sims):
    """part 1: one commonest value in all the simulated files, with at least 5% of the deposits, in every part"""
    v, s = np.array([get(f, "value") for f in sims]), np.array([get(f, "share") for f in sims])
    return bool((s >= SHARED).all() and (v.max(0) / v.min(0) - 1 <= SAME + EPS).all())


def is_explained(looks):
    """the variables, or pairs, that explain the ratio in every part of all three files"""
    good = [set(k for k, (cover, near) in p["with variables fixed"].items() if cover >= COVER and near >= HOLDS) for f in looks for p in f["look"]]
    return sorted(set.intersection(*good))


def has_value(f):
    return bool((get(f, "share") >= SHARED).all())


def expected(q):
    """the list whose three numbers q reaches within 0.2%, or 'neither'"""
    for name, rows in EXPECTED.items():
        if any(all(abs(a / b - 1) <= LIMIT + EPS for a, b in zip(q, row)) for row in rows):
            return name
    return "neither"


def outcome(f, sim, way):
    """one file against its playlist's simulation. sim: number_of() its files"""
    if f["state"] != "read":
        return f["state"]
    if way == "A":
        return expected(get(f, "value") / sim["value"]) if has_value(f) else "can't be told"
    if not steady(f).all():
        return "too few deposits"
    q = {k: get(f, k) / sim[k] for k in ("median", "p16", "p84")}
    if not sim["steady"] or any((np.abs(q[k] / q["median"] - 1) > SHAPE + EPS).any() for k in ("p16", "p84")):
        return "can't be told"
    return expected(q["median"])


def of_playlist(files):
    """files with an outcome have to be at least 90% of ALL files of the playlist"""
    count = {}
    for f in files:
        count.setdefault(f["outcome"], []).append(f["run"])
    good = [k for k in count if k in EXPECTED or k == "neither"]
    n = sum(len(count[k]) for k in good)
    answer = "can't be told" if n < (1 - MANY) * len(files) - EPS else good[0] if len(good) == 1 else "mixed"
    return {"answer": answer, "files": {k: {"number": len(v), "first run": min(v), "last run": max(v)} for k, v in sorted(count.items())}}


def number_of(sims):
    """the simulation's numbers of one playlist: the middle one of its files' numbers. Files with unsteady medians are left out if a steady one is there"""
    good = [f for f in sims if steady(f).all()]
    return {**{k: np.median([get(f, k) for f in good or sims], 0) for k in ("value", "median", "p16", "p84")}, "steady": bool(good)}


def times(f, factor):
    """control 4: the file with its ratios multiplied, part by part"""
    return {**f, "parts": [{k: (v if k == "share" else [x * c for x in v] if k == "halves" else v * c) for k, v in p.items()} for p, c in zip(f["parts"], factor)]}


def controls(sims, old, sim, way):
    """{number: (passed, what is stored)}; sims: the simulated files that were read"""
    out = {}
    off = [np.abs(get(f, "median") / np.array(old[f["name"]]) - 1).max() for f in sims]
    out[1] = max(off) <= AGREE + EPS, {"largest difference from the first job": float(max(off))}
    fine = {f["name"]: steady(f) for f in sims}
    spread = lambda v: float(max(v) / min(v) - 1) if len(v) > 1 else 0.
    inside = {p: [spread([get(f, "median")[i] for f in sims if f["playlist"] == p and fine[f["name"]][i]]) for i in range(3)] for p in sim}
    between = [spread([sim[p]["median"][i] for p in sim if sim[p]["steady"]]) for i in range(3)]
    out[2] = max(max(v) for v in inside.values()) <= AGREE + EPS and max(between) <= AGREE + EPS, {"largest difference inside a playlist": inside, "between playlists": between}
    bad = sorted(n for n, v in fine.items() if not v.all())
    out[3] = len(bad) <= MANY * len(sims) + EPS, {"files whose halves differ by more than 0.1%": bad}
    w, wrong = {"data's constants": EXPECTED["data's constants"][0], "neither": (.99, .99, .99), "neither, tracker only": (EXPECTED["data's constants"][0][0], 1., 1.), "simulation's constants": (1., 1., 1.)}, []
    for f in sims:
        if way == "B" and not (fine[f["name"]].all() and sim[f["playlist"]]["steady"]) or way == "A" and not has_value(f):
            continue
        wrong += [[f["name"], k] for k, c in w.items() if outcome(times(f, c), sim[f["playlist"]], way) != k.split(",")[0]]
    out[4] = not wrong, {"planted cases with another outcome": wrong}
    return out


# ---------- the run
def reference(c):
    b = open(c["reference"], "rb").read()
    if hashlib.sha256(b).hexdigest() != c["reference_sha256"]:
        raise Stop("the first job's result has another sha256")
    read = [f for f in json.loads(b)["simulation files"] if f["state"] == "read"]
    return {f["name"]: f["R"] for f in read}, {f["name"]: f.get("deposits") for f in read}


def slim(f):
    return {k: f[k] for k in ("name", "playlist", "run", "state", "events", "deposits", "parts", "outcome", "with the other number") if k in f}


def run(c):
    start, files, (old, counted) = time.monotonic(), rc.the_list(c), reference(c)
    everything = [f for v in files["simulation"].values() for f in v if os.path.basename(f["path"]) in old]
    if len(everything) != len(old) or {f["playlist"] for f in everything} != set(files["simulation"]):
        raise Stop("the first job's simulated files aren't in the list, or a playlist has none")
    first = {p: min((f for f in everything if f["playlist"] == p), key=lambda f: f["run"])["run"] for p in LOOK}
    data = sorted((f for v in files["data"].values() for f in v), key=lambda f: -f["size"])
    res = {"schema": "science-constants/2", "rules_sha256": c["rules_sha256"], "program_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(), "list_sha256": c["list_sha256"], "reference_sha256": c["reference_sha256"], "parts": PARTS}
    with get_context("spawn").Pool(c["workers"], maxtasksperchild=50) as pool:
        go = lambda js, kind: rc.no_errors(pool.map(read_file, [{**j, "kind": kind} for j in js], chunksize=1))
        trial = go(data[:1], "time")[0]
        say(f"trial: a measured file of {data[0]['size'] / 1e9:.2f} GB, {trial['events']} events read, nothing calculated")
        rc.in_time(trial["seconds"], len(data) + len(everything), c, time.monotonic() - start, "measured")
        look = [f for f in everything if f["playlist"] in LOOK and f["run"] == first[f["playlist"]]]
        looks = go(look, "look")
        sims = go([f for f in everything if f not in look], "compare") + looks
        say(f"simulation: {len(sims)} files read")
        if any(f["state"] != "read" for f in sims):
            raise Stop("a simulated file of the first job has too few deposits now")
        sims.sort(key=lambda f: (f["playlist"], f["run"]))
        way = "A" if is_shared(sims) else "B"
        res["part 1"] = {"a shared value": way == "A", "explained by": is_explained(looks), "files": [{"name": f["name"], "parts": f["look"]} for f in looks]}
        sim = {p: number_of([f for f in sims if f["playlist"] == p]) for p in files["simulation"]}
        res["simulated files with another number of deposits than in the first job"] = {f["name"]: [counted[f["name"]], f["deposits"]] for f in sims if f["deposits"] != counted[f["name"]]}      # printed only
        res["simulation"], res["simulation files"] = {p: {k: np.asarray(v).tolist() for k, v in s.items()} for p, s in sim.items()}, [slim(f) for f in sims]
        # B has to work too, because the measured files can send the job there
        ctl = {w: controls(sims, old, sim, w) for w in ("AB" if way == "A" else "B")}
        res["controls"] = {w: {str(k): {"passed": bool(a), **b} for k, (a, b) in v.items()} for w, v in ctl.items()}
        if not all(a for v in ctl.values() for a, _ in v.values()):
            res["stopped"] = "a control failed; no ratio of a measured file was calculated"
            say("stopped before the measured files")
            return res
        got = go(data, "compare")
        say(f"measured: {len(got)} files read")
    enough = [f for f in got if f["state"] == "read"]
    if way == "A" and sum(not has_value(f) for f in enough) > MANY * len(enough) + EPS:
        way = "B"
    res["the number used"] = {"A": "shared value", "B": "median"}[way]
    for f in got:
        f["outcome"], f["with the other number"] = (outcome(f, sim[f["playlist"]], w) for w in (way, "AB".replace(way, "")))
    got.sort(key=lambda f: (f["playlist"], f["run"]))
    res["measured files"] = [slim(f) for f in got]
    res["playlists"] = {}
    for p in sorted(files["data"]):
        v = [f for f in got if f["playlist"] == p]
        ok = [f for f in v if f["state"] == "read"]
        res["playlists"][p] = {**of_playlist(v), "measured over simulated, middle file": {k: (np.median([get(f, k) for f in ok], 0) / sim[p][k]).tolist() for k in ("value", "median", "p16", "p84")} if ok else None}
    return res


def main(argv):
    if len(argv) != 2:
        print("wrong call: CONFIG.json OUT_FOLDER")
        return 4
    c = json.load(open(argv[0]))
    os.mkdir(argv[1])
    try:
        res = run(c)
    except TimeoutError:
        say("STOP: more than the allowed node-hours expected")
        return 3
    except Stop as e:
        say("STOP: " + str(e))
        return 4
    except Exception as e:
        say("STOP: " + type(e).__name__)
        return 4
    with open(os.path.join(argv[1], "result.json"), "x") as f:
        json.dump(res, f, indent=1)
    say("finished; the answer is in result.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
