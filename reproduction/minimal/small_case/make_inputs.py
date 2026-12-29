#!/usr/bin/env python3
"""Make the small simulated case: made-up events in the stored form that the 5D programs read. No real data, no ROOT.

    python3 make_inputs.py OUT_DIR

Writes into OUT_DIR (which must not exist):
  central.npz            simulated events (true and measured values, selections, weights), the measured events, the
                         truth denominator, flux, exposure, target nucleons and the analysis's fine grid
  background.npz         background events with their weights
  bank/cv.npz            the same events in the form of the weight bank, with the true values that are undefined as NaN
  bank/2p2h_0_*.npy      one varied set of event weights
  bank/Flux_0_*.npy, flux.npz   one variation of the neutrino flux: event weights, and its own integrated flux
  shifted.npz, shifted_background.npz   the same case with every muon momentum scaled by 1.01, as a detector variation
  response.npz, response_background.npz   the same case with every simulated measured E_avail scaled by 0.98 (the response term)
  period.npz, period_background.npz   a part of the events with the same part of the exposure, as one run period
  start.json             another starting shape for the unfolding: one factor per bin
  two*.npz, two_bank/    all of this again with two variables only, pT and p_parallel (the unbinned 2D result)
  SHA256SUMS

The shapes are invented smooth functions. They are not a physics model and not MINERvA's data. The numbers of the small
case therefore mean nothing; they only have to come out the same again.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

SEED = 20261226
N_SIM, N_BACKGROUND = 20_000, 1_000
UNDEFINED = 2_801            # s5p_universe.py asks for exactly this many events without a true q3 or W
EDGES = {                    # the fine grid of the 5D result (nd-unfolding/s5p_stage1_inspect.py, FINE)
    "pt": [0.0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5],
    "pz": [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 15.0, 20.0, 40.0, 60.0],
    "eavail": [0.0, 0.1, 0.2, 0.4, 0.8, 1.5, 3.0, 100.0],
    "q3": [0.0, 0.2, 0.4, 0.6, 0.8, 1.2, 2.0, 100.0],
    "W": [0.0, 1.1, 1.4, 1.8, 2.2, 3.0, 100.0],
}


def draw(rng, n):
    """n made-up events in (pT, p_parallel, E_avail, q3, W)."""
    pt = np.clip(rng.gamma(2.6, 0.22, n), 0.002, 4.4)
    pz = np.clip(1.5 + rng.gamma(2.0, 2.2, n), 1.501, 59.0)
    q3 = np.clip(0.35 * pt + rng.gamma(2.0, 0.35, n), 0.01, 90.0)
    eavail = np.clip(q3 * rng.beta(1.6, 2.2, n), 0.0005, 90.0)
    w = np.clip(0.94 + 0.9 * eavail + rng.gamma(1.5, 0.18, n), 0.9, 90.0)
    return np.column_stack([pt, pz, eavail, q3, w])


def smear(rng, x):
    """What a detector might measure for the events x."""
    scale = np.array([0.05, 0.06, 0.20, 0.12, 0.08])
    low, high = np.array([0.001, 1.4, 0.0, 0.005, 0.9]), np.array([4.6, 62.0, 95.0, 95.0, 95.0])
    return np.clip(x * rng.normal(1.0, scale, x.shape), low, high)


def histogram(x, weights, edges):
    return np.histogramdd(np.asarray(x, float), bins=edges, weights=weights)[0]


def save(path, **arrays):
    with open(path, "xb") as stream:
        np.savez(stream, **arrays)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def events(rng, shift):
    """The arrays of one stored file. ``shift`` scales the simulated muon momenta, true and measured alike."""
    edges = [np.array(e) for e in EDGES.values()]
    gen = draw(rng, N_SIM)
    reco = smear(rng, gen)
    accepted = rng.random(N_SIM) < 0.55 + 0.35 * np.exp(-gen[:, 0])
    w_truth = 0.25 * rng.uniform(0.8, 1.2, N_SIM)
    w_reco = w_truth * rng.uniform(0.95, 1.05, N_SIM)
    source = draw(rng, N_BACKGROUND)
    background, w_background = smear(rng, source * [1.1, 0.9, 1.3, 1.2, 1.1]), rng.uniform(0.2, 0.3, N_BACKGROUND)
    # the "data": other events of the same functions with a changed truth, plus some background
    truth = draw(rng, N_SIM)
    changed = 0.25 * (1.0 + 0.35 * np.tanh(truth[:, 2] - 0.4)) * (0.55 + 0.35 * np.exp(-truth[:, 0]))
    seen = smear(rng, truth[rng.random(N_SIM) < changed])
    extra = smear(rng, draw(rng, N_BACKGROUND) * [1.1, 0.9, 1.3, 1.2, 1.1])[rng.random(N_BACKGROUND) < 0.25]
    measured = np.concatenate([seen, extra])
    gen[:, :2] *= shift
    reco[:, :2] *= shift
    background[:, :2] *= shift
    undefined = np.zeros(N_SIM, bool)
    undefined[rng.choice(N_SIM, UNDEFINED, replace=False)] = True
    gen = gen.astype(np.float32)
    in_bank = gen.copy()
    gen[undefined, 3:] = -9999.0
    in_bank[undefined, 3:] = np.nan
    central = {
        "MCgen": gen, "MCreco": reco.astype(np.float32), "measured": measured.astype(np.float32),
        "pass_reco": accepted, "pass_truth": np.ones(N_SIM, bool), "w_truth": w_truth, "w_reco": w_reco,
        "measured_weights": np.ones(len(measured)), "denom_nd": histogram(gen, w_truth, edges),
        "flux": np.full(len(edges[0]) - 1, 6.0e-4), "data_pot": np.array(1.0e21), "n_nucleons": np.array(3.0e30),
        "nedges": np.array(len(edges)), "axes": np.array(list(EDGES)[2:]), **{f"edges_{i}": e for i, e in enumerate(edges)},
    }
    back = {"bkg_reco": background.astype(np.float32), "bkg_w": w_background, "bkg_nd": histogram(background, w_background, edges)}
    return central, back, in_bank


def first_two(central, back):
    """The same events with pT and p_parallel only."""
    edges = [central["edges_0"], central["edges_1"]]
    keep = {k: v for k, v in central.items() if not k.startswith("edges_")}
    for key in ("MCgen", "MCreco", "measured"):
        keep[key] = central[key][:, :2]
    keep.update(denom_nd=histogram(keep["MCgen"], central["w_truth"], edges), nedges=np.array(2), axes=np.array([], dtype="<U1"), edges_0=edges[0], edges_1=edges[1])
    return keep, {"bkg_reco": back["bkg_reco"][:, :2], "bkg_w": back["bkg_w"], "bkg_nd": histogram(back["bkg_reco"][:, :2], back["bkg_w"], edges)}


def response(central, back):
    """The simulated events with another measured E_avail; the measured events and the truth stay."""
    edges = [central[f"edges_{i}"] for i in range(5)]
    reco, background = central["MCreco"].copy(), back["bkg_reco"].copy()
    reco[:, 2] *= np.float32(0.98)
    background[:, 2] *= np.float32(0.98)
    return {**central, "MCreco": reco}, {**back, "bkg_reco": background, "bkg_nd": histogram(background, back["bkg_w"], edges)}


def period(central, back, part=0.4):
    """The first 40 % of the simulated, measured and background events, with 40 % of the exposure."""
    edges = [central[f"edges_{i}"] for i in range(5)]
    simulated, measured, background = (int(part * len(x)) for x in (central["MCgen"], central["measured"], back["bkg_w"]))
    keep = dict(central)
    for key in ("MCgen", "MCreco", "pass_reco", "pass_truth", "w_truth", "w_reco"):
        keep[key] = central[key][:simulated]
    for key in ("measured", "measured_weights"):
        keep[key] = central[key][:measured]
    keep.update(denom_nd=histogram(keep["MCgen"], keep["w_truth"], edges), data_pot=central["data_pot"] * part)
    x, w = back["bkg_reco"][:background], back["bkg_w"][:background]
    return keep, {"bkg_reco": x, "bkg_w": w, "bkg_nd": histogram(x, w, edges)}


def starting_shape():
    """One factor per bin of the five variables; it changes with E_avail and W."""
    middle = [(np.array(e[:-1]) + np.array(e[1:])) / 2 for e in EDGES.values()]
    e, w = middle[2][:, None, None], middle[4][None, None, :]
    factor = np.broadcast_to(1.0 + 0.15 * np.tanh(e - 0.5) - 0.10 * np.tanh(w - 1.8), [len(m) for m in middle])
    return {"schema": "pvl-ratio/1", "axes": list(EDGES), "r": factor.ravel().tolist()}


def save_pair(out, name, background_name, central, back):
    sha = save(out / name, **central)
    save(out / background_name, **back, meta=json.dumps({"npz_sha256": sha}))


def main(out: Path) -> int:
    out.mkdir()
    (out / "bank").mkdir()
    (out / "two_bank").mkdir()
    central, back, in_bank = events(np.random.default_rng(SEED), 1.0)
    save_pair(out, "central.npz", "background.npz", central, back)
    two, two_back = first_two(central, back)
    save_pair(out, "two.npz", "two_background.npz", two, two_back)
    save(out / "two_bank/cv.npz", bkg_cols=two_back["bkg_reco"], **{k: two[k] for k in ("MCgen", "MCreco", "pass_reco", "pass_truth", "measured")})
    names = ("td_pt", "td_pz", "td_ea", "td_q3", "td_w")
    save(out / "bank/cv.npz", MCgen=in_bank, bkg_cols=back["bkg_reco"], **{k: central[k] for k in ("MCreco", "pass_reco", "pass_truth", "measured")},
         **{k: central["MCgen"][:, i] for i, k in enumerate(names)})
    factor = 1.0 + 0.10 * np.exp(-central["MCgen"][:, 2] / 0.3)          # one varied set of weights: more events at small E_avail
    varied = {"wt": central["w_truth"] * factor, "wr": central["w_reco"] * factor, "tdw": central["w_truth"] * factor, "bkgw": back["bkg_w"] * 1.05}
    for key, value in varied.items():
        np.save(out / f"bank/2p2h_0_{key}.npy", value.astype(np.float32))
        if key != "tdw":
            np.save(out / f"two_bank/2p2h_0_{key}.npy", value.astype(np.float32))
    factor = 1.0 + 0.08 * np.tanh(central["MCgen"][:, 1] / 10.0)          # a flux variation: more events at high p_parallel, and more flux
    for key, value in {"wt": central["w_truth"] * factor, "wr": central["w_reco"] * factor, "tdw": central["w_truth"] * factor, "bkgw": back["bkg_w"] * 1.03}.items():
        np.save(out / f"bank/Flux_0_{key}.npy", value.astype(np.float32))
    save(out / "flux.npz", hFluxCV=central["flux"], hFluxUniv=(central["flux"] * np.linspace(1.02, 1.05, len(central["flux"])))[:, None])
    (out / "start.json").write_text(json.dumps(starting_shape()))
    save_pair(out, "response.npz", "response_background.npz", *response(central, back))
    save_pair(out, "period.npz", "period_background.npz", *period(central, back))
    save_pair(out, "two_period.npz", "two_period_background.npz", *first_two(*period(central, back)))
    two_edges = [two["edges_0"], two["edges_1"]]          # the other form the program accepts: the filled denominator itself
    np.save(out / "two_bank/2p2h_0_denom_nd.npy", histogram(two["MCgen"], varied["tdw"], two_edges))
    central, back, _ = events(np.random.default_rng(SEED), 1.01)
    save_pair(out, "shifted.npz", "shifted_background.npz", central, back)
    save_pair(out, "two_shifted.npz", "two_shifted_background.npz", *first_two(central, back))
    files = sorted(p for p in out.rglob("*") if p.is_file())
    (out / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}\n" for p in files))
    print(f"{len(files)} files, {len(central['measured'])} measured events, {N_SIM} simulated ones")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    sys.exit(main(Path(sys.argv[1])))
