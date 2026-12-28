"""review's own recalculation of #2956: binned IBU and OmniFold on simulated data with a known truth, 139.57 MeV, sixteen cells.

    recalc-ibu-truths.py <BOUND.md> <unfold's file> <folder that holds run/pairs> <half-80.sha256> <OmniFold's tilt file, or none> <grades.json of recalc-five.py>
                         <cpl_block.npz> <vf_block.npz> <cmodel_5d_139.json> <h2_definition.json> <event file> <new output file>

Written from RULES.md (state/ibu-truths139-20261225, 7720c442...) and FD-PRR's sections 4 and 5, and uses none of the project's code. From ibu_truths139.py it takes only the names in its output file.
Opens those files only, each against its sum. The event file only for the prior at each split, with recalc-repeats.py's `priors`: the generators' truths can't give it, because their weights are zero in some fine bins.
Prints no value: it writes one JSON file and prints that file's sum. Every stop comes before a result exists.
"""
import hashlib
import importlib.util
import io
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parent / "recalc-repeats.py"
if hashlib.sha256(BASE.read_bytes()).hexdigest() != "a3a37c44c815e90b88aba5412b1162125d756077ba2694f6f92aed0de0082d32":
    raise SystemExit("STOP before any grade: recalc-repeats.py has another sum")
_s = importlib.util.spec_from_file_location("rr", BASE)
R = importlib.util.module_from_spec(_s)
_s.loader.exec_module(R)
F, stop, read = R.F, R.stop, R.read

PIN = {"list": F.SUMS["list"], "events": R.PIN["events"], "grades": "3e59908da47805eb3b5965c116d1b4ee9e01f0166100fbe7c3c748c9bf75f9a3",
       "background": "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955", "program": "aef302ff6b8b3f57b384298444b82cef65d95c5b12934a226e2ac5dbe90b9f4f"}
KS = [1, 2, 3, 4, 5, 10, 20, 50, 200]
FIRST = {"mnvtune_v1": 2170000, "genie_cv": 2170100, "genie_mec": 2170200, "nuwro_cv": 2170300, "gibuu_cv": 2170400, "tilt": 2170400}
OWN = {"genie_mec": "genie_mec", "nuwro_cv": "nuwro", "gibuu_cv": "gibuu"}       # left out of the model spread; nothing for the others
SPLITS = [2170400 + i for i in range(5)]
RUNS = list(FIRST.items()) + [("gibuu_cv", s) for s in SPLITS[1:]]
TWO = ("gibuu_cv", "tilt")
WHO = {"mnvtune_v1": "Tune v1", "genie_cv": "GENIE", "genie_mec": "GENIE with MEC", "nuwro_cv": "NuWro", "gibuu_cv": "GiBUU", "tilt": "the $q_3$ tilt"}
TILT_COMMITTED = {"without": True, "with": False}       # CLOSURE-139's committed grade of the tilt, as FIVE-SHAPES.md section 4 states it
T_Q, FLOOR, SAME = 9.02936702750999, 0.05, 1e-12
SUMS = ("n_half_a", "n_half_b", "n_bkg_source_c", "n_bkg_template_d", "pseudo_signal_events", "pseudo_background_events", "template_weight_in_window", "observed_events_outside_window")
LINE = r"IBU-TRUTHS139 READ \d{4}-\d\d-\d\d mine ([0-9a-f]{64}) tilt ([0-9a-f]{64}|none)"


def near(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and bool((np.abs(a - b) <= SAME * np.abs(b)).all())


def rho(xhat, x, p):
    """The missing fraction, or None with fewer than two cells that change by 1%."""
    d, b = (x - p) / p, (xhat - x) / p
    far = np.abs(d) >= 0.01
    return float(-(b[far] @ d[far]) / (d[far] @ d[far])) if far.sum() >= 2 else None


def moves(v):
    return "undefined" if v is None else "too little" if v >= FLOOR else "too far" if v <= -FLOOR else "within 5%"


def omnifold(root, have, tilt, vol):
    """{(truth, split): (result, truth, sums of the data)} on the fine bins."""
    out = {}
    for t, s in [r for r in RUNS if r[0] != "tilt"]:
        n = f"run/pairs/{t}-half/pair_{t}_half_s{s}.npz"
        stop(n in have, f"the list has no {n}")
        with np.load(io.BytesIO(read(root / n, have[n])), allow_pickle=False) as z:
            x, y, meta = np.array(z["xsec_flat"], float), np.array(z["xtrue_flat"], float), json.loads(str(z["meta"]))
        stop(meta["input_npz_sha256"] == PIN["events"] and meta["pseudo_seed"] == s and meta["iters"] == 5, f"{n}: its record names another run")
        out[t, s] = x, y, meta
    if tilt:
        with np.load(io.BytesIO(read(*tilt)), allow_pickle=False) as z:
            x, y, meta = np.array(z["xs_k5"], float), np.array(z["xtrue_flat"], float), json.loads(str(z["meta"]))
        a = meta["alternative"]
        stop(meta["input_npz_sha256"] == PIN["events"] and meta["pseudo_seed"] == FIRST["tilt"] and meta["tier3"]["arm"] == "B0"
             and (a["truth"], a["amplitude"]) == ("q3_given_eavail_w", 0.3), "the tilt's file: its record names another run")
        out["tilt", FIRST["tilt"]] = x, y, meta
    for (t, s), (x, y, _) in out.items():
        stop(x.shape == y.shape == vol.shape and np.isfinite(x).all() and np.isfinite(y).all(), f"{t} {s}: OmniFold's shape or values")
    return {k: (x, y, np.array([m["experiment"][n] for n in SUMS], float)) for k, (x, y, m) in out.items()}


def main(argv):
    stop(len(argv) == 12, "usage: see the top of this file")
    bound, mine, root, lst, tilt, five = map(Path, argv[:6])
    out = Path(argv[11])
    stop(not out.exists(), f"{out} exists")
    rows = [ln for ln in bound.read_text().splitlines() if ln.lstrip().startswith("IBU-TRUTHS139 READ")]
    line = re.fullmatch(LINE, rows[0]) if len(rows) == 1 else None
    stop(line, "there isn't exactly one line of the director in its form")
    stop((line[2] == "none") == (argv[4] == "none"), "the tilt's file and the director's line don't agree")
    m, vol, cov, shift = R.covariance(argv[6:10])
    to = R.cells(m, vol)
    committed = {t: {n: v[n]["grade"]["exceeds"] for n in ("without", "with")} for t, v in json.loads(read(five, PIN["grades"]))["truths"].items()} | {"tilt": TILT_COMMITTED}
    theirs = omnifold(root, R.listing(read(lst, PIN["list"]), "half files"), None if line[2] == "none" else (tilt, line[2]), vol)
    runs = [r for r in RUNS if r in theirs]
    # ---- the run of ibu-chi
    with np.load(io.BytesIO(read(mine, line[1])), allow_pickle=False) as z:
        a = {k: np.array(z[k]) for k in z.files}
    meta = json.loads(str(a.pop("meta")))
    stop((meta["what"], meta["events"], meta["background"], meta["iterations"]) == ("unfold", PIN["events"], PIN["background"], KS)
         and [tuple(e) for e in meta["experiments"]] == RUNS and PIN["program"] in meta["code_sha256"].values(), "unfold's file: its record names another run")
    keys = ("F_fold", "F_sub", "xtrue_flat", "X_true", "sums", "P")
    stop(set(a) == {f"{t}_s{s}__{k}" for t, s in RUNS for k in keys} and all(np.isfinite(v).all() for v in a.values()), "unfold's file: its arrays")
    P = R.priors(argv[10], m, vol, sorted({s for _, s in runs}))
    table, apart = {}, 0.0
    for t, s in runs:
        ff, fs, y, X, sums, P0 = (a[f"{t}_s{s}__{k}"] for k in keys)
        xo, yo, so = theirs[t, s]
        stop(ff.shape == fs.shape == (len(KS), 16), f"{t} {s}: shape of the unfolded cells")
        stop(near(y, yo) and near(sums, so), f"{t} {s}: not OmniFold's simulated data")
        x = to(yo)
        stop(bool((x > 0).all()) and np.allclose(X, x, rtol=1e-12, atol=0), f"{t} {s}: the true cells")
        fine, p = P[s]
        stop(not np.any(yo[fine == 0]), f"{t} {s}: a truth where my prior has none")
        apart = max(apart, float(np.abs(P0 / p - 1).max()))
        less = np.outer(shift[OWN[t]], shift[OWN[t]]) if t in OWN else 0.0
        rec = {}
        for name, h in [("OmniFold", to(xo)), *((f"IBU {k}", ff[i]) for i, k in enumerate(KS)), ("IBU 5, background subtracted", fs[KS.index(5)])]:
            g, fault = R.both(h / x - 1, np.zeros((16, 16)), cov, less)
            rec[name] = {"rho": rho(h, x, p), "rho_with_their_prior": rho(h, x, P0), "rms": float(np.sqrt(np.mean(((h - x) / p) ** 2))), "bias": (h / x - 1).tolist(),
                         "grade": g, "fault_larger_with_the_added_term": fault}
        table[t, s] = rec
    stop(apart <= 1e-9, "my prior differs from the one in unfold's file")
    # ---- the readings
    names = [t for t in FIRST if (t, FIRST[t]) in table]
    first = {t: table[t, FIRST[t]] for t in names}
    five_d = [(table["gibuu_cv", s]["IBU 5"]["rho"], table["gibuu_cv", s]["OmniFold"]["rho"]) for s in SPLITS]
    stop(all(v is not None for pair in five_d for v in pair), "a missing fraction of GiBUU is undefined")
    sd = float(np.std([i - o for i, o in five_d], ddof=1))
    limit = max(FLOOR, T_Q * sd)
    two, res = [t for t in TWO if t in names], {}
    for t in two:
        o, i, long = (first[t][k]["rho"] for k in ("OmniFold", "IBU 5", "IBU 200"))
        stop(None not in (o, i, long), f"{t}: a missing fraction is undefined")
        D = i - o
        res[t] = {"rho_OmniFold": o, "rho_IBU": i, "OmniFold": moves(o), "IBU": moves(i), "Delta": D, "delta": limit,
                  "PR-2a": "IBU retains less" if D <= -limit else "IBU retains more" if D >= limit else "same",
                  "PR-2b": "falls" if long <= i - FLOOR else "rises" if long >= i + FLOOR else "flat", "rho_IBU_200": long}
    flag = {n: {k: {t: first[t][k]["grade"][n]["exceeds"] for t in names} for k in ("OmniFold", "IBU 5")} for n in ("without", "with")}
    o, i = flag["without"]["OmniFold"], flag["without"]["IBU 5"]
    clears = {k: not any(f[t] for t in TWO) for k, f in (("OmniFold", o), ("IBU", i))} if len(two) == 2 else None
    body = {"spread": sd, "limit": limit, "readings": res, "flags": flag, "clears_at_these_truths": clears, "OmniFold_committed_flags": committed,
            "OmniFold_flag_differs_from_committed": [t for t in names if o[t] != committed[t]["without"]],
            "only_IBU": [t for t in names if i[t] and not o[t]], "only_OmniFold": [t for t in names if o[t] and not i[t]], "both": [t for t in names if o[t] and i[t]],
            "sentences": sentences(res, two, names, flag, committed, limit), "largest_difference_of_the_priors": apart, "table": {f"{t}_s{s}": v for (t, s), v in table.items()}}
    raw = (json.dumps({"program_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "line": rows[0], **body}, indent=1, allow_nan=False) + "\n").encode()
    with open(out, "xb") as fh:
        fh.write(raw)
    print("written:", out, hashlib.sha256(raw).hexdigest())
    return 0


def joined(two, phrase, word="and"):
    """The phrase that both truths share, or one phrase each."""
    p = [phrase(t) for t in two]
    if len(set(p)) == 1:
        return p[0] + (" in both tests" if len(two) == 2 else " in the GiBUU test")
    return f" {word} ".join(f"{x} for {WHO[t]}" for t, x in zip(two, p))


def listed(names):
    n = [WHO[t] for t in names]
    return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " and " + n[-1]


def sentences(res, two, names, flag, committed, limit):
    """Sentences 0 to 5 of "What the note may say". OmniFold's flag is the committed one; where the flag here differs, only IBU's is given."""
    say = {"too far": "moves too far from the prior", "too little": "moves too little from the prior toward the truth", "within 5%": "on average recovers the change to within 5%"}
    out = {"0": f"For {listed(two)}, OmniFold " + joined(two, lambda t: say[res[t]["OmniFold"]]) + ".",
           "1": "On the same simulated data, our 5D binned IBU, with only two true bins in each observable, " + joined(two, lambda t: say[res[t]["IBU"]]) + "."}
    same = [t for t in two if res[t]["PR-2a"] == "same"]
    if same:
        up = math.ceil(limit * 100 - 1e-9) / 100
        out["2"] = f"For {'both' if len(same) == 2 else WHO[same[0]]}, the missing fractions of the two methods differ by less than {up:.2f}, the smallest difference that we count."
    ibu, here = flag["without"]["IBU 5"], flag["without"]["OmniFold"]
    omni = {t: committed[t]["without"] if committed[t]["without"] == here[t] else None for t in names}
    form = {(True, False): "with IBU, {} is no longer flagged", (True, True): "with IBU, {} is still flagged", (False, True): "{} is flagged with IBU, but not with OmniFold",
            (False, False): "{} is flagged with neither method", (None, True): "with IBU, {} is flagged", (None, False): "with IBU, {} is not flagged"}
    kind = [form[omni[t], ibu[t]] for t in two]
    text = (" and " if len(set(kind)) == 1 else ", but ").join(f.format(WHO[t]) for f, t in zip(kind, two)) + "."
    out["3"] = text[0].upper() + text[1:]
    others = [t for t in names if t not in two]
    also = "also " if any(ibu[t] for t in two) else ""
    pick = lambda o, i: [t for t in others if omni[t] is o and ibu[t] is i]  # noqa: E731
    four = [f"IBU is {also}flagged for {listed(pick(False, True))}, which OmniFold passes."] if pick(False, True) else []
    four += [f"IBU is {also}flagged for {listed(pick(None, True))}."] if pick(None, True) else []
    four += [f"OmniFold is flagged for {listed(pick(True, False))}, and IBU is not."] if pick(True, False) else []
    four += [f"Both methods are flagged for {listed(pick(True, True))}."] if pick(True, True) else []
    four += [] if any(ibu[t] for t in others) else ["IBU is flagged for none of the other generators."]
    out["4"] = " ".join(four)
    # the added term only widens the covariance, so a flag can only disappear
    gone = [(t, "IBU") for t in names if ibu[t] and not flag["with"]["IBU 5"][t]] + [(t, "OmniFold") for t in names if omni[t] and not committed[t]["with"]]
    out["5, second part"] = [f"With the enlarged covariance, {WHO[t]} is not flagged with {who}." for t, who in gone]
    return out


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))