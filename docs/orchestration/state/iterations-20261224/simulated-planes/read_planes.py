#!/usr/bin/env python3
"""Which scintillator planes do the simulation files have, 1.99 or 2.03 g/cm2? Rules: PLANES-RULES.md beside this file (sha256 below).

    python -I read_planes.py CONFIG.json OUT_FOLDER            OUT_FOLDER must not exist

CONFIG.json: {"root": folder of the event files, "list": ANATUPLE-SHA256.tsv, "list_sha256": ..., "paths": event-paths.txt, "workers": 12, "max_node_hours": 0.1}
Opens 12 simulation files, the middle run of each playlist and exactly the files named in event-paths.txt, with O_RDONLY | O_NOATIME, and compares size and access time. No data file.
Writes OUT_FOLDER/result.json: sums and readings per file, no event, no step. The log holds steps, times and numbers of files, and of an error only its kind.
Exit: 0 finished (also "can't tell" and "the measure doesn't work"), 3 too slow, 4 an error.
"""
import hashlib, json, os, re, sys, time
from multiprocessing import get_context
import numpy as np

RULES_SHA = "8f9faefd30080a4b7150413dd033ea2e931f26fdc56b4d40a301a3446d3a453a"
LIGHT, HEAVY, WORKS = (1.970, 2.000), (2.012, 2.045), (1.90, 2.10)      # g/cm2 per plane
ECAL, ECAL_NEED = (4.05, 4.50), 100
NEED, ERR, CORR, AGREE = 300, .004, .98, .004
Z = (6041.29, 8358.91)                                                   # mm: MINERvA's tracker, 50 mm inside its ends
APOTHEM, MASS, KIN, DE = 750., 939.565, 100., .1                         # mm, MeV
MODULES, MODULES_ECAL, EVENTS, CHUNK = 5, 3, 3000, 500
REGULAR, SAME, VIEWS = .02, .001, {1: 2, 2: 4, 3: 4}                      # X, U, V: every second, fourth, fourth plane
T = "truth_hadronReweight"
STEP = tuple(T + k for k in ("PosX", "PosY", "PosZ", "InitialE", "FinalE", "ColumnarDensity", "TrackID"))
HITS = ("cluster_z", "cluster_view", "cluster_subdet")
WANT = STEP + (T + "PDG",) + HITS


class Stop(Exception):
    """a reason in plain words, without a value from an event file"""


def hexagon(x, y):
    """MINERvA's IsInHexagon: two flat sides at x = +-apothem"""
    x, y, side = np.abs(x), np.abs(y), 2 * APOTHEM / 3 ** .5
    return (x < APOTHEM) & (y < side - x * side / 2 / APOTHEM)


def steps(ev):
    """start, end (mm), material (g/cm2) of every neutron step that ends where the same neutron's next step starts, without a collision inside"""
    out = []
    for i in range(len(ev["cluster_z"])):
        x, y, z, e0, e1, m, t = (np.asarray(ev[k][i], float) for k in STEP)
        pdg = np.asarray(ev[T + "PDG"][i])
        if len({len(a) for a in (x, y, z, e0, e1, m, t)}) != 1:
            raise Stop("the lists of one event have different lengths")
        if len(x) < 2:
            continue
        t = t.astype(int)
        good = (t >= 0) & (t < len(pdg))
        good[good] = pdg[t[good]] == 2112
        k = np.flatnonzero(good[:-1] & (t[:-1] == t[1:]) & (e0[:-1] - MASS > KIN) & (np.abs(e1[:-1] - e0[:-1]) < DE) & (np.abs(e0[1:] - e1[:-1]) < DE) & (m[:-1] > 0) & hexagon(x[:-1], y[:-1]) & hexagon(x[1:], y[1:]))
        out.append(np.column_stack([z[k], z[k + 1], np.sqrt((x[k + 1] - x[k]) ** 2 + (y[k + 1] - y[k]) ** 2 + (z[k + 1] - z[k]) ** 2), m[k]]))
    return np.concatenate(out) if out else np.zeros((0, 4))


def spacing(z, view, uv=True):
    """(mean distance of two neighboring planes in mm, from the X planes; their positions); (None, None) if a plane is missing or too many, in X, U or V (uv=False: only X is looked at)"""
    got = {}
    for v, every in VIEWS.items():
        if v != 1 and not uv:
            continue
        p = np.unique(np.round(z[view == v], 2))
        if len(p) < 4:
            return None, None
        p = p[np.concatenate([[True], np.diff(p) > 1])]                  # one value per plane
        if len(p) < 4 or np.any(np.abs(np.diff(p) / np.median(np.diff(p)) - 1) > REGULAR):
            return None, None
        got[v] = float((p[-1] - p[0]) / (len(p) - 1) / every), p
    if any(abs(s / got[1][0] - 1) > SAME for s, _ in got.values()):
        return None, None
    return got[1]


def fit(s, pitch):
    """A = slope x spacing; s: distance in cm, material"""
    x, y, p = s[:, 0], s[:, 1], pitch / 10
    n, dx = len(x), x - x.mean()
    b = float((dx * y).sum() / (dx ** 2).sum())
    r = y - y.mean() - b * dx
    order = np.argsort(x, kind="stable")
    half = [float(y[k].sum() / x[k].sum() * p) for k in (order[:n // 2], order[n // 2:])]
    return {"A": b * p, "error": float(np.sqrt((r ** 2).sum() / (n - 2) / (dx ** 2).sum()) * p), "from the ratio": float(y.sum() / x.sum() * p), "short half, long half": half, "correlation": float(np.corrcoef(x, y)[0, 1])}


def reading(r):
    """(reading, why)"""
    if r["steps"] < NEED:
        return "can't tell", "too few steps"
    a, f = r["A"], r
    if not WORKS[0] <= a <= WORKS[1]:
        return "the measure doesn't work", "A is far from both planes"
    if f["correlation"] < CORR:
        return "the measure doesn't work", "material doesn't follow distance"
    if abs(f["from the ratio"] / a - 1) > AGREE or abs(f["short half, long half"][0] / f["short half, long half"][1] - 1) > AGREE:
        return "the measure doesn't work", "ratio or halves differ"
    if f["error"] > ERR:
        return "can't tell", "error too large"
    for word, (lo, hi) in (("lighter", LIGHT), ("heavier", HEAVY)):
        if lo <= a <= hi:
            return word, None
    return "can't tell", "between or beside the two planes"


def answer(files, ecal):
    """from the readings of all files and the control in the ECAL"""
    got = {r["reading"] for r in files}
    if "the measure doesn't work" in got:
        return "the measure doesn't work", "a file failed a control"
    if ecal["steps"] < ECAL_NEED:
        return "can't tell", "the control in the ECAL has too few steps"
    if not ECAL[0] <= ecal["A"] <= ECAL[1]:
        return "the measure doesn't work", "the ECAL doesn't give plane plus lead"
    if {"lighter", "heavier"} <= got:
        return "mixed", None
    return (got.pop(), None) if len(got) == 1 else ("can't tell", "not all files have a reading")


def read_file(job):
    import uproot
    t0, still = time.monotonic(), None
    r = {k: job[k] for k in ("playlist", "run")} | {"name": os.path.basename(job["path"])}
    try:
        fd = os.open(job["path"], os.O_RDONLY | os.O_NOATIME)
        still, st = os.dup(fd), os.fstat(fd)
        with os.fdopen(fd, "rb") as f:
            if st.st_size != job["size"]:
                raise Stop("size differs from the list")
            with uproot.open(f) as u:
                t = u["MasterAnaDev"]
                if not set(WANT) <= set(t.keys(recursive=False)):
                    raise Stop("a variable is not in the file")
                N, S, C = min(int(t.num_entries), EVENTS), [], {2: [], 3: []}
                for at in range(0, N, CHUNK):
                    ev = {k: t[k].array(library="np", entry_start=at, entry_stop=min(N, at + CHUNK)) for k in WANT}
                    S.append(steps(ev))
                    if any(len({len(ev[k][i]) for k in HITS}) != 1 for i in range(len(ev["cluster_z"]))):
                        raise Stop("the lists of one event have different lengths")
                    z, v, d = (np.concatenate(ev[k]).astype(float) for k in HITS)
                    for k in C:
                        C[k].append(np.unique(np.column_stack([np.round(z, 2), v])[d == k], axis=0))
        if os.fstat(still).st_atime_ns != st.st_atime_ns:
            raise Stop("the access time changed")
        s = np.concatenate(S) if S else np.zeros((0, 4))
        h, k = (np.concatenate(C[j] or [np.zeros((0, 2))]) for j in (2, 3))
        h = h[(h[:, 0] >= Z[0]) & (h[:, 0] <= Z[1])]
        p, _ = spacing(h[:, 0], h[:, 1])
        q, planes = spacing(k[:, 0], k[:, 1], uv=False)
        if p is None or q is None:                                       # a control of the rules: no reading, but no stop
            return r | {"events": N, "steps": 0, "reading": "the measure doesn't work", "why": "the planes can't be counted" if p is None else "the planes of the ECAL can't be counted", "seconds": time.monotonic() - t0}
        inside = lambda lo, hi, n, d: (np.minimum(s[:, 0], s[:, 1]) >= lo) & (np.maximum(s[:, 0], s[:, 1]) <= hi) & (np.abs(s[:, 1] - s[:, 0]) >= n * 2 * d)
        a, e = (np.column_stack([s[k, 2] / 10, s[k, 3]]) for k in (inside(*Z, MODULES, p), inside(planes[0], planes[-1], MODULES_ECAL, q)))
        r |= {"events": N, "steps": len(a), "spacing of the planes, mm": p, "ecal": (e, q)}
        if len(a) > 2:
            r |= fit(a, p)
        r["reading"], r["why"] = reading(r)
    except Stop as x:
        r["error in"] = str(x)
    except Exception as x:                                               # its text could hold a value: only its kind goes out
        r["error in"] = type(x).__name__
    finally:
        if still is not None:
            os.close(still)
    r["seconds"] = time.monotonic() - t0
    return r


def the_files(c):
    """the middle run of each playlist, as in the check of the energy constants"""
    b = open(c["list"], "rb").read()
    if hashlib.sha256(b).hexdigest() != c["list_sha256"]:
        raise Stop("the list of files has another sha256")
    lists = {}
    for l in b.decode().splitlines()[1:]:
        _, size, _, path = l.split("\t")
        g = re.fullmatch(r"MC/StandardMC/Playlist1([A-P])/MasterAnaDev_mc_AnaTuple_run(\d+)_Playlist\.root", path)
        if g:
            lists.setdefault("1" + g[1], []).append({"path": os.path.join(c["root"], path), "size": int(size), "run": int(g[2]), "playlist": "1" + g[1]})
    if len(lists) != 12:
        raise Stop("the list doesn't hold 12 playlists")
    out = [sorted(v, key=lambda j: j["run"])[len(v) // 2] for _, v in sorted(lists.items())]
    if sorted(j["path"] for j in out) != sorted(open(c["paths"]).read().splitlines()):
        raise Stop("event-paths.txt doesn't name the 12 middle runs")
    return out


def say(text):
    print(time.strftime("%H:%M:%SZ ", time.gmtime()) + text, flush=True)


def run(c):
    t0, jobs = time.monotonic(), the_files(c)
    jobs.sort(key=lambda j: j["size"])
    with get_context("spawn").Pool(c["workers"]) as pool:
        def go(js):
            rs = pool.map(read_file, js, chunksize=1)
            bad = [r for r in rs if "error in" in r]
            if bad:
                raise Stop(f"{len(bad)} files with an error, the first: {bad[0]['name']}: {bad[0]['error in']}")
            return rs
        first = go(jobs[:1])
        hours = (time.monotonic() - t0 + first[0]["seconds"] * 2 * -(-11 // c["workers"])) / 3600        # twice the time, for larger files
        say(f"first file: {first[0]['seconds']:.1f} s, {hours:.3f} node-hours expected in all")
        if hours > c["max_node_hours"]:
            raise TimeoutError
        rs = sorted(first + go(jobs[1:]), key=lambda r: r["playlist"])
    on = [r["ecal"] for r in rs if "ecal" in r]
    e, q = (np.concatenate([x[0] for x in on]), float(np.mean([x[1] for x in on]))) if on else (np.zeros((0, 2)), None)
    ecal = {"steps": len(e), "spacing of the planes, mm": q} | (fit(e, q) if len(e) > 2 else {})
    word, why = answer(rs, ecal)
    say(f"{len(rs)} files read")
    return {"schema": "science-planes/1", "rules_sha256": RULES_SHA, "program_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(), "list_sha256": c["list_sha256"],
            "answer": word, "why": why, "files": [{k: v for k, v in r.items() if k not in ("ecal", "seconds")} for r in rs], "ECAL, all files": ecal}


def main(argv):
    if len(argv) != 2:
        print("wrong call: CONFIG.json OUT_FOLDER")
        return 4
    try:
        c = json.load(open(argv[0]))
        os.mkdir(argv[1])
        res = run(c)
        with open(os.path.join(argv[1], "result.json"), "x") as f:
            json.dump(res, f, indent=1)
    except TimeoutError:
        say("STOP: more than the allowed node-hours expected")
        return 3
    except Stop as e:
        say("STOP: " + str(e))
        return 4
    except Exception as e:
        say("STOP: " + type(e).__name__)
        return 4
    say("finished; the answer is in result.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
