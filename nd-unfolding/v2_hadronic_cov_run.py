#!/usr/bin/env python3
"""HADRONIC-COV-135: the list of empty bins, and the one run. The arithmetic is in v2_hadronic_cov.py; the files are read by v2_covcmp_run's functions.

    python3 v2_hadronic_cov_run.py empty --weights FILE --table139 FILE --out NEW_DIR
    python3 v2_hadronic_cov_run.py run   --reruns DIR --s1-assembly FILE --out NEW_DIR [--jobs 4]

empty  reads one column, ``fine_index``, of version 1's weights.npz and of the 139.57 MeV table. It must first return the committed 139.57 MeV lists from
       the table. It opens no pseudo-experiment and no unfolded value.
run    needs that list committed at its place (EMPTY). Order: control 6 on made-up numbers; the class verdicts; every file at its sha256 (1), each union
       histogram against its fine one (3), the sums of the five spectra (4); the sixteen cells against V2-COVCMP's committed numbers (5); then the test.
       A failure of any kind is one STOP line and exit 3, with nothing written. The line never has a result.

Standard output has counts and hashes only. The values are in the new directory: ``bins.tsv`` (all 111 bins, both tunes), ``readout.json`` (joint tests, limits,
largest bias, what the rules say) and ``controls.json``.

MEASURES, when run: bias, spread and coverage of the five hadronic spectra in the 135 MeV pseudo-experiments. CANNOT AUTHORIZE: opening the closed
copies, a change to an error bar or a central value, or a sentence in the paper.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import traceback
from pathlib import Path

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import sigma_units as units  # noqa: E402
import v2_covcmp as v  # noqa: E402
import v2_covcmp_run as R  # noqa: E402
import v2_hadronic_cov as h  # noqa: E402
from replica_noise import replica_noise  # noqa: E402
from v2_covcmp import Stop, need, s1  # noqa: E402

STATUS = "PRELIMINARY: a test of the method at 135 MeV"
_V2 = "docs/orchestration/state/v2-20261130/"
EMPTY = _V2 + "hadronic-cov135-20261224/empty-135/empty.json"
PINS = {
    "declaration": (_V2 + "hadronic-cov135-20261224/DECLARATION.md", "94b1cd51ac2e412de8064158b7b6336905587da4794f1dfb2d61fadbd06bdb46"),
    "amendment": (_V2 + "hadronic-cov135-20261224/AMENDMENT-1.md", "6c6726e9761c56aece2b55bec5129e2442fc783bea62798fe1e2696172ad01c4"),
    "sixteen": (_V2 + "v2-covcmp-20261222/projection/run-20261223/readout.json", "5f63a97f0672a835ae02ee077a1f0f49be49e518035e148696c9f586cc260b2c"),
    "empty139": ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-projection-20261222/run-139/empty/empty.json",
                 "c4654203b19ca84f7caaa30021a05c1d69e078b15cb45305a1245ea9a5e15934"),
}
WEIGHTS = "0fceefcdcfcd5c48070453707b55f40e55787909f98481dadcdc82dd0897aba6"
TABLE139 = "a207d63bdef5c4d5de79dbf8c890e88b7acedec081fa21f0c49b3562f30be78e"
ROWS = 32_849_103
NAMES139 = {"eavail": "P-Eav", "q3": "P-q3", "w": "P-W", "eavail_q3": "J-Eav-q3", "eavail_w": "J-Eav-W"}
#: section 4: the targets, then the noise of the replicas, in SPECTRA's order
SEEDS = {"g18": (4_850_510, 4_850_520, 4_850_530, 4_850_540, 4_850_550), "ar23": (4_850_610, 4_850_620, 4_850_630, 4_850_640, 4_850_650)}
NOISE_SEEDS = {"g18": (4_850_710, 4_850_720, 4_850_730, 4_850_740, 4_850_750), "ar23": (4_850_810, 4_850_820, 4_850_830, 4_850_840, 4_850_850)}
LIMITS = h.family_limits(joint_tests=5)
#: section 4's table: the chance to find a true coverage of 60, 58 and 55%, at a target of 68.27%
SENSITIVITY = {"single bins": [0.47, 0.74, 0.95], "pair bins": [0.30, 0.57, 0.89], "joint": [0.66, 0.87, 0.98]}


def pinned(files: R.Files, key: str) -> bytes:
    path, want = PINS[key]
    return files.raw(v.REPO / path, want, path)


def write(out: Path, texts: dict) -> dict:
    out.mkdir(mode=0o700)
    try:
        for name, text in texts.items():
            with open(out / name, "x") as fh:
                fh.write(text)
    except BaseException:                                      # half an output is none: this run made the folder and everything in it
        for name in texts:
            (out / name).unlink(missing_ok=True)
        out.rmdir()
        raise
    return {k: R.sha(x.encode()) for k, x in texts.items()}


def new_folder(out: Path) -> None:
    need(not out.exists(), f"{out} exists")
    need(out.parent.is_dir(), f"{out.parent} is not a folder, so {out.name} could not be written")


# ------------------------------------------------------------------------------------------------- the empty bins

def fine_index(path: Path, want: str) -> np.ndarray:
    """One column of a large file, from the same open file that was checked against its sha256."""
    try:
        with open(path, "rb") as fh:
            need(hashlib.file_digest(fh, "sha256").hexdigest() == want, f"{path.name} is not at its sha256")
            fh.seek(0)
            with np.load(fh, allow_pickle=False) as z:
                x = z["fine_index"]
    except (OSError, KeyError) as e:
        raise Stop(f"{path.name} cannot be read ({type(e).__name__})") from None
    need(x.shape == (ROWS,), f"{path.name}: not {ROWS} rows")
    return x


def empty(a) -> dict:
    new_folder(a.out)
    code, files = R.code_record(), R.Files()
    pinned(files, "declaration")
    listed = json.loads(pinned(files, "empty139"))["binnings"]
    want = {s: listed[n]["empty"] for s, n in NAMES139.items()}
    got = h.empty_bins(fine_index(a.table139, TABLE139))
    need(got == want, "the 139.57 MeV table doesn't give the committed lists")
    lists = h.empty_bins(fine_index(a.weights, WEIGHTS))
    doc = {"schema": "hadronic-cov-empty/1", "definition": "135", "rule": "no simulated event that passes the truth selection falls in the bin",
           "empty": lists, "weights_sha256": WEIGHTS, "check": {"table139_sha256": TABLE139, "same_as": PINS["empty139"][0], "equal": True}, **code}
    return {"says": "the 139.57 MeV lists are reproduced; empty bins at 135 MeV: " + ", ".join(f"{s} {len(x)}" for s, x in lists.items()),
            "outputs": write(a.out, {"empty.json": json.dumps(doc, indent=1) + "\n"})}


def committed_list(files: R.Files) -> dict:
    """The committed 135 MeV list, made by this arithmetic."""
    need(R.git("ls-files", "--", EMPTY) == [EMPTY], "the list of empty bins is not committed")
    raw = (v.REPO / EMPTY).read_bytes()
    d = json.loads(files.raw(v.REPO / EMPTY, R.sha(raw), EMPTY))
    need((d.get("schema"), d.get("definition"), d.get("weights_sha256")) == ("hadronic-cov-empty/1", "135", WEIGHTS) and d["check"]["equal"] is True, "not the 135 MeV list")
    need(d["code_sha256"].get("nd-unfolding/v2_hadronic_cov.py") == R.sha((_ND / "v2_hadronic_cov.py").read_bytes()), "the list was made by other arithmetic")
    need(set(d["empty"]) == set(h.SPECTRA) and all(set(x) <= set(range(h.N_BINS[s])) for s, x in d["empty"].items()), "the list has other spectra or bins")
    return d["empty"]


# ---------------------------------------------------------------------------------------------------- the test

class Place(R.Place):
    """Takes a member's histograms to the five spectra and LL5D's sixteen cells; control 4 on each."""

    def __init__(self, definition: Path):
        super().__init__((), definition)

    def project(self, union, fine, scale=None) -> dict[str, np.ndarray]:
        union, fine = np.asarray(union, float), np.asarray(fine, float)
        if scale is not None:
            union, fine = union * scale[self.parent][:, None, None, None, None], fine * scale[self.pt]
        p = h.project(union)
        return {**p, "cells": self.U @ fine, "sums": h.check_sums(p)}


def control5(got: dict, w_flux, signs: dict, want: dict) -> dict:
    """The sixteen cells of the same files, by the same functions, against what V2-COVCMP committed. In cross-section units, as there."""
    st = v.shared_stats()
    for t in v.TUNES:
        r, c = R.one_tune(t, "cells", got, w_flux, signs), want[t]
        n, T = v.counts(r["after"] - r["T"], r["at"]["C"], v.conditioning(r["at"]["C"], R.N_STAT)["holds"]), r["T"].mean(axis=0)
        need(n["bins"].tolist() == c["counts"] and n["joint"] == c["joint_count"], f"control 5: other counts on the sixteen cells at {t}")
        need(np.abs(r["sigma"] / T / np.array(c["sigma"]) - 1).max() <= 1e-9, f"control 5: another uncertainty on the sixteen cells at {t}")
        need(np.abs(st.bias(r["raw"], r["T"])[0] - np.array(c["bias"])).max() <= 1e-12, f"control 5: another bias on the sixteen cells at {t}")
    return {"pass": True, "counts_equal": True, "joint_counts_equal": True}


def measure(got: dict, w_flux, signs: dict, lists: dict) -> dict:
    """Section 3's quantities on the tested bins, section 4's rules and the two noise numbers."""
    st, bins, use, res = v.shared_stats(), {}, {}, {t: {} for t in v.TUNES}
    for i, s in enumerate(h.SPECTRA):
        centrals = [got[n]["X"][s] for n in ("data_b-_j-.union.npz", *(f"ll5d_{t}_central_T" for t in v.TUNES))]
        bins[s] = h.tested(s, lists[s], centrals)
        use[s] = bins[s]["use"]
        cut = {n: {**{k: {s: g[k][s][use[s]]} for k in ("X", "T") if k in g}, "draw": g["draw"]} for n, g in got.items()}
        ran = {t: R.one_tune(t, s, cut, w_flux, signs) for t in v.TUNES}
        cond = {t: units.conditioning(ran[t]["at"], R.N_STAT) for t in v.TUNES}
        joint = bins[s]["joint_allowed"] and all(c["holds"] for c in cond.values())
        for t, r in ran.items():
            u = units.in_sigma(r["at"])                        # Amendment 1: coverage, target and noise in units of each bin's sigma
            T, (b, se) = r["T"].mean(axis=0), st.bias(r["raw"], r["T"])
            res[t][s] = {"at": u, "bias": b, "bias_se": se, "spread": st.spread(r["after"], r["T"]), "sigma": r["sigma"] / T, "noise_free_bias": r["noise_free"],
                         "conditioning": cond[t], "covered": v.counts((r["after"] - r["T"]) / u["sigma"], u["C"], joint),
                         "target": v.targets(u, SEEDS[t][i], joint, R.N_VECTORS)}
    says = h.verdicts({t: {s: r["covered"] for s, r in x.items()} for t, x in res.items()},
                      {t: {s: {"bins": r["target"]["bins_used"], "joint": r["target"]["joint_used"]} for s, r in x.items()} for t, x in res.items()}, use, LIMITS)
    for t in v.TUNES:
        for i, s in enumerate(h.SPECTRA):
            k = says[s]["tunes"][t]
            res[t][s]["noise"] = replica_noise(res[t][s].pop("at"), NOISE_SEEDS[t][i], k["low_counts"], k["low_joint"])
    return {"bins": bins, "tunes": res, "rules": says}


# ---------------------------------------------------------------------------------------------------- the output

def table(m: dict) -> str:
    """All 111 bins, the ones that are not tested included."""
    each = ("bias", "bias_se", "noise_free_bias", "spread", "sigma")
    head = ["spectrum", "bin", "eavail_bin", "q3_bin", "w_bin", "state", "coverage"]
    head += [f"{t}_{k}" for t in v.TUNES for k in (*each, "covered", "target", "target_used", "largest_low_count", "low", "chance_low_without_noise", "chance_low_with_noise")]
    lines = ["\t".join(head)]
    for s, axes in h.SPECTRA.items():
        b, at = m["bins"][s], 0
        for i in range(h.N_BINS[s]):
            place = dict(zip(axes, np.unravel_index(i, [h.HADRONIC[a] for a in axes])))
            row = [s, i, *(int(place[a]) if a in place else "-" for a in range(3))]
            if not b["use"][i]:
                row += ["empty" if i in b["empty"] else "not evaluated", "-"] + ["-"] * (len(v.TUNES) * 12)
            else:
                row += ["tested", "low" if i in m["rules"][s]["low_bins"] else "not low"]
                for t in v.TUNES:
                    r, k = m["tunes"][t][s], m["rules"][s]["tunes"][t]
                    row += [repr(float(r[x][at])) for x in each] + [int(r["covered"]["bins"][at]), repr(float(r["target"]["bins"][at])), repr(float(r["target"]["bins_used"][at])),
                                                                    k["low_counts"][at], "yes" if i in k["low_bins"] else "no",
                                                                    repr(r["noise"]["bins_without"][at]), repr(r["noise"]["bins_with"][at])]
                at += 1
            lines.append("\t".join(map(str, row)))
    return "\n".join(lines) + "\n"


def readout(m: dict) -> dict:
    """Section 5's facts, per spectrum."""
    out = {}
    for s in h.SPECTRA:
        b, r = m["bins"][s], m["rules"][s]
        where, tunes = np.flatnonzero(b["use"]), {}
        for t in v.TUNES:
            x, k = m["tunes"][t][s], r["tunes"][t]
            n, pull = x["covered"]["bins"], np.abs(x["bias"]) / x["sigma"]
            lo, big = int(np.argmin(n)), int(np.argmax(pull))
            tunes[t] = {"joint": {"covered": x["covered"]["joint"], "target": x["target"]["joint"], "target_used": x["target"]["joint_used"], "largest_low_count": k["low_joint"],
                                  "low": k["joint_low"], "chance_low_without_noise": x["noise"]["joint_without"], "chance_low_with_noise": x["noise"]["joint_with"]},
                        "low_bins": k["low_bins"], "conditioning": x["conditioning"], "seeds": {"target": x["target"]["seed"], "noise": x["noise"]["seed"]},
                        "lowest_fraction": {"bin": int(where[lo]), "covered": int(n[lo]), "of": v.N_PSEUDO, "target": float(x["target"]["bins"][lo])},
                        "largest_bias": {"bin": int(where[big]), "bias": float(x["bias"][big]), "bias_se": float(x["bias_se"][big]), "in_sigma": float(x["bias"][big] / x["sigma"][big]),
                                         "se_in_sigma": float(x["bias_se"][big] / x["sigma"][big])}}
        out[s] = {"bins": h.N_BINS[s], "tested": int(where.size), "empty": b["empty"], "not_evaluated": b["not_evaluated"], "listed_but_filled": b["listed_but_filled"],
                  "low_bins": r["low_bins"], "joint": r["joint"], "limit_bins": LIMITS["bins"][s], "limit_joint": LIMITS["joint"], "tunes": tunes}
    return R.plain({"schema": "hadronic-cov/1", "status": STATUS, "spectra": out, "of": v.N_PSEUDO, "vectors": R.N_VECTORS, "sensitivity_true_60_58_55": SENSITIVITY,
                    "tested_covariance": f"{R.N_STAT} statistical replicas, without the fluctuation, detector-response and run-period terms; not the printed one",
                    "missing_share": "events with no defined q3 or W are in none of the spectra; reading D of LL5D-139 gives the share", "sample_shift": "not bounded (section 6)"})


def run(a) -> dict:
    new_folder(a.out)
    for p, there in ((a.reruns, Path.is_dir), (a.s1_assembly, Path.is_file)):
        need(there(p), f"{p.name} is not there, so it cannot be read")
    code, files = R.code_record(), R.Files()                   # before anything is read, so that a problem with git cannot end the run late
    controls: dict = {"6": h.control6(LIMITS)}
    for k in ("declaration", "amendment"):
        pinned(files, k)
    for k in ("declaration", "file_list", "h2_definition", "flux_constraint"):
        files.repo(k)
    lists, want = committed_list(files), json.loads(pinned(files, "sixteen"))["sixteen_cells_from_the_reruns_no_verdict"]
    controls |= {"2": {"pass": True, "list": EMPTY, "empty": {s: len(x) for s, x in lists.items()}}, "classes": R.check_verdicts(files)}
    place, w_flux = Place(v.REPO / R.PINS["h2_definition"][0]), s1.flux_weights(v.REPO / R.PINS["flux_constraint"][0])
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
    controls["3"] = {"pass": True, "max_rel": max(g["resum"] for g in got.values())}
    controls["4"] = {"pass": True, "max_rel": max(g[k]["sums"] for g in got.values() for k in ("X", "T") if k in g)}
    controls["5"] = control5(got, w_flux, signs, want)
    m = measure(got, w_flux, signs, lists)
    texts, seen = {"bins.tsv": table(m), "readout.json": json.dumps(readout(m), indent=1, allow_nan=False) + "\n"}, dict(files.seen)
    for name in ms:
        need(not set(seen) & set(got[name]["seen"]), f"{name}: two files under one label")
        seen |= got[name]["seen"]
    texts["controls.json"] = json.dumps(R.plain({"schema": "hadronic-cov-controls/1", "status": STATUS, "controls": controls, **code, "numpy": np.__version__,
                                                 "lateral_signs": signs, "outputs_sha256": {k: R.sha(x.encode()) for k, x in texts.items()}, "inputs_sha256": seen}), indent=1, allow_nan=False) + "\n"
    return {"says": f"controls passed: 1 2 3 4 5 6; files read at their sha256: {len(seen)}", "outputs": write(a.out, texts)}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    sub = p.add_subparsers(dest="step", required=True)
    e, r = sub.add_parser("empty", allow_abbrev=False), sub.add_parser("run", allow_abbrev=False)
    for q, names in ((e, ("--weights", "--table139", "--out")), (r, ("--reruns", "--s1-assembly", "--out"))):
        for k in names:
            q.add_argument(k, type=Path, required=True)
    r.add_argument("--jobs", type=int, default=4)
    a = p.parse_args(argv)
    try:
        out = {"empty": empty, "run": run}[a.step](a)
    except Stop as x:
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
