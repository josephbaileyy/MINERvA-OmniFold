#!/usr/bin/env python3
"""The muon-bins plan (hub/muon-bins-plan-20261226/PLAN.md, sha256 cea8f5eb...): the one run. The arithmetic is in v2_muon_joint.py.

    python3 v2_muon_joint_run.py --reruns DIR --s1-assembly FILE --inputs139 FILE --central139 FILE --out NEW_DIR [--jobs 4]

--reruns      the copied set ``covcmp``, read by v2_covcmp_run's own functions, each file at its sha256
--inputs139   version 2's projection inputs (v2-projection-inputs/1): it names the eight response members, the three run periods and their truths
--central139  version 2's central union histogram

Order: control 5 on made-up numbers; the class verdicts; every rerun (controls 1 and 3); control 2, that V2-COVCMP's printed bias, uncertainty and
joint count come back in every bin; the two terms of the 139.57 MeV version, held to the uncertainties that version 2 published; control 4; then
parts A, B and C. A failure of any kind is one STOP line and exit 3, with nothing written, and the line has no result in it.

Standard output has counts and hashes only. The values are in the new directory: ``readout.json`` (all three parts), ``bins.tsv`` (part C, every
bin), ``directions.tsv`` (part A, every direction) and ``controls.json``.

Of the closed folders with 139.57 MeV files it opens the three lists in CLOSED and no other file. A file that a list names in ens-build's
checkout of the public repository is taken from this checkout instead, at the list's sum.

MEASURES, when run: the plan's three parts, at 135 MeV. CANNOT AUTHORIZE: a change to an error bar, a factor or a rule, or a sentence in the paper.
"""
from __future__ import annotations

import argparse
import io
import json
import sys
import traceback
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import v2_covcmp as v  # noqa: E402
import v2_covcmp_run as R  # noqa: E402
import v2_hadronic_cov as h  # noqa: E402
import v2_hadronic_cov_run as H  # noqa: E402
import v2_muon_joint as J  # noqa: E402
import v2_projection_check as V  # noqa: E402
import v2_projection_check_read as P  # noqa: E402
from v2_covcmp import Stop, need, s1  # noqa: E402

STATUS = "PRELIMINARY: a test of the method at 135 MeV"
TERMS_FROM = "the response and run-period terms are fractions from the 139.57 MeV version; there is no 135 MeV version of them in these bins"
_C = "docs/orchestration/state/v2-20261130/v2-covcmp-20261222/projection/run-20261223/"
PINS = {
    "bins": (_C + "bins-own.tsv", "674eb102f33d1b2cfeb33d6e57256843af170f92f405218ba9274ab74a9130c7"),
    "readout": (_C + "readout.json", "5f63a97f0672a835ae02ee077a1f0f49be49e518035e148696c9f586cc260b2c"),
    "projection": ("docs/orchestration/state/v2-5d-20261222/projection/projection/projection.json",
                   "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2"),
}
INPUTS139 = "999441db8acc5aac75c6f8cdd77c572404b7ce6844c0043952a4d64258e1705d"
CLOSED = {"91ca6829dc60c70b7ea5d7b0a6eade40b4713886ee5b43398062446d5e6aa827": "/home/agent/ens-build-closed/runs/cresp-inputs.json.txt",
          "275baf45d122e34993d57f0a4b5701c9be551c153a319cb873f7e9a94ae636c3": "/home/agent/ens-build-closed/runs/periods-inputs.json.txt",
          "d6eb6f8b2bc4339eb8b38052d9fba51be0af9ea701385190db983fd8cd5ca154": "/home/agent/infra247-closed/runs/5a.json"}
CHECKOUTS = ("/home/agent/ens-build-closed/repo", "/home/agent/ens-build-closed-2/repo")
NAME139 = {"response": "C_resp", "periods": "C_PL5D"}
FAMILY = {"muon": "muon", **{s: "single" if s in h.SINGLE else "pairs" for s in h.SPECTRA}}


def pinned(files: R.Files, key: str) -> bytes:
    path, want = PINS[key]
    return files.raw(v.REPO / path, want, path)


# ---------------------------------------------------------------------------------- the reruns, in more bins than before

class Place(R.Place):
    """Also takes a member to the five spectra, and to the part of each muon and hadronic bin that lies in each of the sixteen cells."""

    def __init__(self, cells, definition: Path):
        super().__init__(cells, definition)
        fm = np.asarray(s1.fine_map(definition))
        self.on, self.cell = np.flatnonzero(fm >= 0), fm[fm >= 0]
        idx = np.unravel_index(self.on, (*v.MUON, *h.HADRONIC))
        self.volume = v.common.volume(v.FINE).ravel()[self.on]
        self.bin = {"muon": idx[0] * v.MUON[1] + idx[1], "cells": self.cell}
        self.bin |= {s: np.ravel_multi_index([idx[2 + a] for a in axes], [h.HADRONIC[a] for a in axes]) for s, axes in h.SPECTRA.items()}
        self.size = {"muon": v.MUON[0] * v.MUON[1], "cells": 16, **h.N_BINS}

    def inside(self, fine, name: str) -> np.ndarray:
        """(bins x 16): the content of each bin in each cell."""
        c = np.asarray(fine, float)[self.on] * self.volume
        return np.bincount(self.bin[name] * 16 + self.cell, weights=c, minlength=16 * self.size[name]).reshape(-1, 16)

    def project(self, union, fine, scale=None) -> dict[str, np.ndarray]:
        out = super().project(union, fine, scale)
        union, fine = np.asarray(union, float), np.asarray(fine, float)
        if scale is not None:
            union, fine = union * scale[self.parent][:, None, None, None, None], fine * scale[self.pt]
        p = h.project(union)
        return {**out, **p, "sums": h.check_sums(p), "parts": self.inside(fine, "muon")}


def control2(files: R.Files, ran: dict, cells) -> dict:
    """V2-COVCMP's printed numbers in every muon bin, and its joint count, from the same files and functions."""
    st, rows, joint = v.shared_stats(), R.rows_of(pinned(files, "bins")), json.loads(pinned(files, "readout"))["joint"]["own"]
    need([int(r["cell"]) for r in rows] == list(cells), "control 2: V2-COVCMP's table has other bins")
    for t in v.TUNES:
        r = ran[t]["own"]
        was = {k: np.array([float(x[f"{t}_{k}"]) for x in rows]) for k in ("bias", "sigma")}
        need((np.abs(st.bias(r["raw"], r["T"])[0] - was["bias"]) <= 1e-9 * np.abs(was["bias"]) + 1e-14).all(), f"control 2: another bias at {t}")
        need(np.abs(r["sigma"] / r["T"].mean(axis=0) / was["sigma"] - 1).max() <= 1e-9, f"control 2: another uncertainty at {t}")
        need(J.passes(r["after"] - r["T"], r["at"]["C"]) == joint[t]["covered"], f"control 2: another joint count at {t}")
    return {"pass": True, "bias_and_uncertainty_equal": True, "joint_count_equal": True}


# --------------------------------------------------------------------------------- the two terms of the 139.57 MeV version

class Files139(P.Files):
    """Pinned files. In a closed folder only the three lists; what lies in ens-build's checkout comes from this checkout."""

    def raw(self, path, sha):
        real = Path(path).resolve()
        for c in CHECKOUTS:
            if real.is_relative_to(c):
                return super().raw(v.REPO / real.relative_to(c), sha)
        need(not any("closed" in part for part in real.parts) or CLOSED.get(sha) == str(real), f"a closed file that was not allowed: {real.name} {str(sha)[:8]}")
        return super().raw(real, sha)


def members139(files: Files139, inputs: Path, central: Path) -> dict:
    """The union histograms of the central, the eight response members, the three run periods and their truths, and the exposure shares.
    The same reading as v2_projection_check_read.load, for these members alone."""
    d = P.parse(files.raw(inputs, INPUTS139), "the inputs file")
    need((d["schema"], d["definition"]) == ("v2-projection-inputs/1", "139"), "not a version-2 projection inputs file")
    at = Path(inputs).resolve().parent
    z = {"central": P.union_of(files.npz(central, P.CENTRAL_UNION), "the central")}
    plain = {"schema": "s5p-numerics/1", "construction": "data", "estimator_seed": P.STAT_SEED, "bootstrap_seed": None, "jitter_seed": None}
    c_at, c = (at / d["cresp"]["inputs"]["path"]).parent, files.doc(at, d["cresp"]["inputs"])
    rows, used = P.manifest(P.printed_manifest(files.pin(c_at, c["record"])), c_at / c["root"], "C_resp"), []
    for s in V.SPECIES:
        for e in ("m1", "p1"):
            stem = f"mp1s1_{s}_{e}_b-_j-"
            need(stem in rows, "a response member is not in its list")
            z[f"cresp/{s}_{e}"], head, _ = P.member(files, rows[stem], stem, plain)
            used.append(head["input_npz_sha256"])
    need(len({*used, P.INPUT_NPZ}) == 9, "two response members share an input, or use the central's")
    p_at, p = (at / d["run_periods"]["inputs"]["path"]).parent, files.doc(at, d["run_periods"]["inputs"])
    part, used = p["parts"]["centrals"], []
    rows = P.manifest(files.pin(p_at, part["manifest"]), p_at / part["root"], "run periods")
    share = P.parse(files.pin(p_at, p["exposure"]), "the exposure readout")["constants"]["exposure_share"]
    need(set(share) == set(V.PERIODS) == {k[3:5] for k in rows} and len(rows) == 3, "not the three run periods")
    for X in V.PERIODS:
        z[f"period/{X}"], head, _ = P.member(files, rows[f"5b_{X}_b-_j-"], f"5b_{X}_b-_j-", plain)
        t = files.npz(at / d["truths"][X]["path"], d["truths"][X]["sha256"])
        m = P.parse(str(t["meta"]), f"{X}'s truth")
        need((m.get("definition"), m.get("period"), m.get("input_npz_sha256")) == ("139", X, head["input_npz_sha256"]), f"{X}'s truth is not made from {X}'s input")
        z[f"truth/{X}"] = P.union_of(t, f"{X}'s truth")
        used.append(head["input_npz_sha256"])
    need(len({*used, P.INPUT_NPZ}) == 4, "two periods share an input, or use the central's")
    return z | {"share": {X: float(share[X]) for X in V.PERIODS}}


def fractions(z: dict, edges: str, cells) -> dict[str, np.ndarray]:
    """The two terms as fractions of the central, in the 205 bins on one set of edges, and the central itself."""
    x = {k: v.project(u, edges, cells) for k, u in z.items() if k != "share"}
    g = x["central"]
    need((g > 0).all(), "the 139.57 MeV central has an empty muon bin")
    return {"central": g, "response": V.c_resp({s: (x[f"cresp/{s}_m1"], x[f"cresp/{s}_p1"]) for s in V.SPECIES}) / np.outer(g, g),
            "periods": V.c_periods({X: x[f"period/{X}"] for X in V.PERIODS}, {X: x[f"truth/{X}"] for X in V.PERIODS}, z["share"], np.ones(g.size))}


def held_to_version2(files: R.Files, got: dict, cells) -> float:
    """On MINERvA's edges, the central and each bin's relative uncertainty from the two terms are the ones that version 2 published."""
    m = json.loads(pinned(files, "projection"))["views"]["M205"]
    need(list(m["cells"]) == list(cells), "version 2's projection has other muon bins")
    worst = float(np.abs(got["central"] / np.array(m["g_B"]) - 1).max())
    f = np.array(m["f_B"])
    for k, name in NAME139.items():
        want = np.array(m["sigma_by_block"][name]) / f
        worst = max(worst, float(np.abs(np.sqrt(np.diag(got[k])) / want - 1).max()))
    need(worst <= 1e-9, f"the two terms don't give version 2's published uncertainties ({worst:.2g})")
    return worst


# ------------------------------------------------------------------------------------------------------ the measurement

def drawn(got: dict, t: str, key: str, w_flux) -> np.ndarray:
    """The variance of the drawn terms in any set of bins; the shape is the bins' own."""
    x = lambda role, i: got[f"ll5d_{t}_{role}_{i}"]["X"][key]  # noqa: E731
    first = x("central", "T")
    flat = J.drawn_variance({b: np.array([x("block", f"{b}_{i}").ravel() for i in range(n)]) for b, n in s1.EXPECT.items()}, w_flux,
                            np.array([x("stat", b).ravel() for b in range(1, R.N_STAT + 1)]))
    return flat.reshape(first.shape)


def seen(got: dict, t: str, key: str) -> np.ndarray:
    names = [f"ll5d_{t}_toy_all_{s}" for s in R.TOYS[t]]
    X, T = (np.array([got[n][k][key].ravel() for n in names]) for k in "XT")
    return J.scatter(X, T).reshape(got[names[0]]["X"][key].shape)


def part_a(ran: dict, cells) -> tuple[dict, dict]:
    """Shift or scatter in the 205 bins, and the extra row without the seven bins that the declaration didn't judge."""
    out, every = {"note": "the pseudo-experiments leave the events without a true q3 or W out of the result and of the truth"}, {}
    for name, use in (("205 bins", np.ones(len(cells), bool)), ("without the seven bins, decides nothing", v.judged(cells))):
        by = {}
        for t in v.TUNES:
            r = ran[t]["own"]
            a = J.split((r["after"] - r["T"])[:, use], r["at"]["C"][np.ix_(use, use)])
            free = r["noise_free"][use] * r["at"]["X_T"][use] / (1 + r["noise_free"][use])         # the noise-free unfolding minus its truth
            by[t] = {**a, "largest": J.largest(a, np.asarray(cells)[use]), "B_without_noise": J.shift_of(free, a), "free_in_sigma": free / a["sigma"]}
        one, two = (by[t] for t in v.TUNES)
        every[name] = by
        out[name] = {"word": J.verdict_a(by), "angle_between_the_tunes": J.angle(one["mean_in_sigma"], two["mean_in_sigma"]),
                     "angle_without_noise": J.angle(one["free_in_sigma"], two["free_in_sigma"]),
                     **{t: {k: x for k, x in a.items() if k not in ("eigenvalue", "m", "v", "vectors", "sigma", "mean_in_sigma", "free_in_sigma")} for t, a in by.items()}}
    return out, every["205 bins"]


def measure(got: dict, ran: dict, place: Place, w_flux, terms: dict, lists: dict) -> tuple[dict, dict, dict]:
    """The plan's three parts. Control 4 comes before any of them."""
    cells, worst, W, D, D0 = place.cells, 0.0, {}, {}, {}
    for t in v.TUNES:
        x = got[f"ll5d_{t}_central_T"]["X"]
        W[t] = {k: J.shares(place.central[t][k], x["cells"]) for k in place.size}
        b = ran[t]["cells"]["at"]["blocks"]
        D[t] = J.added(sum(c for k, c in b.items() if k != "model"))
        D0[t] = J.added(sum(c for k, c in b.items() if k == "stat" or k.startswith("band:")))
        worst = max(worst, J.control4(D[t], W[t]["cells"], {k: w for k, w in W[t].items() if k != "cells"}))
    a, detail = part_a(ran, cells)

    count = {}
    for t in v.TUNES:
        r, w = ran[t]["own"], W[t]["muon"][cells]
        count[t] = J.with_terms(r["after"] - r["T"], r["at"]["C"], r["at"]["X_T"], w @ D[t] @ w.T, terms["response"], terms["periods"])
    b = {"outcome": J.verdict_b({t: count[t]["all"] for t in v.TUNES}), "of": v.N_PSEUDO, "still_too_rarely_at_or_below": J.STILL_LOW, "terms_from": TERMS_FROM, "covered": count}

    names, by, tested, table = {}, {t: {} for t in v.TUNES}, {}, {}
    for part, family in FAMILY.items():
        if part == "muon":
            tested[part] = v.judged(cells)
            number = np.asarray(cells)
        else:
            centrals = [got[n]["X"][part] for n in ("data_b-_j-.union.npz", *(f"ll5d_{t}_central_T" for t in v.TUNES))]
            tested[part], number = h.tested(part, lists[part], centrals)["use"], np.arange(h.N_BINS[part])
        use, key = tested[part], "own" if part == "muon" else part
        names[part] = number[use].tolist()
        for t in v.TUNES:
            w, shown = W[t][part][number], (tested[part] if part != "muon" else np.ones(number.size, bool))
            r = J.sharing(seen(got, t, key)[shown], drawn(got, t, key, w_flux)[shown], w[shown], D0[t], family)
            table[part, t] = {"number": number[shown], "counted": use[shown], **r}
            by[t][part] = {k: x[use[shown]] if isinstance(x, np.ndarray) else x for k, x in r.items()}
    c = {**J.verdict_c(by, names), "limits": {f: J.limit(f) for f in J.FAMILIES},
         "replicas_alone_add_about": 1 / np.sqrt(2 * (R.N_STAT - 1)),
         "in_the_sixteen_cells": {t: J.in_the_cells(seen(got, t, "parts")[cells], drawn(got, t, "parts", w_flux)[cells], seen(got, t, "cells"),
                                                    drawn(got, t, "cells", w_flux), W[t]["muon"][cells], D0[t]) for t in v.TUNES}}
    return {"A": a, "B": b, "C": c}, {"directions": detail, "bins": table}, {"pass": True, "max_rel": worst}


# --------------------------------------------------------------------------------------------------------- the output

def bins_table(table: dict) -> str:
    lines = ["\t".join(["binning", "bin", "counted"] + [f"{t}_{k}" for t in v.TUNES for k in ("scatter_over_uncertainty_with_scaling", "without_scaling", "larger")])]
    for part in FAMILY:
        one = table[part, v.TUNES[0]]
        for i, b in enumerate(one["number"]):
            row = [part, int(b), "yes" if one["counted"][i] else "no"]
            for t in v.TUNES:
                r = table[part, t]
                row += [repr(float(r["with_scaling"][i])), repr(float(r["without_scaling"][i])), "-" if not one["counted"][i] else "yes" if r["larger"][i] else "no"]
            lines.append("\t".join(map(str, row)))
    return "\n".join(lines) + "\n"


def directions_table(detail: dict) -> str:
    lines = ["\t".join(["direction"] + [f"{t}_{k}" for t in v.TUNES for k in ("eigenvalue", "average", "variance")])]
    for i in range(len(detail[v.TUNES[0]]["m"])):
        lines.append("\t".join([str(i + 1)] + [repr(float(detail[t][k][i])) for t in v.TUNES for k in ("eigenvalue", "m", "v")]))
    return "\n".join(lines) + "\n"


def plain(x):
    if isinstance(x, dict):
        return {str(k): plain(y) for k, y in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(y) for y in x]
    return x.tolist() if isinstance(x, (np.ndarray, np.generic)) else x


def run(a) -> dict:
    H.new_folder(a.out)
    for p, there in ((a.reruns, Path.is_dir), *((q, Path.is_file) for q in (a.s1_assembly, a.inputs139, a.central139))):
        need(there(p), f"{p.name} is not there, so it cannot be read")
    code, files = R.code_record(), R.Files()                   # before anything is read, so that a problem with git cannot end the run late
    controls: dict = {"5": J.control5()}
    for k in ("declaration", "file_list", "h2_definition", "flux_constraint"):
        files.repo(k)
    controls["classes"], lists, cells = R.check_verdicts(files), H.committed_list(files), R.reported(files)
    place, w_flux = Place(cells, v.REPO / R.PINS["h2_definition"][0]), s1.flux_weights(v.REPO / R.PINS["flux_constraint"][0])
    scale, flux = R.minos_scales(files)
    signs = v.lateral_signs(R.s1_blocks(files, a.s1_assembly, place)["v"], R.saved_differences(files, place, scale))
    ms = R.members(files, a.reruns)
    got = R.read_all(ms, place, scale, a.jobs)
    for n in ms:
        need(n.startswith("lat_") or got[n]["input"] == s1.INPUT_NPZ_SHA256, f"{n}: it was not made from the 135 MeV analysis's input")
    lateral = {got[f"lat_{b}_{i}_b-_j-.union.npz"]["input"] for b in s1.LATERAL_BANDS for i in (0, 1)}
    need(len(lateral | {s1.INPUT_NPZ_SHA256}) == 11, "two lateral endpoints share an input, or use the central's")
    need(all(got[n]["flux"] == flux for n in scale), "the MINOS factors were made for another flux")
    controls["1"] = {"pass": True, "members": len(got), "files": 2 * len(got)}
    controls["3 of V2-COVCMP, union against fine histograms"] = {"pass": True, "max_rel": max(g["resum"] for g in got.values())}
    place.central = {}                                         # each cell's content by bin, at the tune's unfolding without noise
    for t in v.TUNES:
        fine = files.npz(*ms[f"ll5d_{t}_central_T"]["product"][:2], f"again/ll5d_{t}_central_T")["xsec_flat"]
        place.central[t] = {k: place.inside(fine, k) for k in place.size}
    ran = {t: {w: R.one_tune(t, w, got, w_flux, signs) for w in ("own", "cells")} for t in v.TUNES}
    controls["2"] = control2(files, ran, cells)
    more = Files139()
    z = members139(more, a.inputs139, a.central139)
    controls["terms"] = {"pass": True, "max_rel": held_to_version2(files, fractions(z, "published", cells), cells)}
    parts, detail, controls["4"] = measure(got, ran, place, w_flux, fractions(z, "own", cells), lists)
    controls["3"] = {"pass": True, "what": "shift and scatter add up to the average chi2"}       # J.split stops otherwise
    readout = {"schema": "v2-muon-joint/1", "status": STATUS, "plan_sha256": J.PLAN_SHA256, "bins_are": "muon bin = 16 x pT row + p-parallel column, on our own pT edges", **parts}
    texts = {"readout.json": json.dumps(plain(readout), indent=1, allow_nan=False) + "\n", "bins.tsv": bins_table(detail["bins"]), "directions.tsv": directions_table(detail["directions"])}
    used = dict(files.seen)
    for name in ms:
        need(not set(used) & set(got[name]["seen"]), f"{name}: two files under one label")
        used |= got[name]["seen"]
    used |= {f"139/{k}": x for k, x in more.seen.items()}
    texts["controls.json"] = json.dumps(plain({"schema": "v2-muon-joint-controls/1", "status": STATUS, "controls": controls, **code, "numpy": np.__version__, "lateral_signs": signs,
                                               "outputs_sha256": {k: R.sha(x.encode()) for k, x in texts.items()}, "inputs_sha256": used}), indent=1, allow_nan=False) + "\n"
    return {"says": f"controls passed: 1 2 3 4 5 and the two terms; files read at their sha256: {len(used)}", "outputs": H.write(a.out, texts)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    for k in ("--reruns", "--s1-assembly", "--inputs139", "--central139", "--out"):
        p.add_argument(k, type=Path, required=True)
    p.add_argument("--jobs", type=int, default=4)
    a = p.parse_args(argv)
    try:
        out = run(a)
    except (Stop, V.Stop) as x:
        print(f"STOP {x}")
        return 3
    except (Exception, SystemExit) as x:                       # a helper's own refusal, or an error nobody expected: no text of it, only where
        at = traceback.extract_tb(x.__traceback__)[-1]
        print(f"STOP {type(x).__name__} at {Path(at.filename).name}:{at.lineno}")
        return 3
    print(out["says"])
    for k, x in out["outputs"].items():
        print(f"{x}  {k}")
    print("WRITTEN: values only in the files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
