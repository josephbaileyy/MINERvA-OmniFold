#!/usr/bin/env python3
"""ENS1, stage 2: where do F and the average E lie among the 96 single runs? By estimators, 26 December 2026.

  python3 -I -B read_runs.py S.OUT              the checks only; prints "passed" or "FAILED" for each and no number of a run
  python3 -I -B read_runs.py S.OUT RESULT       the same checks; then writes result.json and result.txt into RESULT, a new folder
                                                below /tmp/claude-1000, and prints only their sha256

Rules: RULES.md, sha256 779f81fa7deaa30aba0741962e38470a11946d5a2b5ea08e3157e9b13842de47, bound before any run was opened.
S.OUT is the fetched tar. It is read in place and never unpacked. If a check fails, no number is computed (exit 3).
The bias, its rms and maximum, and November's rule are the committed functions (nd-unfolding/, as on main at f3913384), not copies.
November's two noise vectors (s_F, s_E_scaled) come from the committed ens1_stage2.json, since the runs behind them aren't fetched.
"""
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np
from scipy.stats import beta

HERE = Path(__file__).resolve().parent
PINS = {
    "in/FILES.sha256": "645138a3be6b08346448a6b0db720bb2929b5d51b599974dc12fbacda3e6710b",
    "in/ens1_stage2.json": "c2ee701d7c23643b257f633410c8416d4ca4e8ce5eb8b8ad38ff3afd244c01fd",
    "in/h2_definition.json": "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89",
    "nd-unfolding/estimator_stability_analyze.py": "391fdc82d57357433c52c723599aec86a846564a83d09b70378d5c0fb7a3677b",
    "nd-unfolding/estimator_stability_probe.py": "03b85a6fb5d9ee97cb4e489ee69186f208a4d7d8c261b40dd9d64e4e41b81415",
    "nd-unfolding/omnifold_nn_core.py": "24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582",
    "nd-unfolding/s1_assemble.py": "b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7",
    "nd-unfolding/s5c_pseudo.py": "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
    "nd-unfolding/s5c_unfold.py": "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de",
    "nd-unfolding/s5n_pseudo.py": "029745a40c0b35edd313fd03c19ae1524d774f14ce4842e6e60728cbd69f9945",
    "nd-unfolding/s5p_stage1_inspect.py": "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71",
    "nd-unfolding/writer_temp.py": "6f08a1b0e358c48340295eadf877a0ab538a4d3afcbf78092417df39a9c5d9cc",
    "nd-unfolding/xsec_nd.py": "454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5",
}
ROOT = "/pscratch/sd/j/josephrb/ens1-a1-20261108/"
# November's order (the table of receipts/stage2-a1-analysis/README.md)
TRUTHS = ("nominal", "W1", "W2", "W3", "q3", "stage0c_gibuu", "closure_nuwro", "A7_genie_cv", "A7_genie_mec", "A7_nuwro", "A7_gibuu",
          "P1r", "P2r", "P3r", "P1g", "P2g", "P3g")
FIRST = "stage0c_gibuu"
N = 96
GOOD, BAD = 4, 94            # places 1-4 are unusually good, 94-97 unusually bad
DRAWS, SEED = 10_000, 20261226
MEASURES = ("rms", "max")
NAMES = {"rms": "rms", "max": "maximum"}


class Failed(Exception):
    pass


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def committed():
    """The committed code, the sixteen-cell matrix, the list of files and November's result."""
    for name, want in PINS.items():
        if sha((HERE / name).read_bytes()) != want:
            raise Failed(f"{name} is not the pinned file")
    sys.path.insert(0, str(HERE / "nd-unfolding"))
    import estimator_stability_analyze as esa
    m16 = np.asarray(esa.cell_matrix(str(HERE / "in/h2_definition.json")))
    return esa, m16, (HERE / "in/FILES.sha256").read_text(), json.loads((HERE / "in/ens1_stage2.json").read_text())


def single(t: str, k: int) -> str:
    return f"runs/closure/{t}/ens1_{t}_k{k:03d}_s991000.npz"


def compared(t: str) -> str:
    return f"refs/runs/control/closure/{t}/stab_control_{t}_s991000.npz"


# ---------------------------------------------------------------------------------------------------------- the checks
def say(what: str, ok: bool, say_=print) -> None:
    say_(f"{'passed' if ok else 'FAILED'}: {what}")
    if not ok:
        raise Failed(what)


def read(tar: Path, listing: str, m16: np.ndarray, say_=print) -> dict:
    """truth -> {"runs": (96, 16) cells, "true": (16,), "F": (16,), "F_true": (16,)}, after the checks of the files."""
    rc = tar.parent / "s-rc.txt"
    say("the fetch ended with 0", rc.is_file() and rc.read_text().strip() == "0", say_)
    want = {}
    for line in listing.splitlines():
        h, p = line.split("  ")
        want[p[len(ROOT):]] = h
    names = {single(t, k) for t in TRUTHS for k in range(1, N + 1)} | {compared(t) for t in TRUTHS}
    say(f"the list names {N} runs for each of {len(TRUTHS)} truths and the comparison runs", set(want) == names and len(listing.splitlines()) == len(names), say_)
    cells, metas, first_true, same_true, wrong, seen = {}, {}, {}, True, 0, []
    try:
        with tarfile.open(tar, "r:") as fh:
            for m in fh:
                seen.append(m.name)
                b = fh.extractfile(m).read() if m.isreg() else b""
                if want.get(m.name) != sha(b):
                    wrong += 1
                    continue
                with np.load(io.BytesIO(b), allow_pickle=False) as z:
                    x, xt = np.asarray(z["xsec_flat"], float), np.asarray(z["xtrue_flat"], float)
                    metas[m.name] = json.loads(str(z["meta"]))
                cells[m.name] = (m16 @ x, m16 @ xt)
                if m.name.startswith("runs/"):
                    t = m.name.split("/")[2]
                    same_true &= np.array_equal(first_true.setdefault(t, xt), xt)
    except (tarfile.TarError, EOFError):
        wrong += 1
    say("every file is there once and has its committed sha256", wrong == 0 and sorted(seen) == sorted(names), say_)
    none_moved = {"MCgen": 0, "MCreco": 0, "measured": 0, "bkg_reco": 0}
    say("every single run carries its own truth and number, and no event changed its cell", all(
        ((e := metas[single(t, k)].get("ens1") or {}).get("mode"), e.get("truth"), e.get("k"), e.get("moved_rows")) == ("closure", t, k, none_moved)
        for t in TRUTHS for k in range(1, N + 1)), say_)
    say("the runs of a truth have one true spectrum", same_true, say_)
    return {t: {"runs": np.array([cells[single(t, k)][0] for k in range(1, N + 1)]), "true": cells[single(t, 1)][1],
                "F": cells[compared(t)][0], "F_true": cells[compared(t)][1]} for t in TRUTHS}


def biases(data: dict) -> dict:
    """truth -> (b of the runs (96, 16), b of E, b of F), as November computed them."""
    return {t: (d["runs"] / d["true"] - 1.0, np.mean(list(d["runs"]), axis=0) / d["true"] - 1.0, d["F"] / d["F_true"] - 1.0) for t, d in data.items()}


def november(b: dict, old: dict, esa, say_=print) -> None:
    s_e, s_f = np.asarray(old["s_E_scaled"], float), np.asarray(old["s_F"], float)
    ok = set(old["bias"]) == set(TRUTHS)
    for t in TRUTHS if ok else ():
        new, was = esa.no_worse(b[t][1], s_e, b[t][2], s_f), old["bias"][t]
        ok &= set(new) == set(was) and all(new[key] == v if isinstance(v, bool) else abs(new[key] - v) <= 1e-9 * abs(v) for key, v in was.items())
    say("November's rms, maximum, limits and verdict come out again at all 17 truths", bool(ok), say_)


# --------------------------------------------------------------------------------------------------------- the numbers
def interval(k: int, n: int) -> list:
    """Clopper-Pearson, 95%."""
    return [0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1)), 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))]


def share(k: int) -> dict:
    return {"count": int(k), "of": N, "share": k / N, "interval95": interval(int(k), N)}


def places(v: np.ndarray) -> np.ndarray:
    """The place of each value among all of them, 1 = smallest."""
    return 1 + (v[None, :] < v[:, None]).sum(axis=1)


def numbers(b: dict, old: dict, esa) -> dict:
    s_e, s_f = np.asarray(old["s_E_scaled"], float), np.asarray(old["s_F"], float)
    draws = np.random.default_rng(SEED).integers(0, N, (DRAWS, N))
    weights = np.array([np.bincount(d, minlength=N) for d in draws]) / N
    out, place, worse_at = {}, {}, {}
    for t in TRUTHS:
        runs, e, f = b[t]
        val = dict(zip(MEASURES, np.array([esa.bias_metrics(r)[:2] for r in runs]).T))
        val_e, val_f = dict(zip(MEASURES, esa.bias_metrics(e)[:2])), dict(zip(MEASURES, esa.bias_metrics(f)[:2]))
        assumed = dict(zip(MEASURES, esa.metric_noise(f, s_f)))
        boot = weights @ runs
        boot = {"rms": np.sqrt(np.mean(boot ** 2, axis=1)), "max": np.max(np.abs(boot), axis=1)}
        rule = [esa.no_worse(e, s_e, r, s_f) for r in runs]
        if not all(r["valid"] for r in rule):
            raise Failed(f"{t}: a limit of November's rule is zero")
        worse_at[t] = np.array([not r["no_worse"] for r in rule])
        out[t] = {"november_worse_against": share(worse_at[t].sum())}
        for m in MEASURES:
            v = val[m]
            p = places(np.append(v, val_f[m]))
            place[t, m] = p
            q = np.percentile(v, [0, 5, 50, 95, 100])
            out[t][m] = {
                "F_place": int(p[-1]), "better_than_F": share((v < val_f[m]).sum()), "equal_to_F": int((v == val_f[m]).sum()),
                "F": val_f[m], "E": val_e[m], "E_sd_bootstrap": float(boot[m].std(ddof=1)), "E_interval95_bootstrap": np.percentile(boot[m], [2.5, 97.5]).tolist(),
                "runs": dict(zip(("smallest", "p5", "p50", "p95", "largest"), q.tolist()), mean=float(v.mean()), sd=float(v.std(ddof=1))),
                "sd_assumed_for_F": float(assumed[m]), "better_than_E": share((v < val_e[m]).sum()),
                "november_worse_in_this_measure": share(sum(r[m] - r[f"{m}_control"] > r[f"delta_{m}"] for r in rule))}
    others = [t for t in TRUTHS if t != FIRST]
    counts = {}
    for m in MEASURES:
        p = np.array([place[t, m] for t in others])                       # (16, 97), F last
        for kind, c in (("good", (p <= GOOD).sum(axis=0)), ("bad", (p >= BAD).sum(axis=0))):
            counts[f"{m}_{kind}"] = {"F": int(c[-1]), "largest_of_the_96": int(c[:-1].max()), "runs_with_each_count": np.bincount(c[:-1], minlength=len(others) + 1).tolist(),
                                     "F_above_all": bool(c[-1] > c[:-1].max())}
    return {"schema": "ens1-single-runs/1", "truths": out, "worse_at_one_or_more_of_17": share(np.any(list(worse_at.values()), axis=0).sum()),
            "other_truths": counts, "wording": wording(out[FIRST], counts)}


def wording(first: dict, counts: dict) -> dict:
    """The sentences fixed in RULES.md."""
    p, s = first["rms"]["F_place"], first["november_worse_against"]["share"]
    if p <= GOOD:
        case = ["unusually good", "E was judged against a run better than at least 92 of the 96.",
                "It doesn't show that E failed by chance. We look here because E failed, which favors a good F, and F may differ by its precision or missing shift."]
    elif p < BAD:
        case = ["ordinary", "An unusual comparison run doesn't explain E's failure.",
                "It doesn't show that E is worse than single runs in general; numbers 3 and 4 say how often it is."]
    else:
        case = ["unusually bad", "E failed even against a poor run. This needs a few runs with very large bias, so the files are checked again first.",
                "Before that check, it says nothing about E."]
    if s < 0.1:
        added = "Against most single runs, E would not have failed here."
    elif s <= 0.9:
        added = "Whether E failed here depended on the comparison run."
    else:
        added = "The failure here did not depend on the comparison run."
    others = [f"F has a {word} bias than single runs more often than chance gives, so it isn't simply one of them."
              for kind, word in (("good", "smaller"), ("bad", "larger")) if any(counts[f"{m}_{kind}"]["F_above_all"] for m in MEASURES)]
    return {"case": case[0], "means": case[1], "does_not_mean": case[2], "number_4": added, "other_truths": others or ["At the other truths, F looks like one of the single runs."]}


def page(r: dict) -> str:
    def pc(x):
        return f"{100 * x:.4f}"

    def sh(s):
        return f"{s['count']} of {s['of']} ({100 * s['share']:.0f}%, 95% interval {100 * s['interval95'][0]:.0f} to {100 * s['interval95'][1]:.0f}%)"
    a, w = r["truths"][FIRST], r["wording"]
    lines = ["ENS1, stage 2: F and the average E among the 96 single runs. Rules: RULES.md 779f81fa. Biases in percent of the true value.", "", f"STAGE 0c GIBUU ({FIRST})"]
    for m in MEASURES:
        d = a[m]
        lines += [f"  {NAMES[m]}: F has place {d['F_place']} of 97. Better than F: {sh(d['better_than_F'])}. Equal to F: {d['equal_to_F']}.",
                  f"    F {pc(d['F'])}   E {pc(d['E'])} +- {pc(d['E_sd_bootstrap'])}   the 96: " + "  ".join(f"{k} {pc(x)}" for k, x in d["runs"].items()),
                  f"    standard deviation assumed for F in November {pc(d['sd_assumed_for_F'])}",
                  f"    Better than E: {sh(d['better_than_E'])}. E worse by November's limit in this measure: {sh(d['november_worse_in_this_measure'])}."]
    lines += [f"  E worse by November's rule: against {sh(a['november_worse_against'])}.", f"  Case, by F's place in the rms: {w['case']}.", f"    Means: {w['means']}", f"    Doesn't mean: {w['does_not_mean']}",
              f"    {w['number_4']}", "", f"AT ONE OR MORE OF THE 17 TRUTHS, E worse by November's rule: against {sh(r['worse_at_one_or_more_of_17'])}.", "", "THE OTHER 16 TRUTHS, in November's order"]
    head = f"  {'truth':14s} {'measure':8s} {'place':>5s} {'F':>9s} {'E':>9s} {'+-':>7s} " + " ".join(f"{k:>9s}" for k in a["rms"]["runs"]) + f" {'assumed':>8s} {'<F':>3s} {'<E':>3s} {'worse':>5s}"
    lines.append(head)
    for t in TRUTHS:
        if t != FIRST:
            for m in MEASURES:
                d = r["truths"][t][m]
                lines.append(f"  {t:14s} {NAMES[m]:8s} {d['F_place']:5d} {pc(d['F']):>9s} {pc(d['E']):>9s} {pc(d['E_sd_bootstrap']):>7s} " + " ".join(f"{pc(x):>9s}" for x in d["runs"].values())
                             + f" {pc(d['sd_assumed_for_F']):>8s} {d['better_than_F']['count']:3d} {d['better_than_E']['count']:3d} {r['truths'][t]['november_worse_against']['count']:5d}")
    lines.append("  <F, <E: how many of the 96 are better than F or E. worse: against how many of the 96 November's rule (both measures) calls E worse.")
    for key, c in r["other_truths"].items():
        m, kind = key.split("_")
        lines.append(f"  {NAMES[m]}, {'places 1-4' if kind == 'good' else 'places 94-97'}: F at {c['F']} of 16 truths; the largest count of a single run is {c['largest_of_the_96']}.")
    return "\n".join(lines + [f"  {x}" for x in w["other_truths"]]) + "\n"


def main(argv) -> int:
    if len(argv) not in (1, 2):
        print(__doc__)
        return 2
    out = Path(argv[1]) if len(argv) == 2 else None
    if out is not None and (out.exists() or not str(out.parent.resolve()).startswith("/tmp/claude-1000/")):
        print("REFUSED: RESULT has to be a new folder below /tmp/claude-1000")
        return 2
    try:
        esa, m16, listing, old = committed()
        b = biases(read(Path(argv[0]), listing, m16))
        november(b, old, esa)
        if out is None:
            print("all checks passed; no number was computed")
            return 0
        r = numbers(b, old, esa)
    except Failed as e:
        print(f"STOP: {e}. No number was written; the director decides.")
        return 3
    out.mkdir(mode=0o700)
    for name, text in (("result.json", json.dumps(r, indent=1) + "\n"), ("result.txt", page(r))):
        (out / name).write_text(text)
        (out / name).chmod(0o600)
        print(f"{sha(text.encode())}  {out / name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
