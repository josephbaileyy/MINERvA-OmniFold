"""Made-up event files only, one full run with the real command line for each case.   PYTHON -I -B test_read_planes.py WORK_FOLDER (must not exist)"""
import hashlib, importlib.util, json, os, shutil, subprocess, sys
import numpy as np, awkward as ak, uproot
HERE = os.path.dirname(os.path.abspath(__file__)); PROG = os.path.join(HERE, "read_planes.py")
s = importlib.util.spec_from_file_location("rp", PROG); M = importlib.util.module_from_spec(s); s.loader.exec_module(M)
W, OLD, bad, count = sys.argv[1], 1_000_000_000, 0, 0
os.mkdir(W)
PITCH, THICK, GAP, Z0, NT, NE = 44.77, 18.5, 3.0, 5991.29, 54, 10       # mm; an invented detector


def ok(name, c):
    global bad, count
    bad, count = bad + (not c), count + 1
    print(("ok   " if c else "FAIL ") + name, flush=True)


def layers(A, lead):
    """edges and densities (g/cm2 per mm) along z: every module has two planes; in the ECAL a sheet of lead in front of each"""
    e, d = [0.], [0.]
    def add(to, rho):
        e.append(to); d.append(rho)
    for m in range(NT + NE):
        for k in range(2):
            z = Z0 + m * PITCH + k * (THICK + GAP)
            add(z - 2.2 if m >= NT else z, 0.)
            if m >= NT:
                add(z - .2, lead / 2.); add(z, 0.)
            add(z + THICK, A / THICK)
    add(20000., 0.)
    e, d = np.array(e), np.array(d[1:])
    return e, d, np.concatenate([[0], np.cumsum(np.diff(e) * d)])


def make(path, seed, A=1.9872, events=1500, unit=1., mode="integral", lead=2.27, bend=0., pdg=2112, loss=0., kin=600., shift=0, leave=(), lateral=False, miss=None, extra=False, noise=0.):
    r = np.random.default_rng(seed)
    e, d, c = layers(A, lead)
    cum, rho = (lambda z: np.interp(z, e, c)), (lambda z: d[np.clip(np.searchsorted(e, z, side="right") - 1, 0, len(d) - 1)])
    col = {k: [] for k in M.WANT}
    end = Z0 + (NT + NE) * PITCH
    centers = np.array([Z0 + m * PITCH + k * (THICK + GAP) + THICK / 2 for m in range(NT + NE) for k in range(2)])
    for i in range(events):
        rows, kinds = [], []
        for t in range(2):
            kinds.append(pdg if t else 211)
            n = int(r.integers(2, 5))
            p = np.empty((n, 3)); p[0] = r.uniform(-500, 500), r.uniform(-500, 500), r.uniform(Z0, end)
            if t and i % 3 == 0:
                p[0, 2] = r.uniform(Z0 + NT * PITCH, end)
            for j in range(1, n):
                u = r.normal(size=3) * (.4, .4, 1); u /= np.linalg.norm(u)
                p[j] = p[j - 1] + u * r.exponential(500)
            for j in range(n):                                          # collisions happen in material only
                while rho(p[j, 2]) == 0 and Z0 < p[j, 2] < end:
                    p[j, 2] += 1.
            if lateral:
                p[:, 0] += 800
            m = np.zeros(n)
            for j in range(n - 1):
                dz, L = p[j + 1, 2] - p[j, 2], np.linalg.norm(p[j + 1] - p[j])
                m[j] = abs(cum(p[j + 1, 2]) - cum(p[j, 2])) * L / max(abs(dz), 1e-9) if mode == "integral" else rho(p[j, 2]) * L
                m[j] *= (1 + bend * L / 500) * (1 + noise * r.normal())
            m[-1] = 1.
            E = M.MASS + kin - 5 * np.arange(n)                         # the collision between two steps takes 5 MeV
            E1 = E - loss
            E0 = np.concatenate([[E[0]], E1[:-1]])                      # but the next step starts with the energy the last one ended with
            for j in range(n):
                rows.append([*p[j], E0[j] if loss == 0 else E[j], E1[j] if loss else E0[j], m[(j - shift) % n] * unit, t])
        a = np.array(rows)
        if loss == 0:
            a[:, 3] = a[:, 4] = M.MASS + kin
        for k, name in enumerate(M.STEP):
            col[name].append(a[:, k])
        col[M.T + "PDG"].append(np.array(kinds))
        seen = r.integers(0, len(centers), 60)                          # U X V X ...: every odd plane is X
        seen = seen[seen != miss]
        z, view = centers[seen], np.where(seen % 2, 1, np.where(seen % 4, 3, 2))
        if extra:                                                       # one hit in an X position that no plane has, 9 mm beside plane 41
            z, view, seen = np.append(z, centers[41] + 9), np.append(view, 1), np.append(seen, 41)
        col["cluster_z"].append(z); col["cluster_view"].append(view); col["cluster_subdet"].append(np.where(seen < 2 * NT, 2, 3))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {k: ak.Array(v) for k, v in col.items() if k not in leave}
    with uproot.recreate(path) as f:
        f.mktree("MasterAnaDev", {k: v.type for k, v in data.items()}); f["MasterAnaDev"].extend(data)


NOFILE = b"this file must not be opened" * 50


def world(name, every=None, one=None, hours=.1):
    """every: settings of all 12 files; one: settings of playlist 1C's file"""
    root, rows = os.path.join(W, name, "files"), ["sha256\tbytes\tmtime_utc\tpath"]
    for a, p in enumerate("ABCDEFGLMNOP"):
        for kind, first in (("MC/StandardMC", "mc"), ("Data", "data")):
            for i in range(4):
                rel = f"{kind}/Playlist1{p}/MasterAnaDev_{first}_AnaTuple_run{a * 100 + i:08d}_Playlist.root"
                q = os.path.join(root, rel)
                os.makedirs(os.path.dirname(q), exist_ok=True)
                if first == "mc" and i == 2:
                    make(q, a, **{**(every or {}), **(one or {} if p == "C" else {})})
                else:
                    open(q, "wb").write(NOFILE)
                os.utime(q, (OLD, OLD)); rows.append(f"{'0' * 64}\t{os.path.getsize(q)}\t-\t{rel}")
    lst = os.path.join(W, name, "list.tsv"); open(lst, "w").write("\n".join(rows) + "\n")
    cfg, pth = os.path.join(W, name, "config.json"), os.path.join(W, name, "paths.txt")
    open(pth, "w").write("".join(os.path.join(root, f"MC/StandardMC/Playlist1{p}/MasterAnaDev_mc_AnaTuple_run{a * 100 + 2:08d}_Playlist.root\n") for a, p in enumerate("ABCDEFGLMNOP")))
    json.dump({"root": root, "list": lst, "list_sha256": hashlib.sha256(open(lst, "rb").read()).hexdigest(), "paths": pth, "workers": 2, "max_node_hours": hours}, open(cfg, "w"))
    return root, cfg, os.path.join(W, name, "out")


def start(cfg, out):
    p = subprocess.run([sys.executable, "-I", "-B", PROG, cfg, out], capture_output=True, text=True, timeout=600)
    f = os.path.join(out, "result.json")
    return p.returncode, p.stdout + p.stderr, json.load(open(f)) if os.path.exists(f) else None


def case(name, want, why=None, keep=False, **k):
    root, cfg, out = world(name, **k)
    rc, log, res = start(cfg, out)
    got = res and res["answer"]
    x = res and [round(f.get("A", 0), 4) for f in res["files"]][:3]
    ok(f"{name}: {got}, {res and res['why']}, A {x}, steps {res and res['files'][0]['steps']}, ECAL {res and round(res['ECAL, all files'].get('A', 0), 3)}", rc == 0 and got == want and (why is None or why in str(res["why"]) + str([f["why"] for f in res["files"]])))
    if not keep:
        shutil.rmtree(os.path.join(W, name))
    return root, cfg, out, log, res


root, cfg, out, log, res = case("light", "lighter", keep=True)
ok("A within 0.003 of the invented 1.9872 in every file", all(abs(f["A"] - 1.9872) < .003 for f in res["files"]))
ok("the spacing is right to 0.1%", all(abs(f["spacing of the planes, mm"] / (PITCH / 2) - 1) < .001 for f in res["files"]))
ok("access times unchanged", {os.path.getatime(os.path.join(d, f)) for d, _, fs in os.walk(root) for f in fs} == {OLD})
ok("the log doesn't say what came out", not any(w in log for w in ("lighter", "heavier", "can't", "1.9", "2.0", "doesn't work")))
ok("the result has no list of steps", max(len(v) for f in res["files"] for v in f.values() if isinstance(v, list)) == 2)
ok("an existing output folder: exit 4", start(cfg, out)[0] == 4)
case("heavy", "heavier", every={"A": 2.03})
case("detector paper's 2.02", "heavier", every={"A": 2.02})
case("halfway", "can't tell", "between", every={"A": 2.006})
case("one file heavy", "mixed", one={"A": 2.03})
case("one file halfway", "can't tell", "not all", one={"A": 2.006})
case("another plane", "can't tell", "beside", every={"A": 1.94})
case("wrong unit", "the measure doesn't work", "far from", every={"unit": 10.})
case("density of one point", "the measure doesn't work", every={"mode": "point"})
case("material of the step before", "the measure doesn't work", every={"shift": 1})
case("material scattered", "the measure doesn't work", "follow", every={"noise": .5})
case("bent paths, 2% longer at 50 cm", "the measure doesn't work", every={"bend": .02})
case("no lead in the ECAL", "the measure doesn't work", "plane plus lead", every={"lead": 0.})
case("too few events", "can't tell", "too few steps", every={"events": 60})
case("no neutrons", "can't tell", "too few steps", every={"pdg": 2212})
case("slow neutrons", "can't tell", "too few steps", every={"kin": 60.})
case("a collision inside every step", "can't tell", "too few steps", every={"loss": 1.})
case("paths near the side lead", "can't tell", "too few steps", every={"lateral": True})
for name, k, why in (("an X plane without hits", {"miss": 41}, "the planes can't"), ("a U plane without hits", {"miss": 40}, "the planes can't"), ("a V plane without hits", {"miss": 42}, "the planes can't"), ("one X position too many", {"extra": True}, "the planes can't"), ("an X plane of the ECAL without hits", {"miss": 2 * NT + 7}, "of the ECAL can't")):
    case(name + ", in one file", "the measure doesn't work", why, every={"events": 400}, one=k)
case("an X plane without hits, in all files", "the measure doesn't work", "the planes can't", every={"events": 400, "miss": 41})
for name, k, word in (("a variable missing", {"one": {"leave": ("truth_hadronReweightPosZ",)}}, "variable"), ("too slow", {"hours": 1e-6}, "node-hours")):
    root, cfg, out = world(name, every={"events": 400}, **k)
    rc, log, res = start(cfg, out)
    ok(f"{name}: exit {rc}, no result", rc == (3 if name == "too slow" else 4) and res is None and word in log)
root, cfg, out = world("broken", every={"events": 60})
q = os.path.join(root, "MC/StandardMC/Playlist1C/MasterAnaDev_mc_AnaTuple_run00000202_Playlist.root")
b = open(q, "rb").read(); open(q, "ab").write(b"x"); rc, log, res = start(cfg, out)
ok("another size: exit 4", rc == 4 and res is None and "size differs" in log)
open(q, "wb").write(b"\0" * len(b)); rc, log, res = start(cfg, out + "2")
ok("a file that can't be read: exit 4, only the kind of error", rc == 4 and res is None and "root" not in log.split("202_Playlist.root")[-1])
c = json.load(open(cfg)); c["list_sha256"] = "0" * 64; json.dump(c, open(cfg, "w")); ok("another list: exit 4", start(cfg, out + "3")[0] == 4)
root, cfg, out = world("paths", every={"events": 60}); q = os.path.join(W, "paths", "paths.txt"); t = open(q).read()
open(q, "w").write(t.replace("00000202", "00000201")); rc, log, res = start(cfg, out); ok("another file in the list of paths: exit 4", rc == 4 and res is None and "event-paths" in log)
open(q, "w").write(t.split("\n", 1)[1]); ok("a file missing in the list of paths: exit 4", start(cfg, out + "2")[0] == 4)
print(f"{count - bad} of {count} passed"); sys.exit(bool(bad))
