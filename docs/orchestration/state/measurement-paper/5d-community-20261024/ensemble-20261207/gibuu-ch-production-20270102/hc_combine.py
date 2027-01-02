"""Event reader, log patterns and energy histograms from pilot 3."""
from collections import defaultdict
import bisect
import math
import re

from hc_flux import require

FATAL = re.compile(r"ERROR opening|STOP:|Fortran runtime error|forrtl: severe")
NOTICE = re.compile(r"ERROR\s+opening|STOP\s*:|bounds?\s+(?:check|error)|"
                     r"(?:above|below|greater than|less than|exceeds).*?bound|"
                     r"out of (?:array )?bounds|Fortran runtime error", re.I)
LEPTONS = (901, 902, 903)


def events(path):
    with path.open() as stream:
        return grouped_events(stream)


def grouped_events(stream):
    grouped = defaultdict(list)
    for i, line in enumerate(stream, 1):
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        r = tuple(float(x) for x in fields)
        require(len(r) == 15 and all(map(math.isfinite, r)) and
                all(r[j].is_integer() for j in (0, 1, 2, 3, 12, 13)), f"bad row {i}")
        grouped[r[:2]].append(r)
    require(grouped, "no events")
    return grouped


def slope(energies, k):
    # Integer-indexed edges avoid cracks between adjacent cells.
    edges = [i*k/50 for i in range(5000//k+1)]
    counts = [[0]*5 for _ in range(1000//k)]
    for e in energies:
        if 1.5 <= e <= 100:
            j = min(len(edges)-2, bisect.bisect_right(edges, e)-1)
            counts[j//5][j % 5] += 1
    used = [row for row in counts if sum(row) >= 25]
    chi = math.fsum((x-sum(row)/5)**2/(sum(row)/5) for row in used for x in row)
    ndf = 4*len(used)
    j = 200//k
    return dict(points=len(used), chi2=chi if ndf else None, ndf=ndf,
                chi2_per_ndf=chi/ndf if ndf else None,
                below20=counts[j-1], above20=counts[j], step=k/10, min_energy=1.5)


