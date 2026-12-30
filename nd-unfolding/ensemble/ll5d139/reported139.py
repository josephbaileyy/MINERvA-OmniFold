#!/usr/bin/env python3
"""The additional reading of LL5D-139's 300 pseudo-experiments per tune: the five hadronic spectra with the REPORTED uncertainty, 2,000 replicas per tune.

    reported139.py control2 --producer-repo D --root D --data-files F --added-root D --added-files F --out NEW_DIR
    reported139.py prepare <files> --out NEW_DIR
    reported139.py read    <files> --prepared DIR/prepare.json --expect-prepared-sha256 H --pairs-readout F --pairs-bins F (each with its --expect-...-sha256 H) --out NEW_DIR

<files> are those of joint205_139.py, with the same three groups of members (first, own, new), and, each with its --expect-...-sha256 H:
    --rule F          the bound rule of this reading; the program makes no choice of its own
    --seeds F         ``ll5d139-reported-seeds/1``: {"seeds": {TUNE: {TABLE: {"tested": N, "scaling": N}}}}
    --added-files F   ``ll5d139-added-files/1``: {"members": {NAME: [PATH, SHA256]}}, paths below --added-root; the sums have to be those of ADDED

Three readings, always side by side. The pseudo-experiments and their errors are the same in all three; only the covariance changes:
    tested     the bound reading's covariance (own weights, 2,000 replicas)
    scaled     the same + the scaling of the fluctuations: W (V_F - C_e) W^T, with V_F from the tune's own C_e and version 1's three factors
    reported   the same + the scaling + the energy response + the run periods, the last two carried over from data as relative uncertainties

control2  control 2 alone, for a try before the rule is bound. It takes the data's result and version 2's files only: no replica, no pseudo-experiment, no file of a tune.
          It prints pass, or STOP with the name of the part that failed
prepare   the covariances, the conditions for a joint count and every expected count. It opens no pseudo-experiment but to compare its sha256
read      runs with the same code only. It builds the same covariances again, compares them with the stored ones, and only then forms the errors: the counts and the chances

The arithmetic is the measurement's own: b5d_build.fluctuation_block, s1_assemble.mat_cov and fd_ct_5b_audit.p_block, unchanged, and for the tested covariance
joint205_139.covariance. Controls, each a STOP with nothing written: 1, without the added terms the bound reading comes back; 2, on data the added terms are the ones
that version 2 committed; 3, version 1's C_e gives version 1's V_F; 4, the five spectra made from sets of grid cells are the bound ones. (5 is in the tests.)

Standard output has checksums only; the numbers are in the files. MEASURES, when run: counts beside the numbers expected. CANNOT AUTHORIZE: a verdict, a change to
the bound verdicts or to an error bar, or a sentence in the note. Exit: 0 written, 3 STOP.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

_HERE = Path(__file__).resolve().parent
ND = _HERE.parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
import bind139  # noqa: E402
import ens_ll5d_139 as e139  # noqa: E402
import hadronic139 as had  # noqa: E402
import joint205_139 as j205  # noqa: E402
import pairs139  # noqa: E402
import read139  # noqa: E402
from read139 import need  # noqa: E402

SCHEMA = "ll5d139-reported/1"
SCHEMA_SEEDS, SCHEMA_ADDED = "ll5d139-reported-seeds/1", "ll5d139-added-files/1"
RC_STOP = 3
N_VECTORS = 2_000_000
MATRICES = "covariances.npz"
CENTRAL = "data_b-_j-"
SPECIES, PERIODS = ("proton", "meson", "em", "other"), ("PA", "PB", "PC")
AXES = ("pt", "pz", "eavail", "q3", "w")
#: reading -> the terms that it adds to the tested covariance
READINGS = {"tested": (), "scaled": ("scaling",), "reported": ("scaling", "response", "periods")}
DRAWS = {"tested": (), "scaling": ("scaling",)}                     # what the made-up errors are drawn from. Never the energy response or the run periods
MAIN = {"tested": "tested", "scaled": "scaling", "reported": "scaling"}       # whose expected count is the main one
_S = "docs/orchestration/state/"
_B5D, _FD, _V2 = _S + "ben-b-20261124/blocks5d-20261124/record/", _S + "measurement-paper/5d-community-20261024/fd/", _S + "v2-5d-20261222/"
PINS = {
    "factors": (_B5D + "blocks5d.json", "c465768b490acc96515c5340585b8ff1f14735254f269af605ffaf182ae521f9"),
    "version 1's V_F": (_B5D + "V_F.csv", "763f14c6ace6e69109fc11ded75d8654615fe55d5e53281e9911bc5318a03e93"),
    "version 1's C_e": (_FD + "with-cpl/data-product/fd_data_product_cpl_C_e.csv", "222c4dd4efef0780c408b82caa8d360723bc8b73b784885789f374a624e6c715"),
    "exposure": (_FD + "readout/fd_ct_5b_periods.json", "a5b17895b1189543d773e94717e14cd9b1409535e366c96788f94bf6f40759db"),
    "run periods": (_V2 + "fd/readout/fd_ct_5b_periods.json", "9d468ca31026af138d90a4ed73ffb5711e7c53d17df7d5b7420f52044476199c"),
    "response": (_V2 + "fd/data-product/fd_data_product_C_resp.csv", "70b227009ce2b1ce2e096ab892fb1fd8fd3d92e7ae7c5b34b7d754a4c2e99203"),
    "projection": (_V2 + "projection/projection/projection.json", "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2"),
}
#: version 2's fourteen histograms behind the two terms that are known from data only
ADDED = {
    "em_m1": "5dc1ff8c2f4ec6cd2ed03879f498fc210e530e4ee385c31d516b3ef27fad757a", "em_p1": "59050e6858bb8709d8b92d9e7d8b114f753743619d7d253c63f51b4e59350b07",
    "meson_m1": "1ca99dd4bab87a8380bcd791036f947501ae5b03debda09515a78a98475756c6", "meson_p1": "a281cdafade42a587fbae06d92286dab91a688d2bfc57cbd74b99bcc5570b21d",
    "other_m1": "15ecad0394e2be73c39f80d61ebd7ab732973e4fcc44370dbb5d04dec23df078", "other_p1": "346c94e7e0209bd84c31f1003675d1b73e5b68b9fe5c9fe392b3e85c160cd388",
    "proton_m1": "72704e5b4c42905fb548cada140c81a904976ef2225f554f8dff2db72ace946b", "proton_p1": "b88bd9a053b4062f9516c3ed09daf048dc3567d7a83af85c22cd36e04ac4de91",
    "PA": "a9d3afc7a516ff1d18a10f35a7100377f63502ac05fdaa9fef11ea45a9158469", "PB": "aad1cd55a9783d8dac4933dfd4bb2639d206a5567b470c523872413b44f8004a",
    "PC": "fc97cc60a1bd4987fd2aa7d8a09f4e8c13e1c272c64dec3c3efbcc68e9c54fc9", "truth_PA": "ee63628aea120118830c47c84c4fe25b2d54cf985552294a612cdb7fdceaaacb",
    "truth_PB": "77001f71e1093c8b27659e6553e454bb99f855aeff717cf0122b2198580eab97", "truth_PC": "419826948e575f8d305d19e27c896c2f92833170b3b2a6fae1548074b0287ed4",
}
_SCALING = "The scaling was measured with pseudo-experiments of these same two generator tunes, at a pion mass of 135 MeV. So this reading is not an independent test of it."
#: what stands beside every number of a reading
SAYS = {"tested": "The bound reading's covariance.", "scaled": _SCALING,
        "reported": _SCALING + " Energy response and run periods are carried over from data as relative uncertainties, which is an assumption. The pseudo-experiments never vary "
                               "them. The count is compared with the expected count beside it, not with 68.27%."}
#: the bins of the bound reading, 96 in all
N_TESTED = {"eavail": 7, "q3": 7, "w": 6, "eavail_q3": 34, "eavail_w": 42}


# -------------------------------------------------------------------------------------------------------- the programs

def programs() -> SimpleNamespace:
    """pairs139's programs, and the two functions of the measurement that it doesn't use."""
    p = pairs139.programs()
    p.b5d = read139.load_b5d()
    import fd_ct_5b_audit
    need(Path(fd_ct_5b_audit.__file__).read_bytes() == (ND / "fd_ct_5b_audit.py").read_bytes(), "fd_ct_5b_audit.py is not this checkout's")
    p.p_block = fd_ct_5b_audit.p_block
    return p


# ------------------------------------------------------------------------------------------------ the bins, as sets of cells

class Tables:
    """Every table of bins as sets of cells of the union grid: the five spectra, the sixteen regions, and sums139's table of bins (``more``)."""

    def __init__(self, definition: Path, more: dict, m: dict, p):
        v, h, sa = p.v, p.h, m["sa"]
        self.v, at = v, np.unravel_index(np.arange(v.VOLUME.size), v.SHAPE)
        number = {s: np.ravel_multi_index([at[2 + k] for k in keep], [h.HADRONIC[k] for k in keep]) for s, keep in h.SPECTRA.items()}
        self.cells = {s: [np.flatnonzero(x == i) for i in range(h.N_BINS[s])] for s, x in number.items()}
        fine = np.asarray(sa.fine_map(definition)).reshape(v.MUON[0], *v.SHAPE[1:])
        self.region = fine[v.common.union_to_fine_pt(v.UNION, v.FINE)].ravel()
        self.cells["cells"] = [np.flatnonzero(self.region == r) for r in range(16)]
        need(not set(more) & {*self.cells, *v.EDGE_SETS, "sums"}, "an added table has a name that the readers use themselves")
        self.names = {s: [had.bin_name(s, i, p) for i in range(h.N_BINS[s])] for s in h.SPECTRA}
        for name, bins in more.items():
            self.cells[name], self.names[name] = [self.boxes(b, at) for b in bins], [b["name"] for b in bins]
        self.more = tuple(more)

    def boxes(self, b: dict, at) -> np.ndarray:
        """The cells of one bin. A limit has to be an edge of the grid, and no cell may count twice."""
        need(set(b) == {"name", "boxes"} and b["boxes"], "a bin needs a name and at least one box")
        times = np.zeros(self.v.VOLUME.size, int)
        for box in b["boxes"]:
            need(set(box) <= set(AXES), f"{b['name']}: an axis that doesn't exist")
            inside = np.ones(times.size, bool)
            for axis, (low, high) in box.items():
                k = AXES.index(axis)
                e = self.v.UNION[k]
                i, j = (int(np.argmin(np.abs(e - x))) for x in (low, high))
                need(abs(e[i] - low) <= 1e-9 and abs(e[j] - high) <= 1e-9 and i < j, f"{b['name']}: a limit on {axis} is not an edge of the grid")
                inside &= (at[k] >= i) & (at[k] < j)
            times += inside
        need(times.max() == 1, f"{b['name']}: a cell is in two boxes")
        return np.flatnonzero(times)

    def content(self, union) -> np.ndarray:
        u = np.asarray(union, float)
        need(u.shape == self.v.SHAPE and np.isfinite(u).all(), "not a finite histogram on the union grid")
        return u.ravel() * self.v.VOLUME

    def project(self, union, names=None) -> dict[str, np.ndarray]:
        c = self.content(union)
        return {k: np.array([c[i].sum() for i in self.cells[k]]) for k in names or self.cells}

    def overlap(self, name: str, union) -> tuple[np.ndarray, np.ndarray]:
        """W[b, R] = g(b and R) / g(R), as v2_projection.overlap forms it, and each bin's share inside the sixteen regions."""
        c = self.content(union)
        both = np.array([np.bincount(self.region[i][self.region[i] >= 0], weights=c[i][self.region[i] >= 0], minlength=16) for i in self.cells[name]])
        total = np.array([c[i].sum() for i in self.cells[name]])
        return both / np.array([c[i].sum() for i in self.cells["cells"]]), np.divide(both.sum(axis=1), total, out=np.zeros_like(total), where=total != 0)


class Place(had.Place):
    """hadronic139's bins, unchanged, and sums139's table."""

    def __init__(self, cells, definition: Path, p, tables: Tables):
        super().__init__(cells, definition, p)
        self.tables = tables

    def project(self, union, fine, scale=None) -> dict:
        out = super().project(union, fine, scale)
        if self.tables.more:
            u = np.asarray(union, float)
            out |= self.tables.project(u if scale is None else u * scale[self.hadronic.parent][:, None, None, None, None], self.tables.more)
        return out


# ------------------------------------------------------------------------------------------------------------ the files

def table_of(raw: bytes, schema: str, key: str) -> dict:
    d = json.loads(raw)
    need(d.get("schema") == schema and isinstance(d.get(key), dict), f"not {schema}")
    return d[key]


def read_seeds(a, tables, p) -> dict:
    """Two seeds per tune and table, all different, and none that a bound reading used."""
    d = table_of(read139.pinned(a.seeds, a.expect_seeds_sha256), SCHEMA_SEEDS, "seeds")
    need(sorted(d) == sorted(p.v.TUNES) and all(sorted(x) == sorted(tables) and all(sorted(y) == sorted(DRAWS) for y in x.values()) for x in d.values()),
         "the seeds are not two per tune and table")
    new = [n for x in d.values() for y in x.values() for n in y.values()]
    used = {n for x in (*had.SEEDS.values(), *had.NOISE_SEEDS.values()) for n in x} | set(j205.SEEDS.values()) | set(p.v.SEEDS.values())
    need(all(type(n) is int and n > 0 for n in new) and len(set(new)) == len(new) and not used & set(new), "a seed is used twice, or by an earlier reading")
    return d


def read_added(a, files, tables: Tables, v) -> dict[str, dict]:
    """Version 2's eight response unfoldings and three periods with their truths, in every table of bins."""
    d = table_of(read139.pinned(a.added_files, a.expect_added_files_sha256), SCHEMA_ADDED, "members")
    need({n: x[1] for n, x in d.items()} == ADDED, "the added files are not version 2's fourteen")
    out = {}
    for n, (path, want) in d.items():
        need(not Path(path).is_absolute() and ".." not in Path(path).parts, f"{n}: a bad path")
        z = files.npz(a.added_root / path, want, f"added/{n}")
        meta = json.loads(str(z["meta"]))
        need((meta.get("schema"), meta.get("definition")) == ("ensemble-union/1", "139"), f"{n}: not a union histogram at 139")
        need(all(np.array_equal(z[f"union_edges_{i}"], x) for i, x in enumerate(v.UNION)), f"{n}: other bin edges")
        need(not n.startswith("truth_") or meta.get("period") == n[-2:], f"{n}: a truth of another period")
        out[n] = tables.project(z["union_xsec"])
    return out


def exposure(files, p) -> dict[str, float]:
    e = json.loads(pinned(files, "exposure", p)).get("constants", {}).get("exposure_share")
    need(isinstance(e, dict) and set(e) == set(PERIODS) and all(0 < x < 1 for x in e.values()) and abs(sum(e.values()) - 1) <= 1e-12, "not three exposure shares that sum to 1")
    return {k: float(e[k]) for k in PERIODS}


def pinned(files, key: str, p) -> bytes:
    path, want = PINS[key]
    return files.raw(p.v.REPO / path, want, path)


def matrix16(raw: bytes) -> np.ndarray:
    head, *rows = [x.split(",") for x in raw.decode().splitlines()]
    names = [f"R{i:02d}" for i in range(16)]
    need(head == ["cell", *names] and [r[0] for r in rows] == names, "not a matrix of the sixteen regions")
    return np.array([[float(x) for x in r[1:]] for r in rows])


# ------------------------------------------------------------------------------------------------------ the added terms

def factors(files, p) -> dict:
    """Version 1's three factors, after control 3: its C_e gives its V_F."""
    f = json.loads(pinned(files, "factors", p))["fluctuation"]
    trig = {r: f["trigger"][f"R{r + 1}"] for r in range(len(p.b5d.BANDS))}
    got, want = p.b5d.fluctuation_block(matrix16(pinned(files, "version 1's C_e", p)), trig)[0], matrix16(pinned(files, "version 1's V_F", p))
    need(np.abs(got - want).max() <= 1e-12 * np.abs(want).max(), "control 3: version 1's C_e doesn't give version 1's V_F")
    return trig


def scaling16(at16: dict, trig: dict, p) -> tuple[np.ndarray, dict]:
    """V_F - C_e in the sixteen regions, with the groups of eigenvectors from this C_e: the tested covariance without the generators' spread."""
    Ce = sum(x for k, x in at16["blocks"].items() if k != "model")
    w, _ = p.b5d.eig_sorted(Ce)
    need(len(Ce) == 16 and w[-1] > p.b5d.KEEP_REL * w[0], "one of the sixteen modes of C_e is lost")
    D = p.b5d.fluctuation_block(Ce, trig)[0] - Ce
    lam = np.linalg.eigvalsh((D + D.T) / 2)
    need(lam[-1] > 0 and lam[0] >= -1e-12 * lam[-1], "V_F - C_e is not a covariance, so nothing can be drawn from it")
    return (D + D.T) / 2, {f"{j}/{j + 1}": float(w[j - 1] / w[j]) for _, j in p.b5d.BANDS[:-1]}


def response(added: dict, where: str, use, ratio, sa) -> np.ndarray:
    """For each particle group half the difference of its two data unfoldings, times ``ratio``; the product with itself, summed over the four."""
    x = lambda n: added[n][where][use]  # noqa: E731
    return sum(sa.mat_cov(np.array([x(f"{s}_m1"), x(f"{s}_p1")])) for s in SPECIES) * np.outer(ratio, ratio)


def periods(added: dict, where: str, use, X, shares: dict, p) -> np.ndarray:
    """p_block's relative covariance of the three periods' ratios of data to simulation, times X X^T."""
    T = {P: added[f"truth_{P}"][where][use] for P in PERIODS}
    need(all((x > 0).all() for x in T.values()), f"{where}: a period's truth is not positive in a tested bin")
    return p.p_block({P: added[P][where][use] / T[P] for P in PERIODS}, shares)[0] * np.outer(X, X)


def with_terms(C, terms: dict, names) -> np.ndarray:
    for k in names:
        C = C + terms[k]
    return C


def covariances(t: str, s: str, use, x: dict, w: dict, m: dict, p) -> dict:
    """One table at one tune: the bound reading's covariance, the three added terms, and the covariance of each reading."""
    at = j205.covariance(t, "own", range(1, j205.N_ALL + 1), s, use, w, m, p.v)
    X, F = at["X_T"], w["got"][CENTRAL]["X"][s][use]
    W, share = (y[use] for y in x["tables"].overlap(s, x["central"][t]))
    terms = {"scaling": W @ x["scaling"][t] @ W.T, "response": response(x["added"], s, use, X / F, m["sa"]), "periods": periods(x["added"], s, use, X, x["exposure"], p)}
    need(np.array_equal(with_terms(at["C"], {k: 0 * y for k, y in terms.items()}, terms), at["C"]), "control 1: with the added terms off, the covariance is another one")
    C = {r: with_terms(at["C"], terms, names) for r, names in READINGS.items()}
    need(all(np.isfinite(y).all() and (np.diag(y) > 0).all() for y in C.values()), f"{t}: {s}: a covariance has a bad diagonal")
    return {"at": at, "terms": terms, "C": C, "inside": share, "ratio": X / F}


# ------------------------------------------------------------------------------------------------------------ controls

def near(A, B, scale) -> bool:
    A, B = np.asarray(A, float), np.asarray(B, float)
    return A.shape == B.shape and bool(np.isfinite(A).all() and np.isfinite(B).all() and (np.abs(A - B) <= 1e-10 * scale).all())


def control2(x: dict, data: dict, files, m: dict, p) -> str:
    """With the data's result in place of the tune's, the two terms are version 2's, to 1e-10 of the full reported sigmas. No value is printed."""
    d, sa = json.loads(pinned(files, "projection", p)), m["sa"]
    path, want = had.PINS["projection"]
    z = files.npz(p.v.REPO / path, want, path)
    side = {**{n: y["side"] for n, y in d["members"]["cresp"].items()}, **{n: y["side"] for n, y in d["members"]["periods"].items()}}
    need(side == {n: y for n, y in ADDED.items() if not n.startswith("truth_")}, "control 2: version 2's projection was made from other files")
    every, f = np.ones(16, bool), data["cells"]
    s16 = np.sqrt(np.diag(z["C16_total"]))
    need(near(response(x["added"], "cells", every, np.ones(16), sa), matrix16(pinned(files, "response", p)), np.outer(s16, s16)), "control 2: the energy response on the sixteen regions")
    rel = json.loads(pinned(files, "run periods", p))["C_PL5D"]["C_PL5D_rel"]
    need(near(periods(x["added"], "cells", every, np.ones(16), x["exposure"], p), rel, np.outer(s16 / f, s16 / f)), "control 2: the run periods on the sixteen regions")
    whole, sigma = {}, {}
    for s, name in p.had.NAMES139.items():
        view, F = d["views"][name], data[s]
        at = np.array(view["cells"], int)
        need(np.array_equal(at, np.flatnonzero(F > 0)), f"control 2: {s} has other filled bins")
        whole[s], sigma[s] = response(x["added"], s, np.ones(F.size, bool), np.ones(F.size), sa), np.zeros(F.size)
        sigma[s][at] = view["sigma"]
        got = {"C_resp": np.diag(whole[s])[at], "C_PL5D": np.diag(periods(x["added"], s, at, F[at], x["exposure"], p))}
        for k, y in got.items():
            need(near(np.sqrt(y), view["sigma_of_each_block"][k], sigma[s][at]), f"control 2: {k} in {s}")
    for pair, axis, one in (("eavail_q3", 1, "eavail"), ("eavail_q3", 0, "q3"), ("eavail_w", 1, "eavail"), ("eavail_w", 0, "w")):
        shape = [p.h.HADRONIC[k] for k in p.h.SPECTRA[pair]]
        summed = whole[pair].reshape(*shape, *shape).sum(axis=(axis, axis + 2))
        need(near(summed, whole[one], np.outer(sigma[one], sigma[one])), f"control 2: the energy response of {pair}, summed, is not that of {one}")
    return ("1e-10 of the full reported sigmas: each term's sigma in every filled bin; its whole matrix on the sixteen regions; the response of a pair against the single spectra. "
            "The run periods' elements between two bins of a spectrum are checked on the sixteen regions only")


def control4(x: dict, got: dict, p) -> None:
    """The five spectra and the sixteen regions, made from sets of cells, against the bins of the bound reading, for the data and both tunes."""
    for t, name in ((None, CENTRAL), *((t, f"ll5d_{t}_central_T") for t in p.v.TUNES)):
        mine = x["tables"].project(x["central"][t])
        for s in (*p.h.SPECTRA, "cells", *x["tables"].more):
            need(bool((np.abs(mine[s] - got[name]["X"][s]) <= 1e-12 * np.abs(got[name]["X"][s])).all()), f"control 4: {s} made from sets of cells is not the bound reading's")


# ------------------------------------------------------------------------------------------------------ expected counts

def conditions(C, n_stat: int, v) -> dict:
    """The conditions for a joint count, on the matrix in units of its own sigmas as sigma_units.conditioning has them, with the names of those that fail."""
    s = np.sqrt(np.diag(C))
    c = v.conditioning(C / np.outer(s, s), n_stat)
    fails = [k for k, ok in (("spare_replicas", c["spare_replicas"] >= v.SPARE_REPLICAS), ("rank", c["rank"] == c["bins"]),
                             ("correlation_eigenvalue_ratio", c["correlation_eigenvalue_ratio"] >= v.EIG_RATIO)) if not ok]
    need(c["holds"] == (not fails), "the conditions are not v2_covcmp's")
    return {**c, "fails": fails}


def expected(y: dict, seeds: dict, joint: dict, v) -> dict:
    """draws -> reading -> the share of made-up errors within one sigma of the reading, per bin and inside its joint region, with three standard errors less and more.

    The errors are drawn from the tested covariance, with or without the scaling, by v2_covcmp.targets' steps. ``joint``: the readings with a joint count."""
    null, u, s = v.null, y["unit"], y["sigma"]
    ss, k = np.outer(s, s), s.size
    C, D = {r: x / ss for r, x in y["C"].items()}, {n: x / ss for n, x in y["terms"].items()}
    sigma, roots, cut, out = {r: np.sqrt(np.diag(x)) for r, x in C.items()}, {}, null.chi2_ppf(null.P0, k), {}
    for r in C:
        if joint[r]:
            lam, V = np.linalg.eigh(C[r])
            roots[r] = V / np.sqrt(lam)
    for name, terms in DRAWS.items():
        gauss, whole = with_terms(u["gauss"], D, terms), with_terms(u["C"], D, terms)
        null.check_matched(u["laws"], gauss, whole)                 # between the draws and the covariance that they are drawn from
        rng, inside, both, done = np.random.default_rng(seeds[name]), {r: np.zeros(k) for r in C}, dict.fromkeys(roots, 0), 0
        while done < N_VECTORS:
            n = min(null.CHUNK, N_VECTORS - done)
            E = null.simulate(u["laws"], gauss, n, rng)
            size = np.abs(E)
            for r in C:
                inside[r] += (size <= sigma[r]).sum(axis=0)
            for r, W in roots.items():
                both[r] += int((((E @ W) ** 2).sum(axis=1) <= cut).sum())
            done += n
        out[name] = {r: {"bins": band(inside[r] / N_VECTORS, null), "joint": band(both[r] / N_VECTORS, null) if r in roots else None} for r in C}
    return out


def band(share, null) -> dict:
    se = null.SE_MARGIN * np.sqrt(share * (1 - share) / N_VECTORS)
    return {"share": share, "less": np.clip(share - se, 0, 1), "more": np.clip(share + se, 0, 1)}


# ---------------------------------------------------------------------------------------------------------- the two steps

def used(s: str, lists: dict, got: dict, p) -> dict:
    """The bins of a spectrum that are read: hadronic139's. That function leaves out a bin whose result isn't positive; here it is a stop, because X / F has no meaning there."""
    b = p.h.tested(s, lists[s], [got[n]["X"][s] for n in (CENTRAL, *(f"ll5d_{t}_central_T" for t in p.v.TUNES))])
    need(int(b["use"].sum()) == N_TESTED[s], f"{s}: not the bound reading's bins: our result on data or a tune's is not positive in one of them")
    return b


def common(a, m: dict, p, toys: bool) -> tuple[dict, dict, dict, dict, dict]:
    """Everything that both steps need: the members, the files of the added terms, and every table's bins and covariances at both tunes, after controls 1 to 4."""
    v, files = p.v, p.run.Files()
    read139.pinned(a.rule, a.expect_rule_sha256)
    files.repo("h2_definition")
    tables, names = Tables(v.REPO / p.run.PINS["h2_definition"][0], {}, m, p), list(p.h.SPECTRA)
    seeds = read_seeds(a, names, p)
    x = {"tables": tables, "exposure": exposure(files, p), "added": read_added(a, files, tables, v)}
    trig, lists = factors(files, p), had.empty_lists(files, p)
    w = j205.load(a, m, p.reader, toys=toys)
    got, ms = w["got"], j205.members(a, m)
    x["central"] = {t: files.npz(*ms[n]["union"], f"again/{n}")["union_xsec"] for t, n in ((None, CENTRAL), *((t, f"ll5d_{t}_central_T") for t in v.TUNES))}
    control4(x, got, p)
    says = {"3": "version 1's C_e gives version 1's V_F", "3_resum_max_rel": w["resum"], "lateral_signs": w["signs"], "projection_max_rel": had.committed_centrals(got[CENTRAL]["X"], files, p),
            "2": control2(x, got[CENTRAL]["X"], files, m, p), "4": "equal to 1e-12"}
    edges, x["scaling"] = {}, {}
    for t in v.TUNES:
        x["scaling"][t], edges[t] = scaling16(j205.covariance(t, "own", range(1, j205.N_ALL + 1), "cells", np.ones(16, bool), w, m, v), trig, p)
    bins = {s: used(s, lists, got, p) for s in names}
    all_of = {s: {t: covariances(t, s, bins[s]["use"], x, w, m, p) for t in v.TUNES} for s in names}
    for y in (y for z in all_of.values() for y in z.values()):
        y["unit"] = p.units.in_sigma(y["at"])
        y["sigma"] = y["unit"]["sigma"]
    return w, bins, all_of, {"seeds": seeds, "edges": edges, "controls": says, "names": tables.names}, {**w["seen"], **files.seen}


def alone(a, m: dict, p) -> tuple[dict, dict]:
    """Control 2 by itself. Of the members it opens one: our result on data."""
    v, files = p.v, p.run.Files()
    files.repo("h2_definition")
    tables = Tables(v.REPO / p.run.PINS["h2_definition"][0], {}, m, p)
    d = json.loads(read139.pinned(a.data_files, a.expect_data_files_sha256))
    need(d.get("schema") == j205.muon139.SCHEMA_FILES and CENTRAL in d.get("members", {}), "not the list of the data's files")
    path, want = d["members"][CENTRAL]["union"]
    need(not Path(path).is_absolute() and ".." not in Path(path).parts, f"{CENTRAL}: a bad path")
    z = files.npz(a.root / path, want, f"union/{CENTRAL}")
    need(all(np.array_equal(z[f"union_edges_{i}"], x) for i, x in enumerate(v.UNION)), f"{CENTRAL}: other bin edges")
    x = {"exposure": exposure(files, p), "added": read_added(a, files, tables, v)}
    return {"control_2": control2(x, tables.project(z["union_xsec"]), files, m, p)}, files.seen


def joint_of(s: str, bins: dict, cond: dict) -> dict[str, bool]:
    """A reading has a joint count where the bound reading allows one and the conditions hold for its covariance at both tunes."""
    return {r: bool(bins[s]["joint_allowed"] and all(c[r]["holds"] for c in cond.values())) for r in READINGS}


def prepare(a, m: dict, p) -> tuple[dict, dict, dict]:
    v = p.v
    w, bins, every, more, seen = common(a, m, p, toys=False)
    need(not any(n for n in w["got"] if "_toy_" in n), "a pseudo-experiment was opened")
    out, matrices = {}, {}
    for s, tunes in every.items():
        cond = {t: {r: conditions(C, j205.N_ALL, v) for r, C in y["C"].items()} for t, y in tunes.items()}
        joint, out[s] = joint_of(s, bins, cond), {}
        for t, y in tunes.items():
            matrices |= {f"{t}/{s}/{r}": C for r, C in y["C"].items()}
            out[s][t] = {"expected": expected(y, more["seeds"][t][s], joint, v), "conditions": cond[t], "joint": joint, "inside_the_sixteen_regions": y["inside"], "tune_over_data": y["ratio"],
                         "bins": np.flatnonzero(bins[s]["use"]), "seeds": more["seeds"][t][s]}
    return {"tables": out, "vectors": N_VECTORS, "eigenvalue_ratio_at_the_group_edges": more["edges"], "controls": more["controls"]}, seen, matrices


def identity(a) -> dict:
    """What has to be the same in both steps."""
    return {"rule_sha256": a.expect_rule_sha256, "seeds_sha256": a.expect_seeds_sha256, "added_files_sha256": a.expect_added_files_sha256,
            "classes_sha256": j205.classes(a)}


def same_code(before, now: dict) -> None:
    """The expected counts come from the first step, so both steps have to run the same files of the repository, byte for byte."""
    need(bool(now) and before == now, "the code is not the first step's: prepare has to run again")


def prepared(a, code: dict) -> tuple[dict, dict]:
    d = json.loads(read139.pinned(a.prepared, a.expect_prepared_sha256))
    need((d.get("schema"), d.get("step")) == (SCHEMA, "prepare") and all(d.get(k) == x for k, x in identity(a).items()), "the prepared record is another one's")
    same_code(d.get("code_sha256"), code)
    with np.load(io.BytesIO(read139.pinned(a.prepared.with_name(MATRICES), d.get("covariances_sha256"))), allow_pickle=False) as z:
        return d, {k: z[k] for k in z.files}


def bound_reading(a) -> tuple[dict, dict]:
    """pairs139.py's files: spectrum -> its record, and (spectrum, bin) -> its row."""
    d = json.loads(read139.pinned(a.pairs_readout, a.expect_pairs_readout_sha256))
    need((d.get("schema"), d.get("definition"), d.get("classes_sha256")) == (pairs139.SCHEMA, "139", j205.classes(a)), "the bound reading is not pairs139's of these members")
    head, *rows = [x.split("\t") for x in read139.pinned(a.pairs_bins, a.expect_pairs_bins_sha256).decode().splitlines()]
    rows = [dict(zip(head, r, strict=True)) for r in rows]
    need(d.get("vectors") == pairs139.N_VECTORS, "the bound targets come from another number of draws")
    return {**d["pairs"], **d["beside_no_verdict"]}, {(r["spectrum"], int(r["bin"])): r for r in rows if r["state"] == "tested"}


def raised(used: float, null) -> float:
    """The bound target raised by three standard errors of its draws, from the lowered one: p - 3 sqrt(p (1 - p) / n) = ``used`` is solved for p."""
    c = null.SE_MARGIN ** 2 / pairs139.N_VECTORS
    b = 2 * used + c
    return above(min((b + np.sqrt(max(b * b - 4 * (1 + c) * used * used, 0))) / (2 * (1 + c)), 1.0), null)


def above(p: float, null) -> float:
    return float(min(p + null.SE_MARGIN * np.sqrt(p * (1 - p) / pairs139.N_VECTORS), 1))


def control1(s: str, t: str, x: dict, at, told: dict, rows: dict, null) -> dict:
    """The reading without the added terms is the bound one: every count, the joint count, and the sigmas to 1e-12. Returns the bound targets, lowered and raised."""
    mine = [rows.get((s, int(i))) for i in at]
    need(None not in mine and len([k for k in rows if k[0] == s]) == len(mine), f"control 1: {t}: {s}: the bound reading tested other bins")
    need([int(r[f"{t}_covered_2000"]) for r in mine] == x["bins"].tolist() and np.allclose([float(r[f"{t}_sigma_2000"]) for r in mine], x["sigma"], rtol=1e-12, atol=0),
         f"control 1: {t}: {s}: the bound reading doesn't come back")
    j = told[s]["tunes"][t]["joint"]
    need((None if j is None else j["covered"]) == x["joint"], f"control 1: {t}: {s}: the bound joint count doesn't come back")
    need(j is None or abs(raised(j["target_used"], null) - above(j["target"], null)) <= 1e-12, f"control 1: {t}: {s}: the bound joint target and the lowered one don't belong together")
    low = [float(r[f"{t}_target_used_2000"]) for r in mine]
    return {"bins": [(q, raised(q, null)) for q in low], "joint": j and (j["target_used"], above(j["target"], null))}


def chances(covered: int, of: int, less: float, more: float, null) -> tuple[float, float]:
    """Of a count this low, and of one this high."""
    return null.binom_cdf(covered, of, less), 1 - null.binom_cdf(covered - 1, of, more)


def one_count(covered: int, of: int, r: str, e: dict, pick, bound, null) -> dict:
    """One count beside what is expected. ``bound``: the bound target, lowered and raised by three standard errors. The bound reading takes both chances from it."""
    main, other = (e[n][r] for n in (MAIN[r], next(n for n in DRAWS if n != MAIN[r])))
    less, more = (pick(main["less"]), pick(main["more"])) if bound is None else bound
    low, high = chances(covered, of, less, more, null)
    return {"covered": covered, "of": of, "expected": of * pick(main["share"]), "share": pick(main["share"]), "share_for_low": less, "share_for_high": more,
            "chance_this_low": low, "chance_this_high": high, "expected_with_the_other_draws": of * pick(other["share"]), "drawn_from": MAIN[r]}


def lowest(counts: list[tuple[dict, dict]]) -> dict:
    """The lowest count of a group, with everything that has it. ``counts``: what names a bin, and its count."""
    k = min(c["covered"] for _, c in counts)
    return {"covered": k, "of": counts[0][1]["of"], "at": [{**name, "expected": c["expected"]} for name, c in counts if c["covered"] == k]}


COLUMNS = ("covered", "of", "sigma", "expected", "expected_with_the_other_draws", "share", "share_for_low", "share_for_high", "chance_this_low", "chance_this_high")


def read(a, m: dict, p, code: dict) -> tuple[dict, dict, str]:
    v, null = p.v, p.v.null
    d, matrices = prepared(a, code)                                 # before a member is opened
    told, rows = bound_reading(a)
    w, bins, every, more, seen = common(a, m, p, toys=True)
    need(sorted(matrices) == sorted(f"{t}/{s}/{r}" for s in every for t in v.TUNES for r in READINGS) and
         all(j205.same_matrix(C, matrices[f"{t}/{s}/{r}"]) for s, tunes in every.items() for t, y in tunes.items() for r, C in y["C"].items()),
         "a covariance is not the prepared one")                     # before any error is formed
    doc, lines = {}, ["\t".join(("table", "bin", "name", "tune", "reading", "inside_the_sixteen_regions", "tune_over_data", *COLUMNS, "says"))]
    for s, tunes in every.items():
        use, doc[s] = bins[s]["use"], {}
        at = np.flatnonzero(use)
        for t, y in tunes.items():
            before = d["tables"][s][t]
            joint, e = before["joint"], before["expected"]
            need(joint == joint_of(s, bins, {k: {r: conditions(C, j205.N_ALL, v) for r, C in z["C"].items()} for k, z in tunes.items()}), f"{t}: {s} has other conditions than before")
            x = pairs139.experiments(t, s, use, y["at"], w, m, v)
            E, mean, of, doc[s][t] = (x["after"] - x["T"]) / y["sigma"], x["T"].mean(axis=0), len(x["T"]), {}
            for r, C in y["C"].items():
                n = v.counts(E, C / np.outer(y["sigma"], y["sigma"]), joint[r])
                sigma = np.sqrt(np.diag(C)) / mean
                bound = control1(s, t, {**n, "sigma": sigma}, at, told, rows, null) if r == "tested" else {"bins": [None] * at.size, "joint": None}
                fails = {k: z["conditions"][r]["fails"] for k, z in d["tables"][s].items() if z["conditions"][r]["fails"]}
                doc[s][t][r] = {"says": SAYS[r], "joint": one_count(n["joint"], of, r, {k: {q: z["joint"] for q, z in b.items()} for k, b in e.items()}, float, bound["joint"], null) if joint[r]
                                else {"covered": None, "says": "no joint count", "because": fails or "the bound reading has none"}}
                counts = []
                for i, b in enumerate(at):
                    c = one_count(int(n["bins"][i]), of, r, {k: {q: z["bins"] for q, z in y_.items()} for k, y_ in e.items()}, lambda q, i=i: float(q[i]), bound["bins"][i], null)
                    c["sigma"] = float(sigma[i])
                    counts.append(({"bin": int(b), "name": more["names"][s][b]}, c))
                    lines.append("\t".join((s, str(b), more["names"][s][b], t, r, repr(float(y["inside"][i])), repr(float(y["ratio"][i])), *(repr(c[k]) for k in COLUMNS), SAYS[r])))
                doc[s][t][r]["lowest"] = lowest(counts)
    controls = {**more["controls"], "1": "the bound reading comes back: every count, and the sigmas to 1e-12", "2_existing_replicas_equal": j205.N_CONTROLS}
    return {"tables": doc, "verdict": None, "bound_verdicts": "unchanged by this reading, whatever it shows", "replicas": j205.N_ALL, "vectors": d["vectors"],
            "eigenvalue_ratio_at_the_group_edges": more["edges"], "prepared_sha256": a.expect_prepared_sha256,
            "bound_reading_sha256": {k: getattr(a, f"expect_pairs_{k}_sha256") for k in ("readout", "bins")}, "controls": controls}, seen, "\n".join(lines) + "\n"


# --------------------------------------------------------------------------------------------------------------- main

SHARED = (*j205.SHARED, "rule", "seeds", "added-files")
ONLY_READ = ("prepared", "pairs-readout", "pairs-bins")


def parse(argv) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="reported139.py", allow_abbrev=False)
    p.add_argument("step", choices=("control2", "prepare", "read"))
    one = argv[:1] == ["control2"]
    for k in ("producer-repo", "root", "added-root", "out", *(() if one else ("assembly", *(f"{g}-{d}" for g in ("first", "own", "new") for d in ("unfolds", "unions"))))):
        p.add_argument(f"--{k}", type=Path, required=True)
    p.add_argument("--pins", type=Path, default=bind139.PINS)
    p.add_argument("--expect-pins-sha256", required=True)
    for k in ("data-files", "added-files") if one else (*SHARED, *(ONLY_READ if argv[:1] == ["read"] else ())):
        p.add_argument(f"--{k}", type=Path, required=True)
        p.add_argument(f"--expect-{k}-sha256", required=True)
    return p.parse_args(argv)


def write(out: Path, texts: dict[str, bytes]) -> dict[str, str]:
    """All files or none."""
    out.mkdir(mode=0o700)
    try:
        for name, text in texts.items():
            with open(out / name, "xb") as fh:
                fh.write(text)
    except BaseException:                                           # this run made the folder and everything in it
        for name in texts:
            (out / name).unlink(missing_ok=True)
        out.rmdir()
        raise
    return {k: hashlib.sha256(x).hexdigest() for k, x in texts.items()}


def listed(x):
    """Arrays as lists, at any depth."""
    if isinstance(x, dict):
        return {str(k): listed(y) for k, y in x.items()}
    return [listed(y) for y in x] if isinstance(x, (list, tuple)) else x.tolist() if isinstance(x, (np.ndarray, np.generic)) else x


def run(a) -> dict[str, str]:
    """One step, then its output: all files or none."""
    need(not a.out.exists() and a.out.parent.is_dir(), f"{a.out.name} exists, or its folder does not")
    pins = bind139.read_pins(a.pins)
    need(pins["sha256"] == a.expect_pins_sha256, f"{a.pins.name} is not the pins file given")
    bind139.require(pins, bind139.NEEDS["muon"])                    # before any producer import
    proof = e139.class_proof(a.producer_repo)
    mods, before = e139.load(a.producer_repo)
    p = programs()
    code = p.run.code_record()                                      # from a clean checkout, and before a value is read
    code["code_sha256"]["nd-unfolding/fd_ct_5b_audit.py"] = p.run.sha((ND / "fd_ct_5b_audit.py").read_bytes())      # loaded from the producer's checkout, the same bytes
    dump = lambda d: (json.dumps(listed(d), indent=1, sort_keys=True, allow_nan=False) + "\n").encode()  # noqa: E731
    texts: dict[str, bytes] = {}
    with bind139.bound("muon", pins) as binding:
        if a.step == "control2":
            doc, seen = alone(a, bind139.modules(), p)
        elif a.step == "prepare":
            doc, seen, matrices = prepare(a, bind139.modules(), p)
            buffer = io.BytesIO()
            np.savez(buffer, **matrices)
            texts[MATRICES] = buffer.getvalue()
            doc["covariances_sha256"] = p.run.sha(texts[MATRICES])
        else:
            doc, seen, table = read(a, bind139.modules(), p, code["code_sha256"])
            texts["bins.tsv"] = table.encode()
    after = e139.loaded(mods)
    need(before["pass"] and after["pass"], "a loaded module is not the producer checkout's own")
    texts[f"{a.step}.json"] = dump({"schema": SCHEMA, "step": a.step, "definition": "139", **({} if a.step == "control2" else identity(a)), "code_sha256": code["code_sha256"], **doc})
    texts["record.json"] = dump({"schema": f"{SCHEMA}-record", "step": a.step, "inputs_sha256": seen, "binding": binding, "proof": proof, "loaded_before": before, "loaded_after": after,
                                 **code, "numpy": np.__version__, "outputs_sha256": {k: p.run.sha(x) for k, x in texts.items()}})
    return write(a.out, texts)


def main(argv=None) -> int:
    a = parse(list(sys.argv[1:] if argv is None else argv))
    try:
        out = run(a)
    except (Exception, SystemExit) as x:
        print(had.stop_line(x), flush=True)
        return RC_STOP
    if a.step == "control2":
        print("CONTROL 2: pass")
        return 0
    for k, x in out.items():
        print(f"{x}  {k}")
    print(f"LL5D139-REPORTED {a.step} written: the values are only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
