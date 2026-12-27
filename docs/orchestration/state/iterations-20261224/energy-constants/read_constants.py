#!/usr/bin/env python3
"""Which list of energy constants do the event files carry, the data's or the simulation's? Rules: RULES.md and RULES-ADDITION-1.md beside this file (sha256 below).

    python -I read_constants.py CONFIG.json OUT_FOLDER          OUT_FOLDER must not exist

CONFIG.json: {"root": folder of the event files, "list": ANATUPLE-SHA256.tsv, "list_sha256": ..., "data_files": 1818, "workers": 64, "max_node_hours": 0.5}

Order: three simulation files per playlist; their control; only then the data files. An event file is opened with O_RDONLY | O_NOATIME, and its size and access time are compared.
OUT_FOLDER gets result.json (what section 6 of the rules allows) and q0-table.json (made from simulated events only, five averaged per line).
The printed log holds steps, numbers of files and times. It shows whether the data were read, so whether the control passed,
but not which constants the data carry. No energy, no event, and of an error only its kind.
Exit: 0 finished (also when the rules stopped it before the data), 3 too slow, 4 an error.
"""
import hashlib, json, math, os, re, sys, time
from multiprocessing import get_context
import numpy as np

RULES_SHA = "3ff74afec93a133566ba01225d1554e29d814d91e0247d258c7b13f3a400cff4"
ADDITION_SHA = "527d561c89a1d4d043262691d66aeaa24d36dbcb457b5a074173cefe7506029b"
PARTS = ("tracker", "ECAL", "HCAL")
CONST = {"data": (1.197, 1.998, 10.411), "simulation": (1.222, 2.013, 10.314)}
HCAL_DATA = (10.411, 10.441)                # addition 1: the public list and three theses disagree
SUBDET = (2, 3, 4)
NEED = (300, 50, 50)
NEAR, SHARE_A, SHARE_B, POINTS = .002, .90, .50, .10
FIRST, MOST = 300, 3000                    # events
E_MIN, POS_MAX = 1.0, 700.0                # MeV, mm
LINK_MIN, LINK_SHARE, OUTCOMES = 100, .90, .90
SPARE, GROUP = 5, 5
MUST = ("cluster_ecalo", "cluster_energy", "cluster_subdet", "cluster_pos")
EAVAIL = ("cluster_isMuontrack", "blob_recoil_E_tracker", "blob_recoil_E_ecal", "blob_recoil_nClus_tracker", "blob_recoil_nClus_ecal")
SUM = ("MasterAnaDev_recoil_passivecorrected", "MasterAnaDev_visible_E", "blob_recoil_E_ecal", "blob_recoil_E_hcal", "blob_recoil_E_od", "blob_recoil_E_nucl")
LAST = ("MasterAnaDev_recoil_passivecorrected", "MasterAnaDev_recoil_E")
LINKS = {"E_avail, tracker": 0, "E_avail, ECAL": 1, "q0, stored sum": 0}      # and the part whose constant is expected


class Stop(Exception):
    """a reason in plain words, without a value from an event file"""


# ---------- one file
def near(r, c):
    return np.abs(r / c - 1) <= NEAR


def constants(w, R):
    """the list w; for the data's, the HCAL number that the file's R is nearer to"""
    return CONST[w] if w != "data" else CONST[w][:2] + (min(HCAL_DATA, key=lambda c: abs(R[2] / c - 1)),)


def ratios(a):
    """corrected over visible energy of the deposits that the rules allow, per part"""
    e, c, s, x = (np.asarray(a[k], float) for k in ("cluster_energy", "cluster_ecalo", "cluster_subdet", "cluster_pos"))
    ok = (e > E_MIN) & (np.abs(x) < POS_MAX) & np.isfinite(c)
    return [c[ok & (s == d)] / e[ok & (s == d)] for d in SUBDET]


def link_eavail(ev, part):
    """stored sum over the summed visible energy of the same deposits, one ratio per usable event"""
    stored, number = (("blob_recoil_E_tracker", "blob_recoil_nClus_tracker"), ("blob_recoil_E_ecal", "blob_recoil_nClus_ecal"))[part]
    out = []
    for i in range(len(ev["n"])):
        sel = (ev["cluster_subdet"][i] == SUBDET[part]) & (ev["cluster_isMuontrack"][i] == 0)
        n = int(sel.sum())
        if n and n == ev[number][i] and (np.abs(ev["cluster_pos"][i][sel]) < POS_MAX).all():
            e = float(ev["cluster_energy"][i][sel].sum())
            if e > 0:
                out.append(ev[stored][i] / e)
    return np.array(out, float)


def link_sum(ev):
    only = np.logical_and.reduce([ev[k] == 0 for k in SUM[2:]]) & (ev["MasterAnaDev_visible_E"] > 0)
    return ev["MasterAnaDev_recoil_passivecorrected"][only] / ev["MasterAnaDev_visible_E"][only]


def last_pairs(ev):
    p, q = ev[LAST[0]], ev[LAST[1]]
    ok = (p > 0) & (q > 0) & np.isfinite(p) & np.isfinite(q)
    return np.column_stack([p[ok], q[ok]])


def against(table, pairs):
    """recoil_E over the table's value, inside the table's range only"""
    x, y = table
    k = (pairs[:, 0] >= x[0]) & (pairs[:, 0] <= x[-1])
    return pairs[k, 1] / np.interp(pairs[k, 0], x, y)


def open_quietly(path, size):
    fd = os.open(path, os.O_RDONLY | os.O_NOATIME)
    st = os.fstat(fd)
    if st.st_size != size:
        os.close(fd)
        raise Stop("size differs from the list")
    return os.fdopen(fd, "rb"), os.dup(fd), st.st_atime_ns       # uproot closes the first; the second is for the look at the access time


def read_file(job):
    """everything the rules want from one file. With job["links"] only those links are read; job["table"] given: the last step of q0 is compared with it"""
    import uproot
    t0 = time.monotonic()
    r = {"name": os.path.basename(job["path"]), "playlist": job["playlist"], "run": job["run"], "state": "read"}
    still = None
    try:
        f, still, atime = open_quietly(job["path"], job["size"])
        with f:
            with uproot.open(f) as u:
                if "MasterAnaDev" not in {k.split(";")[0] for k in u.keys(recursive=False)}:
                    return {**r, "state": "not in the file", "events": 0, "seconds": time.monotonic() - t0}
                t = u["MasterAnaDev"]
                have, N = set(t.keys(recursive=False)), int(t.num_entries)
                if not set(MUST) <= have:
                    return {**r, "state": "not in the file", "events": 0, "seconds": time.monotonic() - t0}
                want, missing = set(MUST), []
                for name in job["links"]:
                    need = EAVAIL if name.startswith("E_avail") else SUM if name in LINKS else LAST
                    if set(need) <= have:
                        want |= set(need)
                    else:
                        missing.append(name)
                links = [k for k in job["links"] if k not in missing]
                R, L, P, at = [[], [], []], {k: [] for k in links}, [], 0
                while at < min(N, job["most"]):
                    to = min(N, at + FIRST, job["most"])
                    ev = {k: t[k].array(library="np", entry_start=at, entry_stop=to) for k in sorted(want)}
                    ev["n"] = range(to - at)
                    for a, b in zip(R, ratios({k: np.concatenate(ev[k]) for k in MUST})):
                        a.append(b)
                    for k in links:
                        if k in LINKS:
                            L[k].append(link_sum(ev) if k.startswith("q0") else link_eavail(ev, LINKS[k]))
                        else:
                            q = last_pairs(ev)
                            L[k].append(q if job["table"] is None else against(job["table"], q))
                    at = to
                    if all(sum(map(len, a)) >= n for a, n in zip(R, NEED)):
                        break
        if os.fstat(still).st_atime_ns != atime:
            raise Stop("the access time changed")
        R = [np.concatenate(a) if a else np.zeros(0) for a in R]
        r.update(events=at, deposits=[len(a) for a in R])
        if any(len(a) < n for a, n in zip(R, NEED)):
            r["state"] = "too few"
        else:
            q = [np.percentile(a, (50, 16, 84)) for a in R]
            r.update(R=[float(v[0]) for v in q], p16=[float(v[1]) for v in q], p84=[float(v[2]) for v in q],
                     share={w: [float(near(a, c).mean()) for a, c in zip(R, constants(w, [v[0] for v in q]))] for w in CONST})
        r["links"] = {k: np.concatenate(v) if v else None for k, v in L.items()}
        r["links missing"] = missing
    except Stop as e:
        r.update(state="error", why=str(e))
    except Exception as e:                                                   # its text could hold a value: only its kind goes out
        r.update(state="error", why=type(e).__name__)
    finally:
        if still is not None:
            os.close(still)
    r["seconds"] = time.monotonic() - t0
    return r


# ---------- readings
def reaches(r, share):
    return all(abs(m / c - 1) <= NEAR for m, c in zip(r["R"], CONST["simulation"])) and min(r["share"]["simulation"]) >= share


def version(sims):
    """A, B, or None: the job stops"""
    return "A" if all(reaches(r, SHARE_A) for r in sims) else "B" if all(reaches(r, SHARE_B) for r in sims) else None


def outcome(r, ver, average):
    for w in CONST:
        if all(abs(m / c - 1) <= NEAR for m, c in zip(r["R"], constants(w, r["R"]))):
            s = r["share"][w]
            if min(s) >= (SHARE_A if ver == "A" else SHARE_B) and (ver == "A" or all(abs(a - b) <= POINTS + 1e-12 for a, b in zip(s, average))):
                return w + "'s constants"
    return "neither"


def link_outcome(x, part):
    if x is None or len(x) < LINK_MIN:
        return "no answer"
    for w in CONST:
        if near(x, CONST[w][part]).mean() >= LINK_SHARE:
            return w + "'s constants"
    return "neither"


def last_outcome(x):
    if x is None or len(x) < LINK_MIN:
        return "no answer"
    if near(x, 1.0).mean() >= LINK_SHARE:
        return "the same scale and curve"
    return "another scale or curve" if abs(float(np.median(x)) - 1) > NEAR else "not confirmed"


def numbers(x, part=None):
    if x is None or not len(x):
        return {"events": 0}
    q = np.percentile(x, (50, 16, 84))
    d = {"events": len(x), "median": float(q[0])}
    if part is None:
        return {**d, "share within the limit": float(near(x, 1.0).mean())}
    return {**d, "p16": float(q[1]), "p84": float(q[2]), "share within the limit": {w: float(near(x, CONST[w][part]).mean()) for w in CONST}}


def make_table(pairs):
    """averages of five neighbours: the scale and the curve are straight between their knots, so averages stay on them"""
    p = pairs[np.argsort(pairs[:, 0], kind="stable")]
    n = len(p) // GROUP
    x, y = (p[:n * GROUP, k].reshape(n, GROUP).mean(1) for k in (0, 1))
    keep = np.concatenate([[True], np.diff(x) > 0]) if n else np.zeros(0, bool)
    return x[keep], y[keep]


def of_playlist(files, total):
    """answer for one playlist, and the groups if it is mixed"""
    groups = {}
    for r in files:
        groups.setdefault(r["outcome"], []).append(r["run"])
    good = {k: v for k, v in groups.items() if k.endswith("constants") or k == "neither"}
    n = sum(map(len, good.values()))
    answer = "no answer" if n < OUTCOMES * total else next(iter(good)) if len(good) == 1 else "mixed"
    return {"answer": answer, "files": {k: {"number": len(v), "first run": min(v), "last run": max(v)} for k, v in sorted(groups.items())}}


# ---------- the run
def the_list(c):
    b = open(c["list"], "rb").read()
    if hashlib.sha256(b).hexdigest() != c["list_sha256"]:
        raise Stop("the list of files has another sha256")
    out = {"data": {}, "simulation": {}}
    for l in b.decode().splitlines()[1:]:
        _, size, _, path = l.split("\t")
        g = re.fullmatch(r"(Data|MC/StandardMC)/Playlist1([A-P])/MasterAnaDev_(?:data|mc)_AnaTuple_run(\d+)_Playlist\.root", path)
        if g:
            out["data" if g[1] == "Data" else "simulation"].setdefault("1" + g[2], []).append({"path": os.path.join(c["root"], path), "size": int(size), "run": int(g[3]), "playlist": "1" + g[2]})
    for v in out.values():
        for f in v.values():
            f.sort(key=lambda j: j["run"])
    if sum(map(len, out["data"].values())) != c["data_files"] or len(out["data"]) != 12 or set(out["data"]) != set(out["simulation"]):
        raise Stop("the list doesn't hold the expected files")
    return out


def three(files):
    return [0, len(files) // 2, len(files) - 1]


def say(text):
    print(time.strftime("%H:%M:%SZ ", time.gmtime()) + text, flush=True)


def in_time(seconds, files, c, spent, what):
    """seconds: of the trial file; the whole job on one node"""
    hours = (spent + seconds * (files / c["workers"] + 1)) / 3600
    say(f"trial, {what}: {seconds:.1f} s for one file, {hours:.3f} node-hours expected in all")
    if hours > c["max_node_hours"]:
        raise TimeoutError


def no_errors(rs):
    bad = [r for r in rs if r["state"] == "error"]
    if bad:
        raise Stop(f"{len(bad)} files with an error, the first: {bad[0]['name']}: {bad[0]['why']}")
    return rs


def slim(r, *more):
    return {k: r[k] for k in ("name", "playlist", "run", "state", "events", "deposits", "R", "p16", "p84", "share") + more if k in r}


def run(c, out):
    start = time.monotonic()
    files = the_list(c)
    everything = list(LINKS) + ["q0, last step"]
    res = {"schema": "science-constants/1", "rules_sha256": RULES_SHA, "addition_sha256": ADDITION_SHA, "program_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(), "list_sha256": c["list_sha256"], "parts": PARTS}
    n_all = c["data_files"] + 3 * len(files["simulation"])
    with get_context("spawn").Pool(c["workers"], maxtasksperchild=50) as pool:
        go = lambda js: no_errors(pool.map(read_file, js, chunksize=1))
        job = lambda f: {**f, "links": everything, "table": None, "most": FIRST}
        small = min(files["simulation"], key=lambda p: len(files["simulation"][p]))
        in_time(go([job(files["simulation"][small][0])])[0]["seconds"], n_all, c, time.monotonic() - start, "simulation")
        # simulation: three per playlist, a file with too few deposits is replaced by the next run, at most five times
        chosen, asked, sims, spare = {p: three(v) for p, v in files["simulation"].items()}, [], [], dict.fromkeys(files["simulation"], SPARE)
        todo = [(p, i) for p, v in chosen.items() for i in v]
        used = {p: set(v) for p, v in chosen.items()}
        while todo:
            got, asked = go([job(files["simulation"][p][i]) for p, i in todo]), []
            for (p, i), r in zip(todo, got):
                sims.append(r)
                if r["state"] == "too few" and spare[p]:
                    free = [k for k in list(range(i + 1, len(files["simulation"][p]))) + list(range(i)) if k not in used[p]]
                    if free:
                        spare[p] -= 1
                        used[p].add(free[0])
                        asked.append((p, free[0]))
            todo = asked
        good = {p: [r for r in sims if r["playlist"] == p and r["state"] == "read"] for p in chosen}
        good = {p: v if len(v) == 3 else [] for p, v in good.items()}
        used_sims = [r for v in good.values() for r in v]
        res["simulation files"] = [slim(r) for r in sims]
        say(f"simulation: {len(sims)} files read, {sum(map(bool, good.values()))} of {len(good)} playlists have their three")
        ver = version([r for r in sims if r["state"] == "read"]) if used_sims else None
        res["version"] = ver
        if ver is None:
            res["stopped"] = "the simulation files don't give the simulation's constants, or none could be used; no data file was opened"
            return res, None
        # links in the simulation
        joined = lambda rs, k: (lambda v: np.concatenate(v) if v else None)([r["links"][k] for r in rs if r["links"].get(k) is not None])
        average = {p: np.mean([r["share"]["simulation"] for r in v], 0).tolist() for p, v in good.items() if v}
        res["links, simulation"], holds = {}, {}
        for p, v in good.items():
            x = {k: joined(v, k) for k in LINKS} if v else {}
            res["links, simulation"][p] = {k: numbers(a, LINKS[k]) for k, a in x.items()}
            holds[p] = [k for k, a in x.items() if link_outcome(a, LINKS[k]) == "simulation's constants"]
        pairs, table = joined(used_sims, "q0, last step"), None
        if pairs is not None and len(pairs) >= 2 * LINK_MIN:
            t = make_table(pairs[::2])
            x = against(t, pairs[1::2]) if len(t[0]) > 1 else np.zeros(0)
            res["q0, last step, simulation"] = {**numbers(x), "outcome": last_outcome(x)}
            table = t
            if last_outcome(x) == "the same scale and curve":
                holds = {p: h + ["q0, last step"] if good[p] else h for p, h in holds.items()}
        res["links that hold in the simulation"] = holds
        # data
        jobs = [{**f, "links": holds[p], "table": table, "most": MOST} for p, v in files["data"].items() if good[p] for f in v]
        jobs.sort(key=lambda j: -j["size"])
        first = go(jobs[:1])
        in_time(first[0]["seconds"], len(jobs), c, time.monotonic() - start, "data")
        data = first + go(jobs[1:])
        say(f"data: {len(data)} files read")
    for r in data:
        r["outcome"] = outcome(r, ver, average[r["playlist"]]) if r["state"] == "read" else r["state"]
    data.sort(key=lambda r: (r["playlist"], r["run"]))
    res["data files"] = [slim(r, "outcome") for r in data]
    res["playlists"] = {}
    for p in sorted(files["data"]):
        if not good[p]:
            res["playlists"][p] = {"answer": "no answer", "why": "no control in the simulation; its data weren't read"}
            continue
        v = [r for r in data if r["playlist"] == p]
        q = of_playlist(v, len(files["data"][p]))
        q["HCAL of the files with the data's constants"] = {str(c): sum(r["outcome"] == "data's constants" and constants("data", r["R"])[2] == c for r in v) for c in HCAL_DATA}
        q["links"] = {}
        for k in holds[p]:
            x = joined([r for r in v if "links" in r], k)
            q["links"][k] = {**numbers(x, LINKS.get(k)), "outcome": link_outcome(x, LINKS[k]) if k in LINKS else last_outcome(x)}
        res["playlists"][p] = q
    return res, table


def main(argv):
    if len(argv) != 2:
        print("wrong call: CONFIG.json OUT_FOLDER")
        return 4
    c = json.load(open(argv[0]))
    os.mkdir(argv[1])
    try:
        res, table = run(c, argv[1])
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
    with open(os.path.join(argv[1], "q0-table.json"), "x") as f:
        json.dump({"simulation only": True, "columns": list(LAST), "unit": "MeV", "averages of": GROUP, "rows": [] if table is None else np.column_stack(table).tolist()}, f)
    say("finished; the answer is in result.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
