#!/usr/bin/env python3
"""The present chain on simulated events, with single parts changed. Never opens the member "measured" or our unfolded values.

    python -I step1.py --part window --threads 5 --out NAME.npz      rules: ../window/RULES-2.md
    python -I step1.py --part more   --threads 5 --out NAME.npz      the same rules, eight further controls, only if they ask for them
    python -I step1.py --part main   --threads 5 --out NAME.npz      rules: RULES.md

Writes per truth, run and iteration the cross section per fine cell. A cell can hold a single event: the output stays in the hub."""
import argparse, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
SCI = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(SCI, "bias2"), os.path.join(SCI, "cause2")]
import numpy as np
import common2 as c2
import ibu2
import cause2 as cz                                     # train, last_fit, fill: the functions CAUSE2 used

PINS = {"bias2/common2.py": "dd405582a0bd9002d7a509d0266e42edb0e69d02e9710f64c8c74cfc9e11f05c", "bias2/ibu2.py": "19e8d1cfd2446c92407f36b7930d0ba21e7c81271e0e2a8b090d73d1280e59f1",
        "bias2/weights-1.npz": "9721267250889deb9525ad9b866837b8101b88da94ea82386565a5fd5d078d88", "cause2/cause2.py": "f9474cc19a83f93f459cc899cc5cacd67e2bf8ccc4cad47e6ebe084554ac4984"}
TRUTHS = ("A7_nuwro", "A7_gibuu", "q3")
PARTS = {"window": ([("A7_gibuu", k) for k in ("S", "Sprime", "K1", "K2")], 80 * 60, "../window/RULES-2.md"),
         "more": ([("A7_gibuu", f"K{i}") for i in range(3, 11)], 150 * 60, "../window/RULES-2.md"),
         "main": ([(t, k) for t in TRUTHS for k in ("S", "T", "C") if (t, k) != ("A7_gibuu", "S")], 170 * 60, "RULES.md")}      # GiBUU's S comes from the first part
ITER, FEW, FLAT, BIG, EMPTY = 5, 25, 1e-2, 1e-4, 1e-3
CONTROLS, NEARLY = {f"K{i}": i for i in range(1, 11)}, .02
cz.NEG = 1e-2                                           # control 3 of these rules


def trees(threads, sim, w_sim, data, w_data):
    """The present step 1: classifier, measured (1) against simulated (0); factor for each simulated event."""
    m = cz.train("binary", threads, np.concatenate((sim, data)), np.r_[np.zeros(len(sim)), np.ones(len(data))], np.r_[w_sim, w_data])
    p = np.clip(m.predict(sim, num_threads=threads), cz.CLIP, 1 - cz.CLIP)
    return p / (1 - p)


def counting(levels_sim, w_sim, levels_data, w_data, few=FEW):
    """Step 1 by counting. levels: cell numbers from fine to coarse. Factor per simulated event, and the share of measured weight in fine cells without simulated weight."""
    f, todo, lost = np.ones(len(w_sim)), np.ones(len(w_sim), bool), None
    for a, b in zip(levels_sim, levels_data):
        n = int(max(a.max(), b.max())) + 1
        rows, sim, dat = np.bincount(a, minlength=n), np.bincount(a, w_sim, n), np.bincount(b, w_data, n)
        if lost is None:
            lost = float(dat[sim <= 0].sum() / dat.sum())
        good = (rows >= few) & (sim > 0)
        use = todo & good[a]
        f[use] = (dat / np.where(sim > 0, sim, 1))[a[use]]
        todo &= ~use
    return f, lost


def unfold(threads, step1, gen, w, w_reco, ok, record, iterations=ITER):
    """step1(weights of the reconstructed simulated events) -> their factors; then the present chain."""
    push, bad = np.ones(len(gen)), []
    for k in range(iterations):
        new = np.ones(len(gen))
        new[ok] = step1(w_reco[ok] * push[ok])
        c2.need(np.isfinite(new).all() and new.min() >= 0, "control 3: factors of step 1")
        new, b = cz.fill(threads, gen, ok, new)
        bad.append(b)
        pull = push * new
        push = cz.last_fit(threads, gen, w, pull)
        record(pull, push)
    return bad


def pick(rng, rows, w, n, total):
    """n of these rows at random, drawn again until their weight is that total within 2%."""
    c2.need(n > 0, "control 4: no event outside the window")
    for _ in range(10000):
        q = rng.choice(rows, n, replace=False)
        if abs(w[q].sum() / total - 1) < NEARLY:
            return q
    c2.stop("control 4: no draw with that weight")


def levels(x, edges):
    """Cell numbers of rows inside the window: five observables; (E_avail, q3, W); (E_avail, W)."""
    i = [np.searchsorted(e, x[:, k], side="right") - 1 for k, e in enumerate(edges)]
    n = [len(e) - 1 for e in edges]
    return [np.ravel_multi_index([i[k] for k in ax], [n[k] for k in ax]) for ax in ((0, 1, 2, 3, 4), (2, 3, 4), (2, 4))]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--threads", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--part", choices=sorted(PARTS), required=True)
    a = ap.parse_args(argv)
    out = os.path.join(HERE, a.out)
    c2.need(os.path.basename(a.out) == a.out and a.out.endswith(".npz") and not os.path.exists(out), "--out: a new file name ending in .npz")
    for k, s in PINS.items():
        c2.need(c2.sha(os.path.join(SCI, k)) == s, f"{k}: another sha256")
    import lightgbm
    c2.need(lightgbm.__version__ == "4.6.0", "another LightGBM")
    C = c2.code()
    with np.load(os.path.join(SCI, "bias2", "weights-1.npz"), allow_pickle=False) as z:
        table = {k: z[k] for k in c2.GEN}
    ev, _ = c2.load_events()
    edges, n = ev["edges"], int(np.prod([len(e) - 1 for e in ev["edges"]]))
    c2.need(ev["pass_truth"].all(), "an event that isn't true signal")
    cell = c2.fine_code(C, ev["MCgen"], edges)
    B2 = {s: c2.bin_of_cell(edges, ax) for s, ax in c2.SPECTRA.items()}
    runs, limit, rules = PARTS[a.part]
    inside = np.zeros(len(cell), bool)
    inside[ev["pass_reco"]] = C.neg.fid_mask(ev["MCreco"][ev["pass_reco"]], edges)
    gen, reco = ev["MCgen"].astype(float), ev["MCreco"].astype(float)
    wt, wr = np.asarray(ev["w_truth"], float), np.asarray(ev["w_reco"], float)
    c2.need(min(wt.min(), wr[ev["pass_reco"]].min()) >= 0, "control 3: weights of the simulation")
    res, notes, t0, longest = {}, {}, time.time(), 0.0

    def one(name, kind, r, A, B, iterations=ITER):
        """A: the half that is unfolded; B: the half that is the measured sample with weights r."""
        ok = (inside if kind in ("C", "Sprime") else ev["pass_reco"])[A].copy()
        m = B[(ev["pass_reco"] if kind == "T" else inside)[B]]
        wd = wr[m] * r[m]
        note = {"measured": len(m)}
        if kind in CONTROLS:                                               # as many events from inside, with the same weight
            away = ev["pass_reco"][A] & ~inside[A]
            ok[pick(np.random.default_rng(CONTROLS[kind]), np.flatnonzero(inside[A]), wr[A], int(away.sum()), float(wr[A][away].sum()))] = False
        out_ = ev["pass_reco"][A] & ~ok
        note.update({"simulated": int(ok.sum()), "selected, treated as missed": int(out_.sum()), "their weight": float(wr[A][out_].sum())})
        if kind == "C":
            ls, ld = levels(reco[A][ok], edges), levels(reco[m], edges)

            def step1(v):
                f, lost = counting(ls, v, ld, wd)
                note.setdefault("measured weight without simulation", []).append(lost)
                c2.need(lost <= EMPTY, f"control 4: {lost}")
                return f
        else:
            src = gen if kind == "T" else reco
            xs, xd = src[A][ok], src[m]
            step1 = lambda v: trees(a.threads, xs, v, xd, wd)
        c2.need(all(np.isfinite(q).all() for q in ((xs, xd) if kind != "C" else (reco[A][ok], reco[m]))), "values that aren't finite")
        w, cc = wt[A], cell[A]
        down = 2 * c2.cell_sum(cc, w, n)
        got = {"pull": [], "push": []}

        def record(pull, push):
            for q, v in (("pull", pull), ("push", push)):
                got[q].append(c2.cross_section(C, ev, 2 * c2.cell_sum(cc, w * v, n), down))
        note["predicted factors not positive"] = unfold(a.threads, step1, gen[A], w, wr[A], ok, record, iterations)
        cb = cell[B]
        truth = c2.cross_section(C, ev, 2 * c2.cell_sum(cb, wt[B] * r[B], n), 2 * c2.cell_sum(cb, wt[B], n))
        return {k: np.array(v) for k, v in got.items()}, truth, note

    for name, kind in runs:
        start = time.time()
        if start - t0 + 1.2 * longest > limit:
            sys.exit(f"STOP time: {start - t0:.0f} s used, {name} {kind} not started; what is finished is saved")
        seed = c2.SEEDS[name][0]
        isb = C.pseudo.half_mask(len(cell), C.pseudo.split_key_for(seed))
        A, B = np.flatnonzero(~isb), np.flatnonzero(isb)
        if not notes:                                                      # control 2, once
            for k in ("S", "C") if a.part == "main" else ("S",):
                got, true, note = one("same", k, np.ones(len(cell)), A, A, 1)
                off = {}
                for s, (b, nb) in B2.items():
                    u, t = np.bincount(b, got["push"][0], nb), np.bincount(b, true, nb)
                    q = t > BIG * t.sum()
                    off[s] = float(np.abs(u[q] / t[q] - 1).max())
                notes[f"control 2 {k}"] = {**note, "largest departure": off}
                print("control 2", k, json.dumps(notes[f"control 2 {k}"]), flush=True)
                c2.need(max(off.values()) < FLAT, f"control 2, {k}: {off}")
        r = ibu2.weights_per_row(C, ev, cell, name, table)
        c2.need(np.isfinite(r).all() and r.min() >= 0, f"control 3, {name}: weights")
        got, true, note = one(name, kind, r, A, B)
        for k, v in got.items():
            res[f"{name}_{kind}_{k}"] = v
        res[f"{name}_T"] = true
        c2.need(all(np.isfinite(v).all() for v in res.values()), f"{name} {kind}: a result that isn't finite")
        notes[f"{name} {kind}"] = {"seed": int(seed), **note}
        longest = max(longest, time.time() - start)
        print(name, kind, json.dumps(notes[f"{name} {kind}"]), f"{time.time() - t0:.0f} s", flush=True)
        meta = {"program": c2.sha(os.path.abspath(__file__)), "rules": c2.sha(os.path.join(HERE, rules)), "notes": notes, "part": a.part, "complete": (name, kind) == runs[-1]}
        tmp = out + ".part.npz"
        np.savez_compressed(tmp, meta=json.dumps(meta), **res)
        os.replace(tmp, out)
    print(a.out, c2.sha(out))


if __name__ == "__main__":
    main()
