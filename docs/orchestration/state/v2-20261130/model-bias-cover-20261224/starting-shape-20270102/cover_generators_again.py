"""The hadronic spectra and shares of cover_generators.py once more, with the covariances that have the corrected starting-shape term.
Rules: REPEAT-RULES-1.md of 2 January 2027, bound by the director. Limits, bins, truths, files and arithmetic are those of cover_generators.py, which is used unchanged.

    cover_generators_again.py read --closure-root ROOT --half-dir HALF --shift-records FOLDER --scaled FILE --scaled-sha256 SUM --unscaled FILE --unscaled-sha256 SUM --out DIR

1. cover_generators.py's own checks: the 135 MeV counts, the 80 files, the director's line.
2. The two new files: bins, values, starting simulation and every part of the covariance but the starting-shape term are those of the files in use until now, and the
   covariance changes only by one generator's shift (one product of a shift with itself taken out, one put in). RECORD.md names both sums in lines REPEAT-FILE.
3. The counts with the two covariances in use until now. They have to be the committed ones, or nothing is written.
4. The counts with the two new ones, and with them the whole low-recoil share (low_recoil_share.py, unchanged)
   and the bins outlined in the note's two maps (marks.json, by its own rule; the old counts have to give today's file).
It prints names and sums only. Exit 2 with one line, and nothing written, if anything doesn't fit. Run it from a checkout with python3 -I -B.

MEASURES: errors of the method on simulated data against our uncertainty. CANNOT AUTHORIZE: a run, or a sentence of the note."""
import argparse, hashlib, importlib.util, json, re, shutil, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
COVER = HERE.parent
OLD = COVER/"spectra-result-20261228"
OWN = COVER.parents[1]/"v2-5d-own-weights-20261227"
PINS = {
    COVER/"cover_generators.py": "3b72436fc6e5db668e7c0e1266fffb8e6cc4d074e00ddbe68a2217648d58166a",
    OLD/"low-recoil-20261230/low_recoil_share.py": "f61ba60998f6634fd3711d34ad189a22f9d5494cc1747f1c884e1f2f3bd209ee",
    OLD/"low-recoil-20261230/output.txt": "fbab6169bd631b67e43ab61b6551c49b06f07c65c640ce21926cc5a1082e4798",
    OLD/"result-scaled.json.txt": "b63cb4e5ad4116e8eb43cb1160fea8be2fd15d89855b9728f1c883d743b9ed72",
    OLD/"result-unscaled.json.txt": "f68d73134f1a037760b903f2ce868975d1324a3e2623aefe90a13e98cb37e3e4",
    COVER/"marks.json": "f0c7ed77e5b7ae9c061ea83668e87a1ba2d12f872fb9b6a0b9f9b0de9db47a92",
    OWN/"projection/projection/projection.json": "704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7",
    OWN/"without-scaling/projection/projection/projection.json": "b88eeb2d459de545ef9101f8a8f0e32babf00876905d9760f2303d58daf80112",
}
UNTIL_NOW = {"scaled": OWN/"projection/projection/projection.json", "unscaled": OWN/"without-scaling/projection/projection/projection.json"}
COMMITTED = {"scaled": OLD/"result-scaled.json.txt", "unscaled": OLD/"result-unscaled.json.txt"}
TERM = "C_model"                                                   # the starting-shape term


def pinned():
    out = {}
    for path, sha in PINS.items():
        out[path] = path.read_bytes()
        if hashlib.sha256(out[path]).hexdigest() != sha:
            raise SystemExit(f"STOP: not at its pinned sha256: {path.name}")
    return out


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


def one_shift_changed(cg, what, S, new, old):
    """The new covariance minus the old one is b b^T - a a^T, in units of the old errors. Its diagonal is the change of the term's own variance already,
    because the squares of the parts add up to sigma squared and no other part has changed."""
    a, b = (np.array(v["sigma"], float) for v in (old, new))
    diff = (np.array(new["correlation"], float)*np.outer(b, b) - np.array(old["correlation"], float)*np.outer(a, a))/np.outer(a, a)
    w = np.linalg.eigvalsh((diff + diff.T)/2)
    cg.need(w[1:-1].size == 0 or np.abs(w[1:-1]).max() < 1e-9, f"{what}: more than one shift changed in {S}")


def new_views(cg, name, path, sha, old):
    """The views of one new file. Against the file in use until now, only the starting-shape term differs, and the total with it."""
    what = f"--{name}"
    raw = path.read_bytes()
    cg.need(cg.digest(raw) == sha, f"sha256 of {what}")
    rows = re.findall(rf"^REPEAT-FILE {name} (\S+)$", cg.RECORD.read_text(), re.M)
    cg.need(rows == [sha], f"RECORD.md doesn't have exactly one line REPEAT-FILE {name} with this sum")
    views = json.loads(raw)["views"]
    for S, n in cg.SPECTRA.items():
        cg.need(S in views, f"{what} has no {S}")
        v, o = views[S], old[S]
        for k in ("cells", "labels", "f_B", "prior_tune_v1"):
            cg.need(v[k] == o[k], f"{what}: {k} of {S} is not the one until now")
        s, c = (np.array(v[k], float) for k in ("sigma", "correlation"))
        cg.need(s.shape == (n,) and np.isfinite(s).all() and (s > 0).all(), f"{what}: sigma of {S}")
        cg.need(c.shape == (n, n) and np.allclose(c, c.T, rtol=0, atol=1e-9) and np.allclose(np.diag(c), 1, rtol=0, atol=1e-9), f"{what}: correlation of {S}")
        parts, before = v["sigma_by_block"], o["sigma_by_block"]
        cg.need(parts.keys() == before.keys() and np.allclose((np.array(list(parts.values()), float)**2).sum(0), s**2, rtol=1e-9, atol=0), f"{what}: the parts of sigma of {S}")
        for k in parts:
            if k != TERM:
                cg.need(np.allclose(parts[k], before[k], rtol=1e-12, atol=0), f"{what}: {k} of {S} is not the one until now")
        cg.need(not np.allclose(parts[TERM], before[TERM], rtol=1e-9, atol=0), f"{what}: the starting-shape term of {S} is still the old one")
        one_shift_changed(cg, what, S, v, o)
    return views


def marks(cg, rule, truths, views):
    """marks.json's rule: the error relative to the unfolded value is more than twice the uncertainty with NuWro and with the GiBUU hybrid as the truth."""
    out = {"rule": rule, "edges": {}}
    for S, edges, x, unit in (("J-Eav-W", cg.W_EDGES, "W", "GeV"), ("J-Eav-q3", cg.Q_EDGES, "q3", "GeV/c")):
        n = len(edges) - 1
        both = set.intersection(*({b["bin"] for b in truths[t]["spectra"][S]["second"]["bins_above_2"]} for t in ("nuwro_cv", "gibuu_cv")))
        out[S] = [c for c, label in zip(views[S]["cells"], views[S]["labels"]) if label in both]
        out["edges"][S] = [[f"E_avail {cg.E_EDGES[c//n]:g}-{cg.E_EDGES[c//n + 1]:g} GeV", f"{x} {edges[c % n]:g}-{edges[c % n + 1]:g} {unit}"] for c in out[S]]
    return out


def same(got, want, where=""):
    """Counts, words and names exactly, numbers within 1e-10 relative. Names the first place that differs, never a value."""
    if isinstance(want, dict):
        ok = isinstance(got, dict) and got.keys() == want.keys()
        return next((x for k in want for x in [same(got[k], want[k], f"{where}/{k}")] if x), None) if ok else where
    if isinstance(want, list):
        ok = isinstance(got, (list, tuple)) and len(got) == len(want)
        return next((x for i, (a, b) in enumerate(zip(got, want)) for x in [same(a, b, f"{where}/{i}")] if x), None) if ok else where
    if isinstance(want, float):
        return None if isinstance(got, (int, float)) and abs(got - want) <= 1e-10*max(abs(want), 1e-3) else where
    return None if type(got) is type(want) and got == want else where


def main():
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("what", choices=["read"])
    for option in ("--closure-root", "--half-dir", "--shift-records", "--scaled", "--unscaled", "--out"):
        ap.add_argument(option, type=Path, required=True)
    for option in ("--scaled-sha256", "--unscaled-sha256"):
        ap.add_argument(option, required=True)
    a = ap.parse_args()
    mine = pinned()
    cg, low = module("cover_generators", COVER/"cover_generators.py"), module("low_recoil_share", OLD/"low-recoil-20261230/low_recoil_share.py")
    sums = {"scaled": a.scaled_sha256, "unscaled": a.unscaled_sha256}
    try:
        cg.need(not a.out.exists(), "--out exists")
        data = cg.pinned()
        done = cg.check_135(a.closure_root, data)
        rg = cg.grading_program()
        line, files, want, graded = cg.permitted(rg, data, a.shift_records)
        before = {n: json.loads(mine[p])["views"] for n, p in UNTIL_NOW.items()}
        views = {n: new_views(cg, n, getattr(a, n), sums[n], before[n]) for n in before}   # all of this before the 80 files are opened
        cg.only_the_scaling(views["scaled"], views["unscaled"])
        runs, cut = cg.read_80(rg, a.half_dir, files, want, graded)
        start = {S: np.mean([t[S] for _, t in runs["mnvtune_v1"]], 0) for S in cg.SPECTRA}
        today = json.loads(mine[COVER/"marks.json"])
        for n, v in before.items():                                # the old covariances first: everything has to be as committed
            old = json.loads(mine[COMMITTED[n]])
            got = json.loads(json.dumps(cg.count(v, PINS[UNTIL_NOW[n]], runs, cut, start, line, done, files)))
            for k in old:
                if k not in ("code_sha256", "permission"):
                    at = same(got[k], old[k], k)
                    cg.need(at is None, f"the old covariance ({n}) doesn't give the committed result: {at}")
            cg.need(n != "scaled" or marks(cg, today["rule"], got["truths"], v) == today, "the old counts don't give today's outlined bins")
        text = low.text(low.calculate(json.loads(mine[COMMITTED["scaled"]]), json.loads(mine[UNTIL_NOW["scaled"]])))
        cg.need(text.strip() == mine[OLD/"low-recoil-20261230/output.txt"].decode().strip(), "the old low-recoil share isn't the committed one")
        out = {}
        for n, v in views.items():
            res = cg.count(v, sums[n], runs, cut, start, line, done, files)
            res["rules"] = "REPEAT-RULES-1.md, 2 January 2027"
            res["code_sha256"][Path(__file__).name] = cg.digest(Path(__file__).resolve().read_bytes())
            out[f"result-{n}.json"], out[f"result-{n}.txt"] = json.dumps(res, indent=1, allow_nan=False) + "\n", cg.as_text(res)
            out[f"marks-{n}.json"] = json.dumps(marks(cg, today["rule"], res["truths"], v), indent=1) + "\n"
        out["low-recoil.txt"] = low.text(low.calculate(json.loads(out["result-scaled.json"]), {"views": views["scaled"]})) + "\n"
        part = a.out.with_name(a.out.name + ".partial")
        part.mkdir()
        try:
            for name, x in out.items():
                (part/name).write_text(x)
            part.rename(a.out)
        finally:
            shutil.rmtree(part, ignore_errors=True)
    except (Exception, SystemExit) as e:                           # never a traceback: its text could hold a number of the result
        told = isinstance(e, cg.Stop) or type(e).__name__ == "Refusal"
        print(f"STOP: {e if told else 'unexpected ' + type(e).__name__}", file=sys.stderr)
        return 2
    print("old covariances: as committed", "done:", *(f"{cg.digest((a.out/n).read_bytes())}  {n}" for n in out), sep="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
