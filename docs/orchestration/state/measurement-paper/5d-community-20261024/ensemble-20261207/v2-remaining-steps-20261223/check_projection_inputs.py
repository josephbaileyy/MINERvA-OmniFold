"""Do the projection's readers accept the real files? Form only: digests, metadata, shapes, and that each union histogram re-sums to its fine one.
Nothing is projected onto a cell or a bin, no event weight is summed, and no value is printed. The replay's record must be from this REPO's code.

    check_projection_inputs.py REPO REPLAY_RECORD ASSEMBLY_INPUTS"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import numpy as np

REPO = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(REPO / "nd-unfolding"), str(Path(__file__).resolve().parent)]
import mk_added_inputs as mk  # noqa: E402
import v2_projection as pj  # noqa: E402

C, uc, vp, vc = Path("/home/agent/ibu-chi-data/copyhome"), pj.uc, pj.vp, pj.vc
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


class NoCells:
    """In the place of the binnings: what is read is not projected."""
    def project(self, u):
        return None


def by_digest(roots, want):
    found = {}
    for r in roots:
        for p in sorted(Path(r).rglob("*.npz")):
            if p.stat().st_size < 50e6 and (s := sha(p)) in want:
                found.setdefault(s, p)
    return found


def step(what, f):
    try:
        print(f"{what}: {f()}", flush=True)
    except (SystemExit, Exception) as e:                        # a refusal's text could hold a value: only its kind and first words
        print(f"{what}: REFUSED, {type(e).__name__}, {' '.join(str(e).split()[:12])!r}", flush=True)


def main():
    E = REPO / mk.E

    def period_centrals():
        t, f, m, v, root = mk.PARTS["centrals"]
        got, _ = pj.va.load_class("periods", {"manifests": [{**mk.pin(REPO / mk.R / f / "class-manifest.tsv", m), "root": str(root), "report": None}],
                                              "rosters": [mk.pin(REPO / mk.T / "rosters/periods-139.tsv")]}, REPO, "139")
        x, u = pj.member_vectors({P: tuple(got[vp.stem(P, None)][k] for k in ("product", "product_sha256", "side", "side_sha256")) for P in vp.PER}, NoCells(), "period")
        return f"{len(x)} of 3 products and side files accepted"

    def responses():
        _, rows = vc.certified_manifest((REPO / mk.RECORD).read_bytes(), "cresp139")
        by = {r["member"].removesuffix(".npz"): r for r in rows}
        want = [vc.stem(f"{s}_{e}") for s in vc.bc.PRIMARY for e in ("m1", "p1")]
        x, _ = pj.member_vectors({n: (mk.CRESP_ROOT / by[n]["product"], by[n]["product_sha256"], mk.CRESP_ROOT / by[n]["side"], by[n]["side_sha256"]) for n in want}, NoCells(), "C_resp")
        return f"{len(x)} of {len(want)} products and side files accepted"

    def models():
        found = by_digest((C / "ms139-20261222T045637Z", "/home/agent/ens-build-data/models139-20261223"), {s for v in pj.MODELS.values() for s in v})
        missing = [v for v, (p, s) in pj.MODELS.items() if p not in found or s not in found]
        if missing:
            return f"NOT FOUND here: {missing}"
        x, _ = pj.member_vectors({v: (found[p], p, found[s], s) for v, (p, s) in pj.MODELS.items()}, NoCells(), "model")
        for v, (p, s) in pj.MODELS.items():
            print(f"  {v}: {found[p]} | {found[s]}")
        return f"{len(x)} of 4 accepted"

    def label():
        d = json.loads(subprocess.run(["git", "-C", str(REPO), "show", f"origin/main:{str(mk.E).rstrip("/")}/cmodel139-20261222/readout/cmodel_5d_139.json"], check=True, capture_output=True).stdout)
        ok = (d.get("positive_control") or {}).get("verdict") in ("PASS", "FAIL", "NOT_POWERED")
        made = {v: (d.get("inputs") or {}).get("products_sha256", {}).get(f"L-5D-PV_e_{v}") for v in pj.MODELS}
        return f"has a verdict {ok}, names these four unfolds {made == {v: p for v, (p, _) in pj.MODELS.items()}}"

    def truths():
        U, F = Path("/Users/josephbailey/fs4-data/ptruth/build-20261222"), mk.FINE
        inputs = {P: json.loads(str(np.load(F / f"truth_{P}.npz")["meta_json"]))["npz_sha256"] for P in vp.PER}
        fine = {P: sha(F / f"truth_{P}.npz") for P in vp.PER}
        pin = lambda p: {"path": str(p), "sha256": sha(p)}
        d = {"report": pin(U / "report.json"), "histograms": pin(U.parent / "ptruth-20261222T092229Z/s.out"), **{P: pin(U / f"truth_{P}.union.npz") for P in (*vp.PER, "ALL")}}
        x, r = pj.truth_vectors(d, Path("/"), NoCells(), {"inputs_sha256": {"input_npz": inputs, "truths": fine}}, {"truths": {P: pin(F / f"truth_{P}.npz") for P in vp.PER}}, Path("/"))
        return f"{len(x)} of 3 accepted; control 4 failed classes: {sorted(r['completeness']['failed'])}"

    def central():
        root = C / "central-20261222T053427Z/unpacked/ensemble-refree-leg-20261211/main"
        w = [p for p in root.rglob("*.npz") if p.parent.name != "table" and p.stat().st_size > 50e6]
        hit = [p for p in w if sha(p) == pj.PINS["weights"]]
        if len(hit) != 1:
            return f"the weights file: {len(hit)} of {len(w)} large files is at the pinned sha256"
        t = pj.read_table(root / "table/of_inputs_5d_v2.table.npz")
        a = pj.arrays_of(hit[0], pj.PINS["weights"], "weights")
        m = pj.meta_of(a, "weights")
        pj.common.check_row(m, pj.meta_of(t, "table"), pj.PINS["table"], t["entry"])
        side = [p for p in (*root.rglob("*.npz"), *Path("/home/agent/ibu-chi-data/central139-class-20261222T111355Z").rglob("*.npz")) if p.stat().st_size < 50e6 and sha(p) == pj.PINS["central_union"]]
        sm = pj.meta_of(dict(np.load(side[0])), "side") if side else {}
        return f"{hit[0]}: row check passed, same product as the side file {m.get('product_identity_sha256') == sm.get('product_identity_sha256')}, length equal {a['w'].shape == t['entry'].shape}"

    def replay():
        pj.check_replay(pj.strict_json(Path(sys.argv[2]).read_bytes(), "the replay"))
        return f"accepted, sha256 {sha(sys.argv[2])}"

    def assembly_inputs():
        at, d = Path(sys.argv[3]).resolve().parent, pj.va.check_inputs(pj.strict_json(Path(sys.argv[3]).read_bytes(), "the assembly's inputs"))
        have = {k: pj.va.load_class(k, d["classes"][k], at, "139") for k in pj.va.CLASSES}
        pj.va.check_members(d, have)
        return f"accepted, {sum(len(h[0]) for h in have.values())} members named, {d['n_stat']} replicas"

    def empty():
        at, d = Path(sys.argv[3]).resolve().parent, pj.strict_json(Path(sys.argv[3]).read_bytes(), "the assembly's inputs")
        p = E / "v2-projection-20261222/run-139/empty/empty.json"
        ten, lists = pj.binning_files({"path": str(p), "sha256": sha(p)}, Path("/"), d, pj.pinned_bytes(d["h2_definition"], at, "the H2 definition"))
        t = pj.read_table(C / "central-20261222T053427Z/unpacked/ensemble-refree-leg-20261211/main/table/of_inputs_5d_v2.table.npz")
        return f"{len(ten)} binnings accepted, the table has the same empty bins {pj.empty_bins(t) == lists['empty']}"

    for what, f in (("replay record", replay), ("the assembly's inputs file", assembly_inputs), ("empty bins", empty), ("period centrals", period_centrals), ("C_resp members", responses), ("model unfolds", models), ("model label", label), ("period truths", truths), ("central weights and table", central)):
        step(what, f)


if __name__ == "__main__":
    main()
