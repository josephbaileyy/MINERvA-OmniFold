"""The note's table of pairs (schema muon-pairs/1), first with the old muon-only OmniFold values, then with the new ones.

    pairs_new.py INPUTS RECORD OLD_CSV                       repeat today's table; writes nothing
    pairs_new.py INPUTS RECORD OLD_CSV NEW_CSV SHA256 OUT    after the same check: the new table into OUT (a new file); prints no value

INPUTS: folder with four-with.json, proj-with.npz, four-without.json, proj-without.npz (main's records). RECORD: today's pairs.json.txt.
CSV: cell_id, bin edges, density. The definitions are the record's: median |A/B-1|; difference of the integrals; bins with |A-B| > 1 and > 2 times OUR
five-observable uncertainty (beyond_ours) or Ref. [7]'s (beyond_ref), strictly larger. No p-value, no chi2; the counts are not a test."""
import csv, hashlib, json, sys
from pathlib import Path
import numpy as np

PAIRS = ("ibu-ref", "of-ref", "of-ibu", "ours-of", "ours-ref", "ours-ibu")
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
D, record, old = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), sys.argv[3]
SETS = {"with the scaling": ("with", ""), "without the scaling": ("without", "without-scaling/")}


def load(name):
    k, folder = SETS[name]
    for f, inner in ((f"four-{k}.json", "projection/comparison/four-results.json"), (f"proj-{k}.npz", "projection/projection/projection.npz")):
        assert sha(D / f) == record["inputs_sha256"][folder + inner], f
    d, z = json.loads((D / f"four-{k}.json").read_text()), np.load(D / f"proj-{k}.npz")
    x = {"ours": np.array(d["projection"]), "of": np.array(d["separate_2d"]), "ibu": np.array(d["ibu_2d"]), "ref": np.ones(205)}
    return x, z["M205/f"] / x["ours"], np.array(d["projection_sigma"]), np.array(d["minerva_sigma"]), list(d["cells"])


def ratio(path, size, cells):
    """A file's density as a ratio to Ref. [7]: density x bin area / Ref. [7]'s integral of the bin."""
    rows = {int(r["cell_id"]): r for r in csv.DictReader(open(path))}
    assert len(rows) == 205 and set(rows) == set(cells), "not the 205 reported bins"
    g = lambda n: np.array([float(rows[c][n]) for c in cells])
    v = g("d2sigma_dpt_dppar_cm2_per_(GeV/c)2_per_nucleon") * (g("pt_hi_GeV/c") - g("pt_lo_GeV/c")) * (g("ppar_hi_GeV/c") - g("ppar_lo_GeV/c")) / size
    assert np.isfinite(v).all() and (v > 0).all()
    return v


def table(of=None):
    out = {}
    for name in SETS:
        x, size, ours, ref, cells = load(name)
        if of is not None: x["of"] = of
        out[name] = {}
        for pair in PAIRS:
            a, b = (x[k] for k in pair.split("-"))
            gap = np.abs(a - b)
            out[name][pair] = {"median_pct": 100 * float(np.median(np.abs(a / b - 1))), "integral_pct": 100 * float(np.sum(a * size) / np.sum(b * size) - 1),
                               "beyond_ours": [int(np.sum(gap > k * ours)) for k in (1, 2)], "beyond_ref": [int(np.sum(gap > k * ref)) for k in (1, 2)]}
    return out


def same(a, b, pairs):
    for name in SETS:
        for p in pairs:
            u, v = a[name][p], b[name][p]
            assert u["beyond_ours"] == v["beyond_ours"] and u["beyond_ref"] == v["beyond_ref"], (name, p)
            assert all(abs(u[k] - v[k]) < 1e-9 for k in ("median_pct", "integral_pct")), (name, p)


same(table(), record, PAIRS)
x, size, _, _, cells = load("with the scaling")
off = np.max(np.abs(ratio(old, size, cells) / x["of"] - 1))
assert off < 1e-12, f"the old file isn't the record's muon-only result: {off:.1e}"
same(table(ratio(old, size, cells)), record, PAIRS)
print(f"today's table repeated: 12 comparisons equal; the old file read the new way gives it too (largest difference {off:.1e})")
if len(sys.argv) > 4:
    new, want, target = sys.argv[4:7]
    assert sha(new) == want, "another new file"
    t = table(ratio(new, size, cells))
    same(t, record, [p for p in PAIRS if "of" not in p.split("-")])                 # the rows without muon-only OmniFold can't change
    order = {}
    for name in SETS:                                                                # is ours closest to "of" and furthest from "ibu"?
        r = t[name]
        for what, get in (("median", lambda q: q["median_pct"]), ("beyond_ours_1", lambda q: q["beyond_ours"][0]), ("beyond_ours_2", lambda q: q["beyond_ours"][1]),
                          ("beyond_ref_1", lambda q: q["beyond_ref"][0]), ("beyond_ref_2", lambda q: q["beyond_ref"][1])):
            of, ref, ibu = (get(r[f"ours-{k}"]) for k in ("of", "ref", "ibu"))
            order.setdefault(name, {})[what] = {"closest_to_of": of < min(ref, ibu), "furthest_from_ibu": ibu > max(of, ref)}
    res = {"schema": "muon-pairs/1", "status": "PRELIMINARY, CLOSED", "names": record["names"], "inputs_sha256": {**record["inputs_sha256"], "new muon-only result": want},
           "program_sha256": sha(__file__), "note": "the counts are not a test: the results share data, flux and simulation. In the note: every row with the scaling; a note at the table gives the two counts of ours-of without it (director, 31 December 2026).",
           **t, "order_of_our_result": order}
    with open(target, "x") as f: f.write(json.dumps(res, indent=1) + "\n")
    print("new table written:", sha(target))
