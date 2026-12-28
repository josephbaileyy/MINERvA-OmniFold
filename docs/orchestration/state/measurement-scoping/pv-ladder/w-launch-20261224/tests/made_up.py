"""Made-up inputs for the end-to-end test (w-launch-20261224): the files a real run reads, with invented numbers.

write(repo, scratch) puts them under ``scratch`` at their pinned paths and re-pins the carried run list, cell list and sigma file in
``repo`` to them. No number here comes from the measurement."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

PV = "nd-unfolding/pv-ladder"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(repo, at):
    """``at``: {input key: path}. Returns the changed repository files, relative to ``repo``."""
    repo = Path(repo)
    sys.path[:0] = [str(repo / PV), str(repo / "nd-unfolding")]
    import pvl_lib as L
    rng = np.random.default_rng(20261224)
    edges = [np.asarray(L.FINE[a], float) for a in L.AXES5]
    shape = tuple(len(e) - 1 for e in edges)
    cells = int(np.prod(shape))
    ix = np.indices(shape).reshape(5, -1).T
    ix = ix[rng.random(cells) < 0.25]                                 # one event in a quarter of the fine cells: no reported cell is empty
    gen = np.column_stack([edges[k][ix[:, k]] + (0.2 + 0.6 * rng.random(len(ix))) * np.diff(edges[k])[ix[:, k]] for k in range(5)])
    reco = np.clip(gen * rng.normal(1.0, 0.03, gen.shape), [e[0] for e in edges], [e[-1] - 1e-6 for e in edges])
    n = len(gen)
    pass_reco = rng.random(n) < 0.8
    pass_truth = np.ones(n, bool)
    pass_truth[rng.choice(np.flatnonzero(pass_reco), 50, replace=False)] = False
    w = np.ones(n)
    denom = np.histogramdd(gen[pass_truth], bins=edges)[0] * 1.25
    data = reco[pass_reco][rng.permutation(int(pass_reco.sum()))][:2000]
    f = {k: Path(p) for k, p in at.items()}
    for p in f.values():
        p.parent.mkdir(parents=True, exist_ok=True)
    np.savez(f["npz"], MCgen=gen.astype(np.float32), MCreco=reco.astype(np.float32), measured=data.astype(np.float32), pass_reco=pass_reco,
             pass_truth=pass_truth, w_truth=w, w_reco=w, measured_weights=np.ones(len(data)), denom_nd=denom, flux=np.ones(shape[0]),
             data_pot=1.0, n_nucleons=1.0, nedges=5, axes=np.array(L.AXES5[2:], dtype=object), **{f"edges_{i}": e for i, e in enumerate(edges)})
    pin = {"npz": sha(f["npz"])}
    bkg = reco[pass_reco][:200]
    np.savez(f["bkg"], bkg_reco=bkg.astype(np.float32), bkg_w=np.full(len(bkg), 0.3), bkg_nd=np.zeros(shape), meta=json.dumps({"npz_sha256": pin["npz"]}))
    for i, v in enumerate(("tune_v1", "genie_mec", "nuwro", "gibuu")):
        r = np.ones(cells) if i == 0 else 1 + 0.02 * i * np.sin(np.arange(cells) / 997)
        f[v].write_text(json.dumps({"schema": L.RATIO_SCHEMA, "axes": list(L.AXES5), "r": r.tolist()}))
    np.savez(f["reference"], xsec_flat=np.ones(cells))                    # replaced by the replay's own product in the test
    pin.update({k: sha(p) for k, p in f.items() if k != "npz"})
    plan_path = repo / PV / "w_study_runs.json"
    plan = json.loads(plan_path.read_text())
    changed = [f"{PV}/w_study_runs.json"]
    for key, where in (("cells", ("inputs", "npz", "sha256")), ("sigma", ("input_npz_sha256",))):
        p = repo / plan["inputs"][key]["path"]
        rec = json.loads(p.read_text())
        d = rec
        for k in where[:-1]:
            d = d[k]
        d[where[-1]] = pin["npz"]
        p.write_text(json.dumps(rec) + "\n")
        pin[key] = sha(p)
        changed.append(plan["inputs"][key]["path"])
    for k, s in pin.items():
        plan["inputs"][k]["sha256"] = s
    plan_path.write_text(json.dumps(plan) + "\n")
    return changed
