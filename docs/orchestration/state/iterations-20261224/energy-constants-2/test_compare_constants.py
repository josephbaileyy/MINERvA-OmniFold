"""Made-up event files only, whole runs with the real command line.   PYTHON -I -B test_compare_constants.py WORK_FOLDER (must not exist) [hand]
The whole runs write 0.95 GB: WORK_FOLDER in /dev/shm, deleted afterwards. "hand": only the checks without files."""
import hashlib, importlib.util, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, awkward as ak, uproot
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); PROG = os.path.join(HERE, "compare_constants.py")
s = importlib.util.spec_from_file_location("cc", PROG); M = importlib.util.module_from_spec(s); s.loader.exec_module(M)
W = sys.argv[1]; os.mkdir(W)
D, S = M.rc.CONST["data"], M.rc.CONST["simulation"]
OLD, bad = 1_000_000_000, 0


def ok(name, c):
    global bad
    bad += not c
    print(("ok   " if c else "FAIL ") + name, flush=True)


def make(path, seed, c=S, events=320, default=.4, width=.04, wide=1.0, late=1.0, leave=(), by_plane=False, drift=0.0):
    """ratio = constant x factor: 'default' of the deposits have the factor 1, the others are spread evenly by +-width (wide: times this).
    late: factor for events from 150 on; by_plane: the factor depends on the plane only; drift: made different in every deposit"""
    r = np.random.default_rng(seed)
    n = np.array([60, 16, 16])
    sub = np.tile(np.repeat((2, 3, 4), n), events)
    e = r.exponential(12, len(sub)) + 1.2
    plane = r.integers(0, 7, len(sub))                       # the middle one holds the median
    if by_plane:
        k = 1 + .01 * (plane % 7 - 3)
    else:
        # evenly spaced, so that the medians are steady without huge files
        k = np.ones(len(sub))
        at = np.arange(len(sub)) // n.sum()
        for d in (2, 3, 4):
            for lo, hi in ((0, 150), (150, 300)):
                on = np.flatnonzero((sub == d) & (at >= lo) & (at < hi) & (r.random(len(sub)) >= default))
                k[on] = 1 + width * wide * r.permutation(np.linspace(-1, 1, len(on)))
        k[at >= 300] = 1.5                                              # events that must not be used
    k *= 1 + drift * r.uniform(-1, 1, len(sub))
    k *= np.where(np.arange(len(sub)) // n.sum() >= 150, late, 1)
    ev = np.full(events, n.sum())
    col = {"cluster_energy": e, "cluster_ecalo": e * k * np.array(c)[sub - 2], "cluster_subdet": sub, "cluster_pos": r.uniform(-650, 650, len(sub)), "cluster_isMuontrack": (r.random(len(sub)) < .2).astype(int),
           "cluster_z": 6000. + 20 * plane, "cluster_view": plane % 3 + 1, "cluster_time": r.uniform(3000, 9000, len(sub))}
    data = {a: ak.unflatten(v, ev) for a, v in col.items() if a not in leave}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with uproot.recreate(path) as f:
        f.mktree("MasterAnaDev", {a: v.type for a, v in data.items()})
        f["MasterAnaDev"].extend(data)


NOFILE = b"this file must not be opened" * 50


def world(name, sim=None, data=None, hours=.5, shift=1.0, n=4):
    """sim, data: (playlist, number) -> settings of make, or bytes. The reference holds the medians of the simulated files, times shift"""
    root, rows, seed, ref = os.path.join(W, name, "files"), ["sha256\tbytes\tmtime_utc\tpath"], 0, []
    for a, p in enumerate("ABCDEFGLMNOP"):
        for kind, first, f, m in (("MC/StandardMC", "mc", sim, 3), ("Data", "data", data, n)):
            for i in range(m):
                rel = f"{kind}/Playlist1{p}/MasterAnaDev_{first}_AnaTuple_run{a * 100 + i:08d}_Playlist.root"
                q, seed = os.path.join(root, rel), seed + 1
                k = f("1" + p, i) if f else None
                if isinstance(k, bytes):
                    os.makedirs(os.path.dirname(q), exist_ok=True); open(q, "wb").write(k)
                else:
                    make(q, seed, **{"c": S if first == "mc" else D, **(k or {})})
                os.utime(q, (OLD, OLD))
                size = os.path.getsize(q)
                rows.append(f"{'0' * 64}\t{size}\t-\t{rel}")
                if first == "mc":
                    g = M.read_file({"path": q, "size": size, "playlist": "1" + p, "run": a * 100 + i, "kind": "compare"})
                    ref.append({"name": os.path.basename(q), "state": "read", "R": [x["median"] * shift for x in g["parts"]], "deposits": [g["deposits"][0] + (a == 1 and i == 0 and name == "A")] + g["deposits"][1:]})
    ref.append({"name": "another.root", "state": "too few"})
    lst, old, cfg = (os.path.join(W, name, x) for x in ("list.tsv", "old.json", "config.json"))
    open(lst, "w").write("\n".join(rows) + "\n"); json.dump({"simulation files": ref}, open(old, "w"))
    sha = lambda x: hashlib.sha256(open(x, "rb").read()).hexdigest()
    json.dump({"root": root, "list": lst, "list_sha256": sha(lst), "data_files": 12 * n, "workers": 2, "max_node_hours": hours, "rules_sha256": "0" * 64, "reference": old, "reference_sha256": sha(old)}, open(cfg, "w"))
    return root, cfg, os.path.join(W, name, "out")


def start(cfg, out):
    p = subprocess.run([sys.executable, "-I", "-B", PROG, cfg, out], capture_output=True, text=True, timeout=600)
    f = os.path.join(out, "result.json")
    return p.returncode, p.stdout + p.stderr, json.load(open(f)) if os.path.exists(f) else None


# ---------- 1. by hand
r = np.concatenate([np.full(30, 1.25), 1.25 * (1 + 9e-7 * np.arange(1, 25)), np.linspace(1.3, 1.4, 46)])
v, sh, _ = M.commonest(r)
ok("commonest value: no chain of neighbours joins", v == 1.25 and abs(sh - .31) < 1e-9)
ok("two equal ones: the lower", M.commonest(np.array([2., 2., 3., 3.]))[0] == 2.)
t = M.ten(np.array([1., 1., 1., 2., 2., 3.]))
ok("the ten commonest, in order, each once", [(a, round(b, 3)) for a, b in t] == [(1., .5), (2., .333), (3., .167)])
x = np.repeat(np.arange(8), 50)
g = M.explained(1 + .01 * x, {"cluster_z": 100. * x, "cluster_view": x % 3})
ok("explained by the plane, not by the view", g["cluster_z"] == [1., 1.] and g["cluster_view"][1] < .9 and g["cluster_z and cluster_view"] == [1., 1.])
ok("small groups don't count", M.explained(np.arange(1., 101), {"cluster_z": np.arange(100.)})["cluster_z"] == [0., 0.])
E1, E2 = M.EXPECTED["data's constants"]
ok("expected: both HCAL numbers, 0.2% on both sides, one part alone is neither", [M.expected(q) for q in (E1, E2, [a * 1.0019 for a in E1], [a * 1.0021 for a in E1], (1, 1, 1), (E1[0], 1, 1), (E1[0], E1[1], 1), (.99, .99, .99))]
   == ["data's constants"] * 3 + ["neither", "simulation's constants", "neither", "neither", "neither"])
P = lambda names: [{"outcome": o, "run": i} for i, o in enumerate(names)]
C, S_ = "data's constants", "simulation's constants"
ok("90% of all files need an outcome", [M.of_playlist(P(x))["answer"] for x in ([C] * 9 + ["too few deposits"], [C] * 8 + ["too few deposits", "can't be told"], [C] * 9 + [S_], ["neither"] * 10, ["not in the file"] * 10)] == [C, "can't be told", "mixed", "neither", "can't be told"])

part = lambda v, m: {"value": v, "median": m, "p16": .9 * m, "p84": 1.1 * m, "share": .3, "halves": [m, m]}
F = lambda q, m: {"state": "read", "name": "x", "playlist": "1B", "run": 1, "parts": [part(a, b) for a, b in zip(q, m)]}
one_ = M.number_of([F((1, 1, 1), (1, 1, 1))])
ok("A reads the shared value, B the median, where the two differ", [M.outcome(F(E1, (1, 1, 1)), one_, w) for w in "AB"] == [C, S_] and [M.outcome(F((1, 1, 1), E1), one_, w) for w in "AB"] == [S_, C])
low = F(E1, E1); low["parts"][1]["share"] = .049
ok("A: one part without the value is enough for can't be told; B doesn't look at it", [M.outcome(low, one_, w) for w in "AB"] == ["can't be told", C])
two = F(E1, E1); two["parts"][2]["halves"] = [1., 1.0011]
ok("B: one unsteady part is enough; A doesn't look at it", [M.outcome(two, one_, w) for w in "AB"] == [C, "too few deposits"])
ok("B: no steady simulated file in the playlist", M.outcome(F(E1, E1), M.number_of([{**F((1, 1, 1), (1, 1, 1)), "parts": two["parts"]}]), "B") == "can't be told")
looks = lambda v, s: [{"parts": [{"value": a * b, "share": s} for a in (1., 2., 3.)]} for b in v]
ok("a shared value: 1e-5 and 5%", [M.is_shared(looks(v, s)) for v, s in (((1, 1, 1 + 9e-6), .05), ((1, 1, 1 + 1.1e-5), .05), ((1, 1, 1), .049))] == [True, False, False])
if sys.argv[2:] == ["hand"]:
    print("FAILED" if bad else "all passed", bad)
    sys.exit(bool(bad))

# ---------- 2. whole runs
MIX = (D[0], S[1], S[2])
cases = {"1C": {"c": S}, "1E": {"c": tuple(1.01 * x for x in D)}, "1F": {"c": MIX}, "1L": {"c": (D[0], D[1], 10.441)}, "1M": {"leave": ("cluster_ecalo",)}}
data_a = lambda p, i: {"c": S if i > 1 else D} if p == "1D" else {"wide": 1.6} if p == "1N" else {"events": 2} if (p, i) == ("1O", 1) else {"default": .02} if (p, i) == ("1P", 1) else {"late": 1.003, **no_default} if (p, i) == ("1G", 1) else cases.get(p)
no_default = {"default": 0., "width": .01}
data_b = lambda p, i: {**no_default, **({"c": S if i > 1 else D} if p == "1D" else {"wide": 3.} if p == "1N" else {"events": 2} if (p, i) == ("1O", 1) else {"late": 1.003} if (p, i) == ("1P", 1) else cases.get(p) or {})}
run = {"A": dict(data=data_a), "B": dict(sim=lambda p, i: no_default, data=data_b), "A to B": dict(data=lambda p, i: {"default": 0., "width": .0275} if i < 2 else None), "stays A": dict(data=lambda p, i: no_default if (p, i) in (("1B", 0), ("1C", 3)) else None),
       "one without": dict(sim=lambda p, i: no_default if p == "1D" else None, data=lambda p, i: {**(no_default if p == "1D" else {}), "c": S if p == "1C" else D}),
       "plane": dict(sim=lambda p, i: {"by_plane": True}, data=lambda p, i: {"by_plane": True}),
       "control 1": dict(shift=1.001, data=lambda p, i: None if i == 0 else NOFILE), "control 2": dict(sim=lambda p, i: {"c": tuple(1.001 * x for x in S)} if (p, i) == ("1E", 2) else None, data=lambda p, i: None),
       "control 3": dict(sim=lambda p, i: {**no_default, "late": 1.003} if p in ("1B", "1C") else no_default), "control 3, few": dict(sim=lambda p, i: {**no_default, "late": 1.003} if (p, i) == ("1B", 1) else no_default, data=lambda p, i: no_default),
       "slow": dict(hours=1e-7), "broken": dict(data=lambda p, i: NOFILE if (p, i) == ("1G", 1) else None), "column": dict(data=lambda p, i: {"events": 100} if (p, i) == ("1G", 1) else None)}


def one(name):
    root, cfg, out = world(name, **run[name])
    if name == "slow":                                                  # only the largest measured file may be read: the others are spoiled after the list is made
        big = max((os.path.join(d, f) for d, _, fs in os.walk(os.path.join(root, "Data")) for f in fs), key=os.path.getsize)
        for d, _, fs in os.walk(root):
            for f in fs:
                q = os.path.join(d, f)
                if q != big:
                    n = os.path.getsize(q); open(q, "wb").write(b"x" * n)
    res = start(cfg, out)
    return root, cfg, out, res


with ThreadPoolExecutor(4) as pool:
    got = dict(zip(run, pool.map(one, run)))
answers = lambda n: {p: v["answer"] for p, v in got[n][3][2]["playlists"].items()}
passed = lambda n: {w: [k for k, v in c.items() if not v["passed"]] for w, c in got[n][3][2]["controls"].items()}
for n in ("A", "B", "A to B", "stays A", "one without", "plane"):
    ok(f"{n}: ends with 0, all controls passed", got[n][3][0] == 0 and got[n][3][2] is not None and "stopped" not in got[n][3][2])
want = {"1A": C, "1B": C, "1C": S_, "1D": "mixed", "1E": "neither", "1F": "neither", "1L": C, "1M": "can't be told"}
A, B = answers("A"), answers("B")
ok("A: the planted answers", {p: A[p] for p in want} == want and got["A"][3][2]["the number used"] == "shared value")
ok("A: another spread doesn't disturb it (1N); one of four files with too few (1O) or without the value (1P) leaves the playlist open", (A["1N"], A["1O"], A["1P"]) == (C, "can't be told", "can't be told"))
ok("B: the planted answers", {p: B[p] for p in want} == want and got["B"][3][2]["the number used"] == "median")
ok("B: another spread can't be told (1N); unsteady halves are too few (1P)", "can't be told" in {f["outcome"] for f in got["B"][3][2]["measured files"] if f["playlist"] == "1N"} and (B["1N"], B["1O"], B["1P"]) == ("can't be told",) * 3 and {f["outcome"] for f in got["B"][3][2]["measured files"] if f["playlist"] == "1P"} == {C, "too few deposits"})
q = got["A to B"][3][2]
ok("half of the measured files lack the value: B for all", q["part 1"]["a shared value"] and q["the number used"] == "median" and set(answers("A to B").values()) == {C})
q = got["stays A"][3][2]
ok("2 of 48 lack it: A stays, these two can't be told", q["the number used"] == "shared value" and sum(f["outcome"] == "can't be told" for f in q["measured files"]) == 2 and answers("stays A")["1B"] == "can't be told" and answers("stays A")["1D"] == C)
q = got["one without"][3][2]
ok("a single playlist's simulated files lack the value: the median for all", not q["part 1"]["a shared value"] and q["the number used"] == "median" and answers("one without") == {p: S_ if p == "1C" else C for p in answers("one without")})
q = [got[n][3][2]["simulated files with another number of deposits than in the first job"] for n in ("A", "B")]
ok("another number of deposits than in the first job is printed", q[1] == {} and [(k[-22:], b[0] - a[0]) for k, (a, b) in q[0].items()] == [("00000100_Playlist.root", -1)])
ok("part 1 finds the plane", "cluster_z" in got["plane"][3][2]["part 1"]["explained by"] and got["A"][3][2]["part 1"]["explained by"] == [])
for n, k in (("control 1", "1"), ("control 2", "2"), ("control 3", "3")):
    x = got[n][3]
    ok(f"{n} fails alone: stopped, no measured ratio", x[0] == 0 and x[2] is not None and "stopped" in x[2] and "measured files" not in x[2] and all(k in v for v in passed(n).values()) and all(set(v) <= {k, "4"} for v in passed(n).values()))
ok("one unsteady simulated file doesn't stop the job", got["control 3, few"][3][0] == 0 and "playlists" in got["control 3, few"][3][2] and answers("control 3, few")["1B"] == C)
ok("too slow: exit 3 after one measured file", got["slow"][3][0] == 3 and got["slow"][3][2] is None and "trial, measured" in got["slow"][3][1])
ok("a broken file: exit 4, name and kind only", got["broken"][3][0] == 4 and got["broken"][3][2] is None and "run00000601" in got["broken"][3][1] and "must not" not in got["broken"][3][1] and "Traceback" not in got["broken"][3][1])
ok("a short file is read", got["column"][3][0] == 0)
ok("access times unchanged", all(os.path.getatime(os.path.join(d, f)) == OLD for n in ("A", "B", "control 1") for d, _, fs in os.walk(got[n][0]) for f in fs))
ok("the log doesn't say what came out", not any(w in got[n][3][1] for n in got for w in ("constants'", "constants:", "neither", "mixed", "shared", "median")))
allowed = {"name", "playlist", "run", "state", "events", "deposits", "parts", "outcome", "with the other number"}
ok("a file's entry holds only what the rules allow", all(set(f) <= allowed for f in got["A"][3][2]["measured files"]))
root, cfg, out, (_, _, before) = got["A"]
ok("an existing output folder isn't used", start(cfg, out)[0] != 0 and json.load(open(os.path.join(out, "result.json"))) == before)
c = json.load(open(cfg))
for key in ("reference_sha256", "list_sha256"):
    json.dump({**c, key: "0" * 64}, open(cfg, "w")); x = start(cfg, out + key[0])
    ok(f"another {key}: exit 4 before any file", x[0] == 4 and "sha256" in x[1] and "trial" not in x[1])
for n in got:
    if got[n][3][0] == 4 or got[n][3][2] is None:
        print(n, got[n][3][1].strip().splitlines()[-1])
print("FAILED" if bad else "all passed", bad)
sys.exit(bool(bad))
