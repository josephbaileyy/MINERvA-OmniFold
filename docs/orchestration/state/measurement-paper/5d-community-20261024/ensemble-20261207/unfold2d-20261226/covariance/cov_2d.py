#!/usr/bin/env python3
"""The covariance of the result unfolded in pT and p-parallel alone, in MINERvA's 205 reported muon bins, from the runs that came home.

    python3 -I -B cov_2d.py --inputs INPUTS.json --expect-inputs-sha256 SHA --out NEW_FOLDER

Every formula is version 2's own function: mat_cov and the flux weights (v2_s1_assemble.py), the generators' sum of s s^T (build_cmodel.py's form), p_block for
the run periods (fd_ct_5b_audit.py). Two covariances are always written, with the same runs and in one go:

    without = C_e          + C_model + C_resp + C_PL
    with    = C_e enlarged + C_model + C_resp + C_PL          C_e = statistics + event weights + detector weights + muon shifts + normalization

INPUTS.json (``cov2d-inputs/1``); a pin is {path, sha256}, paths from the file's own folder:
  status        "REAL" or "TRIAL". REAL needs 2,000 replicas, the run periods and an answer on the scale factors, each with the pin of its bound rule
  replicas      N: the replicas 1 to N must be there, each once
  runs          pin: runs.tsv of this package's parent folder
  central       {record, side}: pins
  parts         [{tsv, tar}, ...]: pins of the fetched tables and archives
  flux_constraint, x01     pins: version 2's own
  periods       null (TRIAL only), or {rule, exposure, added: pins, truths: {PA, PB, PC}: pins of read_look.py's files, split: {PA, PB, PC}: pins of version 2's truths,
                event_sums: pin of truth_sums.py's file, playlists: pin of the playlists' exposures (potcheck.json)}.
                added: record.added.npz of version 2's run ms139_tune_v1, for the places of the 2,801 events without a true q3 or W
  scale         null (TRIAL only), or {rule: pin, kind: "none" | "L" | "added", matrix: null | pin}. L: C_e enlarged = L C_e L^T, in relative units.
                added: C_e enlarged = C_e + D, D relative. The matrix is the array "matrix" of an .npz. With "none" both covariances are the same, and the readout says so
  noise         {matrices, vectors, seed}: size of the simulation behind the corrected limits
  again         may be left out: {run, by, runs, tsv, tar}. The run ``run`` was made again as ``by`` with one other input file, and ``by`` takes its place. runs, tsv, tar: pins of the
                list with ``by`` and of its step's table and archive. The list may differ from runs.tsv's line in the ratio file, the name, the place in the order and the known result only

It prints names, checks and sha256, and no result. The folder stays on our machine until the director opens it. It compares with no other result."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tarfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parents[7] / "nd-unfolding"
sys.path.insert(0, str(ND))
import fd_ct_5b_audit as au  # noqa: E402
import v2_run_periods as vp  # noqa: E402
import v2_s1_assemble as va  # noqa: E402
import v2_union_cells as uc  # noqa: E402
from v2_union_cells import exact_keys, pinned_bytes, refuse, strict_json  # noqa: E402

sa = va.sa
KEYS = ("schema", "status", "replicas", "runs", "central", "parts", "flux_constraint", "x01", "periods", "scale", "noise")
SIDE_PT, OWN_PT, PZ = np.array(uc.common.UNION_PT), np.asarray(uc.FINE_EDGES[0]), np.asarray(uc.FINE_EDGES[1])
PT = np.array(uc.PUBLISHED_PT)
KEEP = np.array(uc.v2_proj_binnings()["M205"]["reported"])
NORMALIZATION = 0.014
GENERATORS = ("genie_mec", "nuwro", "gibuu")
GIBUU_CUT = 10.0                                    # GeV/c in p-parallel: above it GiBUU's ratio is 1 by construction (README, the other runs)
USED = ("weight", "detector-weight", "shifted", "response", "period", "generator")
# The two truths of a period, in our own pT bins and in the reported ones, above 1e-5 of the total: version 2's limit of control 3, plus
# (e S + 4 sqrt(e Q) + 4 w) / n. n: the period's simulated events in the bin; e: its part of all simulated events. S and Q: sum and sum of squares of the weights of those of the 2,801
# events without a true q3 or W that lie in the bin, over the mean weight of all true events; w: their mean over all 2,801. Only one of the truths has these events (up to 28 % of a bin at
# pT < 0.075 GeV/c and p-parallel above 10 GeV/c). They are whole events, so their number scatters. All bins together: 5e-4; the share is 1e-4.
# The first limit, of 29 December 2026, took all simulated events as equally heavy. On 30 December it stopped the program, and the error was found after that was seen (README).
# It was (m + 4 sqrt(m) + 4) / n, with their number m. The weights come from version 2's event file, which knows nothing of the look. With equal weights the two are the same.
TRUTH_TOL, TRUTH_FLOOR, TRUTH_ALL = 1e-3, 1e-5, 5e-4
HEAVIEST = 5.0                                      # above this w a correct run could miss TRUTH_ALL: the program stops, and the director decides
LACKING = {"PA": 1428, "PB": 866, "PC": 507}        # events without a true q3 or W: "on_top_true" in ../../inputs2d-20261226/receipts/fetch-20261227T135552Z/s.out.txt
PLAYLISTS = {"PA": ("1A", "1B", "1C", "1D", "1E", "1F"), "PB": ("1G", "1L", "1M"), "PC": ("1N", "1O", "1P")}
PAIR = ((1, 3), (1, 4))                             # own pT bin, p-parallel bin: one event lies on their shared edge (COMPLETENESS-1222), so they are judged together


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def arrays(raw: bytes) -> dict:
    with np.load(io.BytesIO(raw), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


# ------------------------------------------------------------------------------------------------------------------ the bins

def muon_map() -> tuple[np.ndarray, np.ndarray]:
    """(205 x 272: the area of each side bin in each reported bin, the 205 areas). The side grid has our pT edges and MINERvA's."""
    parent = np.searchsorted(PT, SIDE_PT[:-1], side="right") - 1
    if not np.isin(PT, SIDE_PT).all():
        refuse("a published pT edge is not on the side grid")
    area = np.outer(np.diff(SIDE_PT), np.diff(PZ))
    n = PZ.size - 1
    A = np.zeros(((PT.size - 1) * n, area.size))
    for i in range(SIDE_PT.size - 1):
        for k in range(n):
            A[parent[i] * n + k, i * n + k] = area[i, k]
    return A[KEEP], A[KEEP].sum(1)


MAP, AREA = muon_map()


def own_parent() -> np.ndarray:
    """Each side pT bin's bin of our own pT edges."""
    return np.searchsorted(OWN_PT, SIDE_PT[:-1], side="right") - 1


def bins(x: np.ndarray) -> np.ndarray:
    """A density on the side grid -> integrals over the 205 bins."""
    x = np.asarray(x, np.float64)
    if x.shape != (SIDE_PT.size - 1, PZ.size - 1) or not np.isfinite(x).all():
        refuse(f"a cross section of shape {x.shape} on the side grid, or not finite")
    return MAP @ x.ravel()


# ------------------------------------------------------------------------------------------------------------------ the runs

def side_of(raw: bytes, rec: dict, what: str) -> np.ndarray:
    """The side file's cross section, once it is known to be this record's."""
    if sha(raw) != rec["side"]["sha256"]:
        refuse(f"{what}: the side file is not the record's")
    z = arrays(raw)
    m = json.loads(str(z["meta"]))
    if (m["w_sha256"], m["product_sha256"]) != (rec["w_sha256"], rec["product"]["sha256"]):
        refuse(f"{what}: the side file names other weights or another product")
    if not np.array_equal(z["edges_pt"], SIDE_PT) or not np.array_equal(z["edges_pz"], PZ):
        refuse(f"{what}: the side file has other edges")
    return z["xsec"]


def good(rec: dict, what: str) -> None:
    bad = [k for k, v in rec["controls"].items() if not v["pass"]]
    if rec["verdict"] != "PASS" or bad or not rec["controls"]:
        refuse(f"{what}: verdict {rec['verdict']}, failed {bad}")


def check_run(name: str, rec: dict, row: dict, want: dict, b: int | None) -> None:
    """The record is this run's: PASS, the table's checksums, the arguments and the input files of runs.tsv."""
    good(rec, name)
    if (row["class"], row["state"]) != (want["class"], "PASS") or any(row[k] != v for k, v in (("w_sha256", rec["w_sha256"]), ("xsec_sha256", rec["xsec_sha256"]),
                                                                                         ("weights_sha256", rec["weights"]["sha256"]))):
        refuse(f"{name}: the table and the record differ")
    argv, said = [a.replace("{B}", str(b)).replace("{J}", str(100 + (b or 0))) for a in json.loads(want["argv"])], rec["writer_argv"]
    if rec["writer"] != want["writer"] or said[:len(argv)] != argv:
        refuse(f"{name}: the record's arguments are not runs.tsv's")
    given = dict(zip(said, said[1:]))
    for flag, _, digest in json.loads(want["shared"]):        # the node gave each input a folder named by its sha256, and each run a folder of its weight files
        value = given.get(flag, "")
        if value.rsplit("/", 1)[-1] != f"run-{name}" if flag == "--bank" else digest not in value.split("/"):
            refuse(f"{name}: {flag} is not the file of runs.tsv")
    bank = rec.get("bank_weight_sha256") or {}
    for file, _, digest in json.loads(want["own"]):
        kind = re.fullmatch(r"\w+?_\d+_(\w+)\.npy", file)[1]
        if bank.get(kind) != (row["own_wt_sha256"] if (kind, want["swap"]) == ("wt", "1") else digest):
            refuse(f"{name}: {file} is not the file of runs.tsv")
    if (rec.get("replica") or {}).get("replica") != b:
        refuse(f"{name}: replica {(rec.get('replica') or {}).get('replica')} and not {b}")


def made_again(d: dict, base: Path, want: dict) -> tuple[str, str, dict, np.ndarray]:
    """(the run, the one in its place, what the readout says, its 205 integrals): the same run with another ratio file."""
    exact_keys(d, ("run", "by", "runs", "tsv", "tar"), "inputs: again")
    table = lambda pin, what: list(csv.DictReader(io.StringIO(pinned_bytes(pin, base, what).decode()), delimiter="\t"))  # noqa: E731
    name, by = d["run"], d["by"]
    new, row = ([r for r in table(d[k], f"again: {k}") if r["run"] == by] for k in ("runs", "tsv"))
    if name not in want or want[name]["class"] != "generator" or len(new) != 1 or len(row) != 1:
        refuse(f"again: {name} isn't a generator's run, or {by} isn't there once in both tables")
    old, new = want[name], new[0]
    ratio, rest = zip(*(({f[2] for f in files if f[0] == "--ratio"}, [f for f in files if f[0] != "--ratio"]) for files in (json.loads(r["shared"]) for r in (old, new))))
    if {k: v for k, v in old.items() if k not in ("run", "first", "known", "shared")} != {k: v for k, v in new.items() if k not in ("run", "first", "known", "shared")} \
            or rest[0] != rest[1] or [len(x) for x in ratio] != [1, 1] or ratio[0] == ratio[1]:
        refuse(f"again: {by} differs from {name} in something else than the ratio file, or not in it")
    with tarfile.open(fileobj=io.BytesIO(pinned_bytes(d["tar"], base, "again: tar"))) as t:
        for f in ("record.json", "record.side.npz"):
            if [m.name for m in t.getmembers()].count(f"{by}/{f}") != 1:
                refuse(f"again: {by}/{f} isn't there once")
        rec, raw = (t.extractfile(f"{by}/{f}").read() for f in ("record.json", "record.side.npz"))
    rec = strict_json(rec, f"{by}'s record")
    check_run(by, rec, row[0], new, None)
    return name, rec["product"]["sha256"], {"run": name, "by": by, "ratio": {"before": min(ratio[0]), "now": min(ratio[1])}}, bins(side_of(raw, rec, by))


def read_runs(d: dict, base: Path) -> tuple[dict, np.ndarray, dict, dict]:
    """(run -> 205 integrals for the variations, replicas x 205, the raw side arrays of the shifted runs, counts)."""
    listed = list(csv.DictReader(io.StringIO(pinned_bytes(d["runs"], base, "runs.tsv").decode()), delimiter="\t"))
    want = {r["run"]: r for r in listed if r["class"] in USED}
    other = {r["run"]: r for r in listed if r["class"] in ("five-check", "period-replica")}
    pattern, = (r for r in listed if r["class"] == "replica")
    x, reps, raw_side, events, seen, products = {}, {}, {}, {}, set(), set()
    for k, part in enumerate(d["parts"]):
        exact_keys(part, ("tsv", "tar"), f"inputs: part {k}")
        lines = list(csv.DictReader(io.StringIO(pinned_bytes(part["tsv"], base, f"table {k}").decode()), delimiter="\t"))
        rows = {r["run"]: r for r in lines}
        with tarfile.open(fileobj=io.BytesIO(pinned_bytes(part["tar"], base, f"archive {k}"))) as t:
            packed = [m for m in t.getmembers() if m.isfile()]
            files = {m.name: m for m in packed}
            if len(rows) != len(lines) or len(files) != len(packed):
                refuse(f"part {k} has a run or a file twice")
            for name, row in rows.items():
                if name in seen:
                    refuse(f"{name} is there twice")
                seen.add(name)
                if name in other:                            # the five-variable check and the periods' replicas aren't used here
                    continue
                m = re.fullmatch(r"data_b([1-9]\d*)_j([1-9]\d*)", name)
                b = int(m[1]) if m else None
                if m and int(m[2]) != 100 + b or not m and name not in want:
                    refuse(f"{name} is not in runs.tsv")
                try:
                    rec, raw = (t.extractfile(files[f"{name}/{f}"]).read() for f in ("record.json", "record.side.npz"))
                except KeyError:
                    refuse(f"{name}: a file is missing in the archive (state {row['state']})")
                rec = strict_json(rec, f"{name}'s record")
                check_run(name, rec, row, pattern if m else want[name], b)
                if rec["product"]["sha256"] in products:
                    refuse(f"{name}: another run has the same product")
                products.add(rec["product"]["sha256"])
                s = side_of(raw, rec, name)
                if m:
                    reps[b] = bins(s)
                else:
                    x[name] = bins(s)
                    if want[name]["class"] == "shifted":
                        raw_side[name] = s
                    if want[name]["class"] == "period":
                        events[name.split("_")[1]] = rec["n_rows"]
    n = d["replicas"]
    if sorted(reps) != list(range(1, n + 1)):
        refuse(f"the replicas are not 1 to {n}: {len(reps)} there")
    if set(x) != set(want):
        refuse(f"missing: {sorted(set(want) - set(x))[:5]}")
    more = {}
    if "again" in d:
        name, product, more["made again"], x[name] = made_again(d["again"], base, want)
        if product in products:
            refuse(f"again: {d['again']['by']} has the same product as another run")
    X = np.array([reps[b] for b in range(1, n + 1)])
    if np.unique(X, axis=0).shape[0] != n:
        refuse("two replicas are equal")
    return x, X, raw_side, {"variations": len(x), "replicas": n, "not used": len(seen & set(other)), "simulated events of the periods": events} | more


# ------------------------------------------------------------------------------------------------------------------ the blocks

def bands_of(x: dict, prefix: str, tail: str = "") -> dict[str, dict[int, np.ndarray]]:
    out: dict = {}
    for name, v in x.items():
        m = re.fullmatch(re.escape(prefix) + r"(.+)_(\d+)" + re.escape(tail), name)
        if m:
            out.setdefault(m[1], {})[int(m[2])] = v
    return out


def rows_of(v: dict[int, np.ndarray], n: int, band: str) -> np.ndarray:
    if sorted(v) != list(range(n)):
        refuse(f"band {band} has the variations {sorted(v)}, not 0 to {n - 1}")
    return np.array([v[i] for i in range(n)])


def systematics(x: dict, raw_side: dict, f: np.ndarray, w: np.ndarray, scale: np.ndarray) -> dict[str, np.ndarray]:
    """The parts of C_e without the statistics, as version 2's assembler makes them."""
    blocks = {}
    weights = bands_of(x, "S1_")
    if set(weights) != set(sa.EXPECT):
        refuse(f"the weight bands are not version 2's: {sorted(set(weights) ^ set(sa.EXPECT))}")
    for band, v in weights.items():
        blocks["C_band_" + band] = sa.mat_cov(rows_of(v, sa.EXPECT[band], band), w if band == sa.FLUX else None)
    lat = bands_of(x, "lat_", "_b-_j-")
    if set(lat) != set(sa.LATERAL_BANDS):
        refuse(f"the shifted bands are not version 2's: {sorted(lat)}")
    for band, v in lat.items():
        if band == sa.MINOS:                                 # X01: this shift also moves the flux, one factor for each of our pT bins
            v = {i: bins(raw_side[f"lat_{band}_{i}_b-_j-"] * scale[i][own_parent()][:, None]) for i in v}
        blocks["C_lat_" + band] = sa.mat_cov(rows_of(v, 2, band))
    q = NORMALIZATION * f
    blocks["C_normalization"] = np.outer(q, q)
    return blocks


def generators(x: dict, f: np.ndarray) -> np.ndarray:
    """s_k, relative; Tune v1 is the simulation's own prior and must give the central value bit for bit."""
    if not np.array_equal(x["ms139_tune_v1"], f):
        refuse("Tune v1 is not the central value, bit for bit")
    return np.array([x[f"ms139_{g}"] / f - 1.0 for g in GENERATORS])


def response(x: dict) -> np.ndarray:
    return sum(sa.mat_cov(np.array([x[f"mp1s1_{s}_{e}_b-_j-"] for e in ("m1", "p1")])) for s in va_primary())


def va_primary() -> tuple:
    import build_cresp
    return build_cresp.PRIMARY


def muon_sum(x: np.ndarray, parent: np.ndarray) -> np.ndarray:
    """A sum over the side grid's pT bins, 17 x 16 -> 14 x 16."""
    out = np.zeros((OWN_PT.size - 1, PZ.size - 1))
    np.add.at(out, parent, x)
    return out


def period_truth(P: str, look: dict, split: dict, lacking: np.ndarray, events: int, S: np.ndarray, Q: np.ndarray, w: float) -> tuple[np.ndarray, dict]:
    """One period's true cross section in the 205 bins. The look's counts have every true event, but only our own pT bins. Version 2's truth has the side grid's pT bins and
    lacks the events without a true q3 or W, about 1e-4 of all; ``lacking`` is how many of them the period should have in each side bin. So what an own bin has more than
    version 2's truth is shared among its side bins as those events are. ``S``, ``Q``: the period's part of the sums of their relative weights and of the squares, per side bin;
    ``w``: their mean (few_events). Second value: how far the two truths are apart, and the largest part of its limit that a bin uses."""
    if not np.array_equal(look["edges_0"], OWN_PT) or not np.array_equal(look["edges_1"], PZ):
        refuse(f"{P}: the true counts are on other edges")
    counts = np.asarray(look["denom_nd"], np.float64)
    own = counts / (np.asarray(look["flux"], np.float64)[:, None] * float(look["data_pot"]) * float(look["n_nucleons"])) * 1e4      # per bin; cm^2 per m^2
    if not all(np.array_equal(split[f"union_edges_{k}"], e) for k, e in enumerate(uc.UNION_EDGES)) or json.loads(str(split["meta"])).get("period") != P:
        refuse(f"{P}: version 2's truth is of another period or grid")
    fine = (split["union_xsec"].ravel() * uc.union_volume()).reshape(split["union_xsec"].shape).sum((2, 3, 4))                      # integrals, side pT x p-parallel
    up, published = own_parent(), np.searchsorted(PT, SIDE_PT[:-1], side="right") - 1
    old, none = muon_sum(fine, up), muon_sum(lacking, up)
    if not (np.all(own >= 0) and np.array_equal(old > 0, own > 0)):
        refuse(f"{P}: a bin is empty in one truth only, or below zero")
    if type(events) is not int or events < 1:
        refuse(f"{P}: {events} simulated events")
    more, ours = own - old, np.where((own > old) & (none > 0), none, 0.0)[up]
    side = fine + more[up] * np.where(ours > 0, lacking / np.where(ours > 0, ours, 1.0), fine / np.where(old > 0, old, 1.0)[up])
    per = events / own.sum()                                    # average simulated events per cross section
    off, part = 0.0, 0.0
    for new, was, to in ((own, old, up), (muon_sum(side, published), muon_sum(fine, published), published)):
        a, b, s, q = (x.ravel()[KEEP] for x in (new, was, muon_sum(S, to), muon_sum(Q, to)))
        big = np.maximum(a, b) > TRUTH_FLOOR * own.sum()
        n = per * np.maximum(a, b)[big]                         # the larger truth: a count that is far too small must not widen its limit
        apart = np.abs(a - b)[big] / np.maximum(a, b)[big]
        off, part = max(off, float(apart.max())), max(part, float((apart / (TRUTH_TOL + (s[big] + 4 * np.sqrt(q[big]) + 4 * w) / n)).max()))
    return bins(side / np.outer(np.diff(SIDE_PT), np.diff(PZ))), {"max_rel": off, "part_of_limit": part, "all_bins_rel": float(b.sum() / a.sum() - 1)}


def exposure_factors(raw: bytes, seen: dict) -> dict:
    """Every event file multiplies its weights by its own data exposure over its simulated exposure. Here: each period's ratio over that of all twelve playlists together."""
    d = strict_json(raw, "the exposures of the playlists")
    pot = {p: [d[k] for k in d if k.endswith(f"/runEventLoopOmniFold_{p}.root")] for P in PLAYLISTS for p in PLAYLISTS[P]}
    if any(len(v) != 1 for v in pot.values()):
        refuse("the exposures don't name each playlist once")
    data, sim = ({P: sum(float(pot[p][0][k]) for p in PLAYLISTS[P]) for P in PLAYLISTS} for k in ("dataPOTUsed", "mcPOTUsed"))
    if not all(v > 0 for v in (*data.values(), *sim.values())) or max(abs(data[P] / seen[P] - 1) for P in data) > 1e-12:
        refuse("the playlists' data exposures aren't those of the look")
    return {P: data[P] / sim[P] * sum(sim.values()) / sum(data.values()) for P in data}


def one_event(z: dict) -> float:
    """The mean truth weight of all true events in version 2's event file, also of those outside the bins."""
    return float((np.asarray(z["weights"], np.float64).sum() + z["outside"][1]) / (np.asarray(z["events"], np.float64).sum() + z["outside"][0]))


def few_events(z: dict, places: np.ndarray) -> tuple[np.ndarray, np.ndarray, float, dict]:
    """How heavy the 2,801 events without a true q3 or W are, over the mean of all true events, from version 2's event file: the sums of these relative weights and of their squares
    in each side bin, and their mean. It is printed before anything is compared, and a mean above 5 stops the program: then TRUTH_ALL would stop a correct run."""
    if not np.array_equal(z["edges_0"], SIDE_PT) or not np.array_equal(z["edges_1"], PZ) or not np.array_equal(z["events_lacking"], places):
        refuse("the sums of version 2's event file are on other edges, or have the events without a true q3 or W elsewhere")
    if int(places.sum()) != sum(LACKING.values()):
        refuse(f"{int(places.sum())} events without a true q3 or W, not {sum(LACKING.values())}")
    one = one_event(z)
    S, Q = np.asarray(z["weights_lacking"], np.float64) / one, np.asarray(z["squares_lacking"], np.float64) / one ** 2
    w, said = float(S.sum() / places.sum()), {}
    for what, to in (("our own", own_parent()), ("MINERvA's", np.searchsorted(PT, SIDE_PT[:-1], side="right") - 1)):
        s, m = muon_sum(S, to), muon_sum(places.astype(np.float64), to)
        r = s[m > 0] / m[m > 0]
        said[f"{what} pT edges"] = [float(r.min()), float(r.max())]
    print(f"relative weight of the events without a true q3 or W: mean {w:.4f}; smallest and largest mean of a bin: " + "; ".join(f"{k} {a:.4f} {b:.4f}" for k, (a, b) in said.items()), flush=True)
    if not w <= HEAVIEST:
        refuse(f"the events without a true q3 or W have a mean relative weight of {w:.2f}, above {HEAVIEST:g}: ask the director")
    return S, Q, w, {"mean": w, "smallest and largest mean of a bin": said}


def two_loops(z: dict, own: dict, old: dict, factor: dict) -> dict:
    """The periods' files against version 2's event file, as weighted counts in our own pT bins, summed over the periods after each is divided by its exposure factor. The limits
    were set by the director on 30 December 2026 before anybody had calculated either comparison: 1e-3 of the bin's total, or one mean event if that is more. First (2a) the events
    with a true q3 and W, which test only whether the two event loops agree; then (2b) those without, the same 2,801 events on both sides, so chance plays no part."""
    up, one = own_parent(), one_event(z)
    whole, lack, places = (muon_sum(np.asarray(z[k], np.float64), up) for k in ("weights", "weights_lacking", "events_lacking"))
    use = (whole > TRUTH_FLOOR * whole.sum()) | (places > 0)

    def joined(x):
        x = x.copy()
        x[PAIR[0]] = x[PAIR[1]] = x[PAIR[0]] + x[PAIR[1]]
        return x
    said = {"events_in_the_bins": int(z["events"].sum()), "one_event": one}
    for name, ours, theirs in (("2a, events with a true q3 and W", lambda: sum(old[P] / factor[P] for P in old), whole - lack),
                               ("2b, events without", lambda: sum((own[P] - old[P]) / factor[P] for P in own), lack)):      # not calculated if 2a stops
        part = (np.abs(joined(ours()) - joined(theirs)) / np.maximum(TRUTH_TOL * joined(whole), one))[use]
        said[name] = {"bins": int(use.sum()), "part_of_limit": float(part.max())}
        if not part.max() <= 1:
            refuse(f"comparison {name}: the periods' files and version 2's event file differ by {part.max():.2f} times the limit")
    published = muon_sum(np.asarray(z["weights"], np.float64), np.searchsorted(PT, SIDE_PT[:-1], side="right") - 1)
    for what, x, e in (("our own", whole, OWN_PT), ("MINERvA's", published, PT)):
        low = [divmod(int(i), PZ.size - 1) for i in KEEP if x.ravel()[i] <= TRUTH_FLOOR * whole.sum()]
        said[f"reported bins below the floor, {what} pT edges"] = [f"pT {e[i]:g}-{e[i + 1]:g}, p-parallel {PZ[k]:g}-{PZ[k + 1]:g}" for i, k in low]
        print(f"of the {KEEP.size} reported bins, {len(low)} are below {TRUTH_FLOOR:g} of the total ({what} pT edges)" + "".join(f"; {b}" for b in said[f"reported bins below the floor, {what} pT edges"]))
    return said


def period_truths(d: dict, base: Path, events: dict) -> tuple[dict, dict, dict]:
    """Each period's truth in the 205 bins, the exposure shares, and how well the two truths agree."""
    exact_keys(d, ("rule", "exposure", "added", "truths", "split", "event_sums", "playlists"), "inputs: periods")
    pinned_bytes(d["rule"], base, "the run periods' rule")
    e = vp.exposure_shares(pinned_bytes(d["exposure"], base, "the exposure readout"))
    z = arrays(pinned_bytes(d["added"], base, "the events without a true q3 or W"))
    where = np.asarray(z["events"])
    if str(z["run"]) != "ms139_tune_v1" or not np.array_equal(z["edges_pt"], SIDE_PT) or not np.array_equal(z["edges_pz"], PZ) or where.shape != (SIDE_PT.size - 1, PZ.size - 1) \
            or where.dtype.kind not in "iu" or np.any(where < 0):
        refuse("the places of the events without a true q3 or W are not counts of ms139_tune_v1 on the side grid")
    look, split = ({P: arrays(pinned_bytes(d[k][P], base, f"{P}'s {what}")) for P in vp.PER} for k, what in (("truths", "true counts"), ("split", "version 2 truth")))
    truth, two, whole = {}, {}, sum(n for n in events.values() if type(n) is int)
    for P in vp.PER:                                                          # is everything there, on the right edges? The limits come below
        period_truth(P, look[P], split[P], where * (events[P] or 0) / whole, events[P], where, where, 1.0)
    sums = arrays(pinned_bytes(d["event_sums"], base, "the sums of version 2's event file"))
    S, Q, w, heavy = few_events(sums, where)
    own = {P: np.asarray(look[P]["denom_nd"], np.float64) for P in vp.PER}
    unit = {P: np.asarray(look[P]["flux"], np.float64)[:, None] * float(look[P]["data_pot"]) * float(look[P]["n_nucleons"]) / 1e4 for P in vp.PER}
    old = {P: muon_sum((split[P]["union_xsec"].ravel() * uc.union_volume()).reshape(split[P]["union_xsec"].shape).sum((2, 3, 4)), own_parent()) * unit[P] for P in vp.PER}
    seen = {P: float(look[P]["data_pot"]) * float(np.mean(look[P]["flux"])) for P in vp.PER}      # version 2's share is exposure times mean flux (fd_rpd_inputs.exposure_shares)
    off = max(abs(seen[P] / sum(seen.values()) - e[P]) for P in e)
    if off > 1e-6:
        refuse(f"the exposure shares are {off:.1e} off the look's exposures times flux")
    factor = exposure_factors(pinned_bytes(d["playlists"], base, "the exposures of the playlists"), {P: float(look[P]["data_pot"]) for P in vp.PER})
    loops = two_loops(sums, own, old, factor)
    for P in vp.PER:
        e_P = events[P] / whole                                               # the period's part of the simulated events
        truth[P], two[P] = period_truth(P, look[P], split[P], where * e_P, events[P], S * e_P, Q * e_P, w)
        if not np.all(truth[P] > 0):
            refuse(f"{P}: a reported bin has no true event")
    if max(t["part_of_limit"] for t in two.values()) > 1 or max(abs(t["all_bins_rel"]) for t in two.values()) > TRUTH_ALL:
        refuse(f"the two truths of a period differ by more than their limits: {two}")
    return truth, e, {"two_truths": two, "exposure_max_off": off, "exposure_factors": factor, "weight_of_the_events_without_a_true_q3_or_W": heavy, "two_event_loops": loops}


def periods(d: dict, base: Path, x: dict, events: dict) -> tuple[np.ndarray, dict]:
    """C_PL, relative: each period's result over its own truth, against their mean weighted with the exposure."""
    truth, e, said = period_truths(d, base, events)
    return au.p_block({P: x[f"5b_{P}_b-_j-"] / truth[P] for P in vp.PER}, e)[0], said


def scaler(d: dict | None, base: Path, n: int = 205):
    """(what the readout says, C_e relative -> C_e enlarged, relative)."""
    if d is None:
        return "not given: trial", lambda C: C
    exact_keys(d, ("rule", "kind", "matrix"), "inputs: scale")
    pinned_bytes(d["rule"], base, "the scale factors' rule")
    if d["kind"] == "none" and d["matrix"] is None:
        return "none: the two covariances are the same", lambda C: C
    if d["kind"] not in ("L", "added") or d["matrix"] is None:
        refuse("the scale is none without a matrix, or L or added with one")
    M = np.asarray(arrays(pinned_bytes(d["matrix"], base, "the scale's matrix"))["matrix"], np.float64)
    if M.shape != (n, n) or not np.isfinite(M).all():
        refuse(f"the scale's matrix is {M.shape}, or not finite")
    if d["kind"] == "L":
        return "L C_e L^T", lambda C: va.mirrored(M @ C @ M.T)
    problem(M, "the added matrix")
    return "C_e + D", lambda C: C + va.mirrored(M)


def problem(C: np.ndarray, name: str) -> None:
    """Version 2's control 7."""
    if not np.isfinite(C).all() or np.abs(C - C.T).max() > 1e-12 * np.abs(C).max():
        refuse(f"{name} is not finite and symmetric")
    e = np.linalg.eigvalsh((C + C.T) / 2)
    if e.min() < -1e-12 * e.max():
        refuse(f"{name} has a negative eigenvalue, {e.min() / e.max():.1e} of the largest")


# ------------------------------------------------------------------------------------------------------------------ the noise of the replicas

def noise_study(S: np.ndarray, V: np.ndarray, grow, rest: np.ndarray, n: int, matrices: int, vectors: int, seed: int) -> dict:
    """chi2 = d^T C(S_n)^-1 d for made-up differences d drawn from C(S), with S_n the covariance of n made-up replicas drawn from S, and C(S) = grow(S + V) + rest.
    S, the replicas' own covariance, stands in for the unknown true one. Second stand-in: the same with S's correlations halved."""
    if n <= S.shape[0]:
        refuse(f"{n} replicas are too few for a joint test of {S.shape[0]} bins")
    rng, p, out = np.random.default_rng(seed), S.shape[0], {}
    for name, A in (("replicas' covariance", S), ("with its correlations halved", (S + np.diag(np.diag(S))) / 2)):
        L, T = np.linalg.cholesky(A), np.linalg.cholesky(grow(A + V) + rest)
        chi2 = []
        for _ in range(matrices):
            X = rng.standard_normal((n, p)) @ L.T
            K = np.linalg.cholesky(grow(np.cov(X, rowvar=False) + V) + rest)
            chi2.append((np.linalg.solve(K, T @ rng.standard_normal((p, vectors))) ** 2).sum(0))
        a = np.sort(np.concatenate(chi2))
        per = np.array([[np.mean(c), np.quantile(c, .95)] for c in chi2])
        plain = {q: float(np.quantile(np.random.default_rng(seed + 1).chisquare(p, 2_000_000), q)) for q in (.95, .99)}
        out[name] = {"mean_chi2_over_bins": float(a.mean() / p), "mean_error": float(per[:, 0].std(ddof=1) / np.sqrt(matrices) / p),
                     "rejected_at_the_usual_limit": {f"{1 - q:.0%}": float((a > v).mean()) for q, v in plain.items()},
                     "usual_limit": {f"{1 - q:.0%}": v for q, v in plain.items()},
                     "corrected_limit": {f"{1 - q:.0%}": float(np.quantile(a, q)) for q in (.95, .99)}, "draws": int(a.size)}
    return out


# ------------------------------------------------------------------------------------------------------------------ the result

def percent(C_rel: np.ndarray, on: np.ndarray | None = None) -> dict:
    s = 100 * np.sqrt(np.clip(np.diag(C_rel), 0, None))
    s = s if on is None else s[on]
    return dict(zip(("median", "p16", "p84", "largest"), (float(v) for v in np.quantile(s, (.5, .16, .84, 1)))))


def eigen(C_rel: np.ndarray) -> dict:
    s = np.sqrt(np.diag(C_rel))
    e, c = np.linalg.eigvalsh(C_rel), np.linalg.eigvalsh(C_rel / np.outer(s, s))
    return {"rank_above_1e-12": int((e > 1e-12 * e.max()).sum()), "smallest_over_largest": float(e[0] / e[-1]), "ten_smallest_relative": e[:10].tolist(), "largest_relative": float(e[-1]),
            "ten_smallest_of_correlation": c[:10].tolist(), "condition_number_of_correlation": float(c[-1] / c[0])}


def views() -> dict[str, np.ndarray]:
    """Sums of the 205 bins: over p-parallel, over pT, and all."""
    i, k = np.divmod(KEEP, PZ.size - 1)
    return {"P-pT": (i[None] == np.arange(PT.size - 1)[:, None]) * 1.0, "P-pz": (k[None] == np.arange(PZ.size - 1)[:, None]) * 1.0, "TOT": np.ones((1, KEEP.size))}


GROUPS = {"interaction": "neutrino interaction and nuclear effects", "flux": "flux", "detector": "GEANT and MINOS efficiency", "lateral": "muon energy, angle and resolution",
          "stat": "statistics", "normalization": "normalization"}


def build(d: dict, base: Path) -> tuple[dict, dict]:
    exact_keys({k: v for k, v in d.items() if k != "again"}, KEYS, "inputs")
    if d["schema"] != "cov2d-inputs/1" or d["status"] not in ("REAL", "TRIAL") or type(d["replicas"]) is not int or d["replicas"] < 2:
        refuse("the inputs file is not cov2d-inputs/1, REAL or TRIAL, with a number of replicas")
    if d["status"] == "REAL" and (d["replicas"] != 2000 or d["periods"] is None or d["scale"] is None):
        refuse("a REAL run needs 2,000 replicas, the run periods and an answer on the scale factors")
    exact_keys(d["central"], ("record", "side"), "inputs: central")
    rec = strict_json(pinned_bytes(d["central"]["record"], base, "the central record"), "the central record")
    good(rec, "the central value")
    f = bins(side_of(pinned_bytes(d["central"]["side"], base, "the central side file"), rec, "the central value"))
    if not np.all(f > 0):
        refuse("a central value is not positive")
    x, X, raw_side, counts = read_runs(d, base)
    w = va.flux_weights(pinned_bytes(d["flux_constraint"], base, "the flux constraint file"))
    _, factor = va.x01_factors(pinned_bytes(d["x01"], base, "X01"))

    ff = np.outer(f, f)
    blocks = {"C_stat": np.cov(X, rowvar=False, ddof=1), **systematics(x, raw_side, f, w, factor)}
    blocks = {k: va.mirrored(C) / ff for k, C in blocks.items()}                     # relative from here on
    s = generators(x, f)
    C_model, C_resp = va.mirrored(s.T @ s), response(x) / ff
    if not all(np.array_equal(x["mp1s1_zero_b-_j-"], v) for k, v in x.items() if k.startswith("mp1s1_")) or C_resp.any():
        refuse("a detector response for E_avail changes the result in pT and p-parallel")
    checks = {"runs": counts, "Tune v1 equals the central value bit for bit": True, "the detector response changes nothing": True}
    C_PL = np.zeros_like(ff)
    if d["periods"] is not None:
        C_PL, checks["periods"] = periods(d["periods"], base, x, counts["simulated events of the periods"])
        C_PL = va.mirrored(C_PL)
    rest = C_model + C_resp + C_PL
    V_sys = sum(C for k, C in blocks.items() if k != "C_stat")
    C_e = blocks["C_stat"] + V_sys
    said, grow = scaler(d["scale"], base)
    total = {"without": C_e + rest, "with": grow(C_e) + rest}
    for k, C in {**blocks, "C_model": C_model, "C_PL": C_PL, "C_e enlarged": grow(C_e), **total}.items():
        problem(C, k)

    groups: dict[str, np.ndarray] = {}
    for k, C in blocks.items():
        g = GROUPS[va.group_of(k)]
        groups[g] = groups.get(g, 0) + C
    groups |= {"choice of generator": C_model, "run periods": C_PL, "scale factors": grow(C_e) - C_e}
    high = PZ[KEEP % (PZ.size - 1)] >= GIBUU_CUT
    n = d["noise"]
    exact_keys(n, ("matrices", "vectors", "seed"), "inputs: noise")
    noise = {"without": noise_study(blocks["C_stat"], V_sys, lambda C: C, rest, d["replicas"], n["matrices"], n["vectors"], n["seed"])}
    noise["with"] = noise["without"] if np.array_equal(total["with"], total["without"]) else noise_study(
        blocks["C_stat"], V_sys, grow, rest, d["replicas"], n["matrices"], n["vectors"], n["seed"])
    lead = np.argmax([np.diag(C) for k, C in groups.items()], 0)
    A = views()
    out = {"f": f, "area": AREA, "bins": KEEP, "edges_pt": PT, "edges_pz": PZ, "X_stat": X, "S_generators": s, "generator_too_small": high,
           **{f"V_{k}": va.mirrored(C) * ff for k, C in total.items()}, **{f"part/{k}": C * ff for k, C in groups.items()}, **{f"block/{k}": C * ff for k, C in blocks.items()}}
    marg = {}
    for v, M in A.items():
        g = M @ f
        out[f"{v}/f"] = g
        for k in total:
            out[f"{v}/V_{k}"] = va.mirrored(M @ (total[k] * ff) @ M.T)
        marg[v] = {k: percent(out[f"{v}/V_{k}"] / np.outer(g, g)) for k in total} | {"parts_without": {p: percent(M @ (C * ff) @ M.T / np.outer(g, g)) for p, C in groups.items()}}
    readout = {
        "schema": "cov2d/1", "status": "PRELIMINARY" if d["status"] == "REAL" else "TRIAL, NOT A RESULT", "replicas": d["replicas"],
        "run_periods": "in both covariances" if d["periods"] is not None else "LEFT OUT: trial", "scale_factors": said, "checks": checks,
        "percent_of_the_cross_section": {**{k: percent(C) | {"largest_part_in_bins": int((lead == i).sum())} for i, (k, C) in enumerate(groups.items())},
                                         **{f"total {k} the scale factors": percent(C) for k, C in total.items()}},
        "generator_part": {"what": "GiBUU has weight 1 above p-parallel = 10 GeV/c by construction, so in these bins the generator part is too small, and that isn't agreement",
                           "bins_too_small": int(high.sum()), "of": int(high.size), "p_parallel_from": GIBUU_CUT, "all_bins": percent(C_model), "without_these_bins": percent(C_model, ~high),
                           "these_bins_alone": percent(C_model, high),
                           "each_generator": {g: {"without_these_bins": percent(np.diag(v ** 2), ~high), "these_bins_alone": percent(np.diag(v ** 2), high)} for g, v in zip(GENERATORS, s)},
                           "total_without_these_bins": {k: percent(C, ~high) for k, C in total.items()}},
        "eigenvalues": {k: eigen(C) for k, C in total.items()}, "joint_test_205_bins": noise, "sums": marg,
        "bands_that_change_nothing": sorted(k for k, C in blocks.items() if not np.diag(C).any())}
    return out, readout


def table(r: dict) -> str:
    """SUMMARY.md: the same numbers, to read."""
    row = lambda k, v: f"| {k} | {v['median']:.2f} | {v['p16']:.2f} to {v['p84']:.2f} | {v['largest']:.1f} |"  # noqa: E731
    g, lines = r["generator_part"], [f"# The covariance in pT and p∥ ({r['status']})", "", f"{r['replicas']} replicas. Run periods: {r['run_periods']}. Scale factors: {r['scale_factors']}.", "",
                                     "| part, % of the cross section in the 205 bins | median | middle 68 % of bins | largest |", "|---|---:|---:|---:|"]
    lines += [row(k, v) for k, v in r["percent_of_the_cross_section"].items()]
    lines += ["", f"**The generator part is too small in {g['bins_too_small']} of the {g['of']} bins** (p∥ above {g['p_parallel_from']:.0f} GeV/c): {g['what']}.", "",
              "| generator part | median | middle 68 % of bins | largest |", "|---|---:|---:|---:|", *(row(k.replace("_", " "), g[k]) for k in ("all_bins", "without_these_bins", "these_bins_alone"))]
    for k, e in r["eigenvalues"].items():
        lines += ["", f"**Covariance {k} the scale factors:** rank {e['rank_above_1e-12']} of {g['of']}; smallest over largest eigenvalue {e['smallest_over_largest']:.2e}; condition number of the correlation {e['condition_number_of_correlation']:.2e}."]
        for name, n in r["joint_test_205_bins"][k].items():
            lines += [f"- Joint test, {name}: a right model gives χ²/{g['of']} = {n['mean_chi2_over_bins']:.3f} on average; it is rejected in {100 * n['rejected_at_the_usual_limit']['5%']:.1f} % at the usual 5 % limit "
                      f"({n['usual_limit']['5%']:.1f}). Corrected limits: {n['corrected_limit']['5%']:.1f} (5 %), {n['corrected_limit']['1%']:.1f} (1 %)."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--inputs", type=Path, required=True)
    ap.add_argument("--expect-inputs-sha256", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    raw = pinned_bytes({"path": str(a.inputs.resolve()), "sha256": a.expect_inputs_sha256}, a.inputs.parent, "the inputs file")
    if os.path.lexists(a.out):
        refuse(f"{a.out} exists")
    out, readout = build(strict_json(raw, "the inputs file"), a.inputs.resolve().parent)
    readout |= {"inputs_sha256": a.expect_inputs_sha256, "program_sha256": sha(Path(__file__).read_bytes()), "version_2_code_sha256": va.code_digests() | {Path(m.__file__).name: sa.sha256(Path(m.__file__)) for m in (au, vp)}}
    os.umask(0o077)
    a.out.mkdir()
    buf = io.BytesIO()
    np.savez(buf, **out)
    for name, b in (("cov2d.npz", buf.getvalue()), ("readout.json", (json.dumps(readout, indent=1, allow_nan=False) + "\n").encode()), ("SUMMARY.md", table(readout).encode())):
        (a.out / name).write_bytes(b)
        print(sha(b), a.out / name)
    print(f"{readout['status']}: {readout['checks']['runs']}; run periods {readout['run_periods']}; scale factors {readout['scale_factors']}. All checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
