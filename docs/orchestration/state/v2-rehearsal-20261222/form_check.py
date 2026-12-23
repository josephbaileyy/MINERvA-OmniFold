#!/usr/bin/env python3
"""Do the programs of the real run accept the real files that exist already? Form only: it prints yes or no, and no value is computed or shown.

    form_check.py [real-inputs.json]        from a checkout that has this state folder; needs the files at home

It calls the programs' own readers wherever a reader can be called alone. Where a reader would go on and compute, it asks for what that reader asks
for, and rehearse_format.py runs the whole reader on a made-up file with the real file's metadata. Each array of numbers must also be finite, and
not negative where it is a cross section, a variance or a count. Ends with 1 if anything is refused.
"""
import contextlib
import io
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import real_run as RR  # noqa: E402

R, ND, sha = RR.R, RR.ND, RR.sha
import fd_flux_boot as FB  # noqa: E402
import fd_g_compare as fg  # noqa: E402
import fd_g_diag as gd  # noqa: E402
import fd_gencmp139 as W  # noqa: E402
import v2_cr as CR  # noqa: E402
import v2_period_audit as PA  # noqa: E402
import v2_period_offsets as PO  # noqa: E402
import v2_projection as VP  # noqa: E402

sa, COPY = PO.sa, Path("/home/agent/ibu-chi-data/copyhome")
bad = []


def ask(what: str, f) -> None:
    """f returns True, or a number of things that were accepted. Its own words are dropped: they could hold a value."""
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            ok = f()
        word = "no" if ok is False or ok == 0 else "yes" if ok is True else f"yes, all {ok}"
    except (Exception, SystemExit) as e:                      # noqa: BLE001
        word = f"no ({type(e).__name__})"
    if word.startswith("no"):
        bad.append(what)
    print(f"{word:14} {what}", flush=True)


def load(p) -> dict:
    with np.load(p, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def sound(z: dict) -> bool:
    n = {k: v for k, v in z.items() if v.dtype.kind in "fiu"}
    return bool(n) and all(np.isfinite(v).all() and (not k.startswith(("xsec", "sumw2", "nevt")) or (v >= 0).all()) for k, v in n.items())


def every(paths, want: int, f) -> int:
    paths = sorted(paths)
    return len(paths) if len(paths) == want and all(f(p) for p in paths) else 0


def main() -> int:
    I = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "real-inputs.json")
    d = json.loads(I.read_bytes())
    file = {k: Path(v["path"]) for k, v in d["files"].items()} | {k: R / p for k, p in RR.HERE.items()}
    job = {k: Path(v["path"]) for k, v in d["folders"].items()}
    print(f"inputs file {sha(I)}")
    ask("every file and every job's list at the sha256 in the inputs file", lambda: all(sha(v["path"]) == v["sha256"] for v in d["files"].values())
        and all(sha(job[k] / "out.sha256") == v["sha256"] for k, v in d["folders"].items()))

    # the generator jobs: fd_gencmp139.py refs, all its checks before it adds carbon and hydrogen
    ask("hydrogen's log, by fd_gencmp139.caveats: nothing was left uncompared", lambda: W.caveats(file["job-log"].read_text()) == [])
    ask("the native job's log, by fd_gencmp139.native_checks", lambda: W.native_checks(file["native-log"].read_text()) is None)
    ask("carbon: record, status and order 3's two digests, by fd_gencmp139.carbon_job", lambda: len(W.carbon_job(job["carbon"])[2]) == 2)
    for k, rel, samples in (("carbon", "rebuild.json", W.CARBON), ("hydrogen", "h139/rebuild.json", W.HYDROGEN), ("native", "n139/rebuild.json", W.NATIVE)):
        src = (job[k] / "out" / rel).parent

        def variants(k=k, rel=rel, samples=samples, src=src):
            names = W.outputs(W.rebuild(job[k], rel, samples)[0], src, samples)
            return len(names) if all(sound(z) and all(z[a].shape == (fg.N_FINE,) for a in ("xsec_flat", "sumw2_flat", "nevt_flat")) for z in (load(src / f"{n}.npz") for n in names)) else 0
        ask(f"{k}: each variant is the one its job recorded (fd_gencmp139.outputs), on the fine grid, sound", variants)
    for n in ("gibuu_H_alt_139.npz", "genie139/mp3a_fine_genie_cv.npz"):
        ask(f"hydrogen's {n}: in the job's list, sound", lambda n=n: W.rebuild(job["hydrogen"], "h139/rebuild.json", W.HYDROGEN)[1][n] == sha(job["hydrogen"] / "out" / n)
            and sound(load(job["hydrogen"] / "out" / n)))

    # Tune v1's truth
    tune = [p for p in fg.PREDICTIONS if p["name"] == "mnvtune_v1"][0]
    ask("the tune file, by Stage G's own reader (fd_g_compare.prediction_problems)", lambda: fg.prediction_problems(file["tune"], tune) == [])
    ask("the tune file as 5A's prior (v2_period_offsets.check_prior), not made from the central's input", lambda: PO.check_prior(
        file["tune"].read_bytes(), VP.PINS["input_npz"])["is_the_centrals"] is False)
    ask("the tune file is the one that fd_g_predictions139.py and v2_profile.py pin", lambda: sha(file["tune"]) == RR.M.TUNE["sha256"])

    # the central value
    def central():
        m = json.loads(str(load(file["central"])["meta"]))
        sa.check_meta(file["central"], "s5p-numerics/1", 42, False, {"construction": "data", "truth": "nominal", "bootstrap_seed": None, "jitter_seed": None,
                                                                     "input_npz_sha256": VP.PINS["input_npz"]})
        return isinstance(m["bkg_dump_sha256"], str) and CR.fine(file["central"].read_bytes(), "the central").shape == (fg.N_FINE,) and sound(load(file["central"]))
    ask("the central value: 5A's demands on its metadata (s1_assemble.check_meta), and v2_cr.py's reader", central)

    # C_model at 139
    def cmodel():
        c = json.loads((R / RR.M.CMODEL).read_bytes())
        x, S = np.asarray(c["x"], float), np.asarray(c["S"], float)
        return tuple(c["vertices"]) == gd.VERTICES and x.shape == (16,) and S.shape == (3, 16) and bool(np.isfinite(x).all() and (x > 0).all() and np.isfinite(S).all())
    ask("the C_model record at 139: the vertices, x and S that Stage G and the audit read", cmodel)

    # the flux universes
    def flux(p):
        z = load(p)
        m = json.loads(str(z["meta"]))
        return (m["schema"], m["universe"]) == ("s5p-universe/1", "Flux:" + p.stem.removeprefix("S1_Flux_")) and sa.xs(p).shape == (fg.N_FINE,) and sound(z)
    ask("the flux universes: fd_flux_boot.universes' demands", lambda: every((COPY / "v2members-20261222T115224Z/unpacked").glob(
        "ensemble-arraysa-universes139-*/main/task-*/*/product/S1_Flux_*.npz"), FB.N_UNIVERSES, flux))

    # the run periods
    def member(p):
        z = load(p)
        m = json.loads(str(z["meta"]))
        P, b = p.stem.split("_")[1:3]
        b = None if b == "b-" else int(b[1:])
        return (m["schema"], m["construction"], m["truth"], m["estimator_seed"], m["iters"], m["config"], m["jitter_seed"], m["bootstrap_seed"]) == (
            "s5p-numerics/1", "data", "nominal", 42, 5, "R", None, b) and P in RR.PER and sound(z) and (
            b is None or {k: m["code_sha256"].get(k) for k in PA.REPLICA_CODE} == PA.REPLICA_CODE)
    added = COPY / "v2added-20261222T125204Z/unpacked/ensemble-arraysa-periods139-20261219T061733Z/main"
    again = COPY / "periods139r-20261223T002924Z/unpacked/ensemble-arraysa-periods139r-20261222T215543Z/main"
    ask("the 3 period centrals: the audit's demands on each unfold", lambda: every(added.glob("task-*/*/product/5b_*.npz"), 3, member))
    ask("the 30 period replicas: the same, and the code with the fix of KNOWN_ISSUES 113", lambda: every(again.glob("task-*/*/product/5b_*.npz"), 30, member))

    def truth(P):
        z = load(file[f"truth_{P}"])
        m, own = json.loads(str(z["meta_json"])), json.loads(str(load(next(added.glob(f"task-*/5b_{P}_b-_j-/product/5b_{P}_b-_j-.npz")))["meta"]))
        return (m["schema"], m["npz_sha256"], m["code_sha256"]) == ("s5p-mc-truth-pred/1", own["input_npz_sha256"], sa.sha256(ND / "s5p_mc_truth_pred.py")) and sound(z)
    ask("the 3 period truths: made from their period's own input, by this checkout's tool", lambda: 3 if all(map(truth, RR.PER)) else 0)
    ask("the 2D run-period files are the audit's (v2_period_audit.FIXED)", lambda: all(sha(file[k]) == PA.FIXED[k] for k in ("playlist_npz", "playlist_json", "analysis_2d")))

    def two_d():
        A, to = json.loads(file["analysis_2d"].read_bytes()), PA.moved(d["unfolds_2d"])
        runs = {p for X in RR.PER for p in (A["_roles"][X]["s42"], A["_roles"][X]["s43"], *A["_roles"][X]["boot"])}
        return len(runs) if all(to(p) != Path(p) and sha(to(p)) == A["_runs"][p]["sha256"] for p in runs) else 0
    ask("the 2D unfolds: at home under the audit's paths, at their recorded sha256", two_d)
    print("FORM " + (f"FAIL: {len(bad)} refused" if bad else "OK"), flush=True)
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
