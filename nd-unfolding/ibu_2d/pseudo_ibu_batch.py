#!/usr/bin/env python3
"""The coverage test of the muon-only binned IBU: one node's share of the unfoldings, each by pseudo_ibu.py; the check of all of them; and the comparison with the 2D coverage test's draws.

    pseudo_ibu_batch.py run --central CENTRAL.json:SHA <the options of few_vars/pseudo_batch.py run>
    pseudo_ibu_batch.py check --central CENTRAL.json:SHA --out NEW.json FOLDER [FOLDER ...]
    pseudo_ibu_batch.py same [--some] --out NEW.json --ibu FOLDER [FOLDER ...] --two FOLDER [FOLDER ...]

``run`` and ``check`` are pseudo_batch.py's own functions: the order of the runs, how a node stops, the tables and archives, what a repeat has to be. Only this differs:
  THE UNFOLDINGS    the 2D test's without the two seed checks: 1,070, named pibu_... and pibuv2_.... Every eighth is made again on another node: 134. Together 1,204
  ``first``         control 2 of the declaration, IBU's central value from the real data, and one run of each kind. CENTRAL.json holds w_sha256 and xsec_sha256 from the record of the
                    central run of Task K, part 1 (ibu2.py's record.json will do). Both have to come out again
  ``judge``         a product's header names IBU's settings, seeds, inputs and programs, and all of ibu2.py's checks passed
  THE NODE          LANES processes side by side, one core of work each. ``main`` has at least two parts

``same`` is control 1: all 600 simulated experiments and 100 replicas have the seeds, the sums of the drawn numbers, the variations and the truth of the 2D test's products, bit for bit. It reads
the truth and the header there, and **no unfolded value of either method**. --some: only the products that exist on both sides, at least 100 at each tune (the declaration, "If S297 isn't
evaluated"). With fewer, as after the first job, the verdict is FAIL, but the names that differ still tell. It prints "equal" or the names that differ. Exit 0: all is well. 1: not. 2: refused."""
import argparse
import contextlib
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "few_vars")]
import pseudo_batch as pb  # noqa: E402
import pseudo_ibu as pi  # noqa: E402

p2d, ec, need, TUNES = pb.p2d, pb.ec, pb.need, pb.TUNES
LANES, NUMBER, REPEATS, SOME = 20, 1070, 134, 100
SRUN = ["srun", "--exact", "-n1", "-c", "12", "--mem", "22G"]
SCHEMA = "pibu-check/1"
the_members, the_header, the_check = pb.members, pb.header, pb.check        # pseudo_batch.py's own


def members():
    out = [m for m in the_members() if m["role"] != "seed"]
    need(len(out) == NUMBER, "these aren't the declaration's 1,070 unfoldings")
    return out


def first():
    m = pb.member
    return [m("data", "control", p2d.CENTRAL), *(m(t, "toy", f"all_{pb.TOYS[t]}") for t in TUNES), m("g18", "stat", "1"), m("g18", "block", "MaRES_0"), m("ar23", "block", "GEANT_Pion_0", version2=True),
            m("ar23", "clipmean", "all"), m("g18", "central", "T")]


def header(m, world):
    return the_header(m, world) | pi.SETTINGS


def judge(raw, m, world, central=None):
    """The checks of one product; its three sums. Raises on the first thing wrong, and never names a value."""
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        a = {k: z[k] for k in z.files}
    meta = json.loads(str(a["meta"]))
    wrong = [k for k, x in header(m, world).items() if meta.get(k, "missing") != x]
    need(not wrong, f"the header has other values of {wrong}")
    two, ibu, truth = meta["two_variables"], meta["ibu"], m["role"] in pb.TRUE
    nx = tuple(len(e) - 1 for e in (p2d.common.OUR_PT, p2d.common.UNION_PT))
    want = {"side_xsec": (nx[1], 16), **({"xtrue_flat": (nx[0] * 16,), "side_xtrue": (nx[1], 16)} if truth else {})}
    need(two["variables"] == ["pt", "pz"] and two["pseudo_2d_sha256"] == ec.sha256_file(Path(p2d.__file__)) and ibu["programs"] == pi.programs(), "the product was made by another program")
    need(two["detector_weights"] == ("version 2" if m["version2"] else "five-variable test"), "the detector weights are the other set")
    need((two["drawn"] or {}).get("seeds") == pb.seeds_of(m), "the numbers were drawn with other seeds")
    loaded = two["universes_loaded"]
    need(len(loaded) > 0 if m["role"] == "toy" else loaded == ([m["item"]] if m["role"] == "block" else []), "another variation was loaded, or none")
    need(len(ibu["checks"]) == 3 and all(c["pass"] is True for c in ibu["checks"].values()) and ibu["way"] == "subtracted", "ibu2.py's checks, or its way with the background")
    need(("rounding" in ibu) == (m["role"] == "stat"), "the rounding step's count belongs to the replicas")
    need(not set(want) - set(a) and all(a[k].shape == s and a[k].dtype == np.float64 for k, s in want.items()) and "xsec_flat" not in a and ("xtrue_flat" in a) == ("side_xtrue" in a) == truth,
         "arrays are missing or have other shapes or types")
    need(all(np.all(np.isfinite(x)) for x in a.values() if x.dtype.kind == "f"), "a value isn't finite")
    need(all(a[k].min() >= 0 for k in want), "a cross section is negative")
    need(ibu["xsec_sha256"] == p2d.digest(a["side_xsec"]), "the header names another result")
    if m["role"] == "control":
        need(central is not None and {"w_sha256": ibu["unfolded_sha256"], "xsec_sha256": ibu["xsec_sha256"]} == central, "IBU's central value of Task K didn't come out again")
    arrays = hashlib.sha256()
    for k in sorted(set(a) - {"meta"}):
        arrays.update(f"{k} {a[k].dtype.str} {a[k].shape}\n".encode() + np.ascontiguousarray(a[k]).tobytes())
    return {"product_sha256": hashlib.sha256(raw).hexdigest(), "identity_sha256": ec.product_identity_sha256(a), "arrays_sha256": arrays.hexdigest()}


def central_of(pin):
    raw = pin[0].read_bytes()
    need(hashlib.sha256(raw).hexdigest() == pin[1], "the record of Task K's central run isn't at its sha256")
    d = json.loads(raw)
    out = {k: d[k] for k in ("w_sha256", "xsec_sha256")}
    need(all(isinstance(x, str) and len(x) == 64 for x in out.values()), "the record of Task K's central run has no sums")
    return out


def check(folders, world):
    """pseudo_batch.check with IBU's runs."""
    got = the_check(folders, world)
    names = [f"{m['name']}{s}" for m in members() for s in ("", ".again")]
    need(set(got["product_sha256"]) <= set(names), "a product isn't one of IBU's")
    got["wrong"] = [w.replace("one of the 1,206", f"one of the {NUMBER + REPEATS:,}") for w in got["wrong"]]
    return got | {"schema": SCHEMA, "pseudo_ibu_sha256": pi.programs(), "pseudo_ibu_batch_sha256": ec.sha256_file(Path(__file__).resolve())}


@contextlib.contextmanager
def ours(central=None):
    """pseudo_batch.py and pseudo_2d.py with IBU's names, runs and checks."""
    with pi.swapped(p2d, pi.OURS), pi.swapped(pb, {"members": members, "first": first, "header": header, "check": check, "judge": lambda raw, m, world: judge(raw, m, world, central)}):
        yield


# --------------------------------------------------------------------------------------------------------------------- control 1

def drawn(raw):
    """What was drawn for one product, and its truth. The unfolded arrays aren't read."""
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        meta = json.loads(str(z["meta"]))
        truth = {k: p2d.digest(z[k]) for k in ("xtrue_flat", "side_xtrue") if k in z.files}
    d = {k: v for k, v in meta["two_variables"]["drawn"].items() if k != "compared_with_five_variables"}
    return {"drawn": d, "truth": truth, "variations": meta["two_variables"]["universes_loaded"], "numbers": meta.get("draw"), "inputs": [meta[k] for k in ("input_npz_sha256", "bkg_dump_sha256", "pins_sha256")]}


def good_products(folders, wanted):
    """{name: product} of the runs in ``wanted`` that passed, from the tables and archives of ``run``; each at the sum in its table."""
    out = {}
    for d in folders:
        for f in sorted(d.glob("part-*.tsv")):
            lines = [x.split("\t") for x in f.read_text().splitlines()]
            need(lines[0] == pb.HEAD, f"{f} has another form")
            with tarfile.open(f.with_suffix(".tar")) as t:
                for r in (dict(zip(pb.HEAD, x)) for x in lines[1:]):
                    if r["name"] in wanted and r["state"] == "PASS":
                        need(r["name"] not in out, f"{r['name']} is there twice")
                        out[r["name"]] = raw = t.extractfile(f"{r['name']}/out/{r['name']}.npz").read()
                        need(hashlib.sha256(raw).hexdigest() == r["product_sha256"], f"{r['name']} isn't the product in its table")
    return out


def same(ibu, two, some):
    runs = [m for m in the_members() if m["role"] in ("toy", "stat")]
    pair = {m["name"]: "pibu" + m["name"].removeprefix("p2d") for m in runs}
    need(len(pair) == 700 and all(n.startswith("p2d_") for n in pair), "these aren't the 700 draws")
    a, b = good_products(ibu, set(pair.values())), good_products(two, set(pair))
    both = [n for n in pair if n in b and pair[n] in a]
    count = {t: sum(n.startswith(f"p2d_{t}_") for n in both) for t in TUNES}
    missing = [n for n in pair if n not in both]
    differ = {}
    for n in both:
        x, y = drawn(a[pair[n]]), drawn(b[n])
        need(x["drawn"] and "numbers_sha256" in x["drawn"] and "observed_five_sha256" in x["drawn"] and len(x["truth"]) == (0 if "_stat_" in n else 2), f"{pair[n]} doesn't say what was drawn")
        what = [k for k in x if x[k] != y[k]]
        if what:
            differ[pair[n]] = what
    enough = not missing or (some and all(k >= SOME for k in count.values()))
    return {"schema": "pibu-same/1", "verdict": "PASS" if enough and not differ else "FAIL", "compared": count, "enough": enough, "differ": differ, "missing": missing, "pseudo_ibu_batch_sha256": ec.sha256_file(Path(__file__).resolve())}


# --------------------------------------------------------------------------------------------------------------------- the command

def main(argv):
    if argv[:1] == ["same"]:
        ap = argparse.ArgumentParser(allow_abbrev=False)
        ap.add_argument("what")
        ap.add_argument("--some", action="store_true")
        ap.add_argument("--out", type=Path, required=True)
        for x in ("ibu", "two"):
            ap.add_argument(f"--{x}", type=Path, nargs="+", required=True)
        a = ap.parse_args(argv)
        try:
            need(not a.out.exists(), f"{a.out} exists")
            got = same(a.ibu, a.two, a.some)
            with open(a.out, "x") as f:
                f.write(json.dumps(got, indent=1, sort_keys=True) + "\n")
        except pb.BROKEN as exc:
            print(f"STOP {type(exc).__name__}: {exc}"[:400], flush=True)
            return 2
        print(f"{got['verdict']}: {got['compared']} compared, " + ("equal" if not got["differ"] else f"{len(got['differ'])} differ") + f", {len(got['missing'])} missing", *list(got["differ"])[:20], sep="\n  ")
        return int(got["verdict"] != "PASS")
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("what", choices=("run", "check"))
    ap.add_argument("--central", type=pb.named, required=True)
    a, rest = ap.parse_known_args(argv)
    if a.what == "run":
        for k, v in (("--program", str(HERE / "pseudo_ibu.py")), ("--lanes", str(LANES)), ("--launcher-json", json.dumps(SRUN))):
            rest += [] if k in rest else [k, v]
    try:
        central = central_of(a.central)
    except (*pb.BROKEN, json.JSONDecodeError) as exc:
        print(f"STOP {type(exc).__name__}: {exc}"[:400], flush=True)
        return 2
    with ours(central):
        return pb.main([a.what, *rest])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
