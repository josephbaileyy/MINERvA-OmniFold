"""Made-up event files only, one full run with the real command line for each case.   PYTHON -I test_read_constants.py WORK_FOLDER (must not exist)"""
import hashlib, importlib.util, json, os, subprocess, sys
import numpy as np, awkward as ak, uproot
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); PROG = os.path.join(HERE, "read_constants.py")
s = importlib.util.spec_from_file_location("rc", PROG); M = importlib.util.module_from_spec(s); s.loader.exec_module(M)
W = sys.argv[1]; os.mkdir(W)
D, S = M.CONST["data"], M.CONST["simulation"]
OLD = 1_000_000_000
bad = 0


def ok(name, c):
    global bad
    bad += not c
    print(("ok   " if c else "FAIL ") + name, flush=True)


def curve(x):
    return np.interp(x, [0, 300, 900, 2500, 9000, 1e6], [0, 420, 1300, 3700, 13800, 1.55e6])


def make(path, seed, c=S, stored=None, events=90, side=.05, leave=(), scale=1.0, wobble=0.0):
    """c: constants of the deposits; stored: constants inside the sums; side: share of tracker deposits near lead; half of the events stay in the tracker"""
    r, stored = np.random.default_rng(seed), stored or c
    col = {k: [] for k in ("cluster_energy", "cluster_ecalo", "cluster_subdet", "cluster_pos", "cluster_isMuontrack")}
    one = {k: [] for k in ("blob_recoil_E_tracker", "blob_recoil_E_ecal", "blob_recoil_E_hcal", "blob_recoil_E_od", "blob_recoil_E_nucl", "blob_recoil_nClus_tracker", "blob_recoil_nClus_ecal",
                           "MasterAnaDev_visible_E", "MasterAnaDev_recoil_passivecorrected", "MasterAnaDev_recoil_E")}
    for i in range(events):
        n = [int(r.integers(8, 25))] + ([0, 0] if i % 2 else [int(r.integers(5, 12)), int(r.integers(5, 12))])
        sub = np.repeat((2, 3, 4), n); e = r.exponential(12, len(sub)) + 1.2; mu = (r.random(len(sub)) < .2).astype(int)
        pos = r.uniform(-650, 650, len(sub)); lead = (sub == 2) & (r.random(len(sub)) < side)
        k = np.array(c)[sub - 2]; k = np.where(lead, k * r.uniform(1.2, 2.5, len(sub)), k)
        if i % 5 == 0:
            pos[0] = 900.
        for name, v in zip(col, (e, e * k, sub, pos, mu)):
            col[name].append(v)
        t = [stored[p] * e[(sub == p + 2) & (mu == 0)].sum() for p in range(3)]
        vis, pas = e[mu == 0].sum(), sum(t)
        lost = 1 if i % 7 == 3 else 0                                                    # an event whose stored sum holds one deposit more
        for name, v in zip(one, (t[0] + 9 * lost, t[1], t[2], 0., 0., int(((sub == 2) & (mu == 0)).sum()) + lost, int(((sub == 3) & (mu == 0)).sum()), vis, pas,
                                 -999. if i % 6 == 5 else scale * curve(pas) * (1 + wobble * r.normal()))):
            one[name].append(v)
    data = {**{k: ak.Array(v) for k, v in col.items()}, **{k: np.array(v) for k, v in one.items()}}
    if not events:
        data = {**{k: ak.Array([[1.]])[:0] for k in col}, **{k: np.zeros(0) for k in one}}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with uproot.recreate(path) as f:
        data = {k: v for k, v in data.items() if k not in leave}
        f.mktree("MasterAnaDev", {k: v.type if isinstance(v, ak.Array) else v.dtype for k, v in data.items()})
        if events:
            f["MasterAnaDev"].extend(data)


def world(name, sim=None, data=None, workers=4, hours=.5, sim_side=.05, data_side=.05):
    """sim, data: (playlist, number of the file) -> settings of make, or bytes for a file that must not be opened"""
    root, rows, n = os.path.join(W, name, "files"), ["sha256\tbytes\tmtime_utc\tpath"], 0
    for a, p in enumerate("ABCDEFGLMNOP"):
        for kind, first, side, f in (("MC/StandardMC", "mc", sim_side, sim), ("Data", "data", data_side, data)):
            for i in range(4):
                rel = f"{kind}/Playlist1{p}/MasterAnaDev_{first}_AnaTuple_run{a * 100 + i:08d}_Playlist.root"
                q, n = os.path.join(root, rel), n + 1
                k = (f("1" + p, i) if f else None)
                if isinstance(k, bytes):
                    os.makedirs(os.path.dirname(q), exist_ok=True); open(q, "wb").write(k)
                else:
                    make(q, n, **{"side": side, "c": S if first == "mc" else D, **(k or {})})
                os.utime(q, (OLD, OLD))
                rows.append(f"{'0' * 64}\t{os.path.getsize(q)}\t-\t{rel}")
    rows.append("0\t5\t-\tMATFluxAndReweightFiles/some.txt")
    lst = os.path.join(W, name, "list.tsv"); open(lst, "w").write("\n".join(rows) + "\n")
    cfg = os.path.join(W, name, "config.json")
    json.dump({"root": root, "list": lst, "list_sha256": hashlib.sha256(open(lst, "rb").read()).hexdigest(), "data_files": 48, "workers": workers, "max_node_hours": hours}, open(cfg, "w"))
    return root, cfg, os.path.join(W, name, "out")


def start(cfg, out):
    p = subprocess.run([sys.executable, "-I", "-B", PROG, cfg, out], capture_output=True, text=True, timeout=600)
    f = os.path.join(out, "result.json")
    return p.returncode, p.stdout + p.stderr, json.load(open(f)) if os.path.exists(f) else None


def times(root):
    return {os.path.getatime(os.path.join(d, f)) for d, _, fs in os.walk(root) for f in fs}


NOFILE = b"this file must not be opened" * 100
# ---------- 1. many cases in one run
MIX = (D[0], S[1], S[2])


def sim1(p, i):
    if p == "1A": return {"leave": ("cluster_ecalo",)}
    if p == "1L" and i == 0: return {"events": 2}
    if p == "1K": return None


def data1(p, i):
    return {"1A": NOFILE, "1C": {"c": S}, "1D": {"c": S if i > 1 else D}, "1E": {"c": tuple(1.01 * x for x in D)}, "1B": {"c": (D[0], D[1], 10.441)} if i > 2 else None, "1F": {"c": MIX}, "1G": {"events": 0} if i == 1 else None,
            "1M": {"leave": ("cluster_ecalo",)}, "1N": {"scale": 1.02}, "1O": {"wobble": .01}, "1P": {"stored": S}}.get(p)


root, cfg, out = world("cases", sim1, data1)
rc, log, r = start(cfg, out)
P = r["playlists"] if r else {}
print(log)
ok("run ends with 0, version A", rc == 0 and r["version"] == "A")
want = {"1A": "no answer", "1B": "data's constants", "1C": "simulation's constants", "1D": "mixed", "1E": "neither", "1F": "neither", "1G": "no answer", "1L": "data's constants", "1M": "no answer", "1N": "data's constants", "1O": "data's constants", "1P": "data's constants"}
for p, a in want.items():
    ok(f"{p}: {a}", P[p]["answer"] == a)
ok("1A: control missing, its data never opened (they're no ROOT files)", "why" in P["1A"] and not any(f["playlist"] == "1A" for f in r["data files"]))
ok("1D: both groups with number and runs", P["1D"]["files"] == {"data's constants": {"number": 2, "first run": 300, "last run": 301}, "simulation's constants": {"number": 2, "first run": 302, "last run": 303}})
ok("HCAL 10.441 counts as the data's, and is counted (1B)", P["1B"]["HCAL of the files with the data's constants"] == {"10.411": 3, "10.441": 1} and P["1L"]["HCAL of the files with the data's constants"] == {"10.411": 4, "10.441": 0} and P["1C"]["HCAL of the files with the data's constants"] == {"10.411": 0, "10.441": 0})
ok("1L: the file with too few was replaced by the next run", [(f["run"], f["state"]) for f in r["simulation files"] if f["playlist"] == "1L"] == [(700, "too few"), (702, "read"), (703, "read"), (701, "read")])
ok("links follow the deposits (1B, 1C)", all(P[p]["links"][k]["outcome"] == a for p, a in (("1B", "data's constants"), ("1C", "simulation's constants")) for k in M.LINKS))
ok("sums with other constants than the deposits are seen (1P)", all(P["1P"]["links"][k]["outcome"] == "simulation's constants" for k in M.LINKS))
ok("last step: same curve (1B), another scale (1N), not confirmed (1O)", [P[p]["links"]["q0, last step"]["outcome"] for p in ("1B", "1N", "1O")] == ["the same scale and curve", "another scale or curve", "not confirmed"])
ok("access times unchanged", times(root) == {float(OLD)})
ok("the log doesn't say what came out", not any(w in log for w in ("constants'", "data's", "simulation's", "neither", "mixed", "version")))
allowed = {"name", "playlist", "run", "state", "events", "deposits", "R", "p16", "p84", "share", "outcome"}
ok("a file's entry holds nothing but what the rules allow", all(set(f) <= allowed for f in r["data files"] + r["simulation files"]))
ok("link entries too", all(set(v) <= {"events", "median", "p16", "p84", "share within the limit", "outcome"} for p in P.values() for v in p.get("links", {}).values()))
t = json.load(open(os.path.join(out, "q0-table.json")))
x, y = np.array(t["rows"]).T
ok("the table lies on the made-up curve (0.2%), from simulation only", len(x) > 100 and t["simulation only"] and np.mean(np.abs(y / curve(x) - 1) < .002) > .95)
rc2, log2, _ = start(cfg, out)
ok("an existing output folder isn't used", rc2 != 0 and json.load(open(os.path.join(out, "result.json"))) == r)
# ---------- 2. version B
root, cfg, out = world("b", sim_side=.30, data_side=.30, data=lambda p, i: {"1C": {"side": .45}, "1D": {"c": S}}.get(p))
rc, log, r = start(cfg, out)
ok("30% of the tracker deposits near lead: version B", rc == 0 and r["version"] == "B")
ok("B: data's (1B), simulation's (1D), and neither if the share is another one (1C)", [r["playlists"][p]["answer"] for p in ("1B", "1D", "1C")] == ["data's constants", "simulation's constants", "neither"])
# ---------- 3. stops before the data
for name, kw in (("half", dict(sim_side=.60)), ("wrong", dict(sim=lambda p, i: {"c": D} if (p, i) == ("1E", 2) else None))):
    root, cfg, out = world(name, data=lambda p, i: NOFILE, **kw)
    rc, log, r = start(cfg, out)
    ok(f"{name}: the simulation fails, no data file opened, no table", rc == 0 and r["version"] is None and "stopped" in r and "data files" not in r and not json.load(open(os.path.join(out, "q0-table.json")))["rows"])
# ---------- 4. a link that fails in the simulation isn't read in data
root, cfg, out = world("link", sim=lambda p, i: {"stored": D, "wobble": .02}, data=lambda p, i: {"leave": M.EAVAIL + M.SUM + M.LAST})
rc, log, r = start(cfg, out)
ok("links fail in the simulation: deposits still answered, links absent", rc == 0 and all(v["answer"] == "data's constants" and v["links"] == {} for v in r["playlists"].values()))
# ---------- 5. too slow, a broken file, another list
root, cfg, out = world("slow", data=lambda p, i: NOFILE, hours=1e-7)
rc, log, r = start(cfg, out)
ok("too slow: exit 3 after one file, no result", rc == 3 and r is None and "0 files" not in log)
root, cfg, out = world("broken", data=lambda p, i: NOFILE if (p, i) == ("1G", 1) else None)
rc, log, r = start(cfg, out)
ok("a file that can't be read: exit 4, name and kind only", rc == 4 and r is None and "MasterAnaDev_data_AnaTuple_run00000601" in log and "must not be opened" not in log and "Traceback" not in log)
c = json.load(open(cfg)); f = os.path.join(root, "Data/Playlist1B/MasterAnaDev_data_AnaTuple_run00000100_Playlist.root"); open(f, "ab").write(b"x")
json.dump(c, open(cfg, "w")); rc, log, r = start(cfg, out + "2")
ok("another size than in the list: exit 4", rc == 4 and "error" in log)
json.dump({**c, "list_sha256": "0" * 64}, open(cfg, "w")); rc, log, r = start(cfg, out + "3")
ok("another list: exit 4 before any file", rc == 4 and "sha256" in log)
# ---------- 6. readings by hand
f = lambda R, a, b: {"R": R, "share": {"data": a, "simulation": b}}
ok("limits: 0.2% and 90%", [M.outcome(f(R, a, [0] * 3), "A", None) for R, a in (([x * 1.0019 for x in D], [.9] * 3), ([x * 1.0021 for x in D], [.95] * 3), (list(D), [.9, .9, .89]))] == ["data's constants", "neither", "neither"])
ok("HCAL by hand: 10.441 with the data's, not with the simulation's; 10.36 and 10.47 are neither", [M.outcome(f([a, b, h], [1] * 3, [1] * 3), "A", None) for a, b, h in ((D[0], D[1], 10.441), (S[0], S[1], 10.441), (D[0], D[1], 10.36), (D[0], D[1], 10.47), (D[0], D[1], 10.426))] == ["data's constants", "neither", "neither", "neither", "data's constants"])
ok("90% of a playlist's files need an outcome", [M.of_playlist([{"outcome": o, "run": i} for i, o in enumerate(["neither"] * n + ["too few"] * (10 - n))], 10)["answer"] for n in (9, 8)] == ["neither", "no answer"])
ok("a link needs 100 events", M.link_outcome(np.full(99, 1.197), 0) == "no answer" and M.link_outcome(np.full(100, 1.197), 0) == "data's constants")
print("FAILED" if bad else "all passed", bad)
sys.exit(bool(bad))
