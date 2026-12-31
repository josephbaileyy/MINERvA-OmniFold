#!/usr/bin/env python3
"""The coverage test in pT and p-parallel: one node's share of the unfoldings, eight side by side, each by pseudo_2d.py. And the check of all of them at home.

    pseudo_batch.py run --step first|main|again --part K/N --out FOLDER --own F:SHA --map F --detector-2d FOLDER --detector-2d-list F:SHA --last-start SECONDS [--only NAME,NAME]
    pseudo_batch.py check --out NEW.json FOLDER [FOLDER ...]

THE UNFOLDINGS (``members``): at each of the two tunes the central value, the seed check, 175 variations, 50 replicas, 300 simulated experiments and one with the mean effect of clipping,
as ll5d_b.py lists them for the coverage test at 139.57 MeV. That's 1,056. The 8 detector variations come a second time, with version 2's weights, for a comparison (p2dv2_...): 1,072.
Every eighth is made again, on another node: 134 more, named NAME.again.

``first``   one node, before anything else. The three controls and one run of each expensive kind:
              version 2's 2D central value from the real data has to come out again, weights and cross section, bit for bit;
              with all five variables, one simulated experiment of the coverage test has to come out again, all arrays bit for bit (the product on scratch is only compared);
              the numbers drawn for two simulated experiments and one replica are compared with the five-variable test's, event by event (--compare-draws).
``main``    part K of N of all 1,206. A second run is never in its first one's part.
``again``   the runs of --only, part 0/1: runs that passed every check before Python crashed as it ended (KNOWN_ISSUES 132); and, if fewer than 100 repeats come from another node than
            their first runs, the missing ones. Its job must not get a node of their first runs: ``check`` counts a repeat only from another node

As soon as one run ends, the next one starts. Each product is checked on the node (``judge``): its name, its header (which member, settings, seeds, inputs, program), its arrays' names and
shapes, every value finite, no cross section negative. After a failure nothing new starts on this node, but for a crash after a run that passed every check. Nothing starts after
--last-start seconds, and no part is started twice. Results: ``part-K.tsv``, one line for each run, and ``part-K.tar`` with products and logs. No program here prints a value of a product.

``check`` reads the folders with the parts of ``main`` and ``again``, checks every product once more, and that all 1,206 are there, each once, made by one program, and that the repeats equal
their first runs bit for bit. The parts are separate jobs, so two of them can get the same node: repeats made on their first run's node are counted apart, and at least
100 of the 134 have to come from another node. A repeat made on its first run's node may be there once more, from ``again``: both have to equal the first run. Exit 0: all is well. 1: not. 2: refused before anything ran."""
import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "ensemble"), str(HERE.parent / "ensemble/ll5d139")]
import pseudo_2d as p2d  # noqa: E402
import table139 as t139  # noqa: E402

bind139, ec, lb = p2d.bind139, t139.ec, p2d.lb
SRUN = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]
LANES, EVERY, TUNES = 8, 8, ("g18", "ar23")
TOYS = {"g18": 4_821_000, "ar23": 4_831_000}                      # the declaration's first seeds: bind139 has to give the same
CENTRAL = {"w_sha256": "a9db8b8258f69fdaa24996e5bbe8fbb1fdda1ce493351360b98cfdf8387d32dc",       # unfold2d-20261226: the record of version 2's 2D central value
           "xsec_sha256": "698b1ae36acdf3a26c8a8663bbc02b879c69620971162f7d7761f5db4555d197"}
FIVE = ("/pscratch/sd/j/josephrb/ll5d139-main-20261226T094923Z/main/task-56/ll5d_g18_toy_all_4821000/ll5d_g18_toy_all_4821000.npz",
        "8ee8db2a7da692f42f5d574aa3c45871824f420f36b0682e698ae75084368063")                       # ll5d139-launch-20261223/receipts/fetch-20261227T135452Z
ELSEWHERE = 100                                                    # of the 134 repeats: at least so many from another node (the declaration)
HEAD = ["name", "truth", "role", "item", "state", "seconds", "node", "product_sha256", "identity_sha256", "arrays_sha256"]
TRUE = ("central", "seed", "block", "toy", "clipmean")
BROKEN = (p2d.Stop, OSError, ValueError, KeyError, TypeError, IndexError, EOFError, zipfile.BadZipFile, zlib.error)
CRASHED = "crashed after a run that passed every check"
need = p2d.need


# --------------------------------------------------------------------------------------------------------------------- which runs

def member(truth, role, item, variables="pt,pz", compare=False, version2=False):
    """``version2``: a detector variation with version 2's weights instead of the coverage test's."""
    tag = (p2d.TAG_2 if version2 else p2d.TAG) if variables == "pt,pz" else lb.TAG
    return {"name": f"{tag}_{truth}_{role}_{item}", "product": f"{tag}_{truth}_{role}_{item}.npz", "truth": truth, "role": role, "item": item, "variables": variables, "compare": compare,
            "version2": version2}


def members():
    """The 1,056, in the coverage test's own order, and the 16 with version 2's detector weights."""
    with bind139.bound("unfold"):
        out = [member(t, r, i) for t in TUNES for r, i in lb.items(t)]
    n = {(t, r): sum((m["truth"], m["role"]) == (t, r) for m in out) for t in TUNES for r in (*TRUE, "stat")}
    need(all(n[t, r] == k for t in TUNES for r, k in (("central", 1), ("seed", 1), ("block", 175), ("stat", 50), ("toy", 300), ("clipmean", 1))) and len(out) == 1056
         and [m["item"] for m in out if m["role"] == "toy"] == [f"all_{TOYS[t] + i}" for t in TUNES for i in range(300)], "these aren't the declaration's 1,056 unfoldings")
    need(all((t, u) in {(m["truth"], m["item"]) for m in out if m["role"] == "block"} for t in TUNES for u in p2d.DETECTOR), "a detector variation isn't one of the coverage test's")
    return out + [member(t, "block", u, version2=True) for t in TUNES for u in p2d.DETECTOR]


def second(m):
    return {**m, "name": m["name"] + ".again"}


def shares(n):
    """The runs of each of n nodes. First runs go round; then each second run goes to the node with the fewest runs that isn't its first one's."""
    need(n > 1, "the second runs need another node")
    out = [[] for _ in range(n)]
    for i, m in enumerate(members()):
        out[i % n].append(m)
    for i, m in list(enumerate(members()))[::EVERY]:
        k = min((k for k in range(n) if k != i % n), key=lambda k: (len(out[k]), k))
        out[k].append(second(m))
    return out


def first():
    s = [f"all_{TOYS[t]}" for t in TUNES]
    return [member("data", "control", p2d.CENTRAL), member("g18", "toy", s[0], variables=",".join(p2d.cv.VARIABLES)), member("g18", "toy", s[0], compare=True), member("ar23", "toy", s[1], compare=True),
            member("g18", "stat", "1", compare=True), member("g18", "block", "MaRES_0"), member("ar23", "block", "GEANT_Pion_0", version2=True), member("ar23", "clipmean", "all")]


# --------------------------------------------------------------------------------------------------------------------- one product

def seeds_of(m):
    """The seeds that the header has to name for what was drawn. None: nothing was drawn."""
    if m["role"] == "toy":
        s = int(m["item"].rpartition("_")[2])
        return {"simulation": s + 10_000_000, "background": s + 20_000_000, "others": s + 30_000_000}
    if m["role"] == "stat":
        b = int(m["item"])
        return {"data": b, "simulation": b + 10_000_000, "background": b + 20_000_000, "others": b + 30_000_000}
    return None


def header(m, world):
    """What the header has to say, whatever came out."""
    small = m["variables"] == "pt,pz"
    out = {"schema": p2d.SCHEMA if small else lb.SCHEMA, "truth": m["truth"], "role": m["role"], "item": m["item"], "config": lb.toys.CONFIG, "iters": lb.toys.ITERS,
           "estimator_seed": lb.SEED_CHECK if m["role"] == "seed" else lb.toys.ESTIMATOR_SEED, "threads": world["threads"], "input_npz_sha256": world["files"]["--npz"]["sha256"],
           "bkg_dump_sha256": world["files"]["--bkg"]["sha256"], "pins_sha256": world["pins"]["sha256"], "flux_table_sha256": world["files"]["--flux-table"]["sha256"]}
    if m["role"] == "stat":
        out |= {"stat_seed": bind139.STAT_SEED[m["truth"]], "bootstrap_seed": int(m["item"]), "jitter_seed": 100 + int(m["item"])}
    if m["role"] in ("toy", "clipmean"):
        out["reading"] = "all"
    if m["role"] == "clipmean":
        out["clip_prep_sha256"] = world["clip_prep"][m["truth"]]["sha256"]
    return out


def judge(raw, m, world):
    """The checks of one product; its three sums. Raises on the first thing wrong, and never names a value."""
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        a = {k: z[k] for k in z.files}
    meta = json.loads(str(a["meta"]))
    wrong = [k for k, x in header(m, world).items() if meta.get(k, "missing") != x]
    need(not wrong, f"the header has other values of {wrong}")
    small, truth = m["variables"] == "pt,pz", m["role"] in TRUE
    if small:
        nx = tuple(len(e) - 1 for e in (p2d.common.OUR_PT, p2d.common.UNION_PT))
        want = {"xsec_flat": (nx[0] * 16,), "side_xsec": (nx[1], 16), **({"xtrue_flat": (nx[0] * 16,), "side_xtrue": (nx[1], 16)} if truth else {})}
        two = meta["two_variables"]
        need(two["variables"] == ["pt", "pz"] and two["pseudo_2d_sha256"] == ec.sha256_file(HERE / "pseudo_2d.py"), "the product was made by another program")
        need(two["detector_weights"] == ("version 2" if m["version2"] else "five-variable test"), "the detector weights are the other set")
        need((two["drawn"] or {}).get("seeds") == seeds_of(m), "the numbers were drawn with other seeds")
        need(m["role"] not in ("central", "seed", "stat", "clipmean", "control") or two["universes_loaded"] == [], "a run without a variation loaded one")
        need(m["role"] != "block" or two["universes_loaded"] == [m["item"]], "another variation was loaded")
        need(m["role"] != "toy" or len(two["universes_loaded"]) > 0, "no variation was drawn")
        done = (two["drawn"] or {}).get("compared_with_five_variables")
        need((done is not None) == m["compare"] and (done is None or len(done["same"]) == 6), "the comparison with the five-variable draws is missing, or wasn't asked for")
    else:
        need("two_variables" not in meta, "the five-variable run went through the replaced functions")
        want = {k: None for k in ("xsec_flat", "xtrue_flat")}
    need(set(want) <= set(a) and all(s is None or a[k].shape == s for k, s in want.items()) and ("xtrue_flat" in a) == truth, "arrays are missing or have other shapes")
    need(all(np.all(np.isfinite(x)) for x in a.values() if x.dtype.kind == "f"), "a value isn't finite")
    need(all(a[k].dtype == np.float64 and a[k].min() >= 0 for k in want), "a cross section is negative or has another type")
    if m["role"] == "control":
        need({"w_sha256": two["w_sha256"], "xsec_sha256": p2d.digest(a["xsec_flat"])} == CENTRAL, "version 2's 2D central value didn't come out again")
    arrays = hashlib.sha256()
    for k in sorted(set(a) - {"meta"}):
        arrays.update(f"{k} {a[k].dtype.str} {a[k].shape}\n".encode() + np.ascontiguousarray(a[k]).tobytes())
    return {"product_sha256": hashlib.sha256(raw).hexdigest(), "identity_sha256": ec.product_identity_sha256(a), "arrays_sha256": arrays.hexdigest()}


def same_as_reference(raw, path, want):
    """The five-variable control: all arrays of the coverage test's own product, bit for bit. Its file is read without moving its access time."""
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME), "rb") as f:
        old = f.read()
    need(hashlib.sha256(old).hexdigest() == want, "the coverage test's product isn't at its recorded sha256")
    with np.load(io.BytesIO(raw), allow_pickle=False) as a, np.load(io.BytesIO(old), allow_pickle=False) as b:
        need(sorted(a.files) == sorted(b.files) and all(a[k].dtype == b[k].dtype and a[k].shape == b[k].shape and a[k].tobytes() == b[k].tobytes() for k in a.files if k != "meta"),
             "the coverage test's product didn't come out again")


# --------------------------------------------------------------------------------------------------------------------- one node

def command(a, m, world, out):
    opts = ["--variables", m["variables"]]
    if m["variables"] == "pt,pz":
        opts += ["--own", str(a.own[0]), "--expect-own-sha256", a.own[1], "--map", str(a.map), *(["--compare-draws"] if m["compare"] else [])]
    if m["version2"]:
        opts += ["--detector-2d", str(a.detector_2d), "--detector-2d-list", str(a.detector_2d_list[0]), "--expect-detector-2d-list-sha256", a.detector_2d_list[1]]
    return [*a.launcher, sys.executable, "-I", "-B", str(a.program), *opts, "--", *t139.writer_argv(world, m, out)]


def finish(a, k, m, work, rc, seconds, world):
    """One line in part-K.tsv, the product and the log in part-K.tar, both flushed to the disk. Returns the state."""
    got, state = {}, "PASS"
    if rc is None:
        state = "not started"
    else:
        try:
            files = sorted(x.name for x in (work / "out").glob("*.npz"))
            need(files == [m["product"]], f"exit {rc}, {len(files)} products")
            raw = (work / "out" / m["product"]).read_bytes()
            got = judge(raw, m, world)
            if m["variables"] != "pt,pz":
                same_as_reference(raw, *a.reference)
            state = "PASS" if rc == 0 else f"exit {rc}: {CRASHED}"
        except BROKEN as exc:
            state = f"exit {rc}: {type(exc).__name__}: {exc}".replace("\t", " ").replace("\n", " ")[:400]
        with tarfile.open(a.out / f"part-{k}.tar", "a") as t:
            t.add(work, arcname=m["name"])
        with open(a.out / f"part-{k}.tar", "rb") as t:
            os.fsync(t.fileno())
        shutil.rmtree(work)
    row = [m["name"], m["truth"], m["role"], m["item"], state, f"{seconds:.0f}", os.uname().nodename, *(got.get(x, "-") for x in HEAD[-3:])]
    with open(a.out / f"part-{k}.tsv", "a") as t:
        t.write("\t".join(row) + "\n")
        t.flush()
        os.fsync(t.fileno())
    print(f"{time.strftime('%FT%TZ', time.gmtime())} {m['name']} {state} {seconds:.0f} s", flush=True)
    return state


def work_through(a, k, mine, world, base):
    t0, waiting, active, stopped, good = time.monotonic(), list(mine), [], False, 0
    while waiting or active:
        while waiting and len(active) < a.lanes:
            m = waiting.pop(0)
            if stopped or time.monotonic() - t0 > a.last_start:
                finish(a, k, m, None, None, 0, world)
                continue
            work = base / m["name"]
            work.mkdir()
            with open(work / "log.txt", "xb") as log:
                active.append((m, work, time.monotonic(), subprocess.Popen(command(a, m, world, work / "out"), stdout=log, stderr=subprocess.STDOUT, cwd=REPO)))
        for x in [x for x in active if x[3].poll() is not None]:
            active.remove(x)
            m, work, t, p = x
            state = finish(a, k, m, work, p.returncode, time.monotonic() - t, world)
            good += state == "PASS"
            stopped |= state != "PASS" and not state.endswith(CRASHED)
        time.sleep(a.poll)
    return good


def run(a):
    k, n = (int(x) for x in a.part.split("/"))
    need(0 <= k < n and (n == 1) == (a.step != "main") and (a.step == "again") == bool(a.only), "main has at least two parts, first and again have one, and only again takes --only")
    world = t139.load_world(a.world, bind139.read_pins(), clip_prep=True)
    if a.step == "first":
        mine = first()
    elif a.step == "main":
        mine = shares(n)[k]
    else:
        names, known = a.only.split(","), {m["name"]: m for s in shares(2) for m in s}
        need(len(set(names)) == len(names) and set(names) <= set(known), "--only names a run twice, or one that doesn't exist")
        mine = [known[x] for x in names]
    with open(a.out / f"part-{k}.tsv", "x") as t:                  # fails if this part has been started before
        t.write("\t".join(HEAD) + "\n")
    base = Path(tempfile.mkdtemp(prefix="p2d-batch.", dir=a.memory))
    try:
        good = work_through(a, k, mine, world, base)
    finally:
        shutil.rmtree(base)
    print(f"{a.step}, part {k}/{n}: {good} of {len(mine)} runs passed", flush=True)
    return int(good != len(mine))


# --------------------------------------------------------------------------------------------------------------------- at home

def rows_of(folder):
    for f in sorted(folder.glob("part-*.tsv")):
        lines = [x.split("\t") for x in f.read_text().splitlines()]
        need(lines[0] == HEAD and all(len(x) == len(HEAD) for x in lines), f"{f} has another form")
        with tarfile.open(f.with_suffix(".tar")) as t:
            for x in lines[1:]:
                r = dict(zip(HEAD, x))
                raw = None
                if r["product_sha256"] != "-":
                    name = r["name"].removesuffix(".again")
                    raw = t.extractfile(f"{r['name']}/out/{name}.npz").read()
                yield f"{folder.name}/{f.name}", r, raw


def check(folders, world):
    known, seen, bad, crashed, repeats = {m["name"]: m for s in shares(2) for m in s}, {}, [], set(), {}
    for where, r, raw in (x for f in folders for x in rows_of(f)):
        n = r["name"]
        if n not in known:
            bad.append(f"{where}: {n} isn't one of the 1,206")
        elif r["state"].endswith(CRASHED):
            crashed.add(n)                                         # its product isn't used: ``again`` has to have made it
        elif r["state"] != "PASS":
            bad.append(f"{where}: {n} didn't pass")
        elif n in seen and not n.endswith(".again"):
            bad.append(f"{where}: {n} is there twice")
        else:
            try:
                got = judge(raw, known[n], world)
                need(all(got[k] == r[k] for k in got), "the product isn't the one in the table")
                seen[n] = r
                if n.endswith(".again"):
                    repeats.setdefault(n, []).append(r)
            except BROKEN as exc:
                bad.append(f"{where}: {n}: {type(exc).__name__}: {exc}"[:300])
    bad += [f"{n} is missing" for n in known if n not in seen]
    here, elsewhere = [], []
    for n, rows in repeats.items():
        one = seen.get(n.removesuffix(".again"))
        if one is None:
            continue
        away = [r for r in rows if r["node"] != one["node"]]
        seen[n] = (away or rows)[0]                                # the one that counts
        if len(away) > 1:
            bad.append(f"{n} is there twice, each time from another node than its first run")
        if any(r["identity_sha256"] != one["identity_sha256"] for r in rows):
            bad.append(f"{n} differs from its first run")
        else:
            (elsewhere if away else here).append(n)
    if len(elsewhere) < ELSEWHERE:
        bad.append(f"only {len(elsewhere)} repeats equal their first runs from another node, {ELSEWHERE} are needed: the missing ones run again on another node before anything is read, if hours and date allow it; otherwise the test isn't evaluated")
    return {"schema": "p2d-check/1", "verdict": "FAIL" if bad else "PASS", "wrong": bad, "products": len(seen), "repeats_from_another_node": len(elsewhere), "repeats_on_the_same_node": sorted(here), "repeats_run_again": sorted(n for n, rows in repeats.items() if len(rows) > 1),
            "made_again_after_a_crash": sorted(crashed),
            "pseudo_2d_sha256": ec.sha256_file(HERE / "pseudo_2d.py"), "pseudo_batch_sha256": ec.sha256_file(Path(__file__)),
            "product_sha256": {n: seen[n]["product_sha256"] for n in sorted(seen)}}


def named(x):
    path, _, sha = x.rpartition(":")
    return Path(path), sha


def main(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--world", type=Path, default=HERE.parent / "ensemble/ll5d139/world139.json")
    sub = ap.add_subparsers(dest="what", required=True)
    r = sub.add_parser("run", allow_abbrev=False)
    r.add_argument("--step", choices=("first", "main", "again"), required=True)
    r.add_argument("--part", required=True)
    for x in ("out", "map", "detector-2d"):
        r.add_argument(f"--{x}", type=Path, required=True)
    for x in ("own", "detector-2d-list"):
        r.add_argument(f"--{x}", type=named, required=True)
    r.add_argument("--last-start", type=float, required=True)
    r.add_argument("--only")
    r.add_argument("--lanes", type=int, default=LANES)
    r.add_argument("--memory", type=Path, default=Path("/dev/shm"))
    r.add_argument("--program", type=Path, default=HERE / "pseudo_2d.py")
    r.add_argument("--reference", type=named, default=FIVE)
    r.add_argument("--launcher-json", default=json.dumps(SRUN))
    r.add_argument("--poll", type=float, default=1.0)
    c = sub.add_parser("check", allow_abbrev=False)
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("folders", nargs="+", type=Path)
    a = ap.parse_args(argv)
    try:
        if a.what == "run":
            a.launcher = json.loads(a.launcher_json)
            return run(a)
        need(not a.out.exists(), f"{a.out} exists")
        got = check(a.folders, t139.load_world(a.world, bind139.read_pins(), clip_prep=True))
        with open(a.out, "x") as f:
            f.write(json.dumps(got, indent=1, sort_keys=True) + "\n")
        print(f"{got['verdict']}: {got['products']} products are good, {len(got['wrong'])} things are wrong", *got["wrong"][:20], sep="\n  ")
        return int(got["verdict"] != "PASS")
    except (p2d.Stop, t139.Refusal, OSError) as exc:
        print(f"STOP {type(exc).__name__}: {exc}", flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
