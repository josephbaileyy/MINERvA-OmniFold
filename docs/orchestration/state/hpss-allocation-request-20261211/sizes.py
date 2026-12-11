"""Recompute the request's projection table from committed records. Run from the repo root:
    python3 -I docs/orchestration/state/hpss-allocation-request-20261211/sizes.py
Its output is sizes.txt. The inputs and their roles are in SOURCES.md."""
import hashlib, re

P = "docs/orchestration/state/measurement-paper/5d-community-20261024/"
LIST = P + "ensemble-20261207/copy-20261209/runs/universes-list/universes-list-fetch-20261211T125750Z/s.out"
LIST_SHA = "7a33c66e3d6e24efb193637d4fa81da8b879a4e1c65f4306583e427d20029340"
GiB = 2 ** 30

t = open(LIST, "rb").read()
m = re.search(rb"^== FILE list.tsv sha256=(\S+) bytes=(\d+)\n", t, re.M)
raw = t[m.end():m.end() + int(m.group(2))]
assert hashlib.sha256(raw).hexdigest() == LIST_SHA, "list.tsv is not at its pin"
rows = [l.split("\t") for l in raw.decode().splitlines()[2:]]
w = [int(r[2]) for r in rows if r[1].endswith(".w.npz")]
assert len(set(w)) == 1, "columns differ in size"
col, ncol = w[0], len(w)
ev = [r for r in rows if r[0] == "evidence" and not r[1].endswith(".w.npz")]
side = sum(int(r[2]) for r in ev) / ncol                 # every evidence file other than the column, per column
union = [int(r[2]) for r in rows if r[1].endswith(".union.npz")]
assert len(set(union)) == 1
union = union[0]
table = [int(r[2]) for r in rows if r[1].endswith(".table.npz")]
assert len(table) == 1
table = table[0]
per = col + side
print("measured (universes list, %d rows, %d columns): column %d B; other evidence %.0f B per column; "
      "union side file %d B; central table %d B" % (len(rows), ncol, col, side, union, table))

F0_PRODUCTS = 1581514109     # fd/retention-20261110/hpss-20261111/README.md:60
LL5D_PRODUCTS = 503722891    # fd/receipts-ll5d/hpss-u/README.md:3 (all 1,759 files: an upper bound for 1,662 reruns)
TUNE_SIDE = 2.56e9           # ENSEMBLE-DECLARATION.md:546-547
B_RERUNS = 10211             # ENSEMBLE-DECLARATION.md:244

items = [
    ("central result, 1 unfolding", 1 * per + table),
    ("statistical replicas, 50 now", 50 * per + table),
    ("statistical replicas, 1,950 more", 1950 * per),
    ("seed variations, 80", 80 * per + table),
    ("lateral variations, 10", 10 * per + 10 * table),
    ("response variations, 11", 11 * per + 11 * table),
    ("run-period splits, 34", 34 * per + 4 * table),
    ("re-runs of existing products, 10,211", B_RERUNS * union + F0_PRODUCTS + LL5D_PRODUCTS),
    ("held-out tune histograms", TUNE_SIDE),
]
tot = 0
for name, b in items:
    tot += b
    print("%-40s %8.1f GiB  (%d B)" % (name, b / GiB, b))
print("%-40s %8.1f GiB" % ("SUM", tot / GiB))
now = 479.92 + 25801000960 / GiB
print("now %.2f GiB; now + sum %.1f GiB; x1.25 %.0f GiB" % (now, now + tot / GiB, 1.25 * (now + tot / GiB)))
