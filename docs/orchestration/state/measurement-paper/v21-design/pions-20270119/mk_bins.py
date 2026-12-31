"""Bins and today's relative uncertainties (139.57 MeV version, with the scaling) for pp_fit.py's section "damage".
python3 mk_bins.py REPO_FOLDER OUT.tsv       REPO_FOLDER: v2-5d-own-weights-20261227 of main"""
import csv
import hashlib
import io
import json
import sys

PROJECTION = ("projection/projection/projection.json", "704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7")
CELLS = ("fd/with-vf/deposit-candidate/cells.csv", "aac9e77eeaab54d0c02d5f8ac050f37712460876b904986cb3b40c8390ab4063")
A, Q, W = [0, .1, .2, .4, .8, 1.5, 3, 100], [0, .2, .4, .6, .8, 1.2, 2, 100], [0, 1.1, 1.4, 1.8, 2.2, 3, 100]
AXES = ("pt", "pz", "eavail", "q3", "W")


def read(folder, what):
    with open(folder + "/" + what[0], "rb") as fh:
        raw = fh.read()
    if hashlib.sha256(raw).hexdigest() != what[1]:
        sys.exit("another file: " + what[0])
    return raw.decode()


def rows(projection, cells):
    for c in csv.DictReader(io.StringIO(cells)):
        yield ["cells16", c["cell"]] + [float(c[a + e]) for a in AXES for e in ("_lo", "_hi")] + [float(c["sigma_cm2_per_nucleon"]) / float(c["f_cm2_per_nucleon"])]
    for name, view, other in (("eavail_W", "J-Eav-W", W), ("eavail_q3", "J-Eav-q3", Q)):
        v = projection["views"][view]
        for cell, label, f, s in zip(v["cells"], v["labels"], v["f_B"], v["sigma"], strict=True):
            i, j = divmod(cell, len(other) - 1)
            if label != "eavail%d/%s%d" % (i, "W" if other is W else "q3", j):
                sys.exit("another order of the bins: " + label)
            free, own = [0., 100.], [other[j], other[j + 1]]
            yield [name, "%d/%d" % (i, j), 0., 4.5, 1.5, 60., A[i], A[i + 1]] + (free + own if other is W else own + free) + [s / f]


if __name__ == "__main__":
    out = list(rows(json.loads(read(sys.argv[1], PROJECTION)), read(sys.argv[1], CELLS)))
    if [sum(r[0] == s for r in out) for s in ("cells16", "eavail_W", "eavail_q3")] != [16, 42, 34]:
        sys.exit("another number of bins")
    with open(sys.argv[2], "x", encoding="utf-8") as fh:
        fh.write("\t".join(["set", "bin"] + [a + e for a in AXES for e in ("_lo", "_hi")] + ["rel_sigma"]) + "\n")
        for r in out:
            fh.write("\t".join(r[:2] + [repr(float(x)) for x in r[2:]]) + "\n")
    print(len(out), "bins")
