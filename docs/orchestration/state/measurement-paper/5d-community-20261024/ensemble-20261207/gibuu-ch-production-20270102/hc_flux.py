"""ORDER-20 addition 1. Grid arithmetic uses tenths of a GeV."""
import bisect
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = {1: "f.dat", 5: "c.dat"}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def close(x, y, why):
    require(math.isfinite(x) and abs(x-y) <= 1e-6 * abs(y), f"{why}: {x} vs {y}")


def source():
    raw = (HERE/"flux_phi_t.json").read_bytes()
    pin = json.loads((HERE/"settings.json").read_text())["pilot"]["source_flux_sha256"]
    require(hashlib.sha256(raw).hexdigest() == pin, "source flux digest")
    d = json.loads(raw)
    edges = [round(10*x) for x in d["edges"]]
    vals = d["content"]
    require(len(edges) == 129 and len(vals) == 128 and edges[0] == 0 and edges[-1] == 1000
            and all(abs(x - i/10) < 1e-12 for x, i in zip(d["edges"], edges))
            and all(math.isfinite(x) and x > 0 for x in vals), "source flux format")
    return list(zip(edges, edges[1:], vals))


def densities(bins, k):
    # Integrate overlaps even where the grid crosses a source boundary.
    for i in range(0, 1000, k):
        area = math.fsum(v * max(0, min(i+k, b)-max(i, a)) / (b-a) for a, b, v in bins)
        yield area * 10 / k


def write_grids(folder):
    bins = source()
    for k, name in FILES.items():
        with (folder / name).open("x") as out:
            for j, f in enumerate(densities(bins, k)):
                print(f"{(j+0.5)*k/10:.2f} {f:.17e}", file=out)


def verify(path, k, bins):
    raw = path.read_bytes()
    rows = raw.decode("ascii").splitlines()
    require(len(rows) == 1000//k, "line count")
    # Independent reference from splitting each original content equally.
    fine = [v/(b-a) for a, b, v in bins for _ in range(a, b)]
    back, table = [], []
    prev = None
    for j, row in enumerate(rows):
        x, y = map(float, row.split())
        close(x, (j+0.5)*k/10, "centre")
        if prev is not None:
            close(x-prev, k/10, "unequal step")
        prev = x
        close(y*k/10, math.fsum(fine[j*k:(j+1)*k]), f"cell {j}")
        back.extend([y/10]*k)
        table.append(y)
    residuals = []
    n = 0
    for a, b, v in bins:
        actual = math.fsum(back[a:b])
        if b-a >= k:
            close(actual, v, f"original {a/10}")
            n += 1
        else:
            require(b-a == 1 and 15 <= a < 100, "unexpected narrow bin")
            residuals.append(dict(lo=a/10, hi=b/10, original=v, coarse=actual,
                                  difference=actual-v, relative=(actual-v)/v))
            if a % 5 == 0:
                close(math.fsum(back[a:a+5]), math.fsum(fine[a:a+5]), "merged")
                n += 1
    require(len(residuals) == (85 if k == 5 else 0), "residual count")
    total = math.fsum(back)
    require(math.fsum(back[200:]) > 0, "no flux above 20")
    close(total, math.fsum(v for a, b, v in bins), "total")
    report = dict(sha256=hashlib.sha256(raw).hexdigest(), step=k/10, cells=len(rows),
                  integral=total, original_or_merged_checked=n, narrow_bins=residuals)
    return report, table


def checked(folder):
    return {k: verify(folder/name, k, source()) for k, name in FILES.items()}


def production_weight(energy, tables):
    """For coarse production only. Use tables from checked(folder)."""
    require(0 <= energy <= 100, "energy outside flux support")
    # Right-hand cell at internal edges, last cell at 100. Avoid rounding E*10.
    i = min(bisect.bisect_right(FINE_EDGES, energy)-1, 999)
    return tables[1][1][i] / tables[5][1][i//5]


FINE_EDGES = tuple(i/10 for i in range(1001))
