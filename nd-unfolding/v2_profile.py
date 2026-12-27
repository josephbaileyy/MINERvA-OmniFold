#!/usr/bin/env python3
"""Version 2's chain profile, derived from the base profile (nd-unfolding/profiles/v1.json) and the table below. Nothing is typed twice.

    v2_profile.py --scratch DIR > nd-unfolding/profiles/v2.json      (start it with v2_run_zen.py: it records this machine)

The table names each file of version 1 that version 2 replaces, and its new place. Everything else is carried. A digest follows its file:
a carried file keeps its digest, and a replaced one gets "$later", which ``fd_chain_profile.py fill`` turns into the committed file's. The
inputs that aren't committed (the assembly, C_resp, the predictions) are under DIR, which is also the chains' --scratch; if such a file is
there, its digest is taken from it. A file of version 1 in a new place stops. V_F's label is director-note's committed text. The run-period block's is
"$todo" until v2_period_labels.py fills it, and the driver refuses the profile until then. It reads no number, only names, bytes to hash and whether each band factor of V_F is applied. CANNOT AUTHORIZE: a run, a number or a claim.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ND = Path(__file__).resolve().parent
REPO = ND.parent
sys.path[:0] = [] if str(ND) in sys.path else [str(ND)]
import fd_chain_profile as P  # noqa: E402
import fd_g_predictions139 as G  # noqa: E402

V1 = "docs/orchestration/state/measurement-paper/5d-community-20261024"
V2 = "docs/orchestration/state/v2-5d-own-weights-20261227"      # version 2's own FD, laid out like version 1's. Until 27 December 2026 it was state/v2-5d-20261222
S = P.SCRATCH
PRED = f"{V2}/predictions"
CMODEL = V1 + "/ensemble-20261207/cmodel139-20261222/readout/cmodel_5d_139.json"
B5D = "docs/orchestration/state/ben-b-20261124/blocks5d-20261124"
CRESP = "docs/orchestration/state/measurement-scoping/assigned-uncertainties/cresp"
MOVED = {                                                  # version 1's file -> version 2's
    "nd-unfolding/pv-ladder/readouts/cmodel_5d.json": CMODEL,
    f"{CRESP}/cresp.json": f"{V2}/cresp/cresp.json",
    f"{CRESP}/CRESP-REPORT.md": f"{V2}/cresp/CRESP-REPORT.md",
    f"{B5D}/record/V_F.csv": f"{V2}/fd/with-vf/inputs/V_F.csv",
    f"{B5D}/record/blocks5d.json": f"{V2}/fd/with-vf/inputs/vf_inputs.json",
    "docs/orchestration/state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt": f"{PRED}/fig10-SHA256SUMS",
    S + "s5p-20260926": S + "predictions/fig10",
    S + "s1-20261024/s1_assembly.npz": S + "s1/s1_assembly.npz",
    S + "cresp-20261026/out/cresp.npz": S + "cresp/cresp.npz",
    S + "gencmp-e-20261101/rerun1": S + "run-e",
    S + "MINERvA-OmniFold/MINERvA101/opt/etc/MParamFiles/data/FluxConstraints/sorted_NuEConstraint_FHC_RHC_IMD.txt":
        f"{B5D}/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt",
}
# under V1 everything moves but the files no version 2 step uses: the closure grades and the readouts of the steps left out
STAY = tuple(f"{V1}/{x}" for x in (
    "fd/readout/fd_f0", "fd/readout/fd_f1", "fd/with-cpl/readout/fd_f0b", "fd/with-cpl/readout/fd_f1",
    "fd/with-vf/readout/vf-with-S/fd_f0b", "fd/with-vf/readout/vf-with-S/fd_f1", "fd/with-vf/p2", "fd/gencmp-e/INPUTS", "fd/gencmp-e/c-r",
    "fd/gencmp-e2", "fd/gencmp/INPUTS", "fd/gencmp/readout/overlap", "fd/receipts-1b", "fd/receipts-cov2d", "fd/receipts-f1",
    "fd/receipts-prr", "fd/receipts-ref-g1", "fd/receipts-vf", "fd/referee-sensitivity", "fd/xcov"))
# digests whose file isn't in the repository: {version 1's: where version 2's is under --scratch}
OUTSIDE = {"db000707": "s1/s1_assembly.npz", "4d8b5797": "cresp/cresp.npz", "a45438fa": "run-e/pred/SHA256SUMS"}
TUNE = {"path": "tune139/mnvtune_v1_xsec5d.npz", "sha256": "31f7fb971312572139aa689ebd1b7067aae39abdeb10b901b0933ec934291121"}
OMIT = {
    **dict.fromkeys(("f0", "f0b", "f1", "prr", "rsn"), "carried from version 1 at 135 MeV (director's ruling V2-GROUPD-1222)"),
    "vatlas": "it reads F0b's readout, which version 2 doesn't make",
    "xk": "not run again for version 2 (director's ruling V2-CHAIN-REPOINT-1222)",
    "eav": "not part of version 2's phase 2",
    **dict.fromkeys(("e2", "e2sens"), "a dated 135 MeV record (director's ruling GENREC-SCOPE-1222)"),
    "gover": "left out of version 2 (director's ruling GENREC-SCOPE-1222)",
    "cr": "v2_cr.py makes version 2's quadrant comparison from the final product",
}
# what the chains read there, beside the predictions themselves: main says which of these are still missing. fd_gencmp_e takes the
# assembly and C_resp from its own inputs/ folder, so they stand in two places
NEEDED = ("s1/s1_assembly.npz", "cresp/cresp.npz", "predictions/fig10/SHA256SUMS", "predictions/fig10/predictions.json", "run-e/pred/SHA256SUMS",
          "run-e/pred/predictions.json", "run-e/inputs/s1/s1_assembly.npz", "run-e/inputs/cresp/cresp.npz")
# V_F's label: director-note's words, checked by tier3-design
VF_LABEL = ("docs/orchestration/state/v2-profile-20261222/vf_label.json", "3d57639021575e1cab7f3532741be18622b789f86d59d60924d62ad63bed4cfe")
# dated notes beside two texts of the code (director, 2026-12-22): cells_note by director-note, limitation_note by tier3-design
NOTES = {"path": "docs/orchestration/state/v2-profile-20261222/product_notes.json",
         "sha256": "fa2437c2bb7a2312bf2a9ddb9987a551360e6721b2f58e9b6fc4f6bc6f3600a9"}
VF_READOUT = ("fd/with-vf/readout/S/vf-with/fd_g_readout.json", "fd/with-vf/readout/vf-with-S/fd_g_readout.json")   # version 1's label names no real file
# folders the chains read as a whole: commit every file the step before wrote there (``check --files`` looks for the folder, not in it)
WHOLE = ("data-product", "deposit-candidate", "figures", "figures-a2", "s1_assembly")
CHI2 = ("The paper's chi2", "The chi2")                    # director-note's words for the deposit (state/v2-chain-repoint-20261222/README.md)
REFERENCE = ("generator predictions compared with the sixteen cells in the article's figure, with the observables defined as in the measurement: "
             "GENIE, GENIE + MEC and MINERvA Tune v1 on hydrocarbon, NuWro and GiBUU on carbon (GiBUU in eight cells); not part of the measurement")


def factors_applied(vf: dict) -> None:
    """V_F's label says that each band's factor is applied: the pinned record must say so too."""
    raw = (REPO / vf["SOURCES"]["blocks5d_json"]).read_bytes()
    bands = json.loads(raw)["fluctuation"]["trigger"]
    if hashlib.sha256(raw).hexdigest() != vf["PINS"]["blocks5d_json"] or len(bands) != 3 or any(b["active"] is not True for b in bands.values()):
        raise SystemExit("STOP V_F's label says that all three band factors are applied, and blocks5d.json doesn't, or isn't the pinned file")


def vf_label(vf: dict) -> dict:
    raw = (REPO / VF_LABEL[0]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != VF_LABEL[1]:
        raise SystemExit(f"STOP {VF_LABEL[0]} isn't the text director-note gave")
    factors_applied(vf)
    x = json.loads(raw)
    *first, last = x["not_citable_for"]                     # the driver wants as many entries as version 1 has, two; the deposit joins them so
    return {**x, "not_citable_for": ["; ".join(first), last]}


def sha(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def moved(x: str) -> str | None:
    """Version 2's place for version 1's path, in the same spelling, or None if it is carried."""
    old = P.place(x)
    new = MOVED.get(old)
    if new is None and (old == V1 or old.startswith(V1 + "/")) and not old.startswith(STAY):
        new = V2 + old[len(V1):]
    if new is None:
        return None
    if x.startswith("$"):
        return "$P/" + new[len(S):] if new.startswith(S) else "$D/" + new
    return new


def by_digest(base: dict) -> dict:
    """{first 8 digits: path} for each committed file the base names."""
    root = str(REPO) + "/"
    return {sha(p)[:8]: p[len(root):] for p in P.named(base) if p.startswith(root) and Path(p).is_file()}


def predictions(old: dict) -> dict:
    out = []
    for o, n in zip(old["$tuple"], (*G.SETS["fig10"], None), strict=True):
        if n is None:
            out.append({**o, **TUNE})
        else:
            if (o["name"], o["cells"]) != (n["name"], n["cells"]):
                raise SystemExit(f"STOP the fig10 set has {n['name']} where version 1 has {o['name']}")
            out.append({**o, "path": n["path"], "sha256": P.LATER, "meta": {"$tuple": ["prediction", n["name"]]}, "label": n["label"]})
    return {"$tuple": out}


def new_file(f: Path, old: set) -> str:
    """The digest of a file that isn't committed, or "$later" if it isn't there. One that the base names is version 1's: it stops."""
    if not f.is_file():
        return P.LATER
    if sha(f)[:8] in old:
        raise SystemExit(f"STOP {f} is version 1's file")
    return sha(f)


def prediction_set(d: Path, which: str) -> None:
    """A set of predictions that is there must be fd_g_predictions139.py's at 139. Its names alone are version 1's too."""
    if d.exists():
        rec = json.loads((d / "predictions.json").read_bytes()) if (d / "predictions.json").is_file() else {}
        if (rec.get("set"), rec.get("def")) != (which, "139"):
            raise SystemExit(f"STOP {d} isn't fd_g_predictions139.py's set {which} at 139")


def derive(base: dict, scratch: Path, machine: dict) -> dict:
    files, used = by_digest(base), set()
    old = {x[:8] for _, x in P.leaves({k: base[k] for k in P.PARTS}) if isinstance(x, str) and P.HEX.fullmatch(x)}
    prediction_set(scratch / "predictions/fig10", "fig10")
    prediction_set(scratch / "run-e/pred", "ch")

    def outside(d8: str, n: int) -> str:
        h = new_file(scratch / OUTSIDE[d8], old)
        return h if h == P.LATER else h[:n]

    def walk(x):
        if isinstance(x, dict):
            return {k: walk(v) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v) for v in x]
        if not isinstance(x, str):
            return x
        if P.HEX.fullmatch(x):
            if x[:8] in OUTSIDE:
                used.add(x[:8])
                return outside(x[:8], len(x))
            new = moved(files[x[:8]]) if x[:8] in files else None
            return x if new is None else sha(REPO / new)[:len(x)] if new == CMODEL else P.LATER
        if "/" in x and not any(c.isspace() for c in x):
            new = moved(x)
            used.update({P.place(x)} & set(MOVED))
            return x if new is None else new
        return x.replace(*CHI2)

    parts = {k: base[k] for k in P.PARTS}
    out = walk(parts)
    mods = out["modules"]
    mods["fd_g_compare"]["PREDICTIONS"] = predictions(base["modules"]["fd_g_compare"]["PREDICTIONS"])
    mods["fd_gencmp_e"]["TUNE"] = {**base["modules"]["fd_gencmp_e"]["TUNE"], **TUNE}
    for p in mods["fd_g_compare"]["PREDICTIONS"]["$tuple"][:-1]:
        p["sha256"] = new_file(scratch / "predictions/fig10" / p["path"], old)
    mods["fd_deposit_candidate"]["REFERENCE_LABEL"] = REFERENCE
    mods["fd_cpl_addition"]["LABELS"] = "$todo"
    mods["fd_vf_addition"]["LABELS"] = vf_label(base["modules"]["fd_vf_addition"])
    names = out["inline"]["fd_vf_addition.deposit_variant"]
    names[VF_READOUT[0]] = VF_READOUT[1]
    if set(MOVED) | set(OUTSIDE) != used:
        raise SystemExit(f"STOP the base doesn't name {sorted((set(MOVED) | set(OUTSIDE)) - used)}")

    def short(new, old):
        """The same, with "$carry" for whatever didn't change, as high up as it can stand."""
        if new == old:
            return "$carry"
        if isinstance(old, dict) and isinstance(new, dict) and list(new) == list(old):
            return {k: short(new[k], old[k]) for k in old}
        if isinstance(old, list) and isinstance(new, list) and len(new) == len(old):
            return [short(a, b) for a, b in zip(new, old)]
        return new
    return {"schema": P.SCHEMA, "name": "v2", "base_sha256": P.BASE_SHA256, "machine": machine, "omit": OMIT, "split": {},
            "period_labels_in_vf": True,                    # else V_F's product and deposit don't say that C_PL came after the data
            "product_notes": NOTES,
            **{k: short(out[k], parts[k]) for k in P.PARTS}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--scratch", type=Path, required=True)
    a = ap.parse_args(argv)
    here = P.this_machine()
    if here["core"] != "Zen":
        raise SystemExit("STOP not on Zen: start this with v2_run_zen.py")
    machine = {c: {"runs_on": here} | ({} if c in P.FRESH else {"upstream_made_on": here}) for c in P.COMMANDS}
    print(P.dump(derive(json.loads(P.BASE.read_bytes()), a.scratch, machine)), end="")
    print("".join(f"[v2_profile] not there yet: {a.scratch / x}\n" for x in NEEDED if not (a.scratch / x).is_file()), end="", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
